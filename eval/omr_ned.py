"""OMR-NED, the metric of the Transcoda paper, with its authors' code unchanged.

usage: omr_ned.py PREDICTIONS GOLD --out RESULTS.json [--pred-format kern|musicxml]
                  [--gold-format kern|musicxml] [--jobs N] [--ambiguous-marks] [--either-ottava]
                  [--either-display] [--whole-page-alignment] [--pooled-voices] [--either-voices]
                  [--gold-print-fixes FILE] [--slurs-by-onset] [--tuplet-spellings-as-written]

Runs in .venv-musicdiff (requirements-omr-ned.txt). PREDICTIONS and GOLD are directories of
<sample>.krn or <sample>.musicxml. A page that cannot be parsed or compared scores 100, the
authors' policy, as does one over the time or memory limit here, and a missing prediction.
The score is the mean over pages; lower is better. Each page runs in its own process:
musicdiff's edit distance can take tens of gigabytes on a bad prediction.

--either-ottava scores a MusicXML page with ottava signs twice, as drawn and with the signs folded
into the pitch, and keeps the better: the protocol's rule for both Corrected and Print standard.

--either-display is for the standards that do not hold a system to how the page draws two things
(As published, Corrected): a tuplet's number and bracket, and C or cut time against the numbers
4/4 or 2/2. Both pages are scored as if they drew them alike, so a hidden 3 costs nothing against a
shown one, nor C against 4/4. The tuplet's ratio and the meter are still charged.

--ambiguous-marks is for Print standard gold: where a reviewer could not tell a dot from a wedge
(gold_overrides.py), or the print fix either_staccato lists the note, a prediction's wedge is refunded
the edit a staccato would not have cost. A missing mark is still charged. Everything else is the
authors' metric.

--whole-page-alignment aligns bars by the authors' own edit costs over the whole page. Their
musicdiff first pins down the longest run of identical bars (Myers' diff) and aligns only between
those pins. That maximises identical bars, not the lowest cost: on a page of repeated bars it can
pin a bar to the wrong copy, and every bar between then counts as deleted and inserted. A correct
change that makes one more bar identical can then raise the score (Polish 017: 452 to 1,063 where
the whole-page alignment goes 376 to 352). Never higher than the authors' number; slower.

Voicing is the project's metric and the default here (the user, 2026-11-24; until then a --voicing
diagnostic beside the authors' default, 2026-11-17). musicdiff's
Voicing detail compares each bar voice by voice, each voice's notes as a sequence (voices paired
at least cost, their numbers ignored), and a chord as one object. The authors' default pools a
bar's notes and pairs them by pitch and onset, so it charges a note in the wrong voice nothing,
and one early error in a bar again for every later note it shifts (each deleted and inserted);
Voicing charges the wrong voice and the first error once (a voice's entry moved costs 1).
--pooled-voices scores with the authors' default instead, their slur charge too: an internal diagnostic only, never a
reported or decided number.

--either-voices allows the voice choices the print leaves open (2026-11-17, with the user; to be
revisited): notes of one onset and length split across voices, which the print can draw as one
chord (Polish 110 bar 8), and a shared note written in both voices (060 bar 25). Wherever either
page splits notes of one onset and length across voices, both pages move all their notes at that
place into one pooled voice, as one chord, each pitch once; so neither the split nor which voice
the chord continues is charged. With Voicing, voices elsewhere are still compared; pooled,
what remains is a doubled note counted once. Undercharges two voices the print does draw with
opposite stems in one rhythm: the kern gold records no stems to tell them apart.

Slurs are charged by the notes they join, not by when those notes sound: the project's default (the user,
2026-11-29); --slurs-by-onset charges them as the authors do, a diagnostic only. musicdiff places a slur by its first note's onset in the bar and its length in quarters, so where a rhythm error moves the
right notes (a hidden triplet read as plain eighths), the notes are charged and the slur again. A slur's onset and
length edits, or its deletion and reinsertion, are refunded where both its ends sit on notes the voice-by-voice
alignment paired with the gold slur's ends, holding the same pitches; any other edit to the slur is still charged.
Only lowers a score. Needs Voicing: the pooled default leaves no note pairs to read, so --pooled-voices charges
slurs by onset.

A reading's measure rest (MusicXML's <rest measure="yes"/>) fills its bar, whatever length it is written with: it
takes the bar's actual length (a pickup bar's too, from the music on its staves) and is compared as the whole-rest
glyph, in any meter, as gold's whole_bar_rest print fix makes gold's (2026-12-03, with the user). music21 gives it the
meter's length and types it by that (a dotted half in 3/4), or reads one with no <duration> beside another voice as
zero quarters. One sharing its voice with other notes would overfill the voice: it is compared as typed. A hidden one
(the reader's blank staff) is left alone, as musicdiff skips it. Each drawn measure rest written with another length,
or left as typed, is named on stderr and counted per page in the results' "measure_rests_written_otherwise". Applies
whenever this file parses the scores itself (Voicing, the default, or any option here); the authors' own path,
--pooled-voices alone, is left as theirs.

Two hidden spellings of one tuplet rhythm count as equal (the user, 2026-12-03): one hidden 6:4 against two hidden
3:2 on the same six sixteenths (Heller Op. 45 p019, Op. 38 p006 bar 23), where neither page draws a number. Only where
the groups start and end on the same notes of one staff and voice, every note has the same onset, length and pitches,
and nothing is drawn on either side (no number, no bracket); beams are compared as before (hidden_tuplets.py). Each
group so taken is named on stderr and counted per page in the results' "hidden_tuplet_spellings_equal".
--tuplet-spellings-as-written charges them as musicdiff does, 2 units a group: a diagnostic only, the scorer before
2026-12-03. Applies whenever this file parses the scores itself, as the measure-rest rule does.

Kern's `*met(C)` and `*met(C|)` are read as the common and cut time they print (the user, 2026-12-03). Humdrum spells
the mensural signs with capitals and modern common and cut time `*met(c)` and `*met(c|)`; converter21 maps only the
lower case and drops the capitals, as music21 has no mensural meter, so a gold that prints C under `*M4/4 *met(C)`
reached musicdiff as the numbers 4/4 and a reading of C was charged 3 units a staff. The capitals are respelled in
lower case before parsing (every one on the dev gold stands on the line under `*M4/4` or `*M2/2`), so C read
against them is equal and the numbers 4/4 read against them are charged, as against `*met(c)`; a gold `*M4/4` with
no `*met` stays the numbers. Each page's respelled signs are named on stderr and counted in the results'
"mensural_meter_signs_read_modern". Applies wherever this file parses kern.

--gold-print-fixes FILE sets on the parsed gold what the print draws and kern cannot say
(2026-11-17, with the user), before it is compared. One JSON object per line
(eval/polish_print_fixes.jsonl): page, bar (from 0, as the scorer counts), kind, reason, and
notes, each {"staff": "upper" or "lower", "onset": quarters into the bar (a string such as
"1/3"), "pitch": one it holds, as "B-3", and, where another note shares onset and pitch (a
tied note's second voice, a grace note), "length" in quarters, "0" for a grace; where two voices
share a notehead (Spec 5 Heller Op. 47 p038 bar 8, 2026-11-30), "voice", from 1 in the staff's
kern spine order}; a rest is {"staff", "onset", "rest": true, and "voice" where the staff has more
than one drawn rest there}. Kinds:
  beams            a beam joining notes on both staves, which music21 keeps as each note's beam
                   types on its own staff (lower: start, continue; upper: continue, stop); or a
                   beam on one staff that gold groups otherwise, leaves open or gives as flags
                   (2026-11-29): each note also has "types", its beam per level, from "start",
                   "continue", "stop", "partial-right", "partial-left"
  hide_accidental  the listed pitch's sign not drawn, where music21 draws one the print leaves
                   off (a note tied into a new system, a chord repeated in the bar); its parser
                   ignores kern's `y`, and musicdiff charges a sign only where it is drawn
  strong_accent    the listed note's plain accent is the print's vertical wedge
  slur             the print's arc runs between the two notes of "drawn" ([first, last]), where
                   the gold's slur joins the two of "notes" (an end a note off), or gold has
                   none ("notes" empty); a note in another bar than the fix's gives its "bar"
  whole_bar_rest   the listed rest fills its bar and the print draws it as the whole-rest glyph,
                   as editions do in any meter; kern has no way to say so, and music21 types gold's
                   2.r in 3/4 a dotted half (2026-12-03, with the user). Its type becomes whole, no
                   dots; its length stays the bar's
  either_staccato  the listed note's staccato is printed as a short vertical stroke, which the
                   print leaves between staccato and staccatissimo (Spec 5 Mendelssohn Op. 19b FE
                   mono, Op. 53 FE colour; 2026-12-03, with the user): flagged in gold as
                   gold_overrides.py flags Polish's, for --ambiguous-marks. Each note gives only
                   "staff", "onset", "pitch" and, where needed, "length", "voice", "bar"
A fix listing no notes (but a slur's), an either_staccato note with another key or no staccato, a
listed note or rest found nowhere, or twice, a hidden sign on a pitch with none, a whole-bar rest
that does not fill its bar, or a gold slur not found once between the listed notes, fails the
page: a correction never silently does nothing.
"""
from __future__ import annotations

