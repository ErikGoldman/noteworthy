"""The learned system crop (Solution Review "system crops", option E; adopted 2026-12-01): each system's crop rows,
from train/crop_net.CropNet's judgement of which ink is the system's.

A system's rows start where EmptiestRows puts them. On each side, every mark (connected ink) between the outer staff
line and the neighbour's staff (or 16 interlines, at a page edge) is the system's when the network's mean probability
over its pixels is at least OWN; marks touching the page's left or right edge, or wider than BORDER_WIDTH, are scan
borders and nobody's. A row then moves outward past every mark of the system's that it cuts, that lies past it within
NEAR interlines, or that is a beam (anywhere past it), to the least-ink row crossing none of them, nearest that mark,
up to the neighbour's staff or the page, and again until no such mark is left: it never cuts ink it gives the system.
Marks under DOT across, and not BIG, are left to the row as they fall.

Give-back (Solution Reviews "Learned crop 3.1: the rows never move inward" and "3.2: the least-ink row lands past
interleaved ink"; adopted 2026-12-02, on unless LearnedRows(give_back=False)) then moves each row inward, only as far
as it must to leave out the marks inside the crop that are nobody's: marks the network scores under GIVE_BACK_TAU,
marks hanging from the neighbour's staff that it does not give the system, and marks at the page's side edge. The
row never passes any other mark, so blank paper between marks stays in the crop, and wide marks (mostly the
system's long slurs, not borders) are judged by their probability like any other.

Trained by scripts/train_crop.sh; the checkpoint is common.sh's CROP_MODEL (runs/crop_model_own/best.pt, the ownership
retrain adopted 2026-12-03; E, the first network, stays at runs/crop_model/best.pt).
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, replace
from pathlib import Path

import cv2
import numpy as np
import torch

from crop_rows import INK, SystemGaps, emptiest_row, emptiest_rows, gaps_on_pages

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "train"))
from crop_net import INTERLINE, CropNet, band_channel, model_input, window_rows  # noqa: E402

OWN = 0.5             # mean probability over a mark's pixels for it to be the system's
BIG = 1.5             # interlines: a mark this tall or wide is always kept whole
DOT = 0.25            # interlines: the smallest mark kept whole (a staccato dot is about 0.4)
NEAR = 1.0            # interlines: how close past a row a mark of the system's must lie to be taken in
BORDER_WIDTH = 40.0   # interlines: a mark this wide is a scan border to the search (give-back judges it by p)
PAGE_EDGE_REACH = 16.0  # interlines: how far marks are looked for past a system with no neighbour on that side
# Give-back leaves out a mark the network scores under this. It is a measured threshold, not a certain rule; re-tune
# it (two-fold page check on the crop-edge census) whenever the network changes. For E it was the largest that cut no
# own ink on either half. On the ownership retrain no tau is free: 0.005 cuts own ink on 2 census edges (0.002 on 1)
# and cleans 83, so it stays (runs/analysis_2026-12-02/crop_ownership_retrain/tau_own.txt).
GIVE_BACK_TAU = 0.005


@dataclass(frozen=True)
class Mark:
    """A connected mark of a gap, in page rows and columns: rows y0..y1 inclusive, columns x0..x1 exclusive."""
    y0: int
    y1: int
    x0: int
    x1: int
    label: int          # its label in the gap's components
    big: bool
    beam: bool          # a long stroke survives eroding it: a beam or a long line
    own: bool = False

    def kept_whole(self, il: float) -> bool:
        return self.own and (self.big or max(self.y1 - self.y0, self.x1 - self.x0) + 1 >= DOT * il)


@dataclass(frozen=True)
class Gap:
    """The ink between a system's outer staff line and its neighbour's (or the page edge) on one side. Every
    connected component is in exactly one of marks, wide_marks and page_side_marks."""
    side: str
    first_row: int
    labels: np.ndarray            # connected components of its ink, rows from first_row
    marks: list[Mark]             # every component but those below: the marks E's search weighs
    wide_marks: list[Mark]        # wider than BORDER_WIDTH: scan borders to E's search, though most are long slurs
    page_side_marks: list[Mark]   # touching the page's left or right edge: scan borders
    beside_neighbour: bool        # the gap ends at a neighbour system's staff, not at the page's top or bottom

    @property
    def last_row(self) -> int:
        return self.first_row + self.labels.shape[0] - 1

    def hangs_from_neighbour(self, m: Mark) -> bool:
        """The mark touches the neighbour's end of the gap: a stem, ledger line or beam of the neighbour's staff.
        On the census none of 15,601 such marks was the system's own (Solution Review 3.1, Q5)."""
        if not self.beside_neighbour:
            return False
        return m.y0 <= self.first_row + 1 if self.side == "top" else m.y1 >= self.last_row - 1


