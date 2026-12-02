"""Grace figures before and inside beamed groups, balanced by full-size look-alikes (grace Solution Review Q21,
2026-12-02): the revision of seq.beamed_graces after its pilot (Q16).

Q16's builder fixed Op. 67 p011's graces inside a sixteenth group but, on Spec 5, the reader wrote 61 graces gold
lacks, 46 of them in Op. 38 p006-p007: full-size cross-staff sixteenth triplets broken 3 + 1 + 2, whose short beamed
pairs it read as grace figures. It also read Czerny Op. 821 p023's four-note 32nd figures as sixteenths; that builder
drew at most three graces and put a figure in half of every system's measures. So here:
- a figure holds one to four graces, and figures of several graces are often 32nds (FIGURE_SIZES, VALUE_WEIGHTS);
- it goes before a group's first note on BEFORE_SHARE of draws (as most print has it), else before an inner note;
- its pitches step toward the next main note, spelled by the key signature, where nothing earlier in the measure
  prints an accidental on that letter (so the drawing, which prints none, is certainly the label's pitch);
- measures take a figure on FIGURE_SHARE, and as many again take a full-size look-alike: one group's notes beamed in
  parts, a short run of one to four notes set apart by its beams, labelled as the main notes they are. No system is
  forced to take a figure.
Everything is changed in the MusicXML before Verovio draws it, so the label, linearized from the same part, follows.
"""
from __future__ import annotations

import random
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

from .beamed_graces import SLASHED_EIGHTH, TYPE_OF_LEVELS, beamed_together, grace_note, levels
from .broken_beams import chord_of
from .interlocking import beam_groups, heads

FIGURE_SIZES = ((1, 0.4), (2, 0.2), (3, 0.15), (4, 0.25))  # graces in a figure, and how often
# Beam levels of a figure by its size: a lone grace is mostly an eighth, a run mostly 16ths or 32nds (Czerny p023).
VALUE_WEIGHTS = {1: ((1, 0.5), (2, 0.3), (3, 0.2)), 2: ((1, 0.1), (2, 0.45), (3, 0.45))}
BEFORE_SHARE = 0.5  # of figures, those before a group's first note rather than an inner one
FIGURE_SHARE = 0.25  # of measures with a group, those given a grace figure
LOOKALIKE_SHARE = 0.25  # of measures with a group, those given a full-size look-alike instead
LONGEST_LOOKALIKE = 4  # notes in a look-alike's run, as in the longest figure
STEPS = "CDEFGAB"
SHARPS, FLATS = "FCGDAEB", "BEADGCF"


@dataclass
class Counts:
    """What a part took; `unspellable` counts figures given up because no pitch could be spelled for certain."""
    figures: int = 0
    lookalikes: int = 0
    unspellable: int = 0
    sizes: dict[int, int] = field(default_factory=dict)


def key_alter(step: str, fifths: int) -> int:
    if fifths > 0:
        return int(step in SHARPS[:fifths])
    return -int(step in FLATS[:-fifths])


def fifths_in_force(part: ET.Element) -> dict[int, int | None]:
    """Each measure's key signature by index; None where a key changes after the measure's first note, so that its
    notes' spelling is not certain."""
    out, fifths = {}, 0
    for m, measure in enumerate(part.findall("measure")):
        seen_note, changed_late = False, False
        for child in measure:
            if child.tag == "note":
                seen_note = True
            elif child.tag == "attributes" and child.find("key/fifths") is not None:
                fifths = int(child.findtext("key/fifths"))
                changed_late |= seen_note
        out[m] = None if changed_late else fifths
    return out


def letters_with_accidentals(measure: ET.Element, before: ET.Element) -> set[str]:
    """Letters that a note before `before` in the measure prints an accidental on (any staff or octave)."""
    out = set()
    for n in measure.findall("note"):
        if n is before:
            break
        if n.find("accidental") is not None and n.find("pitch") is not None:
            out.add(n.findtext("pitch/step"))
    return out


