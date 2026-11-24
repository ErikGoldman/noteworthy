"""Where a note would stand on a staff, under the clef in force there (2026-11-23), for builders that move notes from
one staff to the other (seq.split_triplets, seq.interlocking).

A move decided by absolute pitch (to the lower staff up to D4) put notes 6-8 ledger lines out wherever the lower
staff was in treble clef or the upper in bass, as no engraver writes them. So a move is decided by the note's place
on the target staff under that staff's clef at the note's onset: a note may stand at most MAX_LEDGERS ledger lines
above or below it.

Positions count diatonic steps from the staff's bottom line (0) to its top line (8). A clef change takes effect from
its onset in its measure; a part's clefs are read in time order per staff, whatever voice order the measure is
written in (a staff-2 clef written after a backup applies from where it stands in time).
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass

MAX_LEDGERS = 2
STEPS = "CDEFGAB"
SEMITONES = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
CLEF_PITCH = {"G": ("G", 4), "F": ("F", 3), "C": ("C", 4)}  # the pitch on the clef's line


@dataclass
class Placed:
    note: ET.Element
    onset: int


def midi(note: ET.Element) -> int:
    pitch = note.find("pitch")
    return (12 * (int(pitch.findtext("octave")) + 1) + SEMITONES[pitch.findtext("step")]
            + int(float(pitch.findtext("alter", "0"))))


def diatonic(step: str, octave: int) -> int:
    return 7 * octave + STEPS.index(step)


def placed_notes(measure: ET.Element) -> tuple[list[Placed], int]:
    """The measure's notes with their onsets (chord notes at their chord's, grace notes taking no time), and where its
    last element leaves the cursor."""
    cursor = last = 0
    out = []
    for child in measure:
        if child.tag == "backup":
            cursor -= int(child.findtext("duration", "0"))
        elif child.tag == "forward":
            cursor += int(child.findtext("duration", "0"))
        elif child.tag == "note":
            if child.find("chord") is not None:
                out.append(Placed(child, last))
                continue
            out.append(Placed(child, cursor))
            if child.find("grace") is None:
                last = cursor
                cursor += int(child.findtext("duration", "0"))
    return out, cursor


def clef_onsets(measure: ET.Element) -> list[tuple[int, ET.Element]]:
    """The measure's clef elements with the onsets where they stand."""
    cursor, last_advance, out = 0, 0, []
    for child in measure:
        if child.tag == "backup":
            cursor -= int(child.findtext("duration", "0"))
        elif child.tag == "forward":
            cursor += int(child.findtext("duration", "0"))
        elif child.tag == "attributes":
            out.extend((cursor, clef) for clef in child.findall("clef"))
        elif child.tag == "note" and child.find("chord") is None and child.find("grace") is None:
            cursor += int(child.findtext("duration", "0"))
    return out


class Clefs:
    """The clef in force on each staff at any (measure, onset) of a part."""

    def __init__(self, part: ET.Element):
        self.changes: dict[str, list[tuple[tuple[int, int], ET.Element]]] = {}
        for k, measure in enumerate(part.findall("measure")):
            for onset, clef in clef_onsets(measure):
                self.changes.setdefault(clef.get("number", "1"), []).append(((k, onset), clef))
        for changes in self.changes.values():
            changes.sort(key=lambda c: c[0])

    def at(self, staff: str, measure: int, onset: int) -> ET.Element | None:
        found = None
        for when, clef in self.changes.get(staff, []):
            if when > (measure, onset):
                break
            found = clef
        return found


def position(note: ET.Element, clef: ET.Element) -> int | None:
    """The note's place on a staff of this clef, in diatonic steps from its bottom line; None for a clef that places
    no pitch (percussion, TAB) or a note without one."""
    sign, line = clef.findtext("sign"), clef.findtext("line")
    pitch = note.find("pitch")
    if sign not in CLEF_PITCH or pitch is None:
        return None
    step, octave = CLEF_PITCH[sign]
    octave += int(clef.findtext("clef-octave-change", "0"))
    line = int(line) if line else {"G": 2, "F": 4, "C": 3}[sign]
    return diatonic(pitch.findtext("step"), int(pitch.findtext("octave"))) - diatonic(step, octave) + 2 * (line - 1)


def ledger_lines(place: int) -> int:
    """Ledger lines a note at this place needs: the staff's lines are places 0, 2, ... 8."""
    return (place - 8) // 2 if place > 8 else (-place) // 2 if place < 0 else 0


def fits_on(note: ET.Element, staff: str, clefs: Clefs, measure: int, onset: int) -> bool:
    """Whether the note would stand at most MAX_LEDGERS ledger lines off the staff under its clef there."""
    clef = clefs.at(staff, measure, onset)
    place = None if clef is None else position(note, clef)
    return place is not None and ledger_lines(place) <= MAX_LEDGERS
