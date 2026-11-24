"""Tests for seq.bar_checks and the beam search charging them. Run from train/: python -m unittest test_bar_checks"""
from __future__ import annotations

import unittest
from fractions import Fraction

import torch

from seq.bar_checks import ReadingChecks, unmatched_tie, voices_outside
from seq.label_form import LabelForm
from seq.vocab import EOS
from test_beam import NO_MEMORY, Scripted

PLAIN = LabelForm()
TWO_FOUR, THREE_FOUR = Fraction(2), Fraction(3)


def outside(lmx: str, bar: Fraction | None = THREE_FOUR) -> int:
    return voices_outside(lmx.split(), bar, PLAIN)


def unmatched(lmx: str) -> int:
    return unmatched_tie(lmx.split())


class VoicesStayInTheBar(unittest.TestCase):
    def test_two_voices_that_fill_cost_nothing(self):
        self.assertEqual(outside("measure C5 voice:1 half dot staff:1 backup half dot C3 voice:5 half dot staff:2"), 0)

    def test_a_voice_running_past_the_bar_fails(self):
        self.assertEqual(outside("measure C5 voice:1 half dot staff:1 D5 quarter backup whole "
                                 "C3 voice:5 half dot staff:2"), 1)

    def test_a_voice_short_of_a_note_backing_up_the_whole_bar_starts_before_it(self):
        self.assertEqual(outside("measure C5 voice:1 half staff:1 backup half dot C3 voice:5 half dot staff:2"), 1)

    def test_a_voice_entering_late_is_inside_the_bar(self):
        self.assertEqual(outside("measure C5 voice:1 half dot staff:1 backup half E4 voice:2 half staff:1"), 0)

    def test_a_voice_ending_early_is_inside_the_bar(self):
        self.assertEqual(outside("measure C5 voice:1 half dot staff:1 backup half dot E4 voice:2 quarter staff:1"), 0)

    def test_a_bar_no_voice_fills_is_not_charged(self):
        """A pickup, or a short bar before a repeat, looks just like it."""
        self.assertEqual(outside("measure C5 voice:1 quarter staff:1 backup quarter C3 voice:5 quarter staff:2"), 0)

    def test_after_a_whole_bar_rest_the_backup_goes_back_a_whole_bar(self):
        lmx = "measure rest voice:1 rest:measure staff:1 backup half dot C3 voice:5 half dot staff:2"
        self.assertEqual(outside(lmx), 0)
        self.assertEqual(outside(lmx + " D3 quarter"), 1)

    def test_no_bar_in_force_checks_nothing(self):
        self.assertEqual(outside("measure C5 voice:1 whole staff:1 D5 whole", bar=None), 0)

    def test_a_time_signature_written_in_the_reading_sets_the_bar(self):
        self.assertEqual(outside("measure time beats:2 beat-type:4 C5 voice:1 half dot staff:1", bar=None), 1)
        self.assertEqual(outside("measure time beats:2 beat-type:4 C5 voice:1 half staff:1", bar=THREE_FOUR), 0)

    def test_a_meter_written_in_an_earlier_bar_holds_in_later_ones(self):
        self.assertEqual(outside("measure time beats:2 beat-type:4 C5 voice:1 half staff:1 "
                                 "measure C5 voice:1 half dot staff:1", bar=None), 1)

    def test_only_the_last_bar_is_checked(self):
        self.assertEqual(outside("measure C5 voice:1 whole staff:1 D5 whole measure C5 voice:1 half dot staff:1"), 0)

    def test_grace_notes_and_chord_members_take_no_time(self):
        self.assertEqual(outside("measure grace D5 voice:1 eighth staff:1 C5 half dot chord E5 half dot"), 0)

    def test_a_hidden_triplet_read_plain_is_no_failure(self):
        """As the page rules restore it: a voice that fills the bar confirms the meter (lmx_tuplets.imply_tuplets)."""
        plain = ("measure C5 voice:1 eighth staff:1 beam:begin D5 eighth E5 eighth beam:end "
                 "F5 eighth beam:begin G5 eighth A5 eighth beam:end backup half C3 voice:5 half staff:2")
        self.assertEqual(outside(plain, TWO_FOUR), 0)

    def test_a_tuplet_ratio_written_counts(self):
        self.assertEqual(outside("measure C5 voice:1 quarter 3in2 staff:1 D5 quarter 3in2 E5 quarter 3in2", TWO_FOUR), 0)


