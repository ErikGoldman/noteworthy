"""A lower-staff chord's top heads drawn on the upper staff, on the chord's one stem (Solution Review "cross-staff
figures and notes", option A1, approved 2026-12-08; scratch/2026-12-08_sr_cross_staff and _a0_render_repro).

Prints often draw the top heads of a left-hand chord on the treble staff, on the same stem as the heads left on the bass
staff: Polish 062 b12 beams such chords below the bass staff, stems down, after rests. MusicXML writes it as one chord
whose notes carry different <staff> values; the linearizer writes the moved heads `chord X staff:1`. Training never
showed the figure (0 draws in the 1207 mix), and in the A0 renders the default reader dropped 72% of those treble heads
while reading the same heads right once the bass heads were gone.

A candidate group: a beamed group of one voice on the lower staff (bass clef under a treble clef), every member a drawn
pitched note or chord on that staff, the voice the only one drawing notes on the lower staff in the measure, one voice
drawing notes or rests on the upper staff, and at least one chord whose heads from MOVED_FROM (middle C) up may move.
They move all together or not at all, so that every head on the upper staff lies above every head left below (the eye
check of the first full build found chords drawn upside down across the staves where only some moved): only where the
chord's first note (the one carrying its beam and stem) lies below MOVED_FROM, and every upper-staff note sounding with
the chord lies at least CLEARANCE_STEPS above each of them. Moving sets the head's <staff> to 1 and gives it an id
Verovio keeps, turns every stem of the group down, so that the beam lies under the bass staff as in the print, and
turns the upper staff's stems in that measure up, away from the moved heads (eye check of the first slice: an upper
voice stemmed down hung its stems among them, and a second upper voice set its own heads in their row). A drawing is
used only where Verovio drew every moved head nearer the upper staff than the lower one, found by its id as
cross_staff_rests finds a moved rest.
"""
from __future__ import annotations

import copy
import xml.etree.ElementTree as ET
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from fractions import Fraction

import numpy as np

from seq.cross_staff_rests import glyph_centre_row
from seq.shared_heads import TimedNote, divisions_by_measure, timed_notes
from seq.staff_positions import Staves

STEPS = "CDEFGAB"
MOVED_FROM = 4 * 7  # diatonic number of C4
CLEARANCE_STEPS = 4  # a fifth: closer, the moved heads stack into the upper chord as one column, which prints avoid
ID_PREFIX = "xschord"
TREBLE, BASS = ("G", "2"), ("F", "4")


def diatonic(pitch: tuple[str, int]) -> int:
    return pitch[1] * 7 + STEPS.index(pitch[0])


@dataclass(frozen=True)
class Chord:
    notes: list[TimedNote]  # in written order; the first carries the beam and stem
    divisions: int

    @property
    def onset(self) -> Fraction:
        return self.notes[0].onset

    @property
    def end(self) -> Fraction:
        return self.onset + Fraction(self.notes[0].duration, self.divisions)


@dataclass(frozen=True)
class MovedGroup:
    chords: list[Chord]
    moved: list[TimedNote]  # the heads that go to the upper staff
    upper: list[TimedNote]  # the upper staff's notes in the measure
    voice_has_rests: bool  # the print's shape: the voice rests in the measure besides


def clefs_by_measure(part: ET.Element) -> list[dict[str, tuple[str, str]] | None]:
    """Each measure's clefs by staff number at its start; None where a clef changes after its first note."""
    out, clefs = [], {}
    for measure in part.findall("measure"):
        start, changed_inside, seen_note = dict(clefs), False, False
        for child in measure:
            if child.tag == "note":
                seen_note = True
            for clef in child.findall("clef") if child.tag == "attributes" else ():
                clefs[clef.get("number", "1")] = (clef.findtext("sign"), clef.findtext("line"))
                if seen_note:
                    changed_inside = True
                else:
                    start[clef.get("number", "1")] = clefs[clef.get("number", "1")]
        out.append(None if changed_inside else start)
    return out


def is_drawn(note: ET.Element) -> bool:
    return note.get("print-object") != "no" and note.find("cue") is None


def chords(notes: list[TimedNote], divisions: int) -> list[Chord]:
    out: list[list[TimedNote]] = []
    for n in notes:
        if n.element.find("chord") is not None and out:
            out[-1].append(n)
        else:
            out.append([n])
    return [Chord(c, divisions) for c in out]


def beam_groups(voice_chords: list[Chord]) -> Iterator[list[Chord]]:
    """Runs of chords joined by their first note's beam 1, begin to end."""
    group: list[Chord] = []
    for chord in voice_chords:
        beam = chord.notes[0].element.findtext("beam[@number='1']")
        if beam == "begin":
            group = [chord]
        elif beam in ("continue", "end") and group:
            group.append(chord)
            if beam == "end":
                yield group
                group = []
        else:
            group = []


