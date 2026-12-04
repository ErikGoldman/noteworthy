"""Tests for seq.v_accents. Run from train/: python -m unittest test_v_accents"""
from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET

from build_seq_dataset import linearize
from seq.v_accents import V_ACCENT_DRAWINGS, strong_accents_below, strong_accents_below_in_dotted_rows


def quarter(step: str, stem: str, voice: int = 1, staff: int = 1, mark: str = "strong-accent") -> str:
    return (f"<note><pitch><step>{step}</step><octave>4</octave></pitch><duration>1</duration><voice>{voice}</voice>"
            f"<type>quarter</type><stem>{stem}</stem><staff>{staff}</staff>"
            f"<notations><articulations><{mark}/></articulations></notations></note>")


def eighth(step: str, stem: str, beam: str | None, marks: tuple[str, ...] = (), chord: bool = False, voice: int = 1,
           rest: bool = False) -> str:
    """An eighth note (or rest) of staff 1 with beam-1 state `beam` (begin, continue, end; None: unbeamed)."""
    sound = "<rest/>" if rest else f"<pitch><step>{step}</step><octave>4</octave></pitch>"
    arts = "".join(f"<{m}/>" for m in marks)
    return (f"<note>{'<chord/>' if chord else ''}{sound}<duration>1</duration><voice>{voice}</voice><type>eighth</type>"
            f"{'' if rest else f'<stem>{stem}</stem>'}<staff>1</staff>"
            f"{f'<beam number=\"1\">{beam}</beam>' if beam else ''}"
            f"{f'<notations><articulations>{arts}</articulations></notations>' if arts else ''}</note>")


def grace(step: str) -> str:
    return (f"<note><grace/><pitch><step>{step}</step><octave>5</octave></pitch><voice>1</voice><type>eighth</type>"
            "<stem>up</stem><staff>1</staff></note>")


def part(body: str) -> ET.Element:
    return ET.fromstring(
        '<part><measure number="1"><attributes><divisions>1</divisions><key><fifths>0</fifths></key>'
        '<time><beats>4</beats><beat-type>4</beat-type></time><staves>2</staves>'
        '<clef number="1"><sign>G</sign><line>2</line></clef><clef number="2"><sign>F</sign><line>4</line></clef>'
        f'</attributes>{body}<backup><duration>4</duration></backup>'
        '<note><rest measure="yes"/><duration>4</duration><voice>5</voice><staff>2</staff></note></measure></part>')


def placements(p: ET.Element) -> list[str | None]:
    return [m.get("placement") for m in p.iter("strong-accent")]


class VAccentsTest(unittest.TestCase):
    def test_stem_up_strong_accents_go_below(self):
        p = part(quarter("C", "up") + quarter("D", "down") + quarter("E", "up") + quarter("F", "up", mark="accent"))
        self.assertEqual(strong_accents_below(p), 2)
        self.assertEqual(placements(p), ["below", None, "below"])

    def test_with_a_second_voice_on_the_staff_the_voice_decides(self):
        p = part(quarter("C", "up") * 4 + "<backup><duration>4</duration></backup>" + quarter("A", "down", voice=2) * 4)
        self.assertEqual(strong_accents_below(p), 0)
        self.assertEqual(set(placements(p)), {None})

    def test_a_second_voice_on_the_other_staff_does_not_count(self):
        p = part(quarter("C", "up") * 4 + "<backup><duration>4</duration></backup>" + quarter("A", "down", 2, 2) * 4)
        self.assertEqual(strong_accents_below(p), 4)

    def test_a_part_without_one_is_unchanged(self):
        p = part(quarter("C", "down") * 4)
        before = ET.tostring(p)
        self.assertEqual(strong_accents_below(p), 0)
        self.assertEqual(ET.tostring(p), before)

    def test_the_label_does_not_change(self):
        p = part(quarter("C", "up") * 4)
        before = linearize(p)
        strong_accents_below(p)
        self.assertIn("strong-accent", before)
        self.assertEqual(linearize(p), before)


def staccatos(p: ET.Element) -> list[int]:
    """Each note's staccato count, in order (the bass's measure rest last)."""
    return [len(n.findall("notations/articulations/staccato")) for n in p.iter("note")]


