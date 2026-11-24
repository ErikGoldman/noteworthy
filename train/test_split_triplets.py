"""Tests for seq.split_triplets. Run from train/: python -m unittest test_split_triplets"""
from __future__ import annotations

import random
import unittest
import xml.etree.ElementTree as ET

from seq.split_triplets import split_triplets


def note(step: str, octave: int, staff: int = 1, kind: str = "eighth", ratio: tuple[int, int] = (3, 2),
         tuplet: str | None = None, rest: bool = False, chord: bool = False, voice: int = 1) -> str:
    sound = "<rest/>" if rest else f"<pitch><step>{step}</step><octave>{octave}</octave></pitch>"
    notations = f'<notations><tuplet type="{tuplet}"/></notations>' if tuplet else ""
    return (f"<note>{'<chord/>' if chord else ''}{sound}<duration>2</duration><voice>{voice}</voice><type>{kind}</type>"
            f"<time-modification><actual-notes>{ratio[0]}</actual-notes><normal-notes>{ratio[1]}</normal-notes></time-modification>"
            f"<stem>up</stem><staff>{staff}</staff>{notations}</note>")


def triplet(*pitches: tuple[str, int], **kw) -> str:
    marks = ("start", None, "stop")
    return "".join(note(s, o, tuplet=m, **kw) for (s, o), m in zip(pitches, marks))


def clef(number: int, sign: str) -> str:
    return f'<clef number="{number}"><sign>{sign}</sign><line>{2 if sign == "G" else 4}</line></clef>'


def part(body: str, staves: int = 2, upper: str = "G", lower: str = "F") -> ET.Element:
    clefs = clef(1, upper) + (clef(2, lower) if staves == 2 else "")
    return ET.fromstring(f'<part><measure number="1"><attributes><divisions>2</divisions><staves>{staves}</staves>'
                         f'{clefs}</attributes>{body}</measure></part>')


LOW_FIGURE = triplet(("C", 4), ("E", 4), ("G", 4))  # its first and lowest note can stand on the bass staff


def staves(p: ET.Element) -> list[str]:
    return [n.findtext("staff") for n in p.iter("note")]


class SplitTriplets(unittest.TestCase):
    def split(self, p: ET.Element, seed: int) -> int:
        return split_triplets(p, random.Random(seed))

    def test_a_low_note_of_an_upper_staff_triplet_moves_to_the_lower_staff(self):
        p = part(LOW_FIGURE)
        moved = next(s for s in range(50) if self.split(part(LOW_FIGURE), s) == 1)
        self.assertEqual(self.split(p, moved), 1)
        self.assertEqual(staves(p)[0], "2")  # every pattern moves C4: first, outer or lowest
        self.assertIn("1", staves(p))

    def test_a_moved_note_loses_its_stem_direction(self):
        p = part(LOW_FIGURE)
        seed = next(s for s in range(50) if self.split(part(LOW_FIGURE), s) == 1)
        self.split(p, seed)
        for n in p.iter("note"):
            self.assertEqual(n.find("stem") is None, n.findtext("staff") == "2")

    def test_a_high_note_never_moves_down(self):
        high = triplet(("C", 5), ("E", 5), ("G", 5))
        for seed in range(30):
            p = part(high)
            self.assertEqual(self.split(p, seed), 0)
            self.assertEqual(staves(p), ["1", "1", "1"])

    def test_a_bass_triplet_sends_a_high_note_up(self):
        # only "low" can move here (its highest note, A3); "first" and "outer" would move C3 up, too low for it
        bass = triplet(("C", 3), ("E", 3), ("A", 3), staff=2)
        splits = 0
        for seed in range(30):
            p = part(bass)
            if self.split(p, seed):
                splits += 1
                self.assertEqual(staves(p), ["2", "2", "1"])
        self.assertGreater(splits, 0)

    def test_groups_with_rests_chords_or_other_ratios_or_lengths_stay(self):
        cases = [
            note("C", 4, tuplet="start") + note("C", 4, rest=True) + note("G", 4, tuplet="stop"),
            note("C", 4, tuplet="start") + note("E", 4, chord=True) + note("E", 4) + note("G", 4, tuplet="stop"),
            "".join(note(s, 4, ratio=(5, 4), tuplet=m) for s, m in (("C", "start"), ("D", None), ("E", "stop"))),
            triplet(("C", 4), ("E", 4), ("G", 4), kind="quarter"),
        ]
        for body in cases:
            for seed in range(20):
                p = part(body)
                self.assertEqual(self.split(p, seed), 0)
                self.assertEqual(set(staves(p)), {"1"})

    def test_a_treble_clef_lower_staff_takes_a_high_note_the_bass_clef_would_not(self):
        high = triplet(("C", 5), ("E", 5), ("G", 5))  # C5 stands on a treble staff; on a bass staff 4 ledger lines up
        self.assertTrue(any(self.split(part(high, lower="G"), s) for s in range(30)))
        self.assertFalse(any(self.split(part(high, lower="F"), s) for s in range(30)))

    def test_a_bass_clef_upper_staff_takes_a_low_note_the_treble_clef_would_not(self):
        bass = triplet(("C", 2), ("G", 2), ("C", 3), staff=2)  # "low" sends C3 up: in bass clef on the staff,
        self.assertTrue(any(self.split(part(bass, upper="F"), s) for s in range(30)))  # in treble 5 ledger lines down
        self.assertFalse(any(self.split(part(bass, upper="G"), s) for s in range(30)))

    def test_a_note_ending_a_slur_does_not_move(self):
        slurred = LOW_FIGURE.replace('<notations><tuplet type="start"/></notations>',
                                     '<notations><tuplet type="start"/><slur type="stop" number="1"/></notations>')
        for seed in range(30):
            p = part(slurred)
            self.split(p, seed)
            self.assertEqual(staves(p)[0], "1")  # C4 carries the slur: every pattern would move it, none may

    def test_a_one_staff_part_is_left_alone(self):
        for seed in range(20):
            self.assertEqual(self.split(part(LOW_FIGURE, staves=1), seed), 0)

    def test_the_same_seed_splits_the_same_way(self):
        body = LOW_FIGURE * 4
        a, b = part(body), part(body)
        self.assertEqual(self.split(a, 7), self.split(b, 7))
        self.assertEqual(staves(a), staves(b))


if __name__ == "__main__":
    unittest.main()