def sounds_with(note: TimedNote, chord: Chord) -> bool:
    return note.onset < chord.end and chord.onset < note.onset + Fraction(note.duration, chord.divisions)


def movable_heads(chord: Chord, upper: list[TimedNote]) -> list[TimedNote]:
    """The chord's heads from MOVED_FROM up, all of them or none (see the module's docstring)."""
    high = [n for n in chord.notes if diatonic(n.pitch) >= MOVED_FROM]
    sounding = [u for u in upper if sounds_with(u, chord)]
    if not high or chord.notes[0] in high:
        return []
    if any(diatonic(u.pitch) - diatonic(n.pitch) < CLEARANCE_STEPS for u in sounding for n in high):
        return []
    return high


def measure_groups(measure: ET.Element, divisions: int) -> list[MovedGroup]:
    notes = timed_notes(measure, divisions)
    lower = [n for n in notes if n.staff == "2" and is_drawn(n.element)]
    if len({n.voice for n in lower}) != 1:
        return []
    voice = lower[0].voice
    voice_notes = [n for n in notes if n.voice == voice]
    if any(n.staff != "2" or not is_drawn(n.element) for n in voice_notes):
        return []
    upper = [n for n in notes if n.staff == "1" and is_drawn(n.element)]
    upper_voices = {n.findtext("voice", "1") for n in measure.findall("note")
                    if n.findtext("staff", "1") == "1" and is_drawn(n) and n.find("grace") is None}
    if len(upper_voices) > 1:
        return []
    rests = any(n.findtext("voice") == voice and n.find("rest") is not None and is_drawn(n)
                for n in measure.findall("note"))
    out = []
    for group in beam_groups(chords(voice_notes, divisions)):
        moved = [h for chord in group for h in movable_heads(chord, upper)]
        if moved:
            out.append(MovedGroup(group, moved, upper, rests))
    return out


def candidates(part: ET.Element) -> list[MovedGroup]:
    """Every candidate group of the part, in document order (see the module's docstring)."""
    out = []
    for measure, divisions, clefs in zip(part.findall("measure"), divisions_by_measure(part), clefs_by_measure(part)):
        if clefs is not None and clefs.get("1") == TREBLE and clefs.get("2") == BASS:
            out.extend(measure_groups(measure, divisions))
    return out


def set_stem(note: ET.Element, direction: str, add: bool) -> None:
    """Turns the note's stem to direction; add: give it one if it has none (a chord's first note). A note drawn without
    a stem (stem none, or a whole note) keeps it so."""
    stem = note.find("stem")
    if (stem is None and not add) or (stem is not None and stem.text not in ("up", "down")) \
            or note.findtext("type") in ("whole", "breve"):
        return
    if stem is None:
        stem = ET.Element("stem")
        # MusicXML's order: stem after time-modification, accidental, dot, type; before notehead, staff, beam.
        anchor = next((note.find(t) for t in ("notehead", "staff", "beam", "notations") if note.find(t) is not None),
                      None)
        note.insert(list(note).index(anchor) if anchor is not None else len(note), stem)
    stem.text = direction


def with_heads_moved(part: ET.Element) -> tuple[ET.Element, list[str], list[MovedGroup]]:
    """A copy of the part with every candidate group's movable heads on the upper staff and its stems down; the moved
    heads' ids (Verovio keeps them), and the groups (on the copy)."""
    moved_part = copy.deepcopy(part)
    groups = candidates(moved_part)
    ids = []
    for group in groups:
        for chord in group.chords:
            for k, n in enumerate(chord.notes):
                set_stem(n.element, "down", add=k == 0)
        for n in group.upper:
            set_stem(n.element, "up", add=n.element.find("chord") is None)
        for head in group.moved:
            head.element.set("id", f"{ID_PREFIX}{len(ids)}")
            head.element.find("staff").text = "1"
            ids.append(head.element.get("id"))
    return moved_part, ids, groups


def head_staff_distances(svg: bytes, origin_row: int, staves: Staves, head_id: str,
                         rasterize: Callable[[bytes], np.ndarray], full: np.ndarray) -> tuple[float, float] | None:
    """The moved head's glyph centre's distance from the upper and the lower staff's centre, in interlines; None if
    its glyph is not found (cross_staff_rests.glyph_centre_row)."""
    row = glyph_centre_row(svg, full, head_id, rasterize)
    if row is None:
        return None
    return tuple(float(abs(row - origin_row - centre) / staves.interline) for centre in staves.centres[:2])


def all_heads_above(svg: bytes, origin_row: int, staves: Staves, head_ids: list[str],
                    rasterize: Callable[[bytes], np.ndarray]) -> bool:
    """Whether Verovio drew every moved head nearer the upper staff than the lower one."""
    full = rasterize(svg)
    for head_id in head_ids:
        distances = head_staff_distances(svg, origin_row, staves, head_id, rasterize, full)
        if distances is None or distances[0] >= distances[1]:
            return False
    return True
