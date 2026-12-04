"""Strong accents drawn as a V below the note (Solution Review "strong accent drawn as V", option 2.1; MARKS.md
2026-12-01 15:40). French and German plates of about 1860-1910 (Heller Op. 45 by Lemoine, Op. 46) set a strong accent
by the stem rule: on a stem-up note it goes below, as a V under the note and under its staccato dot. Training's
sources place nearly every strong accent above (19 of 11,298 stem-up ones below), so the reader never sees the V.

Each strong accent on a stem-up note gets placement="below", which Verovio draws as SMuFL's articMarcatoBelow. Only
notes alone in their voice on that staff in the measure: with a second voice on the staff, the mark's side is set by
the voice, not the stem. The label carries no placement, so it does not change.

Option 2.1b, "dotted-rows" (MARKS.md 2026-12-03 07:50, approved for the full run that day): the same, and every beam-1
group holding a V note gets a staccato on each sounding note, the V note included, in drawing and label. That is
Heller's p041: a V under one dotted triplet eighth in a row of dotted ones, a look the sources rarely have (170 of
8,679 V-eligible strong accents) and that kept the reader from writing the V. A group is a run of beam-1 begin .. end
among one staff and voice's notes of a measure, chord members riding on their first note. Rests and grace notes are
never dotted; a V note outside any beamed group is left as 2.1 draws it.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from collections.abc import Callable

DOT_LIKE = ("staccato", "staccatissimo", "spiccato")

Event = list[ET.Element]  # a note and the <chord/> notes that follow it


def single_voice_staves(measure: ET.Element) -> set[str]:
    voices: dict[str, set[str]] = {}
    for note in measure.iter("note"):
        voices.setdefault(note.findtext("staff", "1"), set()).add(note.findtext("voice", "1"))
    return {staff for staff, v in voices.items() if len(v) == 1}


def stem_up_and_alone(note: ET.Element, alone: set[str]) -> bool:
    """Whether a strong accent on the note is drawn as a V: stem up, on a staff of `alone` (single_voice_staves)."""
    return note.findtext("stem") == "up" and note.findtext("staff", "1") in alone


def stem_up_strong_accents(part: ET.Element) -> list[ET.Element]:
    """The strong-accent marks of stem-up notes on a staff with one voice in their measure."""
    marks = []
    for measure in part.iter("measure"):
        alone = single_voice_staves(measure)
        for note in measure.iter("note"):
            if stem_up_and_alone(note, alone):
                marks += note.findall("notations/articulations/strong-accent")
    return marks


def strong_accents_below(part: ET.Element) -> int:
    """Places the part's stem-up strong accents below their notes, in place; returns how many. 0: the part has none,
    and is unchanged."""
    marks = stem_up_strong_accents(part)
    for mark in marks:
        mark.set("placement", "below")
    return len(marks)


def events(measure: ET.Element) -> list[Event]:
    """The measure's notes, each with its chord members; grace notes left out."""
    out: list[Event] = []
    for note in measure.iter("note"):
        if note.find("grace") is not None:
            continue
        if note.find("chord") is not None and out:
            out[-1].append(note)
        else:
            out.append([note])
    return out


def beamed_groups(measure: ET.Element) -> list[list[Event]]:
    """Each beam-1 group of the measure (one staff and voice, begin .. end), in order of their ends."""
    groups: list[list[Event]] = []
    open_group: dict[tuple[str, str], list[Event]] = {}
    for event in events(measure):
        head = event[0]
        key = (head.findtext("staff", "1"), head.findtext("voice", "1"))
        beam = next((b.text for b in head.findall("beam") if b.get("number", "1") == "1"), None)
        if beam == "begin":
            open_group[key] = [event]
        elif beam in ("continue", "end") and key in open_group:
            open_group[key].append(event)
            if beam == "end":
                groups.append(open_group.pop(key))
    return groups


def has_v(event: Event, alone: set[str]) -> bool:
    """Whether strong_accents_below draws a V on the note or chord."""
    return any(stem_up_and_alone(n, alone) and n.find("notations/articulations/strong-accent") is not None
               for n in event)


def add_staccato(event: Event) -> None:
    """A staccato on a sounding note or chord (on its first head) that has no dot-like mark on any head."""
    note = event[0]
    if note.find("rest") is not None or any(n.find(f"notations/articulations/{t}") is not None
                                            for n in event for t in DOT_LIKE):
        return
    notations = note.find("notations")
    if notations is None:
        notations = ET.SubElement(note, "notations")
    articulations = notations.find("articulations")
    if articulations is None:
        articulations = ET.SubElement(notations, "articulations")
    articulations.insert(0, ET.Element("staccato"))


def dot_v_rows(part: ET.Element) -> None:
    """Every beamed group holding a V note gets all its notes dotted, in place."""
    for measure in part.iter("measure"):
        alone = single_voice_staves(measure)
        for group in beamed_groups(measure):
            if any(has_v(e, alone) for e in group):
                for event in group:
                    add_staccato(event)


def strong_accents_below_in_dotted_rows(part: ET.Element) -> int:
    """strong_accents_below, then each V note's beamed group dotted (option 2.1b), in place; returns
    strong_accents_below's count. 0: no V, and the part is unchanged."""
    placed = strong_accents_below(part)
    if placed:
        dot_v_rows(part)
    return placed


# --v-accents' drawings, by name: each changes a part in place and returns its V count, 0 leaving it unchanged.
V_ACCENT_DRAWINGS: dict[str, Callable[[ET.Element], int]] = {
    "plain": strong_accents_below,
    "dotted-rows": strong_accents_below_in_dotted_rows,
}
