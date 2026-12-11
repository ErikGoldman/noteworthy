"""Tests for the training augmentation: omr.augment's smooth fields, bleed, beam ink and fingering, and
seq.data.binarize.
Run from train/: python -m unittest test_augment"""
from __future__ import annotations

import unittest

import cv2
import numpy as np

from omr.augment import (HEAVY_BLEED, FingeringBesideHeads, InkPooling, UnevenBeamInk, _smooth_field,
                         capture_degradation, notehead_boxes, staff_interline)
from seq.data import binarize

AMPLITUDE = 25.0


class SmoothFieldTest(unittest.TestCase):
    def test_lighting_field_stays_near_its_amplitude_on_wide_crops(self):
        """The lighting field's sigma is a third of the crop's width: a grid of about 3 by 8."""
        rng = np.random.default_rng(0)
        for width in (300, 981, 2048):
            peaks = [np.abs(_smooth_field(rng, (256, width), width / 3, AMPLITUDE)).max() for _ in range(500)]
            self.assertLess(max(peaks), 6 * AMPLITUDE, f"width {width}")

    def test_capture_never_blanks_a_crop(self):
        rng = np.random.default_rng(1)
        crop = np.full((256, 2048), 255, np.uint8)
        crop[100:110] = 0
        for _ in range(300):
            out = capture_degradation(rng, crop, 256 / 30).astype(int)
            self.assertGreater(np.median(out[150:]) - np.median(out[102:108]), 50)


class BinarizeTest(unittest.TestCase):
    def test_grey_paper_stays_white(self):
        """Smashcima's and MusiCorpus's paper is about 173-215: a fixed threshold over it blackened the page."""
        rng = np.random.default_rng(2)
        crop = np.clip(np.random.default_rng(3).normal(182, 6, (256, 800)), 0, 255).astype(np.uint8)
        crop[100:104] = 3
        for _ in range(300):
            out = binarize(rng, crop)
            self.assertLess(np.mean(out[150:] == 0), 0.01)
            self.assertTrue((out[100:104] == 0).all())


if __name__ == "__main__":
    unittest.main()


class InkBleedTest(unittest.TestCase):
    INTERLINE = 17.0

    def two_flags(self, gap: int) -> np.ndarray:
        crop = np.full((120, 120), 255, np.uint8)
        crop[50:56, 20:100] = 0
        crop[56 + gap:62 + gap, 20:100] = 0
        return crop

    def test_a_narrow_gap_fuses(self):
        """Two flags a fifth of an interline apart become one block, whatever the draw."""
        rng = np.random.default_rng(0)
        for _ in range(50):
            out = HEAVY_BLEED.apply(rng, self.two_flags(3), self.INTERLINE)
            self.assertTrue((out[56:59, 40:80] == 0).all())

    def test_a_wide_gap_stays_open(self):
        """Flags a third of an interline apart keep white between them."""
        rng = np.random.default_rng(0)
        for _ in range(50):
            out = HEAVY_BLEED.apply(rng, self.two_flags(6), self.INTERLINE)
            self.assertTrue((out[58:60, 40:80] == 255).all())

    def test_grey_paper_is_not_blackened(self):
        rng = np.random.default_rng(0)
        crop = self.two_flags(17) // 2 + 100
        for _ in range(50):
            self.assertTrue((HEAVY_BLEED.apply(rng, crop, self.INTERLINE)[90:, :] == 255).all())


class InkPoolingTest(unittest.TestCase):
    INTERLINE = 17.0
    POOLING = InkPooling(width=(0.2, 0.25), share=1.0)

    def test_a_narrow_gap_fills_and_the_strokes_keep_their_thickness(self):
        crop = InkBleedTest.two_flags(None, 3)
        out = self.POOLING.apply(np.random.default_rng(0), crop, self.INTERLINE)
        self.assertTrue((out[56:59, 40:80] == 0).all())
        self.assertTrue((out[47:50, 40:80] == 255).all() and (out[65:68, 40:80] == 255).all())

    def test_a_wide_gap_stays_open(self):
        crop = InkBleedTest.two_flags(None, 8)
        out = self.POOLING.apply(np.random.default_rng(0), crop, self.INTERLINE)
        self.assertTrue((out[58:62, 40:80] == 255).all())


