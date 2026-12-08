"""Tests for seq.cross_staff_rests and build_seq_dataset's --cross-staff-rests. Run from train/:
python -m unittest test_cross_staff_rests"""
from __future__ import annotations

import random
import tempfile
import unittest
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

import verovio

import build_cross_staff_rest_crops as set_builder
import build_seq_dataset as b
from seq import cross_staff_rests as xs


def note(step: str, octave: int, staff: int, voice: int = 1, extra: str = "") -> str:
    return (f"<note{extra}><pitch><step>{step}</step><octave>{octave}</octave></pitch><duration>1</duration>"
            f"<voice>{voice}</voice><type>quarter</type><staff>{staff}</staff></note>")


def rest(staff: int, voice: int = 1, attributes: str = "", rest_attributes: str = "") -> str:
    return (f"<note{attributes}><rest{rest_attributes}/><duration>1</duration><voice>{voice}</voice><type>quarter</type>"
            f"<staff>{staff}</staff></note>")


def part(*voice_1: str, lower: str = "") -> ET.Element:
    """One 4/4 bar (divisions 1) whose voice 1 is voice_1; lower: voice 5's music on staff 2 (a whole rest without)."""
    voice_5 = lower or '<note><rest measure="yes"/><duration>4</duration><voice>5</voice><staff>2</staff></note>'
    return ET.fromstring(
        '<part id="P1"><measure number="1"><attributes><divisions>1</divisions><key><fifths>0</fifths></key>'
        '<time><beats>4</beats><beat-type>4</beat-type></time><staves>2</staves>'
        '<clef number="1"><sign>G</sign><line>2</line></clef><clef number="2"><sign>F</sign><line>4</line></clef>'
        f'</attributes>{"".join(voice_1)}<backup><duration>4</duration></backup>{voice_5}</measure></part>')


# Voice 1 starts on the lower staff, rests there, then goes on above: the print draws the rest above.
CROSSING = (note("C", 3, 2), rest(2), note("E", 5, 1), note("G", 5, 1))


def rest_staves(p: ET.Element) -> list[str]:
    return [n.findtext("staff") for n in p.iter("note") if n.find("rest") is not None and n.findtext("voice") == "1"]


class CandidatesTest(unittest.TestCase):
    def test_a_rest_before_the_other_staffs_notes_goes_there(self):
        found = xs.candidates(part(*CROSSING))
        self.assertEqual([(n.find("rest") is not None, staff) for n, staff in found], [(True, 1)])

    def test_with_no_next_note_the_previous_one_decides(self):
        found = xs.candidates(part(note("C", 3, 2), note("E", 5, 1), note("G", 5, 1), rest(2)))
        self.assertEqual([staff for _, staff in found], [1])

    def test_a_rest_beside_its_own_staffs_notes_stays(self):
        self.assertEqual(xs.candidates(part(note("E", 5, 1), note("C", 3, 2), rest(2), note("D", 3, 2))), [])

    def test_a_voice_on_one_staff_has_none(self):
        self.assertEqual(xs.candidates(part(note("C", 5, 1), rest(1), note("E", 5, 1), note("G", 5, 1))), [])

    def test_hidden_and_whole_bar_rests_are_not_moved(self):
        hidden = part(note("C", 3, 2), rest(2, attributes=' print-object="no"'), note("E", 5, 1), note("G", 5, 1))
        self.assertEqual(xs.candidates(hidden), [])
        whole_bar = part(note("C", 3, 2), rest(2, rest_attributes=' measure="yes"'), note("E", 5, 1), note("G", 5, 1))
        self.assertEqual(xs.candidates(whole_bar), [])

    def test_hidden_notes_do_not_make_a_voice_cross(self):
        hidden_below = part(note("C", 3, 2, extra=' print-object="no"'), rest(1), note("E", 5, 1), note("G", 5, 1))
        self.assertEqual(xs.candidates(hidden_below), [])


