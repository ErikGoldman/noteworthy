"""A cross-staff voice's rests drawn on the staff the print would draw them on (rests Solution Review, option 2.1;
MULTI_VOICE.md 2026-12-05 to 2026-12-07; adopted for the full run 2026-12-07).

A voice that writes notes on both staves of a measure keeps its rests on its home staff in MusicXML, and Verovio
draws them there. Prints draw such a rest by the notes beside it: Op. 38 p008 b7 puts the left hand's rest on the
upper staff, among the notes it leads into. A candidate rest (Q3's rule, scratch/2026-12-04_rests_sr/q3/move_rest.py):
a drawn rest, not a whole-bar rest, of a voice with drawn notes on both staves in the measure, whose next drawn note
(else the previous one) is on the other staff. Moving it sets its <staff> to that note's staff, so drawing and label
both put it there.

Verovio does not always draw a moved rest on its new staff: in Q3 it left 9 of 20 between the staves or on the old
staff, which would teach a label against its image. So each moved rest gets an id, and a drawing is used only if
every moved rest's glyph, found by that id, lies within ON_TARGET_INTERLINES of its target staff's centre.

MOVED_SHARE of the systems holding a candidate are drawn moved, chosen by a hash of a name for the system (no draw
from any generator), as the pilot chose them (scratch/2026-12-07_rests_rerun/ft.py moved_or_written).
"""
from __future__ import annotations

import copy
import hashlib
import xml.etree.ElementTree as ET
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from lxml import etree

from seq.staff_positions import Staves

MOVED_SHARE = 2 / 3
ON_TARGET_INTERLINES = 3.0  # a staff's centre to its outer line (2) plus one space
ID_PREFIX = "xsrest"
INK = 160  # darker than this is ink, in the 0-255 raster
SVG_G = "{http://www.w3.org/2000/svg}g"


@dataclass(frozen=True)
class Head:
    note: ET.Element
    is_rest: bool
    staff: int
    drawn: bool


@dataclass(frozen=True)
class MovedRest:
    id: str
    staff: int  # the staff it is moved to, from 1


def voice_heads(measure: ET.Element) -> dict[str, list[Head]]:
    """Each voice's notes and rests in written order; chord members and graces left out."""
    out: dict[str, list[Head]] = {}
    for n in measure.findall("note"):
        if n.find("grace") is not None or n.find("chord") is not None:
            continue
        out.setdefault(n.findtext("voice", "1"), []).append(
            Head(n, n.find("rest") is not None, int(n.findtext("staff", "1")), n.get("print-object") != "no"))
    return out


def is_movable(head: Head) -> bool:
    return head.is_rest and head.drawn and head.note.find("rest").get("measure") != "yes" \
        and head.note.find("staff") is not None


def drawn_notes(heads) -> list[Head]:
    return [h for h in heads if not h.is_rest and h.drawn]


def neighbour_staff(heads: list[Head], i: int) -> int:
    """The staff of the voice's next drawn note after heads[i], else of its previous one."""
    return (drawn_notes(heads[i + 1:]) or drawn_notes(heads[:i])[-1:])[0].staff


def candidates(part: ET.Element) -> list[tuple[ET.Element, int]]:
    """[(rest note, the staff the print would draw it on)] in document order."""
    found = []
    for measure in part.findall("measure"):
        for heads in voice_heads(measure).values():
            if len({h.staff for h in drawn_notes(heads)}) < 2:
                continue
            for i, head in enumerate(heads):
                if is_movable(head) and (staff := neighbour_staff(heads, i)) != head.staff:
                    found.append((head.note, staff))
    return found


def with_rests_moved(part: ET.Element) -> tuple[ET.Element, list[MovedRest]]:
    """A copy of the part with every candidate rest on its neighbour's staff, each given an id Verovio keeps."""
    moved = copy.deepcopy(part)
    rests = []
    for k, (note, staff) in enumerate(candidates(moved)):
        rest = MovedRest(f"{ID_PREFIX}{k}", staff)
        note.set("id", rest.id)
        note.find("staff").text = str(staff)
        rests.append(rest)
    return moved, rests


def drawn_moved(name: str) -> bool:
    """Whether the system so named is drawn with its rests moved: a fixed MOVED_SHARE by the name's hash."""
    return int(hashlib.md5(name.encode()).hexdigest(), 16) % 3 < round(3 * MOVED_SHARE)


def without_element(svg: bytes, element_id: str) -> bytes | None:
    """The SVG with the element of that id taken out; None if no element has it."""
    tree = etree.fromstring(svg)
    found = next((e for e in tree.iter(SVG_G) if e.get("id") == element_id), None)
    if found is None:
        return None
    found.getparent().remove(found)
    return etree.tostring(tree)


def glyph_centre_row(svg: bytes, full: np.ndarray, element_id: str, rasterize: Callable[[bytes], np.ndarray]
                     ) -> float | None:
    """The row, in full's pixels, of the middle of the ink that goes when the element is taken out of the SVG (full is
    the SVG rasterized); None if the element is not found or has no ink of its own."""
    bare_svg = without_element(svg, element_id)
    if bare_svg is None:
        return None
    bare = rasterize(bare_svg)
    if bare.shape != full.shape:
        return None
    ys, _ = np.nonzero((full < INK) & (bare >= INK))
    if len(ys) < 5:
        return None
    return (ys.min() + ys.max()) / 2


def interlines_off_target(svg: bytes, origin_row: int, staves: Staves, rest: MovedRest,
                          rasterize: Callable[[bytes], np.ndarray], full: np.ndarray) -> float | None:
    """How far the rest's glyph is drawn from its target staff's centre, in interlines; None if it is not found.
    origin_row: where the crop's top row (staves' rows) falls in the raster."""
    row = glyph_centre_row(svg, full, rest.id, rasterize)
    if row is None:
        return None
    return float(abs(row - origin_row - staves.centres[rest.staff - 1]) / staves.interline)


def all_on_target(svg: bytes, origin_row: int, staves: Staves, rests: list[MovedRest],
                  rasterize: Callable[[bytes], np.ndarray]) -> bool:
    """Whether every moved rest's glyph lies within ON_TARGET_INTERLINES of its target staff's centre."""
    full = rasterize(svg)
    for rest in rests:
        off = interlines_off_target(svg, origin_row, staves, rest, rasterize, full)
        if off is None or off > ON_TARGET_INTERLINES:
            return False
    return True
