"""Tests for seq.break_slurs: slurs over a system break closed in the bar drawn beside the system, and Verovio's pairing.
Run from train/: python -m unittest test_break_slurs

The score is test_drawn_arcs's: systems of 4 bars, upper-staff slur B from bar 3 beat 1 to bar 6 beat 1, both its ends
further from the break than the one bar drawn beside each system."""
from __future__ import annotations

import random
import re
import unittest
from collections import defaultdict
import xml.etree.ElementTree as ET

import verovio
from lxml import etree

import build_seq_dataset as B
from seq.break_slurs import slur_crosses_a_break, verovio_partners
from seq.drawn_arcs import MEI, SVG, XMLID, arc_id, tag_arc_notes
from seq.tuplet_display import PLAIN_LOOK
from test_drawn_arcs import arcs_of, note, part

ATTRIBUTES = ("<attributes><divisions>1</divisions><key><fifths>0</fifths></key><time><beats>4</beats>"
              "<beat-type>4</beat-type></time><staves>2</staves><clef number=\"1\"><sign>G</sign><line>2</line></clef>"
              "<clef number=\"2\"><sign>F</sign><line>4</line></clef></attributes>")


def slurred_part(slurs: dict[tuple[int, str, int], tuple[str, str]], bars: int = 3) -> ET.Element:
    """Bars of quarters on two staves, each note with the id n<bar><staff><beat>; slurs: (bar, staff, beat) -> (type,
    number)."""
    whole = ET.Element("part", id="P1")
    for m in range(1, bars + 1):
        measure = ET.SubElement(whole, "measure", number=str(m))
        if m == 1:
            measure.append(ET.fromstring(ATTRIBUTES))
        for staff, octave in (("1", "5"), ("2", "3")):
            if staff == "2":
                ET.SubElement(ET.SubElement(measure, "backup"), "duration").text = "4"
            for beat, step in enumerate("CDEF"):
                head = note(step, octave, staff, staff, slurs.get((m, staff, beat)))
                head.set("id", f"n{m}{staff}{beat}")
                measure.append(head)
    return whole


def verovio_pairs(whole: ET.Element) -> set[tuple[str, str]]:
    """(start note id, stop note id) of each slur in Verovio's MEI of the part."""
    tk = verovio.toolkit()
    tk.loadData(ET.tostring(B.part_to_score(whole).getroot(), encoding="unicode"))
    return {(s.get("startid", "").lstrip("#"), s.get("endid", "").lstrip("#"))
            for s in etree.fromstring(tk.getMEI().encode()).iter(f"{MEI}slur") if s.get("endid")}


def our_pairs(whole: ET.Element) -> set[tuple[str, str]]:
    owner = {mark: n.get("id") for n in whole.iter("note") for mark in n.findall("notations/slur")}
    return {(owner[a], owner[b]) for a, b in verovio_partners(whole.findall("measure")).items()
            if a.get("type") == "start"}


class VerovioPartnersTest(unittest.TestCase):
    """verovio_partners pairs as Verovio's MusicXML import does, compared on Verovio's own MEI."""
    CASES = {
        "a stop before its start in the measure (lower staff's start written after)": {
            (1, "1", 2): ("stop", "1"), (1, "2", 0): ("start", "1")},
        "a waiting stop taken by a start of the same measure, the bar's stop left": {
            (1, "1", 0): ("stop", "1"), (1, "2", 2): ("start", "1"), (2, "1", 0): ("stop", "1")},
        "a waiting stop not taken by a start of a later measure": {
            (1, "1", 0): ("stop", "1"), (2, "2", 2): ("start", "1"), (3, "1", 0): ("stop", "1")},
        "two starts of one number: a stop closes the latest": {
            (1, "1", 0): ("start", "1"), (1, "1", 1): ("start", "1"), (2, "1", 0): ("stop", "1"),
            (2, "1", 1): ("stop", "1")},
        "two waiting stops: the first goes to the start": {
            (1, "1", 0): ("stop", "1"), (1, "1", 2): ("stop", "1"), (1, "2", 3): ("start", "1")},
        "numbers kept apart, over measures": {
            (1, "1", 0): ("start", "1"), (1, "2", 1): ("start", "2"), (2, "2", 0): ("stop", "2"),
            (3, "1", 3): ("stop", "1")},
    }

    def test_as_verovio_pairs(self):
        for name, slurs in self.CASES.items():
            with self.subTest(name):
                whole = slurred_part(slurs)
                self.assertTrue(verovio_pairs(whole))
                self.assertEqual(our_pairs(whole), verovio_pairs(whole))


