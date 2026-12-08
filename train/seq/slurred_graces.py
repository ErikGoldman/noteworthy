"""Graces slurred into either voice of a two-voice staff-bar (Solution Review "reader groups against the print", option
2.1; Q12 (a) rebuild of 2026-12-07, put in the full run's mix by the user 2026-12-07; MULTI_VOICE.md and MARKS.md
2026-12-07). Ported from scratch/2026-12-07_graces_rebuild/slurred_graces.py, unchanged but for SHAPES, now written
here.

BSG p008 and p191 print a grace slurred to the lower voice's note while the upper voice's note starts on the same beat;
Op. 38 p021 prints one slurred to the upper voice from far below, nearer the other voice. The reader files such graces
by voice order, and training holds about 231 per pass of the mix (Q11). So, in the MusicXML before Verovio draws it:
- a place is a pitched head of one of the staff's first two voices that starts with a pitched head of the other, at
  the bar start or mid-bar, in a measure whose two voices fill the same time (an overfilled voice draws wrongly);
- the figure goes before that head in its voice, slurred to it, so only the slur and the stems
  tie it to its voice: the upper and lower voice are drawn as often (LOWER_SHARE), and the grace stands nearer the
  other voice's note as often as nearer its own (NEAR_OTHER_SHARE);
- the figure's shape (notes, type, slash) is drawn from SHAPES, the slurred grace figures of training's real scores
  (scratch/2026-12-07_graces_rebuild/mix_table.py's target_mix.json): the Q12 pilot's own mix taught wrong flag
  counts and slashes. Only single graces are ever slashed: Verovio draws no slash on beamed graces, so a figure of
  two or more notes is labelled as drawn, unslashed (seq.grace_slash, which the builder applies to every label);
- its notes step into the chosen pitch; pitches are spelled by the key signature, and a letter on which any note at or
  before the grace's onset prints an accidental (any staff, any octave) is never used, so the drawing, which prints
  none, is certainly the label's pitch. A place is spellable only when the longest figure's letters all are, and the
  shape is drawn after that test, so the loss does not depend on the shape and the drawn mix stays SHAPES' mix.
A system takes a grace in MEASURE_SHARE of its measures with a place, at least one; a system with no place is left
unchanged (0 returned).
"""
from __future__ import annotations

import random
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

from seq.beamed_graces import beamed_together, grace_note
from seq.grace_figures import STEPS, fifths_in_force, key_alter

MEASURE_SHARE = 0.5
LOWER_SHARE = 0.5  # of graces, those put in the staff's second voice
NEAR_OTHER_SHARE = 0.5  # of graces, those nearer the other voice's note than their own principal
BEAMS = {"eighth": 1, "16th": 2, "32nd": 3}
FARTHEST = 14  # diatonic steps between a grace and its principal, at most
SLUR_NUMBERS = [str(n) for n in range(1, 7)]


@dataclass(frozen=True)
class Shape:
    notes: int
    kind: str
    slash: bool

    @property
    def key(self) -> str:
        return f"{self.notes}:{self.kind}{'/' if self.slash else ''}"

    @staticmethod
    def parse(key: str) -> Shape:
        notes, rest = key.split(":")
        return Shape(int(notes), rest.rstrip("/"), rest.endswith("/"))


# Training's natural slurred grace figures (pdmx, beams, round, marks, musescore at weight 1, OLiMPiC written v2 at 2),
# a beamed figure's slash dropped as Verovio draws none; the order is the pilot's, and the draws depend on it.
SHAPES = {Shape.parse(k): w for k, w in {
    "1:eighth/": 3325, "2:16th": 1014, "1:eighth": 335, "3:16th": 297, "1:16th": 263, "4:16th": 204, "3:32nd": 125,
    "2:32nd": 85, "4:32nd": 40, "2:eighth": 35, "1:32nd": 19, "1:32nd/": 5, "4:eighth": 5, "3:eighth": 4}.items()}
