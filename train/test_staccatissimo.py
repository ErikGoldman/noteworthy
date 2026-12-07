"""Tests for seq.staccatissimo and build_seq_dataset's --staccatissimo labels. Run from train/:
python -m unittest test_staccatissimo"""
from __future__ import annotations

import random
import re
import unittest
import xml.etree.ElementTree as ET

from lxml import etree

from build_seq_dataset import linearize
from seq import staccatissimo
from seq.vocab import Vocab
from train_seq import VOCABULARY


def note(step: str, marks: tuple[str, ...] = (), chord: bool = False, slur: bool = False) -> str:
    arts = "".join(f"<{m}/>" for m in marks)
    notations = (f"<notations>{'<slur type=\"start\" number=\"1\"/>' if slur else ''}"
                 f"{f'<articulations>{arts}</articulations>' if arts else ''}</notations>") if arts or slur else ""
    return (f"<note>{'<chord/>' if chord else ''}<pitch><step>{step}</step><octave>4</octave></pitch>"
            f"<duration>1</duration><voice>1</voice><type>quarter</type><stem>up</stem><staff>1</staff>{notations}</note>")


def part(body: str) -> ET.Element:
    return ET.fromstring(
        '<part><measure number="1"><attributes><divisions>1</divisions><key><fifths>0</fifths></key>'
        '<time><beats>4</beats><beat-type>4</beat-type></time><staves>2</staves>'
        '<clef number="1"><sign>G</sign><line>2</line></clef><clef number="2"><sign>F</sign><line>4</line></clef>'
        f'</attributes>{body}<backup><duration>4</duration></backup>'
        '<note><rest measure="yes"/><duration>4</duration><voice>5</voice><staff>2</staff></note></measure></part>')


def tokens_of(lmx: str, step: str) -> list[str]:
    """The tokens from the first note of `step` to the next pitch."""
    tokens = lmx.split()
    start = tokens.index(f"{step}4")
    end = next((i for i in range(start + 1, len(tokens)) if tokens[i][:1] in "ABCDEFG" and tokens[i][1:].isdigit()),
               len(tokens))
    return tokens[start:end]


class Labels(unittest.TestCase):
    def test_without_the_option_the_stroke_is_labelled_as_nothing(self):
        self.assertNotIn("staccatissimo", linearize(part(note("C", ("staccatissimo",)) + note("D") * 3)).split())

    def test_with_it_the_marked_note_carries_the_token(self):
        lmx = linearize(part(note("C", ("staccatissimo",)) + note("D") * 3), with_staccatissimo=True)
        self.assertEqual(tokens_of(lmx, "C"), ["C4", "voice:1", "quarter", "stem:up", "staff:1", "staccatissimo"])
        self.assertEqual(lmx.split().count("staccatissimo"), 1)

    def test_the_token_goes_after_slur_and_staccato_and_before_accent(self):
        lmx = linearize(part(note("C", ("accent", "staccatissimo", "staccato"), slur=True) + note("D") * 3),
                        with_staccatissimo=True)
        self.assertEqual(tokens_of(lmx, "C")[-4:], ["slur:start", "staccato", "staccatissimo", "accent"])

    def test_a_chord_member_carries_its_own(self):
        lmx = linearize(part(note("C") + note("E", ("staccatissimo",), chord=True) + note("D") * 3),
                        with_staccatissimo=True)
        self.assertNotIn("staccatissimo", tokens_of(lmx, "C"))
        self.assertIn("staccatissimo", tokens_of(lmx, "E"))

    def test_the_option_adds_the_token_and_changes_nothing_else(self):
        p = part(note("C", ("staccatissimo",)) + note("D", ("staccato",)) + note("E", ("staccatissimo", "tenuto"))
                 + note("F"))
        plain, marked = linearize(p).split(), linearize(p, with_staccatissimo=True).split()
        self.assertEqual([t for t in marked if t != "staccatissimo"], plain)
        self.assertEqual(marked.count("staccatissimo"), 2)

    def test_the_token_is_in_the_vocabulary_after_every_older_token(self):
        tokens = Vocab.load(VOCABULARY).tokens
        self.assertEqual(tokens[-1], staccatissimo.TOKEN)
        self.assertIn("arc:start", tokens[:-1])