def slur_ends(drawn: ET.Element) -> dict[str, list[tuple[int, str, int, str]]]:
    """Each slur number in the drawn part and the ends it marks: (measure of the drawn part, staff, note on that staff,
    type)."""
    out = defaultdict(list)
    for m, measure in enumerate(drawn.findall("measure")):
        on_staff = defaultdict(int)
        for head in measure.findall("note"):
            staff = head.findtext("staff")
            for mark in head.findall("notations/slur"):
                out[mark.get("number")].append((m, staff, on_staff[staff], mark.get("type")))
            on_staff[staff] += 1
    return out


def split(whole: ET.Element, breaks: tuple[int, ...]) -> list:
    for m in breaks:
        whole.findall("measure")[m].insert(0, ET.Element("print", {"new-system": "yes"}))
    return [s for page in B.split_part_to_systems(whole) for s in page.systems]


class PairedAsInTheScoreTest(unittest.TestCase):
    """with_neighbours' drawn part, as XML: test_drawn_arcs's score, systems of 4 bars, the drawn part's measures being
    the bar before (0), the system's 4 (1-4) and the bar after (5) unless said."""

    @classmethod
    def setUpClass(cls):
        whole = part()
        tag_arc_notes(whole)
        cls.systems = [s for page in B.split_part_to_systems(whole) for s in page.systems]

    def test_a_start_is_closed_on_its_staffs_last_note_of_the_bar_after(self):
        """System 1 (no bar before: its bars are 0-3, the bar after 4): B (bar 3 beat 1) closed on the bar after's last
        upper note; A into the bar after and D within it, as written."""
        drawn, _ = B.with_neighbours(self.systems, 0)
        self.assertCountEqual(slur_ends(drawn).values(), [[(2, "1", 0, "start"), (4, "1", 3, "stop")],
                                                          [(3, "1", 2, "start"), (4, "1", 1, "stop")],
                                                          [(4, "1", 0, "start"), (4, "1", 3, "stop")]])

    def test_a_stop_is_closed_on_its_staffs_first_note_of_the_bar_before(self):
        """System 2: B's stop (its bar 2 beat 1) closed on the bar before's first upper note; A from the bar before, D
        within, C into the bar after, as written."""
        drawn, _ = B.with_neighbours(self.systems, 1)
        self.assertCountEqual(slur_ends(drawn).values(), [[(0, "1", 0, "start"), (2, "1", 0, "stop")],
                                                          [(0, "1", 2, "start"), (1, "1", 1, "stop")],
                                                          [(1, "1", 0, "start"), (1, "1", 3, "stop")],
                                                          [(4, "1", 3, "start"), (5, "1", 0, "stop")]])

    def test_a_slur_with_no_other_end_in_the_score_leaves_the_drawing(self):
        drawn, _ = B.with_neighbours(split(slurred_part({(2, "1", 1): ("start", "1")}), (1, 2)), 1)
        self.assertEqual(slur_ends(drawn), {})

    def test_a_slur_whose_staff_has_no_note_in_the_bar_beside_leaves_the_drawing(self):
        whole = slurred_part({(1, "2", 1): ("start", "1"), (3, "2", 2): ("stop", "1")})
        for rest in [n for n in whole.findall("measure")[1].findall("note") if n.findtext("staff") == "2"]:
            rest.remove(rest.find("pitch"))
            rest.insert(0, ET.Element("rest"))
        drawn, _ = B.with_neighbours(split(whole, (1, 2)), 0)
        self.assertEqual(slur_ends(drawn), {})

    def test_a_bar_beside_pairs_as_in_the_score(self):
        """Bar 2 holds the stop of a slur from bar 1 and then the start of one to bar 3, both number 1. Drawn beside
        system 2 (bar 3) without bar 1, the stop would wait for the start of its bar and take it (Verovio's rule), and
        bar 3's stop would draw nothing; in the drawing the stop leaves and the start pairs with bar 3's stop."""
        whole = slurred_part({(1, "1", 0): ("start", "1"), (2, "1", 1): ("stop", "1"), (2, "1", 2): ("start", "1"),
                              (3, "1", 3): ("stop", "1")})
        systems = split(whole, (2,))
        drawn, _ = B.with_neighbours(systems, 1)
        self.assertEqual(list(slur_ends(drawn).values()), [[(0, "1", 2, "start"), (1, "1", 3, "stop")]])
        sample = B.SystemDrawing(verovio.toolkit(), systems, 1, B.Style(), PLAIN_LOOK, False, False).sample(
            systems[1].part, random.Random(0))
        self.assertEqual(sample.arcs, {"slur marks drawn": 1})