def gap_rows(g: SystemGaps, side: str, height: int) -> tuple[int, int]:
    """The rows searched for marks, a quarter interline (3 px at least) clear of both staff lines."""
    off = max(3, int(round(0.25 * g.il)))
    if side == "top":
        lo = int(g.above) + off if g.above else int(max(0, g.first - PAGE_EDGE_REACH * g.il))
        return lo, int(g.first) - off
    hi = int(g.below) - off if g.below < height else int(min(height - 1, g.last + PAGE_EDGE_REACH * g.il))
    return int(g.last) + off, hi


def is_beam(component: np.ndarray, il: float) -> bool:
    core = cv2.erode(component.astype(np.uint8), np.ones((max(1, int(0.2 * il)),) * 2, np.uint8))
    count, _, stats, _ = cv2.connectedComponentsWithStats(core, connectivity=8)
    return bool(count > 1 and (stats[1:, 2] >= 2 * il).any())


def gap_on(page: np.ndarray, g: SystemGaps, side: str) -> Gap | None:
    lo, hi = gap_rows(g, side, page.shape[0])
    if hi <= lo:
        return None
    count, labels, stats, _ = cv2.connectedComponentsWithStats((page[lo:hi + 1] < INK).astype(np.uint8), connectivity=8)
    marks, wide_marks, page_side_marks = [], [], []
    for c in range(1, count):
        x0, y0, w, h, _ = stats[c]
        big = max(w, h) >= BIG * g.il
        beam = big and w >= 2 * g.il and is_beam(labels[y0:y0 + h, x0:x0 + w] == c, g.il)
        mark = Mark(int(lo + y0), int(lo + y0 + h - 1), int(x0), int(x0 + w), c, bool(big), bool(beam))
        if x0 == 0 or x0 + w >= page.shape[1]:
            page_side_marks.append(mark)
        elif w > BORDER_WIDTH * g.il:
            wide_marks.append(mark)
        else:
            marks.append(mark)
    beside_neighbour = bool(g.above) if side == "top" else g.below < page.shape[0]
    return Gap(side, lo, labels, marks, wide_marks, page_side_marks, beside_neighbour)


def mark_probabilities(gap: Gap, prob: np.ndarray, prob_first_row: int) -> dict[int, float]:
    """Each mark's mean probability over its pixels of being the system's, by label, for every mark but those at the
    page's side edge (prob: per page pixel, rows from prob_first_row)."""
    return {m.label: mean_probability(gap, m, prob, prob_first_row) for m in gap.marks + gap.wide_marks}


def owned(marks: list[Mark], probability: dict[int, float]) -> list[Mark]:
    return [replace(m, own=probability[m.label] >= OWN) for m in marks]


def mean_probability(gap: Gap, m: Mark, prob: np.ndarray, prob_first_row: int) -> float:
    ys, xs = np.nonzero(gap.labels[m.y0 - gap.first_row:m.y1 - gap.first_row + 1, m.x0:m.x1] == m.label)
    rows = ys + m.y0 - prob_first_row
    inside = (rows >= 0) & (rows < prob.shape[0])
    return float(prob[rows[inside], xs[inside] + m.x0].mean()) if inside.any() else 0.0


def crossing_cost(height: int, marks: list[Mark], il: float, penalty: int = 10**6) -> np.ndarray:
    cost = np.zeros(height, np.int64)
    for m in marks:
        if m.kept_whole(il):
            cost[m.y0 + 1:m.y1 + 1] += penalty
    return cost


def marks_to_take_in(marks: list[Mark], side: str, edge: int, il: float) -> list[Mark]:
    near = NEAR * il
    if side == "top":
        return [m for m in marks if m.kept_whole(il) and (m.y0 < edge <= m.y1 or (m.y1 < edge and (
            m.beam or edge - m.y1 <= near)))]
    return [m for m in marks if m.kept_whole(il) and (m.y0 < edge <= m.y1 or (m.y0 >= edge and (
        m.beam or m.y0 - edge < near)))]


def row_past(page: np.ndarray, side: str, edge: int, marks: list[Mark], bound: float, il: float) -> int:
    """`edge` moved outward past every mark it must take in, to the least-ink row crossing none of them between
    the farthest such mark and `bound`, nearest the mark (the mark's own outer row when it reaches past `bound`);
    repeated until none is left. Each move is strictly outward, so this ends."""
    height = page.shape[0]
    cost = crossing_cost(height, marks, il)
    while needed := marks_to_take_in(marks, side, edge, il):
        if side == "top":
            need = min(m.y0 for m in needed)
            edge = emptiest_row(page, bound, need, need, cost) if bound <= need else max(0, need)
        else:
            need = max(m.y1 for m in needed) + 1
            edge = emptiest_row(page, need, bound, need, cost) if need <= bound else min(height, need)
    return edge


