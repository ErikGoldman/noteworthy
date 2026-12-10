"""Tests for seq.cross_staff_chords and build_cross_staff_chord_crops. Run from train/:
python -m unittest test_cross_staff_chords"""
from __future__ import annotations

import random
import unittest
import xml.etree.ElementTree as ET
from collections import Counter

import verovio

import build_cross_staff_chord_crops as set_builder
import build_seq_dataset as b
from seq import cross_staff_chords as xc

BEAMS = ("begin", "continue", "end")


def pitch(name: str) -> str:
    return f"<pitch><step>{name[0]}</step><octave>{name[1]}</octave></pitch>"


def note(name: str, staff: int, voice: int, duration: int = 1, kind: str = "eighth", *, chord: bool = False,
         beam: str | None = None, stem: str | None = None) -> str:
    return (f"<note>{'<chord/>' if chord else ''}{pitch(name)}<duration>{duration}</duration><voice>{voice}</voice>"
            f"<type>{kind}</type>{f'<stem>{stem}</stem>' if stem else ''}<staff>{staff}</staff>"
            f"{f'<beam number=\"1\">{beam}</beam>' if beam else ''}</note>")


def rest(staff: int, voice: int, duration: int) -> str:
    kind = {2: "quarter", 4: "half"}[duration]
    return (f"<note><rest/><duration>{duration}</duration><voice>{voice}</voice><type>{kind}</type>"
            f"<staff>{staff}</staff></note>")


def lower_chords(*chords: tuple[str, ...], beamed: bool = True) -> str:
    """Voice 5's 8th chords on staff 2, beamed as one group; each tuple low to high."""
    out = []
    for k, heads in enumerate(chords):
        beam = (BEAMS[0] if k == 0 else BEAMS[2] if k == len(chords) - 1 else BEAMS[1]) if beamed else None
        out += [note(h, 2, 5, chord=j > 0, beam=beam if j == 0 else None, stem="up" if j == 0 else None)
                for j, h in enumerate(heads)]
    return "".join(out)


def part(upper: str, lower: str, clef_2: tuple[str, str] = ("F", "4")) -> ET.Element:
    """One 2/4 bar (divisions 2): upper on staff 1, then lower."""
    return ET.fromstring(
        '<part id="P1"><measure number="1"><attributes><divisions>2</divisions><key><fifths>0</fifths></key>'
        '<time><beats>2</beats><beat-type>4</beat-type></time><staves>2</staves>'
        '<clef number="1"><sign>G</sign><line>2</line></clef>'
        f'<clef number="2"><sign>{clef_2[0]}</sign><line>{clef_2[1]}</line></clef></attributes>'
        f'{upper}<backup><duration>4</duration></backup>{lower}</measure></part>')


HIGH_UPPER = note("C6", 1, 1, 4, "half", stem="down")
# Polish 062 b12's shape: two beamed chords, a bass head and a treble-range head each.
SHAPE = lower_chords(("F3", "E4"), ("G3", "F4"), ("A3", "G4"), ("F3", "E4"))


def moved_pitches(p: ET.Element) -> list[str]:
    return [h.pitch[0] + str(h.pitch[1]) for g in xc.candidates(p) for h in g.moved]


