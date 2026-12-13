"""Slurs at system breaks drawn as a page draws them: each slur of a system's drawing paired as in the whole score, and a
slur over a break drawn as its half arc however far away its other end lies (Problem Review "Slurs on clean renders";
MARKS.md 2026-12-13).

build_seq_dataset.with_neighbours draws a system between the last bar of the system before and the first of the system
after, each on a line of its own, so that Verovio splits a slur over the break into the half arc a page draws to (from)
the system's edge. That drawn copy lacks the rest of the score, and Verovio pairs slur marks by number within what it is
given, so two kinds of slur went undrawn there, though a page draws them and seq.drawn_arcs then dropped their marks:
- a slur whose other end lies further away than the bar beside the system: it had no other end in the drawing (42 gold
  marks at the breaks of the dev pages, all missed by the reader on clean renders);
- a slur whose end in the bar beside lost its partner in the cut, so that Verovio paired the marks left otherwise (a
  stop with no start waits within its measure for a start of its number, which then never reaches its own stop).

So the drawn copy's slurs are paired over the score's measures in order (verovio_partners) and each pair gets a number
of its own. A slur with one end in the system's own bars and the other past the bars beside is closed in the bar beside
it: a new end on a note of that bar on the mark's staff (the last note for a start, the first for a stop) takes the far
end's place, so that the system's line draws the same half arc to (from) its edge; the neighbour's line, which holds
the moved end, is cut away. Every other mark whose other end is not in the drawing comes out of it: one with no partner
in the score, which Verovio draws nothing for in the score either; one in a bar beside whose slur draws nothing on the
system's line, or spans the whole of it (no label token holds that); one on a staff with no note in the bar beside
(rare). drawn_arcs drops and counts the label marks left without an arc.
"""
from __future__ import annotations

import itertools
import xml.etree.ElementTree as ET
from collections import defaultdict
from dataclasses import dataclass

from seq.slurred_graces import add_slur


def number_of(mark: ET.Element) -> str:
    return mark.get("number", "1")


def slur_marks(measure: ET.Element) -> list[ET.Element]:
    return [mark for note in measure.findall("note") for mark in note.findall("notations/slur")]


def verovio_partners(measures: list[ET.Element]) -> dict[ET.Element, ET.Element]:
    """Each paired slur mark in the measures (in score order) and its other end, by the rule Verovio's MusicXML import
    pairs them with (probed in scratch/2026-12-13_break_arcs/probe_pairing.py, pinned in test_break_slurs): a stop
    closes the latest open start of its number, from any earlier measure; a stop with none open waits, within its
    measure only, for a start of its number (a lower staff's start written after the upper staff's stop), the first
    waiting stop going to the first such start."""
    partners = {}

    def pair(start: ET.Element, stop: ET.Element) -> None:
        partners[start], partners[stop] = stop, start

    open_starts = defaultdict(list)
    for measure in measures:
        waiting_stops = defaultdict(list)
        for mark in slur_marks(measure):
            number = number_of(mark)
            if mark.get("type") == "start" and waiting_stops[number]:
                pair(mark, waiting_stops[number].pop(0))
            elif mark.get("type") == "start":
                open_starts[number].append(mark)
            elif mark.get("type") == "stop" and open_starts[number]:
                pair(open_starts[number].pop(), mark)
            elif mark.get("type") == "stop":
                waiting_stops[number].append(mark)
    return partners


def slur_crosses_a_break(parts: list[ET.Element], i: int) -> bool:
    """Whether a slur with an end in system i of the score's systems (their parts, in order) has its other end in
    another system."""
    measures = [part.findall("measure") for part in parts]
    partners = verovio_partners([m for system in measures for m in system])
    own = {mark for measure in measures[i] for mark in slur_marks(measure)}
    return any(partners.get(mark, mark) not in own for mark in own)


def heads_on_staff(measure: ET.Element, staff: str) -> list[ET.Element]:
    """The measure's notes on the staff that an arc can end on: sounded, not grace notes, one per chord."""
    return [note for note in measure.findall("note")
            if note.find("pitch") is not None and note.find("grace") is None and note.find("chord") is None
            and note.findtext("staff", "1") == staff]


@dataclass(frozen=True)
class MarkPlace:
    notations: ET.Element
    staff: str
    own: bool  # in the system's own bars, not a bar beside


def places_of(measures: list[ET.Element], beside: tuple[ET.Element | None, ET.Element | None]) -> dict[ET.Element, MarkPlace]:
    return {mark: MarkPlace(notations, note.findtext("staff", "1"), measure not in beside)
            for measure in measures for note in measure.findall("note")
            for notations in note.findall("notations") for mark in notations.findall("slur")}


def closed_beside(mark: ET.Element, staff: str, before: ET.Element | None, after: ET.Element | None, number: str) -> bool:
    """Gives the mark, whose other end lies past the bar beside on its side (a start's after it, a stop's before it, as
    verovio_partners pairs them), an end on that bar's note of its staff (the last for a start, the first for a stop)
    under the number; False where its staff has no such note."""
    neighbour, end, pick = (after, "stop", -1) if mark.get("type") == "start" else (before, "start", 0)
    heads = heads_on_staff(neighbour, staff)
    if not heads:
        return False
    mark.set("number", number)
    add_slur(heads[pick], end, number)
    return True


def with_slurs_as_in_the_score(drawn: ET.Element, before: ET.Element | None, after: ET.Element | None,
                               earlier: list[ET.Element], later: list[ET.Element]) -> None:
    """Pairs the drawn part's slurs as the whole score pairs them, each pair under a number of its own, closing in the bars
    beside a slur of the system's own bars that runs past them (see the module's doc). before, after: the drawn part's
    first and last measure where with_neighbours added them, else None; earlier, later: the score's measures before and
    after those the drawn part holds, which the pairing reads."""
    measures = drawn.findall("measure")
    partners = verovio_partners(earlier + measures + later)
    places = places_of(measures, (before, after))
    numbers = (str(n) for n in itertools.count(1))
    numbered = set()
    for mark, place in places.items():
        if mark in numbered:
            continue
        partner, number = partners.get(mark), next(numbers)
        if partner in places:
            for end in (mark, partner):
                end.set("number", number)
            numbered.add(partner)
        elif partner is None or not place.own or not closed_beside(mark, place.staff, before, after, number):
            place.notations.remove(mark)