def judged_for_give_back(gap: Gap, probability: dict[int, float]) -> list[tuple[Mark, bool]]:
    """Every mark of the gap, with whether give-back leaves it out of the crop."""
    judged = [(m, True) for m in gap.page_side_marks]
    for m in gap.marks + gap.wide_marks:
        p = probability[m.label]
        judged.append((m, p < GIVE_BACK_TAU or (p < OWN and gap.hangs_from_neighbour(m))))
    return judged


def row_given_back(side: str, edge: int, judged: list[tuple[Mark, bool]]) -> int:
    """`edge` moved inward only as far as it must to leave out every mark inside the crop that is given back, and
    never past one that is not: a row with nothing to give back stays where it is."""
    inside = [(m, give) for m, give in judged if (m.y1 >= edge if side == "top" else m.y0 < edge)]
    given = [m for m, give in inside if give]
    if not given:
        return edge
    kept = [m for m, give in inside if not give]
    if side == "top":
        return max(edge, min([max(m.y1 + 1 for m in given)] + [m.y0 for m in kept]))
    return min(edge, max([min(m.y0 for m in given)] + [m.y1 + 1 for m in kept]))


class LearnedRows:
    def __init__(self, checkpoint: Path, device: torch.device, give_back: bool = True):
        self.give_back = give_back
        self.device = device
        self.model = CropNet().to(device)
        self.model.load_state_dict(torch.load(checkpoint, map_location=device))
        self.model.eval()

    @torch.no_grad()
    def own_probability(self, page: np.ndarray, bands: list[tuple[float, float]], k: int,
                        il: float) -> tuple[np.ndarray, int]:
        """Probability that each pixel of the page's rows around system k is that system's ink, at page resolution,
        with the first page row it covers. bands: every system's (top line, bottom line) on the page, page px."""
        scale = INTERLINE / il
        small = cv2.resize(page, (round(page.shape[1] * scale), round(page.shape[0] * scale)),
                           interpolation=cv2.INTER_AREA)
        scaled = [(int(t * scale), int(b * scale)) for t, b in bands]
        rows = window_rows(scaled[k], small.shape[0])
        channel = band_channel(rows, scaled[k], [b for j, b in enumerate(scaled) if j != k])
        window = small[rows[0]:rows[1]]
        with torch.autocast(self.device.type, dtype=torch.bfloat16, enabled=self.device.type == "cuda"):
            logit = self.model(model_input(window, channel)[None].to(self.device))[0, :window.shape[0], :window.shape[1]]
        prob = torch.sigmoid(logit.float()).cpu().numpy()
        first, last = int(rows[0] / scale), min(page.shape[0], int(np.ceil(rows[1] / scale)))
        return cv2.resize(prob, (page.shape[1], last - first), interpolation=cv2.INTER_LINEAR), first

    def system_rows(self, page: np.ndarray, g: SystemGaps, bands: list[tuple[float, float]],
                    k: int) -> tuple[int, int]:
        """System k's (top, bottom)."""
        prob, first = self.own_probability(page, bands, k, g.il)
        rows = dict(zip(("top", "bottom"), emptiest_rows(page, g)))
        bounds = {"top": max(g.above, 0), "bottom": min(g.below, page.shape[0] - 1)}
        for side in rows:
            gap = gap_on(page, g, side)
            if gap is None:
                continue
            probability = mark_probabilities(gap, prob, first)
            rows[side] = row_past(page, side, rows[side], owned(gap.marks, probability), bounds[side], g.il)
            if self.give_back:
                rows[side] = row_given_back(side, rows[side], judged_for_give_back(gap, probability))
        return rows["top"], rows["bottom"]

    def page_rows(self, pages: list[np.ndarray], systems: list) -> list[tuple[int, int]]:
        gaps = gaps_on_pages(pages, systems)
        rows = []
        for i, system in enumerate(systems):
            on_page = [j for j, x in enumerate(systems) if x.page == system.page]
            bands = [(systems[j].top_staff[0] * systems[j].scale, systems[j].bottom_staff[1] * systems[j].scale)
                     for j in on_page]
            rows.append(self.system_rows(pages[system.page - 1], gaps[i], bands, on_page.index(i)))
        return rows
