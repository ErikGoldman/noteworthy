"""One printed notehead serving two voices of different lengths (Solution Review "one notehead shared by two voices",
option 2.8, adopted 2026-12-05; pilot Q14, MULTI_VOICE.md 2026-12-04 13:45).

Where an open note (half, whole, breve) and a filled note of another voice share a staff, onset and pitch, plates
print one open head carrying both stems. Verovio draws two heads side by side, so training never shows the figure.
short_notes_headless gives the filled note a head of none, so its stem hangs from the open head; the label is
unchanged.
stems_turned turns the long note's chord and the short voice's stems in that bar over (Heller p024 reads right one way
round and wrong the other), the label following the stems. 2.8 draws each system both ways.

Verovio sometimes hides the whole group of a head-none note, stem, flag and dots with it (training render 003349_10),
so the crop would show one stem while the label holds two notes. mark_headless gives each such note an id the SVG
keeps, and headless_groups_shown makes those groups visible again: Verovio draws no head glyph for them, so exactly the
note's stem, flag and dots appear.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from fractions import Fraction

OPEN_TYPES = {"half", "whole", "breve"}
TURNED = {"up": "down", "down": "up"}
NOTE_ORDER = ("grace", "chord", "pitch", "unpitched", "rest", "cue", "duration", "tie", "instrument", "voice", "type",
              "dot", "accidental", "time-modification", "stem", "notehead")
HEADLESS_ID_PREFIX = "headless-"
HEADLESS_GROUP = re.compile(rb'<g id="' + HEADLESS_ID_PREFIX.encode() + rb'\d+" class="note"')
HIDDEN_HEADLESS_GROUP = re.compile(HEADLESS_GROUP.pattern.replace(b"<g", b"(<g", 1) + rb') visibility="hidden"')


@dataclass(frozen=True)
class TimedNote:
    element: ET.Element
    onset: Fraction  # quarters into the measure
    staff: str
    voice: str
    pitch: tuple[str, int]
    kind: str  # its <type>
    duration: int  # divisions

    @property
    def open(self) -> bool:
        return self.kind in OPEN_TYPES


@dataclass(frozen=True)
class SharedHead:
    measure: int  # index into the part's measures
    long: TimedNote
    short: TimedNote

    @property
    def drawn_as_one_head(self) -> bool:
        """Open over filled, the short note without an accidental (which would stand beside a lone head)."""
        return self.long.open and not self.short.open and self.short.element.find("accidental") is None


def timed_notes(measure: ET.Element, divisions: int) -> list[TimedNote]:
    """The measure's pitched notes with their onsets, grace notes left out."""
    out, time, last = [], 0, 0
    for child in measure:
        if child.tag == "backup":
            time -= int(child.findtext("duration"))
        elif child.tag == "forward":
            time += int(child.findtext("duration"))
        elif child.tag == "note":
            if child.find("grace") is not None:
                continue
            duration = int(child.findtext("duration") or 0)
            chord = child.find("chord") is not None
            onset = last if chord else time
            pitch = child.find("pitch")
            if pitch is not None:
                out.append(TimedNote(child, Fraction(onset, divisions), child.findtext("staff") or "1",
                                     child.findtext("voice") or "1",
                                     (pitch.findtext("step"), int(pitch.findtext("octave"))),
                                     child.findtext("type") or "", duration))
            if not chord:
                last, time = time, time + duration
    return out


def divisions_by_measure(part: ET.Element) -> list[int]:
    out, divisions = [], 1
    for measure in part.findall("measure"):
        d = measure.find("attributes/divisions")
        if d is not None:
            divisions = int(d.text)
        out.append(divisions)
    return out


def shared_heads(part: ET.Element) -> list[SharedHead]:
    """Each place where two voices hold the same staff, onset and pitch for different lengths (once per place)."""
    out = []
    for m, (measure, divisions) in enumerate(zip(part.findall("measure"), divisions_by_measure(part))):
        notes = timed_notes(measure, divisions)
        seen = set()
        for a in notes:
            for b in notes:
                key = (a.staff, a.onset, a.pitch)
                if (a is b or a.voice == b.voice or (b.staff, b.onset, b.pitch) != key or key in seen
                        or a.duration == b.duration):
                    continue
                seen.add(key)
                long, short = (a, b) if a.duration > b.duration else (b, a)
                out.append(SharedHead(m, long, short))
    return out


