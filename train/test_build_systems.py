"""Tests for build_seq_dataset's systems: how many bars a system gets, which drawn systems are kept. Run from train/:
python -m unittest test_build_systems"""
from __future__ import annotations

import random
import unittest
import xml.etree.ElementTree as ET

import numpy as np

from build_seq_dataset import MEASURES_PER_SYSTEM, Systems, break_into_systems


def bars_per_system(measures: int, bars: tuple[int, int], seed: int) -> list[int]:
    part = ET.Element("part")
    for _ in range(measures):
        ET.SubElement(part, "measure")
    break_into_systems(part, random.Random(seed), bars)
    starts = [k for k, m in enumerate(part) if m.find("print") is not None] + [measures]
    return [b - a for a, b in zip([0] + starts[:-1], starts)]


class SystemsTest(unittest.TestCase):
    def test_bars_per_system_in_range_but_the_last(self):
        for seed in range(20):
            for bars in (MEASURES_PER_SYSTEM, (7, 12)):
                lengths = bars_per_system(100, bars, seed)
                self.assertEqual(sum(lengths), 100)
                self.assertTrue(all(bars[0] <= n <= bars[1] for n in lengths[:-1]))

    def test_the_default_cut_draws_as_before(self):
        """The same random draws as before the option: every set built without it stays as it was."""
        rng = random.Random(3)
        expected = []
        k = 0
        while k < 100:
            expected.append(k)
            k += rng.randint(*MEASURES_PER_SYSTEM)
        lengths = bars_per_system(100, MEASURES_PER_SYSTEM, 3)
        self.assertEqual([sum(lengths[:i]) for i in range(len(lengths))], expected)

    def test_kept_out(self):
        image = np.zeros((100, 900), np.uint8)
        six_bars = " ".join(["measure C4 quarter"] * 6)
        self.assertIsNone(Systems().kept_out(image, six_bars))
        self.assertEqual(Systems(fewest_bars=7).kept_out(image, six_bars), "too few bars")
        self.assertEqual(Systems(widest=8).kept_out(image, six_bars), "too wide")
        self.assertIsNone(Systems(fewest_bars=6, widest=9).kept_out(image, six_bars))


if __name__ == "__main__":
    unittest.main()
