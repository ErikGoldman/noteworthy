"""Tests for the learned crop's page-furniture augmentation. Run from train/: python -m unittest test_page_furniture"""
import unittest

import numpy as np

import page_furniture as F
from render_crop_masks import OTHER

IL = 8.0


def one_system_page():
    """A 300 x 400 page: one system, staff rows 100-139, its ink in columns 40-359."""
    owner = np.zeros((300, 400), np.uint8)
    owner[100:140, 40:360] = 1
    page = np.where(owner > 0, 0, 255).astype(np.uint8)
    return page, owner, [(100, 139)]


class FurnitureTests(unittest.TestCase):
    def test_furniture_is_nobodys_and_never_touches_a_systems_ink(self):
        page, owner, bands = one_system_page()
        drew = 0
        for seed in range(40):
            p, o, b = F.with_furniture(np.random.default_rng(seed), page, owner, bands, IL)
            top = b[0][0] - bands[0][0]
            self.assertTrue((o[top + 100:top + 140, 40:360] == 1).all())   # the system, shifted by added paper only
            self.assertEqual(int((o == 1).sum()), int((owner == 1).sum()))
            self.assertTrue(((p < 128) == (o > 0)).all())
            furniture = o == OTHER
            drew += furniture.any()
            near = np.zeros_like(furniture)
            margin = int(F.MARGIN * IL)
            ys, xs = np.nonzero(o == 1)
            near[max(0, ys.min() - margin):ys.max() + margin + 1, max(0, xs.min() - margin):xs.max() + margin + 1] = True
            self.assertFalse((furniture & near).any())
        self.assertGreater(drew, 30)

    def test_footer_lies_under_the_system_and_number_over_it(self):
        page, owner, bands = one_system_page()
        for seed in range(40):
            rng = np.random.default_rng(seed)
            ink = F.text_ink(rng, "Edition Peters 6990", IL, bold=False)
            p = F.place_text(rng, F.Page(page.copy(), owner.copy(), list(bands)), ink, (139 + 24, 139 + 72), IL)
            rows = np.nonzero((p.owner == OTHER).any(axis=1))[0]
            if len(rows):
                self.assertGreaterEqual(rows.min() - p.bands[0][1], 24)

    def test_page_grows_when_the_footer_falls_off_it(self):
        page, owner, bands = one_system_page()
        small = F.Page(page[:150].copy(), owner[:150].copy(), list(bands))
        ink = F.text_ink(np.random.default_rng(0), "6990", IL, bold=True)
        p = F.place_text(np.random.default_rng(0), small, ink, (170, 180), IL)
        self.assertGreater(p.page.shape[0], 150)
        self.assertTrue((p.owner == OTHER).any())

    def test_hook_at_chance_zero_changes_nothing(self):
        page, owner, bands = one_system_page()
        hook = F.Furniture(0.0, IL)
        self.assertIs(hook(np.random.default_rng(0), None, page, owner, bands, 0)[0], page)


if __name__ == "__main__":
    unittest.main()