class CandidatesTest(unittest.TestCase):
    def test_a_beamed_chords_heads_from_middle_c_up_move(self):
        self.assertEqual(moved_pitches(part(HIGH_UPPER, SHAPE)), ["E4", "F4", "G4", "E4"])

    def test_heads_below_middle_c_stay(self):
        self.assertEqual(moved_pitches(part(HIGH_UPPER, lower_chords(("F3", "B3"), ("G3", "C4")))), ["C4"])

    def test_a_chord_wholly_from_middle_c_up_keeps_its_heads(self):
        self.assertEqual(moved_pitches(part(HIGH_UPPER, lower_chords(("C4", "E4"), ("D4", "F4")))), [])

    def test_the_chords_first_note_never_moves(self):
        high_first = note("E4", 2, 5, beam="begin", stem="up") + note("F3", 2, 5, chord=True) \
            + note("G3", 2, 5, beam="end", stem="up") + note("B2", 2, 5, chord=True)
        self.assertEqual(moved_pitches(part(HIGH_UPPER, high_first + rest(2, 5, 2))), [])

    def test_unbeamed_chords_are_not_candidates(self):
        self.assertEqual(moved_pitches(part(HIGH_UPPER, lower_chords(("F3", "E4"), ("G3", "F4"), beamed=False))), [])

    def test_an_upper_note_within_a_fifth_blocks_the_chord_it_sounds_with(self):
        upper = note("A4", 1, 1, 2, "quarter") + note("C6", 1, 1, 2, "quarter")
        self.assertEqual(moved_pitches(part(upper, SHAPE)), ["G4", "E4"])

    def test_a_chords_high_heads_move_all_together_or_not_at_all(self):
        three = lower_chords(("F3", "C4", "A4"), ("G3", "D4", "B4"))
        self.assertEqual(moved_pitches(part(HIGH_UPPER, three)), ["C4", "A4", "D4", "B4"])
        upper = note("D5", 1, 1, 4, "half")  # within a fifth of A4 and B4 only
        self.assertEqual(moved_pitches(part(upper, three)), [])

    def test_a_high_first_note_keeps_every_head_below(self):
        high_first = note("E4", 2, 5, beam="begin", stem="up") + note("F3", 2, 5, chord=True) \
            + note("C4", 2, 5, chord=True) + note("G3", 2, 5, beam="end", stem="up") + note("B2", 2, 5, chord=True)
        self.assertEqual(moved_pitches(part(HIGH_UPPER, high_first + rest(2, 5, 2))), [])

    def test_a_second_voice_on_either_staff_blocks_the_measure(self):
        second_lower = SHAPE + "<backup><duration>4</duration></backup>" + note("C2", 2, 6, 4, "half")
        self.assertEqual(moved_pitches(part(HIGH_UPPER, second_lower)), [])
        second_upper = HIGH_UPPER + "<backup><duration>4</duration></backup>" + rest(1, 2, 4)
        self.assertEqual(moved_pitches(part(second_upper, SHAPE)), [])

    def test_only_under_a_treble_and_bass_clef(self):
        self.assertEqual(moved_pitches(part(HIGH_UPPER, SHAPE, clef_2=("G", "2"))), [])

    def test_a_clef_change_inside_the_measure_blocks_it(self):
        p = part(HIGH_UPPER, SHAPE)
        change = ET.fromstring('<attributes><clef number="2"><sign>G</sign><line>2</line></clef></attributes>')
        p.find("measure").append(change)
        self.assertEqual(moved_pitches(p), [])

    def test_the_voices_rests_are_noted(self):
        resting = lower_chords(("F3", "E4"), ("G3", "F4")) + rest(2, 5, 2)
        self.assertEqual([g.voice_has_rests for g in xc.candidates(part(HIGH_UPPER, resting))], [True])
        self.assertEqual([g.voice_has_rests for g in xc.candidates(part(HIGH_UPPER, SHAPE))], [False])


class MovedTest(unittest.TestCase):
    def test_the_copy_moves_ids_and_turns_stems_the_original_is_untouched(self):
        written = part(HIGH_UPPER, SHAPE)
        moved, ids, groups = xc.with_heads_moved(written)
        self.assertEqual(ids, [f"xschord{k}" for k in range(4)])
        self.assertEqual([n.findtext("staff") for n in moved.iter("note") if n.get("id")], ["1"] * 4)
        lower_stems = [n.findtext("stem") for n in moved.iter("note")
                       if n.findtext("voice") == "5" and n.find("chord") is None]
        self.assertEqual(lower_stems, ["down"] * 4)
        self.assertEqual([n.findtext("stem") for n in moved.iter("note") if n.findtext("voice") == "1"], ["up"])
        self.assertEqual([n.findtext("staff") for n in written.iter("note")].count("1"), 1)
        self.assertEqual(len(groups), 1)

    def test_the_label_writes_the_moved_heads_on_the_upper_staff(self):
        lmx = b.linearize(xc.with_heads_moved(part(HIGH_UPPER, SHAPE))[0]).split()
        first = lmx.index("F3")
        expected = ["F3", "voice:5", "eighth", "stem:down", "staff:2", "beam:begin", "chord", "E4", "eighth", "staff:1"]
        self.assertEqual(lmx[first:first + len(expected)], expected)


def drawn(p: ET.Element):
    score = b.part_to_score(p).getroot()
    return b.drawn_system(verovio.toolkit(), ET.tostring(score, encoding="unicode", xml_declaration=True),
                          random.Random(0))


class DrawnTest(unittest.TestCase):
    def test_moved_heads_are_found_by_the_upper_staff(self):
        moved, ids, _ = xc.with_heads_moved(part(HIGH_UPPER, SHAPE))
        system = drawn(moved)
        self.assertTrue(xc.all_heads_above(system.svg, system.origin[0], system.staves, ids, b.rasterized))

    def test_heads_left_on_the_lower_staff_are_caught(self):
        moved, ids, _ = xc.with_heads_moved(part(HIGH_UPPER, SHAPE))
        for n in moved.iter("note"):
            if n.get("id"):
                n.find("staff").text = "2"
        system = drawn(moved)
        self.assertFalse(xc.all_heads_above(system.svg, system.origin[0], system.staves, ids, b.rasterized))


class TakenSystemsTest(unittest.TestCase):
    def test_systems_whose_voice_rests_come_first_then_in_print_order(self):
        class System:
            def __init__(self, p):
                self.part = p
        plain = part(HIGH_UPPER, SHAPE)
        resting = part(HIGH_UPPER, lower_chords(("F3", "E4"), ("G3", "F4")) + rest(2, 5, 2))
        none = part(HIGH_UPPER, lower_chords(("F3", "E4"), ("G3", "F4"), beamed=False) + rest(2, 5, 2))
        systems = [System(plain), System(none), System(resting), System(plain)]
        self.assertEqual(set_builder.taken_systems(systems, 2, Counter()), [2, 0])


if __name__ == "__main__":
    unittest.main()
