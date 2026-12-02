"""Score system-crop rows against the dev crop-edge gold (eval/crop_edges_gold.jsonl, built by crop_edge_labels.py).

The gold holds, for every crop edge of the dev pages it covers (Polish dev and Spec 5, piano-only pages), the ink
beyond the system's outer staff line on that side, split into the system's own ink and everyone else's (neighbour
systems, page furniture), as pixel counts per page row, with the system's tight row (its outermost own-ink row).
A crop edge is scored by where its row falls:

  cut       own ink pixels the crop leaves out on that side; the requirement is 0 (own-ink recall 100%)
  error     signed rows, outward positive: crop row minus tight row (negative = own ink cut, positive = slack)
  foreign   foreign ink pixels the crop takes in on that side
  best      the least foreign ink a row that cuts no own ink can take (the tight row's); > 0 marks an overlapping edge,
            where a neighbour's ink reaches past the tight row and no row can separate the two
  excess    foreign - best: foreign ink the crop could have left out

Reported per set, each with a 95% interval from a bootstrap over pages (edges on one page are not independent):
  own kept     share of edges that cut no own ink (metric 1, the requirement)
  takes foreign  share of edges with excess > 0, and the mean excess in interline² per edge (metric 2)
  clean        share of edges that cut nothing and take no excess
  error        signed row error in interlines: median, p10, p90 (metric 3)
Recall alone is degenerate (the whole page meets it), so it is always reported with the foreign ink taken.
With --paired, each rows file after the first is also scored as a difference from the first, page by page.

Each gold line names its page image's shape and SHA-1, checked against the page as seq_pages.layout_of loads it; a
mismatch is counted, reported and left out.

usage: crop_edges.py ROWS.json [ROWS.json ...] [--gold FILE] [--paired] [--draws N]
  ROWS.json: {"<set>/<page>/<system index>": [top, bottom]} in page pixels, the crop being rows [top, bottom) as
  seq_pages.crop_at_rows cuts them (dev_crop_rows.py writes them for either crop).
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import defaultdict
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Callable

import numpy as np

import seq_pages as s
from seq_predict import ROOT

GOLD = Path(__file__).resolve().parent / "crop_edges_gold.jsonl"
READS = {"P": ROOT / "runs/stage2_gold_2026-11-21/polish_referee/read_dpo_control_beam4",
         "V": ROOT / "runs/spec5/val_2026-11-22/read_dpo_control_beam4"}
SET_NAMES = {"P": "Polish dev", "V": "Spec 5"}


@dataclass(frozen=True)
class GoldEdge:
    set: str
    page: str
    system: int
    side: str                 # "top" or "bottom"
    page_shape: tuple[int, int]
    page_sha1: str
    interline: float
    outer_line: int           # the row of the system's outer staff line on this side
    tight_row: int
    own_ink: dict[int, int]   # row -> own ink pixels, beyond the outer staff line on this side
    foreign_ink: dict[int, int]
    overlapping: bool
    unscored_marks: int       # marks in the gap counted as neither side's (two systems' ink run together, or unsure)
    reasons: list[str]        # the reviewer's reasons for the gap's corrected owners
    gap: str
    labeller: str

    @property
    def key(self) -> str:
        return f"{self.set}/{self.page}/{self.system}"

    @staticmethod
    def from_json(line: str) -> "GoldEdge":
        d = json.loads(line)
        d["page_shape"] = tuple(d["page_shape"])
        d["own_ink"] = {int(r): c for r, c in d["own_ink"]}
        d["foreign_ink"] = {int(r): c for r, c in d["foreign_ink"]}
        return GoldEdge(**d)


@dataclass(frozen=True)
class EdgeScore:
    cut: int
    error: int
    foreign: int
    best: int

    @property
    def own_kept(self) -> bool:
        return self.cut == 0

    @property
    def excess(self) -> int:
        return self.foreign - self.best

    @property
    def clean(self) -> bool:
        return self.own_kept and self.excess <= 0


def ink_between(ink: dict[int, int], first: int, last: int) -> int:
    """Pixels in rows first..last inclusive."""
    return sum(c for r, c in ink.items() if first <= r <= last)


def score(edge: GoldEdge, top: int, bottom: int) -> EdgeScore:
    """The crop rows [top, bottom) on this edge's side."""
    if edge.side == "top":
        return EdgeScore(cut=ink_between(edge.own_ink, 0, top - 1), error=edge.tight_row - top,
                         foreign=ink_between(edge.foreign_ink, top, edge.outer_line - 1),
                         best=ink_between(edge.foreign_ink, edge.tight_row, edge.outer_line - 1))
    last = bottom - 1
    return EdgeScore(cut=ink_between(edge.own_ink, bottom, edge.page_shape[0]), error=last - edge.tight_row,
                     foreign=ink_between(edge.foreign_ink, edge.outer_line + 1, last),
                     best=ink_between(edge.foreign_ink, edge.outer_line + 1, edge.tight_row))


def page_identity(page: np.ndarray) -> tuple[tuple[int, int], str]:
    return tuple(page.shape), hashlib.sha1(np.ascontiguousarray(page).tobytes()).hexdigest()


