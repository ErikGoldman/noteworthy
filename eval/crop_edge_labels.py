"""Crop-edge gold for the dev sets (Polish dev and Spec 5 piano-only pages), labelled per gap between systems.

A gap is the strip between two neighbouring systems' outer staff lines on one page (or between a page's first or last
system and the page edge, up to PAGE_REACH interlines). Every mark in it (connected ink at seq_pages.INK, as cv2
finds it in the gap's band) has one owner:

  upper / lower   the system above / below the gap
  furniture       nobody's: page and piece numbers, headers, footers, scan borders, hand marks naming no system
  noise           specks; by default every mark under DOT interlines across
  unscored        ink that is neither system's alone (two systems' marks run together) or that nobody can place for
                  sure; counted on neither side, listed in the gold

Conventions the reviews follow: slurs, ties, beams, stems and note heads go with the notes they belong to (a slur over
the lower system's high notes is the lower system's even when nearer the upper staff); articulations, fingerings and
ornaments with the note they sit on; dynamics, hairpins, Ped. signs and text with the staff they are written under or
over (tempo text above a staff is that system's); ottava lines and voltas with the bars they span; titles, composer
names, page and piece numbers, publisher and plate lines, stamps, scan borders and stains are furniture; hand marks
go with the notes they annotate, else furniture.

The first owner of a mark is the parent review's nearness rule (default_owner); a by-eye review of the gap's sheet
then corrects it, and the review is stored in LABELS, one line per reviewed gap: the corrections by mark id, a reason
per corrected mark, and who reviewed it. Mark ids are cv2's component labels in the band, which are fixed for a given
page image; each line keeps the page's SHA-1 so a changed image is caught. A gap with no line is unreviewed, and
`export` leaves its edges out and says how many.

The edge gold (crop_edges.py's GoldEdge lines) follows from the gaps: a system's top edge is the gap above it, its
bottom edge the gap below. Own ink on an edge is the system's own marks plus all ink between its outer staff line and
the band; foreign is the other system's marks, furniture, and ink past the band.

usage: crop_edge_labels.py sheets OUT_DIR [--per-sheet N] [--set P|V]   labelling sheets, N gaps each, + index.json
       crop_edge_labels.py zoom GAP_ID MARK[,MARK...] OUT.png             marks at full resolution, ids printed
       crop_edge_labels.py export OUT.jsonl                               edge gold from the reviewed gaps
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

import cv2
import numpy as np

import crop_edges as C
import seq_pages as s

HERE = Path(__file__).resolve().parent
LABELS = HERE / "crop_edge_labels.jsonl"
# Song pages of Polish dev: whether a vocal staff is foreign to the piano crop is a separate question.
SONG_PAGES = {"043", "052", "054", "068", "098", "102", "106"}
PAGE_REACH = 16.0   # interlines: how far past a page's first or last system its page-edge gap runs
DOT = 0.25          # interlines: marks smaller than this across are noise by default (a staccato dot is about 0.4)
OWNERS = ("upper", "lower", "furniture", "noise", "unscored")
TINT = {"upper": (200, 90, 0), "lower": (0, 140, 0), "furniture": (0, 140, 255), "noise": (190, 190, 190),
        "unscored": (200, 0, 200)}   # BGR: blue, green, orange, grey, magenta


@dataclass(frozen=True)
class Mark:
    id: int
    y0: int     # page rows, inclusive
    y1: int
    x0: int     # page columns, x1 exclusive
    x1: int

    @property
    def size(self) -> int:
        return max(self.y1 - self.y0, self.x1 - self.x0 - 1) + 1


@dataclass
class Gap:
    """The strip between system `upper` and system `lower` (indices into the page set's piano systems; None at a page
    edge) on one page image."""
    set: str
    name: str
    page_number: int
    index: int                  # 0 above the page's first system, ..., n below its last
    page: np.ndarray = field(repr=False)
    upper: int | None
    lower: int | None
    upper_line: float | None    # page row of the upper system's last staff line
    lower_line: float | None    # page row of the lower system's first staff line
    il: float                   # interline of the system the gap belongs to (the lower one, else the upper)

    @property
    def id(self) -> str:
        return f"{self.set}/{self.name}/{self.page_number}/{self.index}"

    @cached_property
    def band(self) -> tuple[int, int]:
        """The band's first and last rows: off each staff line by a quarter interline (at least 3 px)."""
        off = max(3, int(round(0.25 * self.il)))
        h = self.page.shape[0]
        lo = int(self.upper_line) + off if self.upper_line is not None else int(max(0, self.lower_line - PAGE_REACH * self.il))
        hi = int(self.lower_line) - off if self.lower_line is not None else int(min(h - 1, self.upper_line + PAGE_REACH * self.il))
        return lo, hi

    @cached_property
    def components(self) -> tuple[np.ndarray, list[Mark]]:
        lo, hi = self.band
        if hi <= lo:
            return np.zeros((0, self.page.shape[1]), np.int32), []
        n, labels, stats, _ = cv2.connectedComponentsWithStats((self.page[lo:hi + 1] < s.INK).astype(np.uint8), connectivity=8)
        marks = [Mark(c, lo + int(stats[c, 1]), lo + int(stats[c, 1] + stats[c, 3]) - 1, int(stats[c, 0]),
                      int(stats[c, 0] + stats[c, 2])) for c in range(1, n)]
        return labels, marks

    @property
    def marks(self) -> list[Mark]:
        return self.components[1]

    def mark_pixels(self, m: Mark) -> np.ndarray:
        """The mark's mask over its bounding box."""
        labels = self.components[0]
        lo = self.band[0]
        return labels[m.y0 - lo:m.y1 - lo + 1, m.x0:m.x1] == m.id

    def default_owner(self, m: Mark) -> str:
        """The parent review's nearness rule (rules.marks_in_gap): a mark touching one edge of the band is that side's
        system's, a mark on both edges is unscored, a mark running into the page's side edge or wider than 40
        interlines is furniture (a border), else the nearer system's within seq_pages' 7-interline reach."""
        lo, hi = self.band
        w = self.page.shape[1]
        if m.size < DOT * self.il:
            return "noise"
        if m.x0 == 0 or m.x1 >= w or m.x1 - m.x0 > 40 * self.il:
            return "furniture"
        touches_upper = self.upper_line is not None and m.y0 <= lo + 1
        touches_lower = self.lower_line is not None and m.y1 >= hi - 1
        if touches_upper and touches_lower:
            return "unscored"
        if touches_upper or touches_lower:
            return "upper" if touches_upper else "lower"
        to_upper = m.y0 - self.upper_line if self.upper_line is not None else np.inf
        to_lower = self.lower_line - m.y1 if self.lower_line is not None else np.inf
        nearer, distance = ("upper", to_upper) if to_upper < to_lower else ("lower", to_lower)
        return nearer if distance <= s.MARGIN_INTERLINES * self.il else "furniture"


