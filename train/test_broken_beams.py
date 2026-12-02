"""Tests for seq.broken_beams. Run from train/: python -m pytest test_broken_beams.py"""
from __future__ import annotations

import difflib
import random
import unittest
import xml.etree.ElementTree as ET

from build_seq_dataset import linearize
from seq.broken_beams import BREAK_SHARE, broken_second_beams


def beamed(step: str, kinds: tuple[str, str], chord: bool = False) -> str:
    beams = "".join(f'<beam number="{n}">{kind}</beam>' for n, kind in enumerate(kinds, 1))
    return (f"<note>{'<chord/>' if chord else ''}<pitch><step>{step}</step><octave>5</octave></pitch>"
            f"<duration>1</duration><voice>1</voice><type>16th</type><stem>up</stem><staff>1</staff>{beams}</note>")


def group(steps: str, second: list[str] | None = None) -> str:
    """Sixteenths under one beam; second gives the level-2 kinds (unbroken by default)."""
    first = ["begin"] + ["continue"] * (len(steps) - 2) + ["end"]
    return "".join(beamed(s, (a, b)) for s, a, b in zip(steps, first, second or first))


def rest(duration: int) -> str:
    return f"<note><rest/><duration>{duration}</duration><voice>1</voice><staff>1</staff></note>"


def part(*bodies: str, beat_type: str = "4", beats: str = "4") -> ET.Element:
    measures = "".join(
        f'<measure number="{k + 1}">'
        + ('<attributes><divisions>4</divisions><key><fifths>0</fifths></key>'
           f'<time><beats>{beats}</beats><beat-type>{beat_type}</beat-type></time><staves>2</staves>'
           '<clef number="1"><sign>G</sign><line>2</line></clef><clef number="2"><sign>F</sign><line>4</line></clef>'
           '</attributes>' if k == 0 else "")
        + body
        + '<backup><duration>16</duration></backup><note><rest measure="yes"/><duration>16</duration><voice>5</voice>'
          '<staff>2</staff></note></measure>'
        for k, body in enumerate(bodies))
    return ET.fromstring(f"<part>{measures}</part>")


def second_beams(p: ET.Element) -> list[str]:
    return [n.findtext("beam[@number='2']") for n in p.iter("note") if n.find("beam[@number='2']") is not None]


class BrokenBeamsTest(unittest.TestCase):
    def test_four_sixteenths_break_two_and_two(self):
        p = part(group("CDEF") + rest(12))
        self.assertEqual(broken_second_beams(p, random.Random(0)), 1)
        self.assertEqual(second_beams(p), ["begin", "end", "begin", "end"])

    def test_the_primary_beam_is_kept(self):
        p = part(group("CDEF") + rest(12))
        broken_second_beams(p, random.Random(0))
        self.assertEqual([n.findtext("beam[@number='1']") for n in p.iter("note") if n.find("beam") is not None],
                         ["begin", "continue", "continue", "end"])

    def test_two_beats_break_four_and_four(self):
        p = part(group("CDEFGABC") + rest(8))
        broken_second_beams(p, random.Random(0))
        self.assertEqual(second_beams(p), ["begin", "continue", "continue", "end", "begin", "continue", "continue",
                                           "end"])

    def test_no_side_is_left_a_hook(self):
        # Five sixteenths from the beat's last: the middle of their two beats falls one head from the start.
        p = part(rest(3) + group("CDEFG") + rest(8))
        self.assertEqual(broken_second_beams(p, random.Random(0)), 0)

    def test_after_a_rest_the_break_is_at_the_beat(self):
        p = part(rest(1) + group("CDEFG") + rest(10))
        broken_second_beams(p, random.Random(0))
        self.assertEqual(second_beams(p), ["begin", "continue", "end", "begin", "end"])

    def test_compound_meters_are_left_alone(self):
        p = part(group("CDEF") + rest(8), beats="6", beat_type="8")
        before = ET.tostring(p)
        self.assertEqual(broken_second_beams(p, random.Random(0)), 0)
        self.assertEqual(ET.tostring(p), before)

    def test_a_second_beam_already_broken_is_left_alone(self):
        p = part(group("CDEF", ["begin", "end", "begin", "end"]) + rest(12))
        self.assertEqual(broken_second_beams(p, random.Random(0)), 0)

    def test_a_chord_breaks_with_its_head(self):
        body = (beamed("C", ("begin", "begin")) + beamed("D", ("continue", "continue"))
                + beamed("E", ("continue", "continue")) + beamed("G", ("continue", "continue"), chord=True)
                + beamed("F", ("end", "end")) + rest(12))
        p = part(body)
        broken_second_beams(p, random.Random(0))
        self.assertEqual(second_beams(p), ["begin", "end", "begin", "begin", "end"])

    def test_about_half_the_groups_break_and_never_none(self):
        broken = total = 0
        for seed in range(200):
            p = part(*[group("CDEF") * 4] * 4)
            count = broken_second_beams(p, random.Random(seed))
            self.assertGreaterEqual(count, 1)
            broken += count
            total += 16
        self.assertAlmostEqual(broken / total, BREAK_SHARE, delta=0.05)

    def test_the_same_seed_breaks_the_same_groups(self):
        a, b = part(*[group("CDEF") * 4] * 2), part(*[group("CDEF") * 4] * 2)
        broken_second_beams(a, random.Random(3))
        broken_second_beams(b, random.Random(3))
        self.assertEqual(ET.tostring(a), ET.tostring(b))

    def test_the_label_follows_the_drawing(self):
        p = part(group("CDEF") * 4)
        before = linearize(p).split()
        breaks = broken_second_beams(p, random.Random(0))
        after = linearize(p).split()
        edits = [op for op in difflib.SequenceMatcher(a=before, b=after, autojunk=False).get_opcodes()
                 if op[0] != "equal"]
        self.assertTrue(all(kind == "insert" for kind, *_ in edits), edits)
        self.assertEqual(sorted(t for *_, j1, j2 in edits for t in after[j1:j2]), sorted(["beam:begin", "beam:end"] * breaks))


if __name__ == "__main__":
    unittest.main()
