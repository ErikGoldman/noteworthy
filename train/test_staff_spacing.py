"""Tests for build_seq_dataset's staff gaps. Run from train/: python -m unittest test_staff_spacing"""
from __future__ import annotations

import random
import unittest

import build_seq_dataset as B


class StaffSpacingTest(unittest.TestCase):
    def test_wide_gaps_cover_their_range(self):
        drawn = {B.staff_spacing(random.Random(seed), wide=True) for seed in range(500)}
        self.assertEqual(drawn, set(range(B.WIDE_STAFF_SPACING[0], B.WIDE_STAFF_SPACING[1] + 1)))

    def test_plain_gaps_are_the_usual_draw(self):
        drawn = {B.staff_spacing(random.Random(seed), wide=False) for seed in range(500)}
        self.assertEqual(drawn, set(range(B.STAFF_SPACING[0], B.STAFF_SPACING[1] + 1)))

    def test_a_wide_build_differs_from_a_plain_one_in_the_gap_alone(self):
        plain, wide = random.Random(7), random.Random(7)
        for _ in range(20):
            a, b = B.engraving_options(plain), B.engraving_options(wide, wide_staff_gaps=True)
            self.assertGreaterEqual(b.pop("spacingStaff"), a.pop("spacingStaff"))
            self.assertEqual(a, b)


if __name__ == "__main__":
    unittest.main()
