"""Where a voice's events sit in its bar, so a rhythm can be laid out at onsets and judged against the label's.

Per voice that events.voice_bars keeps, per event in its order: the invisible time just before it (forwards; a hidden
rest is an event of its own, not drawn) and whether it is drawn. A voice's layout is its drawn events with their
onsets: what the page shows, and what the scorer charges (hidden rests and forwards spell the same picture). A gap is
invisible time before a drawn event after the voice's first; "gap left out" is the reader writing the drawn events
without it, every later note moved earlier (Problem Review "why the other staff misleads the reader", 6.9-6.10).
Onsets in a layout count from the voice's own start: a backup is read as one length, so a slip in the voice before it
moves where this voice starts without anything in this voice being misread; where the voices of a bar meet, the
start is added (in_bar)."""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from ..lmx_tuplets import measures_of
from .events import Ev
from .rhythm import ev_duration as ev_length


@dataclass(frozen=True)
class Timing:
    start: Fraction        # where the voice's stretch starts in the bar
    before: tuple          # per event: invisible time (forwards) just before it
    drawn: tuple           # per event: drawn (a hidden rest is not)


def timings(lmx: str) -> list[list[Timing]]:
    """Per measure, per voice voice_bars keeps (one holding a note, rest or forward), its Timing."""
    out = []
    for voices in measures_of(lmx.split()):
        row = []
        for v in voices:
            if not (v.notes or v.skipped):
                continue
            heads = [e for e in v.events if e.kind in ("note", "rest")]
            before, drawn, reached = [], [], v.start
            for note, head in zip(v.notes, heads):
                if not note.advances:
                    continue
                before.append(head.onset - reached)
                drawn.append(head.drawn)
                reached = head.onset + note.length
            row.append(Timing(v.start, tuple(before), tuple(drawn)))
        out.append(row)
    return out


def layout(events: list[Ev], timing: Timing, gap_at: int | None = None, gap: Fraction = Fraction(0)) -> tuple:
    """The drawn events at their onsets from the voice's start, given the events' rhythms, the voice's invisible time as
    read, and optionally a gap of `gap` put before event gap_at."""
    out, at = [], Fraction(0)
    for k, (e, pause, shown) in enumerate(zip(events, timing.before, timing.drawn)):
        at += pause + (gap if k == gap_at else 0)
        if shown:
            out.append((at, e.kind, e.base, e.dots, e.ratio))
        at += ev_length(e)
    return tuple(out)


def interior_gaps(events: list[Ev], timing: Timing) -> list[tuple[int, Fraction]]:
    """(event, invisible time before it) for each drawn event after the first drawn one with invisible time before it
    (forwards, and hidden rests since the drawn event before)."""
    out, pending, seen_drawn = [], Fraction(0), False
    for k, (e, pause, shown) in enumerate(zip(events, timing.before, timing.drawn)):
        pending += pause
        if shown:
            if seen_drawn and pending:
                out.append((k, pending))
            seen_drawn, pending = True, Fraction(0)
        else:
            pending += ev_length(e)
    return out


def in_bar(lay: tuple, timing: Timing) -> set:
    """A layout's onsets in the bar."""
    return {timing.start + o for o, *_ in lay}
