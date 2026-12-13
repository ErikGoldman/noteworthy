"""Tests for seq.long_accents, on Verovio's own drawings. Run from train/: python -m unittest test_long_accents"""
from __future__ import annotations

import random
import tempfile
import unittest
from pathlib import Path
from unittest import mock
import xml.etree.ElementTree as ET

import verovio
from lxml import etree

import build_seq_dataset as B
from build_seq_dataset import SVG_UNITS_PER_INTERLINE
from omr.render import FONTS, layout_svg
from seq import long_accents as L
from seq.tuplet_display import TupletDrawing

NOTE = ("<note><pitch><step>{step}</step><octave>{octave}</octave></pitch><duration>1</duration><voice>{voice}</voice>"
        "<type>quarter</type><stem>{stem}</stem><staff>{staff}</staff>"
        "<notations><articulations>{mark}</articulations></notations></note>")


def score(mark: str = "<accent/>") -> str:
    upper = "".join(NOTE.format(step=s, octave=5, voice=1, stem="down", staff=1, mark=mark) for s in "CDEF")
    lower = "".join(NOTE.format(step=s, octave=3, voice=5, stem="up", staff=2, mark=mark) for s in "CDEF")
    return ('<?xml version="1.0"?><score-partwise version="3.1"><part-list><score-part id="P1"><part-name/>'
            '</score-part></part-list><part id="P1"><measure number="1"><attributes><divisions>1</divisions>'
            '<key><fifths>0</fifths></key><time><beats>4</beats><beat-type>4</beat-type></time><staves>2</staves>'
            '<clef number="1"><sign>G</sign><line>2</line></clef><clef number="2"><sign>F</sign><line>4</line></clef>'
            f'</attributes>{upper}<backup><duration>4</duration></backup>{lower}</measure></part></score-partwise>')


def drawn(font: str, mark: str = "<accent/>") -> bytes:
    """The system's SVG as build_seq_dataset draws it (Verovio at unit 9, laid out by omr.render)."""
    tk = verovio.toolkit()
    tk.setOptions({"font": font, "unit": 9.0, "scale": 100, "breaks": "none", "adjustPageHeight": True,
                   "header": "none", "footer": "none"})
    assert tk.loadData(score(mark))
    return layout_svg(tk, tk.renderToSVG(1), 0.1)


def accents(svg: bytes) -> list[L.Placed]:
    root = etree.fromstring(svg)
    boxes = L.glyph_boxes(root)
    return [L.placed(u, boxes) for u in L.accent_uses(root)]


class LongAccentsTest(unittest.TestCase):
    def test_every_font_draws_short_accents_that_widen_to_the_width_about_their_centre(self):
        width = 4.0 * SVG_UNITS_PER_INTERLINE
        for font in FONTS:
            with self.subTest(font=font):
                svg = drawn(font)
                before = accents(svg)
                self.assertEqual(len(before), 8)
                self.assertTrue(all(a.width < 2 * SVG_UNITS_PER_INTERLINE for a in before))
                after = accents(L.widened_accents(svg, width))
                for a, b in zip(before, after):
                    self.assertAlmostEqual(b.width, width, delta=1)
                    self.assertAlmostEqual(b.centre_x, a.centre_x, delta=1)
                    self.assertEqual((b.y, b.sy), (a.y, a.sy))

    def test_other_marks_are_left_alone(self):
        svg = drawn("Leipzig", "<staccato/>")
        self.assertEqual(L.widened_accents(svg, 4.0 * SVG_UNITS_PER_INTERLINE), svg)

    def test_most_systems_are_widened_within_the_range(self):
        svg = drawn("Bravura")
        widths = []
        for seed in range(300):
            out = L.with_long_accents(svg, random.Random(seed), SVG_UNITS_PER_INTERLINE)
            if out != svg:
                widths.append(accents(out)[0].width / SVG_UNITS_PER_INTERLINE)
        self.assertAlmostEqual(len(widths) / 300, L.WIDENED_SYSTEMS, delta=0.07)
        self.assertGreaterEqual(min(widths), L.WIDTH_INTERLINES[0] - 0.01)
        self.assertLessEqual(max(widths), L.WIDTH_INTERLINES[1] + 0.01)

    def test_an_accent_that_cannot_be_read_stops_the_system(self):
        root = etree.fromstring(drawn("Leland"))
        first = L.accent_uses(root)[0]
        first.set("transform", "rotate(3)")
        with self.assertRaises(L.UnreadAccent):
            L.widened_accents(etree.tostring(root), 4.0 * SVG_UNITS_PER_INTERLINE)

    def test_only_parts_with_accents_are_taken(self):
        self.assertTrue(L.has_accents(ET.fromstring(score("<accent/>")).find("part")))
        self.assertFalse(L.has_accents(ET.fromstring(score("<staccato/>")).find("part")))


class UnreadAccentDropsTest(unittest.TestCase):
    def test_a_system_dropped_for_an_unread_accent_is_logged_and_counted(self):
        def unreadable(svg, rng, units_per_interline):
            raise L.UnreadAccent("accent 'E4A0-x' with transform 'rotate(3)'")

        with tempfile.TemporaryDirectory() as tmp:
            source, out = Path(tmp) / "score.musicxml", Path(tmp) / "out"
            source.write_text(score())
            job = (0, str(source), out, 2, False, B.Style(long_accents=True), TupletDrawing(), False, False, B.Systems())
            with mock.patch.object(B, "with_long_accents", unreadable):
                self.assertEqual(B.build_score(job), 0)
            log = out / "samples" / "000000" / B.UNREAD_ACCENTS_LOG
            self.assertIn("rotate(3)", log.read_text())
            self.assertEqual(B.unread_accent_drops(out, {"000000"}), 1)
            self.assertEqual(B.unread_accent_drops(out, {"000001"}), 0)


if __name__ == "__main__":
    unittest.main()