def dev_pages(only_set: str | None = None, only_name: str | None = None):
    """(set, page name, page images, piano systems) for every dev page the crop gold covers."""
    for set_, read in C.READS.items():
        if only_set not in (None, set_):
            continue
        for lmx in sorted(read.glob("*.lmx.json")):
            name = lmx.name[:-len(".lmx.json")]
            if (set_ == "P" and name in SONG_PAGES) or only_name not in (None, name):
                continue
            layout, pages = s.layout_of(None, [], read / "work" / name)
            yield set_, name, pages, s.piano_systems(layout, s.page_scales(layout))


def interline(system: s.SystemCrop) -> float:
    return (system.bottom_staff[1] - system.bottom_staff[0]) / 4 * system.scale


def outer_lines(system: s.SystemCrop) -> tuple[int, int]:
    return int(round(system.top_staff[0] * system.scale)), int(round(system.bottom_staff[1] * system.scale))


def page_gaps(set_: str, name: str, pages: list[np.ndarray], systems: list[s.SystemCrop]) -> list[Gap]:
    """Every gap on every page image, in page order, top to bottom. Each system's own scale gives its lines, as
    crop_rows.gaps_on_pages gives a system's neighbours."""
    gaps = []
    for number in sorted({x.page for x in systems}):
        on_page = [k for k, x in enumerate(systems) if x.page == number]
        page = pages[number - 1]
        for i, (up, down) in enumerate(zip([None] + on_page, on_page + [None])):
            measured_by = systems[down if down is not None else up]
            gaps.append(Gap(set_, name, number, i, page, up, down,
                            systems[up].bottom_staff[1] * measured_by.scale if up is not None else None,
                            systems[down].top_staff[0] * measured_by.scale if down is not None else None,
                            interline(measured_by)))
    return gaps


