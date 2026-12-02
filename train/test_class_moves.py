"""Tests for the learned crop's class-move augmentation. Run from train/: python -m unittest test_class_moves"""
import tempfile
import unittest
from pathlib import Path

import numpy as np

import class_moves as M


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


class HookTests(unittest.TestCase):
    def test_hook_moves_pages_with_a_mask_and_leaves_others(self):
        page, owner, bands, ink = page_with_fingering()
        with tempfile.TemporaryDirectory() as d:
            np.savez_compressed(Path(d) / "a.npz", ink=np.packbits(ink), shape=np.array(ink.shape))
            hook = M.ClassMove((Path(d),), 1.0, 4.0)
            self.assertTrue(hook.has_class(Path("pages/a.npz")))
            self.assertFalse(hook.has_class(Path("pages/b.npz")))
            moved = hook(np.random.default_rng(0), Path("pages/a.npz"), page, owner, bands, 1)
            self.assertNotEqual(moved[2], bands)
            same = hook(np.random.default_rng(0), Path("pages/b.npz"), page, owner, bands, 1)
            self.assertIs(same[0], page)


if __name__ == "__main__":
    unittest.main()
