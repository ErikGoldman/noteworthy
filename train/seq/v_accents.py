"""Strong accents drawn as a V below the note (Solution Review "strong accent drawn as V", option 2.1; MARKS.md
2026-12-01 15:40). French and German plates of about 1860-1910 (Heller Op. 45 by Lemoine, Op. 46) set a strong accent
by the stem rule: on a stem-up note it goes below, as a V under the note and under its staccato dot. Training's
sources place nearly every strong accent above (19 of 11,298 stem-up ones below), so the reader never sees the V.

Each strong accent on a stem-up note gets placement="below", which Verovio draws as SMuFL's articMarcatoBelow. Only
notes alone in their voice on that staff in the measure: with a second voice on the staff, the mark's side is set by
the voice, not the stem. The label carries no placement, so it does not change.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET


def single_voice_staves(measure: ET.Element) -> set[str]:
    voices: dict[str, set[str]] = {}
    for note in measure.iter("note"):
        voices.setdefault(note.findtext("staff", "1"), set()).add(note.findtext("voice", "1"))
    return {staff for staff, v in voices.items() if len(v) == 1}


def stem_up_strong_accents(part: ET.Element) -> list[ET.Element]:
    """The strong-accent marks of stem-up notes on a staff with one voice in their measure."""
    marks = []
    for measure in part.iter("measure"):
        alone = single_voice_staves(measure)
        for note in measure.iter("note"):
            if note.findtext("stem") == "up" and note.findtext("staff", "1") in alone:
                marks += note.findall("notations/articulations/strong-accent")
    return marks


def strong_accents_below(part: ET.Element) -> int:
    """Places the part's stem-up strong accents below their notes, in place; returns how many. 0: the part has none,
    and is unchanged."""
    marks = stem_up_strong_accents(part)
    for mark in marks:
        mark.set("placement", "below")
    return len(marks)
