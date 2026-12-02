"""Class pull, a training augmentation for the learned crop (train_crop.py --pull-pedal): one class of mark, such
as the Ped. row printed under a system's bass staff, is moved toward the neighbouring system by deleting blank rows
between the mark and the neighbour's staff, until it sits a random 1-4 interlines from that staff. The dev pages'
Ped. rows sit 2.5-3.9 interlines above the next system; Verovio never puts one nearer than 3 and usually 13, so the
network gives such a row to the lower system (Problem Review "the learned crop E still crops 27% of edges wrong",
cause 3.6). gap_squeeze.py moves marks at random; this moves the class the dev pages get wrong, every time it is
there.

As in gap_squeeze.py, only rows with no ink at all are deleted and each run of them keeps a row, so no mark is cut
or merged and every pixel keeps its owner.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from gap_squeeze import KEEP_PER_RUN, blank_runs, neighbour_gaps, reshaped
from render_class_masks import load

NEAREST, FARTHEST = 1.0, 4.0   # interlines from the class's ink to the neighbour's staff after the pull


def class_extent(class_ink: np.ndarray, owner: np.ndarray, gap: tuple[int, int]) -> tuple[int, int, int] | None:
    """(owner id, first row, last row) of the class ink inside `gap`; None when it has none or two systems' (then
    which way to pull is not clear)."""
    first, last = gap
    ink = class_ink[first:last + 1] & (owner[first:last + 1] != 0)
    rows = np.nonzero(ink.any(axis=1))[0]
    if len(rows) == 0:
        return None
    owners = np.unique(owner[first:last + 1][ink])
    if len(owners) != 1:
        return None
    return int(owners[0]), first + int(rows[0]), first + int(rows[-1])


def rows_to_delete(rng: np.random.Generator, blank: np.ndarray, part: tuple[int, int], count: int) -> list[int]:
    """`count` spare blank rows of `part` (fewer when it has fewer), each run keeping KEEP_PER_RUN."""
    spare = [r for start, end in blank_runs(blank, *part) for r in range(start + KEEP_PER_RUN, end + 1)]
    if count <= 0 or not spare:
        return []
    return sorted(rng.choice(spare, size=min(count, len(spare)), replace=False).tolist())


def pulled(rng: np.random.Generator, page: np.ndarray, owner: np.ndarray, bands: list[tuple[int, int]], k: int,
           class_ink: np.ndarray, chance: float,
           interline: float) -> tuple[np.ndarray, np.ndarray, list[tuple[int, int]]]:
    """page, owner and bands with the class's ink in each of system k's gaps pulled toward the system it does not
    belong to, with probability `chance` per gap."""
    blank = ~(owner != 0).any(axis=1)
    delete: list[int] = []
    for gap in neighbour_gaps(bands, k):
        extent = class_extent(class_ink, owner, gap)
        if extent is None or rng.random() >= chance:
            continue
        owner_id, first, last = extent
        owner_band = bands[owner_id - 1]
        if owner_band[1] < gap[0]:          # the class hangs under its system: pull it down
            part, distance = (last + 1, gap[1]), gap[1] + 1 - last
        else:                               # it sits over its system: pull it up
            part, distance = (gap[0], first - 1), first - (gap[0] - 1)
        target = rng.uniform(NEAREST, FARTHEST) * interline
        delete += rows_to_delete(rng, blank, part, int(round(distance - target)))
    if not delete:
        return page, owner, bands
    return reshaped(page, owner, bands, delete, {})


@dataclass(frozen=True)
class ClassPull:
    """train_crop.py's hook: the pull for pages whose class masks (render_class_masks.py) are in `masks`."""
    masks: Path
    chance: float
    interline: float

    def __call__(self, rng, path: Path, page, owner, bands, k):
        mask = self.masks / path.name
        if not mask.exists():
            return page, owner, bands
        return pulled(rng, page, owner, bands, k, load(mask), self.chance, self.interline)