# Staff 1's notes: a beamed row of three with a V on its middle note, a beamed row of three without one, a lone V.
ROW_WITH_V = eighth("C", "up", "begin") + eighth("D", "up", "continue", ("strong-accent",)) + eighth("E", "up", "end")
ROW_WITHOUT_V = eighth("F", "up", "begin") + eighth("G", "up", "continue") + eighth("A", "up", "end")
LONE_V = eighth("B", "up", None, ("strong-accent",))


class DottedRowsTest(unittest.TestCase):
    def test_every_note_of_a_v_row_is_dotted_and_no_other(self):
        p = part(ROW_WITH_V + ROW_WITHOUT_V + LONE_V)
        self.assertEqual(strong_accents_below_in_dotted_rows(p), 2)
        self.assertEqual(placements(p), ["below", "below"])
        self.assertEqual(staccatos(p), [1, 1, 1, 0, 0, 0, 0, 0])

    def test_the_label_dots_exactly_the_drawn_notes(self):
        p = part(ROW_WITH_V + ROW_WITHOUT_V + LONE_V)
        plain = part(ROW_WITH_V + ROW_WITHOUT_V + LONE_V)
        strong_accents_below(plain)
        strong_accents_below_in_dotted_rows(p)
        drawn = sum(staccatos(p))
        self.assertEqual(linearize(p).split().count("staccato"), drawn)
        self.assertEqual(linearize(plain).split().count("staccato"), 0)
        self.assertEqual(len(linearize(p).split()), len(linearize(plain).split()) + drawn)

    def test_chords_rests_graces_and_existing_dots(self):
        row = (eighth("C", "up", "begin") + eighth("E", "up", None, ("strong-accent",), chord=True)
               + grace("F") + eighth("", "up", "continue", rest=True) + eighth("G", "up", "continue", ("staccatissimo",))
               + eighth("A", "up", "end", ("staccato",)))
        p = part(row + eighth("B", "up", None) * 3)
        self.assertEqual(strong_accents_below_in_dotted_rows(p), 1)
        # A chord's strong accent on a member makes it a V, and the dot goes on its first head only; the grace, the
        # rest and the notes already dotted get none.
        self.assertEqual(staccatos(p), [1, 0, 0, 0, 0, 1, 0, 0, 0, 0])

    def test_a_v_note_outside_any_group_is_left_as_plain_draws_it(self):
        p, plain = part(LONE_V + ROW_WITHOUT_V), part(LONE_V + ROW_WITHOUT_V)
        strong_accents_below_in_dotted_rows(p)
        strong_accents_below(plain)
        self.assertEqual(ET.tostring(p), ET.tostring(plain))

    def test_a_stem_down_strong_accent_does_not_dot_its_row(self):
        row = eighth("C", "down", "begin") + eighth("D", "down", "continue", ("strong-accent",)) + eighth("E", "down", "end")
        p = part(row + eighth("B", "up", None))
        before = ET.tostring(p)
        self.assertEqual(strong_accents_below_in_dotted_rows(p), 0)
        self.assertEqual(ET.tostring(p), before)

    def test_with_a_second_voice_on_the_staff_nothing_is_dotted(self):
        p = part(ROW_WITH_V + "<backup><duration>3</duration></backup>" + eighth("A", "down", None, voice=2) * 3)
        before = ET.tostring(p)
        self.assertEqual(strong_accents_below_in_dotted_rows(p), 0)
        self.assertEqual(ET.tostring(p), before)

    def test_the_default_drawing_is_plain_2_1(self):
        self.assertIs(V_ACCENT_DRAWINGS["plain"], strong_accents_below)
        for body in (ROW_WITH_V + ROW_WITHOUT_V + LONE_V, quarter("C", "up") * 4):
            p, q = part(body), part(body)
            V_ACCENT_DRAWINGS["plain"](p)
            strong_accents_below(q)
            self.assertEqual(ET.tostring(p), ET.tostring(q))
            self.assertEqual(sum(staccatos(p)), 0)


if __name__ == "__main__":
    unittest.main()
