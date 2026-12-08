"""Tests for seq.lone_rests. Run from train/: python -m unittest test_lone_rests"""
from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET

import numpy as np

from build_seq_dataset import linearize
from seq import lone_rests as lr

HEAD = """<part><measure number="1"><attributes><divisions>2</divisions><key><fifths>0</fifths></key>
<time><beats>4</beats><beat-type>4</beat-type></time><staves>2</staves>
<clef number="1"><sign>G</sign><line>2</line></clef><clef number="2"><sign>F</sign><line>4</line></clef></attributes>"""
TAIL = """<backup><duration>8</duration></backup>
<note><rest measure="yes"/><duration>8</duration><voice>5</voice><staff>2</staff></note></measure></part>"""


def note(step: str, octave: int, voice: str, stem: str, duration: int = 2, kind: str = "quarter",
         beam: str | None = None) -> str:
    beam_xml = f'<beam number="1">{beam}</beam>' if beam else ""
    return (f"<note><pitch><step>{step}</step><octave>{octave}</octave></pitch><duration>{duration}</duration>"
            f"<voice>{voice}</voice><type>{kind}</type><stem>{stem}</stem>{beam_xml}<staff>1</staff></note>")


def rest(voice: str, duration: int = 2, kind: str = "quarter", hidden: bool = False) -> str:
    attr = ' print-object="no"' if hidden else ""
    return (f"<note{attr}><rest/><duration>{duration}</duration><voice>{voice}</voice><type>{kind}</type>"
            f"<staff>1</staff></note>")


def part(upper: str, lower: str, upper_voice: str = "1", lower_voice: str = "2") -> ET.Element:
    """Two voices on the treble staff: `upper` and `lower` are their notes, numbered as given."""
    xml = HEAD + upper.replace('<voice>U</voice>', f'<voice>{upper_voice}</voice>') + \
        "<backup><duration>8</duration></backup>" + lower.replace('<voice>L</voice>', f'<voice>{lower_voice}</voice>') + TAIL
    return ET.fromstring(xml)


# The Heller figure: the lower voice's eighths alone on beat 1, stems down at their pitch default (D5 E5 above the
# middle line); the upper voice rests there, then D5 quarters stemmed up, against their default.
UPPER_STEM_UP = rest("U") + note("D", 5, "U", "up") * 3
LOWER_RUN = (note("D", 5, "L", "down", 1, "eighth", "begin") + note("E", 5, "L", "down", 1, "eighth", "end")
             + note("B", 4, "L", "down", 6, "half"))
# The own-stem figure at the bar end: the lower voice's G4 quarter stemmed down, against its default (up), alone on
# beat 4 while the upper voice rests; the upper voice's quarters at their default.
UPPER_END_REST = note("D", 5, "U", "down") * 3 + rest("U")
LOWER_OWN_END = note("B", 4, "L", "down", 6, "half") + note("G", 4, "L", "down")


class CandidatesTest(unittest.TestCase):
    def test_the_other_voices_stem_names_the_lone_run(self):
        (c,) = lr.candidates(part(UPPER_STEM_UP, LOWER_RUN))
        self.assertEqual((c.form, c.voice, c.position, c.staff), ("other", "2", "start", "1"))
        self.assertEqual(len(c.rests), 1)

    def test_a_label_numbered_against_the_cue_is_no_candidate(self):
        self.assertEqual(lr.candidates(part(UPPER_STEM_UP, LOWER_RUN, upper_voice="2", lower_voice="1")), [])

    def test_no_cue_when_every_stem_is_at_its_default(self):
        upper = rest("U") + note("D", 5, "U", "down") * 3
        self.assertEqual(lr.candidates(part(upper, LOWER_RUN)), [])

    def test_a_rest_already_hidden_leaves_nothing_to_hide(self):
        upper = rest("U", hidden=True) + note("D", 5, "U", "up") * 3
        self.assertEqual(lr.candidates(part(upper, LOWER_RUN)), [])

    def test_own_stems_at_the_bar_end(self):
        (c,) = lr.candidates(part(UPPER_END_REST, LOWER_OWN_END))
        self.assertEqual((c.form, c.position), ("own", "end"))

    def test_own_stems_at_the_bar_start_are_left_alone(self):
        upper = rest("U") + note("D", 5, "U", "down") * 3
        lower = note("G", 4, "L", "down") + note("B", 4, "L", "down", 6, "half")
        self.assertEqual(lr.candidates(part(upper, lower)), [])

    def test_a_third_voice_on_the_staff_leaves_the_bar_out(self):
        third = "<backup><duration>8</duration></backup>" + note("C", 4, "3", "up", 8, "whole")
        p = part(UPPER_STEM_UP, LOWER_RUN + third)
        self.assertEqual(lr.candidates(p), [])


class HideTest(unittest.TestCase):
    def test_hiding_changes_the_label_only_by_the_hidden_rest(self):
        p = part(UPPER_STEM_UP, LOWER_RUN)
        plain = linearize(p)
        found = lr.hide_rests_beside_lone_notes(p)
        self.assertEqual(len(found), 1)
        hidden = linearize(p)
        self.assertTrue(lr.only_rests_hidden(plain, hidden))
        self.assertEqual(hidden.split().count("print-object:no") - plain.split().count("print-object:no"), 1)
        self.assertEqual(lr.candidates(p), [])


class DrawnAsIntendedTest(unittest.TestCase):
    def test_label_check(self):
        self.assertTrue(lr.only_rests_hidden("a rest quarter b", "a print-object:no rest quarter b"))
        self.assertFalse(lr.only_rests_hidden("a rest quarter b", "a rest quarter b"))
        self.assertFalse(lr.only_rests_hidden("a rest quarter b", "a print-object:no rest quarter c"))
        self.assertFalse(lr.only_rests_hidden("a C4 quarter", "a print-object:no C4 quarter"))

    def test_image_check(self):
        plain = np.full((20, 20), 255, np.uint8)
        plain[2:8, 2:8] = 0
        plain[12:18, 12:18] = 0
        less = plain.copy()
        less[12:18, 12:18] = 255
        moved = np.roll(plain, 3, axis=1)
        self.assertTrue(lr.only_ink_removed(plain, less))
        self.assertFalse(lr.only_ink_removed(plain, plain))
        self.assertFalse(lr.only_ink_removed(plain, moved))
        self.assertFalse(lr.only_ink_removed(plain, less[:, :19]))


class PitchDefaultTest(unittest.TestCase):
    def test_defaults(self):
        b4, d5, g4 = 4 * 7 + 6, 5 * 7 + 1, 4 * 7 + 4
        self.assertEqual(lr.pitch_default_stem([b4], "G2"), "down")
        self.assertEqual(lr.pitch_default_stem([d5], "G2"), "down")
        self.assertEqual(lr.pitch_default_stem([g4], "G2"), "up")
        self.assertIsNone(lr.pitch_default_stem([b4 - 2, b4 + 2], "G2"))
        self.assertIsNone(lr.pitch_default_stem([g4], "X1"))


if __name__ == "__main__":
    unittest.main()
