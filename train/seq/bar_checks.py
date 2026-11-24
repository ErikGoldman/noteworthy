"""Rules a reading keeps whatever the image shows, charged as the beam search writes it (seq.model.beam_readings):
a branch that breaks one falls behind the branches that keep it while they are all still in the beam, where
greedy decoding (or the referee, after the fact) can only take or leave whole readings.

  A voice stays inside its bar: no stretch between backups starts before the bar, or ends past it unless its
  unmarked groups read as tuplets would end it on the bar line (lmx_tuplets.insertions_for, as the page rules
  restore hidden tuplets). A bar no voice fills is not charged: a pickup, or a short bar before a repeat or an
  ending, looks the same (OLiMPiC dev v2 labels: 129 of 5,414 bars, against 78 starting early and 36 running
  over, those mostly crops whose meter is guessed wrong from a label with no time signature; the readings:
  300 and 373).
  A tie ends on the pitch it started from: a tied:stop on a pitch with no open tie of that pitch fails. A
  crop's first bar is not checked, its ties may come from the system before.

Each failure costs `weight` (log-probability). A stretch is settled when it is finished, by the backup after
it or the end of its bar; the stretch being written is charged on the way once it runs past 3/2 of the bar
(no restored triplet brings it back, a triplet shrinks its notes to 2/3), and again for each further bar it
runs on, so the charge cannot be put off. Charged only at a bar's end, branches put it off by never ending the
bar (2026-11-23, spec 4 hidden-tuplet crops: hidden rests, then one voice after another, to the token limit).
"""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Sequence

from .label_form import LabelForm
from .lmx_tuplets import LENGTHS, PITCH, TUPLET, Voice, bar_at_end, insertions_for, parse_measure
from .vocab import EOS

HOPELESS = Fraction(3, 2)  # of the bar: past this, restoring tuplets cannot bring a voice back inside it


@dataclass(frozen=True)
class ReadingChecks:
    tokens_by_id: Sequence[str]
    label_form: LabelForm
    bar: Fraction | None    # in force before the crop (seq_pages.meters_in_force, or a crop's label); None: unknown
    weight: float
    stretches_by_bar: dict = field(default_factory=dict, compare=False)  # (bar's tokens so far, bar) -> stretches

    def charge(self, ids: list[int]) -> float:
        """What writing ids[-1] costs, ids being a reading so far (no <bos>, no meter prefix)."""
        last = "<eos>" if ids[-1] == EOS else self.tokens_by_id[ids[-1]]
        if last in ("<eos>", "measure", "backup"):
            return self.weight * self.settled(self.names(ids[:-1]))
        if last == "tied:stop":
            return self.weight * unmatched_tie(self.names(ids))
        if changes_lengths(last):
            return self.weight * (self.running_over(self.names(ids)) - self.running_over(self.names(ids[:-1])))
        return 0.0

    def names(self, ids: list[int]) -> list[str]:
        return [self.tokens_by_id[i] for i in ids]

    def settled(self, tokens: list[str]) -> int:
        """What is still owed for the reading's last stretch, now finished: 1 if it fails, less what it paid."""
        last = self.last_stretch(tokens)
        if last is None:
            return 0
        paid = bars_run_over(*last)
        return max(paid, int(fails(*last))) - paid

    def running_over(self, tokens: list[str]) -> int:
        last = self.last_stretch(tokens)
        return 0 if last is None else bars_run_over(*last)

    def last_stretch(self, tokens: list[str]) -> tuple[Voice, Fraction, Fraction] | None:
        """The reading's last stretch, where it starts and the bar it is in (None with no bar in force)."""
        start = last_measure_start(tokens)
        bar = bar_at_end(tokens, self.bar)
        if start is None or bar is None:
            return None
        key = (tuple(tokens[start:]), bar)
        if key not in self.stretches_by_bar:
            measure = self.label_form.reading(" ".join(key[0])).split()
            self.stretches_by_bar[key] = stretches_with_starts(parse_measure(measure, 0, len(measure)), bar)
        voice, begin = self.stretches_by_bar[key][-1]
        return voice, begin, bar


def changes_lengths(token: str) -> bool:
    return token in LENGTHS or token == "dot" or bool(TUPLET.match(token))


def last_measure_start(tokens: list[str]) -> int | None:
    return next((i for i in range(len(tokens) - 1, -1, -1) if tokens[i] == "measure"), None)


def stretches_with_starts(voices: list[Voice], bar: Fraction) -> list[tuple[Voice, Fraction]]:
    """Each stretch of a bar with where it starts, the stretches before it at their restored lengths: a backup
    after a hidden triplet read plain goes back by the bar, not by what the plain notes add up to. A whole-bar
    rest is written with no length (`rest rest:measure`), so the parser's time stands still across it while
    the backup after it goes back a whole bar: each one puts the stretches after it a bar later than parsed."""
    out, shift = [], Fraction(0)
    for voice in voices:
        start = voice.start + shift
        out.append((voice, start))
        shift += bar if voice.measure_rest else restored_total(voice, start, bar) - voice.total()
    return out


def restored_total(voice: Voice, start: Fraction, bar: Fraction) -> Fraction:
    """The stretch's length with its unmarked groups read as tuplets, if that ends it on the bar line."""
    room = bar - start
    return room if voice.total() > room and insertions_for(voice, room) else voice.total()


def fails(voice: Voice, start: Fraction, bar: Fraction) -> bool:
    """Whether a finished stretch starts before its bar or ends past it, at its restored length."""
    if voice.measure_rest or not (voice.notes or voice.skipped):
        return False
    return start < 0 or start + restored_total(voice, start, bar) > bar


def bars_run_over(voice: Voice, start: Fraction, bar: Fraction) -> int:
    """0 until a stretch runs past HOPELESS times its bar; then 1, and 1 more for each further bar it runs on."""
    if voice.measure_rest:
        return 0
    return max(0, math.ceil((start + voice.total() - HOPELESS * bar) / bar))


def voices_outside(tokens: list[str], carried: Fraction | None, label_form: LabelForm) -> int:
    """How many stretches of the reading's last bar fail (0 with no bar in force): the checks on a whole bar."""
    start = last_measure_start(tokens)
    bar = bar_at_end(tokens, carried)
    if start is None or bar is None:
        return 0
    measure = label_form.reading(" ".join(tokens[start:])).split()
    stretches = stretches_with_starts(parse_measure(measure, 0, len(measure)), bar)
    return sum(fails(voice, begin, bar) for voice, begin in stretches)


def unmatched_tie(tokens: list[str]) -> int:
    """1 if the reading's last token, a tied:stop, closes no open tie of its note's pitch, outside the first bar."""
    bar_starts = [i for i, t in enumerate(tokens) if t == "measure"]
    if len(bar_starts) < 2:
        return 0
    open_ties, pitch = Counter(), None
    for token in tokens[:-1]:
        if PITCH.match(token):
            pitch = token
        elif token == "tied:start":
            open_ties[pitch] += 1
        elif token == "tied:stop" and open_ties[pitch]:
            open_ties[pitch] -= 1
    return int(not open_ties[pitch])
