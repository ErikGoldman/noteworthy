"""Staccatissimo as a label token (Solution Review "printed strokes read as nothing", 2026-12-04). OLiMPiC's
linearizer and delinearizer know no staccatissimo, while Verovio and MuseScore draw it as a stroke or wedge: a
label without the token teaches that the stroke means nothing. The token is a note suffix written straight after
the note's staccato, where MusicXML's other articulations sit in OLiMPiC's order."""
from __future__ import annotations

import random
import re
import xml.etree.ElementTree as ET
from collections.abc import Collection
from functools import cache
from pathlib import Path

import verovio
from lxml import etree

TOKEN = "staccatissimo"

# Verovio draws staccatissimo as SMuFL's wedge, above or below: a tapered stroke of 1.15-1.2 interlines in Bravura
# and Petaluma, an arrowhead of 0.8-1.0 in Leipzig, Gootville and Leland. 19th-century plates print a short thin
# stroke: 0.5-0.7 interlines tall and 0.2-0.3 wide on Mendelssohn Op. 53 FE p017 (Q5 of the review).
WEDGES = ("E4A8", "E4A9")
PRINT_STROKE_HEIGHT = (0.4, 0.75)  # interlines
PRINT_STROKE_WIDTH = (0.15, 0.3)
GLYPH_UNITS_PER_INTERLINE = 250  # Verovio's font files: 1,000 units to the em, four interlines
SVG_NS = "http://www.w3.org/2000/svg"

# A note's notation tokens OLiMPiC's linearizer writes before its accent (Linearizer._process_extended_notations).
_BEFORE = ("fermata", "arpeggiate", "staccato")


def has_staccatissimo(note: ET.Element) -> bool:
    return note.find("notations/articulations/staccatissimo") is not None


def with_token(notation_tokens: list[str]) -> list[str]:
    """One note's notation tokens with the token in its place: after the slurs, fermata, arpeggiate and staccato."""
    at = next((i for i, t in enumerate(notation_tokens) if not (t.startswith("slur:") or t in _BEFORE)),
              len(notation_tokens))
    return [*notation_tokens[:at], TOKEN, *notation_tokens[at:]]


def marked_roots(terminals: list[str], note_roots: Collection[str]) -> set[int]:
    """Where (from 1, as OLiMPiC's lexer counts) the note roots stand that the token follows: a suffix belongs to
    the last root before it. A token before any root is dropped, as the delinearizer drops a dangling suffix."""
    marked, root = set(), None
    for position, terminal in enumerate(terminals, 1):
        if terminal in note_roots:
            root = position
        elif terminal == TOKEN and root is not None:
            marked.add(root)
    return marked


def mark(note: ET.Element) -> None:
    """Adds <staccatissimo/> to the note's articulations, making <notations> and <articulations> where missing."""
    notations = note.find("notations")
    if notations is None:
        notations = ET.SubElement(note, "notations")
    articulations = notations.find("articulations")
    if articulations is None:
        articulations = ET.SubElement(notations, "articulations")
    if articulations.find(TOKEN) is None:
        ET.SubElement(articulations, TOKEN)


@cache
def glyph_box(font: str, code: str) -> tuple[float, float, float]:
    """A glyph's left edge, width and height in font units, from Verovio's font file."""
    text = (Path(verovio.__file__).parent / "data" / f"{font}.xml").read_text()
    found = re.search(rf'<g c="{code}" x="([-\d.]+)" y="[-\d.]+" w="([\d.]+)" h="([\d.]+)"', text)
    return float(found[1]), float(found[2]), float(found[3])


def as_print_strokes(svg: bytes, font: str, rng: random.Random) -> bytes:
    """The SVG with its staccatissimo wedges redrawn as a short thin stroke, one size drawn for the system: each
    wedge's glyph definition is scaled about the middle of its end at the note (its origin's line: the wedge above
    rises from it, the one below hangs from it), so the stroke keeps its place by the note."""
    height, width = rng.uniform(*PRINT_STROKE_HEIGHT), rng.uniform(*PRINT_STROKE_WIDTH)
    root = etree.fromstring(svg)
    for definition in root.iter(f"{{{SVG_NS}}}g"):
        code = definition.get("id", "").split("-")[0]
        if code not in WEDGES:
            continue
        left, w, h = glyph_box(font, code)
        sy = height * GLYPH_UNITS_PER_INTERLINE / h
        sx = min(sy, width * GLYPH_UNITS_PER_INTERLINE / w)
        middle = left + w / 2
        definition.find(f"{{{SVG_NS}}}path").set(
            "transform", f"translate({middle:.2f},0) scale({sx:.4f},{-sy:.4f}) translate({-middle:.2f},0)")
    return etree.tostring(root)