import argparse
import dataclasses
import functools
import importlib.util
import json
import multiprocessing as mp
import os
import re
import resource
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections import defaultdict
from fractions import Fraction
from pathlib import Path
from typing import NamedTuple

from gold_overrides import AMBIGUOUS_COLOR
from hidden_tuplets import with_hidden_tuplet_spellings_alike

ROOT = Path(__file__).resolve().parent.parent
AUTHORS_METRIC = Path(os.environ.get("NW_DATA", ROOT / "data")) / "raw/transcoda_repo/src/src/evaluation/omr_ned.py"
PAGE_MEMORY_BYTES = 6 << 30
PAGE_TIMEOUT_S = 900
FAILED = 100.0
SUFFIX = {"kern": ".krn", "musicxml": ".musicxml"}
MENSURAL_METER = re.compile(r"(?<![^\t\n])\*met\((C\|?)\)(?![^\t\n])")  # a whole kern token: *met(C) or *met(C|)


class PageResult(NamedTuple):
    score: float | None
    error: str | None
    hidden_tuplet_spellings_equal: int = 0
    measure_rests_written_otherwise: int = 0
    mensural_meter_signs_read_modern: int = 0


@dataclasses.dataclass(frozen=True)
class Options:
    ambiguous_marks: bool = False
    whole_page_alignment: bool = False
    either_display: bool = False
    voicing: bool = True
    either_voices: bool = False
    gold_print_fixes: Path | None = None
    slurs_by_note: bool = True
    hidden_tuplet_spellings_alike: bool = True

    def __post_init__(self):
        if self.slurs_by_note and not self.voicing:
            raise ValueError("slurs by note read the voice-by-voice alignment's note pairs; pooled voices make none")

    def detail(self) -> int:
        from musicdiff import DetailLevel  # polish_report.py imports this module from the training venv, which lacks musicdiff
        return DetailLevel.Default | DetailLevel.Voicing if self.voicing else DetailLevel.Default