class TiesEndOnTheirPitch(unittest.TestCase):
    def test_a_tie_to_the_same_pitch_holds(self):
        self.assertEqual(unmatched("measure C5 half tied:start measure C5 half tied:stop"), 0)

    def test_a_tie_to_another_pitch_fails(self):
        self.assertEqual(unmatched("measure C5 half tied:start measure D5 half tied:stop"), 1)

    def test_a_stop_with_nothing_open_fails_after_the_first_bar(self):
        self.assertEqual(unmatched("measure C5 half measure C5 half tied:stop"), 1)

    def test_the_first_bar_may_close_ties_from_the_system_before(self):
        self.assertEqual(unmatched("measure C5 half tied:stop"), 0)

    def test_a_tie_within_a_bar_holds(self):
        self.assertEqual(unmatched("measure measure C5 quarter tied:start C5 quarter tied:stop"), 0)

    def test_each_open_tie_closes_once(self):
        two_open = "measure C5 half tied:start chord C5 half tied:start measure C5 half tied:stop"
        self.assertEqual(unmatched(two_open), 0)
        self.assertEqual(unmatched(two_open + " chord C5 half tied:stop"), 0)
        self.assertEqual(unmatched(two_open + " chord C5 half tied:stop D5 half C5 half tied:stop"), 1)

    def test_tied_chords_close_note_by_note(self):
        chord = "measure C4 half tied:start chord E4 half tied:start measure C4 half tied:stop chord E4 half tied:stop"
        self.assertEqual(unmatched(chord), 0)
        self.assertEqual(unmatched(chord.replace("chord E4 half tied:stop", "chord F4 half tied:stop")), 1)

    def test_a_note_both_ending_and_starting_a_tie_chain(self):
        self.assertEqual(unmatched("measure C5 half tied:start measure C5 whole tied:stop tied:start "
                                   "measure C5 half tied:stop"), 0)


NAMES = ["<pad>", "<bos>", "<eos>", "<unk>", "measure", "C4", "half", "quarter"]
MEASURE, C4, HALF, QUARTER = 4, 5, 6, 7
# A 2/4 bar: the model likes a half first (0.6), which then runs over with the quarter it must write after it.
OVERFULL_TRAP = {(): {MEASURE: 1.0}, (MEASURE,): {C4: 1.0}, (MEASURE, C4): {HALF: 0.6, QUARTER: 0.4},
                 (MEASURE, C4, HALF): {C4: 1.0}, (MEASURE, C4, QUARTER): {C4: 1.0},
                 (MEASURE, C4, HALF, C4): {QUARTER: 1.0}, (MEASURE, C4, QUARTER, C4): {QUARTER: 1.0}}


def checks(weight: float) -> ReadingChecks:
    return ReadingChecks(NAMES, PLAIN, TWO_FOUR, weight)


VOCAB_NAMES = ["<pad>", "<bos>", "<eos>", "<unk>"] + sorted(set(
    "measure C5 D5 C3 voice:1 voice:5 staff:1 staff:2 half quarter eighth dot 3in2 backup print-object:no rest "
    "beam:begin beam:end tied:start tied:stop".split()))
ID = {name: i for i, name in enumerate(VOCAB_NAMES)}


def charges(lmx: str, bar: Fraction = TWO_FOUR) -> list[float]:
    """What each token of a reading is charged, weight 1."""
    check = ReadingChecks(VOCAB_NAMES, PLAIN, bar, 1.0)
    ids = [ID[t] for t in lmx.split()] + [EOS]
    return [check.charge(ids[:k]) for k in range(1, len(ids) + 1)]


