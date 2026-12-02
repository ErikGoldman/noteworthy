"""Tests for seq.v_accents. Run from train/: python -m unittest test_v_accents"""
from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET

from build_seq_dataset import linearize
from seq.v_accents import strong_accents_below


def quarter(step: str, stem: str, voice: int = 1, staff: int = 1, mark: str = "strong-accent") -> str:
    return (f"<note><pitch><step>{step}</step><octave>4</octave></pitch><duration>1</duration><voice>{voice}</voice>"
            f"<type>quarter</type><stem>{stem}</stem><staff>{staff}</staff>"
            f"<notations><articulations><{mark}/></articulations></notations></note>")


def part(body: str) -> ET.Element:
    return ET.fromstring(
        '<part><measure number="1"><attributes><divisions>1</divisions><key><fifths>0</fifths></key>'
        '<time><beats>4</beats><beat-type>4</beat-type></time><staves>2</staves>'
        '<clef number="1"><sign>G</sign><line>2</line></clef><clef number="2"><sign>F</sign><line>4</line></clef>'
        f'</attributes>{body}<backup><duration>4</duration></backup>'
        '<note><rest measure="yes"/><duration>4</duration><voice>5</voice><staff>2</staff></note></measure></part>')


def placements(p: ET.Element) -> list[str | None]:
    return [m.get("placement") for m in p.iter("strong-accent")]


class VAccentsTest(unittest.TestCase):
    def test_stem_up_strong_accents_go_below(self):
        p = part(quarter("C", "up") + quarter("D", "down") + quarter("E", "up") + quarter("F", "up", mark="accent"))
        self.assertEqual(strong_accents_below(p), 2)
        self.assertEqual(placements(p), ["below", None, "below"])

    def test_with_a_second_voice_on_the_staff_the_voice_decides(self):
        p = part(quarter("C", "up") * 4 + "<backup><duration>4</duration></backup>" + quarter("A", "down", voice=2) * 4)
        self.assertEqual(strong_accents_below(p), 0)
        self.assertEqual(set(placements(p)), {None})

    def test_a_second_voice_on_the_other_staff_does_not_count(self):
        p = part(quarter("C", "up") * 4 + "<backup><duration>4</duration></backup>" + quarter("A", "down", 2, 2) * 4)
        self.assertEqual(strong_accents_below(p), 4)

    def test_a_part_without_one_is_unchanged(self):
        p = part(quarter("C", "down") * 4)
        before = ET.tostring(p)
        self.assertEqual(strong_accents_below(p), 0)
        self.assertEqual(ET.tostring(p), before)

    def test_the_label_does_not_change(self):
        p = part(quarter("C", "up") * 4)
        before = linearize(p)
        strong_accents_below(p)
        self.assertIn("strong-accent", before)
        self.assertEqual(linearize(p), before)


if __name__ == "__main__":
    unittest.main()