def one_block_of_bars(original, compare_to):
    return [{"original": list(original), "compare_to": list(compare_to)}]


def authors_metric():
    spec = importlib.util.spec_from_file_location("transcoda_omr_ned", AUTHORS_METRIC)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses look their module up by name
    spec.loader.exec_module(module)
    with_voices_paired_by_cost(module.Comparison)
    with_note_pairs_listed(module.Comparison)
    return module


def with_voices_paired_by_cost(comparison) -> None:
    """musicdiff's voice pairing (Comparison._voices_coupling_recursive) with its free-pair test fixed. It tries every
    one-to-one pairing of a bar's reading voices with gold's, a voice left over deleted or inserted whole, and keeps
    the cheapest. A pair costs nothing only when its two voices are equal; musicdiff tested the reading's voice
    against gold's first remaining voice instead of the one it pairs it with, so a reading whose first voice matched
    gold's first could pair that voice with any gold voice for free: a melody written twice stood in for a dropped
    inner voice at no cost (Czerny Op. 821 p046 bars 1, 2, 7; 135 units on 16 single-pass dev bars, all lowered).
    Found 2026-11-30 (Problem Review: voice numbering the print leaves open); the user had it fixed. Same search,
    same order of choices, same operations otherwise."""
    def paired(original, compare_to):
        if not original and not compare_to:
            return [], 0
        if not original:
            operations, cost = paired(original, compare_to[1:])
            return operations + [("voiceins", None, compare_to[0], compare_to[0].notation_size())], \
                cost + compare_to[0].notation_size()
        if not compare_to:
            operations, cost = paired(original[1:], compare_to)
            return operations + [("voicedel", original[0], None, original[0].notation_size())], \
                cost + original[0].notation_size()
        operations, cost = paired(original[1:], compare_to)
        choices = [(cost + original[0].notation_size(),
                    operations + [("voicedel", original[0], None, original[0].notation_size())])]
        for i, theirs in enumerate(compare_to):
            operations, cost = paired(original[1:], compare_to[:i] + compare_to[i + 1:])
            if theirs != original[0]:
                inside, inside_cost = comparison._inside_bars_diff_lin(original[0].annot_notes, theirs.annot_notes)
                operations, cost = operations + inside, cost + inside_cost
            choices.append((cost, operations))
        cost, operations = min(choices, key=lambda choice: choice[0])  # first of the cheapest, as musicdiff takes it
        return operations, cost
    comparison._voices_coupling_recursive = staticmethod(paired)


def with_note_pairs_listed(comparison) -> None:
    """musicdiff's alignment of two voices' notes, also listing each pair it lines up as a free ("notepair", reading's
    note, gold's note) operation, by general-note id: the alignment keeps no other record of the notes it did not
    charge. It is in order, so the notes it neither deletes nor inserts line up one to one. A voice or bar equal to
    its partner is never aligned, so note_pairs pairs those. The memoizer deep-copies operations, so ids, not
    the annotated notes, carry over."""
    align = comparison._inside_bars_diff_lin

    def aligned(original, compare_to):
        operations, cost = align(original, compare_to)
        operations = [op for op in operations if op[0] != "notepair"]  # the recursion's own pairs, of shorter tails
        dropped = {op[1].general_note for op in operations if op[0] == "notedel"}
        added = {op[2].general_note for op in operations if op[0] == "noteins"}
        kept = [note.general_note for note in original if note.general_note not in dropped]
        matched = [note.general_note for note in compare_to if note.general_note not in added]
        return operations + [("notepair", ours, theirs, 0) for ours, theirs in zip(kept, matched)], cost

    comparison._inside_bars_diff_lin = staticmethod(aligned)


def ambiguous_notes(score) -> set[int]:
    """Ids of the notes and chords flagged in gold, a chord on itself (either_staccato) or on any of its notes (kern's
    signifier); the metric's annotations keep these ids."""
    flagged = lambda note: note.hasStyleInformation and note.style.color == AMBIGUOUS_COLOR
    return {general.id for general in score.recurse().notes
            if any(flagged(note) for note in [general, *(general.notes if general.isChord else [])])}


def wedge_refund(operations, ambiguous: set[int]) -> int:
    return sum(operation[3] for operation in operations if operation[0] == "editarticulation"
               and operation[2].general_note in ambiguous and "staccatissimo" in operation[1].articulations)


TIMING_EDITS = {"extraoffsetedit", "extradurationedit"}


def general_notes(score) -> dict:
    """Each note or chord by its general-note id, as the annotated notes name them, also under its chord's notes' ids."""
    found = {}
    for general in score.recurse().notes:
        for element in [general] + (list(general.notes) if general.isChord else []):
            found[element.id] = general
    return found


