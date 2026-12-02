"""Second beams broken inside a group (Solution Review "inner beam breaks not read", option 2.2; MARKS.md 2026-12-01
07:20). Op. 46 pp. 016-017 and Heller BNE pp. 019-020 print a group of sixteenths under one primary beam with its
second beam broken inside it: 2+2, 3+3 sextuplets, 2+3 after a rest, 4+4 over two beats. Training's sources almost
never do, and the reader writes such groups whole.

A group of one voice whose second beam runs over all its notes is split at the middle of the beats it spans. Only
simple meters (beat-type 2 or 4), and only where each side keeps two or more notes, so that no side becomes a hook.
Half of a system's breakable groups are broken, at least one. The change is made in the MusicXML before Verovio draws
it, so the label, linearized from the same part, follows the drawing.
"""
from __future__ import annotations

import random
import xml.etree.ElementTree as ET

from .interlocking import beam_groups, divisions_in_force, heads
from .staff_place import placed_notes

BREAK_SHARE = 0.5  # of a system's breakable groups; at least one is broken
SMALLEST_GROUP = 4  # heads, so that each side of the break keeps two


def simple_meters_only(part: ET.Element) -> bool:
    return all(t.text in ("2", "4") for t in part.iter("beat-type"))


def second_beam(note: ET.Element) -> str | None:
    beam = note.find("beam[@number='2']")
    return None if beam is None else beam.text


def break_point(group_heads: list[ET.Element], onsets: dict[int, int], quarter: int) -> int | None:
    """The index of the first head after the break, or None where the group cannot break: its second beam must run
    unbroken over every head, and a head must start at the middle of the beats the group spans, two or more heads
    from either end."""
    if [second_beam(n) for n in group_heads] != ["begin"] + ["continue"] * (len(group_heads) - 2) + ["end"]:
        return None
    start = onsets[id(group_heads[0])]
    end = onsets[id(group_heads[-1])] + int(group_heads[-1].findtext("duration", "0"))
    first_beat, last_beat = start // quarter * quarter, -(-end // quarter) * quarter
    if (first_beat + last_beat) % 2:
        return None
    middle = (first_beat + last_beat) // 2
    k = next((i for i, n in enumerate(group_heads) if onsets[id(n)] == middle), None)
    return k if k is not None and 2 <= k <= len(group_heads) - 2 else None


def breakable_groups(part: ET.Element) -> list[tuple[list[ET.Element], int]]:
    """Every (group, break index into its heads) of the part, in order."""
    if not simple_meters_only(part):
        return []
    divisions = divisions_in_force(part)
    out = []
    for m, measure in enumerate(part.findall("measure")):
        onsets = {id(p.note): p.onset for p in placed_notes(measure)[0]}
        for voice in sorted({n.findtext("voice", "1") for n in measure.findall("note")}):
            for group in beam_groups(measure, voice):
                group_heads = heads(group)
                k = break_point(group_heads, onsets, divisions[m]) if len(group_heads) >= SMALLEST_GROUP else None
                if k is not None:
                    out.append((group, k))
    return out


def chord_of(head: ET.Element, group: list[ET.Element]) -> list[ET.Element]:
    """The head and the chord notes written after it."""
    chord = [head]
    for n in group[group.index(head) + 1:]:
        if n.find("chord") is None:
            break
        chord.append(n)
    return chord


def set_second_beam(head: ET.Element, group: list[ET.Element], kind: str) -> None:
    """The level-2 beam of the head's chord, on each note that carries one."""
    for n in chord_of(head, group):
        beam = n.find("beam[@number='2']")
        if beam is not None:
            beam.text = kind


def broken_second_beams(part: ET.Element, rng: random.Random) -> int:
    """Breaks the second beam of some of the part's groups, in place; returns how many. 0: no group can break, and
    the part is unchanged."""
    groups = breakable_groups(part)
    if not groups:
        return 0
    chosen = [g for g in groups if rng.random() < BREAK_SHARE] or [rng.choice(groups)]
    for group, k in chosen:
        group_heads = heads(group)
        set_second_beam(group_heads[k - 1], group, "end")
        set_second_beam(group_heads[k], group, "begin")
    return len(chosen)
