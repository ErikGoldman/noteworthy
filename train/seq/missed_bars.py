"""Bars a reading's voices miss, and a second reading's versions of them taken where they fill: the retry
seq_pages.best_readings makes (Solution Review "heavy single beam read as two", option D2 by bar, 2026-11-30).

A bar is missed when a voice with notes in it does not add up to the bar's length: the length written in
force, else what the system's measures suggest (lmx_tuplets.bars_in_force). Heller Op. 45 BNE p022 bar 11,
triplet eighths under a mottled heavy beam read as triplet 16ths, is one: voice 1 holds 2 quarters of 4.
The system is then read again with the reading checks (seq.bar_checks), given that length; a page that
writes no time signature otherwise reads with none in force, and the checks charge nothing. Only the
missed bars are taken from the second reading, and only where every voice there fills the bar: on dev,
taking whole systems cost more than it gained (pooled +0.135), taking such bars gained (-0.042).
"""
from __future__ import annotations

from fractions import Fraction

from .lmx_tuplets import Voice, bars_in_force, measure_spans, measures_of


def fills(voices: list[Voice], bar: Fraction | None) -> bool:
    """Every voice with notes adds up to the bar (a whole-bar rest aside), and there is one."""
    totals = [v.total() for v in voices if v.notes and not v.measure_rest]
    return bar is not None and bool(totals) and all(total == bar for total in totals)


def missed_bars(lmx: str, carried: Fraction | None) -> list[int]:
    """Indices of the reading's measures whose voices do not fill them. carried: the bar in force before it."""
    tokens = lmx.split()
    measures = measures_of(tokens)
    return [k for k, (voices, bar) in enumerate(zip(measures, bars_in_force(tokens, carried, measures)))
            if bar is not None and any(v.notes and not v.measure_rest for v in voices) and not fills(voices, bar)]


def bar_to_check(lmx: str, carried: Fraction | None, missed: list[int]) -> Fraction | None:
    """The bar length the second reading's checks hold it to (seq.bar_checks takes one per crop): the one in
    force where the reading has one, else what its measures suggest at its first missed bar."""
    tokens = lmx.split()
    return bars_in_force(tokens, carried, measures_of(tokens))[missed[0]]


def with_filled_bars(first: str, second: str, carried: Fraction | None, missed: list[int]) -> tuple[str, list[int]]:
    """The first reading with each missed bar replaced by the second reading's, where that one fills it; and
    which were replaced. Bars are matched by index, so a second reading with another number of bars gives none."""
    old, new = first.split(), second.split()
    old_spans, new_spans = measure_spans(old), measure_spans(new)
    if len(old_spans) != len(new_spans):
        return first, []
    new_measures = measures_of(new)
    bars = bars_in_force(new, carried, new_measures)
    taken = [k for k in missed if fills(new_measures[k], bars[k])]
    for k in reversed(taken):
        (start, end), (new_start, new_end) = old_spans[k], new_spans[k]
        old[start:end] = new[new_start:new_end]
    return " ".join(old), taken