def slur_ends(score, notes: dict) -> dict:
    return {slur.id: (notes[slur.getFirst().id], notes[slur.getLast().id])
            for slur in score.spannerBundle.getByClass("Slur") if slur.getFirst().id in notes and slur.getLast().id in notes}


def sounded(general) -> set[str]:
    return {pitch.nameWithOctave for pitch in general.pitches}


def note_pairs(operations, pred_ann, gold_ann) -> dict:
    """The reading's general-note id -> the gold's it is lined up with: the pairs the alignment listed, then the notes
    of each voice it never aligned because it equals its partner. Bars pair in order once the deleted and inserted
    ones are left out, as the bar alignment is in order too; there an unpaired voice pairs with an equal one."""
    paired = {op[1]: op[2] for op in operations if op[0] == "notepair"}
    dropped = {op[1].measure for op in operations if op[0] == "delbar"}
    added = {op[2].measure for op in operations if op[0] == "insbar"}
    for ours, theirs in zip(pred_ann.part_list, gold_ann.part_list):
        bars = zip([bar for bar in ours.bar_list if bar.measure not in dropped], [bar for bar in theirs.bar_list if bar.measure not in added])
        for our_bar, their_bar in bars:
            taken = set(paired.values())
            open_voices = [voice for voice in their_bar.voices_list if not taken & {note.general_note for note in voice.annot_notes}]
            for voice in our_bar.voices_list:
                partner = next((other for other in open_voices if other == voice), None)
                if partner is not None and not paired.keys() & {note.general_note for note in voice.annot_notes}:
                    open_voices.remove(partner)
                    paired.update((mine.general_note, gold.general_note) for mine, gold in zip(voice.annot_notes, partner.annot_notes))
    return paired


def slur_timing_refunds(operations, pred_ann, gold_ann, pred_score, gold_score, comparison) -> dict[int, int]:
    """Each reading's slur (by id) whose two ends sit on the notes the alignment paired with a gold slur's ends, of
    the same pitches, and the timing charge it is refunded. musicdiff places a slur by its first note's onset and its
    length in quarters, so a rhythm error that moves the right notes is charged once on the notes and again on the slur."""
    pred_notes, gold_notes = general_notes(pred_score), general_notes(gold_score)
    paired = note_pairs(operations, pred_ann, gold_ann)
    ours, theirs = slur_ends(pred_score, pred_notes), slur_ends(gold_score, gold_notes)

    def on_gold_ends(pred_slur: int, gold_slur: int) -> bool:
        return pred_slur in ours and gold_slur in theirs and all(
            paired.get(mine.id) == gold.id and sounded(mine) == sounded(gold) for mine, gold in zip(ours[pred_slur], theirs[gold_slur]))

    refunds = defaultdict(int)
    for op in operations:
        if op[0] in TIMING_EDITS and op[1].kind == "slur" and on_gold_ends(op[1].extra, op[2].extra):
            refunds[op[1].extra] += op[3]
    unpaired_gold = [op for op in operations if op[0] == "extrains" and op[2].kind == "slur"]
    for deleted in (op for op in operations if op[0] == "extradel" and op[1].kind == "slur"):
        inserted = next((op for op in unpaired_gold if on_gold_ends(deleted[1].extra, op[2].extra)), None)
        if inserted:
            unpaired_gold.remove(inserted)
            other_edits = [op for op in comparison._annotated_extra_diff(deleted[1], inserted[2])[0] if op[0] not in TIMING_EDITS]
            refunds[deleted[1].extra] += deleted[3] + inserted[3] - sum(op[3] for op in other_edits)
    return dict(refunds)


def mensural_meter_signs(kern: str) -> int:
    return len(MENSURAL_METER.findall(kern))


def with_modern_meter_signs(kern: str) -> str:
    """`*met(C)` and `*met(C|)` spelled `*met(c)` and `*met(c|)`, the spelling converter21 reads as common and cut time."""
    return MENSURAL_METER.sub(lambda sign: f"*met({sign[1].lower()})", kern)


def parsed_as_authors_do(metric, path: Path, prediction: bool):
    """A score as compute_omr_ned would read it, its kern meter signs read as the page prints them. Their **kern often
    has no header line (the published gold, Transcoda's output), and without one the parser silently returns an empty
    score, which then scores 100. A prediction's syntax errors are repaired and counted."""
    m21 = metric.m21
    if path.suffix != SUFFIX["kern"]:
        return m21.converter.parse(str(path), forceSource=True)
    with tempfile.NamedTemporaryFile("w", suffix=SUFFIX["kern"], encoding="utf-8") as kern:
        kern.write(metric._ensure_kern_header(with_modern_meter_signs(path.read_text())))
        kern.flush()
        return m21.converter.parse(kern.name, forceSource=True, acceptSyntaxErrors=prediction)


def draw_display_alike(score) -> None:
    """musicdiff reads a tuplet's display (number shown, bracket) from its first note, and a time
    signature's symbol in place of its numbers."""
    for note in score.recurse().notesAndRests:
        for tuplet in note.duration.tuplets:
            tuplet.tupletActualShow, tuplet.tupletNormalShow, tuplet.bracket, tuplet.placement = "number", None, False, None
    for time in score.recurse().getElementsByClass("TimeSignature"):
        time.symbol = ""


Place = tuple[int, int, "Fraction", "Fraction"]   # part, measure, onset, length