@cache
def page_identities(set_: str, name: str) -> dict[int, tuple[tuple[int, int], str]]:
    """Each system's page image identity, by system index, as the dev reads cut them."""
    layout, pages = s.layout_of(None, [], READS[set_] / "work" / name)
    systems = s.piano_systems(layout, s.page_scales(layout))
    return {k: page_identity(pages[x.page - 1]) for k, x in enumerate(systems)}


def matches_page(edge: GoldEdge) -> bool:
    return page_identities(edge.set, edge.page).get(edge.system) == (edge.page_shape, edge.page_sha1)


# A statistic over one set's scored edges: (edges, scores) -> value. Each is bootstrapped over pages.
Statistic = Callable[[list[GoldEdge], list[EdgeScore]], float]


def share(flag: Callable[[EdgeScore], bool]) -> Statistic:
    return lambda edges, scores: 100 * float(np.mean([flag(x) for x in scores]))


def mean_excess(edges: list[GoldEdge], scores: list[EdgeScore]) -> float:
    return float(np.mean([max(0, x.excess) / e.interline ** 2 for e, x in zip(edges, scores)]))


def error_percentile(q: float) -> Statistic:
    return lambda edges, scores: float(np.percentile([x.error / e.interline for e, x in zip(edges, scores)], q))


STATISTICS: dict[str, tuple[Statistic, str]] = {
    "own kept %": (share(lambda x: x.own_kept), "{:.1f}"),
    "takes foreign %": (share(lambda x: x.excess > 0), "{:.1f}"),
    "foreign il²/edge": (mean_excess, "{:.2f}"),
    "clean %": (share(lambda x: x.clean), "{:.1f}"),
    "error median il": (error_percentile(50), "{:+.2f}"),
    "error p10 il": (error_percentile(10), "{:+.2f}"),
    "error p90 il": (error_percentile(90), "{:+.2f}"),
}


def page_resamples(edges: list[GoldEdge], draws: int, seed: int = 0) -> list[np.ndarray]:
    """Edge indices for each bootstrap draw, resampling whole pages with replacement."""
    by_page = defaultdict(list)
    for i, e in enumerate(edges):
        by_page[(e.set, e.page)].append(i)
    groups = list(by_page.values())
    rng = np.random.default_rng(seed)
    return [np.concatenate([groups[g] for g in rng.integers(len(groups), size=len(groups))]) for _ in range(draws)]


def with_interval(stat: Statistic, edges, scores, draws: list[np.ndarray], baseline=None) -> tuple[float, float, float]:
    """The statistic (minus the baseline's on the same edges, when given) and its 95% bootstrap interval."""
    def value(idx):
        es, xs = [edges[i] for i in idx], [scores[i] for i in idx]
        return stat(es, xs) - (stat(es, [baseline[i] for i in idx]) if baseline is not None else 0.0)
    samples = [value(idx) for idx in draws]
    return value(range(len(edges))), float(np.percentile(samples, 2.5)), float(np.percentile(samples, 97.5))


def print_row(name: str, edges, scores, resamples, baseline=None) -> None:
    """Every statistic with its interval, or its difference from the baseline's scores on the same edges."""
    cells = []
    for stat, fmt in STATISTICS.values():
        v, lo, hi = with_interval(stat, edges, scores, resamples, baseline)
        cells.append(f"{fmt.format(v)} ({fmt.format(lo)}..{fmt.format(hi)})")
    print(f"  {name:24s}" + "".join(f"{c:>24s}" for c in cells))


def report(paths: list[Path], gold: list[GoldEdge], paired: bool, draws: int) -> None:
    options = {p.stem: json.loads(p.read_text()) for p in paths}
    for name, rows in options.items():
        missing = sum(e.key not in rows for e in gold)
        if missing:
            print(f"{name}: {missing} gold edges have no rows and are left out")
    for set_ in sorted({e.set for e in gold}):
        edges = [e for e in gold if e.set == set_ and all(e.key in rows for rows in options.values())]
        resamples = page_resamples(edges, draws)
        print(f"\n{SET_NAMES.get(set_, set_)}: {len(edges)} edges on {len({e.page for e in edges})} pages, "
              f"{sum(e.overlapping for e in edges)} overlapping, {sum(e.unscored_marks > 0 for e in edges)} with "
              f"unscored marks")
        print(f"  {'crop':24s}" + "".join(f"{k:>24s}" for k in STATISTICS))
        reference = None
        for name, rows in options.items():
            scores = [score(e, *rows[e.key]) for e in edges]
            print_row(name, edges, scores, resamples)
            if paired and reference is not None:
                print_row("  - " + reference[0], edges, scores, resamples, reference[1])
            reference = reference or (name, scores)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("rows", type=Path, nargs="+")
    ap.add_argument("--gold", type=Path, default=GOLD)
    ap.add_argument("--paired", action="store_true")
    ap.add_argument("--draws", type=int, default=1000)
    args = ap.parse_args()
    gold = [GoldEdge.from_json(line) for line in args.gold.read_text().splitlines() if line.strip()]
    mismatched = [e for e in gold if not matches_page(e)]
    for e in mismatched:
        print(f"page image mismatch, left out: {e.key}/{e.side}")
    print(f"{len(gold)} gold edges, {len(mismatched)} page mismatches left out")
    report(args.rows, [e for e in gold if e not in mismatched], args.paired, args.draws)


if __name__ == "__main__":
    main()
