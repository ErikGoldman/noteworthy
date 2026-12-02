"""Tests for the crop-edge scorer and gold builder. Run from eval/: python -m unittest test_crop_edges"""
import unittest

import numpy as np

import crop_edge_labels as L
import crop_edges as C


def edge(side: str, own: dict[int, int], foreign: dict[int, int], tight: int, outer: int) -> C.GoldEdge:
    return C.GoldEdge("P", "000", 0, side, (200, 100), "", 10.0, outer, tight, own, foreign, False, 0, [], "P/000/1/0",
                      "test")


def gap_with(page: np.ndarray) -> L.Gap:
    return L.Gap("P", "000", 1, 1, page, 0, 1, upper_line=20.0, lower_line=120.0, il=10.0)


class ScoreTests(unittest.TestCase):
    def test_top_edge_cut_slack_and_foreign(self):
        e = edge("top", own={40: 5, 41: 5}, foreign={20: 7, 30: 3}, tight=40, outer=50)
        tight = C.score(e, 40, 150)
        self.assertEqual((tight.cut, tight.error, tight.foreign, tight.excess), (0, 0, 0, 0))
        cut = C.score(e, 41, 150)
        self.assertEqual((cut.cut, cut.error), (5, -1))
        self.assertFalse(cut.own_kept)
        loose = C.score(e, 25, 150)
        self.assertEqual((loose.cut, loose.error, loose.foreign, loose.excess), (0, 15, 3, 3))
        self.assertFalse(loose.clean)

    def test_bottom_edge_counts_rows_before_the_crop_end(self):
        e = edge("bottom", own={60: 4, 61: 4}, foreign={70: 9}, tight=61, outer=50)
        self.assertTrue(C.score(e, 0, 62).clean)
        self.assertEqual(C.score(e, 0, 61).cut, 4)
        self.assertEqual(C.score(e, 0, 71).excess, 9)

    def test_overlapping_edge_charges_only_ink_past_the_tight_row(self):
        e = edge("top", own={40: 5}, foreign={45: 2, 30: 6}, tight=40, outer=50)
        self.assertEqual((C.score(e, 40, 150).best, C.score(e, 40, 150).excess), (2, 0))
        self.assertEqual(C.score(e, 30, 150).excess, 6)


class GapTests(unittest.TestCase):
    def test_default_owner_nearness_touching_and_border(self):
        page = np.full((140, 400), 255, np.uint8)
        page[24:30, 100:120] = 0      # touches the band's upper edge (row 23)
        page[60:64, 200:206] = 0      # floating, nearer the upper staff
        page[95:99, 200:206] = 0      # floating, nearer the lower staff
        page[30:110, 0:2] = 0         # runs into the page side: a border
        page[70, 300] = 0             # a speck
        gap = gap_with(page)
        owners = {(m.y0, m.x0): gap.default_owner(m) for m in gap.marks}
        self.assertEqual(owners, {(24, 100): "upper", (60, 200): "upper", (95, 200): "lower", (30, 0): "furniture",
                                  (70, 300): "noise"})

    def test_review_overrides_and_rejects_unknown_marks(self):
        page = np.full((140, 400), 255, np.uint8)
        page[60:64, 200:206] = 0
        gap = gap_with(page)
        (mark,) = gap.marks
        review = L.Review(gap.id, "", {mark.id: "lower"}, {mark.id: "slur end of the lower system"}, "test")
        self.assertEqual(L.owners_of(gap, review)[mark.id], "lower")
        with self.assertRaises(ValueError):
            L.owners_of(gap, L.Review(gap.id, "", {mark.id + 1: "lower"}, {}, "test"))


if __name__ == "__main__":
    unittest.main()
