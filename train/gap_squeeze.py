"""Gap squeeze, a training augmentation for the learned crop (train_crop.py --squeeze, through the GapSqueeze hook): the blank rows on one side
of a random row in the gap between two systems are mostly deleted, so the marks on the other side end up close to
the far system's staff while keeping their owner. Verovio keeps every mark near its own staff and about 4 interlines
or more from the next system, so without this the network learns to give a mark to the nearer staff (Problem Review
"the learned crop E still crops 27% of edges wrong", causes 3.3, 3.5, 3.6).

With a stretch (train_crop.py --stretch), blank rows are also inserted at a random blank row of the gap's other
part, so the moved marks can also end up far from their own staff (the dev pages' fingering sits 0.7 interlines under
the neighbour and 7.9 above its own staff; the squeeze alone never shows that).

Only rows with no ink at all are deleted, each run of them keeps at least one row, and inserted rows are paper, so no
mark is cut or merged with another and every pixel keeps its owner: the labels stay exact.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

KEEP_PER_RUN = 1  # blank rows each run keeps, so marks on either side of it never touch


def neighbour_gaps(bands: list[tuple[int, int]], k: int) -> list[tuple[int, int]]:
    """System k's gaps to the systems right above and below it: (first, last) blank-or-mark rows between the staff
    bands, in page rows."""
    top, bottom = bands[k]
    above = [b for _, b in bands if b < top]
    below = [t for t, _ in bands if t > bottom]
    gaps = []
    if above:
        gaps.append((max(above) + 1, top - 1))
    if below:
        gaps.append((bottom + 1, min(below) - 1))
    return [(a, b) for a, b in gaps if b > a]


def blank_runs(blank: np.ndarray, first: int, last: int) -> list[tuple[int, int]]:
    """Runs (start, end inclusive) of True in blank[first..last]."""
    runs, start = [], None
    for r in range(first, last + 1):
        if blank[r] and start is None:
            start = r
        elif not blank[r] and start is not None:
            runs.append((start, r - 1))
            start = None
    if start is not None:
        runs.append((start, last))
    return runs


def split_gap(rng: np.random.Generator, gap: tuple[int, int]) -> tuple[tuple[int, int], tuple[int, int]]:
    """The gap cut at a random row into the part to squeeze and the other part, each (first, last)."""
    first, last = gap
    split = int(rng.integers(first, last + 1))
    above, below = (first, split), (split, last)
    return (above, below) if rng.random() < 0.5 else (below, above)


def rows_to_delete(rng: np.random.Generator, blank: np.ndarray, part: tuple[int, int]) -> list[int]:
    """A random share of the spare rows of each blank run in `part`. Which rows of a blank run go does not matter;
    the run only gets shorter."""
    share = float(rng.uniform(0.5, 1.0))
    rows = []
    for start, end in blank_runs(blank, *part):
        spare = end - start + 1 - KEEP_PER_RUN
        rows += range(start, start + int(round(share * spare)))
    return rows


def insertion(rng: np.random.Generator, blank: np.ndarray, part: tuple[int, int], most: int) -> tuple[int, int] | None:
    """(row, count): up to `most` paper rows to insert before a random blank row of `part`; None when it has none."""
    rows = [r for start, end in blank_runs(blank, *part) for r in range(start, end + 1)]
    if not rows or most <= 0:
        return None
    return int(rng.choice(rows)), int(rng.integers(0, most + 1))


def reshaped(page: np.ndarray, owner: np.ndarray, bands: list[tuple[int, int]], delete: list[int],
             inserts: dict[int, int]) -> tuple[np.ndarray, np.ndarray, list[tuple[int, int]]]:
    """Rows `delete` removed and inserts[row] paper rows put before each row, bands following their rows."""
    source, new_row = [], np.zeros(page.shape[0], np.int64)
    deleted = set(delete)
    for r in range(page.shape[0]):
        source += [-1] * inserts.get(r, 0)
        new_row[r] = len(source)
        if r not in deleted:
            source.append(r)
    source = np.array(source)
    paper = source < 0
    new_page = page[np.maximum(source, 0)]
    new_page[paper] = 255
    new_owner = owner[np.maximum(source, 0)]
    new_owner[paper] = 0
    return new_page, new_owner, [(int(new_row[t]), int(new_row[b])) for t, b in bands]


def squeezed(rng: np.random.Generator, page: np.ndarray, owner: np.ndarray, bands: list[tuple[int, int]], k: int,
             chance: float, stretch: int = 0) -> tuple[np.ndarray, np.ndarray, list[tuple[int, int]]]:
    """page, owner and every system's band with each of system k's gaps squeezed with probability `chance`, and
    up to `stretch` paper rows inserted in the gap's other part when it is."""
    blank = ~(owner != 0).any(axis=1)
    delete: list[int] = []
    inserts: dict[int, int] = {}
    for gap in neighbour_gaps(bands, k):
        if rng.random() < chance:
            squeeze, other = split_gap(rng, gap)
            delete += rows_to_delete(rng, blank, squeeze)
            if (insert := insertion(rng, blank, other, stretch)) is not None:
                inserts[insert[0]] = inserts.get(insert[0], 0) + insert[1]
    if not delete and not any(inserts.values()):
        return page, owner, bands
    return reshaped(page, owner, bands, delete, inserts)


@dataclass(frozen=True)
class GapSqueeze:
    """train_crop.py's page-augment hook: system k's gaps squeezed with probability `chance` each, with up to
    `stretch` paper rows in the other part."""
    chance: float
    stretch: int = 0

    def __call__(self, rng, path, page, owner, bands, k):
        return squeezed(rng, page, owner, bands, k, self.chance, self.stretch)
