"""Sixteenth runs shared between the hands or between two voices, drawn as the print draws them (2026-11-30, the
Solution Review "beam shared with another voice or hand", Q13's pilot). The successor of seq.interlocking's sets
(*_interlocking_v3), which taught the wrong look and the wrong labels (that review's Q12):

  across      Mendelssohn's Op. 53 p017 and Op. 102 p005: one voice's run of sixteenths whose notes at odd places
              stand on the other staff, under one beam crossing the staves. The voice stays one voice; the moved
              notes carry the other staff's token, as OLiMPiC writes the figure.
  same staff  Czerny's Op. 821 p046: the run split between two voices of one staff, each beamed apart, stems apart,
              hidden rests where the other plays (seq.interlocking.interlock), and the new voice filled with hidden
              rests to both barlines, so neither voice is left short (v3's new voice stopped after its run).

Every all-sixteenth beam group of the run's voices is labelled with both beam levels: seq.interlocking's
beamed_by_beat writes level 1 only, so 70% of v3's sixteenth groups were labelled one level while drawn with two.
"""
from __future__ import annotations

import random
import xml.etree.ElementTree as ET

from .interlocking import (beam_groups, beamed_by_beat, divisions_in_force, first_run, hidden_rest, interlock,
                           others_sounding, unbeam_run_neighbours)
from .staff_place import Clefs, fits_on, midi, placed_notes

ACROSS_SHARE = 0.75  # of systems, the share given the across form: it fits fewer runs, and its figure costs most (Op. 53)
SPLIT_SHARE = 0.85   # of a system's bars with a run, the share split
REST_TYPES = ((16, "whole"), (8, "half"), (4, "quarter"), (2, "eighth"), (1, "16th"))  # length in sixteenths


def with_second_beam_level(measure: ET.Element, voice: str) -> None:
    """Gives every beam group of the voice made of sixteenths only a level-2 beam matching its level 1."""
    for group in beam_groups(measure, voice):
        if any(n.findtext("type") != "16th" for n in group):
            continue
        for n in group:
            first = n.find("beam[@number='1']")
            if first is None or n.find("beam[@number='2']") is not None:
                continue
            second = ET.Element("beam", number="2")
            second.text = first.text
            n.insert(list(n).index(first) + 1, second)


def hidden_rests(sixteenths: int, sixteenth: int, voice: str, staff: str) -> list[ET.Element]:
    """Hidden rests filling `sixteenths` sixteenths, longest values first."""
    rests = []
    for length, kind in REST_TYPES:
        while sixteenths >= length:
            rest = hidden_rest(str(length * sixteenth), voice, staff)
            rest.find("type").text = kind
            rests.append(rest)
            sixteenths -= length
    return rests


def filled_to_barlines(measure: ET.Element, voice: str, sixteenth: int) -> bool:
    """Replaces the voice's forward with hidden rests and pads the voice with hidden rests to the bar's end; False
    (measure unchanged) where a gap is not a whole number of sixteenths."""
    placed, end = placed_notes(measure)
    mine = [p for p in placed if p.note.findtext("voice") == voice]
    last = max(p.onset + int(p.note.findtext("duration")) for p in mine)
    forward = next((f for f in measure.findall("forward") if f.findtext("voice") == voice), None)
    gaps = [end - last] + ([int(forward.findtext("duration"))] if forward is not None else [])
    if any(g % sixteenth for g in gaps):
        return False
    staff = mine[0].note.findtext("staff")
    if forward is not None:
        at = list(measure).index(forward)
        measure.remove(forward)
        for k, rest in enumerate(hidden_rests(gaps[1] // sixteenth, sixteenth, voice, staff)):
            measure.insert(at + k, rest)
    measure.extend(hidden_rests((end - last) // sixteenth, sixteenth, voice, staff))
    return True


def across(measure: ET.Element, clefs: Clefs, index: int) -> bool:
    """Moves the odd notes of the measure's first run to the other staff, one voice under one two-level beam, in
    place; False (measure unchanged) where it has no run that can cross."""
    run = first_run(measure)
    if run is None:
        return False
    staff = run[0].note.findtext("staff")
    target = "2" if staff == "1" else "1"
    moving = [p for k, p in enumerate(run) if k % 2 == 1]
    if not all(fits_on(p.note, target, clefs, index, p.onset) for p in moving):
        return False
    if any(p.note.find("notations/slur") is not None for p in run):
        return False  # Verovio draws a slur between the staves as a loop across the system (split_triplets_v2)
    placed, _ = placed_notes(measure)
    span = (run[0].onset, run[-1].onset + int(run[-1].note.findtext("duration")))
    neighbours = others_sounding(placed, target, span, None)
    moved = [midi(p.note) for p in moving]
    if neighbours and not (max(moved) < min(map(midi, neighbours)) or min(moved) > max(map(midi, neighbours))):
        return False  # the moved notes would sit among the other staff's own
    unbeam_run_neighbours(measure, run)
    # A moved note keeps its <stem>, so the label's stem word is the one Verovio is told to draw. Left to the engraver
    # (until 2026-12-15), 0.5% of moved notes were drawn against the stem word their label inherited from the run note
    # before them (EXPERIMENTS.md 2026-12-14, "Shared-beams cross-staff stem labels"); kept, 0.15%: where a group's
    # stems cannot all be drawn as given about one beam, Verovio still settles them (scratch/2026-12-15_final_run).
    for p in moving:
        p.note.find("staff").text = target
    sixteenth = int(run[0].note.findtext("duration"))
    beamed_by_beat([p.note for p in run], [p.onset for p in run], 4 * sixteenth)
    with_second_beam_level(measure, run[0].note.findtext("voice", "1"))
    return True


def same_staff(measure: ET.Element, divisions: int, clefs: Clefs, index: int) -> bool:
    """seq.interlocking's same-staff split, both voices labelled with both beam levels and the new voice filled to
    both barlines; False (measure unchanged) where it has no run to split."""
    run = first_run(measure)
    if run is None:
        return False
    voice, sixteenth = run[0].note.findtext("voice", "1"), int(run[0].note.findtext("duration"))
    trial = ET.fromstring(ET.tostring(measure))
    if not interlock(trial, "same staff", divisions, clefs, index):
        return False
    new_voice = str(max(int(v.text) for v in trial.iter("voice") if v.text and v.text.isdigit()))
    if not filled_to_barlines(trial, new_voice, sixteenth):
        return False
    for v in (voice, new_voice):
        with_second_beam_level(trial, v)
    measure[:] = list(trial)
    return True


def shared_beams(part: ET.Element, rng: random.Random) -> int:
    """Splits runs in the part's measures (one a measure, by one form for the whole system); returns how many."""
    form = "across" if rng.random() < ACROSS_SHARE else "same staff"
    if form == "across" and not any(s.text == "2" for s in part.iter("staves")):
        form = "same staff"
    divisions, clefs = divisions_in_force(part), Clefs(part)
    split = 0
    for k, measure in enumerate(part.findall("measure")):
        if rng.random() >= SPLIT_SHARE:
            continue
        done = across(measure, clefs, k) if form == "across" else same_staff(measure, divisions[k], clefs, k)
        split += done
    return split