def timed_notes(score):
    """Each voiced note's place, with the note and its voice (grace notes take no place)."""
    for p, part in enumerate(score.parts):
        for m, measure in enumerate(part.getElementsByClass("Measure")):
            for voice in measure.voices:
                for note in voice.notes:
                    if not note.duration.isGrace:
                        yield (p, m, Fraction(note.getOffsetInHierarchy(measure)), Fraction(note.quarterLength)), note, voice


def split_places(score) -> set[Place]:
    """Where notes of one onset and length stand in more than one voice of a staff."""
    voices_at = defaultdict(set)
    for place, _, voice in timed_notes(score):
        voices_at[place].add(id(voice))
    return {place for place, voices in voices_at.items() if len(voices) > 1}


def all_in_voices(score, m21) -> None:
    """A measure's notes and rests outside any voice put into one, so a pooled voice beside them
    leaves them compared (musicdiff reads only a measure's voices once it has any)."""
    for measure in score.recurse().getElementsByClass("Measure"):
        loose = list(measure.getElementsByClass("GeneralNote"))
        if loose and not measure.voices:
            voice = m21.stream.Voice(id="1")
            for element in loose:
                offset = element.getOffsetBySite(measure)
                measure.remove(element)
                voice.insert(offset, element)
            measure.insert(0, voice)


def with_places_pooled(score, places: set[Place], m21) -> None:
    pooled = defaultdict(set)
    for place, note, voice in list(timed_notes(score)):
        if place in places:
            pooled[place].update(p.nameWithOctave for p in note.pitches)
            voice.remove(note)
    measures = {(p, m): measure for p, part in enumerate(score.parts) for m, measure in enumerate(part.getElementsByClass("Measure"))}
    pools = {}
    for (p, m, onset, length), pitches in sorted(pooled.items()):
        pool = pools.get((p, m))
        if pool is None:
            pool = pools[(p, m)] = m21.stream.Voice(id="pooled")
            measures[(p, m)].insert(0, pool)
        pool.insert(float(onset), m21.chord.Chord(sorted(pitches, key=lambda name: m21.pitch.Pitch(name).ps),
                                                    quarterLength=length))


def with_open_voice_choices_alike(pred_score, gold_score, m21) -> None:
    for score in (pred_score, gold_score):
        all_in_voices(score, m21)
    places = split_places(pred_score) | split_places(gold_score)
    for score in (pred_score, gold_score):
        with_places_pooled(score, places, m21)


STAVES = {"upper": 0, "lower": 1}


def print_fixes(path: Path, page: str) -> list[dict]:
    return [c for c in map(json.loads, filter(str.strip, path.read_text().splitlines())) if c["page"] == page]


def listed_place(score, bar: int, entry: dict):
    """The listed entry's measure, and where in it to look: its voice if it names one."""
    measure = list(score.parts[STAVES[entry["staff"]]].getElementsByClass("Measure"))[bar]
    return measure, list(measure.voices)[entry["voice"] - 1] if "voice" in entry else measure


def listed_rest(score, bar: int, rest: dict):
    measure, searched = listed_place(score, bar, rest)
    found = [r for r in searched.recurse().getElementsByClass("Rest")
             if not r.style.hideObjectOnPrint and Fraction(r.getOffsetInHierarchy(measure)) == Fraction(rest["onset"])]
    if len(found) != 1:
        raise ValueError(f"bar {bar}, {rest['staff']} staff, rest at {rest['onset']}: {len(found)} drawn rests, not 1")
    return found[0]


def listed_note(score, bar: int, note: dict):
    if note.get("rest"):
        return listed_rest(score, bar, note)
    measure, searched = listed_place(score, bar, note)
    onset = Fraction(note["onset"])
    found = [n for n in searched.recurse().notes
             if Fraction(n.getOffsetInHierarchy(measure)) == onset and note["pitch"] in (p.nameWithOctave for p in n.pitches)
             and ("length" not in note or Fraction(n.quarterLength) == Fraction(note["length"]))]
    if len(found) != 1:
        raise ValueError(f"bar {bar}, {note['staff']} staff, {note['pitch']} at {note['onset']}: {len(found)} notes, not 1")
    return found[0]


def with_beams_set(found, note: dict, m21) -> None:
    beams = m21.beam.Beams()
    for kind in note["types"]:
        beams.append(*kind.split("-"))
    found.beams = beams


def with_accidental_hidden(found, note: dict, m21) -> None:
    pitch = next(p for p in found.pitches if p.nameWithOctave == note["pitch"])
    if pitch.accidental is None:
        raise ValueError(f"{note['pitch']} at {note['onset']}: no accidental to hide")
    pitch.accidental.displayStatus = False


def with_strong_accent(found, note: dict, m21) -> None:
    """The print draws a strong accent (a vertical wedge) where the gold has kern's plain accent `^`, which converter21
    reads as an accent (Spec 5's Heller and Trente etudes, 2026-11-22)."""
    accents = [a for a in found.articulations if type(a) is m21.articulations.Accent]
    if not accents:
        raise ValueError(f"{note['pitch']} at {note['onset']}: no accent to make strong")
    found.articulations = [a for a in found.articulations if a not in accents] + [m21.articulations.StrongAccent()]