LONGEST = max(s.notes for s in SHAPES)


@dataclass
class Counts:
    graces: int = 0  # grace notes (a figure of n counts n)
    figures: int = 0
    unspellable: int = 0
    by: dict[str, int] = field(default_factory=dict)  # "start"/"mid", "lower"/"upper", "near_own"/"near_other", "shape K"

    def add(self, notes: int, *keys: str) -> None:
        self.graces += notes
        self.figures += 1
        for k in keys:
            self.by[k] = self.by.get(k, 0) + 1


@dataclass
class Head:
    note: ET.Element
    staff: str
    voice: str
    onset: int


def placed(measure: ET.Element) -> list[Head]:
    """Every note of the measure with its onset in divisions (MusicXML's own clock); chord members take their head's."""
    out, time, last_onset = [], 0, 0
    for child in measure:
        if child.tag == "backup":
            time -= int(child.findtext("duration", "0"))
        elif child.tag == "forward":
            time += int(child.findtext("duration", "0"))
        elif child.tag == "note":
            grace, chord = child.find("grace") is not None, child.find("chord") is not None
            onset = last_onset if chord else time
            out.append(Head(child, child.findtext("staff", "1"), child.findtext("voice", "1"), onset))
            if not grace and not chord:
                last_onset, time = time, time + int(child.findtext("duration", "0"))
    return out


def sounding(n: ET.Element) -> bool:
    return n.find("pitch") is not None and n.find("grace") is None and n.get("print-object") != "no"


def index_of(pitch: ET.Element) -> int:
    return int(pitch.findtext("octave")) * 7 + STEPS.index(pitch.findtext("step"))


def voice_ends(heads: list[Head], staff: str) -> dict[str, int]:
    ends: dict[str, int] = {}
    for h in heads:
        if h.staff == staff and h.note.find("grace") is None and h.note.find("chord") is None:
            ends[h.voice] = max(ends.get(h.voice, 0), h.onset + int(h.note.findtext("duration", "0")))
    return ends


def places(measure: ET.Element) -> list[tuple[Head, list[Head], bool]]:
    """(principal, the other voice's pitched heads at its onset, whether the principal is in the staff's second
    voice) for each head that can take a slurred grace."""
    heads = placed(measure)
    out = []
    for staff in sorted({h.staff for h in heads}):
        order = []
        for h in heads:
            if h.staff == staff and sounding(h.note) and h.voice not in order:
                order.append(h.voice)
        if len(order) < 2:
            continue
        ends = voice_ends(heads, staff)
        if ends.get(order[0]) != ends.get(order[1]):
            continue  # a voice over- or underfilled against the other
        notes = list(measure)
        for h in heads:
            if (h.staff != staff or h.voice not in order[:2] or not sounding(h.note) or h.note.find("chord") is not None
                    or h.note.find("notations/slur") is not None or h.note.find("tie[@type='stop']") is not None):
                continue
            at = notes.index(h.note)
            if at > 0 and notes[at - 1].tag == "note" and notes[at - 1].find("grace") is not None:
                continue
            other = order[1] if h.voice == order[0] else order[0]
            partners = [o for o in heads if o.staff == staff and o.voice == other and o.onset == h.onset
                        and sounding(o.note)]
            if partners:
                out.append((h, partners, h.voice == order[1]))
    return out


def blocked_letters(measure: ET.Element, onset: int) -> set[str]:
    """Letters on which a note at or before the onset prints an accidental (any staff, any octave)."""
    return {h.note.findtext("pitch/step") for h in placed(measure)
            if h.onset <= onset and h.note.find("accidental") is not None and h.note.find("pitch") is not None}


