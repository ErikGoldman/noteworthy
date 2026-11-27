"""What a MuseScore-laid-out OLiMPiC system draws, bar by bar, and what it means (2026-11-26, the assembly test bed; MULTI_VOICE.md).

Drawn (the assembler's input): per staff, each drawn chord or rest with its x (as drawn by Verovio, or MuseScore's default-x; a chord's first note's),
its notes' pitches, its drawn length (type and dots; a tuplet's ratio only where its number is printed), stem direction, beam group, grace,
and a rest's height. Notes and rests with print-object="no", and forwards, are not drawn and not given.
Truth (to score against): each note's voice and onset in the bar, from the same file."""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

TYPES = {"breve": Fraction(8), "whole": Fraction(4), "half": Fraction(2), "quarter": Fraction(1), "eighth": Fraction(1, 2),
         "16th": Fraction(1, 4), "32nd": Fraction(1, 8), "64th": Fraction(1, 16)}


@dataclass
class Event:
    staff: str
    x: float
    rest: bool
    pitches: list[str]
    drawn: Fraction | None  # length as drawn: type, dots, a printed tuplet's ratio; None for a whole-bar rest
    hidden_ratio: Fraction | None  # the true ratio of an unprinted tuplet (truth, not given to the assembler)
    stem: str | None
    beam: int | None  # beam group id within the staff, None if not beamed
    grace: bool
    y: float | None
    accidentals: int = 0  # accidentals drawn on the chord's notes
    dots: int = 0
    # truth
    voice: str = ""
    onset: Fraction = Fraction(0)
    true_length: Fraction = Fraction(0)


@dataclass
class Bar:
    length: Fraction
    events: list[Event] = field(default_factory=list)


def pitch(note):
    p = note.find("pitch")
    if p is None:
        return None
    alter = {"1": "#", "-1": "b", "2": "##", "-2": "bb"}.get(p.findtext("alter", "0").split(".")[0], "")
    return p.findtext("step") + alter + p.findtext("octave")


def drawn_length(note, printed_ratio: Fraction | None) -> Fraction | None:
    t = note.findtext("type")
    if t is None:
        return None
    base = TYPES.get(t)
    if base is None:
        return None
    dots = len(note.findall("dot"))
    length = base * (2 - Fraction(1, 2 ** dots))
    return length * printed_ratio if printed_ratio else length


SYSTEM = re.compile(r"^p(\d+)-s(\d+)$")
METER_UNKNOWN: set[str] = set()  # systems given 4/4 because no time signature is printed in them or in an earlier system of their song


def bar_length_of(time) -> Fraction | None:
    """A <time>'s bar length in quarters, None if it does not give one."""
    if time is None or not time.findtext("beats") or not time.findtext("beat-type"):
        return None
    try:
        return Fraction(sum(int(b) for b in time.findtext("beats").split("+")) * 4, int(time.findtext("beat-type")))
    except ValueError:
        return None


@lru_cache(maxsize=None)
def meters_by_system(song_dir: str) -> dict[tuple[int, int], Fraction | None]:
    """Each system of a song (page, system) with the bar length in force at its end: OLiMPiC prints the time signature in a piece's first
    system and at changes only, so a later system's file has none and takes the one before it, as a reader of the page does."""
    systems = sorted((tuple(map(int, m.groups())), f) for f in Path(song_dir).glob("*.musicxml") if (m := SYSTEM.match(f.stem)))
    out, length = {}, None
    for key, f in systems:
        for time in ET.parse(f).getroot().iter("time"):
            length = bar_length_of(time) or length
        out[key] = length
    return out


def meter_at_start(path: str) -> Fraction:
    """The bar length in force where the system at `path` starts (its own time signature, if it prints one, overrides it as it is read):
    a `<stem>.meter` file beside it (written by whoever made the file from a label, the meter the reader is given), else the song's earlier
    systems. 4/4 where neither gives one, counted in METER_UNKNOWN."""
    p = Path(path)
    given = p.with_suffix(".meter")
    if given.exists():
        return Fraction(given.read_text().strip())
    m = SYSTEM.match(p.stem)
    if m:
        page, system = map(int, m.groups())
        earlier = [length for key, length in meters_by_system(str(p.parent)).items() if key < (page, system) and length is not None]
        if earlier:
            return earlier[-1]
    if bar_length_of(ET.parse(path).getroot().find("part/measure/attributes/time")) is None:
        METER_UNKNOWN.add(path)
    return Fraction(4)


def bars_of(path: str, xs: list[float | None] | None = None) -> list[Bar]:
    """The file's bars. xs: each note's and rest's x as drawn (seq.note_x.head_x on a Verovio render of the same file, every
    <note> in document order); without it, MuseScore's default-x (which rests lack)."""
    root = ET.parse(path).getroot()
    head = -1
    part = root.find("part")
    out, divisions, bar_len = [], 1, meter_at_start(path)
    shown: dict[str, bool] = {}  # tuplet number printed, per voice, while a tuplet is open
    for measure in part.findall("measure"):
        attrs = measure.find("attributes")
        if attrs is not None:
            if attrs.findtext("divisions"):
                divisions = int(attrs.findtext("divisions"))
            bar_len = bar_length_of(attrs.find("time")) or bar_len
        bar = Bar(bar_len)
        time = last = Fraction(0)
        beam_ids: dict[tuple, int] = {}
        next_beam = 0
        current: Event | None = None
        for el in measure:
            if el.tag in ("backup", "forward"):
                step = Fraction(int(el.findtext("duration", "0")), divisions)
                time += step if el.tag == "forward" else -step
                continue
            if el.tag != "note":
                continue
            head += 1
            chord = el.find("chord") is not None
            grace = el.find("grace") is not None
            voice, staff = el.findtext("voice", "1"), el.findtext("staff", "1")
            dur = Fraction(int(el.findtext("duration", "0")), divisions)
            onset = last if chord else time
            tm = el.find("time-modification")
            ratio = Fraction(int(tm.findtext("normal-notes")), int(tm.findtext("actual-notes"))) if tm is not None else None
            for tup in el.iter("tuplet"):
                if tup.get("type") == "start":
                    shown[voice] = tup.get("show-number", "actual") != "none"
            printed = ratio if (ratio and shown.get(voice, True)) else None
            hidden = ratio if (ratio and not printed) else None
            invisible = el.get("print-object") == "no"
            if chord and current is not None and not invisible:
                p = pitch(el)
                if p:
                    current.pitches.append(p)
                current.accidentals += el.find("accidental") is not None
            elif not chord:
                current = None
                if not invisible:
                    b = el.find("beam[@number='1']")
                    beam = None
                    if b is not None:
                        key = (staff, voice)
                        if b.text == "begin" or key not in beam_ids:
                            beam_ids[key] = next_beam; next_beam += 1
                        beam = beam_ids[key]
                    rest = el.find("rest") is not None
                    whole_bar = rest and (el.find("rest").get("measure") == "yes" or el.findtext("type") is None)
                    current = Event(staff, (xs[head] if xs[head] is not None else float("nan")) if xs is not None else float(el.get("default-x", "nan")), rest, [] if rest else [pitch(el)],
                                    None if whole_bar else drawn_length(el, printed), hidden, el.findtext("stem"), beam, grace,
                                    float(el.get("default-y")) if el.get("default-y") else None,
                                    int(el.find("accidental") is not None), len(el.findall("dot")), voice, onset, dur)
                    bar.events.append(current)
            if not chord and not grace:
                last = time
                time += dur
        out.append(bar)
    return out
