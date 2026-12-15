"""Tests for seq.shared_beams. Run from train/: python -m unittest test_shared_beams"""
from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET

from seq.shared_beams import across, same_staff
from seq.staff_place import Clefs, placed_notes
from test_interlocking import measure, note, voice_events

RUN = "".join(note(s, 4) for s in "CEDF")                       # four sixteenths on the first beat
REST_OF_BAR = note("G", 4, duration=12, kind="half")            # dotted half's length, filling a 4/4 bar


def part_of(m: ET.Element) -> Clefs:
    part = ET.Element("part")
    part.append(m)
    return Clefs(part)


def beams(m: ET.Element, voice: str) -> list[list[str]]:
    return [[f"{b.get('number')}:{b.text}" for b in n.findall("beam")]
            for n in m.findall("note") if n.findtext("voice") == voice and n.find("rest") is None]


class AcrossTest(unittest.TestCase):
    def test_odd_notes_cross_in_one_voice_under_two_levels(self):
        m = measure(RUN + REST_OF_BAR)
        self.assertTrue(across(m, part_of(m), 0))
        staves = [n.findtext("staff") for n in m.findall("note")][:4]
        self.assertEqual(staves, ["1", "2", "1", "2"])
        self.assertEqual({n.findtext("voice") for n in m.findall("note")}, {"1"})
        self.assertEqual(beams(m, "1")[:4], [["1:begin", "2:begin"], ["1:continue", "2:continue"],
                                             ["1:continue", "2:continue"], ["1:end", "2:end"]])

    def test_moved_notes_keep_their_stems(self):
        m = measure(RUN + REST_OF_BAR)
        self.assertTrue(across(m, part_of(m), 0))
        self.assertEqual([n.findtext("stem") for n in m.findall("note")][:4], ["up"] * 4)


class SameStaffTest(unittest.TestCase):
    def test_new_voice_runs_to_both_barlines(self):
        m = measure(note("G", 4, duration=4, kind="quarter") + RUN + note("A", 4, duration=8, kind="half"))
        self.assertTrue(same_staff(m, 4, part_of(m), 0))
        _, end = placed_notes(m)
        placed = [p for p in placed_notes(m)[0] if p.note.findtext("voice") == "2"]
        self.assertEqual(placed[0].onset, 0)
        self.assertEqual(placed[-1].onset + int(placed[-1].note.findtext("duration")), end)
        self.assertEqual([e for e in voice_events(m, "2") if e[1] != "rest"], [(5, "E"), (7, "F")])
        self.assertTrue(all(len(b) == 2 for b in beams(m, "2")))


if __name__ == "__main__":
    unittest.main()
