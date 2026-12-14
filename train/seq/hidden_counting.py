"""Hidden tuplets restored by counting, where the reader leaves them plain.

A hidden-number group reads as plain notes, so its voice overfills the bar. Counting walks such a
voice and asks which of its runs, read as hidden tuplets, make it end exactly on the bar: three
notes of one plain length as 3:2, five as 5:4 (a 6:4 is two 3:2 here, which the scorer counts as
the same when hidden), each starting on a multiple of its own span. A voice with exactly one
such filling gets it. A voice with several gets the one the reader itself scores highest
(teacher-forced on the system's crop), when a scorer is given; otherwise it is left as read.
The model cannot count (EXPERIMENTS.md, 2026-11-20), so this is done after it; the user accepted
the deterministic step on 2026-12-04 although a single filling is wrong when the bar is misread
elsewhere (Solution Review "invented tuplets", Q4: right in 80 voices, wrong in 15).
Every voice it fills, chooses for, or leaves is counted (CountingTally) for the page's report.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, replace
from fractions import Fraction
from typing import Callable

from seq.lmx_tuplets import NOTE_START, PITCH, TUPLET, Note, Voice, bars_in_force, measures_of

RATIOS = {3: Fraction(2, 3), 5: Fraction(4, 5)}
RATIO_TOKEN = {3: "3in2", 5: "5in4"}
MEASURE_START = Fraction(0)
MOST_FILLINGS = 64  # a voice with more ways to fill is left as read (counted)
BEFORE_TUPLET_MARKS = re.compile(r"^(stem:|staff:|beam:|tied:stop$|sharp$|flat$|natural$|double-sharp$|flat-flat$"
                                 r"|voice:|\d+in\d+$)")

Run = tuple[int, int]  # (first event, size)
# score(reading, alternatives) -> the reader's log-probability of the reading and of each alternative, in order
Scorer = Callable[[list[str], list[list[str]]], list[float]]


@dataclass(frozen=True)
class TimedNote:
    """An advancing note or rest of a voice, with the chord members written after it."""
    length: Fraction  # as written
    plain: Fraction   # with any tuplet ratio undone
    marked: bool
    notes: tuple[Note, ...]


class CountingTally(Counter):
    """Voices per outcome, and runs marked, over one or more systems."""

    def line(self) -> str:
        """For a page's report line."""
        return (f"{self['filled']} voices filled by counting, {self['chosen']} by the reader's choice, "
                f"{self['several left']} with several fillings left, {self['too many']} with too many, "
                f"{self['no filling']} overfull with none, {self['not modelled']} not counted (forward or measure rest)")


def timed_notes(voice: Voice, tokens: list[str]) -> list[TimedNote] | None:
    """The voice's advancing notes and rests in order; None if it holds what counting does not model (a forward,
    a whole-bar rest)."""
    heads = [e for e in voice.events if e.kind != "forward"]
    if voice.skipped or voice.measure_rest or len(heads) != len(voice.notes):
        return None
    timed: list[TimedNote] = []
    for note in voice.notes:
        if note.grace:
            continue
        if not note.advances:
            if timed:
                timed[-1] = replace(timed[-1], notes=timed[-1].notes + (note,))
            continue
        ratio = TUPLET.match(tokens[note.tuplet_at]) if note.marked else None
        plain = note.length * Fraction(int(ratio[1]), int(ratio[2])) if ratio else note.length
        timed.append(TimedNote(note.length, plain, note.marked, (note,)))
    return timed


def fillings(timed: list[TimedNote], start: Fraction, bar: Fraction) -> tuple[list[tuple[Run, ...]], bool]:
    """Every way of reading runs of unmarked notes and rests as hidden tuplets that ends the voice exactly on the bar,
    and whether there were more than MOST_FILLINGS."""
    found: list[tuple[Run, ...]] = []
    capped = False

    def walk(i: int, at: Fraction, runs: tuple[Run, ...]) -> None:
        nonlocal capped
        if len(found) >= MOST_FILLINGS:
            capped = True
            return
        if at > bar:
            return
        if i == len(timed):
            if at == bar and runs:
                found.append(runs)
            return
        walk(i + 1, at + timed[i].length, runs)
        if timed[i].marked:
            return
        for size, ratio in RATIOS.items():
            run = timed[i:i + size]
            if len(run) == size and not any(t.marked for t in run) and len({t.plain for t in run}) == 1:
                span = timed[i].plain * size * ratio
                if at % span == 0:
                    walk(i + size, at + span, runs + ((i, size),))

    if timed:
        walk(0, start, ())
    return found, capped


