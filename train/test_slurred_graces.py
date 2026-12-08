"""Tests for seq.slurred_graces and build_slurred_grace_crops. Run from train/: python -m unittest test_slurred_graces"""
from __future__ import annotations

import random
import unittest
import xml.etree.ElementTree as ET
from collections import Counter

import build_slurred_grace_crops as builder
from build_seq_dataset import linearize
from seq import slurred_graces as sg

# Key of G, 4/4 at divisions 1: voice 1 halves B5 then C#5 (an accidental at onset 2); voice 2 F#5 D5 quarters then G4.
MEASURE = """<part><measure number="1"><attributes><divisions>1</divisions><key><fifths>1</fifths></key>
<time><beats>4</beats><beat-type>4</beat-type></time><staves>2</staves>
<clef number="1"><sign>G</sign><line>2</line></clef><clef number="2"><sign>F</sign><line>4</line></clef></attributes>
<note><pitch><step>B</step><octave>5</octave></pitch><duration>2</duration><voice>1</voice><type>half</type><staff>1</staff></note>
<note><pitch><step>C</step><alter>1</alter><octave>5</octave></pitch><duration>2</duration><voice>1</voice><type>half</type><accidental>sharp</accidental><staff>1</staff></note>
<backup><duration>4</duration></backup>
<note><pitch><step>F</step><alter>1</alter><octave>5</octave></pitch><duration>1</duration><voice>2</voice><type>quarter</type><staff>1</staff></note>
<note><pitch><step>D</step><octave>5</octave></pitch><duration>1</duration><voice>2</voice><type>quarter</type><staff>1</staff></note>
<note><pitch><step>G</step><octave>4</octave></pitch><duration>2</duration><voice>2</voice><type>half</type><staff>1</staff></note>
<backup><duration>4</duration></backup>
<note><rest measure="yes"/><duration>4</duration><voice>5</voice><staff>2</staff></note>
</measure></part>"""


def graces_of(part: ET.Element) -> list[ET.Element]:
    return [n for n in part.find("measure").findall("note") if n.find("grace") is not None]


def principal_of(measure: ET.Element, grace: ET.Element) -> ET.Element:
    after = list(measure)[list(measure).index(grace):]
    return next(n for n in after if n.tag == "note" and n.find("grace") is None)


class PlacesTest(unittest.TestCase):
    def test_every_head_starting_with_the_other_voice(self):
        found = sg.places(ET.fromstring(MEASURE).find("measure"))
        got = sorted((h.note.findtext("pitch/step"), h.onset, lower) for h, _, lower in found)
        self.assertEqual(got, [("B", 0, False), ("C", 2, False), ("F", 0, True), ("G", 2, True)])


class SlurredGracesTest(unittest.TestCase):
    def test_slurred_to_a_head_of_its_voice_in_either_voice(self):
        voices = set()
        for seed in range(300):
            part = ET.fromstring(MEASURE)
            counts = sg.slurred_graces(part, random.Random(seed))
            graces = graces_of(part)
            self.assertEqual(len(graces), counts.graces)
            if not graces:
                continue
            measure = part.find("measure")
            principal = list(measure)[list(measure).index(graces[-1]) + 1]
            self.assertIsNone(principal.find("grace"))
            self.assertIsNotNone(principal.find("notations/slur[@type='stop']"))
            self.assertIsNotNone(graces[0].find("notations/slur[@type='start']"))
            self.assertEqual(principal.findtext("voice"), graces[0].findtext("voice"))
            voices.add(graces[0].findtext("voice"))
        self.assertEqual(voices, {"1", "2"})

    def test_spelled_by_the_key_and_never_on_a_letter_with_an_accidental(self):
        before_c_sharp = set()
        for seed in range(300):
            part = ET.fromstring(MEASURE)
            sg.slurred_graces(part, random.Random(seed))
            for g in graces_of(part):
                if g.findtext("pitch/step") == "F":
                    self.assertEqual(g.findtext("pitch/alter"), "1")
                if principal_of(part.find("measure"), g).findtext("pitch/step") in "CG":
                    before_c_sharp.add(g.findtext("pitch/step"))
        self.assertTrue(before_c_sharp)
        self.assertNotIn("C", before_c_sharp)

    def test_figures_come_in_the_mix_and_beamed_figures_are_never_slashed(self):
        drawn = Counter()
        for seed in range(4000):
            part = ET.fromstring(MEASURE)
            counts = sg.slurred_graces(part, random.Random(seed))
            graces = graces_of(part)
            if not graces:
                continue
            kinds = {g.findtext("type") for g in graces}
            slashes = {g.find("grace").get("slash") == "yes" for g in graces}
            self.assertEqual((len(kinds), len(slashes)), (1, 1))
            shape = sg.Shape(len(graces), kinds.pop(), slashes.pop())
            self.assertIn(shape, sg.SHAPES)
            self.assertEqual(counts.by[f"shape {shape.key}"], 1)
            self.assertFalse(shape.notes > 1 and shape.slash)
            self.assertEqual({len(g.findall("beam")) for g in graces},
                             {0} if shape.notes == 1 else {sg.BEAMS[shape.kind]})
            drawn[shape] += 1
        total, weight = sum(drawn.values()), sum(sg.SHAPES.values())
        for shape, w in sg.SHAPES.items():
            self.assertLess(abs(drawn[shape] / total - w / weight), 0.02 + 0.3 * w / weight, shape)

    def test_a_beamed_figure_is_labelled_unslashed(self):
        for seed in range(400):
            part = ET.fromstring(MEASURE)
            sg.slurred_graces(part, random.Random(seed))
            if len(graces_of(part)) > 1:
                break
        lmx = linearize(part)
        self.assertIn("grace", lmx.split())
        self.assertNotIn("grace:slash", lmx.split())

    def test_no_place_no_change(self):
        one_voice = ET.fromstring(MEASURE)
        measure = one_voice.find("measure")
        for n in [n for n in measure.findall("note") if n.findtext("voice") == "2"]:
            measure.remove(n)
        before = ET.tostring(one_voice)
        self.assertEqual(sg.slurred_graces(one_voice, random.Random(0)).graces, 0)
        self.assertEqual(ET.tostring(one_voice), before)


class BuilderTest(unittest.TestCase):
    def test_held_out_probe_scores_are_never_built(self):
        self.assertIn(6400, builder.HELD_OUT)
        self.assertIn(6999, builder.HELD_OUT)
        self.assertNotIn(6399, builder.HELD_OUT)
        self.assertNotIn(7000, builder.HELD_OUT)

    def test_a_system_with_a_place_is_found(self):
        system = type("System", (), {"part": ET.fromstring(MEASURE)})()
        self.assertTrue(builder.has_a_place(system))


if __name__ == "__main__":
    unittest.main()
