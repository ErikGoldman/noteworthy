"""Tests for seq.beamed_graces. Run from train/: python -m unittest test_beamed_graces"""
from __future__ import annotations

import random
import unittest
import xml.etree.ElementTree as ET

from seq import beamed_graces as G
from test_interlocking import measure


def beamed(step: str, kind: str, levels: int, accidental: str = "") -> str:
    beams = "".join(f'<beam number="{n}">{kind}</beam>' for n in range(1, levels + 1))
    return (f"<note><pitch><step>{step}</step><octave>5</octave></pitch><duration>1</duration><voice>1</voice>"
            f"<type>16th</type>{accidental}<stem>down</stem><staff>1</staff>{beams}</note>")


def sixteenth_group(steps: str = "CDEF", accidentals: dict[int, str] | None = None) -> str:
    kinds = ["begin"] + ["continue"] * (len(steps) - 2) + ["end"]
    marks = accidentals or {}
    return "".join(beamed(s, k, 2, marks.get(i, "")) for i, (s, k) in enumerate(zip(steps, kinds)))


def part_of(*measures: ET.Element) -> ET.Element:
    part = ET.Element("part")
    part.extend(measures)
    return part


def graces(m: ET.Element) -> list[ET.Element]:
    return [n for n in m.findall("note") if n.find("grace") is not None]


def main_notes(m: ET.Element) -> list[ET.Element]:
    return [n for n in m.findall("note") if n.find("grace") is None]


class BeamedGracesTest(unittest.TestCase):
    def test_a_figure_stands_inside_the_group_never_before_its_first_note(self):
        for seed in range(50):
            m = measure(sixteenth_group())
            self.assertEqual(G.graces_in_beamed_groups(part_of(m), random.Random(seed)), 1)
            notes = list(m.iter("note"))
            first_grace = next(i for i, n in enumerate(notes) if n.find("grace") is not None)
            self.assertGreater(first_grace, 0)
            self.assertIsNone(notes[-1].find("grace"))

    def test_main_notes_and_their_beams_are_unchanged(self):
        m = measure(sixteenth_group())
        before = [ET.tostring(n) for n in main_notes(m)]
        G.graces_in_beamed_groups(part_of(m), random.Random(1))
        self.assertEqual([ET.tostring(n) for n in main_notes(m)], before)

    def test_values_match_the_next_note_about_half_the_time(self):
        matching = total = 0
        for seed in range(400):
            m = measure(sixteenth_group())
            G.graces_in_beamed_groups(part_of(m), random.Random(seed))
            kind = graces(m)[0].findtext("type")
            matching += kind == "16th"
            total += 1
        self.assertAlmostEqual(matching / total, G.MATCHING_SHARE, delta=0.08)

    def test_a_figure_of_several_graces_is_beamed_by_its_value(self):
        seen = False
        for seed in range(100):
            m = measure(sixteenth_group())
            G.graces_in_beamed_groups(part_of(m), random.Random(seed))
            figure = graces(m)
            if len(figure) < 2:
                continue
            seen = True
            count = {"eighth": 1, "16th": 2, "32nd": 3}[figure[0].findtext("type")]
            self.assertEqual([b.text for b in figure[0].findall("beam")], ["begin"] * count)
            self.assertEqual([b.text for b in figure[-1].findall("beam")], ["end"] * count)
            self.assertTrue(all(n.find("grace").get("slash") is None for n in figure))
        self.assertTrue(seen)

    def test_only_single_eighths_are_slashed(self):
        for seed in range(200):
            m = measure(sixteenth_group())
            G.graces_in_beamed_groups(part_of(m), random.Random(seed))
            for n in graces(m):
                if n.find("grace").get("slash") == "yes":
                    self.assertEqual(n.findtext("type"), "eighth")
                    self.assertEqual(len(graces(m)), 1)

    def test_pitch_never_comes_from_a_next_note_that_prints_an_accidental(self):
        sharp = "<accidental>sharp</accidental>"
        for seed in range(100):
            m = measure(sixteenth_group("CDEF", {k: sharp for k in range(1, 4)}))
            G.graces_in_beamed_groups(part_of(m), random.Random(seed))
            notes = list(m.iter("note"))
            k = next(i for i, n in enumerate(notes) if n.find("grace") is not None)
            previous = notes[k - 1].find("pitch/step").text
            self.assertTrue(all(n.find("pitch/step").text == previous for n in graces(m)))

    def test_short_groups_and_unbeamed_parts_take_no_figure(self):
        m = measure(sixteenth_group("CD"))
        self.assertEqual(G.graces_in_beamed_groups(part_of(m), random.Random(0)), 0)
        self.assertEqual(graces(m), [])

    def test_every_system_with_a_group_gets_at_least_one_figure(self):
        for seed in range(30):
            part = part_of(*(measure(sixteenth_group()) for _ in range(4)))
            self.assertGreaterEqual(G.graces_in_beamed_groups(part, random.Random(seed)), 1)


if __name__ == "__main__":
    unittest.main()
