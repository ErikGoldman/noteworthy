"""Tests for the learned crop's class-pull augmentation. Run from train/: python -m unittest test_class_pull"""
import tempfile
import unittest
from pathlib import Path

import numpy as np

import class_pull as P

IL = 8.0


def ped_under_system_1():
    """A 200-row page: system 1 staff rows 10-49 with its Ped. row at 70-74, system 2 staff rows 150-189."""
    owner = np.zeros((200, 30), np.uint8)
    owner[10:50] = 1
    owner[70:75, 3:9] = 1
    owner[150:190] = 2
    ped = np.zeros(owner.shape, bool)
    ped[70:75, 3:9] = True
    page = np.where(owner > 0, 0, 255).astype(np.uint8)
    return page, owner, [(10, 49), (150, 189)], ped


class PullTests(unittest.TestCase):
    def test_ped_lands_1_to_4_interlines_over_the_lower_staff_with_every_owner_kept(self):
        page, owner, bands, ped = ped_under_system_1()
        for seed in range(30):
            for k in (0, 1):   # the same gap, whichever system is being trained on
                p, o, b = P.pulled(np.random.default_rng(seed), page, owner, bands, k, ped, 1.0, IL)
                self.assertEqual(o[o > 0].tolist(), owner[owner > 0].tolist())
                self.assertTrue(((p < 128) == (o > 0)).all())
                ped_bottom = np.nonzero((o == 1).any(axis=1))[0]
                ped_bottom = ped_bottom[ped_bottom < b[1][0]].max()
                self.assertGreaterEqual(b[1][0] - ped_bottom, P.NEAREST * IL - 1)
                self.assertLessEqual(b[1][0] - ped_bottom, P.FARTHEST * IL + 1)
                self.assertEqual(b[0], (10, 49))   # the owner's staff does not move

    def test_rows_between_the_ped_and_its_own_staff_stay(self):
        page, owner, bands, ped = ped_under_system_1()
        _, o, _ = P.pulled(np.random.default_rng(0), page, owner, bands, 0, ped, 1.0, IL)
        self.assertTrue((o[70:75, 3:9] == 1).all())

    def test_unchanged_without_the_class_or_at_chance_zero(self):
        page, owner, bands, ped = ped_under_system_1()
        self.assertIs(P.pulled(np.random.default_rng(0), page, owner, bands, 0, ped, 0.0, IL)[0], page)
        self.assertIs(P.pulled(np.random.default_rng(0), page, owner, bands, 0, np.zeros_like(ped), 1.0, IL)[0], page)

    def test_class_ink_of_two_systems_in_one_gap_is_left_alone(self):
        page, owner, bands, ped = ped_under_system_1()
        owner[120:123, 3:9] = 2
        ped[120:123, 3:9] = True
        page = np.where(owner > 0, 0, 255).astype(np.uint8)
        self.assertIsNone(P.class_extent(ped, owner, (50, 149)))
        self.assertIs(P.pulled(np.random.default_rng(0), page, owner, bands, 0, ped, 1.0, IL)[0], page)

    def test_hook_skips_pages_without_a_mask(self):
        page, owner, bands, _ = ped_under_system_1()
        with tempfile.TemporaryDirectory() as d:
            hook = P.ClassPull(Path(d), 1.0, IL)
            self.assertIs(hook(np.random.default_rng(0), Path("000001.npz"), page, owner, bands, 0)[0], page)


if __name__ == "__main__":
    unittest.main()
