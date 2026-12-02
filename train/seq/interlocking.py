"""Interlocking voices: a run of sixteenths whose notes alternate between two voices, each holding hidden rests where
the other plays (2026-11-23).

Czerny's Op. 821 p046 writes an inner figure whose stem-up notes alternate with stem-down ones under a held chord;
Mendelssohn's Op. 53 p017 hands an accompaniment's sixteenths back and forth between the staves. The reader keeps one
of the two voices and drops the other (EXPERIMENTS.md, "Multi-voice cost outside tuplet bars"), and training all but
never shows the texture (0.05% of bars, "Interlocking voices in training").

So a run of single sixteenths of one voice in a PDMX piece is split in the MusicXML before Verovio draws it: its
notes at odd places in the run move to a new voice, written after a backup to the bar's start, a forward to the run,
then the run's places in turn, a hidden rest (print-object no) where the first voice plays; the first voice keeps
its even notes and gets hidden rests in place of the odd ones, as the gold writes such figures. Each voice is beamed
by the beat over its own notes, stems apart. In the "across" form the new voice stands on the other staff, the hands
taking turns. The label is linearized from the same part, so it follows the print.

A run is four or more single sixteenths of one voice, back to back, pitched, with no tuplet, tie, chord or grace note
among them. One run a bar is split (the first). Across the staves, each moving note must stand at most two ledger
lines off the other staff under the clef in force there (seq.staff_place): the first build, *_interlocking, moved by
absolute pitch and put notes 6-8 ledger lines out where a staff's clef was the other's. Notes that shared a beam
group with a run lose their beams (unbeam_run_neighbours); *_interlocking_v2 left them dangling. The sets of this
code are *_interlocking_v3.
"""
from __future__ import annotations

import copy
import random
import xml.etree.ElementTree as ET

from .staff_place import Clefs, Placed, fits_on, midi, placed_notes

FORMS = ("same staff", "across")
SPLIT_SHARE = 0.85   # of a system's bars with a run, the share split
RUN = 4              # the fewest notes a run holds
MAX_VOICE = 12       # the vocabulary's highest voice token


def plain_sixteenth(note: ET.Element) -> bool:
    return (note.findtext("type") == "16th" and note.find("pitch") is not None and note.find("grace") is None
            and note.find("chord") is None and note.find("time-modification") is None and note.find("tie") is None
            and note.find("notations/tied") is None and note.findtext("staff") in ("1", "2"))


def first_run(measure: ET.Element) -> list[Placed] | None:
    """The measure's first run of RUN or more single sixteenths of one voice, back to back."""
    placed, _ = placed_notes(measure)
    chord_heads = {id(a.note) for a, b in zip(placed, placed[1:]) if b.note.find("chord") is not None}
    by_voice: dict[tuple[str, str], list[Placed]] = {}
    for p in placed:
        if p.note.find("chord") is None and p.note.find("grace") is None:
            by_voice.setdefault((p.note.findtext("voice", "1"), p.note.findtext("staff", "1")), []).append(p)
    for notes in by_voice.values():
        run: list[Placed] = []
        for p in notes + [None]:
            ok = (p is not None and plain_sixteenth(p.note) and id(p.note) not in chord_heads
                  and (not run or p.onset == run[-1].onset + int(run[-1].note.findtext("duration"))))
            if ok:
                run.append(p)
                continue
            if len(run) >= RUN:
                return run
            run = [p] if p is not None and plain_sixteenth(p.note) and id(p.note) not in chord_heads else []
    return None


def others_sounding(placed: list[Placed], staff: str, span: tuple[int, int], voice: str | None) -> list[ET.Element]:
    """Pitched notes of other voices than `voice` on the staff that sound within the span."""
    out = []
    for p in placed:
        n = p.note
        if n.findtext("staff") != staff or n.findtext("voice", "1") == voice or n.find("pitch") is None:
            continue
        if n.find("grace") is not None:
            continue
        if p.onset < span[1] and p.onset + int(n.findtext("duration", "0")) > span[0]:
            out.append(n)
    return out


def hidden_rest(duration: str, voice: str, staff: str) -> ET.Element:
    rest = ET.fromstring(f'<note print-object="no"><rest/><duration>{duration}</duration><voice>{voice}</voice>'
                         f'<type>16th</type><staff>{staff}</staff></note>')
    return rest


def unbeam_run_neighbours(measure: ET.Element, run: list) -> None:
    """Drops the beams of notes that shared a beam group with the run but are not in it: the run is beamed anew by
    voice, and their old begin/continue/end would be left without partners (the label a beam the print cannot draw;
    26.7% of *_interlocking_v2's crops)."""
    in_run = {id(p.note) for p in run}
    for group in beam_groups(measure, run[0].note.findtext("voice", "1")):
        if any(id(n) in in_run for n in group):
            for n in group:
                if id(n) not in in_run:
                    for beam in n.findall("beam"):
                        n.remove(beam)


def beam_groups(measure: ET.Element, voice: str) -> list[list[ET.Element]]:
    """A voice's level-1 beam groups in the measure, each from its begin through its end (a chord's later notes
    with their chord's; a group may cross the staves)."""
    groups: list[list[ET.Element]] = []
    current: list[ET.Element] | None = None
    for n in measure.findall("note"):
        if n.findtext("voice", "1") != voice or n.find("grace") is not None:
            continue
        if n.find("chord") is not None:
            if current is not None:
                current.append(n)
            continue
        beam = n.find("beam[@number='1']")
        kind = None if beam is None else beam.text
        if kind == "begin" or (kind in ("continue", "end") and current is None):
            current = [n]
            groups.append(current)
        elif kind in ("continue", "end"):
            current.append(n)
        else:
            current = None
        if kind == "end":
            current = None
    return groups