def with_ratios(tokens: list[str], timed: list[TimedNote], runs: tuple[Run, ...]) -> list[tuple[int, str]]:
    """Insertions (before index, token) writing each run's ratio after its notes' lengths, chord members too."""
    return [(note.duration_at + 1, RATIO_TOKEN[size]) for first, size in runs
            for t in timed[first:first + size] for note in t.notes]


def marks_end(tokens: list[str], duration_at: int) -> int:
    """Where a note's tuplet:start or tuplet:stop goes in the reader's own form: after its ratio and its stem, staff,
    beam and tie-stop marks."""
    i = duration_at + 1
    while i < len(tokens) and tokens[i] not in NOTE_START and not PITCH.match(tokens[i]) \
            and BEFORE_TUPLET_MARKS.match(tokens[i]):
        i += 1
    return i


def in_reader_form(tokens: list[str], timed: list[TimedNote], runs: tuple[Run, ...]) -> list[str]:
    """The reading with the runs written as the reader writes a hidden group (its ratios, tuplet:start tuplet:hidden
    on the first note, tuplet:stop on the last), for the reader to score."""
    inserts = [(at, 0, [token]) for at, token in with_ratios(tokens, timed, runs)]
    for first, size in runs:
        inserts.append((marks_end(tokens, timed[first].notes[0].duration_at), 1, ["tuplet:start", "tuplet:hidden"]))
        inserts.append((marks_end(tokens, timed[first + size - 1].notes[0].duration_at), 2, ["tuplet:stop"]))
    out = list(tokens)
    for at, _, new in sorted(inserts, key=lambda x: (x[0], x[1]), reverse=True):
        out[at:at] = new
    return out


@dataclass
class Overfull:
    """An overfull voice with more than one filling, waiting for the reader's choice."""
    timed: list[TimedNote]
    fillings: list[tuple[Run, ...]]


def counted_tuplets(lmx: str, bar: Fraction | None = None, score: Scorer | None = None,
                    tally: CountingTally | None = None, meter_bars: list[Fraction] | None = None) -> str:
    """The reading with hidden tuplets restored where counting fills an overfull voice exactly (see the module
    docstring). bar: the bar in force from earlier systems, as for the other page rules. score: the reader's own
    scorer, for voices with several fillings. tally: counts every voice's outcome. meter_bars: the meter model's bar
    for each measure, as for lmx_tuplets.bars_in_force."""
    tally = CountingTally() if tally is None else tally
    tokens = lmx.split()
    measures = measures_of(tokens)
    inserts: list[tuple[int, str]] = []
    undecided: list[Overfull] = []
    for measure, b in zip(measures, bars_in_force(tokens, bar, measures, meter_bars)):
        for voice in measure if b is not None else []:
            if not voice.notes or voice.total() <= b:
                continue
            timed = timed_notes(voice, tokens)
            if timed is None:
                tally["not modelled"] += 1
                continue
            # The page is written with every backup taken back to the measure's start
            # (seq_predict.rewind_to_measure_start), so each voice is counted from there, whatever backup the reader
            # wrote (138300 p009 bars 8 and 24 found no filling from the 1/4 their backups put them at).
            found, capped = fillings(timed, MEASURE_START, b)
            if capped:
                tally["too many"] += 1
            elif not found:
                tally["no filling"] += 1
            elif len(found) == 1:
                tally["filled"] += 1
                tally["runs marked"] += len(found[0])
                inserts += with_ratios(tokens, timed, found[0])
            else:
                undecided.append(Overfull(timed, found))
    inserts += readers_choice(tokens, undecided, score, tally)
    for at, token in sorted(inserts, reverse=True):
        tokens.insert(at, token)
    return " ".join(tokens)


def readers_choice(tokens: list[str], undecided: list[Overfull], score: Scorer | None,
                   tally: CountingTally) -> list[tuple[int, str]]:
    """For each voice with several fillings, the insertions of the one the reader scores highest; none without a
    scorer. All of a system's alternatives are scored in one call."""
    if not undecided:
        return []
    if score is None:
        tally["several left"] += len(undecided)
        return []
    alternatives = [in_reader_form(tokens, v.timed, runs) for v in undecided for runs in v.fillings]
    scores = score(tokens, alternatives)[1:]
    inserts, at = [], 0
    for v in undecided:
        own = scores[at:at + len(v.fillings)]
        at += len(v.fillings)
        best = v.fillings[own.index(max(own))]
        tally["chosen"] += 1
        tally["runs marked"] += len(best)
        inserts += with_ratios(tokens, v.timed, best)
    return inserts