def drawn_as_whole_rest(rest) -> None:
    rest.duration.linked = False  # the glyph changes, the bar's timing does not
    rest.duration.type, rest.duration.dots = "whole", 0


def with_whole_rest_drawn(found, rest: dict, m21) -> None:
    bar = found.getContextByClass(m21.stream.Measure).barDuration.quarterLength
    if Fraction(found.quarterLength) != Fraction(bar):
        raise ValueError(f"{rest['staff']} staff, rest at {rest['onset']}: {found.quarterLength} quarters, not its bar's {bar}")
    drawn_as_whole_rest(found)


def is_measure_rest(note) -> bool:
    return note.isRest and note.fullMeasure is True


def is_drawn(note) -> bool:
    return not note.style.hideObjectOnPrint


def bar_length(measures: list) -> Fraction:
    """How long one bar of the page is: where its last note or rest that is not a measure rest ends, on any staff (a
    pickup bar is as long as its music); a bar of measure rests alone is as long as its meter says."""
    ends = [Fraction(note.getOffsetInHierarchy(measure)) + Fraction(note.quarterLength)
            for measure in measures for note in measure.recurse().notesAndRests if not is_measure_rest(note)]
    return max(ends) if ends else Fraction(measures[0].barDuration.quarterLength)


def with_rest_filling_its_bar(rest, bar: Fraction, measure) -> str | None:
    """The measure rest made its bar's length and the whole-rest glyph; what was off about it, if anything."""
    beside = [note for note in rest.activeSite.notesAndRests if note is not rest]
    if beside:
        return f"bar {measure.number}: beside {len(beside)} notes or rests in its voice, compared as typed"
    written = Fraction(rest.quarterLength)
    rest.quarterLength = bar
    drawn_as_whole_rest(rest)
    if written == bar:
        return None
    return f"bar {measure.number}: {'no length' if written == 0 else f'{written} quarters'} made the bar's {bar}"


def with_measure_rests_full(score, m21) -> list[str]:
    """A reading's <rest measure="yes"/> fills its bar whatever length it is written with (the user, 2026-12-03): it
    takes the bar's actual length (a pickup's too) and the whole-rest glyph, which musicdiff compares by type. music21
    gives it the meter's length and types it by that (a dotted half in 3/4; too long in a pickup, or where the reading
    writes no meter), or reads one with no <duration> beside another voice as zero quarters. One sharing its voice with other notes would overfill the voice and is left as typed. A hidden
    one (print-object="no", the reader's blank staff) is left alone: musicdiff skips what is not drawn. Returns a line
    for each measure rest written with another length, or left as typed."""
    parts = [list(part.getElementsByClass(m21.stream.Measure)) for part in score.parts]
    off = []
    for measures in parts:
        for i, measure in enumerate(measures):
            rests = [note for note in measure.recurse().notesAndRests if is_measure_rest(note) and is_drawn(note)]
            if rests:
                bar = bar_length([staff[i] for staff in parts if i < len(staff)])
                off += [line for rest in rests if (line := with_rest_filling_its_bar(rest, bar, measure))]
    return off


def parsed_reading(metric, path: Path) -> tuple:
    """A reading parsed as the authors do, with its measure rests filling their bars, and how many were written with
    another length or left as typed; each is named on stderr."""
    score = parsed_as_authors_do(metric, path, prediction=True)
    off = with_measure_rests_full(score, metric.m21)
    if off:
        print(f"{path.stem}: {len(off)} measure rests written otherwise ({'; '.join(off)})", file=sys.stderr)
    return score, len(off)


def fixed_notes(score, fix: dict) -> list:
    return [listed_note(score, note.get("bar", fix["bar"]), note) for note in fix["notes"]]


def gold_slur(first, last, m21):
    slurs = [s for s in first.getSpannerSites([m21.spanner.Slur]) if s.getFirst() is first and s.getLast() is last]
    if len(slurs) != 1:
        raise ValueError(f"{len(slurs)} slurs from {first.pitches[0].nameWithOctave} to {last.pitches[0].nameWithOctave}, not 1")
    return slurs[0]


def with_slur_drawn(score, fix: dict, m21) -> None:
    """The gold's slur moved onto the notes the print's arc joins (Spec 5 Op. 67 p010: gold ends every slur of one
    figure at its beam split, the print a note later, 2026-11-29), or added where the gold has none."""
    first, last = (listed_note(score, note.get("bar", fix["bar"]), note) for note in fix["drawn"])
    if not fix["notes"]:
        first.getContextByClass(m21.stream.Part).insert(0, m21.spanner.Slur(first, last))
        return
    gold_first, gold_last = fixed_notes(score, fix)
    slur = gold_slur(gold_first, gold_last, m21)
    for gold_end, drawn_end in ((gold_first, first), (gold_last, last)):
        if drawn_end is not gold_end:
            slur.replaceSpannedElement(gold_end, drawn_end)


EITHER_STACCATO_KEYS = {"staff", "onset", "pitch", "length", "voice", "bar"}


def with_either_staccato(found, note: dict, m21) -> None:
    """Gold's staccato on the listed note flagged as one the print leaves between staccato and staccatissimo, the way
    gold_overrides.py flags Polish's, so --ambiguous-marks refunds a staccatissimo read there."""
    if not note.keys() <= EITHER_STACCATO_KEYS:
        unknown = sorted(note.keys() - EITHER_STACCATO_KEYS)
        raise ValueError(f"{note['pitch']} at {note['onset']}: either_staccato takes no {unknown}")
    if not any(type(a) is m21.articulations.Staccato for a in found.articulations):
        raise ValueError(f"{note['pitch']} at {note['onset']}: no staccato to accept either mark for")
    found.style.color = AMBIGUOUS_COLOR