def all_gaps(only_set: str | None = None, only_name: str | None = None):
    for set_, name, pages, systems in dev_pages(only_set, only_name):
        for gap in page_gaps(set_, name, pages, systems):
            yield gap, systems


@dataclass(frozen=True)
class Review:
    gap: str
    page_sha1: str
    owners: dict[int, str]       # corrections only: mark id -> owner
    reasons: dict[int, str]      # mark id -> one phrase
    reviewer: str

    @staticmethod
    def from_json(line: str) -> "Review":
        d = json.loads(line)
        owners = {int(i): owner for owner, ids in d["owners"].items() for i in ids}
        unknown = set(owners.values()) - set(OWNERS)
        if unknown:
            raise ValueError(f"{d['gap']}: unknown owners {unknown}")
        return Review(d["gap"], d["page_sha1"], owners, {int(k): v for k, v in d.get("reasons", {}).items()},
                      d["reviewer"])


def reviews(path: Path | None = None) -> dict[str, Review]:
    """The stored reviews (LABELS unless given) by gap id; a gap reviewed twice keeps its later line."""
    path = path or LABELS
    if not path.exists():
        return {}
    return {r.gap: r for r in map(Review.from_json, filter(str.strip, path.read_text().splitlines()))}


def owners_of(gap: Gap, review: Review | None) -> dict[int, str]:
    out = {m.id: gap.default_owner(m) for m in gap.marks}
    if review is not None:
        missing = set(review.owners) - set(out)
        if missing:
            raise ValueError(f"{gap.id}: review names marks the gap does not have: {sorted(missing)}")
        out.update(review.owners)
    return out


# ---- sheets ----------------------------------------------------------------------------------------------------

def sheet_rows(gap: Gap) -> tuple[int, int]:
    """The rows a sheet shows: the band and 1.5 interlines of staff on each side."""
    lo, hi = gap.band
    pad = int(1.5 * gap.il)
    return max(0, lo - pad), min(gap.page.shape[0], hi + pad + 1)


def drawing(gap: Gap, owner_of: dict[int, str], width: int = 1600) -> np.ndarray:
    """The gap with each mark tinted by owner and numbered in its colour (noise unnumbered)."""
    y0, y1 = sheet_rows(gap)
    img = cv2.cvtColor(gap.page[y0:y1], cv2.COLOR_GRAY2BGR)
    for m in gap.marks:
        img[m.y0 - y0:m.y1 - y0 + 1, m.x0:m.x1][gap.mark_pixels(m)] = TINT[owner_of[m.id]]
    scale = width / img.shape[1]
    img = cv2.resize(img, (width, max(1, round(img.shape[0] * scale))), interpolation=cv2.INTER_AREA)
    for m in gap.marks:
        if owner_of[m.id] != "noise":
            cv2.putText(img, str(m.id), (int(m.x1 * scale) + 1, int((m.y0 - y0) * scale) + 9), cv2.FONT_HERSHEY_PLAIN,
                        0.8, TINT[owner_of[m.id]], 1, cv2.LINE_AA)
    header = np.full((16, width, 3), 255, np.uint8)
    names = f"upper=system {gap.upper}" if gap.upper is not None else "upper=page edge"
    names += f", lower=system {gap.lower}" if gap.lower is not None else ", lower=page edge"
    cv2.putText(header, f"{gap.id[-70:]}  il={gap.il:.0f}px  {names}", (2, 12), cv2.FONT_HERSHEY_PLAIN, 0.9, (0, 0, 0), 1)
    return np.vstack([header, img])


