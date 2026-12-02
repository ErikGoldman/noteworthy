"""Class moves, a training augmentation for the learned crop (train_crop.py --class-moves): the Problem Review's render
reproduction as training data. On a page with ink of the chosen classes (render_class_masks.py; fingering, tempo
and directions text for causes 3.3 and 3.5), some of that ink in one of the training system's gaps, whichever system
owns it, is brought to a random 0.3-4 interlines from the other system's staff, and up to 8 interlines of paper go
between it and its own staff. Dev pages put
fingering 0.7 interlines under the neighbour and 7.9 above its own staff, Ped. rows 3.3 from the neighbour; Verovio
never does, and the generic gap squeeze (gap_squeeze.py) makes that placement too rarely to learn it. class_pull.py
(cause 3.6) pulls one class toward the neighbour only; this also pushes the ink away from its own staff, which the
fingering reproduction needs, and moves either system's ink.

As in the squeeze, only blank rows are deleted (each run keeps one) and inserted rows are paper, so the labels stay
exact.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from gap_squeeze import KEEP_PER_RUN, blank_runs, neighbour_gaps, reshaped
from render_class_masks import load

NEAR = (0.3, 4.0)   # interlines from the other system's staff the moved ink is brought to
FAR = 8.0           # most interlines of paper put between the ink and its own staff


def spare_rows(blank: np.ndarray, first: int, last: int) -> list[int]:
    """Blank rows of first..last that can go, each run keeping KEEP_PER_RUN, nearest the run's start first."""
    return [r for start, end in blank_runs(blank, first, last) for r in range(start, end + 1 - KEEP_PER_RUN)]


def moved(rng: np.random.Generator, page: np.ndarray, owner: np.ndarray, bands: list[tuple[int, int]], k: int,
          class_ink: np.ndarray, interline: float) -> tuple[np.ndarray, np.ndarray, list[tuple[int, int]]] | None:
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
    near = int(round(rng.uniform(*NEAR) * interline))
    far = int(round(rng.uniform(0, FAR) * interline))
    if toward == "down":    # the upper system's ink, toward the lower staff (at last + 1)
        delete = spare_rows(blank, bottom + 1, last)[:max(0, last + 1 - bottom - near)]
        paper_at = spare_rows(blank, first, top - 1)
    else:                   # the lower system's ink, toward the upper staff (at first - 1)
        delete = spare_rows(blank, first, top - 1)[:max(0, top - (first - 1) - near)]
        paper_at = spare_rows(blank, bottom + 1, last)
    inserts = {int(rng.choice(paper_at)): far} if paper_at and far else {}
    return reshaped(page, owner, bands, delete, inserts)


@dataclass(frozen=True)
class ClassMove:
    """train_crop.py's hook: with probability `chance`, the move for pages with class masks in any of `masks`."""
    masks: tuple[Path, ...]
    chance: float
    interline: float

    def class_ink(self, path: Path) -> np.ndarray | None:
        inks = [load(d / path.name) for d in self.masks if (d / path.name).exists()]
        return np.logical_or.reduce(inks) if inks else None

    def has_class(self, path: Path) -> bool:
        return any((d / path.name).exists() for d in self.masks)

    def __call__(self, rng, path: Path, page, owner, bands, k):
        if rng.random() >= self.chance or (ink := self.class_ink(path)) is None:
            return page, owner, bands
        return moved(rng, page, owner, bands, k, ink, self.interline) or (page, owner, bands)