PRINT_FIXES = {"beams": with_beams_set, "hide_accidental": with_accidental_hidden, "strong_accent": with_strong_accent,
               "whole_bar_rest": with_whole_rest_drawn, "either_staccato": with_either_staccato}
FIXES_OF_A_SPAN = {"slur": with_slur_drawn}


def with_print_fixes(score, fixes: list[dict], m21) -> None:
    for fix in fixes:
        if fix["kind"] in FIXES_OF_A_SPAN:
            FIXES_OF_A_SPAN[fix["kind"]](score, fix, m21)
            continue
        if not fix["notes"]:
            raise ValueError(f"bar {fix['bar']}, {fix['kind']}: no notes listed")
        for found, note in zip(fixed_notes(score, fix), fix["notes"]):
            PRINT_FIXES[fix["kind"]](found, note, m21)


def respelled_hidden_tuplets(pred_score, gold_score, page: str) -> int:
    """The reading's hidden tuplet groups respelled as gold's where the two print alike, each named on stderr."""
    from musicdiff.m21utils import M21Utils  # polish_report.py imports this module from the training venv, which lacks musicdiff
    taken = with_hidden_tuplet_spellings_alike(pred_score, gold_score, M21Utils)
    if taken:
        print(f"{page}: {len(taken)} hidden tuplet spellings scored as equal ({'; '.join(map(str, taken))})", file=sys.stderr)
    return len(taken)


def meter_signs_read_modern(pred: Path, gold: Path) -> int:
    """How many `*met(C)` and `*met(C|)` the two pages' kern holds, each side named on stderr."""
    counts = {side: mensural_meter_signs(path.read_text()) for side, path in (("reading", pred), ("gold", gold))
              if path.suffix == SUFFIX["kern"]}
    if any(counts.values()):
        print(f"{gold.stem}: kern *met(C) or *met(C|) read as common or cut time "
              f"({', '.join(f'{side} {n}' for side, n in counts.items() if n)})", file=sys.stderr)
    return sum(counts.values())


def compare_parsed(metric, pred: Path, gold: Path, options: Options) -> PageResult:
    """The authors' formula on scores parsed here, also for two files of different formats, which
    they never compare."""
    meter_signs = meter_signs_read_modern(pred, gold)
    gold_score = parsed_as_authors_do(metric, gold, prediction=False)
    pred_score, rests_written_otherwise = parsed_reading(metric, pred)
    if options.gold_print_fixes:
        with_print_fixes(gold_score, print_fixes(options.gold_print_fixes, gold.stem), metric.m21)
    respelled = respelled_hidden_tuplets(pred_score, gold_score, gold.stem) if options.hidden_tuplet_spellings_alike else 0
    if options.either_display:
        draw_display_alike(gold_score)
        draw_display_alike(pred_score)
    if options.either_voices:
        with_open_voice_choices_alike(pred_score, gold_score, metric.m21)
    pred_ann = metric.AnnScore(pred_score, options.detail())
    gold_ann = metric.AnnScore(gold_score, options.detail())
    operations, distance = metric.Comparison.annotated_scores_diff(pred_ann, gold_ann)
    if options.ambiguous_marks:
        distance -= wedge_refund(operations, ambiguous_notes(gold_score))
    if options.slurs_by_note:
        distance -= sum(slur_timing_refunds(operations, pred_ann, gold_ann, pred_score, gold_score, metric.Comparison).values())
    total = pred_ann.notation_size() + gold_ann.notation_size()
    return PageResult(min(100.0 * (distance + pred_ann.num_syntax_errors_fixed) / total, 100.0) if total else 0.0, None, respelled,
                      rests_written_otherwise, meter_signs)


def score_page(pred: Path, gold: Path, pred_format: str, gold_format: str, options: Options, answer) -> None:
    resource.setrlimit(resource.RLIMIT_AS, (PAGE_MEMORY_BYTES, PAGE_MEMORY_BYTES))
    try:
        metric = authors_metric()
        if options.whole_page_alignment:
            metric.Comparison._non_common_subsequences_of_measures = staticmethod(one_block_of_bars)
        if pred_format != gold_format or options.ambiguous_marks or options.either_display or options.voicing or options.either_voices \
                or options.gold_print_fixes or options.slurs_by_note or options.hidden_tuplet_spellings_alike:
            answer.send(compare_parsed(metric, pred, gold, options))
            return
        compute = metric.compute_omr_ned if pred_format == "kern" else metric.compute_omr_ned_from_musicxml
        result = compute(pred.read_text(), gold.read_text())
        answer.send(PageResult(result.omr_ned, result.parse_error))
    except BaseException as e:  # noqa: B902  MemoryError and RecursionError count as failed pages
        answer.send(PageResult(None, f"{type(e).__name__}: {str(e)[:150]}"))


