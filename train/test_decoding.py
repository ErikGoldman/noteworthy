"""Tests for seq.decoding. Run from train/: python -m unittest test_decoding"""
from __future__ import annotations

import unittest

from seq.decoding import Decoding, is_timing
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


if __name__ == "__main__":
    unittest.main()
