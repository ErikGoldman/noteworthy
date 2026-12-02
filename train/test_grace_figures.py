"""Tests for seq.grace_figures. Run from train/: python -m unittest test_grace_figures"""
from __future__ import annotations

import random
import unittest
import xml.etree.ElementTree as ET
from collections import Counter

from seq import grace_figures as F
from test_beamed_graces import graces, main_notes, part_of, sixteenth_group
from test_interlocking import measure

SHARP = "<accidental>sharp</accidental>"


def with_key(m: ET.Element, fifths: int) -> ET.Element:
    key = ET.SubElement(m.find("attributes"), "key")
    ET.SubElement(key, "fifths").text = str(fifths)
    return m


def figures_of(seeds: range, steps: str = "CDEF", fifths: int = 0) -> list[tuple[ET.Element, F.Counts]]:
    out = []
    for seed in seeds:
        m = with_key(measure(sixteenth_group(steps)), fifths)
        out.append((m, F.grace_figures(part_of(m), random.Random(seed))))
    return out


def beam_kinds(n: ET.Element) -> list[str]:
    return [b.text for b in n.findall("beam")]


class GraceFiguresTest(unittest.TestCase):
    def test_figures_hold_one_to_four_graces_and_runs_are_often_32nds(self):
        sizes, run_values = Counter(), Counter()
        for m, counts in figures_of(range(2000)):
            if counts.figures:
                sizes[len(graces(m))] += 1
                if len(graces(m)) > 1:
                    run_values[graces(m)[0].findtext("type")] += 1
        self.assertEqual(set(sizes), {1, 2, 3, 4})
        self.assertGreater(run_values["32nd"] / sum(run_values.values()), 0.35)

    def test_figures_stand_before_the_group_or_inside_it_about_equally(self):
        before = total = 0
        for m, counts in figures_of(range(2000)):
            if counts.figures:
                total += 1
                before += list(m.iter("note"))[0].find("grace") is not None
        self.assertAlmostEqual(before / total, F.BEFORE_SHARE, delta=0.06)

    def test_main_notes_keep_pitches_and_values_with_a_figure(self):
        for m, counts in figures_of(range(300)):
            if counts.figures:
                self.assertEqual([n.findtext("pitch/step") for n in main_notes(m)], list("CDEF"))
                self.assertTrue(all(n.findtext("type") == "16th" for n in main_notes(m)))

    def test_pitches_step_toward_the_next_note_spelled_by_the_key(self):
        for m, counts in figures_of(range(400), fifths=2):  # F# and C# in the key
            if not counts.figures:
                continue
            notes = list(m.iter("note"))
            k = max(i for i, n in enumerate(notes) if n.find("grace") is not None)
            target = notes[k + 1]
            last = notes[k]
            index = lambda n: int(n.findtext("pitch/octave")) * 7 + F.STEPS.index(n.findtext("pitch/step"))
            self.assertEqual(abs(index(last) - index(target)), 1)
            for g in graces(m):
                self.assertEqual(int(g.findtext("pitch/alter", "0")), F.key_alter(g.findtext("pitch/step"), 2))

    def test_no_figure_uses_a_letter_an_earlier_note_prints_an_accidental_on(self):
        for seed in range(400):
            m = with_key(measure(sixteenth_group("CDEFGAB", {k: SHARP for k in range(7)})), 0)
            F.grace_figures(part_of(m), random.Random(seed))
            for g in graces(m):
                notes = list(m.iter("note"))
                earlier = {n.findtext("pitch/step") for n in notes[:notes.index(g)]
                           if n.find("accidental") is not None}
                self.assertNotIn(g.findtext("pitch/step"), earlier)

    def test_a_lookalike_sets_a_run_apart_by_its_beams_and_adds_no_grace(self):
        seen = 0
        for m, counts in figures_of(range(400), steps="CDEFGA"):
            if not counts.lookalikes:
                continue
            seen += 1
            self.assertEqual(graces(m), [])
            kinds = [beam_kinds(n) for n in main_notes(m)]
            self.assertTrue(any(k == [] or k[0] == "end" for k in kinds[:-1]))  # the one group is now in parts
            for k in kinds:
                self.assertIn(len(k), (0, 2))  # a lone note loses both levels; the rest keep both, alike
                self.assertLessEqual(len(set(k)), 1)
        self.assertGreater(seen, 50)

    def test_about_half_the_measures_take_nothing(self):
        took = sum(bool(c.figures or c.lookalikes or c.unspellable) for _, c in figures_of(range(2000)))
        self.assertAlmostEqual(took / 2000, F.FIGURE_SHARE + F.LOOKALIKE_SHARE, delta=0.04)

    def test_a_key_changed_after_the_first_note_gives_up_the_figure_loudly(self):
        for seed in range(200):
            m = measure(sixteenth_group())
            late = ET.SubElement(m, "attributes")
            ET.SubElement(ET.SubElement(late, "key"), "fifths").text = "3"
            counts = F.grace_figures(part_of(m), random.Random(seed))
            self.assertEqual(graces(m), [])
            self.assertEqual(counts.figures, 0)

    def test_mixed_and_short_groups_take_nothing(self):
        m = measure(sixteenth_group("CD"))
        self.assertEqual(F.even_groups(m), [])


if __name__ == "__main__":
    unittest.main()
