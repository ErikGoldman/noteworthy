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

    def test_wide_and_page_side_marks_are_kept_apart(self):
        page = page_with_system()
        page[110:112, 60:500] = 0           # 44 interlines wide: a long slur, or a border
        page[130:133, 0:40] = 0             # touches the page's left edge
        gap = L.gap_on(page, gaps(), "top")
        self.assertEqual([m.x0 for m in gap.wide_marks], [60])
        self.assertEqual([m.x0 for m in gap.page_side_marks], [0])
        self.assertEqual(gap.marks, [])

    def test_hanging_from_the_neighbour_needs_a_neighbour(self):
        page = page_with_system(height=600)
        page[52:60, 300:303] = 0            # a stem down from the staff above, touching the gap's far end
        neighbour_above = R.system_gaps(system_at(), 50.0, 600.0)
        gap = L.gap_on(page, neighbour_above, "top")
        (stem,) = gap.marks
        self.assertTrue(gap.hangs_from_neighbour(stem))
        self.assertFalse(L.gap_on(page, R.system_gaps(system_at(), 0.0, 600.0), "top").hangs_from_neighbour(stem))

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


class GiveBackTests(unittest.TestCase):
    """Rows of a bottom edge at 200 (crop rows < 200), the staff above row 100."""

    def gap(self, marks=(), wide=(), page_side=(), beside_neighbour=True):
        labels = np.zeros((100, 600), np.int32)   # gap rows 100..199
        return L.Gap("bottom", 100, labels, list(marks), list(wide), list(page_side), beside_neighbour)

    def mark(self, y0, y1, label, x0=100, x1=130):
        return L.Mark(y0, y1, x0, x1, label, False, False)

    def row(self, gap, probability, edge=200):
        return L.row_given_back("bottom", edge, L.judged_for_give_back(gap, probability))

    def test_mark_the_network_is_sure_is_foreign_is_given_back(self):
        sure, unsure = self.mark(170, 180, 1), self.mark(170, 180, 2)
        self.assertEqual(self.row(self.gap([sure]), {1: 0.004}), 170)
        self.assertEqual(self.row(self.gap([unsure]), {2: 0.006}), 200)

    def test_mark_hanging_from_the_neighbour_is_given_back_unless_owned(self):
        hanging = self.mark(150, 198, 1)             # reaches the gap's last row: the neighbour's stem
        self.assertEqual(self.row(self.gap([hanging]), {1: 0.3}), 150)
        self.assertEqual(self.row(self.gap([hanging]), {1: 0.5}), 200)
        self.assertEqual(self.row(self.gap([hanging], beside_neighbour=False), {1: 0.3}), 200)

    def test_mark_at_the_page_side_is_given_back_whatever_its_probability(self):
        border = self.mark(160, 199, 1, x0=0, x1=20)
        self.assertEqual(self.row(self.gap(page_side=[border]), {}), 160)

    def test_never_passes_a_kept_mark(self):
        foreign, own = self.mark(150, 190, 1), self.mark(170, 175, 2)
        self.assertEqual(self.row(self.gap([foreign, own]), {1: 0.0, 2: 0.9}), 176)

    def test_blank_paper_past_the_given_mark_stays(self):
        foreign = self.mark(170, 180, 1)             # blank rows 120..169 are not taken out
        self.assertEqual(self.row(self.gap([foreign]), {1: 0.0}), 170)

    def test_wide_marks_are_judged_by_probability(self):
        slur, border = self.mark(160, 170, 1, x1=560), self.mark(180, 185, 2, x1=560)
        self.assertEqual(self.row(self.gap(wide=[slur, border]), {1: 0.96, 2: 0.001}), 180)

    def test_marks_outside_the_crop_are_ignored(self):
        outside = self.mark(205, 210, 1)
        self.assertEqual(self.row(self.gap([outside]), {1: 0.0}), 200)

    def test_top_edge_moves_down_to_the_given_marks_end(self):
        gap = L.Gap("top", 0, np.zeros((100, 600), np.int32), [self.mark(20, 30, 1), self.mark(50, 60, 2)], [], [],
                    True)
        self.assertEqual(L.row_given_back("top", 10, L.judged_for_give_back(gap, {1: 0.0, 2: 0.9})), 31)


class LearnedRowsTests(unittest.TestCase):
    def rows_with_probability(self, value: float) -> list[tuple[int, int]]:
        rows = L.LearnedRows.__new__(L.LearnedRows)
        rows.give_back = True
        rows.own_probability = lambda page, bands, k, il: (np.full(page.shape, value, np.float32), 0)
        page = page_with_system()
        page[60:63, 200:300] = 0     # a beam 9 interlines above the top staff, past EmptiestRows' reach
        return rows.page_rows([page], [system_at()])

    def test_marks_the_model_gives_the_system_are_kept(self):
        self.assertLessEqual(self.rows_with_probability(1.0)[0][0], 60)

    def test_give_back_moves_the_row_off_ink_nobody_owns(self):
        rows = L.LearnedRows.__new__(L.LearnedRows)
        rows.own_probability = lambda page, bands, k, il: (np.zeros(page.shape, np.float32), 0)
        page = page_with_system()
        page[300:303, 200:300] = 0   # under the bottom staff, inside EmptiestRows' crop, scored nobody's
        rows.give_back = False
        bottom_without = rows.page_rows([page], [system_at()])[0][1]
        rows.give_back = True
        self.assertGreater(bottom_without, 303)
        self.assertEqual(rows.page_rows([page], [system_at()])[0][1], 300)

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
