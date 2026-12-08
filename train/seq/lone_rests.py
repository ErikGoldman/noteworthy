"""The other voice's rests hidden beside lone notes, so that only stems name a lone stretch's voice (Solution Review
"lone notes voiced against their stems", option 2.1; Q4 pilot of 2026-12-07, put in the full run's mix by the user
2026-12-07; MULTI_VOICE.md 2026-12-07 17:10). Ported from scratch/2026-12-07_lone_notes_q4/build_lone.py.

Scans often leave out the rests of a voice that pauses while the other voice of its staff sounds alone; Verovio draws
them, and a drawn rest names the lone notes' voice by itself (Q2: it decides most lone stretches in training, and the
reader never fails beside one, Q1). Without it the reader must read the stems, and it files lone notes by where the
other voice starts (Heller Op. 47 p024 b20, MacDowell p015 b22, Polish 096 b3-b5). So, in the MusicXML before Verovio
draws it:
- a lone stretch is a maximal run of one voice's pitched notes, rests between them allowed, at whose onsets no note
  of the staff's other voice sounds; only staff-bars where exactly voices 1 and 2 (or 5 and 6) hold notes count;
- a candidate is a lone stretch beside which the other voice has a drawn rest, whose stems name its voice, and whose
  label follows them (the voice the stems make the upper one has the lower number):
    own    a beam group of the stretch is stemmed against its pitch default, which names the stretch's voice; mid-bar
           or at the bar end only (at the bar start the reader already reads it, Problem Review);
    other  the stretch's stems are all at their pitch default, and the other voice has a beam group in the bar
           stemmed against its pitch default, which names that voice;
- the other voice's drawn rests over every candidate stretch get print-object="no", in drawing and label alike.
A builder keeps a drawing only if it draws as intended (drawn_as_intended): the hidden copy's label is the plain one's
with print-object:no before some rests and nothing else, and its image is the plain one's less some ink. A hidden rest
that moves the layout (about half of them, Q4) drops the system.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from fractions import Fraction

import numpy as np

STEPS = {"C": 0, "D": 1, "E": 2, "F": 3, "G": 4, "A": 5, "B": 6}
MIDDLE_LINE = {"G2": 4 * 7 + 6, "F4": 3 * 7 + 1, "C3": 4 * 7 + 0, "C4": 3 * 7 + 5}  # diatonic index of a clef's middle line
VOICE_PAIRS = ({"1", "2"}, {"5", "6"})
GROUP_ENDS = ("end", "backward hook", "forward hook")
HIDDEN = "print-object:no"
INK = 128  # darker than this is ink, in the 0-255 raster
ADDED_INK_MAX = 0.01  # of the plain drawing's ink, the most the hidden one may add (anti-aliasing at a removed rest)


@dataclass
class Event:
    """One note, chord or rest of one voice in one measure: its <note> elements (chord members after the first)."""
    elements: list[ET.Element]
    onset: Fraction
    duration: Fraction
    voice: str
    staff: str
    rest: bool
    hidden: bool
    stem: str | None
    diatonic: list[int] = field(default_factory=list)

    @property
    def end(self) -> Fraction:
        return self.onset + self.duration


@dataclass(frozen=True)
class Candidate:
    form: str  # "own" or "other"
    bar: int
    staff: str
    voice: str
    position: str  # "start", "mid" or "end"
    rests: tuple[ET.Element, ...]


def diatonic(note: ET.Element) -> int | None:
    pitch = note.find("pitch")
    return None if pitch is None else int(pitch.findtext("octave")) * 7 + STEPS[pitch.findtext("step")]


def measure_events(measure: ET.Element) -> list[Event]:
    """The measure's notes and rests with their onsets; graces left out."""
    t, events, last = Fraction(0), [], None
    for el in measure:
        if el.tag == "backup":
            t -= Fraction(int(el.findtext("duration")))
        elif el.tag == "forward":
            t += Fraction(int(el.findtext("duration")))
        elif el.tag == "note" and el.find("grace") is None:
            d = diatonic(el)
            if el.find("chord") is not None and last is not None:
                last.elements.append(el)
                last.diatonic += [d] if d is not None else []
                continue
            duration = Fraction(int(el.findtext("duration") or 0))
            last = Event([el], t, duration, el.findtext("voice") or "1", el.findtext("staff") or "1",
                         el.find("rest") is not None, el.get("print-object") == "no", el.findtext("stem"),
                         [d] if d is not None else [])
            events.append(last)
            t += duration
    return events


def pitch_default_stem(heads: list[int], clef: str) -> str | None:
    """The stem direction engraving gives these heads by pitch alone: down when the farthest from the middle line is
    on or above it, up below; None when the middle line is unknown or the heads straddle it equally."""
    mid = MIDDLE_LINE.get(clef)
    if mid is None or not heads:
        return None
    above, below = max(heads) - mid, mid - min(heads)
    if above == below:
        return "down" if above == 0 else None
    return "down" if above > below else "up"


def beam_groups(events: list[Event]) -> list[list[Event]]:
    """The events split where their primary beam ends: a beamed group shares one stem, chosen for the group."""
    groups, current = [], []
    for e in events:
        current.append(e)
        primary = [b.text for b in e.elements[0].findall("beam") if b.get("number", "1") == "1"]
        if not primary or primary[0] in GROUP_ENDS:
            groups.append(current)
            current = []
    return groups + ([current] if current else [])