def spelled(k: int, fifths: int) -> ET.Element:
    pitch = ET.Element("pitch")
    ET.SubElement(pitch, "step").text = STEPS[k % 7]
    if alter := key_alter(STEPS[k % 7], fifths):
        ET.SubElement(pitch, "alter").text = str(alter)
    ET.SubElement(pitch, "octave").text = str(k // 7)
    return pitch


def chosen_index(p: int, o: int, near_other: bool, rng: random.Random) -> int | None:
    """The grace's diatonic index: near its principal p (the same pitch, or a step away from the other voice's o), or
    nearer o than p (at o or a step either side of it), within FARTHEST of p. None when o is too close to tell apart."""
    side = 1 if o > p else -1
    if abs(o - p) < 2:
        return None
    if not near_other:
        return p if rng.random() < 0.5 else p - side
    candidates = [k for k in (o - 1, o, o + 1) if abs(k - o) < abs(k - p) and 0 < abs(k - p) <= FARTHEST]
    return rng.choice(candidates) if candidates else None


def unused_slur_number(part: ET.Element) -> str | None:
    used = {s.get("number", "1") for s in part.iter("slur")}
    return next((n for n in SLUR_NUMBERS if n not in used), None)


def add_slur(note: ET.Element, kind: str, number: str) -> None:
    notations = note.find("notations")
    if notations is None:
        notations = ET.SubElement(note, "notations")
    ET.SubElement(notations, "slur", {"type": kind, "number": number})


def run_into(k: int, p: int, notes: int, rng: random.Random) -> list[int]:
    """Diatonic indices of a figure of `notes` stepping into k, from the side away from its principal p."""
    step = 1 if k < p else -1 if k > p else rng.choice((1, -1))
    return [k - step * (notes - 1 - j) for j in range(notes)]


def add_grace(measure: ET.Element, principal: Head, partners: list[Head], fifths: int, number: str,
              rng: random.Random, counts: Counts, lower: bool) -> None:
    p = index_of(principal.note.find("pitch"))
    o = min((index_of(h.note.find("pitch")) for h in partners), key=lambda k: abs(k - p))
    near_other = rng.random() < NEAR_OTHER_SHARE
    k = chosen_index(p, o, near_other, rng)
    if k is None:
        counts.unspellable += 1
        return
    longest = run_into(k, p, LONGEST, rng)
    if min(longest) <= 0 or blocked_letters(measure, principal.onset) & {STEPS[i % 7] for i in longest}:
        counts.unspellable += 1
        return
    shape = rng.choices(list(SHAPES), weights=list(SHAPES.values()))[0]
    graces = [grace_note(spelled(i, fifths), principal.voice, principal.note.findtext("staff"), shape.kind, shape.slash)
              for i in longest[LONGEST - shape.notes:]]
    if shape.notes > 1:
        beamed_together(graces, BEAMS[shape.kind])
    add_slur(graces[0], "start", number)
    add_slur(principal.note, "stop", number)
    at = list(measure).index(principal.note)
    for offset, g in enumerate(graces):
        measure.insert(at + offset, g)
    counts.add(len(graces), "start" if principal.onset == 0 else "mid", "lower" if lower else "upper",
               "near_other" if near_other else "near_own", f"shape {shape.key}")


def slurred_graces(part: ET.Element, rng: random.Random) -> Counts:
    """Puts slurred graces before heads of either voice in some measures of the part, in place."""
    counts = Counts()
    number = unused_slur_number(part)
    if number is None:
        return counts
    keys = fifths_in_force(part)
    candidates = [(m, measure, ps) for m, measure in enumerate(part.findall("measure"))
                  if keys[m] is not None and (ps := places(measure))]
    if not candidates:
        return counts
    chosen = [c for c in candidates if rng.random() < MEASURE_SHARE] or [rng.choice(candidates)]
    for m, measure, ps in chosen:
        wanted_lower, at_start = rng.random() < LOWER_SHARE, rng.random() < 0.5
        mine = [p for p in ps if p[2] == wanted_lower] or ps
        timed = [p for p in mine if (p[0].onset == 0) == at_start] or mine
        h, partners, lower = rng.choice(timed)
        add_grace(measure, h, partners, keys[m], number, rng, counts, lower)
    return counts
