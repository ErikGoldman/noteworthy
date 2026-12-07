"""Tests for seq_predict's beam mends. Run from eval/: python -m unittest test_seq_predict"""
from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET

from seq_predict import CLOSED_UNOPENED, DROPPED_OPEN, IGNORED_ON_CHORD_OR_REST, BeamMend, Delinearizer, delinearized

HEAD = "measure clef:G2 staff:1 "


def plain_musicxml(lmx: str) -> str:
    """The same text through OLiMPiC's own delinearizer, for comparison."""
    d = Delinearizer(errout=None)
    d.process_text(lmx)
    return ET.tostring(d.part_element, encoding="unicode")


class BeamMends(unittest.TestCase):
    def test_balanced_beams_mend_nothing(self):
        _, mends = delinearized(HEAD + "C4 eighth stem:up beam:begin D4 eighth beam:end E4 quarter F4 half")
        self.assertEqual(mends, [])

    def test_beam_left_open_at_the_barline(self):
        _, mends = delinearized(HEAD + "C4 eighth stem:up beam:begin D4 eighth E4 quarter F4 half "
                                       "measure G4 whole")
        self.assertEqual(mends, [BeamMend(0, DROPPED_OPEN, False)])

    def test_beam_left_open_at_the_last_measure(self):
        _, mends = delinearized(HEAD + "C4 eighth stem:up beam:begin D4 eighth E4 quarter F4 half")
        self.assertEqual(mends, [BeamMend(0, DROPPED_OPEN, False)])

    def test_beam_left_open_at_a_backup(self):
        _, mends = delinearized(HEAD + "C4 eighth voice:1 stem:up beam:begin D4 eighth E4 quarter F4 half "
                                       "backup whole C4 voice:2 whole stem:down")
        self.assertEqual(mends, [BeamMend(0, DROPPED_OPEN, False)])

    def test_a_close_with_nothing_open(self):
        _, mends = delinearized(HEAD + "C4 eighth stem:up beam:begin D4 eighth beam:end E4 eighth beam:end "
                                       "F4 eighth G4 half")
        self.assertEqual(mends, [BeamMend(0, CLOSED_UNOPENED, False)])

    def test_grace_notes_counted_apart(self):
        _, mends = delinearized(HEAD + "grace C5 eighth stem:up beam:begin C4 quarter D4 quarter E4 half")
        self.assertEqual(mends, [BeamMend(0, DROPPED_OPEN, True)])

    def test_beam_tokens_on_a_chord_member(self):
        _, mends = delinearized(HEAD + "C4 eighth stem:up beam:begin chord E4 eighth beam:begin D4 eighth beam:end "
                                       "F4 quarter G4 half")
        self.assertEqual(mends, [BeamMend(0, IGNORED_ON_CHORD_OR_REST, False)])

    def test_the_written_beams_are_unchanged(self):
        """Counting must not change what the delinearizer writes."""
        lmx = HEAD + "C4 eighth stem:up beam:begin D4 eighth beam:end E4 eighth beam:end F4 eighth G4 half"
        ours = ET.fromstring(delinearized(lmx)[0]).find("part")
        theirs = ET.fromstring(plain_musicxml(lmx))
        self.assertEqual([b.text for b in ours.iter("beam")], [b.text for b in theirs.iter("beam")])


def marked_pitches(lmx: str) -> list[str]:
    """Step and octave of each note delinearized() writes a staccatissimo on, in order."""
    part = ET.fromstring(delinearized(lmx)[0]).find("part")
    return [n.findtext("pitch/step") + n.findtext("pitch/octave") for n in part.iter("note")
            if n.find("notations/articulations/staccatissimo") is not None]


class Staccatissimo(unittest.TestCase):
    def test_the_token_marks_the_note_it_follows(self):
        self.assertEqual(marked_pitches(HEAD + "C4 quarter stem:up staccatissimo D4 quarter E4 half"), ["C4"])

    def test_beside_other_articulations(self):
        lmx = HEAD + "C4 quarter stem:up staccato staccatissimo accent D4 quarter E4 half"
        part = ET.fromstring(delinearized(lmx)[0]).find("part")
        self.assertEqual([a.tag for a in part.find("measure/note/notations/articulations")],
                         ["accent", "staccato", "staccatissimo"])

    def test_a_chord_member_and_a_note_in_a_later_measure(self):
        lmx = (HEAD + "C4 quarter stem:up chord E4 quarter staccatissimo D4 quarter E4 half "
               "measure G4 whole staccatissimo")
        self.assertEqual(marked_pitches(lmx), ["E4", "G4"])

    def test_after_a_backup_the_count_still_holds(self):
        lmx = (HEAD + "C4 half voice:1 stem:up D4 half backup whole A3 voice:2 half stem:down staccatissimo "
               "B3 half")
        self.assertEqual(marked_pitches(lmx), ["A3"])

    def test_without_the_token_the_output_is_unchanged(self):
        lmx = HEAD + "C4 quarter stem:up staccato D4 quarter accent E4 half"
        ours = ET.fromstring(delinearized(lmx)[0]).find("part")
        theirs = ET.fromstring(plain_musicxml(lmx))
        self.assertEqual([ET.tostring(n) for n in ours.iter("note")], [ET.tostring(n) for n in theirs.iter("note")])


if __name__ == "__main__":
    unittest.main()
