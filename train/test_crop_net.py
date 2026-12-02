"""Tests for the learned system-crop model's window, network, training pages and samples.
Run from train/: python -m unittest test_crop_net"""
import tempfile
import unittest
from pathlib import Path

import numpy as np
import torch

import crop_net as N
import render_crop_masks as M
import train_crop as T

SVG = ('<svg><g class="pgHead"><text>Title</text></g>'
       '<g id="s1" class="system"><path/></g><g id="s2" class="system"><path/></g></svg>')


class WindowTests(unittest.TestCase):
    def test_window_reaches_margin_interlines_and_stops_at_the_page(self):
        reach = int(N.MARGIN * N.INTERLINE)
        self.assertEqual(N.window_rows((200, 300), 1000), (200 - reach, 300 + reach + 1))
        self.assertEqual(N.window_rows((10, 50), 100), (0, 100))

    def test_band_channel_marks_own_and_other_systems(self):
        channel = N.band_channel((100, 110), (102, 104), [(98, 100), (108, 120)])
        self.assertEqual(channel.tolist(), [-1, 0, 1, 1, 1, 0, 0, 0, -1, -1])

    def test_model_input_pads_to_the_unet_unit_with_paper(self):
        window = np.zeros((20, 30), np.uint8)
        x = N.model_input(window, np.ones(20, np.float32))
        self.assertEqual(tuple(x.shape), (2, 32, 32))
        self.assertEqual(float(x[0, :20, :30].min()), 1.0)    # ink is bright
        self.assertEqual(float(x[0, 20:, :].max()), 0.0)      # padding is paper
        self.assertEqual(float(x[1, 25, 5]), 0.0)

    def test_network_gives_one_logit_per_pixel(self):
        model = N.CropNet(width=4).eval()
        with torch.no_grad():
            out = model(torch.zeros(1, 2, 32, 48))
        self.assertEqual(tuple(out.shape), (1, 32, 48))


class MaskTests(unittest.TestCase):
    def test_with_only_hides_other_systems_and_page_furniture(self):
        one = M.with_only(SVG, 1)
        self.assertIn('<g id="s1" class="system" style="display:none">', one)
        self.assertIn('<g id="s2" class="system">', one)
        self.assertIn('class="pgHead" style="display:none"', one)
        self.assertEqual(M.with_only(SVG, None).count("display:none"), 3)

    def test_staff_band_is_the_rows_ink_covers_across(self):
        ink = np.zeros((50, 100), bool)
        ink[10, 5:95] = ink[30, 5:95] = True
        ink[0:45, 50] = True    # a stem, not a staff line
        self.assertEqual(M.staff_band(ink), (10, 30))
        self.assertIsNone(M.staff_band(np.zeros((5, 5), bool)))


class SampleTests(unittest.TestCase):
    def test_target_is_the_systems_ink_and_overlap_is_not_trained(self):
        page = np.full((400, 64), 255, np.uint8)
        owner = np.zeros(page.shape, np.uint8)
        page[100:110, 10:20] = 0
        owner[100:105, 10:20] = 1
        owner[105:110, 10:20] = M.OVERLAP
        page[200:202, 10:20] = 0
        owner[200:202, 10:20] = 2
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "p.npz"
            np.savez_compressed(path, page=page, owner=owner, bands=np.array([[90, 120], [190, 210]], np.int16))
            x, target, weight = T.sample(path, 0, None)
        top = N.window_rows((90, 120), 400)[0]
        self.assertEqual(target[100 - top:105 - top, 10:20].min(), 1.0)
        self.assertEqual(target.sum(), 50)
        self.assertEqual(weight[106 - top, 12], 0.0)
        self.assertEqual(weight[200 - top, 12], 1.0)
        self.assertEqual(weight[0, 0], T.PAPER_WEIGHT)
        self.assertEqual(x.shape[0], 2)


if __name__ == "__main__":
    unittest.main()
