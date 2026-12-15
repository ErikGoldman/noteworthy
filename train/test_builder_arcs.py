"""Tests that the crop builders outside build_seq_dataset label slurs and ties as their drawings hold them (seq.drawn_arcs)
and draw slurs over system breaks as half arcs (seq.break_slurs). Run from train/: python -m unittest test_builder_arcs

The score is test_drawn_arcs's: 12 bars, systems of 4; slur B runs from system 1 into system 2 past the bars drawn
beside them, slur E (system 3, its bar 2) has no stop in the score, so nothing is drawn for it."""
from __future__ import annotations

import random
import tempfile
import unittest
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from unittest import mock

import verovio

import build_beamed_grace_crops
import build_cross_staff_chord_crops
import build_cross_staff_rest_crops
import build_lone_rest_crops
import build_seq_dataset as B
import build_shared_head_crops
import build_slurred_grace_crops
from seq.drawn_arcs import tag_arc_notes
from seq.tuplet_display import PLAIN_LOOK, ScoreTuplets, TupletDrawing
from test_drawn_arcs import arcs_of, part


def systems_of(whole: ET.Element) -> list:
    return [s for page in B.split_part_to_systems(whole) for s in page.systems]


class TagArcNotesTest(unittest.TestCase):
    def test_a_prefix_of_its_own_tags_only_notes_without_an_id(self):
        whole = part()
        first = tag_arc_notes(whole)
        added = ET.fromstring('<note><pitch><step>C</step><octave>5</octave></pitch><duration>1</duration>'
                              '<notations><slur type="start" number="9"/></notations></note>')
        whole.find("measure").append(added)
        self.assertEqual(tag_arc_notes(whole, "nw-arc-added-"), 1)
        self.assertEqual(added.get("id"), "nw-arc-added-0")
        self.assertEqual(len({n.get("id") for n in whole.iter("note") if n.get("id")}), first + 1)


class OwnDrawingsTest(unittest.TestCase):
    """The builders that draw and label systems themselves."""

    @classmethod
    def setUpClass(cls):
        whole = part()
        tag_arc_notes(whole)
        cls.systems = systems_of(whole)

    def beamed_drawing(self, i: int) -> build_beamed_grace_crops.Drawing:
        tk = verovio.toolkit()
        tk.setOptions({"xmlIdSeed": 1})
        score = build_beamed_grace_crops.Score(1, self.systems, ScoreTuplets.drawn(TupletDrawing(None, False),
                                                                                    random.Random(0)), B.Style(), tk)
        system_part = self.systems[i].part
        return build_beamed_grace_crops.drawing(score, i, system_part, B.linearize(system_part), False,
                                                random.Random(i))

    def test_beamed_graces_drop_an_undrawn_mark(self):
        drawn = self.beamed_drawing(2)
        self.assertEqual(arcs_of(drawn.lmx), ["1:tied:stop", "1:slur:stop"])
        self.assertEqual(drawn.arcs["slur marks not drawn, dropped"], 1)

    def test_beamed_graces_keep_a_break_slurs_half_arc(self):
        drawn = self.beamed_drawing(0)
        self.assertEqual(arcs_of(drawn.lmx), ["3:slur:start", "4:slur:start", "4:tied:start"])
        self.assertEqual(drawn.arcs["slur marks not drawn, dropped"], 0)

    def test_shared_heads_drop_undrawn_marks(self):
        """System 3 drawn alone, as the builder draws its systems: neither E's start nor C's stop (from system 2) has an
        arc."""
        tk = verovio.toolkit()
        drawn = build_shared_head_crops.drawing(tk, self.systems[2].part, lambda p: True, 1)
        self.assertEqual([m for m in arcs_of(drawn.source_lmx) if "slur" in m], ["1:slur:stop", "2:slur:start"])
        self.assertEqual([m for m in arcs_of(drawn.lmx) if "slur" in m], [])
        self.assertEqual(drawn.arcs["slur marks not drawn, dropped"], 2)


def score_file(directory: Path) -> Path:
    piano = part()
    score = ET.fromstring('<score-partwise version="3.1"><part-list><score-part id="P1"><part-name>Piano</part-name>'
                          '</score-part></part-list></score-partwise>')
    score.append(piano)
    path = directory / "score.musicxml"
    ET.ElementTree(score).write(path, encoding="unicode", xml_declaration=True)
    return path


class SystemDrawingBuildersTest(unittest.TestCase):
    """The builders that draw through SystemDrawing.sample tag the whole part's arc notes before cutting it, so that
    drawn_arcs can find them (an untagged note's marks are kept, counted loudly)."""
    BUILDERS = {
        "lone rests": (build_lone_rest_crops, lambda m, source, out: m.draw_systems(
            1, source, 2, B.Style(), "lone", random.Random(1), out, Counter())),
        "slurred graces": (build_slurred_grace_crops, lambda m, source, out: m.draw_systems(
            1, source, 2, B.Style(), random.Random(1), out, Counter())),
        "cross-staff rests": (build_cross_staff_rest_crops, lambda m, source, out: m.draw_systems(
            1, source, 2, 1, B.Style(), out, Counter())),
        "cross-staff chords": (build_cross_staff_chord_crops, lambda m, source, out: m.draw_systems(
            1, source, 2, 1, B.Style(), out, Counter())),
    }

    def test_each_tags_the_whole_part(self):
        for name, (module, draw) in self.BUILDERS.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as d:
                with mock.patch.object(module, "tag_arc_notes", wraps=tag_arc_notes) as tag:
                    draw(module, str(score_file(Path(d))), Path(d))
                tag.assert_called_once()
                self.assertEqual(len(tag.call_args.args[0].findall("measure")), 12)


if __name__ == "__main__":
    unittest.main()
