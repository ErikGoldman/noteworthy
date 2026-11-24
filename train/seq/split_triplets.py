"""Triplet figures split between the hands, numbers hidden, for the reader's worst multi-voice bars (2026-11-23).

Mendelssohn's Op. 38 and Op. 85 (Spec 5) write a triplet accompaniment as one beamed group whose notes stand on both
staves: the bass note on the lower staff, the rest on the upper, and no 3 drawn. The reader then marks half the group
as a triplet and writes the rest plain, or drops notes (EXPERIMENTS.md, "Why tuplets inside multi-voice bars fail").
Of 318,463 training crops, 288 hold such a group (0.09%): hiding numbers in existing pieces cannot supply them.

So triplet groups of PDMX pieces are split in the MusicXML before Verovio draws them: some of a group's notes are moved
to the other staff (a note's <staff>), so the group stays one voice and one beam across the staves. The label is
linearized from the same part, so it follows the print: the moved notes carry the other staff's token.

A group is split only if it is three single eighths or sixteenths of one voice under a 3:2 tuplet (no rests, grace
notes or chords: a chord moved whole would need its stems settled, and the figures that fail are single notes), on a
part with two staves. Which notes move is chosen per system, as a passage keeps one figure:
  first    the group's first note (the bass of the figure, as Op. 38 writes it)
  outer    its first and last notes
  low      its lowest note, from the upper staff down / its highest, from the lower staff up
A note moves only where it would stand at most two ledger lines off the other staff under the clef in force there
(seq.staff_place): a move by absolute pitch put notes 6-8 ledger lines out where the lower staff was in treble clef
or the upper in bass (the first build, 2026-11-23, *_split_triplets). Nor does a note that starts or ends a slur:
Verovio draws a slur between notes on different staves as a loop across the system (*_split_triplets_v2, 18% of
crops). This code builds *_split_triplets_v3.
"""
from __future__ import annotations

import random
import xml.etree.ElementTree as ET

from .staff_place import Clefs, fits_on, midi, placed_notes
from .tuplet_display import TupletGroup, tuplet_groups

PATTERNS = ("first", "outer", "low")
SPLIT_SHARE = 0.85            # of a system's eligible groups, the share split: a passage now and then keeps one whole
TYPES = {"eighth", "16th"}


def has_two_staves(part: ET.Element) -> bool:
    return any(s.text == "2" for s in part.iter("staves"))


def eligible(group: TupletGroup) -> bool:
    notes = group.notes
    if len(notes) != 3:
        return False
    for n in notes:
        ratio = (n.findtext("time-modification/actual-notes"), n.findtext("time-modification/normal-notes"))
        if (ratio != ("3", "2") or n.find("pitch") is None or n.find("rest") is not None
                or n.findtext("type") not in TYPES or n.findtext("staff") not in ("1", "2")):
            return False
    return len({n.findtext("staff") for n in notes}) == 1


def followed_by_chord(part: ET.Element) -> set[int]:
    """ids of notes that a chord's later note follows: the head of a chord."""
    heads = set()
    for measure in part.findall("measure"):
        notes = measure.findall("note")
        for a, b in zip(notes, notes[1:]):
            if b.find("chord") is not None:
                heads.add(id(a))
    return heads


def to_move(notes: list[ET.Element], pattern: str) -> list[ET.Element]:
    if pattern == "first":
        return [notes[0]]
    if pattern == "outer":
        return [notes[0], notes[2]]
    upper = notes[0].findtext("staff") == "1"
    return [min(notes, key=midi) if upper else max(notes, key=midi)]


def onsets(part: ET.Element) -> dict[int, int]:
    """Each note's onset in its measure, by id."""
    return {id(p.note): p.onset for measure in part.findall("measure") for p in placed_notes(measure)[0]}


def split_triplets(part: ET.Element, rng: random.Random) -> int:
    """Moves notes of the part's eligible triplet groups to the other staff, in place; returns how many groups."""
    if not has_two_staves(part):
        return 0
    pattern = rng.choice(PATTERNS)
    heads = followed_by_chord(part)
    clefs, onset_of = Clefs(part), onsets(part)
    split = 0
    for group in tuplet_groups(part):
        if not eligible(group) or any(id(n) in heads for n in group.notes) or rng.random() >= SPLIT_SHARE:
            continue
        other = "2" if group.notes[0].findtext("staff") == "1" else "1"
        moving = to_move(group.notes, pattern)
        if any(n.find("notations/slur") is not None for n in moving):
            continue
        if not all(fits_on(n, other, clefs, group.measure, onset_of[id(n)]) for n in moving):
            continue
        for n in moving:
            n.find("staff").text = other
            stem = n.find("stem")
            if stem is not None:
                n.remove(stem)  # the engraver settles a cross-staff stem
        split += 1
    return split