def stepped_pitches(target: ET.Element, size: int, fifths: int, blocked: set[str], rng: random.Random
                    ) -> list[ET.Element] | None:
    """`size` pitches stepping toward the target from above or below, the last a step from it, each spelled by the
    key signature; None when a letter is blocked by an earlier accidental."""
    index = int(target.findtext("octave")) * 7 + STEPS.index(target.findtext("step"))
    side = rng.choice((1, -1))
    out = []
    for distance in range(size, 0, -1):
        k = index + side * distance
        step, octave = STEPS[k % 7], k // 7
        if step in blocked:
            return None
        pitch = ET.Element("pitch")
        ET.SubElement(pitch, "step").text = step
        if alter := key_alter(step, fifths):
            ET.SubElement(pitch, "alter").text = str(alter)
        ET.SubElement(pitch, "octave").text = str(octave)
        out.append(pitch)
    return out


def figure_value(size: int, rng: random.Random) -> int:
    weights = VALUE_WEIGHTS[min(size, 2)]
    return rng.choices([v for v, _ in weights], weights=[w for _, w in weights])[0]


def insert_figure(measure: ET.Element, group: list[ET.Element], fifths: int, rng: random.Random) -> int | None:
    """Puts a figure before the first or an inner note of the group; returns its size, or None if unspellable."""
    notes = heads(group)
    after = notes[0] if rng.random() < BEFORE_SHARE else notes[rng.randrange(1, len(notes))]
    size = rng.choices([s for s, _ in FIGURE_SIZES], weights=[w for _, w in FIGURE_SIZES])[0]
    pitches = stepped_pitches(after.find("pitch"), size, fifths, letters_with_accidentals(measure, after), rng)
    if pitches is None:
        return None
    count = figure_value(size, rng)
    slash = size == 1 and count == 1 and rng.random() < SLASHED_EIGHTH
    voice, staff = after.findtext("voice", "1"), after.findtext("staff")
    figure = [grace_note(p, voice, staff, TYPE_OF_LEVELS[count], slash) for p in pitches]
    if size > 1:
        beamed_together(figure, count)
    at = list(measure).index(after)
    for offset, note in enumerate(figure):
        measure.insert(at + offset, note)
    return size


def rebeam(part_heads: list[ET.Element], group: list[ET.Element]) -> None:
    """Beams the heads (and their chords) together on every level they carry; a lone head loses its beams and is
    drawn with flags."""
    for k, head in enumerate(part_heads):
        kind = "begin" if k == 0 else "end" if k == len(part_heads) - 1 else "continue"
        for n in chord_of(head, group):
            for beam in n.findall("beam"):
                if len(part_heads) == 1:
                    n.remove(beam)
                else:
                    beam.text = kind


def set_apart(group: list[ET.Element], rng: random.Random) -> None:
    """The look-alike: a run of one to LONGEST_LOOKALIKE of the group's notes beamed apart from the rest."""
    notes = heads(group)
    size = rng.randint(1, min(LONGEST_LOOKALIKE, len(notes) - 1))
    start = rng.randrange(0, len(notes) - size + 1)
    for run in (notes[:start], notes[start:start + size], notes[start + size:]):
        if run:
            rebeam(run, group)


def even_groups(measure: ET.Element) -> list[list[ET.Element]]:
    """The measure's groups that can take a figure or a look-alike: three or more pitched heads, all with the same
    one to three beam levels (so a group beamed in parts keeps every level whole)."""
    out = []
    for voice in sorted({n.findtext("voice", "1") for n in measure.findall("note")}):
        for group in beam_groups(measure, voice):
            notes = heads(group)
            if (len(notes) >= 3 and all(n.find("pitch") is not None for n in notes)
                    and len({levels(n) for n in notes}) == 1 and 1 <= levels(notes[0]) <= max(TYPE_OF_LEVELS)):
                out.append(group)
    return out


def grace_figures(part: ET.Element, rng: random.Random) -> Counts:
    """Puts grace figures in some measures' groups and full-size look-alikes in others, in place."""
    counts = Counts()
    keys = fifths_in_force(part)
    for m, measure in enumerate(part.findall("measure")):
        groups = even_groups(measure)
        if not groups:
            continue
        draw = rng.random()
        if draw < FIGURE_SHARE:
            group = rng.choice(groups)
            size = None if keys[m] is None else insert_figure(measure, group, keys[m], rng)
            if size is None:
                counts.unspellable += 1
            else:
                counts.figures += 1
                counts.sizes[size] = counts.sizes.get(size, 0) + 1
        elif FIGURE_SHARE <= draw < FIGURE_SHARE + LOOKALIKE_SHARE:
            set_apart(rng.choice(groups), rng)
            counts.lookalikes += 1
    return counts
