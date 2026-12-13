"""Slur and tie marks labelled as the drawing holds them (Problem Review "slurs on the default reader", section 3.2;
MARKS.md 2026-12-12).

A system whose slur or tie runs on from the system before or into the one after is drawn between one neighbouring bar
on each side (build_seq_dataset.with_neighbours), so that Verovio splits the arc at the break as a page does; the crop
keeps the system's own line. A slur whose other end lies further away than that bar had no arc in the drawing at all,
yet the label kept its mark: 25% of the marks of slurs crossing a break, 1.8% of all slur marks on 400 PDMX scores.
Since 2026-12-13 such a slur is closed in the bar beside and drawn as its half arc (seq.break_slurs); a mark is still
dropped where no arc is drawn for it, as for a slur with no other end in the score.

The drawing decides, as it does for grace slashes (seq.grace_slash): every note with a slur or tie mark carries an id
into the MusicXML Verovio draws (tag_arc_notes); Verovio's MEI names each arc's two notes (or chords), and its SVG draws
in the system's line a group for each arc it shows there (its own id, or for the part of an arc continued from the line
before, "id-<arc>" among its classes); an arc with an end outside the drawing gets a group with nothing in it. A
label keeps a note's slur or tie start (stop) only where an arc drawn in the line starts (stops) on that note or its
chord. An arc cut at the crop's edge is drawn as a half arc to or from the edge,
and its one mark inside the system stays, unpaired, as before: the half arc is there to see. A labelled note the
drawing does not hold keeps its marks, counted loudly, as no drawing decided them.
"""
from __future__ import annotations

import copy
import xml.etree.ElementTree as ET
from collections import Counter

from lxml import etree

TAG = "nw-arc-"
SVG = "{http://www.w3.org/2000/svg}"
MEI = "{http://www.music-encoding.org/ns/mei}"
XMLID = "{http://www.w3.org/XML/1998/namespace}id"
ARCS = ("slur", "tied")         # MusicXML's notations that the linearizer writes as slur:* and tied:*
MEI_ARC = {"slur": "slur", "tied": "tie"}


def arc_marks(note: ET.Element) -> list[ET.Element]:
    return [mark for kind in ARCS for mark in note.findall(f"notations/{kind}") if mark.get("type") in ("start", "stop")]


def tag_arc_notes(part: ET.Element, prefix: str = TAG) -> int:
    """Gives each note with a slur or tie mark and no id yet the id `prefix<k>`, which Verovio keeps; returns how many.
    Called once on a score's whole part, so that the ids are unique across its systems (a slashed grace keeps its own:
    seq.grace_slash), and again with a prefix of its own for notes added later (seq.slurred_graces)."""
    untagged = [note for note in part.iter("note") if arc_marks(note) and not note.get("id")]
    for k, note in enumerate(untagged):
        note.set("id", f"{prefix}{k}")
    return len(untagged)


def notes_of(mei: etree._Element) -> dict[str, set[str]]:
    """Each MEI note's and chord's id, and the ids of the notes it stands for (a chord: its notes)."""
    out = {}
    for element in mei.iter(f"{MEI}note", f"{MEI}chord"):
        out[element.get(XMLID)] = {n.get(XMLID) for n in element.iter(f"{MEI}note")}
    return out


def arc_id(group: etree._Element, classes: list[str]) -> str | None:
    """The MEI arc an SVG group draws: its own id, or for an arc continued from the line before, its "id-<arc>" class."""
    if group.get("id"):
        return group.get("id")
    return next((c.removeprefix("id-") for c in classes if c.startswith("id-")), None)


def drawn_ends(root: etree._Element, notes: dict[str, set[str]], svg: bytes) -> set[tuple[str, str, str]]:
    """(MEI kind, note id, "start" or "stop") of each end of each slur and tie drawn in the SVG's line: its group there
    holds a path. root: the MEI; notes: its notes_of."""
    arcs = {arc.get(XMLID): arc for kind in MEI_ARC.values() for arc in root.iter(f"{MEI}{kind}")}
    drawn = set()
    for group in etree.fromstring(svg).iter(f"{SVG}g"):
        classes = (group.get("class") or "").split()
        if not classes or classes[0] not in MEI_ARC.values() or group.find(f".//{SVG}path") is None:
            continue
        arc = arcs.get(arc_id(group, classes))
        if arc is None:
            continue
        for end, attribute in (("start", "startid"), ("stop", "endid")):
            for note in notes.get((arc.get(attribute) or "").lstrip("#"), ()):
                drawn.add((classes[0], note, end))
    return drawn


def with_arcs_as_drawn(part: ET.Element, mei: str, svg: bytes) -> tuple[ET.Element, Counter]:
    """A copy of the label part keeping each slur and tie mark only where the drawing (mei and svg, of the MusicXML the
    part was drawn from, svg its line alone) draws that end of an arc on the note; and what was done, counted."""
    root = etree.fromstring(mei.encode())
    notes = notes_of(root)
    drawn = drawn_ends(root, notes, svg)
    in_drawing = set().union(*notes.values())
    labelled = copy.deepcopy(part)
    counts = Counter()
    for note in labelled.iter("note"):
        marks = arc_marks(note)
        if not marks:
            continue
        if note.get("id") not in in_drawing:
            counts["LOUD arc marks of a note not in the drawing, kept"] += len(marks)
            continue
        notations = note.find("notations")
        for mark in marks:
            kind = MEI_ARC[mark.tag]
            if (kind, note.get("id"), mark.get("type")) in drawn:
                counts[f"{kind} marks drawn"] += 1
            else:
                notations.remove(mark)
                counts[f"{kind} marks not drawn, dropped"] += 1
    return labelled, counts