def stacked(images: list[np.ndarray], spacing: int = 10) -> np.ndarray:
    spacer = np.full((spacing, images[0].shape[1], 3), 255, np.uint8)
    return np.vstack([x for img in images for x in (img, spacer)])


def write_sheets(out: Path, per_sheet: int, only_set: str | None) -> None:
    out.mkdir(parents=True, exist_ok=True)
    stored = reviews()
    index, batch = {}, []

    def flush():
        name = f"sheet_{len(index):03d}.png"
        cv2.imwrite(str(out / name), stacked([drawing(g, owners_of(g, stored.get(g.id))) for g in batch]))
        index[name] = [{"gap": g.id, "page_sha1": C.page_identity(g.page)[1], "marks": len(g.marks)} for g in batch]
        batch.clear()

    for gap, _ in all_gaps(only_set):
        batch.append(gap)
        if len(batch) == per_sheet:
            flush()
    if batch:
        flush()
    (out / "index.json").write_text(json.dumps(index, indent=1))
    print(f"{len(index)} sheets, {sum(map(len, index.values()))} gaps")


def write_zoom(gap_id: str, wanted: list[int], out: Path) -> None:
    set_, name, _, _ = gap_id.split("/")
    gap = next(g for g, _ in all_gaps(set_, name) if g.id == gap_id)
    owner_of = owners_of(gap, reviews().get(gap.id))
    pad = int(4 * gap.il)
    tiles = []
    for m in (m for m in gap.marks if m.id in wanted):
        y0, x0 = max(0, m.y0 - pad), max(0, m.x0 - pad)
        img = cv2.cvtColor(gap.page[y0:m.y1 + pad, x0:m.x1 + pad], cv2.COLOR_GRAY2BGR)
        img[m.y0 - y0:m.y1 - y0 + 1, m.x0 - x0:m.x1 - x0][gap.mark_pixels(m)] = TINT[owner_of[m.id]]
        cv2.putText(img, f"{m.id} ({owner_of[m.id]})", (2, 14), cv2.FONT_HERSHEY_PLAIN, 1, (200, 0, 200), 1)
        tiles.append(img)
    width = max(t.shape[1] for t in tiles)
    cv2.imwrite(str(out), np.vstack([cv2.copyMakeBorder(t, 0, 6, 0, width - t.shape[1], cv2.BORDER_CONSTANT,
                                                        value=(255, 255, 255)) for t in tiles]))


# ---- export ----------------------------------------------------------------------------------------------------

def ink_by_row(gap: Gap, owner_of: dict[int, str], system: int, systems) -> tuple[np.ndarray, np.ndarray, int]:
    """For `system`'s edge on this gap: its own and its foreign ink pixels per page row (own also over the system's
    rows inside its staff), and the unscored marks' count."""
    page, h = gap.page, gap.page.shape[0]
    ink = (page < s.INK).sum(axis=1)
    own, foreign = np.zeros(h, np.int64), np.zeros(h, np.int64)
    first, last = outer_lines(systems[system])
    lo, hi = gap.band
    mine = "lower" if system == gap.lower else "upper"
    if mine == "lower":
        own[hi + 1:last + 1] = ink[hi + 1:last + 1]
        foreign[:lo] = ink[:lo]
    else:
        own[first:lo] = ink[first:lo]
        foreign[hi + 1:] = ink[hi + 1:]
    unscored = 0
    for m in gap.marks:
        kind = owner_of[m.id]
        unscored += kind == "unscored"
        if kind in ("noise", "unscored"):
            continue
        per_row = gap.mark_pixels(m).sum(axis=1)
        (own if kind == mine else foreign)[m.y0:m.y1 + 1] += per_row
    return own, foreign, unscored