def heads(group: list[ET.Element]) -> list[ET.Element]:
    """A group's notes without their chords' later members."""
    return [n for n in group if n.find("chord") is None]


def beamed_by_beat(notes: list[ET.Element], onsets: list[int], beat: int) -> None:
    """Beams each beat's notes of one voice together (begin ... end); a beat's lone note keeps a flag."""
    for n in notes:
        for b in n.findall("beam"):
            n.remove(b)
    groups: dict[int, list[ET.Element]] = {}
    for n, onset in zip(notes, onsets):
        groups.setdefault(onset // beat, []).append(n)
    for group in groups.values():
        if len(group) < 2:
            continue
        for k, n in enumerate(group):
            beam = ET.Element("beam", number="1")
            beam.text = "begin" if k == 0 else "end" if k == len(group) - 1 else "continue"
            at = next((i for i, c in enumerate(n) if c.tag in ("notations", "lyric")), len(n))
            n.insert(at, beam)


def set_stem(note: ET.Element, direction: str) -> None:
    stem = note.find("stem")
    if stem is None:
        stem = ET.Element("stem")
        at = next((i for i, c in enumerate(note) if c.tag in ("staff", "beam", "notations", "lyric")), len(note))
        note.insert(at, stem)
    stem.text = direction




def interlock(measure: ET.Element, form: str, divisions: int, clefs: Clefs, index: int) -> bool:
    """Splits the measure's first run between two voices, in place; False where it has none to split. clefs: the
    part's (seq.staff_place), index: the measure's place in the part."""
    run = first_run(measure)
    if run is None:
        return False
    voices = [int(v.text) for v in measure.iter("voice") if v.text and v.text.isdigit()]
    new_voice = str(max(voices, default=1) + 1)
    if int(new_voice) > MAX_VOICE:
        return False
    voice, staff = run[0].note.findtext("voice", "1"), run[0].note.findtext("staff")
    moving = [p for k, p in enumerate(run) if k % 2 == 1]
    target = ("2" if staff == "1" else "1") if form == "across" else staff
    if form == "across" and not all(fits_on(p.note, target, clefs, index, p.onset) for p in moving):
        return False
    placed, end = placed_notes(measure)
    if end <= 0:
        return False
    span = (run[0].onset, run[-1].onset + int(run[-1].note.findtext("duration")))
    if others_sounding(placed, staff, span, voice):
        return False  # a third voice on the run's staff: stems and beams would collide
    # the lower voice's stems go down, the upper's up
    moving_lower = sum(midi(p.note) for p in moving) < sum(midi(p.note) for k, p in enumerate(run) if k % 2 == 0)
    staying_stem, moving_stem = ("up", "down") if moving_lower else ("down", "up")
    if form == "across":
        neighbours = others_sounding(placed, target, span, None)
        if neighbours:  # the target staff's own notes take one side, the moving notes' stems the other
            if max(map(midi, (p.note for p in moving))) < min(map(midi, neighbours)):
                moving_stem = "down"
            elif min(map(midi, (p.note for p in moving))) > max(map(midi, neighbours)):
                moving_stem = "up"
            else:
                return False
    unbeam_run_neighbours(measure, run)
    copies = []
    children = list(measure)
    for p in moving:  # the first voice keeps the even notes, hidden rests in place of the odd ones
        copies.append(copy.deepcopy(p.note))
        measure.remove(p.note)
        measure.insert(children.index(p.note), hidden_rest(p.note.findtext("duration"), voice, staff))
        children = list(measure)
    staying = [p for k, p in enumerate(run) if k % 2 == 0]
    for p in staying:
        set_stem(p.note, staying_stem)
    beamed_by_beat([p.note for p in staying], [p.onset for p in staying], divisions)
    backup = ET.fromstring(f"<backup><duration>{end}</duration></backup>")
    added: list[ET.Element] = [backup]
    if run[0].onset > 0:
        added.append(ET.fromstring(f"<forward><duration>{run[0].onset}</duration><voice>{new_voice}</voice>"
                                   f"<staff>{target}</staff></forward>"))
    for k, p in enumerate(run):
        if k % 2 == 0:
            added.append(hidden_rest(p.note.findtext("duration"), new_voice, target))
            continue
        n = copies[k // 2]
        n.find("voice").text = new_voice
        n.find("staff").text = target
        set_stem(n, moving_stem)
        added.append(n)
    measure.extend(added)
    beamed_by_beat(copies, [p.onset for p in moving], divisions)
    return True


def divisions_in_force(part: ET.Element) -> dict[int, int]:
    """Each measure's divisions (by index), carried from the last <divisions>."""
    out, current = {}, 1
    for k, measure in enumerate(part.findall("measure")):
        found = measure.findtext("attributes/divisions")
        current = int(found) if found else current
        out[k] = current
    return out


def interlocked(part: ET.Element, rng: random.Random) -> int:
    """Splits runs in the part's measures (one a measure, by one form for the whole system); returns how many."""
    form = rng.choice(FORMS)
    if form == "across" and not any(s.text == "2" for s in part.iter("staves")):
        form = "same staff"
    divisions, clefs = divisions_in_force(part), Clefs(part)
    split = 0
    for k, measure in enumerate(part.findall("measure")):
        if rng.random() < SPLIT_SHARE and interlock(measure, form, divisions[k], clefs, k):
            split += 1
    return split
