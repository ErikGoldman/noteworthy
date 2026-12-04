"""Tests for hidden tuplet spellings scored as equal (hidden_tuplets.py) on built pages: kern gold through converter21,
the reading as the reader writes MusicXML. Run from eval/ in .venv-musicdiff:
../.venv-musicdiff/bin/python -m unittest test_hidden_tuplets"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from omr_ned import Options, authors_metric, compare_parsed

METRIC = authors_metric()
SIXTEENTHS = ["c", "e", "g", "cc", "g", "e", "d", "f", "a", "dd", "a", "f"]   # two beats of six
STEPS = {"c": ("C", 4), "d": ("D", 4), "e": ("E", 4), "f": ("F", 4), "g": ("G", 4), "a": ("A", 4), "cc": ("C", 5), "dd": ("D", 5)}


def gold_kern(second_beam_broken: bool = True, recip: str = "24") -> str:
    """A 2/4 bar of two beats, each six notes of `recip` under one beam, the second beam broken 3+3 or not (Heller Op. 45
    p019 or Op. 38 p006 bar 23), the tuplet number hidden (*Xtuplet); converter21 reads each beat as one 6:4."""
    beams = ["LL", "", "J", "L", "", "JJ"] if second_beam_broken else ["LL", "", "", "", "", "JJ"]
    lines = [f"{recip}{pitch}{beams[i % 6]}" for i, pitch in enumerate(SIXTEENTHS)]
    return "\n".join(["**kern", "*clefG2", "*M2/4", "*Xtuplet", "=1", *lines, "=2", "2r", "*-", ""])


def reading(groups_of: int = 3, number: str = "none", bracket: str = "no", second_beam_broken: bool = True,
            first_beam_broken: bool = False, pitches: list[str] = SIXTEENTHS, tuplets: bool = True) -> str:
    """The same bar as the reader writes it: sixteenths in tuplets of `groups_of` (3:2 or 6:4), each tuplet's number
    shown or not (show-number), beams as given; or plain sixteenths with no tuplet (eight fill the bar)."""
    notes = []
    for i, pitch in enumerate(pitches):
        step, octave = STEPS[pitch]
        k = i % 6
        primary = ("begin" if k in (0, 3) else "end" if k in (2, 5) else "continue") if first_beam_broken \
            else ("begin" if k == 0 else "end" if k == 5 else "continue")
        secondary = ("begin" if k in (0, 3) else "end" if k in (2, 5) else "continue") if second_beam_broken else primary
        modification, notation = "", ""
        if tuplets:
            actual, normal = (3, 2) if groups_of == 3 else (6, 4)
            modification = f"<time-modification><actual-notes>{actual}</actual-notes><normal-notes>{normal}</normal-notes></time-modification>"
            if i % groups_of == 0:
                notation = f'<notations><tuplet type="start" bracket="{bracket}" show-number="{number}"/></notations>'
            elif i % groups_of == groups_of - 1:
                notation = '<notations><tuplet type="stop"/></notations>'
        duration = 2 if tuplets else 3
        notes.append(f"<note><pitch><step>{step}</step><octave>{octave}</octave></pitch><duration>{duration}</duration>"
                     f"<voice>1</voice><type>16th</type>{modification}<beam number=\"1\">{primary}</beam>"
                     f"<beam number=\"2\">{secondary}</beam>{notation}</note>")
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<score-partwise version="3.1"><part-list><score-part id="P1"><part-name>P</part-name></score-part></part-list>
<part id="P1"><measure number="1"><attributes><divisions>12</divisions><time><beats>2</beats><beat-type>4</beat-type></time>
<clef><sign>G</sign><line>2</line></clef></attributes>{''.join(notes)}</measure>
<measure number="2"><note><rest/><duration>24</duration><voice>1</voice><type>half</type></note></measure></part></score-partwise>"""


class HiddenTupletSpellings(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.pred, self.gold = Path(self.folder.name) / "x.musicxml", Path(self.folder.name) / "x.krn"

    def tearDown(self):
        self.folder.cleanup()

    def score(self, pred: str, gold: str, rule: bool = True):
        self.pred.write_text(pred)
        self.gold.write_text(gold)
        return compare_parsed(METRIC, self.pred, self.gold, Options(hidden_tuplet_spellings_alike=rule))

    def assert_untouched(self, pred: str, gold: str):
        """The rule takes no group: the score is the scorer's as before, and charged."""
        with_rule, without = self.score(pred, gold), self.score(pred, gold, rule=False)
        self.assertEqual(with_rule.hidden_tuplet_spellings_equal, 0)
        self.assertEqual(with_rule.score, without.score)
        self.assertGreater(with_rule.score, 0)

    def test_heller_two_hidden_triplets_against_a_hidden_sextuplet_beams_3_3(self):
        self.assertGreater(self.score(reading(), gold_kern(), rule=False).score, 0)
        result = self.score(reading(), gold_kern())
        self.assertEqual((result.score, result.hidden_tuplet_spellings_equal), (0, 2))

    def test_op38_two_hidden_triplets_against_a_hidden_sextuplet_under_one_beam(self):
        pred, gold = reading(second_beam_broken=False), gold_kern(second_beam_broken=False)
        self.assertGreater(self.score(pred, gold, rule=False).score, 0)
        self.assertEqual(self.score(pred, gold).score, 0)

    def test_a_hidden_sextuplet_read_as_one_is_equal_already(self):
        result = self.score(reading(groups_of=6), gold_kern())
        self.assertEqual((result.score, result.hidden_tuplet_spellings_equal), (0, 0))

    def test_a_shown_number_against_a_hidden_one_stays_charged(self):
        self.assert_untouched(reading(number="actual"), gold_kern())

    def test_a_bracket_drawn_on_hidden_triplets_stays_charged(self):
        self.assert_untouched(reading(bracket="yes"), gold_kern())

    def test_different_notes_stay_charged(self):
        """One pitch misread in each beat: the onsets and lengths agree, the notes do not."""
        misread = [{2: "a", 8: "g"}.get(i, pitch) for i, pitch in enumerate(SIXTEENTHS)]
        self.assert_untouched(reading(pitches=misread), gold_kern())

    def test_different_lengths_stay_charged(self):
        """Plain sixteenths, four to a beat, against the hidden sextuplet: the first notes start alike, the rest do not."""
        self.assert_untouched(reading(tuplets=False, pitches=SIXTEENTHS[:8]), gold_kern())

    def test_a_beam_difference_stays_charged_and_only_the_tuplet_types_are_forgiven(self):
        pred, gold = reading(first_beam_broken=True), gold_kern()
        with_rule, without = self.score(pred, gold), self.score(pred, gold, rule=False)
        self.assertEqual(with_rule.hidden_tuplet_spellings_equal, 2)
        self.assertGreater(with_rule.score, 0)
        self.assertLess(with_rule.score, without.score)
        self.assertEqual(with_rule.score, self.score(reading(groups_of=6, first_beam_broken=True), gold).score)


if __name__ == "__main__":
    unittest.main()