class ChargedAsWritten(unittest.TestCase):
    def test_a_voice_running_on_is_charged_once_past_three_halves_of_the_bar(self):
        lmx = "measure " + " ".join(["print-object:no rest quarter"] * 5)
        paid = charges(lmx)
        past = lmx.split().index("quarter") + 3 * 3  # the fourth quarter: 4 quarters in a bar of 2, over 3/2 of it
        self.assertEqual([k for k, c in enumerate(paid) if c], [past])
        self.assertEqual(sum(paid), 1)

    def test_a_voice_running_on_pays_again_for_each_further_bar(self):
        paid = charges("measure " + " ".join(["print-object:no rest quarter"] * 9))
        self.assertEqual(sum(paid), 3)  # past 3, 5 and 7 quarters of a bar of 2

    def test_a_voice_over_the_bar_is_settled_by_the_backup_after_it(self):
        """So a branch cannot put the charge off by starting one voice after another (spec 4, 000145/s0)."""
        over = "C5 voice:1 half staff:1 D5 quarter backup half dot"
        lmx = "measure " + " ".join([over] * 3)
        paid = charges(lmx)
        tokens = lmx.split()
        backups = [k for k, t in enumerate(tokens) if t == "backup"]
        self.assertEqual([k for k, c in enumerate(paid) if c], backups)

    def test_a_voice_just_over_is_charged_when_the_bar_ends(self):
        paid = charges("measure C5 voice:1 half staff:1 D5 quarter")
        self.assertEqual(sum(paid), 1)
        self.assertEqual(paid[-1], 1)

    def test_a_hidden_triplet_read_plain_is_never_charged_on_the_way(self):
        plain = ("measure C5 voice:1 eighth staff:1 beam:begin D5 eighth C5 eighth beam:end "
                 "D5 eighth beam:begin C5 eighth D5 eighth beam:end backup half C3 voice:5 half staff:2")
        self.assertEqual(charges(plain), [0.0] * (len(plain.split()) + 1))

    def test_each_failure_is_charged_once_over_a_reading(self):
        lmx = ("measure C5 voice:1 half staff:1 D5 half D5 quarter tied:start measure D5 quarter tied:stop "
               "C5 quarter tied:stop")
        self.assertEqual(sum(charges(lmx)), 1 + 1)  # the first bar runs over (hopeless), the second tie stop is open


class BeamWithChecks(unittest.TestCase):
    def read(self, check: ReadingChecks | None) -> list[int]:
        return Scripted(OVERFULL_TRAP).beam_readings(*NO_MEMORY, None, [], 2, check)[0]

    def test_without_checks_the_likelier_bar_running_over_wins(self):
        self.assertEqual(self.read(None), [MEASURE, C4, HALF, C4, QUARTER, EOS])

    def test_with_checks_the_bar_inside_its_length_wins(self):
        self.assertEqual(self.read(checks(5.0)), [MEASURE, C4, QUARTER, C4, QUARTER, EOS])

    def test_a_small_weight_leaves_a_confident_reading_alone(self):
        self.assertEqual(self.read(checks(0.1)), [MEASURE, C4, HALF, C4, QUARTER, EOS])

    def test_only_the_token_that_completes_a_failure_is_charged(self):
        check = checks(5.0)
        self.assertEqual(check.charge([MEASURE, C4, HALF, C4]), 0.0)
        self.assertEqual(check.charge([MEASURE, C4, HALF, C4, QUARTER]), 0.0)
        self.assertEqual(check.charge([MEASURE, C4, HALF, C4, QUARTER, EOS]), 5.0)
        self.assertEqual(check.charge([MEASURE, C4, HALF, C4, QUARTER, MEASURE]), 5.0)

    def test_greedy_decoding_refuses_checks(self):
        model = Scripted(OVERFULL_TRAP)
        model.encode = lambda images, widths: NO_MEMORY
        with self.assertRaises(ValueError):
            model.generate(torch.zeros(1), torch.zeros(1), checks=[checks(5.0)])


if __name__ == "__main__":
    unittest.main()
