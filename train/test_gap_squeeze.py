"""Tests for the learned crop's gap-squeeze augmentation. Run from train/: python -m unittest test_gap_squeeze"""
import unittest

import numpy as np

import gap_squeeze as G


def two_systems():
    """A 60-row page: system 1 staff rows 5-14 with a mark at row 20, system 2 staff rows 45-54 with a mark at 38."""
    owner = np.zeros((60, 8), np.uint8)
    owner[5:15] = 1
    owner[20, 2] = 1
    owner[45:55] = 2
    owner[38, 5] = 2
    page = np.where(owner > 0, 0, 255).astype(np.uint8)
    return page, owner, [(5, 14), (45, 54)]


class GapTests(unittest.TestCase):
    def test_gaps_are_between_the_bands_of_the_nearest_neighbours(self):
        bands = [(5, 14), (45, 54), (80, 90)]
        self.assertEqual(G.neighbour_gaps(bands, 1), [(15, 44), (55, 79)])
        self.assertEqual(G.neighbour_gaps(bands, 0), [(15, 44)])

    def test_blank_runs(self):
        blank = np.array([1, 1, 0, 1, 0, 0, 1, 1], bool)
        self.assertEqual(G.blank_runs(blank, 0, 7), [(0, 1), (3, 3), (6, 7)])


class SqueezeTests(unittest.TestCase):
    def test_never_squeezed_at_chance_zero(self):
        page, owner, bands = two_systems()
        out = G.squeezed(np.random.default_rng(0), page, owner, bands, 0, 0.0)
        self.assertIs(out[0], page)

    def test_only_blank_rows_go_and_every_ink_pixel_keeps_its_owner(self):
        page, owner, bands = two_systems()
        for seed in range(50):
            p, o, b = G.squeezed(np.random.default_rng(seed), page, owner, bands, 0, 1.0)
            self.assertLess(p.shape[0], page.shape[0])
            self.assertEqual(o[o > 0].tolist(), owner[owner > 0].tolist())   # ink rows all kept, in order
            self.assertTrue(((p < 128) == (o > 0)).all())
            for (t, bottom), k in zip(b, (1, 2)):
                self.assertTrue((o[t:bottom + 1] == k).all(axis=1)[[0, -1]].all())   # bands still on their staff rows

    def test_each_blank_run_keeps_a_row_so_marks_never_touch(self):
        page, owner, bands = two_systems()
        for seed in range(50):
            _, o, _ = G.squeezed(np.random.default_rng(seed), page, owner, bands, 0, 1.0)
            ink_rows = np.nonzero((o > 0).any(axis=1))[0]
            owners = [set(o[r][o[r] > 0].tolist()) for r in ink_rows]
            for (r0, a), (r1, b) in zip(zip(ink_rows, owners), zip(ink_rows[1:], owners[1:])):
                if a != b:
                    self.assertGreater(r1 - r0, 1)

    def test_a_mark_can_reach_the_neighbours_staff(self):
        page, owner, bands = two_systems()

        def distance_to_system_2(seed):
            _, o, b = G.squeezed(np.random.default_rng(seed), page, owner, bands, 0, 1.0)
            return b[1][0] - np.nonzero((o == 1).any(axis=1))[0].max()
        # system 1's mark at row 20 starts 25 rows from system 2's staff; at most it ends 4 rows from it: one blank,
        # system 2's mark at row 38, one blank
        self.assertEqual(min(distance_to_system_2(s) for s in range(200)), 4)


class StretchTests(unittest.TestCase):
    def test_reshaped_deletes_inserts_paper_and_moves_bands(self):
        page, owner, bands = two_systems()
        p, o, b = G.reshaped(page, owner, bands, [16, 17], {30: 3})
        self.assertEqual(p.shape[0], 61)
        self.assertEqual(b, [(5, 14), (46, 55)])
        self.assertTrue((p[28:31] == 255).all() and (o[28:31] == 0).all())
        self.assertEqual(o[o > 0].tolist(), owner[owner > 0].tolist())

    def test_stretch_zero_draws_the_same_squeeze(self):
        page, owner, bands = two_systems()
        for seed in range(20):
            a = G.squeezed(np.random.default_rng(seed), page, owner, bands, 0, 1.0)
            b = G.squeezed(np.random.default_rng(seed), page, owner, bands, 0, 1.0, stretch=0)
            self.assertTrue(np.array_equal(a[1], b[1]))

    def test_a_mark_can_end_near_the_neighbour_and_far_from_its_own_staff(self):
        page, owner, bands = two_systems()

        def distances(seed):
            _, o, b = G.squeezed(np.random.default_rng(seed), page, owner, bands, 1, 1.0, stretch=20)
            mark = np.nonzero((o == 2).any(axis=1))[0]
            mark = mark[mark < b[1][0]].min()   # system 2's mark above its staff
            return mark - b[0][1], b[1][0] - mark
        near_far = [d for d in map(distances, range(300)) if d[0] <= 8]
        self.assertTrue(near_far)
        self.assertGreater(max(own for _, own in near_far), 7 + 8)   # stretched past its original 7 rows


class HookTests(unittest.TestCase):
    def test_hook_draws_what_squeezed_draws(self):
        page, owner, bands = two_systems()
        for seed in range(10):
            a = G.GapSqueeze(1.0, 4)(np.random.default_rng(seed), None, page, owner, bands, 1)
            b = G.squeezed(np.random.default_rng(seed), page, owner, bands, 1, 1.0, 4)
            self.assertTrue(np.array_equal(a[1], b[1]))
            self.assertEqual(a[2], b[2])


if __name__ == "__main__":
    unittest.main()