def sparse(ink: np.ndarray, first: int, last: int) -> list[list[int]]:
    return [[r, int(ink[r])] for r in range(max(0, first), min(len(ink) - 1, last) + 1) if ink[r]]


def gold_line(gap: Gap, owner_of: dict[int, str], review: Review, system: int, systems) -> dict:
    own, foreign, unscored = ink_by_row(gap, owner_of, system, systems)
    first, last = outer_lines(systems[system])
    middle = (first + last) // 2
    lo, hi = gap.band
    side = "top" if system == gap.lower else "bottom"
    rows = np.nonzero(own)[0]
    if side == "top":
        outer, tight = first, int(rows[0])
        own_rows = sparse(own, 0, middle)
        # Only the gap: no crop row passes the neighbour's outer staff line (or the page edge).
        foreign_rows = sparse(foreign, int(gap.upper_line) if gap.upper_line is not None else 0, first - 1)
        best = sum(c for r, c in foreign_rows if tight <= r < outer)
    else:
        outer, tight = last, int(rows[-1])
        own_rows = sparse(own, middle, len(own) - 1)
        foreign_rows = sparse(foreign, last + 1, int(gap.lower_line) if gap.lower_line is not None else len(own) - 1)
        best = sum(c for r, c in foreign_rows if outer < r <= tight)
    shape, sha1 = C.page_identity(gap.page)
    return {"set": gap.set, "page": gap.name, "system": system, "side": side, "page_shape": list(shape),
            "page_sha1": sha1, "interline": round(gap.il, 3), "outer_line": outer, "tight_row": tight,
            "own_ink": own_rows, "foreign_ink": foreign_rows, "overlapping": best > 0, "unscored_marks": unscored,
            "reasons": [review.reasons[i] for i in sorted(review.reasons)],
            "gap": gap.id, "labeller": review.reviewer}


def export(out: Path) -> None:
    if out.exists():
        raise SystemExit(f"{out} exists; not overwriting")
    stored = reviews()
    lines, counts = [], Counter()
    for gap, systems in all_gaps():
        review = stored.get(gap.id)
        if review is None:
            counts["gaps unreviewed, left out"] += 1
            continue
        if review.page_sha1 != C.page_identity(gap.page)[1]:
            counts["gaps whose page image changed since review, left out"] += 1
            continue
        counts["gaps reviewed"] += 1
        owner_of = owners_of(gap, review)
        lines += [gold_line(gap, owner_of, review, k, systems) for k in (gap.upper, gap.lower) if k is not None]
    out.write_text("".join(json.dumps(x) + "\n" for x in lines))
    counts["edges"] = len(lines)
    counts["edges with unscored marks"] = sum(x["unscored_marks"] > 0 for x in lines)
    print(dict(counts))


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="command", required=True)
    a = sub.add_parser("sheets")
    a.add_argument("out", type=Path)
    a.add_argument("--per-sheet", type=int, default=4)
    a.add_argument("--set", choices=("P", "V"))
    z = sub.add_parser("zoom")
    z.add_argument("gap")
    z.add_argument("marks")
    z.add_argument("out", type=Path)
    e = sub.add_parser("export")
    e.add_argument("out", type=Path)
    args = ap.parse_args()
    if args.command == "sheets":
        write_sheets(args.out, args.per_sheet, args.set)
    elif args.command == "zoom":
        write_zoom(args.gap, [int(x) for x in args.marks.split(",")], args.out)
    else:
        export(args.out)


if __name__ == "__main__":
    main()
