"""Arc starts that do not say tie or slur (LabelForm.neutral_arcs; MARKS.md, 2026-11-25).

A reader writes an arc's kind at its start, before the note that decides it: fed the label, on OLiMPiC scans the right
kind is likelier there for 82.7% of ties, and having written both notes it does not change its mind (a slur between two
equal pitches looks as good to it as a tie). Here an arc closed inside the crop starts with `arc:start`, and only its stop
says what it is (`tied:stop` or `slur:stop`), written once both of its notes are. An arc left open at the crop's edge
keeps its kind at the start: nothing later in the crop can tell, so the kind is read off its look as before.

Pairing a start with its stop, as page_musicxml.pair_slurs and the tie rules do: a tie's stop takes the latest open start
on its staff and pitch; a slur's stop the latest open start in its voice and staff, else on its staff. A start never
closes on its own note. Reading, a neutral start no stop takes is left a slur (the commoner kind, 3 in 4 arcs in the
training mix): with_arc_kinds counts them so that whoever reads can report them.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .lmx_tuplets import PITCH

NEUTRAL_START = "arc:start"
STARTS = {"tied:start": "tied", "slur:start": "slur"}
STOPS = {"tied:stop": "tied", "slur:stop": "slur"}
STAFF = re.compile(r"^staff:(\d+)$")
VOICE = re.compile(r"^voice:(\d+)$")


@dataclass
class ArcMark:
    """A start, neutral start or stop of an arc, where it sits and on which note."""
    index: int  # the mark's place in the sequence
    kind: str | None  # None: a neutral start, decided by the stop that takes it
    note: int  # the place of the note's pitch token, so that a start never closes on its own note
    pitch: str
    staff: str
    voice: str


def with_neutral_starts(lmx: str) -> str:
    """The label with each arc that closes in it started by `arc:start`."""
    tokens = lmx.split()
    closed = {start.index for start, _ in pairs(tokens) if start is not None}
    return " ".join(NEUTRAL_START if k in closed else t for k, t in enumerate(tokens))


def with_arc_kinds(lmx: str) -> tuple[str, int]:
    """A reading with each `arc:start` given the kind of the stop that takes it, and how many no stop took (left slurs).
    A note's starts are written ties first, as the linearizer writes them, whichever of its starts each stop took."""
    tokens = lmx.split()
    kinds = {start.index: STOPS[tokens[stop]] for start, stop in pairs(tokens) if start is not None}
    by_note: dict[int, list[int]] = {}
    for mark in marks_of(tokens):
        if tokens[mark.index] == NEUTRAL_START:
            by_note.setdefault(mark.note, []).append(mark.index)
    unresolved = sum(k not in kinds for places in by_note.values() for k in places)
    out = list(tokens)
    for places in by_note.values():
        ordered = sorted((kinds.get(k, "slur") for k in places), key=lambda kind: kind != "tied")
        for k, kind in zip(places, ordered):
            out[k] = f"{kind}:start"
    return " ".join(out), unresolved


def marks_of(tokens: list[str]) -> list[ArcMark]:
    """Every arc mark (start, neutral start or stop) with its note, pitch, staff and voice; `kind` is the mark's
    kind, None for a neutral start."""
    out = []
    pitch, note, staff, voice = None, -1, "1", "1"
    for k, token in enumerate(tokens):
        if PITCH.match(token):
            pitch, note = token, k
        elif (m := STAFF.match(token)) and not (k and tokens[k - 1].startswith("clef:")):
            staff = m.group(1)  # a clef's own staff:N follows the clef, not a note
        elif m := VOICE.match(token):
            voice = m.group(1)
        elif (token in STARTS or token in STOPS or token == NEUTRAL_START) and pitch is not None:
            out.append(ArcMark(k, STARTS.get(token, STOPS.get(token)), note, pitch, staff, voice))
    return out


def pairs(tokens: list[str]) -> list[tuple[ArcMark | None, int]]:
    """Each stop (its index) with the start it closes, or None where none is open: ties first, by staff and pitch,
    then slurs among the starts left, so that a slur's stop never takes the start a tie's stop needs later."""
    marks = marks_of(tokens)
    found, taken = [], set()
    for kind in ("tied", "slur"):
        open_starts = []
        for mark in marks:
            token = tokens[mark.index]
            if token in STOPS and STOPS[token] == kind:
                start = taken_by(open_starts, kind, mark)
                found.append((start, mark.index))
                if start is not None:
                    taken.add(start.index)
            elif (STARTS.get(token) == kind or token == NEUTRAL_START) and mark.index not in taken:
                open_starts.append(mark)
    return found


def taken_by(open_starts: list[ArcMark], kind: str, stop: ArcMark) -> ArcMark | None:
    """Removes and returns the start a stop of `kind` closes (latest first), or None."""
    usable = [s for s in open_starts if s.note != stop.note and s.staff == stop.staff]
    if kind == "tied":
        usable = [s for s in usable if s.pitch == stop.pitch]
    else:
        usable = [s for s in usable if s.voice == stop.voice] or usable
    if not usable:
        return None
    open_starts.remove(usable[-1])
    return usable[-1]
