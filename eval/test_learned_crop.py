"""Tests for the crop rows (crop_rows, learned_crop) and seq_pages' crop at given rows.
Run from eval/: python -m unittest test_learned_crop"""
import unittest
from types import SimpleNamespace

import numpy as np

import crop_rows as R
import learned_crop as L
import seq_pages as s

IL = 10.0


def page_with_system(height: int = 400, width: int = 600, first: int = 150) -> np.ndarray:
    """White page with one grand staff: lines every IL px from `first`, two staves 6 interlines apart."""
    page = np.full((height, width), 255, np.uint8)
    for staff_top in (first, first + 100):
        for line in range(5):
            page[staff_top + line * int(IL), 50:550] = 0
    return page


def system_at(first: int = 150, page: int = 1) -> s.SystemCrop:
    return s.SystemCrop(page, (float(first), first + 4 * IL), (first + 100.0, first + 100 + 4 * IL), 1.0)


def gaps(first: int = 150, height: int = 400) -> R.SystemGaps:
    return R.system_gaps(system_at(first), 0.0, float(height))


class EmptiestRowTests(unittest.TestCase):
    def test_least_ink_nearest_aim_and_cost(self):
        page = np.full((20, 10), 255, np.uint8)
        page[5:15, 0] = 0
        page[9, :] = 255
        self.assertEqual(R.emptiest_row(page, 0, 19, aim=10), 9)
        cost = np.zeros(20, np.int64)
        cost[15:] = 5
        self.assertEqual(R.emptiest_row(page, 12, 19, cost=cost), 14)

    def test_gaps_on_pages_bound_by_same_page_neighbours_only(self):
        pages = [np.full((1000, 100), 255, np.uint8)] * 2
        systems = [system_at(100, 1), system_at(500, 1), system_at(100, 2)]
        g = R.gaps_on_pages(pages, systems)
        self.assertEqual((g[0].above, g[0].below), (0.0, 500.0))
        self.assertEqual((g[1].above, g[1].below), (100 + 100 + 4 * IL, 1000.0))
        self.assertEqual((g[2].above, g[2].below), (0.0, 1000.0))


class GapTests(unittest.TestCase):
    def test_marks_borders_and_beams(self):
        page = page_with_system()
        page[120:123, 200:300] = 0          # a beam: long and thick
        page[130:133, 0:40] = 0             # touches the page's left edge: a scan border
        page[100:102, 400:402] = 0          # a dot
        gap = L.gap_on(page, gaps(), "top")
        marks = sorted(gap.marks, key=lambda m: m.x0)
        self.assertEqual([(m.x0, m.beam, m.big) for m in marks], [(200, True, True), (400, False, False)])
        self.assertEqual((marks[0].y0, marks[0].y1), (120, 122))

    def test_no_gap_when_staves_touch_the_neighbour(self):
        self.assertIsNone(L.gap_on(page_with_system(), R.system_gaps(system_at(), 148.0, 400.0), "top"))


class RowPastTests(unittest.TestCase):
    def mark(self, y0, y1, own=True, big=True, beam=False, x0=100, x1=130):
        return L.Mark(y0, y1, x0, x1, 1, big, beam, own)

    def test_cut_own_mark_moves_the_row_past_it(self):
        page = np.full((200, 300), 255, np.uint8)
        page[80:100, 100:130] = 0
        self.assertEqual(L.row_past(page, "top", 90, [self.mark(80, 99)], 0, IL), 79)

    def test_neighbours_mark_and_far_small_mark_are_left(self):
        page = np.full((200, 300), 255, np.uint8)
        marks = [self.mark(80, 99, own=False), self.mark(40, 45, big=False)]
        self.assertEqual(L.row_past(page, "top", 90, marks, 0, IL), 90)

    def test_own_beam_is_taken_in_however_far(self):
        page = np.full((200, 300), 255, np.uint8)
        self.assertEqual(L.row_past(page, "bottom", 110, [self.mark(150, 153, beam=True)], 199, IL), 154)

    def test_own_mark_within_near_is_taken_in(self):
        page = np.full((200, 300), 255, np.uint8)
        self.assertEqual(L.row_past(page, "top", 90, [self.mark(83, 86, big=False)], 0, IL), 83)

    def test_a_chain_of_own_marks_is_followed_even_past_the_bound(self):
        page = np.full((200, 300), 255, np.uint8)
        self.assertEqual(L.row_past(page, "top", 90, [self.mark(60, 95), self.mark(20, 70)], 65, IL), 20)


class LearnedRowsTests(unittest.TestCase):
    def rows_with_probability(self, value: float) -> list[tuple[int, int]]:
        rows = L.LearnedRows.__new__(L.LearnedRows)
        rows.own_probability = lambda page, bands, k, il: (np.full(page.shape, value, np.float32), 0)
        page = page_with_system()
        page[60:63, 200:300] = 0     # a beam 9 interlines above the top staff, past EmptiestRows' reach
        return rows.page_rows([page], [system_at()])

    def test_marks_the_model_gives_the_system_are_kept(self):
        self.assertLessEqual(self.rows_with_probability(1.0)[0][0], 60)

    def test_marks_the_model_gives_away_keep_the_emptiest_rows(self):
        page = page_with_system()
        page[60:63, 200:300] = 0
        self.assertEqual(self.rows_with_probability(0.0), R.EmptiestRows().page_rows([page], [system_at()]))


class CropAtRowsTests(unittest.TestCase):
    def test_staves_measured_from_the_top_row_and_margin_added(self):
        page = page_with_system()
        crop = s.crop_at_rows(page, system_at(), 100, 320, 0.0)
        self.assertEqual(crop.image.shape[0], 220)
        self.assertAlmostEqual(crop.staves.centres[0], 150 + 2 * IL - 100)
        ink_columns_with_margins = (549 + int(IL)) - (50 - int(IL))
        self.assertEqual(crop.image.shape[1], ink_columns_with_margins + round(s.LEFT_MARGIN_HEIGHTS * 220))

    def test_page_crops_use_the_rows_given(self):
        page = page_with_system()
        crops = s.page_crops([page], [system_at()], 0.0, [(120, 300)])
        self.assertEqual(crops[0].image.shape[0], 180)

    def test_cropping_from_arguments(self):
        self.assertIsInstance(s.cropping_from_arguments(SimpleNamespace(crop="emptiest"), None), R.EmptiestRows)


if __name__ == "__main__":
    unittest.main()