class MovedTest(unittest.TestCase):
    def test_the_copy_moves_the_rest_and_ids_it_the_original_is_untouched(self):
        written = part(*CROSSING)
        moved, rests = xs.with_rests_moved(written)
        self.assertEqual(rest_staves(written), ["2"])
        self.assertEqual(rest_staves(moved), ["1"])
        self.assertEqual(rests, [xs.MovedRest("xsrest0", 1)])
        self.assertEqual([n.get("id") for n in moved.iter("note") if n.get("id")], ["xsrest0"])

    def test_the_label_follows_the_move(self):
        written = part(*CROSSING)
        moved, _ = xs.with_rests_moved(written)
        self.assertNotEqual(b.linearize(moved), b.linearize(written))
        self.assertIn("rest", b.linearize(moved))

    def test_two_in_three_by_the_name_alone(self):
        names = [f"{score:06d}/{system}" for score in range(300) for system in range(10)]
        share = sum(map(xs.drawn_moved, names)) / len(names)
        self.assertAlmostEqual(share, 2 / 3, delta=0.02)
        self.assertEqual([xs.drawn_moved(n) for n in names[:50]], [xs.drawn_moved(n) for n in names[:50]])


def drawn(p: ET.Element, seed: int = 3) -> b.DrawnSystem:
    tk = verovio.toolkit()
    tk.setOptions({"xmlIdSeed": 1})
    musicxml = ET.tostring(b.part_to_score(p).getroot(), encoding="unicode", xml_declaration=True)
    return b.drawn_system(tk, musicxml, random.Random(seed))


class GlyphCheckTest(unittest.TestCase):
    def test_the_glyph_is_found_by_its_id_on_the_staff_it_was_drawn_on(self):
        moved, rests = xs.with_rests_moved(part(*CROSSING))
        d = drawn(moved)
        full = b.rasterized(d.svg)
        on_upper = xs.interlines_off_target(d.svg, d.origin[0], d.staves, rests[0], b.rasterized, full)
        on_lower = xs.interlines_off_target(d.svg, d.origin[0], d.staves, xs.MovedRest(rests[0].id, 2),
                                            b.rasterized, full)
        self.assertLess(on_upper, xs.ON_TARGET_INTERLINES)
        self.assertGreater(on_lower, xs.ON_TARGET_INTERLINES)
        self.assertTrue(xs.all_on_target(d.svg, d.origin[0], d.staves, rests, b.rasterized))
        self.assertFalse(xs.all_on_target(d.svg, d.origin[0], d.staves, [xs.MovedRest(rests[0].id, 2)],
                                          b.rasterized))

    def test_a_missing_id_fails_the_check(self):
        moved, _ = xs.with_rests_moved(part(*CROSSING))
        d = drawn(moved)
        self.assertFalse(xs.all_on_target(d.svg, d.origin[0], d.staves, [xs.MovedRest("nothing", 1)], b.rasterized))


class SystemDrawingStub:
    """What moved_rests_sample reads of a SystemDrawing, with its drawing replaced."""
    def __init__(self, written: ET.Element, drawn_sample):
        self.in_order = [type("System", (), {"part": written})()]
        self.i = 0
        self.with_staccatissimo = False
        self.drawn_sample = drawn_sample

    def sample(self, label_part, rng):
        rng.random()  # a drawing takes draws: a fallback must give them back
        return self.drawn_sample(label_part)


def moved_name(moved: bool) -> str:
    return next(f"x{k}" for k in range(100) if xs.drawn_moved(f"x{k}") == moved)


