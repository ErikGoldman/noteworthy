"""Turn-taking forms the builders never drew (Solution Review "turn-taking forms the builders never draw",
2026-12-14, https://claude.ai/artifact/97P7u5Bpf1MKgeyVUVDT1y). Each form redraws a PDMX system's figure the way the
dev prints draw it, and the label follows the drawing. One form a set (build_seq_dataset.py --turn-form):

  across_flagged   Op. 38 p005-008: in each beat of a sixteenth run (6 sixteenths in compound time, else 4), the note
                   at one place moves to the other staff unbeamed, drawn with its own stem and flags; the notes left
                   on the home staff stay beamed within the beat. One voice, as training labels it.
  beat_straddling  Czerny p046 b0-7: a run opening on a beat behind a 16th rest (drawn or hidden), split between two
                   voices of its staff, stems apart, each beamed over two beats. Taken with no other voice on the
                   staff, or one held voice (Czerny's bass) that starts no note while the run plays.
  lone_triplet     Czerny p046 b8-13: each quarter becomes two 16th-triplet groups [drawn rest, pair] stemmed down,
                   and a lone flagged triplet 16th stemmed up, in a new voice, on the second group's rest.
  graces_down      138300 p014: graces leading to a note stemmed down, in a voice beside another voice of its staff,
                   stemmed down as the print draws them (training drew 0 of 367 such graces down). PDMX has too few
                   for a set (5 systems from 624 held-out scores), so a bar without one is given a figure inside such
                   a voice's group stemmed down, as seq.beamed_graces gives them.

Every form returns False and leaves the measure unchanged where it cannot be drawn as the print draws it; the reasons
are the eye checks of the review's prototypes (logs/eye_crops.md in its folder).
"""
from __future__ import annotations

import copy
import random
import xml.etree.ElementTree as ET
from collections.abc import Callable
from dataclasses import dataclass, field

from .beamed_graces import inner_places, insert_figure
from .interlocking import (MAX_VOICE, beam_groups, beamed_by_beat, divisions_in_force, first_run, hidden_rest,
                           others_sounding, set_stem, unbeam_run_neighbours)
from .shared_beams import SPLIT_SHARE, hidden_rests, with_second_beam_level
from .staff_place import STEPS, Clefs, Placed, diatonic, ledger_lines, midi, placed_notes, position

MAX_LONE_LEDGERS = 1  # Op. 38's lone notes sit on the staff; at 2 they stood high over the other hand's notes
LONE_PLACES = 6       # a system's lone place is drawn from this many, then the next ones tried in turn
REST_GAP = 4          # diatonic steps under the lone note; at 2 the 16th rest's upper hook touched the lone notehead
SHOWN_TRIPLET_NUMBERS = 2  # a system's first triplet groups that show their 3, as Czerny's print does


@dataclass
class System:
    """What the forms need of the system being drawn."""
    part: ET.Element
    rng: random.Random
    divisions: dict[int, int] = field(init=False)
    clefs: Clefs = field(init=False)
    times: dict[int, tuple[int, int]] = field(init=False)
    lone_place: int = field(init=False)
    numbers_left: int = SHOWN_TRIPLET_NUMBERS

    def __post_init__(self):
        self.divisions, self.clefs = divisions_in_force(self.part), Clefs(self.part)
        self.times = times_in_force(self.part)
        self.lone_place = self.rng.randrange(LONE_PLACES)


def times_in_force(part: ET.Element) -> dict[int, tuple[int, int]]:
    """Each measure's time signature (beats, beat type) by index, carried from the last <time>; 4/4 before any."""
    out, current = {}, (4, 4)
    for k, measure in enumerate(part.findall("measure")):
        time = measure.find("attributes/time")
        if time is not None and (time.findtext("beats") or "").isdigit():
            current = (int(time.findtext("beats")), int(time.findtext("beat-type")))
        out[k] = current
    return out


