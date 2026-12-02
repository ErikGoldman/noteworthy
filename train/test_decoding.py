"""Tests for seq.decoding. Run from train/: python -m unittest test_decoding"""
from __future__ import annotations

import unittest

import argparse

from seq import decoding
from seq.decoding import RETRY_WEIGHT, Decoding, is_timing
from seq.vocab import EOS


class TimingTokens(unittest.TestCase):
    def test_timing(self):
        for token in ("eighth", "16th", "dot", "3in2", "22in16", "tuplet:hidden", "rest", "rest:measure",
                      "print-object:no", "backup", "backup:bar", "forward", "voice:2", "measure"):
            self.assertTrue(is_timing(token), token)

    def test_not_timing(self):
        for token in ("C4", "sharp", "chord", "slur:start", "tied:stop", "staccato", "beam:begin", "stem:up",
                      "staff:2", "clef:G2", "grace", "voices:2"):
            self.assertFalse(is_timing(token), token)


class Options(unittest.TestCase):
    def test_greedy_takes_no_checks_or_branches(self):
        with self.assertRaises(ValueError):
            Decoding(beam=1, branch="timing")
        with self.assertRaises(ValueError):
            Decoding(beam=1, check_weight=5.0)

    def test_unknown_branch(self):
        with self.assertRaises(ValueError):
            Decoding(beam=4, branch="pitch")

    def test_mask(self):
        tokens = ["<pad>", "<bos>", "<eos>", "<unk>", "C4", "eighth", "slur:start", "measure"]
        self.assertIsNone(Decoding(beam=4).branch_on(tokens))
        self.assertEqual(Decoding(beam=4, branch="timing").branch_on(tokens).tolist(),
                         [i == EOS or t in ("eighth", "measure") for i, t in enumerate(tokens)])


class Retry(unittest.TestCase):
    def parsed(self, *argv: str) -> Decoding:
        ap = argparse.ArgumentParser()
        decoding.add_arguments(ap)
        return decoding.from_arguments(ap.parse_args(list(argv)))

    def test_a_beam_retries_missed_bars_by_default(self):
        self.assertEqual(self.parsed("--beam", "4").retry_weight, RETRY_WEIGHT)

    def test_greedy_does_not(self):
        self.assertIsNone(self.parsed().retry())

    def test_it_can_be_turned_off(self):
        self.assertIsNone(self.parsed("--beam", "4", "--retry-weight", "0").retry())

    def test_the_second_reading_keeps_the_beam_with_the_checks_at_the_retry_weight(self):
        self.assertEqual(Decoding(beam=4, branch="timing", retry_weight=5.0).retry(),
                         Decoding(beam=4, check_weight=5.0, branch="timing"))

    def test_greedy_takes_no_retry(self):
        with self.assertRaises(ValueError):
            Decoding(beam=1, retry_weight=5.0)


if __name__ == "__main__":
    unittest.main()
