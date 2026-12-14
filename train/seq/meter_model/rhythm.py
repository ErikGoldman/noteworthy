"""Rhythm values and the rhythm prior's units.

A unit is an event's kind, base value, dots and tuplet ratio, or a whole tuplet group of equal values, since a group's
notes come together: a unigram of single events charged each note of a hidden triplet as if drawn alone."""
from __future__ import annotations

from fractions import Fraction

LENGTH = {"maxima": 32, "long": 16, "breve": 8, "whole": 4, "half": 2, "quarter": 1, "eighth": Fraction(1, 2),
          "16th": Fraction(1, 4), "32nd": Fraction(1, 8), "64th": Fraction(1, 16), "128th": Fraction(1, 32),
          "256th": Fraction(1, 64)}
TICKS = 960            # per quarter: exact for halvings to 1/64 and ratios of 3 and 5
LONGEST = 16           # quarters: the longest bar the prior's renewal sums reach
GROUP_SIZE = {"3in2": 3, "5in4": 5, "6in4": 6}


def duration(base: str, dots: int, ratio: str | None) -> Fraction:
    d = Fraction(LENGTH.get(base, 1)) * (2 - Fraction(1, 2 ** dots))
    if ratio:
        actual, normal = ratio.split("in")
        d *= Fraction(int(normal), int(actual))
    return d


def ev_duration(e) -> Fraction:
    return duration(e.base, e.dots, e.ratio)


def rhythm_key(kind: str, base: str, dots: int, ratio: str | None) -> str:
    return f"{kind} {base} {dots} {ratio or '-'}"


def is_group(unit: str) -> bool:
    return unit.startswith("group ")


def units(events) -> list[str]:
    """The events as prior units. A group's members' kinds are not in its unit: group_member_kinds lists them."""
    return [u for u, _ in units_with_members(events)]


def group_member_kinds(events) -> list[str]:
    """The kind (note, rest) of every event inside a group unit: a group unit says nothing about them, and left
    uncharged, six eighths of rests and notes cost less as two hidden triplets than as themselves."""
    return [kind for _, kinds in units_with_members(events) for kind in kinds]


def units_with_members(events) -> list[tuple[str, list[str]]]:
    out, i = [], 0
    while i < len(events):
        e = events[i]
        size = GROUP_SIZE.get(e.ratio or "", 0)
        run = events[i:i + size]
        if size and len(run) == size and all((x.base, x.dots, x.ratio) == (e.base, e.dots, e.ratio) for x in run):
            out.append((f"group {e.base} {e.dots} {e.ratio}", [x.kind for x in run]))
            i += size
        else:
            out.append((rhythm_key(e.kind, e.base, e.dots, e.ratio), []))
            i += 1
    return out


def unit_duration(unit: str) -> Fraction:
    kind, base, dots, ratio = unit.split()
    one = duration(base, int(dots), None if ratio == "-" else ratio)
    return one * GROUP_SIZE[ratio] if kind == "group" else one