def sixteenths_per_beat(time: tuple[int, int]) -> int:
    beats, beat_type = time
    return 6 if beat_type == 8 and beats % 3 == 0 else 4


def duration(p: Placed) -> int:
    return int(p.note.findtext("duration"))


def drawn_rest(length: str, voice: str, staff: str) -> ET.Element:
    rest = hidden_rest(length, voice, staff)
    del rest.attrib["print-object"]
    return rest


def new_voice_of(measure: ET.Element) -> str | None:
    """The voice number after the measure's highest, or None past the vocabulary's last."""
    voices = [int(v.text) for v in measure.iter("voice") if v.text and v.text.isdigit()]
    number = max(voices, default=1) + 1
    return str(number) if number <= MAX_VOICE else None


def beam_stretch(notes: list[ET.Element]) -> None:
    """One beam group of both levels (the notes are 16ths) over the notes; a single note keeps its flags."""
    for n in notes:
        for b in n.findall("beam"):
            n.remove(b)
    if len(notes) < 2:
        return
    for k, n in enumerate(notes):
        at = next((i for i, c in enumerate(n) if c.tag in ("notations", "lyric")), len(n))
        for level in ("1", "2"):
            beam = ET.Element("beam", number=level)
            beam.text = "begin" if k == 0 else "end" if k == len(notes) - 1 else "continue"
            n.insert(at, beam)
            at += 1


