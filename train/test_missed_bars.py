"""Tests for seq.missed_bars. Run from train/: python -m unittest test_missed_bars"""
from __future__ import annotations

import unittest
from fractions import Fraction

from seq.missed_bars import bar_to_check, fills, missed_bars, with_filled_bars
from seq.lmx_tuplets import measures_of

FOUR = Fraction(4)
# BNE p022 bar 11's shape: triplet eighths read as triplet 16ths, so voice 1 holds 2 quarters of 4
SIXTEENTHS = " ".join(["C5 16th 3in2"] * 12)
EIGHTHS = " ".join(["C5 eighth 3in2"] * 12)
LOWER = "backup whole F3 voice:5 whole staff:2"
FULL = f"measure C5 voice:1 whole staff:1 {LOWER}"
MISREAD = f"measure {SIXTEENTHS} backup half F3 voice:5 whole staff:2"
RIGHT = f"measure {EIGHTHS} {LOWER}"
TIME = "beats:4 beat-type:4"


class Fills(unittest.TestCase):
    def voices(self, lmx: str):
        return measures_of(lmx.split())[0]

    def test_every_voice_adding_up_fills(self):
        self.assertTrue(fills(self.voices(RIGHT), FOUR))

    def test_a_short_voice_does_not(self):
        self.assertFalse(fills(self.voices(MISREAD), FOUR))

    def test_no_bar_in_force_never_fills(self):
        self.assertFalse(fills(self.voices(RIGHT), None))

    def test_a_whole_bar_rest_is_left_aside(self):
        self.assertTrue(fills(self.voices(f"measure rest rest:measure backup whole F3 voice:5 whole staff:2"), FOUR))


class Missed(unittest.TestCase):
    def test_the_short_bar_is_missed(self):
        self.assertEqual(missed_bars(f"{FULL} {MISREAD} {FULL}", FOUR), [1])

    def test_with_no_meter_written_the_measures_suggest_one(self):
        # no time signature and none carried: the bar is the one the measures' voices agree on
        self.assertEqual(missed_bars(f"{FULL} {MISREAD} {FULL}", None), [1])

    def test_a_reading_that_fills_misses_nothing(self):
        self.assertEqual(missed_bars(f"{FULL} {RIGHT}", FOUR), [])

    def test_the_check_holds_the_bar_in_force_or_suggested(self):
        lmx = f"{FULL} {MISREAD} {FULL}"
        self.assertEqual(bar_to_check(lmx, None, [1]), FOUR)
        self.assertEqual(bar_to_check(f"measure {TIME} " + lmx.removeprefix("measure "), Fraction(3), [1]), FOUR)


class Taken(unittest.TestCase):
    def test_a_second_reading_that_fills_the_bar_replaces_it(self):
        out, taken = with_filled_bars(f"{FULL} {MISREAD} {FULL}", f"{FULL} {RIGHT} {FULL}", FOUR, [1])
        self.assertEqual(out, f"{FULL} {RIGHT} {FULL}")
        self.assertEqual(taken, [1])

    def test_only_missed_bars_are_taken(self):
        # the second reading changed bar 0 too; it is not taken, only the missed bar 1
        changed = f"measure C5 voice:1 half staff:1 C5 half {LOWER}"
        out, taken = with_filled_bars(f"{FULL} {MISREAD}", f"{changed} {RIGHT}", FOUR, [1])
        self.assertEqual(out, f"{FULL} {RIGHT}")
        self.assertEqual(taken, [1])

    def test_a_second_reading_that_still_misses_is_left(self):
        first = f"{FULL} {MISREAD}"
        self.assertEqual(with_filled_bars(first, f"{FULL} {MISREAD}", FOUR, [1]), (first, []))

    def test_another_number_of_bars_gives_none(self):
        first = f"{FULL} {MISREAD}"
        self.assertEqual(with_filled_bars(first, f"{FULL} {RIGHT} {FULL}", FOUR, [1]), (first, []))


if __name__ == "__main__":
    unittest.main()