class UnevenBeamInkTest(unittest.TestCase):
    INTERLINE = 17.0
    EVEN_PALE = UnevenBeamInk(share=1.0, pale_level=(0.4, 0.4), mottle=(0.0, 0.0))
    MOTTLED = UnevenBeamInk(share=1.0)
    BEAM = np.s_[40:55, 30:270]  # 0.9 interline high, as the First Edition's heavy beams

    def system(self) -> np.ndarray:
        """A heavy beam over a staff's lines, a stem, a black and a white notehead."""
        crop = np.full((140, 300), 255, np.uint8)
        crop[self.BEAM] = 0
        for row in (80, 97, 114):
            crop[row:row + 2] = 0
        crop[55:100, 60:62] = 0
        cv2.ellipse(crop, (150, 105), (11, 7), -20, 0, 360, 0, -1)
        cv2.ellipse(crop, (220, 105), (11, 7), -20, 0, 360, 0, 2)
        return crop

    def test_a_heavy_beam_keeps_its_ink_at_the_top_and_pales_below(self):
        rng = np.random.default_rng(0)
        for _ in range(20):
            beam = self.EVEN_PALE.apply(rng, self.system(), self.INTERLINE)[self.BEAM][:, 100:200]
            self.assertTrue((beam[:3] == 0).all())
            self.assertTrue((beam[-6:] == 102).all())

    def test_nothing_but_the_beam_changes(self):
        crop = self.system()
        out = self.MOTTLED.apply(np.random.default_rng(1), crop, self.INTERLINE)
        out[self.BEAM] = crop[self.BEAM]
        self.assertTrue((out == crop).all())

    def test_ink_is_only_ever_lightened_and_stays_ink(self):
        rng = np.random.default_rng(2)
        crop = self.system()
        for _ in range(20):
            out = self.MOTTLED.apply(rng, crop, self.INTERLINE)
            self.assertTrue((out >= crop).all())
            self.assertLess(int(out[self.BEAM].max()), 200)

    def test_the_white_between_stacked_beams_stays_paper(self):
        crop = np.full((100, 300), 255, np.uint8)
        crop[30:39, 30:270] = 0
        crop[43:52, 30:270] = 0
        out = self.MOTTLED.apply(np.random.default_rng(3), crop, self.INTERLINE)
        self.assertTrue((out[39:43] == 255).all())
        self.assertGreater(int(out[30:39, 100:200].max()), 0)
        self.assertGreater(int(out[43:52, 100:200].max()), 0)

    def test_noteheads_twice_the_estimated_size_are_left_alone(self):
        """A crop of one staff: its true interline twice the estimate, a head 2.6 estimated interlines wide."""
        crop = np.full((140, 300), 255, np.uint8)
        crop[70:72] = 0
        cv2.ellipse(crop, (150, 71), (22, 15), -20, 0, 360, 0, -1)
        out = self.MOTTLED.apply(np.random.default_rng(5), crop, self.INTERLINE)
        self.assertTrue((out == crop).all())

    def test_a_sloped_half_interline_beam_is_found(self):
        crop = np.full((140, 300), 255, np.uint8)
        top = np.array([[30, 30], [270, 78]])
        cv2.fillPoly(crop, [np.concatenate([top, top[::-1] + [0, 9]])], 0)
        out = self.EVEN_PALE.apply(np.random.default_rng(4), crop, self.INTERLINE)
        self.assertGreater(np.mean(out[crop == 0] > 0), 0.3)


class FingeringBesideHeadsTest(unittest.TestCase):
    INTERLINE = 17
    EVERY_HEAD = FingeringBesideHeads(share=1.0, density=(1.0, 1.0), stacked=0.0)
    STACKED = FingeringBesideHeads(share=1.0, density=(1.0, 1.0), stacked=1.0)
    TOP_LINE = 40

    def staff(self, width: int = 400) -> np.ndarray:
        crop = np.full((160, width), 255, np.uint8)
        for k in range(5):
            row = self.TOP_LINE + k * self.INTERLINE
            crop[row:row + 2] = 0
        return crop

    def head(self, crop: np.ndarray, x: int, y: int, filled: bool = True) -> None:
        cv2.ellipse(crop, (x, y), (11, 8), -20, 0, 360, 0, -1 if filled else 2)
        crop[y - 45:y, x + 9:x + 11] = 0

    def test_a_digit_is_drawn_just_left_of_a_head_at_its_height(self):
        crop = self.staff()
        self.head(crop, 200, 74)
        rng = np.random.default_rng(0)
        for _ in range(10):
            out = self.EVERY_HEAD.apply(rng, crop, 10.0)
            changed_rows, changed_columns = np.nonzero(out != crop)
            self.assertGreater(len(changed_rows), 20)
            self.assertLess(changed_columns.max(), 200 - 11)
            self.assertGreater(changed_columns.min(), 200 - 11 - 2.2 * self.INTERLINE)
            self.assertLess(abs(changed_rows.mean() - 74), 0.5 * self.INTERLINE)

    def test_ink_is_only_ever_darkened(self):
        crop = self.staff()
        for x in (100, 200, 300):
            self.head(crop, x, 74 + x // 100 * 8, filled=x != 200)
        out = self.EVERY_HEAD.apply(np.random.default_rng(1), crop, 10.0)
        self.assertTrue((out <= crop).all())
        self.assertTrue((out != crop).any())

    def test_no_digit_covers_what_sits_left_of_a_head(self):
        """A sharp's place: ink left of the head leaves no room, so nothing is drawn."""
        crop = self.staff()
        self.head(crop, 200, 74)
        crop[50:100, 150:188] = 0
        out = self.EVERY_HEAD.apply(np.random.default_rng(2), crop, 10.0)
        self.assertTrue((out == crop).all())

    def test_a_chord_gets_a_digit_beside_each_head(self):
        crop = self.staff()
        for y in (57, 74, 91):
            cv2.ellipse(crop, (200, y), (11, 8), -20, 0, 360, 0, -1)
        out = self.STACKED.apply(np.random.default_rng(3), crop, 10.0)
        rows = np.flatnonzero((out != crop).any(axis=1))
        self.assertGreater(rows.max() - rows.min(), 2 * self.INTERLINE)

    def test_a_crop_without_staff_lines_is_left_alone(self):
        crop = np.full((160, 400), 255, np.uint8)
        cv2.ellipse(crop, (200, 74), (11, 8), -20, 0, 360, 0, -1)
        self.assertTrue((self.EVERY_HEAD.apply(np.random.default_rng(4), crop, 10.0) == crop).all())

    def test_the_interline_is_measured_from_the_staff_lines(self):
        self.assertAlmostEqual(staff_interline(self.staff(), 10.0), self.INTERLINE, delta=1)

    def test_heads_are_found_and_stems_beams_and_lines_are_not(self):
        crop = self.staff()
        self.head(crop, 100, 74)
        self.head(crop, 300, 91, filled=False)
        crop[120:128, 150:260] = 0
        boxes = notehead_boxes(crop < 128, self.INTERLINE)
        self.assertEqual(sorted(round(x + w / 2) for x, _, w, _ in boxes), [100, 300])
