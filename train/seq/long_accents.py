"""Long, thin accents (Solution Review "articulation between the staves", option 2.6; MARKS.md 2026-12-01 13:30).
Op. 46, 138300 and Op. 19b print accents 2.7 to 5 interlines wide; every training font draws them 1.4 to 1.8, and the
reader misses the long ones (on renders, a 4.2-interline accent at Verovio's own place is read 0% of the time).

On WIDENED_SYSTEMS of the systems drawn, every accent glyph of the system's SVG is stretched sideways to one width
drawn from WIDTH_INTERLINES, its centre and height kept: the accent stays at Verovio's place. The label is untouched,
as each mark keeps its note. (Moving the accents into the gap between the staves was not piloted and is left out.)
"""
from __future__ import annotations

import random
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass

from lxml import etree

SVG = "{http://www.w3.org/2000/svg}"
XLINK_HREF = "{http://www.w3.org/1999/xlink}href"
ACCENTS = ("E4A0", "E4A1")  # SMuFL articAccentAbove, articAccentBelow; Verovio appends a per-file suffix
WIDENED_SYSTEMS = 0.7
WIDTH_INTERLINES = (2.0, 5.0)

TRANSFORM = re.compile(r"translate\(([-\d.]+),\s*([-\d.]+)\)\s*scale\(([-\d.]+),\s*([-\d.]+)\)")
PATH_TOKEN = re.compile(r"[MmLlHhVvCcSsQqTtZz]|-?\d*\.?\d+(?:e-?\d+)?")
ARGS_PER_COMMAND = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2, "Z": 0}


class UnreadAccent(ValueError):
    """An accent whose placement or glyph outline could not be read: the system is not drawn, never drawn with
    that accent left at its usual width while the rest are stretched."""


def has_accents(part: ET.Element) -> bool:
    return part.find(".//notations/articulations/accent") is not None


def path_box(d: str) -> tuple[float, float, float, float]:
    """(x0, y0, x1, y1) of a glyph outline's points, control points included (a slight overestimate on curves)."""
    xs, ys, x, y, command, args = [], [], 0.0, 0.0, None, []
    for tok in PATH_TOKEN.findall(d):
        if tok.isalpha():
            command, args = tok, []
            continue
        args.append(float(tok))
        kind = command.upper()
        if len(args) < ARGS_PER_COMMAND[kind]:
            continue
        relative = command.islower()
        if kind == "H":
            x = x + args[0] if relative else args[0]
        elif kind == "V":
            y = y + args[0] if relative else args[0]
        else:
            for px, py in zip(args[0::2], args[1::2]):
                xs.append(x + px if relative else px)
                ys.append(y + py if relative else py)
            x, y = xs[-1], ys[-1]
        xs.append(x)
        ys.append(y)
        args = []
        if kind == "M":  # further coordinate pairs after a moveto are linetos
            command = "l" if relative else "L"
    return min(xs), min(ys), max(xs), max(ys)


def glyph_boxes(root: etree._Element) -> dict[str, tuple[float, float, float, float]]:
    """Each defined glyph's outline box in font units, y down (Verovio draws its paths flipped by scale(1,-1))."""
    out = {}
    for g in root.iter(f"{SVG}g"):
        path = g.find(f"{SVG}path")
        if g.get("id") and path is not None and path.get("transform") == "scale(1,-1)":
            x0, y0, x1, y1 = path_box(path.get("d", ""))
            out[g.get("id")] = (x0, -y1, x1, -y0)
    return out


def glyph_ref(use: etree._Element) -> str:
    return use.get(XLINK_HREF, use.get("href", "")).lstrip("#")


@dataclass(frozen=True)
class Placed:
    """A glyph use and where it is drawn, in SVG units."""
    use: etree._Element
    x: float
    y: float
    sx: float
    sy: float
    box: tuple[float, float, float, float]

    @property
    def centre_x(self) -> float:
        return self.x + self.sx * (self.box[0] + self.box[2]) / 2

    @property
    def width(self) -> float:
        return self.sx * (self.box[2] - self.box[0])


def placed(use: etree._Element, boxes: dict) -> Placed:
    m = TRANSFORM.search(use.get("transform", ""))
    ref = glyph_ref(use)
    if not m or ref not in boxes:
        raise UnreadAccent(f"accent {ref!r} with transform {use.get('transform')!r}")
    return Placed(use, *map(float, m.groups()), boxes[ref])


def accent_uses(root: etree._Element) -> list[etree._Element]:
    return [u for g in root.iter(f"{SVG}g") if g.get("class") == "artic" for u in g.iter(f"{SVG}use")
            if glyph_ref(u).split("-")[0] in ACCENTS]


def stretched(p: Placed, width: float) -> None:
    """The accent drawn width wide about its own centre: x' + sx' * (x0 + x1) / 2 = the centre."""
    if p.width <= 0:
        raise UnreadAccent(f"accent of width {p.width}")
    sx = p.sx * width / p.width
    x = p.centre_x - sx * (p.box[0] + p.box[2]) / 2
    p.use.set("transform", f"translate({x:.1f}, {p.y:.1f}) scale({sx:.4f}, {p.sy:.4f})")


def widened_accents(svg: bytes, width: float) -> bytes:
    """The SVG with every accent stretched sideways to width (SVG units), centre and height kept."""
    root = etree.fromstring(svg)
    accents = accent_uses(root)
    if not accents:
        return svg
    boxes = glyph_boxes(root)
    for use in accents:
        stretched(placed(use, boxes), width)
    return etree.tostring(root)


def with_long_accents(svg: bytes, rng: random.Random, units_per_interline: float) -> bytes:
    """The system's accents stretched to one long width on WIDENED_SYSTEMS of draws, else the SVG as it is."""
    if rng.random() >= WIDENED_SYSTEMS:
        return svg
    return widened_accents(svg, rng.uniform(*WIDTH_INTERLINES) * units_per_interline)
