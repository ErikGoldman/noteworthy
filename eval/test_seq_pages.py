"""Tests for seq_pages' layout handling, the retry of missed bars and the counting page rule. Run from eval/:
python -m unittest test_seq_pages"""
from __future__ import annotations

import unittest
from fractions import Fraction
from unittest import mock

import seq_pages
from seq.decoding import Decoding
from seq.hidden_counting import CountingTally
from seq.lmx_tuplets import ALL_RULES, PageRule
from seq_pages import PageReadings, joined_musicxml, ruled_systems, with_missed_bars_reread, without_duplicate_staves

PIANO = [[100, 180], [400, 480]]


class DuplicateStaves(unittest.TestCase):
    def test_a_copy_in_a_system_of_its_own_goes(self):
        """Polish 097: the last system's top staff also found alone, a little lower."""
        systems = [{"page": 1, "staves": [[2785, 2867]]}, {"page": 1, "staves": [[2794, 2879], [3062, 3146]]}]
        self.assertEqual([s["staves"] for s in without_duplicate_staves(systems)], [[], [[2794, 2879], [3062, 3146]]])

    def test_two_copies_in_one_system_leave_one(self):
        """Polish 106: a song's voice staff found twice, the copies a system of their own."""
        systems = [{"page": 1, "staves": [[2789, 2873], [2800, 2887]]}]
        self.assertEqual(len(without_duplicate_staves(systems)[0]["staves"]), 1)

    def test_real_staves_untouched(self):
        systems = [{"page": 1, "staves": PIANO}, {"page": 1, "staves": [[700, 780], [1000, 1080]]},
                   {"page": 2, "staves": PIANO}]
        self.assertEqual(without_duplicate_staves(systems), systems)


LOWER = "backup whole F3 voice:5 whole staff:2"
FULL = f"measure C5 voice:1 whole staff:1 {LOWER}"
MISREAD = "measure " + " ".join(["C5 16th 3in2"] * 12) + " backup half F3 voice:5 whole staff:2"
RIGHT = "measure " + " ".join(["C5 eighth 3in2"] * 12) + f" {LOWER}"


class MissedBarsReadAgain(unittest.TestCase):
    """with_missed_bars_reread with the model's reading replaced by a script of second readings."""

    def reread(self, first: list[str], second: list[str]):
        calls = []

        def transcribe(model, vocab, crops, device, batch, bars, how):
            calls.append((crops, bars, how))
            return second[:len(crops)]
        with mock.patch.object(seq_pages, "transcribe", transcribe):
            out = with_missed_bars_reread(None, None, first, [f"crop{k}" for k in range(len(first))], "cpu", 8,
                                          Decoding(beam=4, check_weight=5.0))
        return out, calls

    def test_only_systems_with_a_missed_bar_are_read_again_from_their_crop_with_its_bar(self):
        out, calls = self.reread([f"{FULL} {FULL}", f"{FULL} {MISREAD}"], [f"{FULL} {RIGHT}"])
        self.assertEqual(calls, [(["crop1"], [Fraction(4)], Decoding(beam=4, check_weight=5.0))])
        self.assertEqual(out, PageReadings([f"{FULL} {FULL}", f"{FULL} {RIGHT}"], bars_missed=1, bars_taken=1))

    def test_a_second_reading_that_still_misses_is_counted_and_left(self):
        out, _ = self.reread([f"{FULL} {MISREAD}"], [f"{FULL} {MISREAD}"])
        self.assertEqual(out, PageReadings([f"{FULL} {MISREAD}"], bars_missed=1, bars_taken=0))

    def test_a_page_that_fills_is_not_read_again(self):
        out, calls = self.reread([f"{FULL} {RIGHT}"], [])
        self.assertEqual((out, calls[0][0]), (PageReadings([f"{FULL} {RIGHT}"]), []))


if __name__ == "__main__":
    unittest.main()


class CountingOnPages(unittest.TestCase):
    # Six plain eighths in 2/4, then a bar with no time signature: both fill only as two triplets.
    SYSTEMS = ["measure time beats:2 beat-type:4 clef:G2 staff:1 " + " ".join(["C4 eighth"] * 6),
               "measure clef:G2 staff:1 " + " ".join(["D4 eighth"] * 6)]

    def test_on_by_default_with_the_bar_carried_and_counted(self):
        tally = CountingTally()
        ruled = ruled_systems(self.SYSTEMS, ALL_RULES, None, None, tally)
        self.assertEqual([r.split().count("3in2") for r in ruled], [6, 6])
        self.assertEqual(tally["filled"], 2)
        self.assertIn("<time-modification>", joined_musicxml(self.SYSTEMS))

    def test_off_leaves_the_reading(self):
        tally = CountingTally()
        self.assertEqual(ruled_systems(self.SYSTEMS, ALL_RULES - {PageRule.COUNTED_TUPLETS}, None, None, tally),
                         self.SYSTEMS)
        self.assertEqual(sum(tally.values()), 0)
        self.assertNotIn("<time-modification>", joined_musicxml(self.SYSTEMS, ALL_RULES - {PageRule.COUNTED_TUPLETS}))
