"""Tests for build_beamed_grace_crops. Run from train/: python -m unittest test_beamed_grace_crops"""
from __future__ import annotations

import contextlib
import random
import tempfile
import unittest
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from unittest import mock

import build_beamed_grace_crops as builder
from build_seq_dataset import Style, linearize
from test_broken_beams import group, part

# A bar of four sixteenth groups, each breakable at its middle (seq.broken_beams) and able to take a grace figure.
SIXTEENTHS = group("CDEF") + group("EDCB") + group("CDEF") + group("GFED")
QUARTERS = "".join(f"<note><pitch><step>{s}</step><octave>5</octave></pitch><duration>4</duration><voice>1</voice>"
                   f"<type>quarter</type><stem>up</stem><staff>1</staff></note>" for s in "CDEF")
INDEX = 3


def score_file(directory: Path, body: str, bars: int = 12) -> Path:
    piano = part(*[body] * bars)
    piano.set("id", "P1")
    score = ET.fromstring('<score-partwise version="3.1"><part-list><score-part id="P1"><part-name>Piano</part-name>'
                          '</score-part></part-list></score-partwise>')
    score.append(piano)
    path = directory / "score.musicxml"
    ET.ElementTree(score).write(path, encoding="unicode", xml_declaration=True)
    return path


def build(source: Path, out: Path) -> Counter:
    return builder.build_score((INDEX, str(source), out, 4, Style()))


def is_subsequence(short: list[str], long: list[str]) -> bool:
    rest = iter(long)
    return all(token in rest for token in short)


class BuilderTest(unittest.TestCase):
    def test_graced_crops_are_written_the_same_every_time(self):
        with tempfile.TemporaryDirectory() as d:
            source = score_file(Path(d), SIXTEENTHS)
            outcome = build(source, Path(d) / "a")
            build(source, Path(d) / "b")
            self.assertGreater(outcome["systems"], 0)
            self.assertGreaterEqual(outcome["figures"], outcome["systems"])
            a, b = (Path(d) / x / "samples" / f"{INDEX:06d}" for x in "ab")
            names = sorted(p.name for p in a.iterdir())
            self.assertEqual(names, sorted(p.name for p in b.iterdir()))
            self.assertEqual(len(names), 3 * outcome["systems"] + 1)  # png, lmx, staves.json each; outcome.json
            for name in names:
                self.assertEqual((a / name).read_bytes(), (b / name).read_bytes(), name)
            for lmx in a.glob("*.lmx"):
                self.assertTrue({"grace", "grace:slash"} & set(lmx.read_text().split()), lmx.name)

    def test_a_graced_label_is_the_plain_label_with_graces_added(self):
        with tempfile.TemporaryDirectory() as d:
            rng = random.Random(INDEX)
            score = builder.score_of(INDEX, str(score_file(Path(d), SIXTEENTHS)), Style(), rng)
            drawn = builder.graced_drawing(score, 0, rng, 0, Counter())
            self.assertIsNotNone(drawn)
            plain, graced = linearize(score.in_order[0].part).split(), drawn.lmx.split()
            self.assertGreater(len(graced), len(plain))
            self.assertTrue(is_subsequence(plain, graced))

    def test_the_graced_drawing_leaves_the_random_state_the_plain_drawing_leaves(self):
        def state_after(no_figures: bool) -> tuple:
            with tempfile.TemporaryDirectory() as d:
                rng = random.Random(INDEX)
                score = builder.score_of(INDEX, str(score_file(Path(d), SIXTEENTHS)), Style(), rng)
                with (mock.patch.object(builder, "graces_in_beamed_groups", return_value=0) if no_figures
                      else contextlib.nullcontext()):
                    builder.graced_drawing(score, 0, rng, 0, Counter())
                return rng.getstate()

        self.assertEqual(state_after(no_figures=False), state_after(no_figures=True))

    def test_a_score_without_a_breakable_group_writes_nothing_but_its_outcome(self):
        with tempfile.TemporaryDirectory() as d:
            outcome = build(score_file(Path(d), QUARTERS), Path(d) / "a")
            self.assertEqual(outcome["systems"], 0)
            written = Path(d) / "a" / "samples" / f"{INDEX:06d}"
            self.assertEqual([p.name for p in written.iterdir()], ["outcome.json"])


if __name__ == "__main__":
    unittest.main()
