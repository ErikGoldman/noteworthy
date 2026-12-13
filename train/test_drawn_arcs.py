"""Tests for seq.drawn_arcs on Verovio's own drawings, through build_seq_dataset's SystemDrawing.sample. Run from train/:
python -m unittest test_drawn_arcs

The score: 12 bars of quarters on two staves, systems of 4 bars (breaks before bars 5 and 9). Upper staff slurs:
A bar 4 beat 3 -> bar 5 beat 2 (its start in the bar drawn before system 2), B bar 3 beat 1 -> bar 6 beat 1 (its ends
further away than the bars drawn beside systems 1 and 2: closed in them, seq.break_slurs), C bar 8 beat 4 -> bar 9 beat 1
(its stop in the bar drawn after), D bar 5 beat 1 -> bar 5 beat 4 (within), E bar 10 beat 2 with no stop in the score (no
arc). Ties over both breaks: lower staff bar 4 beat 4 -> bar 5 beat 1, upper bar 8 beat 4 -> bar 9 beat 1."""
from __future__ import annotations

import random
import unittest
import xml.etree.ElementTree as ET

import verovio

import build_seq_dataset as B
from seq.drawn_arcs import tag_arc_notes
from seq.tuplet_display import PLAIN_LOOK

SLURS = {(4, 2): ("start", "1"), (5, 1): ("stop", "1"), (3, 0): ("start", "2"), (6, 0): ("stop", "2"),
         (8, 3): ("start", "1"), (9, 0): ("stop", "1"), (5, 0): ("start", "3"), (5, 3): ("stop", "3"),
         (10, 1): ("start", "4")}
UPPER_TIES = {(8, 3): "start", (9, 0): "stop"}
LOWER_TIES = {(4, 3): "start", (5, 0): "stop"}


def note(step: str, octave: str, staff: str, voice: str, slur=None, tie=None) -> ET.Element:
    xml = f"<note><pitch><step>{step}</step><octave>{octave}</octave></pitch><duration>1</duration>"
    xml += f'<tie type="{tie}"/>' if tie else ""
    xml += f"<voice>{voice}</voice><type>quarter</type><staff>{staff}</staff>"
    if slur or tie:
        xml += "<notations>" + (f'<tied type="{tie}"/>' if tie else "")
        xml += (f'<slur type="{slur[0]}" number="{slur[1]}"/>' if slur else "") + "</notations>"
    return ET.fromstring(xml + "</note>")


def part() -> ET.Element:
    part = ET.Element("part", id="P1")
    for m in range(1, 13):
        measure = ET.SubElement(part, "measure", number=str(m))
        if m == 1:
            measure.append(ET.fromstring(
                "<attributes><divisions>1</divisions><key><fifths>0</fifths></key><time><beats>4</beats>"
                "<beat-type>4</beat-type></time><staves>2</staves><clef number=\"1\"><sign>G</sign><line>2</line></clef>"
                "<clef number=\"2\"><sign>F</sign><line>4</line></clef></attributes>"))
        if m in (5, 9):
            measure.append(ET.Element("print", {"new-system": "yes"}))
        for beat, step in enumerate("CDEF"):
            tied = UPPER_TIES.get((m, beat))
            measure.append(note("F" if tied else step, "5", "1", "1", SLURS.get((m, beat)), tied))
        backup = ET.SubElement(measure, "backup")
        ET.SubElement(backup, "duration").text = "4"
        for beat, step in enumerate("CEGB"):
            tied = LOWER_TIES.get((m, beat))
            measure.append(note("C" if tied else step, "3", "2", "5", None, tied))
    return part


def arcs_of(lmx: str) -> list[str]:
    """Each slur and tie token with the bar it is in."""
    out, bar = [], 0
    for token in lmx.split():
        bar += token == "measure"
        if token.startswith(("slur:", "tied:")):
            out.append(f"{bar}:{token}")
    return out


class DrawnArcsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        whole = part()
        tag_arc_notes(whole)
        cls.systems = [s for page in B.split_part_to_systems(whole) for s in page.systems]
        tk = verovio.toolkit()
        tk.setOptions({"xmlIdSeed": 1})
        cls.samples = [B.SystemDrawing(tk, cls.systems, i, B.Style(), PLAIN_LOOK, False, False).sample(
            cls.systems[i].part, random.Random(i)) for i in range(len(cls.systems))]

    def test_the_score_splits_as_described(self):
        self.assertEqual([len(s.part.findall("measure")) for s in self.systems], [4, 4, 4])

    def test_a_mark_whose_arc_is_not_drawn_is_dropped(self):
        """System 3 holds E's start (its bar 2), which no stop in the score closes: nothing is drawn for it, so its label
        does not mark it."""
        self.assertEqual(arcs_of(self.samples[2].lmx), ["1:tied:stop", "1:slur:stop"])
        self.assertEqual(self.samples[2].arcs["slur marks not drawn, dropped"], 1)

    def test_half_arcs_at_the_edges_keep_their_one_mark(self):
        """System 1: B's start (a half arc to the right edge, closed in the bar drawn after), A's start and the lower
        tie's start. System 2: D's start, A's stop (a half arc from the left edge), D's stop, the lower tie's stop, B's
        stop (from the left edge, closed in the bar drawn before); the upper tie's start and C's start (half arcs to the
        right edge)."""
        self.assertEqual(arcs_of(self.samples[0].lmx), ["3:slur:start", "4:slur:start", "4:tied:start"])
        self.assertEqual(arcs_of(self.samples[1].lmx), ["1:slur:start", "1:slur:stop", "1:slur:stop", "1:tied:stop",
                                                        "2:slur:stop", "4:tied:start", "4:slur:start"])
        for sample in self.samples[:2]:
            self.assertEqual(sample.arcs["slur marks not drawn, dropped"], 0)

    def test_nothing_else_changes(self):
        """Each label is its source's, E's mark out."""
        e_marks = [[], [], ["2:slur:start"]]
        for system, sample, out in zip(self.systems, self.samples, e_marks):
            self.assertEqual([m for m in arcs_of(B.linearize(system.part)) if m not in out], arcs_of(sample.lmx))

    def test_untagged_notes_keep_their_marks_counted(self):
        """A builder that does not tag its notes (tag_arc_notes) gets its labels as before, each mark counted loudly."""
        untagged = [s for page in B.split_part_to_systems(part()) for s in page.systems]
        tk = verovio.toolkit()
        sample = B.SystemDrawing(tk, untagged, 1, B.Style(), PLAIN_LOOK, False, False).sample(untagged[1].part,
                                                                                               random.Random(1))
        self.assertEqual(sample.lmx, B.linearize(untagged[1].part))
        self.assertEqual(sample.arcs, {"LOUD arc marks of a note not in the drawing, kept": 7})


if __name__ == "__main__":
    unittest.main()
