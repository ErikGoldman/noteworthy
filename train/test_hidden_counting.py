import unittest
from fractions import Fraction

from seq.hidden_counting import CountingTally, counted_tuplets, fillings, timed_notes
from seq.lmx_tuplets import measures_of

TWO_FOUR = "measure time beats:2 beat-type:4 clef:G2 staff:1 "
THREE_FOUR = "measure time beats:3 beat-type:4 clef:G2 staff:1 "


def notes(*lengths: str) -> str:
    return " ".join(f"{pitch} {length}" for pitch, length in zip("C4 D4 E4 F4 G4 A4 B4".split(), lengths))


class SingleFilling(unittest.TestCase):
    # Six plain eighths in 2/4 fill the bar only as two triplets.
    READ = TWO_FOUR + notes(*["eighth"] * 6)

    def test_the_only_filling_is_written(self):
        tally = CountingTally()
        counted = counted_tuplets(self.READ, tally=tally)
        self.assertEqual(counted.split().count("3in2"), 6)
        self.assertEqual(sum(v.total() for v in measures_of(counted.split())[0]), Fraction(2))
        self.assertEqual((tally["filled"], tally["runs marked"]), (1, 2))


class SeveralFillings(unittest.TestCase):
    # A quarter and five eighths in 3/4 fill the bar with a triplet on the 2nd-4th notes or on the 4th-6th.
    READ = THREE_FOUR + "C4 quarter " + notes(*["eighth"] * 5)

    def test_both_fillings_are_found(self):
        tokens = self.READ.split()
        voice = measures_of(tokens)[0][0]
        found, capped = fillings(timed_notes(voice, tokens), voice.start, Fraction(3))
        self.assertEqual(sorted(found), [((1, 3),), ((3, 3),)])
        self.assertFalse(capped)

    def test_the_reader_chooses(self):
        tokens = self.READ.split()
        voice = measures_of(tokens)[0][0]
        found, _ = fillings(timed_notes(voice, tokens), voice.start, Fraction(3))
        prefer = found.index(((1, 3),))
        asked = []

        def score(reading, alternatives):
            asked.append(alternatives)
            return [0.0] + [-1.0 if k == prefer else -5.0 for k in range(len(alternatives))]

        tally = CountingTally()
        counted = counted_tuplets(self.READ, score=score, tally=tally).split()
        self.assertEqual([note.marked for note in measures_of(counted)[0][0].notes], [False, True, True, True, False, False])
        self.assertEqual(len(asked[0]), 2)
        self.assertTrue(all("tuplet:hidden" in alternative for alternative in asked[0]))
        self.assertEqual(tally["chosen"], 1)

    def test_without_the_reader_the_voice_is_left_as_read(self):
        tally = CountingTally()
        self.assertEqual(counted_tuplets(self.READ, tally=tally), self.READ)
        self.assertEqual(tally["several left"], 1)


class LeftAsRead(unittest.TestCase):
    def test_a_bar_that_adds_up_is_untouched(self):
        read = TWO_FOUR + notes("quarter", "eighth", "eighth")
        tally = CountingTally()
        self.assertEqual(counted_tuplets(read, tally=tally), read)
        self.assertEqual(sum(tally.values()), 0)

    def test_a_bar_no_tuplet_can_fill_stays_overfull(self):
        read = TWO_FOUR + notes("quarter", "quarter", "eighth")
        tally = CountingTally()
        self.assertEqual(counted_tuplets(read, tally=tally), read)
        self.assertEqual(tally["no filling"], 1)

    def test_the_carried_bar_is_used_without_a_time_signature(self):
        read = "measure clef:G2 staff:1 " + notes(*["eighth"] * 6)
        self.assertEqual(counted_tuplets(read, Fraction(2)).split().count("3in2"), 6)


class EveryVoiceIsCountedFromTheMeasureStart(unittest.TestCase):
    """The page is written with every backup taken back to the measure's start, so counting counts each voice from
    there, not from where the reader's backup puts it (138300 p009 bars 8 and 24, Heller Op. 47 p024 bar 27)."""

    def test_both_voices_of_dotted_eighths_and_32nd_triplets_are_filled(self):
        # 2/4: each voice is a dotted eighth and three 32nds, twice: 9/4 as read, 2 with the 32nds as triplets. The
        # backup of 2 puts the lower voice at 1/4, where it has no filling.
        upper = "C5 voice:1 eighth dot D5 32nd E5 32nd F5 32nd C5 eighth dot D5 32nd E5 32nd F5 32nd"
        lower = "C3 voice:5 eighth dot staff:2 D3 32nd E3 32nd F3 32nd C3 eighth dot D3 32nd E3 32nd F3 32nd"
        tally = CountingTally()
        counted = counted_tuplets(f"{TWO_FOUR}{upper} backup half {lower}", tally=tally)
        self.assertEqual(counted.split().count("3in2"), 12)
        self.assertEqual((tally["filled"], tally["no filling"]), (2, 0))

    def test_an_eighth_triplet_after_rests_and_the_voice_below(self):
        # 3/4: two quarter rests and three eighths above (7/2 as read), the backup of 3 puts the lower voice at 1/2;
        # three eighths, a quarter and a quarter rest below.
        upper = "rest voice:1 quarter rest quarter B4 eighth C5 eighth B4 eighth"
        lower = "F4 voice:5 eighth staff:2 G4 eighth F4 eighth E4 quarter rest quarter"
        counted = counted_tuplets(f"{THREE_FOUR}{upper} backup half backup quarter {lower}").split()
        self.assertEqual([note.marked for v in measures_of(counted)[0] for note in v.notes],
                         [False, False, True, True, True, True, True, True, False, False])

    def test_a_backup_over_the_voice_as_read(self):
        # 2/4: three quarters above, filled as a quarter triplet; the backup of 3 goes back over them as read, and the
        # six eighths below fill as two eighth triplets (Op. 46 p017 bar 21).
        upper = "C5 voice:1 quarter D5 quarter E5 quarter"
        lower = "C3 voice:5 eighth staff:2 " + " ".join(f"{p} eighth" for p in "D3 E3 F3 G3 A3".split())
        tally = CountingTally()
        counted_tuplets(f"{TWO_FOUR}{upper} backup half backup quarter {lower}", tally=tally)
        self.assertEqual((tally["filled"], tally["no filling"]), (2, 0))

    def test_a_voice_after_one_left_overfull(self):
        # 2/4: the upper voice has no filling and ends 1/2 late, so the backup of 2 puts the six eighths below at 1/2;
        # they are written from the measure's start, where they fill as two triplets.
        upper = "C5 voice:1 quarter D5 quarter E5 eighth"
        lower = "C3 voice:5 eighth staff:2 " + " ".join(f"{p} eighth" for p in "D3 E3 F3 G3 A3".split())
        tally = CountingTally()
        counted = counted_tuplets(f"{TWO_FOUR}{upper} backup half {lower}", tally=tally)
        self.assertEqual(counted.split().count("3in2"), 6)
        self.assertEqual((tally["filled"], tally["no filling"]), (1, 1))


if __name__ == "__main__":
    unittest.main()