def page_score(job: tuple[Path, Path, str, str, Options]) -> tuple[str, PageResult]:
    """The page's name and result; a failed page scores FAILED."""
    pred, gold, pred_format, gold_format, options = job
    if not pred.exists():
        return gold.stem, PageResult(FAILED, "no prediction")
    receive, send = mp.Pipe(duplex=False)
    worker = mp.get_context("spawn").Process(target=score_page, args=(pred, gold, pred_format, gold_format, options, send))
    worker.start()
    send.close()
    answered = receive.poll(PAGE_TIMEOUT_S)
    try:
        result = receive.recv() if answered else PageResult(None, "timed out")
    except EOFError:
        result = PageResult(None, "worker died")
    worker.kill()
    worker.join()
    return gold.stem, result._replace(score=FAILED) if result.score is None else result


def without_octave_shifts(musicxml: Path, folder: Path) -> Path:
    """A copy of the page with its ottava signs taken out. MusicXML keeps the sounding pitch
    under a sign, so what is left is the same music with the ottava folded into the pitch."""
    tree = ET.parse(musicxml)
    for measure in tree.getroot().iter("measure"):
        for direction in measure.findall("direction"):
            if direction.find("direction-type/octave-shift") is not None:
                measure.remove(direction)
    folded = folder / musicxml.name
    tree.write(folded)
    return folded


def better_of_signed_and_folded(job: tuple[Path, Path, str, str, Options], folder: Path) -> tuple[str, PageResult]:
    """The page's better score of its ottavas as signs and folded into the pitch: gold signs
    some and folds others, and Corrected gold folds all (docs/EVALUATION_PROTOCOL.md)."""
    signed = page_score(job)
    pred = job[0]
    if pred.suffix != SUFFIX["musicxml"] or not pred.exists() or "<octave-shift" not in pred.read_text():
        return signed
    folded = page_score((without_octave_shifts(pred, folder), *job[1:]))
    return min(signed, folded, key=lambda page: page[1].score)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("predictions", type=Path)
    ap.add_argument("gold", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--pred-format", choices=SUFFIX, default="kern")
    ap.add_argument("--gold-format", choices=SUFFIX, default="kern")
    ap.add_argument("--ambiguous-marks", action="store_true")
    ap.add_argument("--either-ottava", action="store_true",
                    help="each page's better score of its ottava signs kept and folded into the pitch")
    ap.add_argument("--either-display", action="store_true",
                    help="tuplet numbers shown or hidden, and C or 4/4, cost the same")
    ap.add_argument("--whole-page-alignment", action="store_true",
                    help="align bars by edit cost over the whole page, not between runs of identical bars")
    ap.add_argument("--pooled-voices", action="store_true",
                    help="the authors' default (a bar's voices pooled), an internal diagnostic: not the project's metric")
    ap.add_argument("--either-voices", action="store_true",
                    help="notes of one onset and length split across voices or not, and a shared note once or twice, cost the same")
    ap.add_argument("--gold-print-fixes", type=Path,
                    help="what the print draws and kern cannot say (beams across the staves, signs left off), set on the parsed gold")
    ap.add_argument("--slurs-by-onset", action="store_true",
                    help="slurs charged by their first note's onset and their length, as the authors do: a diagnostic only")
    ap.add_argument("--tuplet-spellings-as-written", action="store_true",
                    help="hidden 6:4 against two hidden 3:2 on the same notes charged, as musicdiff does: a diagnostic only")
    ap.add_argument("--jobs", type=int, default=4)
    args = ap.parse_args()
    golds = sorted(args.gold.glob("*" + SUFFIX[args.gold_format]))
    options = Options(args.ambiguous_marks, args.whole_page_alignment, args.either_display, not args.pooled_voices, args.either_voices,
                      args.gold_print_fixes, not (args.slurs_by_onset or args.pooled_voices),
                      not (args.tuplet_spellings_as_written or args.pooled_voices))
    jobs = [(args.predictions / (g.stem + SUFFIX[args.pred_format]), g, args.pred_format, args.gold_format, options) for g in golds]
    from multiprocessing.pool import ThreadPool
    with ThreadPool(args.jobs) as pool, tempfile.TemporaryDirectory() as folder:
        score = functools.partial(better_of_signed_and_folded, folder=Path(folder)) if args.either_ottava else page_score
        pages = pool.map(score, jobs)
    scores = {name: page.score for name, page in pages}
    errors = {name: page.error for name, page in pages if page.error}
    respelled = {name: page.hidden_tuplet_spellings_equal for name, page in pages if page.hidden_tuplet_spellings_equal}
    rests_off = {name: page.measure_rests_written_otherwise for name, page in pages if page.measure_rests_written_otherwise}
    meter_signs = {name: page.mensural_meter_signs_read_modern for name, page in pages if page.mensural_meter_signs_read_modern}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({"scores": scores, "errors": errors, "hidden_tuplet_spellings_equal": respelled,
                                     "measure_rests_written_otherwise": rests_off,
                                     "mensural_meter_signs_read_modern": meter_signs}, indent=0))
    print(f"OMR-NED {sum(scores.values()) / len(scores):.2f} over {len(scores)} pages, {len(errors)} failed, "
          f"{sum(respelled.values())} hidden tuplet groups scored as equal on {len(respelled)} pages, "
          f"{sum(rests_off.values())} measure rests written otherwise on {len(rests_off)} pages, "
          f"{sum(meter_signs.values())} kern *met(C) or *met(C|) read as common or cut time on {len(meter_signs)} pages")


if __name__ == "__main__":
    main()
