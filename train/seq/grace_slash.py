"""Grace slashes labelled as Verovio draws them (MARKS.md 2026-12-07, beamed-grace slash labels).

Sources mark slash="yes" on every note of a beamed acciaccatura figure, and the linearizer wrote `grace:slash` for
each, but Verovio draws a grace's slash only where the grace has a flag of its own: never on a grace beamed to
others, in any font or engraving style training uses; always on a flagged one marked slash="yes", including a flagged
grace standing inside a beamed group of main notes; and never on a grace its source leaves unslashed (certainty
probe, scratch/2026-12-07_slashfix/certainty/). Whether a grace is beamed is Verovio's own call: a figure whose beam
begins and never ends is drawn flagged and slashed, a grace whose beam ends on a main note is drawn beamed and
unslashed. A rule over the source's <beam> elements would have to copy Verovio's beam import, so the drawing decides:
every slashed grace carries an id into the MusicXML Verovio draws (tag_slashed_graces), and the label keeps a
grace's slash only where the SVG draws one on its stem (with_slashes_as_drawn).
"""
from __future__ import annotations

import copy
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass

from lxml import etree

TAG = "nw-slash-"
SVG = "{http://www.w3.org/2000/svg}"
X_OF_POINT = re.compile(r"[ML]\s*(-?[\d.]+)")


@dataclass(frozen=True)
class SlashCounts:
    """What with_slashes_as_drawn did to a label: slashes dropped because the drawing has none, and slashed graces
    the drawing does not hold at all (their slash kept; counted loudly, as no drawing decided it)."""
    dropped: int = 0
    unseen: int = 0

    def as_dict(self) -> dict[str, int]:
        return {"grace slashes not drawn, dropped": self.dropped,
                "LOUD slashed grace not in the drawing, slash kept": self.unseen}


def slashed_graces(part: ET.Element) -> list[ET.Element]:
    return [note for note in part.iter("note") if (grace := note.find("grace")) is not None
            and grace.get("slash") == "yes"]


def tag_slashed_graces(part: ET.Element, prefix: str = TAG) -> int:
    """Gives each slashed grace of the part not yet tagged the id `prefix<k>`, which Verovio keeps on its drawing;
    returns how many. Called once on a score's whole part, so that the ids are unique across its systems, and again
    with a prefix of its own for graces added later (seq.beamed_graces)."""
    untagged = [note for note in slashed_graces(part) if not note.get("id", "").startswith(TAG)]
    for k, note in enumerate(untagged):
        note.set("id", f"{prefix}{k}")
    return len(untagged)


def has_class(element: etree._Element, name: str) -> bool:
    return (element.get("class") or "").split()[:1] == [name]


def is_slanted(path: etree._Element) -> bool:
    """Verovio's stems are vertical; the slash through a grace's stem is the stem group's one slanted path."""
    return len(set(X_OF_POINT.findall(path.get("d", "")))) > 1


def drawn_slashes(svg: bytes) -> dict[str, bool]:
    """For each tagged note the SVG draws, whether a slash crosses its stem (a chord member's stem is its chord's)."""
    out = {}
    for note in etree.fromstring(svg).iter(f"{SVG}g"):
        if not (has_class(note, "note") and note.get("id", "").startswith(TAG)):
            continue
        parent = note.getparent()
        owner = parent if has_class(parent, "chord") else note
        stems = [g for g in owner.findall(f"{SVG}g") if has_class(g, "stem")]
        out[note.get("id")] = any(is_slanted(p) for stem in stems for p in stem.findall(f"{SVG}path"))
    return out


def with_slashes_as_drawn(part: ET.Element, svg: bytes) -> tuple[ET.Element, SlashCounts]:
    """A copy of the label part whose tagged graces keep slash="yes" only where the drawing (svg, of the MusicXML
    the part was drawn from) shows the slash."""
    drawn = drawn_slashes(svg)
    labelled = copy.deepcopy(part)
    dropped = unseen = 0
    for note in slashed_graces(labelled):
        slashed = drawn.get(note.get("id", ""))
        if slashed is None:
            unseen += 1
        elif not slashed:
            del note.find("grace").attrib["slash"]
            dropped += 1
    return labelled, SlashCounts(dropped, unseen)
