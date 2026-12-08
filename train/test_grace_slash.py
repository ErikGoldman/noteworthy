"""Tests for seq.grace_slash. Run from train/: python -m unittest test_grace_slash"""
from __future__ import annotations

import random
import unittest
import xml.etree.ElementTree as ET
from unittest import mock

import verovio

import build_seq_dataset as b
from seq.grace_slash import SlashCounts, tag_slashed_graces, with_slashes_as_drawn
from test_broken_beams import group, part


def grace(step: str, kind: str = "eighth", slash: bool = True, beam: str | None = None, levels: int = 1,
          chord: bool = False) -> str:
    beams = "".join(f'<beam number="{n}">{beam}</beam>' for n in range(1, levels + 1)) if beam else ""
    return (f"<note><grace{' slash=\"yes\"' if slash else ''}/>{'<chord/>' if chord else ''}<pitch><step>{step}</step>"
            f"<octave>5</octave></pitch><voice>1</voice><type>{kind}</type><stem>up</stem><staff>1</staff>{beams}"
            "</note>")


def quarters(steps: str) -> str:
    return "".join(f"<note><pitch><step>{s}</step><octave>5</octave></pitch><duration>4</duration><voice>1</voice>"
                   f"<type>quarter</type><stem>up</stem><staff>1</staff></note>" for s in steps)


# Each bar's figure, by what Verovio draws (certainty probe, scratch/2026-12-07_slashfix/certainty/).
FLAGGED_SINGLE = grace("D") + quarters("CDEF")
BEAMED_PAIR = grace("D", beam="begin") + grace("E", beam="end") + quarters("CDEF")
BEAMED_32ND_RUN = (grace("D", "32nd", beam="begin", levels=3) + grace("E", "32nd", beam="continue", levels=3)
                   + grace("F", "32nd", beam="end", levels=3) + quarters("CDEF"))
BEAMED_CHORDS = (grace("D", beam="begin") + grace("F", chord=True) + grace("E", beam="end") + grace("G", chord=True)
                 + quarters("CDEF"))
UNSLASHED_SINGLE = grace("D", slash=False) + quarters("CDEF")
BEAM_NEVER_ENDED = grace("D", beam="begin") + grace("E") + quarters("CDEF")


def inside_a_sixteenth_group() -> str:
    """A slashed single eighth between the first and second notes of a beamed sixteenth group (Op. 67's figure)."""
    notes = ET.fromstring(f"<m>{group('CDEF')}</m>")
    body = [ET.tostring(n, encoding="unicode") for n in notes]
    return body[0] + grace("A") + "".join(body[1:]) + quarters("CDE")


def labelled_bars(*bodies: str, font: str = "Leipzig", style: b.Style = b.Style()
                  ) -> tuple[list[list[str]], SlashCounts]:
    """Each bar's label tokens after drawing the part with training's Verovio setup in the given font and style."""
    piano = part(*bodies)
    tag_slashed_graces(piano)
    score = ET.fromstring('<score-partwise version="3.1"><part-list><score-part id="P1"><part-name>Piano</part-name>'
                          '</score-part></part-list></score-partwise>')
    piano.set("id", "P1")
    score.append(piano)
    tk = verovio.toolkit()
    tk.setOptions({"xmlIdSeed": 0})
    options = b.engraving_options
    with mock.patch.object(b, "engraving_options", lambda rng, wide=False: {**options(rng, wide), "font": font}):
        drawn = b.drawn_system(tk, ET.tostring(score, encoding="unicode", xml_declaration=True), random.Random(0),
                               style)
    labelled, counts = with_slashes_as_drawn(piano, drawn.svg)
    return bars_of(b.linearize(labelled)), counts


def bars_of(lmx: str) -> list[list[str]]:
    bars: list[list[str]] = []
    for token in lmx.split():
        if token == "measure":
            bars.append([])
        else:
            bars[-1].append(token)
    return bars


class DrawnSlashTest(unittest.TestCase):
    def test_slashes_follow_the_drawing_in_every_font_and_style(self):
        bodies = [FLAGGED_SINGLE, BEAMED_PAIR, BEAMED_32ND_RUN, BEAMED_CHORDS, inside_a_sixteenth_group(),
                  UNSLASHED_SINGLE, BEAM_NEVER_ENDED]
        drawn_slashes = [1, 0, 0, 0, 1, 0, 2]
        source_slashes = [1, 2, 3, 4, 1, 0, 2]
        styles = [b.Style(), b.Style(thick_beams=True), b.Style(thick_beams=True, round_heads=True),
                  b.Style(thick_beams=True, marks=True)]
        for font in b.FONTS:
            for style in styles:
                with self.subTest(font=font, style=style):
                    bars, counts = labelled_bars(*bodies, font=font, style=style)
                    self.assertEqual([bar.count("grace:slash") for bar in bars], drawn_slashes)
                    self.assertEqual([bar.count("grace") for bar in bars], [1, 2, 3, 4, 1, 1, 2])
                    self.assertEqual(counts, SlashCounts(dropped=sum(source_slashes) - sum(drawn_slashes), unseen=0))

    def test_a_slashed_grace_the_drawing_lacks_keeps_its_slash_and_is_counted(self):
        piano = part(FLAGGED_SINGLE)
        tag_slashed_graces(piano)
        empty = b'<svg xmlns="http://www.w3.org/2000/svg"/>'
        labelled, counts = with_slashes_as_drawn(piano, empty)
        self.assertEqual(counts, SlashCounts(dropped=0, unseen=1))
        self.assertIn("grace:slash", b.linearize(labelled).split())

    def test_the_label_part_is_left_as_it_was(self):
        piano = part(BEAMED_PAIR)
        tag_slashed_graces(piano)
        before = b.linearize(piano)
        with_slashes_as_drawn(piano, b'<svg xmlns="http://www.w3.org/2000/svg"/>')
        self.assertEqual(b.linearize(piano), before)


class TagTest(unittest.TestCase):
    def test_only_slashed_graces_are_tagged_each_once_with_unique_ids(self):
        piano = part(BEAMED_PAIR, UNSLASHED_SINGLE, FLAGGED_SINGLE)
        self.assertEqual(tag_slashed_graces(piano), 3)
        self.assertEqual(tag_slashed_graces(piano, "nw-slash-added-"), 0)
        ids = [n.get("id") for n in piano.iter("note") if n.get("id")]
        self.assertEqual(len(ids), 3)
        self.assertEqual(len(set(ids)), 3)

    def test_graces_added_later_take_their_own_prefix(self):
        piano = part(FLAGGED_SINGLE)
        tag_slashed_graces(piano)
        measure = piano.find("measure")
        measure.insert(1, ET.fromstring(grace("G")))
        self.assertEqual(tag_slashed_graces(piano, "nw-slash-added-"), 1)
        self.assertEqual(sorted(n.get("id") for n in piano.iter("note") if n.get("id")),
                         ["nw-slash-0", "nw-slash-added-0"])


if __name__ == "__main__":
    unittest.main()