class MovedRestsSampleTest(unittest.TestCase):
    def run_sample(self, written: ET.Element, name: str, drawn_sample):
        rng, counts = random.Random(0), Counter()
        sample = b.moved_rests_sample(SystemDrawingStub(written, drawn_sample), name, rng, counts)
        return sample, counts, rng.random()

    def test_a_system_without_candidates_is_left_alone_and_takes_no_draw(self):
        sample, counts, next_draw = self.run_sample(part(note("C", 5, 1), rest(1), note("E", 5, 1), note("G", 5, 1)),
                                                    moved_name(True), lambda p: self.fail("drawn"))
        self.assertIsNone(sample)
        self.assertEqual(counts, Counter())
        self.assertEqual(next_draw, random.Random(0).random())

    def test_the_hash_leaves_one_in_three_as_written(self):
        sample, counts, next_draw = self.run_sample(part(*CROSSING), moved_name(False), lambda p: self.fail("drawn"))
        self.assertIsNone(sample)
        self.assertEqual(counts, Counter({"candidate systems": 1, "drawn as written by the hash": 1}))
        self.assertEqual(next_draw, random.Random(0).random())

    def test_a_moved_drawing_off_its_staff_falls_back_with_the_draws_given_back(self):
        def on_the_old_staff(label_part):
            written_again = part(*CROSSING)
            written_again.find(".//rest/..").set("id", "xsrest0")
            return b.Sample(drawn(written_again), "")
        sample, counts, next_draw = self.run_sample(part(*CROSSING), moved_name(True), on_the_old_staff)
        self.assertIsNone(sample)
        self.assertEqual(counts["LOUD moved rest off its staff, drawn as written"], 1)
        self.assertEqual(next_draw, random.Random(0).random())

    def test_a_moved_drawing_on_its_staff_is_taken(self):
        sample, counts, _ = self.run_sample(part(*CROSSING), moved_name(True), lambda p: b.Sample(drawn(p), "moved"))
        self.assertEqual(sample.lmx, "moved")
        self.assertEqual(counts, Counter({"candidate systems": 1, "drawn moved": 1, "rests moved": 1}))

    def test_a_dropped_moved_drawing_falls_back(self):
        sample, counts, next_draw = self.run_sample(part(*CROSSING), moved_name(True), lambda p: None)
        self.assertIsNone(sample)
        self.assertEqual(counts["LOUD moved drawing dropped, drawn as written"], 1)
        self.assertEqual(next_draw, random.Random(0).random())


def score_file(directory: Path, p: ET.Element) -> Path:
    """A one-part MusicXML score holding the part, four times over (the builder cuts systems of 2 to 6 bars)."""
    measure = p.find("measure")
    for number in range(2, 5):
        again = ET.fromstring(ET.tostring(measure))
        again.set("number", str(number))
        again.remove(again.find("attributes"))
        p.append(again)
    score = ET.fromstring('<score-partwise version="3.1"><part-list><score-part id="P1"><part-name>Piano</part-name>'
                          '</score-part></part-list></score-partwise>')
    score.append(p)
    path = directory / "score.musicxml"
    path.write_text(ET.tostring(score, encoding="unicode"))
    return path


class CrossStaffRestSetTest(unittest.TestCase):
    def test_only_systems_that_move_a_rest_are_taken(self):
        self.assertTrue(set_builder.moves_a_rest(part(*CROSSING)))
        self.assertFalse(set_builder.moves_a_rest(part(note("C", 5, 1), rest(1), note("E", 5, 1), note("G", 5, 1))))

    def build(self, directory: Path, renders: int) -> tuple[Counter, list[str]]:
        outcome = Counter()
        target = directory / "out"
        target.mkdir()
        set_builder.draw_systems(7, str(score_file(directory, part(*CROSSING))), 8, renders, b.Style(), target,
                                 outcome)
        return outcome, [p.read_text() for p in sorted(target.glob("*.lmx"))]

    def test_renders_are_moved_or_written_and_every_one_is_counted(self):
        with tempfile.TemporaryDirectory() as d:
            outcome, labels = self.build(Path(d), renders=6)
        self.assertEqual(outcome["systems taken"] * 6, outcome["candidate systems"])
        self.assertEqual(outcome["crops"], len(labels))
        accounted = (outcome["drawn moved"] + outcome["drawn as written by the hash"]
                     + sum(v for key, v in outcome.items() if key.startswith("LOUD moved")))
        self.assertEqual(accounted, outcome["candidate systems"])
        self.assertGreater(outcome["drawn moved"], 0)
        self.assertGreater(outcome["drawn as written by the hash"], 0)

    def test_two_builds_are_identical(self):
        with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
            self.assertEqual(self.build(Path(d1), 2), self.build(Path(d2), 2))


if __name__ == "__main__":
    unittest.main()
