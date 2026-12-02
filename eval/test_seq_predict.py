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


if __name__ == "__main__":
    unittest.main()