class CrossesABreakTest(unittest.TestCase):
    def test_a_continued_stop_and_an_open_start_that_cancel_in_the_label(self):
        """System 2 (bars 3-4) holds the stop of a slur from bar 1 (past the bar before) and the start of one into bar
        5. The label's count of slur marks cancels them out (open_at_an_edge), the score's pairing does not: the
        system is drawn with the bars beside it and both half arcs drawn."""
        whole = slurred_part({(1, "1", 0): ("start", "1"), (4, "1", 3): ("stop", "1"), (3, "2", 1): ("start", "2"),
                              (5, "2", 3): ("stop", "2")}, bars=5)
        systems = split(whole, (2, 4))
        lmx = B.linearize(systems[1].part)
        self.assertFalse(B.open_at_an_edge(lmx))
        self.assertTrue(slur_crosses_a_break([s.part for s in systems], 1))
        self.assertEqual(B.drawn_part_and_line(systems, 1, systems[1].part, lmx)[1], (1, 1))
        sample = B.SystemDrawing(verovio.toolkit(), systems, 1, B.Style(), PLAIN_LOOK, False, False).sample(
            systems[1].part, random.Random(0))
        self.assertEqual(sample.arcs, {"slur marks drawn": 2})

    def test_slurs_within_the_system_or_with_no_other_end_do_not(self):
        whole = slurred_part({(2, "1", 0): ("start", "1"), (2, "1", 3): ("stop", "1"), (2, "2", 1): ("start", "2")})
        self.assertFalse(slur_crosses_a_break([s.part for s in split(whole, (1, 2))], 1))


def arc_x_extent(svg: bytes, mei: str, note_id: str) -> tuple[float, float]:
    """The least and greatest x of the paths drawn in the SVG for the slurs starting or stopping on the note."""
    arcs = {s.get(XMLID) for s in etree.fromstring(mei.encode()).iter(f"{MEI}slur")
            if note_id in (s.get("startid", "").lstrip("#"), s.get("endid", "").lstrip("#"))}
    xs = [float(x) for g in etree.fromstring(svg).iter(f"{SVG}g")
          if (g.get("class") or "").startswith("slur") and arc_id(g, g.get("class").split()) in arcs
          for p in g.iter(f"{SVG}path") for x in re.findall(r"(-?[\d.]+),", p.get("d"))]
    return min(xs), max(xs)


def staff_x_extent(svg: bytes) -> tuple[float, float]:
    xs = [float(x) for g in etree.fromstring(svg).iter(f"{SVG}g") if (g.get("class") or "").split()[:1] == ["staff"]
          for p in g.findall(f"{SVG}path") for x in re.findall(r"[ML](-?[\d.]+) ", p.get("d"))]
    return min(xs), max(xs)


class HalfArcDrawnTest(unittest.TestCase):
    """B's half arcs in the drawings of systems 1 and 2, as SystemDrawing.sample draws them."""

    @classmethod
    def setUpClass(cls):
        whole = part()
        tag_arc_notes(whole)
        systems = [s for page in B.split_part_to_systems(whole) for s in page.systems]
        b_start, b_stop = (n.get("id") for n in whole.iter("note")
                           if any(s.get("number") == "2" for s in n.findall("notations/slur")))
        cls.ends = {0: b_start, 1: b_stop}
        cls.drawn = {}
        for i in cls.ends:
            tk = verovio.toolkit()
            tk.setOptions({"xmlIdSeed": 1})
            sample = B.SystemDrawing(tk, systems, i, B.Style(), PLAIN_LOOK, False, False).sample(
                systems[i].part, random.Random(i))
            cls.drawn[i] = (sample, tk.getMEI())

    def interline(self, svg: bytes) -> float:
        lines = [float(y) for g in etree.fromstring(svg).iter(f"{SVG}g")
                 if (g.get("class") or "").split()[:1] == ["staff"] for p in g.findall(f"{SVG}path")[:2]
                 for y in re.findall(r"M-?[\d.]+ (-?[\d.]+)", p.get("d"))]
        return lines[1] - lines[0]

    def test_the_start_half_runs_to_the_systems_right_edge(self):
        sample, mei = self.drawn[0]
        _, right = arc_x_extent(sample.drawn.svg, mei, self.ends[0])
        self.assertLess(staff_x_extent(sample.drawn.svg)[1] - right, self.interline(sample.drawn.svg))
        self.assertEqual(arcs_of(sample.lmx), ["3:slur:start", "4:slur:start", "4:tied:start"])

    def test_the_continued_half_runs_from_the_systems_left_edge(self):
        """It starts left of the system's first bar's notes: before the first barline."""
        sample, mei = self.drawn[1]
        left, _ = arc_x_extent(sample.drawn.svg, mei, self.ends[1])
        first_barline = min(float(x) for g in etree.fromstring(sample.drawn.svg).iter(f"{SVG}g")
                            if (g.get("class") or "").startswith("barLine")
                            for p in g.findall(f"{SVG}path") for x in re.findall(r"M(-?[\d.]+) ", p.get("d")))
        self.assertLess(left, first_barline)


if __name__ == "__main__":
    unittest.main()
