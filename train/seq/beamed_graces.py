"""Grace notes inside a beamed group (Solution Review "grace note's flag count", key question (a), 2026-12-01).

Op. 67 p011 prints a slashed eighth grace between two notes of a sixteenth group, its stem running up into the
group's beams, and Op. 38 p008 a two-flag grace inside an eighth group. The reader writes the group's count for such a
grace even on clean renders (Problem Review cause 3.2), and training's graces almost all stand before a group, not
inside one. So graces are put inside beamed groups in the MusicXML before Verovio draws it, and the label, linearized
from the same part, holds them.

A grace figure (one grace, or two or three beamed together) goes before an inner note of a group, never its first.
Its value matches the next main note's beam count on half the figures and differs on the other half: the contrast
pilot (Q9), whose every grace differed from its neighbour, taught the reader the opposite bias. A single eighth is
slashed on SLASHED_EIGHTH of draws, as such graces mostly print.

Pitches are copied from the group's notes beside the figure, so the drawing needs no accidental: from the previous
main note always, from the next only where that note prints no accidental of its own (an accidental drawn after the
grace would alter the grace's pitch without showing it).
"""
from __future__ import annotations

import copy
import random
import xml.etree.ElementTree as ET

from .interlocking import beam_groups, heads

TYPE_OF_LEVELS = {1: "eighth", 2: "16th", 3: "32nd"}
FIGURE_SIZES = ((1, 0.6), (2, 0.3), (3, 0.1))  # graces in a figure, and how often
MATCHING_SHARE = 0.5  # of figures, the share whose value equals the next main note's beam count
SLASHED_EIGHTH = 0.7
MEASURE_SHARE = 0.5  # of a system's measures with a group, the share given a figure (at least one a system)
SMALLEST_GROUP = 3  # main notes in a group, so that it has an inner note with a beamed note on each side


def levels(note: ET.Element) -> int:
    return len(note.findall("beam"))


def inner_places(measure: ET.Element) -> list[list[ET.Element]]:
    """Each beamed group of the measure that can take a figure, as its heads: SMALLEST_GROUP or more pitched heads,
    each with one to three beam levels."""
    voices = sorted({n.findtext("voice", "1") for n in measure.findall("note")})
    out = []
    for voice in voices:
        for group in beam_groups(measure, voice):
            notes = heads(group)
            if (len(notes) >= SMALLEST_GROUP and all(n.find("pitch") is not None for n in notes)
                    and all(1 <= levels(n) <= max(TYPE_OF_LEVELS) for n in notes)):
                out.append(notes)
    return out


def figure_levels(main_levels: int, rng: random.Random) -> int:
    if rng.random() < MATCHING_SHARE:
        return main_levels
    return rng.choice([k for k in TYPE_OF_LEVELS if k != main_levels])


def grace_note(pitch: ET.Element, voice: str, staff: str | None, kind: str, slash: bool) -> ET.Element:
    note = ET.Element("note")
    grace = ET.SubElement(note, "grace")
    if slash:
        grace.set("slash", "yes")
    note.append(copy.deepcopy(pitch))
    ET.SubElement(note, "voice").text = voice
    ET.SubElement(note, "type").text = kind
    ET.SubElement(note, "stem").text = "up"
    if staff is not None:
        ET.SubElement(note, "staff").text = staff
    return note


def beamed_together(notes: list[ET.Element], count: int) -> None:
    for k, note in enumerate(notes):
        kind = "begin" if k == 0 else "end" if k == len(notes) - 1 else "continue"
        for number in range(1, count + 1):
            ET.SubElement(note, "beam", number=str(number)).text = kind


def figure(before: ET.Element, after: ET.Element, rng: random.Random) -> list[ET.Element]:
    """The grace notes to stand between two heads of a group, in order."""
    size = rng.choices([s for s, _ in FIGURE_SIZES], weights=[w for _, w in FIGURE_SIZES])[0]
    count = figure_levels(levels(after), rng)
    sources = [before] if after.find("accidental") is not None else [before, after]
    voice, staff = after.findtext("voice", "1"), after.findtext("staff")
    slash = size == 1 and count == 1 and rng.random() < SLASHED_EIGHTH
    notes = [grace_note(rng.choice(sources).find("pitch"), voice, staff, TYPE_OF_LEVELS[count], slash)
             for _ in range(size)]
    if size > 1:
        beamed_together(notes, count)
    return notes


def insert_figure(measure: ET.Element, group: list[ET.Element], rng: random.Random) -> None:
    k = rng.randrange(1, len(group))
    at = list(measure).index(group[k])
    for offset, note in enumerate(figure(group[k - 1], group[k], rng)):
        measure.insert(at + offset, note)


def graces_in_beamed_groups(part: ET.Element, rng: random.Random) -> int:
    """Puts grace figures inside beamed groups of the part's measures, in place (one group a chosen measure);
    returns how many. 0: no group can take one, and the part is unchanged."""
    candidates = [(m, places) for m in part.findall("measure") if (places := inner_places(m))]
    if not candidates:
        return 0
    chosen = [c for c in candidates if rng.random() < MEASURE_SHARE] or [rng.choice(candidates)]
    for measure, places in chosen:
        insert_figure(measure, rng.choice(places), rng)
    return len(chosen)