class Output(unittest.TestCase):
    ROOTS = {"quarter", "eighth"}

    def test_the_token_belongs_to_the_root_before_it(self):
        terminals = "measure C4 quarter staccatissimo D4 eighth E4 eighth staccato staccatissimo".split()
        self.assertEqual(staccatissimo.marked_roots(terminals, self.ROOTS), {3, 8})

    def test_a_token_before_any_root_is_dropped(self):
        self.assertEqual(staccatissimo.marked_roots("measure staccatissimo C4 quarter".split(), self.ROOTS), set())

    def test_mark_makes_what_is_missing_and_never_doubles(self):
        n = ET.fromstring("<note><type>quarter</type></note>")
        staccatissimo.mark(n)
        staccatissimo.mark(n)
        self.assertEqual(len(n.findall("notations/articulations/staccatissimo")), 1)

    def test_mark_joins_the_notes_articulations(self):
        n = ET.fromstring("<note><notations><articulations><accent/></articulations></notations></note>")
        staccatissimo.mark(n)
        self.assertEqual([a.tag for a in n.find("notations/articulations")], ["accent", "staccatissimo"])


SVG = ('<svg xmlns="http://www.w3.org/2000/svg"><defs>'
       '<g id="E4A8-x1"><path transform="scale(1,-1)" d="M1 287L45 0L89 287z"/></g>'
       '<g id="E4A9-x1"><path transform="scale(1,-1)" d="M1 -287L45 0L89 -287z"/></g>'
       '<g id="E0A4-x1"><path transform="scale(1,-1)" d="M0 0L10 10z"/></g></defs></svg>')


def transforms(svg: bytes) -> dict[str, str]:
    root = etree.fromstring(svg)
    return {g.get("id"): g.find("{http://www.w3.org/2000/svg}path").get("transform")
            for g in root.iter("{http://www.w3.org/2000/svg}g")}


def mapped(transform: str, x: float, y: float) -> tuple[float, float]:
    """Where `translate(a,0) scale(sx,sy) translate(-a,0)` takes the point."""
    a, sx, sy, _ = map(float, re.match(r"translate\(([-\d.]+),0\) scale\(([-\d.]+),([-\d.]+)\) translate\(([-\d.]+),0\)",
                                       transform).groups())
    return a + sx * (x - a), sy * y


class PrintStrokes(unittest.TestCase):
    def test_both_wedges_become_short_thin_strokes_and_nothing_else_changes(self):
        for seed in range(20):
            t = transforms(staccatissimo.as_print_strokes(SVG.encode(), "Bravura", random.Random(seed)))
            self.assertEqual(t["E0A4-x1"], "scale(1,-1)")
            left, width, height = staccatissimo.glyph_box("Bravura", "E4A8")
            for code in ("E4A8-x1", "E4A9-x1"):
                (x0, _), (x1, _) = mapped(t[code], left, 0), mapped(t[code], left + width, 0)
                _, tip = mapped(t[code], left + width / 2, height if code.startswith("E4A8") else -height)
                low, high = staccatissimo.PRINT_STROKE_HEIGHT
                self.assertTrue(low <= abs(tip) / staccatissimo.GLYPH_UNITS_PER_INTERLINE <= high)
                self.assertLessEqual((x1 - x0) / staccatissimo.GLYPH_UNITS_PER_INTERLINE,
                                     staccatissimo.PRINT_STROKE_WIDTH[1] + 1e-6)

    def test_the_end_at_the_note_keeps_its_place(self):
        t = transforms(staccatissimo.as_print_strokes(SVG.encode(), "Leipzig", random.Random(0)))
        left, width, _ = staccatissimo.glyph_box("Leipzig", "E4A8")
        for code in ("E4A8-x1", "E4A9-x1"):
            self.assertEqual(mapped(t[code], left + width / 2, 0), (left + width / 2, 0))

    def test_every_training_font_has_both_wedges(self):
        from omr.render import FONTS
        for font in FONTS:
            for code in staccatissimo.WEDGES:
                self.assertGreater(staccatissimo.glyph_box(font, code)[2], 0)


if __name__ == "__main__":
    unittest.main()
