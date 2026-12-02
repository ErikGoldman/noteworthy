"""Where the reader's crop of each two-staff system starts and ends on its page: the crop is page rows [top, bottom).

Two ways to choose them, each a `page_rows(pages, systems) -> [(top, bottom) of each system]`:
  learned_crop.LearnedRows  the default since 2026-12-01 (Solution Review "system crops", option E): a network says
                            which ink is the system's, and the rows move out past all of it
  EmptiestRows              the crop before that, kept for comparison (seq_pages.py --crop emptiest): the row with
                            least ink within MARGIN_INTERLINES of the outer staff line, toward the middle of the gap
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import numpy as np

MARGIN_INTERLINES = 7.0     # how far from the staves EmptiestRows may reach for high notes
INK = 128                   # grey below which a page pixel is ink


@dataclass(frozen=True)
class SystemGaps:
    """A system's place between its neighbours, in pixels of its page."""
    il: float          # interline
    first: float       # the top staff's top line
    last: float        # the bottom staff's bottom line
    above: float       # the neighbour above's bottom line, 0 on the page's first system
    below: float       # the neighbour below's top line, the page height on its last


def system_gaps(system, above: float, below: float) -> SystemGaps:
    """system: a seq_pages.SystemCrop; above and below as in SystemGaps."""
    il = (system.bottom_staff[1] - system.bottom_staff[0]) / 4 * system.scale
    return SystemGaps(il, system.top_staff[0] * system.scale, system.bottom_staff[1] * system.scale, above, below)


def gaps_on_pages(pages: list[np.ndarray], systems: list) -> list[SystemGaps]:
    """Each system's gaps, its neighbours being the systems before and after it on the same page."""
    out = []
    for i, system in enumerate(systems):
        page = pages[system.page - 1]
        same_page = lambda k: 0 <= k < len(systems) and systems[k].page == system.page
        above = systems[i - 1].bottom_staff[1] * system.scale if same_page(i - 1) else 0.0
        below = systems[i + 1].top_staff[0] * system.scale if same_page(i + 1) else float(page.shape[0])
        out.append(system_gaps(system, above, below))
    return out


def emptiest_row(page: np.ndarray, start: float, end: float, aim: float | None = None,
                 cost: np.ndarray | None = None) -> int:
    """The row with least ink (plus `cost`, per page row) between two heights, nearest `aim` (the middle unless given)
    among equals: notes can reach far from their staff, so no fixed distance separates two systems."""
    rows = np.arange(max(0, int(start)), min(page.shape[0], int(end) + 1))
    if len(rows) == 0:
        return max(0, min(page.shape[0], int(start)))
    ink = (page[rows] < INK).sum(axis=1).astype(np.int64)
    if cost is not None:
        ink = ink + cost[rows]
    candidates = rows[ink == ink.min()]
    aim = (start + end) / 2 if aim is None else aim
    return int(candidates[np.abs(candidates - aim).argmin()])


def emptiest_rows(page: np.ndarray, g: SystemGaps) -> tuple[int, int]:
    reach = MARGIN_INTERLINES * g.il
    # Between two systems, aim at the middle of the whole gap, not of the reach: an 8va line
    # sits high above its staff, and the reach's middle cuts it off (Polish 023).
    top = emptiest_row(page, max(g.above, g.first - reach), g.first, (g.above + g.first) / 2 if g.above else None)
    bottom = emptiest_row(page, g.last, min(g.below, g.last + reach),
                          (g.last + g.below) / 2 if g.below < page.shape[0] else None)
    return top, bottom


class Cropping(Protocol):
    def page_rows(self, pages: list[np.ndarray], systems: list) -> list[tuple[int, int]]:
        """(top, bottom) of each system; neighbours are the systems before and after it on its page."""


class EmptiestRows:
    def page_rows(self, pages: list[np.ndarray], systems: list) -> list[tuple[int, int]]:
        return [emptiest_rows(pages[x.page - 1], g) for x, g in zip(systems, gaps_on_pages(pages, systems))]
