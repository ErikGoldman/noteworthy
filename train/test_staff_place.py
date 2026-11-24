"""Tests for seq.staff_place. Run from train/: python -m unittest test_staff_place"""
from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET

from seq.staff_place import Clefs, ledger_lines, position


def pitch(step: str, octave: int) -> ET.Element:
    return ET.fromstring(f"<note><pitch><step>{step}</step><octave>{octave}</octave></pitch></note>")


def clef(sign: str, line: int) -> ET.Element:
    return ET.fromstring(f"<clef><sign>{sign}</sign><line>{line}</line></clef>")


class Places(unittest.TestCase):
    def test_lines_of_the_common_clefs(self):
        self.assertEqual(position(pitch("E", 4), clef("G", 2)), 0)   # treble bottom line
        self.assertEqual(position(pitch("F", 5), clef("G", 2)), 8)   # treble top line
        self.assertEqual(position(pitch("G", 2), clef("F", 4)), 0)   # bass bottom line
        self.assertEqual(position(pitch("C", 4), clef("C", 3)), 4)   # alto middle line

    def test_ledger_lines(self):
        treble = clef("G", 2)
        self.assertEqual([ledger_lines(position(pitch(s, o), treble)) for s, o in
                          (("G", 5), ("A", 5), ("C", 6), ("E", 6), ("D", 4), ("C", 4), ("A", 3), ("F", 3))],
                         [0, 1, 2, 3, 0, 1, 2, 3])

    def test_percussion_places_no_pitch(self):
        self.assertIsNone(position(pitch("C", 4), clef("percussion", 2)))


class ClefsInForce(unittest.TestCase):
    def test_a_change_after_a_backup_takes_effect_from_its_onset(self):
        part = ET.fromstring(
            '<part><measure><attributes><clef number="1"><sign>G</sign><line>2</line></clef>'
            '<clef number="2"><sign>F</sign><line>4</line></clef></attributes>'
            '<note><pitch><step>C</step><octave>5</octave></pitch><duration>4</duration><staff>1</staff></note>'
            '<backup><duration>4</duration></backup>'
            '<note><pitch><step>C</step><octave>3</octave></pitch><duration>2</duration><staff>2</staff></note>'
            '<attributes><clef number="2"><sign>G</sign><line>2</line></clef></attributes>'
            '<note><pitch><step>C</step><octave>4</octave></pitch><duration>2</duration><staff>2</staff></note>'
            '</measure><measure><note><pitch><step>C</step><octave>4</octave></pitch><duration>4</duration></note></measure></part>')
        clefs = Clefs(part)
        self.assertEqual(clefs.at("2", 0, 0).findtext("sign"), "F")
        self.assertEqual(clefs.at("2", 0, 1).findtext("sign"), "F")
        self.assertEqual(clefs.at("2", 0, 2).findtext("sign"), "G")
        self.assertEqual(clefs.at("2", 1, 0).findtext("sign"), "G")
        self.assertEqual(clefs.at("1", 1, 0).findtext("sign"), "G")


if __name__ == "__main__":
    unittest.main()
