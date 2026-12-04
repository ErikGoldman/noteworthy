"""Tests for the learned crop's class-move augmentation. Run from train/: python -m unittest test_class_moves"""
import tempfile
import unittest
from pathlib import Path

import numpy as np

import class_moves as M

IL = 8.0


def page_with_fingering():
    """60 rows: system 1 staff rows 5-14 with fingering (class ink) at row 20; system 2 staff rows 45-54."""
    owner = np.zeros((60, 8), np.uint8)
    owner[5:15] = 1
    owner[20, 2] = 1
    owner[45:55] = 2
    page = np.where(owner > 0, 0, 255).astype(np.uint8)
    ink = np.zeros(owner.shape, bool)
    ink[20, 2] = True
    return page, owner, [(5, 14), (45, 54)], ink


def ped_under_system_1():
    """200 rows: system 1 staff rows 10-49 with its Ped. row (class ink) at 70-74, system 2 staff rows 150-189."""
    owner = np.zeros((200, 30), np.uint8)
    owner[10:50] = 1
    owner[70:75, 3:9] = 1
    owner[150:190] = 2
    ped = np.zeros(owner.shape, bool)
    ped[70:75, 3:9] = True
    page = np.where(owner > 0, 0, 255).astype(np.uint8)
    return page, owner, [(10, 49), (150, 189)], ped


def lowest_ink_above(o: np.ndarray, system: int, row: int) -> int:
    rows = np.nonzero((o == system).any(axis=1))[0]
    return int(rows[rows < row].max())


class MoveTests(unittest.TestCase):
    def test_no_class_ink_no_move(self):
        page, owner, bands, ink = page_with_fingering()
        self.assertIsNone(M.moved(np.random.default_rng(0), page, owner, bands, 0, np.zeros_like(ink), 4.0))

    def test_ink_comes_near_the_other_staff_and_keeps_its_owner(self):
        page, owner, bands, ink = page_with_fingering()
        for seed in range(40):
            p, o, b = M.moved(np.random.default_rng(seed), page, owner, bands, 1, ink, 4.0)
            row = int(np.nonzero(o[:, 2] == 1)[0].max())       # the fingering: system 1's lowest ink
            self.assertLessEqual(b[1][0] - row, 4.0 * M.NEAR[1] + 1)
            self.assertGreaterEqual(b[1][0] - row, 2)            # a blank row is always left
            self.assertEqual(o[o > 0].tolist(), owner[owner > 0].tolist())
            self.assertTrue(((p < 128) == (o > 0)).all())

    def test_paper_can_go_between_the_ink_and_its_own_staff(self):
        page, owner, bands, ink = page_with_fingering()
        gaps = []
        for seed in range(40):
            _, o, b = M.moved(np.random.default_rng(seed), page, owner, bands, 0, ink, 4.0)
            gaps.append(int(np.nonzero(o[:, 2] == 1)[0].max()) - b[0][1])
        self.assertGreater(max(gaps), 20 - 14 + 8)   # further from its staff than Verovio put it

    def test_corner_moves_land_near_the_other_staff_and_far_from_their_own(self):
        page, owner, bands, ped = ped_under_system_1()
        for seed in range(30):
            p, o, b = M.moved(np.random.default_rng(seed), page, owner, bands, 1, ped, IL, corner=1.0)
            ped_top = int(np.nonzero(o[:, 5] == 1)[0][np.nonzero(o[:, 5] == 1)[0] > b[0][1]].min())
            ped_bottom = lowest_ink_above(o, 1, b[1][0])
            self.assertGreaterEqual(b[1][0] - ped_bottom, M.CORNER_NEAR[0] * IL - 1)
            self.assertLessEqual(b[1][0] - ped_bottom, M.CORNER_NEAR[1] * IL + 1)
            self.assertGreaterEqual(ped_top - b[0][1], M.CORNER_OWN[0] * IL - 1)
            self.assertLessEqual(ped_top - b[0][1], M.CORNER_OWN[1] * IL + 1)
            self.assertEqual(o[o > 0].tolist(), owner[owner > 0].tolist())
            self.assertTrue(((p < 128) == (o > 0)).all())

    def test_corner_zero_draws_the_same_moves_as_before_it_existed(self):
        page, owner, bands, ped = ped_under_system_1()
        for seed in range(10):
            a = M.moved(np.random.default_rng(seed), page, owner, bands, 0, ped, IL)
            b = M.moved(np.random.default_rng(seed), page, owner, bands, 0, ped, IL, corner=0.0)
            self.assertTrue(np.array_equal(a[1], b[1]))


class PedTests(unittest.TestCase):
    """The Ped. row hanging under the upper system, the case the merged class_pull.py covered (cause 3.6)."""

    def test_ped_comes_near_the_lower_staff_whichever_system_is_trained_on(self):
        page, owner, bands, ped = ped_under_system_1()
        for seed in range(30):
            for k in (0, 1):
                p, o, b = M.moved(np.random.default_rng(seed), page, owner, bands, k, ped, IL)
                self.assertEqual(o[o > 0].tolist(), owner[owner > 0].tolist())
                self.assertTrue(((p < 128) == (o > 0)).all())
                gap = b[1][0] - lowest_ink_above(o, 1, b[1][0])
                self.assertGreaterEqual(gap, M.NEAR[0] * IL - 1)
                self.assertLessEqual(gap, M.NEAR[1] * IL + 1)

    def test_class_ink_of_the_lower_system_moves_up(self):
        page, owner, bands, _ = ped_under_system_1()
        owner[120:123, 3:9] = 2
        page = np.where(owner > 0, 0, 255).astype(np.uint8)
        ped = np.zeros(owner.shape, bool)
        ped[120:123, 3:9] = True
        for seed in range(20):
            _, o, b = M.moved(np.random.default_rng(seed), page, owner, bands, 0, ped, IL)
            rows = np.nonzero((o[:, 3:9] == 2).any(axis=1))[0]
            top = int(rows[rows > b[0][1]].min())
            self.assertLessEqual(top - b[0][1], M.NEAR[1] * IL + 1)


class HookTests(unittest.TestCase):
    def test_hook_moves_pages_with_a_mask_and_leaves_others(self):
        page, owner, bands, ink = page_with_fingering()
        with tempfile.TemporaryDirectory() as d:
            np.savez_compressed(Path(d) / "a.npz", ink=np.packbits(ink), shape=np.array(ink.shape))
            hook = M.ClassMove(Path(d), 1.0, 4.0)
            self.assertTrue(hook.has_class(Path("pages/a.npz")))
            self.assertFalse(hook.has_class(Path("pages/b.npz")))
            moved = hook(np.random.default_rng(0), Path("pages/a.npz"), page, owner, bands, 1)
            self.assertNotEqual(moved[2], bands)
            same = hook(np.random.default_rng(0), Path("pages/b.npz"), page, owner, bands, 1)
            self.assertIs(same[0], page)


if __name__ == "__main__":
    unittest.main()
