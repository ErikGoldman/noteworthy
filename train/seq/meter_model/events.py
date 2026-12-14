"""Rhythm events of a label or reading, per bar and voice, with the context the slip model sees.

An event is an advancing note or rest of a voice stretch (lmx_tuplets.parse_measure: between backups): its kind,
written base value, dots, tuplet ratio (None if not marked), and context: beamed, chord heads beside it, its tuplet group
shown or hidden (`tuplet:hidden` after the group's `tuplet:start`), the staff."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from fractions import Fraction

from ..lmx_tuplets import TUPLET, measure_spans, measures_of, written_bar


@dataclass
class Ev:
    kind: str                 # "note" or "rest"
    base: str
    dots: int
    ratio: str | None
    beamed: bool
    chord: int                # heads sounding with it beyond the first
    group: str                # "none", "shown" or "hidden"
    staff: int | None
    at: int                   # its duration token's index
    beam_size: int = 0        # advancing notes in its beam group (0: not beamed)

    def rhythm(self) -> tuple:
        return self.kind, self.base, self.dots, self.ratio


@dataclass
class VoiceBar:
    events: list[Ev]
    staff: int | None
    total: Fraction
    measure_rest: bool = False
    extra: dict = field(default_factory=dict)


def groups_by_note(tokens: list[str], ats: list[int]) -> dict[int, str]:
    """Each advancing note's tuplet group as written: shown, hidden or none. A group opens at a tuplet:start after the
    note's duration and closes at its tuplet:stop; the note carrying the start is in the group."""
    out, state = {}, "none"
    bounds = ats[1:] + [len(tokens)]
    for at, end in zip(ats, bounds):
        span = tokens[at:end]
        if "tuplet:start" in span:
            k = span.index("tuplet:start")
            state = "hidden" if k + 1 < len(span) and span[k + 1] == "tuplet:hidden" else "shown"
        out[at] = state
        if "tuplet:stop" in span:
            state = "none"
    return out


def voice_bars(lmx: str) -> tuple[list[list[VoiceBar]], list]:
    """Per measure, its voice stretches holding a note, rest or forward; and the bar length in force per measure as
    written (None before the system's first signature)."""
    tokens = lmx.split()
    out, bars, bar = [], [], None
    for (start, end), voices in zip(measure_spans(tokens), measures_of(tokens)):
        bar = written_bar(tokens[start:end]) or bar
        bars.append(bar)
        out.append([voice_bar(v, tokens) for v in voices if v.notes or v.skipped])
    return out, bars


def voice_bar(v, tokens: list[str]) -> VoiceBar:
    adv = [n for n in v.notes if n.advances]
    groups = groups_by_note(tokens, [n.duration_at for n in adv])
    heads = [e for e in v.events if e.kind in ("note", "rest")]
    beam_sizes = Counter(n.beam_group for n in adv if n.beam_group is not None)
    evs = []
    for note, event in zip(v.notes, heads):
        if not note.advances:
            if evs and not note.grace:
                evs[-1].chord += 1
            continue
        i, dots = note.duration_at + 1, 0
        while i < len(tokens) and (tokens[i] == "dot" or TUPLET.match(tokens[i])):
            dots += tokens[i] == "dot"; i += 1
        evs.append(Ev(event.kind, tokens[note.duration_at], dots, tokens[note.tuplet_at] if note.marked else None,
                      note.beam_group is not None, 0, groups[note.duration_at], event.staff, note.duration_at,
                      beam_sizes.get(note.beam_group, 0)))
    staffs = [e.staff for e in evs if e.staff is not None]
    return VoiceBar(evs, max(set(staffs), key=staffs.count) if staffs else None, v.total(), v.measure_rest)
