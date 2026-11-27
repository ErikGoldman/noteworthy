import unittest

from seq.label_form import LabelForm
from seq.neutral_arcs import with_arc_kinds, with_neutral_starts

TIE = "measure C4 voice:1 half stem:up staff:1 tied:start C4 half tied:stop"
SLUR = "measure C4 voice:1 quarter stem:up staff:1 slur:start D4 quarter E4 half slur:stop"


class NeutralArcs(unittest.TestCase):
    def test_a_closed_arc_starts_neutral_and_reads_back_as_its_stop_says(self):
        for lmx in (TIE, SLUR):
            neutral = with_neutral_starts(lmx)
            self.assertNotIn("tied:start", neutral.split())
            self.assertNotIn("slur:start", neutral.split())
            self.assertEqual(with_arc_kinds(neutral), (lmx, 0))

    def test_an_arc_open_at_the_edge_keeps_its_kind(self):
        open_tie = "measure C4 voice:1 whole stem:up staff:1 tied:start"
        self.assertEqual(with_neutral_starts(open_tie), open_tie)

    def test_a_slur_between_equal_pitches_stays_a_slur(self):
        lmx = "measure C4 voice:1 half stem:up staff:1 slur:start C4 half slur:stop"
        self.assertEqual(with_arc_kinds(with_neutral_starts(lmx))[0], lmx)

    def test_a_tie_and_a_slur_from_one_note(self):
        lmx = ("measure C4 voice:1 quarter stem:up staff:1 tied:start slur:start C4 quarter tied:stop D4 quarter "
               "E4 quarter slur:stop")
        self.assertEqual(with_neutral_starts(lmx).split().count("arc:start"), 2)
        self.assertEqual(with_arc_kinds(with_neutral_starts(lmx)), (lmx, 0))

    def test_a_slur_stop_does_not_take_the_start_a_later_tie_needs(self):
        lmx = ("measure C4 voice:1 quarter stem:up staff:1 tied:start D4 quarter slur:start C4 quarter tied:stop slur:stop "
               "measure")
        self.assertEqual(with_arc_kinds(with_neutral_starts(lmx)), (lmx, 0))

    def test_a_tie_closes_on_its_staff_and_pitch(self):
        lmx = ("measure C4 voice:1 half stem:up staff:1 tied:start backup half C4 voice:5 half staff:2 "
               "measure C4 voice:1 half staff:1 tied:stop")
        neutral = with_neutral_starts(lmx)
        self.assertIn("arc:start", neutral.split())
        self.assertEqual(with_arc_kinds(neutral), (lmx, 0))

    def test_a_neutral_start_nothing_closes_is_read_as_a_slur_and_counted(self):
        self.assertEqual(with_arc_kinds("measure C4 voice:1 whole staff:1 arc:start"),
                         ("measure C4 voice:1 whole staff:1 slur:start", 1))

    def test_the_label_form_round_trip(self):
        form = LabelForm(neutral_arcs=True)
        self.assertEqual(form.reading(form.label(SLUR)), SLUR)
        self.assertEqual(LabelForm.from_options(form.options()), form)


if __name__ == "__main__":
    unittest.main()