def majority(values: list[str | None]) -> str | None:
    counts: dict[str, int] = {}
    for v in values:
        if v:
            counts[v] = counts.get(v, 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: -kv[1])
    if not ranked or (len(ranked) > 1 and ranked[0][1] == ranked[1][1]):
        return None
    return ranked[0][0]


def against_default(events: list[Event], clef: str) -> str | None:
    """The stem direction of the events' beam groups stemmed against their pitch default, or None if none is."""
    directions = []
    for group in beam_groups(events):
        default = pitch_default_stem([d for e in group for d in e.diatonic], clef)
        stem = majority([e.stem for e in group])
        if default and stem and stem != default:
            directions.append(stem)
    return majority(directions)


def lone_stretches(voice: list[Event], other_sounding: list[Event]) -> list[list[Event]]:
    """Maximal runs of the voice's pitched events at whose onsets no event of other_sounding sounds."""
    runs, run = [], []
    for e in voice:
        if e.rest:
            continue
        if any(o.onset <= e.onset < o.end for o in other_sounding):
            runs += [run] if run else []
            run = []
        else:
            run.append(e)
    return runs + ([run] if run else [])


def position(stretch: list[Event], bar_end: Fraction) -> str:
    if stretch[0].onset == 0:
        return "start"
    return "end" if stretch[-1].end >= bar_end else "mid"


def stem_cue(stretch: list[Event], other_sounding: list[Event], clef: str) -> tuple[str, bool] | None:
    """The stems' cue for a lone stretch: its form ("own" or "other") and whether it makes the stretch's voice the
    upper one; None where the stems name neither voice."""
    own = against_default(stretch, clef)
    if own:
        return "own", own == "up"
    other = against_default(other_sounding, clef)
    if other:
        return "other", other == "down"
    return None


def follows_cue(voice: str, other_voice: str, stretch_upper: bool) -> bool:
    """Whether the voice numbers order the two voices as the cue does: the upper voice has the lower number."""
    return (int(voice) < int(other_voice)) == stretch_upper


def staff_bar_candidates(bar: int, staff: str, clef: str, events: list[Event]) -> list[Candidate]:
    by_voice: dict[str, list[Event]] = {}
    for e in events:
        if e.staff == staff:
            by_voice.setdefault(e.voice, []).append(e)
    with_notes = {v for v, es in by_voice.items() if any(not e.rest for e in es)}
    if with_notes not in VOICE_PAIRS:
        return []
    bar_end = max(e.end for e in events)
    found = []
    for voice in sorted(with_notes):
        (other,) = with_notes - {voice}
        other_sounding = [e for e in by_voice[other] if not e.rest]
        for stretch in lone_stretches(by_voice[voice], other_sounding):
            span = (stretch[0].onset, stretch[-1].end)
            rests = [e.elements[0] for e in by_voice[other]
                     if e.rest and not e.hidden and e.onset < span[1] and span[0] < e.end]
            cue = stem_cue(stretch, other_sounding, clef)
            pos = position(stretch, bar_end)
            if not rests or cue is None or not follows_cue(voice, other, cue[1]):
                continue
            if cue[0] == "own" and pos == "start":
                continue
            found.append(Candidate(cue[0], bar, staff, voice, pos, tuple(rests)))
    return found


def candidates(part: ET.Element) -> list[Candidate]:
    """Every candidate lone stretch of the part, in measure order."""
    clefs: dict[str, str] = {}
    found = []
    for bar, measure in enumerate(part.findall("measure")):
        for clef in measure.iter("clef"):
            clefs[clef.get("number", "1")] = (clef.findtext("sign") or "") + (clef.findtext("line") or "")
        events = measure_events(measure)
        if not events:
            continue
        for staff in ("1", "2"):
            found += staff_bar_candidates(bar, staff, clefs.get(staff, ""), events)
    return found


def hide_rests_beside_lone_notes(part: ET.Element) -> list[Candidate]:
    """Hides the other voice's drawn rests over every candidate stretch of the part (in place); returns the candidates."""
    found = candidates(part)
    for c in found:
        for rest in c.rests:
            rest.set("print-object", "no")
    return found


def only_rests_hidden(plain_lmx: str, hidden_lmx: str) -> bool:
    """Whether the hidden label is the plain one with print-object:no put before some rests, and nothing else."""
    plain, hidden = plain_lmx.split(), hidden_lmx.split()
    i = 0
    for k, token in enumerate(hidden):
        if i < len(plain) and token == plain[i]:
            i += 1
        elif token != HIDDEN or k + 1 >= len(hidden) or hidden[k + 1] != "rest":
            return False
    return i == len(plain) and len(hidden) > len(plain)


def only_ink_removed(plain: np.ndarray, hidden: np.ndarray) -> bool:
    """Whether the hidden drawing is the plain one less some ink (ADDED_INK_MAX of it may appear, anti-aliasing)."""
    if plain.shape != hidden.shape:
        return False
    plain_ink, hidden_ink = plain < INK, hidden < INK
    added = np.count_nonzero(hidden_ink & ~plain_ink)
    removed = np.count_nonzero(plain_ink & ~hidden_ink)
    return removed > 0 and added <= ADDED_INK_MAX * np.count_nonzero(plain_ink)


def drawn_as_intended(plain_lmx: str, plain_image: np.ndarray, hidden_lmx: str, hidden_image: np.ndarray) -> bool:
    return only_rests_hidden(plain_lmx, hidden_lmx) and only_ink_removed(plain_image, hidden_image)