def whole_beats(run: list[Placed], beat: int) -> list[Placed]:
    """The run cut to the whole beats (of `beat` sixteenths) it covers."""
    span = beat * duration(run[0])
    first = next((k for k, p in enumerate(run) if p.onset % span == 0), None)
    if first is None:
        return []
    kept = run[first:]
    return kept[: len(kept) // beat * beat]


def beams_shared_outside(measure: ET.Element, run: list[Placed]) -> bool:
    """Whether a note outside the run shares a beam group with a note in it (it would be left flagged)."""
    inside = {id(p.note) for p in run}
    return any(any(id(n) in inside for n in g) and any(id(n) not in inside for n in g)
               for g in beam_groups(measure, run[0].note.findtext("voice", "1")))


# --- across_flagged ---------------------------------------------------------------------------------------------

def lone_places(beat: int) -> list[int]:
    """Places in a beat where a lone note leaves no single note before or after it in the beat."""
    return [p for p in range(beat) if p not in (1, beat - 2)]


def near_staff(note: ET.Element, staff: str, system: System, index: int, onset: int) -> bool:
    clef = system.clefs.at(staff, index, onset)
    place = None if clef is None else position(note, clef)
    return place is not None and ledger_lines(place) <= MAX_LONE_LEDGERS


def across_flagged(measure: ET.Element, index: int, system: System) -> bool:
    beat = sixteenths_per_beat(system.times[index])
    places = lone_places(beat)
    return any(lone_note_across(measure, index, system, places[(system.lone_place + shift) % len(places)], beat)
               for shift in range(len(places)))


def lone_note_across(measure: ET.Element, index: int, system: System, place: int, beat: int) -> bool:
    run = first_run(measure)
    if run is None:
        return False
    run = whole_beats(run, beat)
    if len(run) < 2 * beat or beams_shared_outside(measure, run):
        return False
    if any(p.note.find("notations/slur") is not None for p in run):
        return False  # Verovio draws a slur between the staves as a loop across the system
    sixteenth = duration(run[0])
    target = "2" if run[0].note.findtext("staff") == "1" else "1"
    moving = [p for p in run[1:-1] if (p.onset // sixteenth) % beat == place]
    if not moving or not all(near_staff(p.note, target, system, index, p.onset) for p in moving):
        return False
    placed, _ = placed_notes(measure)
    neighbours = [midi(n) for n in others_sounding(placed, target, (run[0].onset, run[-1].onset + sixteenth), None)]
    moved = [midi(p.note) for p in moving]
    if neighbours and not (max(moved) < min(neighbours) or min(moved) > max(neighbours)):
        return False  # the lone notes would sit among the other staff's own
    for p in moving:
        p.note.find("staff").text = target
        for b in p.note.findall("beam"):
            p.note.remove(b)
    beam_home_stretches(run, {id(p.note) for p in moving}, beat * sixteenth)
    return True


def beam_home_stretches(run: list[Placed], moved: set[int], beat_length: int) -> None:
    """Beams the run's notes left on the home staff in unbroken stretches within each beat."""
    stretch: list[ET.Element] = []
    last_beat = None
    for p in run:
        if id(p.note) in moved or p.onset // beat_length != last_beat:
            beam_stretch(stretch)
            stretch = []
        last_beat = p.onset // beat_length
        if id(p.note) not in moved:
            stretch.append(p.note)
    beam_stretch(stretch)


# --- beat_straddling --------------------------------------------------------------------------------------------

def third_voice_held(placed: list[Placed], others: list[ET.Element], span: tuple[int, int]) -> bool:
    """Whether the staff's other voices are none, or one that starts no note after the run begins. Any attack inside
    the run meets the two new voices, one of which stems its way: on the prototypes' eye check such notes sat on the
    form's beams (014519, 016415) or crowded the staff (015344), and the print stopped showing the labelled voices."""
    if len({n.findtext("voice", "1") for n in others}) > 1:
        return False
    starts = {id(p.note): p.onset for p in placed}
    return all(starts[id(n)] <= span[0] for n in others)


def beat_straddling(measure: ET.Element, index: int, system: System) -> bool:
    run = first_run(measure)
    if run is None:
        return False
    placed, end = placed_notes(measure)
    sixteenth = duration(run[0])
    staff, voice = run[0].note.findtext("staff"), run[0].note.findtext("voice", "1")
    span = (run[0].onset, run[-1].onset + sixteenth)
    if run[0].onset % (4 * sixteenth) or end % sixteenth:
        return False
    if not third_voice_held(placed, others_sounding(placed, staff, span, voice), span):
        return False
    trial = ET.fromstring(ET.tostring(measure))
    if not split_behind_rest(trial, first_run(trial), end, system.rng.random() < 0.5):
        return False
    measure[:] = list(trial)
    return True


def split_behind_rest(measure: ET.Element, run: list[Placed], end: int, rest_drawn: bool) -> bool:
    """The run's first note becomes a rest; the rest of the run alternates between its voice and a new one, stems
    apart, each voice beamed over two beats and filled to both barlines with hidden rests."""
    new_voice = new_voice_of(measure)
    if new_voice is None:
        return False
    voice, staff = run[0].note.findtext("voice", "1"), run[0].note.findtext("staff")
    sixteenth = duration(run[0])
    opener, rest_of = run[0], run[1:]
    moving = rest_of[1::2]
    staying = rest_of[0::2]
    if len(moving) < 2 or len(staying) < 2:
        return False
    moving_lower = sum(midi(p.note) for p in moving) / len(moving) < sum(midi(p.note) for p in staying) / len(staying)
    staying_stem, moving_stem = ("up", "down") if moving_lower else ("down", "up")
    unbeam_run_neighbours(measure, run)
    copies = {id(p): copy.deepcopy(p.note) for p in moving}
    replace_by_rest(measure, opener.note, drawn_rest if rest_drawn else hidden_rest)
    for p in moving:
        replace_by_rest(measure, p.note, hidden_rest)
    for p in staying:
        set_stem(p.note, staying_stem)
    two_beats = 8 * sixteenth
    beamed_by_beat([p.note for p in staying], [p.onset for p in staying], two_beats)
    with_second_beam_level(measure, voice)
    added = [ET.fromstring(f"<backup><duration>{end}</duration></backup>")]
    added += hidden_rests(run[0].onset // sixteenth, sixteenth, new_voice, staff)
    new_notes = []
    for p in run:
        if id(p) in copies:
            n = copies[id(p)]
            n.find("voice").text = new_voice
            set_stem(n, moving_stem)
            added.append(n)
            new_notes.append((n, p.onset))
        else:
            added.append(hidden_rest(p.note.findtext("duration"), new_voice, staff))
    added += hidden_rests((end - span_end(run)) // sixteenth, sixteenth, new_voice, staff)
    measure.extend(added)
    beamed_by_beat([n for n, _ in new_notes], [o for _, o in new_notes], two_beats)
    with_second_beam_level(measure, new_voice)
    return True


def replace_by_rest(measure: ET.Element, note: ET.Element, rest: Callable[[str, str, str], ET.Element]) -> None:
    made = rest(note.findtext("duration"), note.findtext("voice", "1"), note.findtext("staff"))
    measure.insert(list(measure).index(note), made)
    measure.remove(note)


def span_end(run: list[Placed]) -> int:
    return run[-1].onset + duration(run[-1])


# --- lone_triplet -----------------------------------------------------------------------------------------------

def triplet_note(source: ET.Element | None, length: int, voice: str, staff: str, stem: str | None = None,
                 tuplet: str | None = None, number_shown: bool = False, kind: str = "16th") -> ET.Element:
    """A note of a 3:2 triplet with `source`'s pitch, or a drawn rest (source None); tuplet: "start", "stop" or None."""
    n = ET.Element("note")
    n.append(copy.deepcopy(source.find("pitch")) if source is not None else ET.Element("rest"))
    for tag, text in (("duration", str(length)), ("voice", voice), ("type", kind)):
        ET.SubElement(n, tag).text = text
    modification = ET.SubElement(n, "time-modification")
    ET.SubElement(modification, "actual-notes").text = "3"
    ET.SubElement(modification, "normal-notes").text = "2"
    if stem:
        ET.SubElement(n, "stem").text = stem
    ET.SubElement(n, "staff").text = staff
    if tuplet:
        mark = ET.SubElement(ET.SubElement(n, "notations"), "tuplet", type=tuplet, bracket="no")
        if tuplet == "start":
            mark.set("show-number", "actual" if number_shown else "none")
    return n


def placed_below(rest: ET.Element, notes: list[ET.Element]) -> ET.Element:
    """Places the rest REST_GAP steps under the lowest note, as Czerny's print keeps the pair's rest below the lone
    note (left to Verovio, a rest sharing the lone note's onset is pushed above its flag)."""
    low = min(diatonic(n.findtext("pitch/step"), int(n.findtext("pitch/octave"))) for n in notes) - REST_GAP
    mark = rest.find("rest")
    ET.SubElement(mark, "display-step").text = STEPS[low % 7]
    ET.SubElement(mark, "display-octave").text = str(low // 7)
    return rest


def lone_triplet(measure: ET.Element, index: int, system: System) -> bool:
    divisions = system.divisions[index]
    run = first_run(measure)
    if run is None or divisions % 6 or duration(run[0]) * 4 != divisions:
        return False  # triplet 16ths need divisions in sixths of a quarter
    run = whole_beats(run, 4)
    if not run or beams_shared_outside(measure, run):
        return False
    voice, staff = run[0].note.findtext("voice", "1"), run[0].note.findtext("staff")
    placed, end = placed_notes(measure)
    new_voice = new_voice_of(measure)
    if new_voice is None or end % duration(run[0]):
        return False
    if others_sounding(placed, staff, (run[0].onset, span_end(run)), voice):
        return False
    lower, upper = triplet_quarters(run, divisions // 6, voice, new_voice, staff, system)
    at = list(measure).index(run[0].note)
    for p in run:
        measure.remove(p.note)
    for k, n in enumerate(lower):
        measure.insert(at + k, n)
    sixteenth = duration(run[0])
    measure.append(ET.fromstring(f"<backup><duration>{end}</duration></backup>"))
    measure.extend(hidden_rests(run[0].onset // sixteenth, sixteenth, new_voice, staff) + upper
                   + hidden_rests((end - span_end(run)) // sixteenth, sixteenth, new_voice, staff))
    return True


def triplet_quarters(run: list[Placed], t: int, voice: str, new_voice: str, staff: str,
                     system: System) -> tuple[list[ET.Element], list[ET.Element]]:
    """Per quarter [x1 x2 y z] of the run: the run's voice draws two groups [rest, y, z], the new voice a lone x2."""
    lower: list[ET.Element] = []
    upper: list[ET.Element] = []
    for k in range(0, len(run), 4):
        x2, y, z = (p.note for p in run[k + 1:k + 4])
        for _ in range(2):
            shown = system.numbers_left > 0
            system.numbers_left -= shown
            a, b = triplet_note(y, t, voice, staff, "down"), triplet_note(z, t, voice, staff, "down", "stop")
            beam_stretch([a, b])
            lower += [placed_below(triplet_note(None, t, voice, staff, tuplet="start", number_shown=shown), [x2, y, z]),
                      a, b]
        opening = hidden_rest(str(3 * t), new_voice, staff)
        opening.find("type").text = "eighth"
        closing = triplet_note(None, 2 * t, new_voice, staff, tuplet="stop", kind="eighth")
        closing.set("print-object", "no")
        upper += [opening, triplet_note(x2, t, new_voice, staff, "up", "start"), closing]
    return lower, upper


# --- graces_down ------------------------------------------------------------------------------------------------

def graces_down(measure: ET.Element, index: int, system: System) -> bool:
    """Graces before a note stemmed down, in a voice beside another voice of its staff, stemmed down; where the bar has
    none, a figure of them (seq.beamed_graces) added first inside such a voice's group stemmed down. True where a
    grace not already stemmed down was turned."""
    beside = voices_beside_another(measure)
    graces = graces_before_down_stems(measure, beside)
    if not graces:
        groups = [g for g in inner_places(measure)
                  if g[0].findtext("voice", "1") in beside and all(n.findtext("stem") == "down" for n in g)]
        if not groups:
            return False
        insert_figure(measure, system.rng.choice(groups), system.rng)
        graces = graces_before_down_stems(measure, beside)
    turned = False
    for n in graces:
        turned |= n.findtext("stem") != "down"
        set_stem(n, "down")
    return turned


def voices_beside_another(measure: ET.Element) -> set[str]:
    """The bar's voices that keep to one staff and share it with another voice."""
    placed, end = placed_notes(measure)
    out = set()
    for voice in {p.note.findtext("voice", "1") for p in placed}:
        staves = {p.note.findtext("staff") for p in placed if p.note.findtext("voice", "1") == voice}
        if len(staves) == 1 and others_sounding(placed, staves.pop(), (0, end), voice):
            out.add(voice)
    return out


def graces_before_down_stems(measure: ET.Element, voices: set[str]) -> list[ET.Element]:
    """The graces of the voices whose next main note is stemmed down (a grace takes the stem of the note it leads to,
    as the dev prints draw them; a bar's majority would turn graces leading into an up-stemmed group)."""
    out: list[ET.Element] = []
    for voice in voices:
        waiting: list[ET.Element] = []
        for n in measure.findall("note"):
            if n.findtext("voice", "1") != voice or n.find("pitch") is None or n.find("chord") is not None:
                continue
            if n.find("grace") is not None:
                waiting.append(n)
                continue
            if n.findtext("stem") == "down":
                out += waiting
            waiting = []
    return out


FORMS: dict[str, Callable[[ET.Element, int, System], bool]] = {
    "across_flagged": across_flagged, "beat_straddling": beat_straddling, "lone_triplet": lone_triplet,
    "graces_down": graces_down}


def turn_form(part: ET.Element, rng: random.Random, form: str) -> int:
    """Draws the form in the part's measures that can take it, a share SPLIT_SHARE of them tried as seq.shared_beams
    does; returns how many."""
    draw, system = FORMS[form], System(part, rng)
    return sum(draw(measure, k, system) for k, measure in enumerate(part.findall("measure"))
               if rng.random() < SPLIT_SHARE)
