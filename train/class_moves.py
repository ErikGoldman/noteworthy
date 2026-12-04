"""Class moves, a training augmentation for the learned crop (train_crop.py --move-class): the Problem Review's render
reproduction as training data. On a page with ink of a chosen class (render_class_masks.py masks: fingering for cause
3.5, Ped. for 3.6), that ink in one of the training system's gaps, whichever system owns it, is brought to a random
0.3-4 interlines from the other system's staff, and up to 8 interlines of paper go between it and its own staff.
Dev pages put fingering 0.7 interlines under the neighbour and 7.9 above its own staff, and Ped. rows 3.3 from the
neighbour; Verovio never does, and the generic gap squeeze (gap_squeeze.py) makes that placement too rarely to learn
it. A share `corner` of the moves lands in the dev fingering's corner instead: 0.3-1 interline from the neighbour's
staff and 6-9 from its own, the placement the held-out fingering reproduction fails on (3.5 review, Q4).

As in the squeeze, only blank rows are deleted (each run keeps one) and inserted rows are paper, so the labels stay
exact.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from gap_squeeze import KEEP_PER_RUN, blank_runs, neighbour_gaps, reshaped
from render_class_masks import load

NEAR = (0.3, 4.0)          # interlines from the other system's staff the moved ink is brought to
FAR = 8.0                  # most interlines of paper put between the ink and its own staff
CORNER_NEAR = (0.3, 1.0)   # a corner move: interlines from the other system's staff
CORNER_OWN = (6.0, 9.0)    # ... and from its own staff, paper making up what the page lacks


def spare_rows(blank: np.ndarray, first: int, last: int) -> list[int]:
    """Blank rows of first..last that can go, each run keeping KEEP_PER_RUN, nearest the run's start first."""
    return [r for start, end in blank_runs(blank, first, last) for r in range(start, end + 1 - KEEP_PER_RUN)]


def drawn_distances(rng: np.random.Generator, corner: float, own_distance: int, interline: float) -> tuple[int, int]:
    """(rows from the moved ink to the other system's staff, paper rows to insert between it and its own staff);
    own_distance: rows from its own staff to it now."""
    if corner > 0 and rng.random() < corner:
        near = int(round(rng.uniform(*CORNER_NEAR) * interline))
        return near, max(0, int(round(rng.uniform(*CORNER_OWN) * interline)) - own_distance)
    near = int(round(rng.uniform(*NEAR) * interline))
    return near, int(round(rng.uniform(0, FAR) * interline))


def moved(rng: np.random.Generator, page: np.ndarray, owner: np.ndarray, bands: list[tuple[int, int]], k: int,
          class_ink: np.ndarray, interline: float,
          corner: float = 0.0) -> tuple[np.ndarray, np.ndarray, list[tuple[int, int]]] | None:
    """page, owner and bands with class ink in one of system k's gaps moved toward the other system; None when no
    gap of k holds class ink owned by either of its systems."""
    blank = ~(owner != 0).any(axis=1)
    choices = []
    for first, last in neighbour_gaps(bands, k):
        upper = next(j for j, (_, b) in enumerate(bands) if b == first - 1)
        lower = next(j for j, (t, _) in enumerate(bands) if t == last + 1)
        for owned_by, toward in ((upper, "down"), (lower, "up")):
            rows = np.nonzero((class_ink[first:last + 1] & (owner[first:last + 1] == owned_by + 1)).any(axis=1))[0]
            if len(rows):
                choices.append((first, last, int(rows[0]) + first, int(rows[-1]) + first, toward))
    if not choices:
        return None
    first, last, top, bottom, toward = choices[int(rng.integers(len(choices)))]
    if toward == "down":    # the upper system's ink, toward the lower staff (at last + 1)
        near, paper = drawn_distances(rng, corner, top - (first - 1), interline)
        delete = spare_rows(blank, bottom + 1, last)[:max(0, last + 1 - bottom - near)]
        paper_at = spare_rows(blank, first, top - 1)
    else:                   # the lower system's ink, toward the upper staff (at first - 1)
        near, paper = drawn_distances(rng, corner, (last + 1) - bottom, interline)
        delete = spare_rows(blank, first, top - 1)[:max(0, top - (first - 1) - near)]
        paper_at = spare_rows(blank, bottom + 1, last)
    inserts = {int(rng.choice(paper_at)): paper} if paper_at and paper else {}
    return reshaped(page, owner, bands, delete, inserts)


@dataclass(frozen=True)
class ClassMove:
    """train_crop.py's page-augment hook: with probability `chance`, the move for pages with a class mask in
    `masks`."""
    masks: Path
    chance: float
    interline: float
    corner: float = 0.0

    def has_class(self, path: Path) -> bool:
        return (self.masks / path.name).exists()

    def __call__(self, rng, path: Path, page, owner, bands, k):
        if rng.random() >= self.chance or not self.has_class(path):
            return page, owner, bands
        ink = load(self.masks / path.name)
        return moved(rng, page, owner, bands, k, ink, self.interline, self.corner) or (page, owner, bands)