def put_in_order(note: ET.Element, child: ET.Element) -> None:
    """Insert child where MusicXML's note sequence places it."""
    rank = NOTE_ORDER.index(child.tag)
    at = len(note)
    for i, existing in enumerate(note):
        if existing.tag in NOTE_ORDER and NOTE_ORDER.index(existing.tag) > rank:
            at = i
            break
    note.insert(at, child)


def short_notes_headless(part: ET.Element) -> bool:
    """Each one-head place's filled note given a head of none, in place; whether there was one. The label is
    unchanged."""
    done = False
    for site in shared_heads(part):
        if site.drawn_as_one_head:
            head = ET.Element("notehead")
            head.text = "none"
            put_in_order(site.short.element, head)
            done = True
    return done


def voice_notes(measure: ET.Element, voice: str) -> list[ET.Element]:
    return [n for n in measure.findall("note") if (n.findtext("voice") or "1") == voice]


def chord_of(measure: ET.Element, note: ET.Element) -> list[ET.Element]:
    """The note and the other notes of its chord, in order."""
    notes = measure.findall("note")
    start = end = next(i for i, n in enumerate(notes) if n is note)
    while start > 0 and notes[start].find("chord") is not None:
        start -= 1
    while end + 1 < len(notes) and notes[end + 1].find("chord") is not None:
        end += 1
    return notes[start:end + 1]


def stems_turned(part: ET.Element) -> bool:
    """At each shared head, the stems of the long note's chord and of the short voice in that bar turned over, in
    place, where all of them are up or down; whether any turned. Each note turns once, however many places of a bar
    share its voice. The whole chord turns because Verovio draws a chord with one stem: Q14's pilot turned the long
    note alone, and 141 of its 555 turned training crops labelled a chord's notes with stems both ways."""
    measures = part.findall("measure")
    to_turn: dict[int, ET.Element] = {}
    for site in shared_heads(part):
        measure = measures[site.measure]
        notes = [*chord_of(measure, site.long.element), *voice_notes(measure, site.short.voice)]
        stems = [n.find("stem") for n in notes]
        if any(s is None or s.text not in TURNED for s in stems):
            continue
        to_turn.update((id(s), s) for s in stems)
    for s in to_turn.values():
        s.text = TURNED[s.text]
    return bool(to_turn)


def short_voice_crosses_staves(part: ET.Element) -> bool:
    """Whether at some one-head place the short voice has a pitched note on the other staff in that bar. Verovio
    keeps such a cross-staff beam's stems where they were, so a turned drawing would contradict its label (Q14,
    016541_11)."""
    measures = part.findall("measure")
    for site in shared_heads(part):
        short_voice = voice_notes(measures[site.measure], site.short.voice)
        elsewhere = [n for n in short_voice if (n.findtext("staff") or "1") != site.short.staff]
        if site.drawn_as_one_head and any(n.find("pitch") is not None for n in elsewhere):
            return True
    return False


def mark_headless(part: ET.Element) -> int:
    """Each note with a head of none given an id the SVG keeps, in place; returns how many. A source's own <notehead>
    beside the none is removed: Verovio reads the first, so a source quarter written filled="no" (training render
    001326_12) was drawn as a hollow head beside the long note instead of headless."""
    count = 0
    for note in part.iter("note"):
        heads = note.findall("notehead")
        if any(h.text == "none" for h in heads):
            for head in heads:
                if head.text != "none":
                    note.remove(head)
            note.set("id", f"{HEADLESS_ID_PREFIX}{count}")
            count += 1
    return count


def headless_groups(svg: bytes) -> tuple[int, int]:
    """(marked note groups, of which Verovio hid) in an SVG drawn from a part mark_headless marked."""
    return len(HEADLESS_GROUP.findall(svg)), len(HIDDEN_HEADLESS_GROUP.findall(svg))


def headless_groups_shown(svg: bytes) -> bytes:
    """The SVG with each marked note's group visible."""
    return HIDDEN_HEADLESS_GROUP.sub(rb"\1", svg)
