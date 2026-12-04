"""Tests for omr_ned's voice options on built bars, and print fixes set on the gold. Run from eval/ in .venv-musicdiff:
../.venv-musicdiff/bin/python -m unittest test_omr_ned"""
from __future__ import annotations

import json
import re
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

import music21 as m21

from omr_ned import (Options, authors_metric, compare_parsed, listed_note, slur_timing_refunds, with_measure_rests_full,
                     with_open_voice_choices_alike)

METRIC = authors_metric()


def bar(*voices) -> m21.stream.Score:
    """A 3/4 bar of voices, each a list of (pitch or tuple of pitches, onset, quarter length)."""
    score, part, measure = m21.stream.Score(), m21.stream.Part(), m21.stream.Measure(number=1)
    measure.append(m21.meter.TimeSignature("3/4"))
    for k, items in enumerate(voices):
        voice = m21.stream.Voice(id=str(k + 1))
        for pitches, onset, length in items:
            voice.insert(onset, m21.chord.Chord(list(pitches), quarterLength=length) if isinstance(pitches, tuple)
                         else m21.note.Note(pitches, quarterLength=length))
        measure.insert(0, voice)
    part.append(measure)
    score.append(part)
    return score


def cost(pred: m21.stream.Score, gold: m21.stream.Score, voicing: bool, either_voices: bool) -> int:
    if either_voices:
        with_open_voice_choices_alike(pred, gold, m21)
    detail = Options(voicing=voicing, slurs_by_note=voicing).detail()
    return METRIC.Comparison.annotated_scores_diff(METRIC.AnnScore(pred, detail), METRIC.AnnScore(gold, detail))[1]


# Polish 110 bar 8: the gold splits E-flat 2 and 3 (one stem in print) by line, the reading a chord.
LINE_SPLIT = lambda: bar([("E-3", 0, 1), ("C-4", 1, 1), ("E-4", 2, 1)], [("E-2", 0, 1), (("A-3", "C-4"), 1, 2)])
AS_CHORD = lambda: bar([(("E-2", "E-3"), 0, 1), (("A-3", "C-4"), 1, 2)], [("C-4", 1, 1), ("E-4", 2, 1)])
# Two voices of different rhythms; G5 filed in the lower voice.
CLEAR = lambda: bar([("E5", 0, 1), ("F5", 1, 1), ("G5", 2, 1)], [("C4", 0, 2)])
WRONG_VOICE = lambda: bar([("E5", 0, 1), ("F5", 1, 1)], [("C4", 0, 2), ("G5", 2, 1)])


class EitherVoices(unittest.TestCase):
    def test_voicing_charges_a_split_the_print_leaves_open(self):
        self.assertGreater(cost(AS_CHORD(), LINE_SPLIT(), voicing=True, either_voices=False), 0)

    def test_either_voices_allows_it(self):
        self.assertEqual(cost(AS_CHORD(), LINE_SPLIT(), voicing=True, either_voices=True), 0)

    def test_a_shared_note_once_or_in_both_voices_costs_the_same(self):
        both = bar([("D-5", 0, 1), ("B-5", 1, 2)], [("D-5", 0, 1), ("G-4", 1, 2)])
        once = bar([("D-5", 0, 1), ("B-5", 1, 2)], [("G-4", 1, 2)])
        self.assertEqual(cost(once, both, voicing=True, either_voices=True), 0)

    def test_a_note_in_a_voice_the_print_decides_is_still_charged(self):
        self.assertGreater(cost(WRONG_VOICE(), CLEAR(), voicing=True, either_voices=True), 0)

    def test_default_omr_ned_charges_no_wrong_voice(self):
        self.assertEqual(cost(WRONG_VOICE(), CLEAR(), voicing=False, either_voices=False), 0)


# A melody and an inner voice; the reading writes the melody twice and drops the inner voice.
MELODY = [("E5", 0, 1), ("F5", 1, 1), ("G5", 2, 1)]
INNER = [("C4", 0, 2), ("D4", 2, 1)]


class VoicePairing(unittest.TestCase):
    """musicdiff skipped the cost of pairing the reading's first voice with any gold voice when that reading voice
    equalled gold's FIRST voice (2026-11-30, Problem Review: voice numbering the print leaves open)."""

    def test_a_copied_voice_does_not_stand_in_for_a_dropped_one(self):
        self.assertGreater(cost(bar(MELODY, MELODY), bar(MELODY, INNER), voicing=True, either_voices=False), 0)

    def test_voice_order_is_still_free(self):
        self.assertEqual(cost(bar(INNER, MELODY), bar(MELODY, INNER), voicing=True, either_voices=False), 0)

    def test_equal_voices_still_cost_nothing(self):
        self.assertEqual(cost(bar(MELODY, INNER), bar(MELODY, INNER), voicing=True, either_voices=False), 0)


if __name__ == "__main__":
    unittest.main()


# A beam from the lower staff's C3 E3 up to the upper staff's G4 C5, as the print draws it; the gold,
# like kern gold, holds four unbeamed eighths.
ACROSS = """<?xml version="1.0" encoding="UTF-8"?>
<score-partwise version="3.1"><part-list><score-part id="P1"><part-name>Piano</part-name></score-part></part-list>
<part id="P1"><measure number="1"><attributes><divisions>2</divisions><time><beats>2</beats><beat-type>4</beat-type></time>
<staves>2</staves><clef number="1"><sign>G</sign><line>2</line></clef><clef number="2"><sign>F</sign><line>4</line></clef></attributes>
<note><pitch><step>C</step><octave>3</octave></pitch><duration>1</duration><voice>1</voice><type>eighth</type><staff>2</staff><beam number="1">begin</beam></note>
<note><pitch><step>E</step><octave>3</octave></pitch><duration>1</duration><voice>1</voice><type>eighth</type><staff>2</staff><beam number="1">continue</beam></note>
<note><pitch><step>G</step><octave>4</octave></pitch><duration>1</duration><voice>1</voice><type>eighth</type><staff>1</staff><beam number="1">continue</beam></note>
<note><pitch><step>C</step><octave>5</octave></pitch><duration>1</duration><voice>1</voice><type>eighth</type><staff>1</staff><beam number="1">end</beam></note>
</measure></part></score-partwise>"""
UNBEAMED = re.sub(r"<beam [^>]*>\w+</beam>", "", ACROSS)


def beam_correction(pitch: str = "C5") -> dict:
    note = lambda staff, onset, pitch, kind: {"staff": staff, "onset": onset, "pitch": pitch, "types": [kind]}
    return {"page": "x", "bar": 0, "kind": "beams", "reason": "test", "notes": [note("lower", "0", "C3", "start"), note("lower", "1/2", "E3", "continue"),
                                                              note("upper", "1", "G4", "continue"), note("upper", "3/2", pitch, "stop")]}


class GoldBeams(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        folder = Path(self.folder.name)
        self.pred, self.gold, self.beams = folder / "reading" / "x.musicxml", folder / "x.musicxml", folder / "beams.jsonl"
        self.pred.parent.mkdir()
        self.pred.write_text(ACROSS)
        self.gold.write_text(UNBEAMED)

    def tearDown(self):
        self.folder.cleanup()

    def score(self, correction: dict | None) -> tuple[float | None, str | None]:
        if correction is not None:
            self.beams.write_text(json.dumps(correction) + "\n")
        return compare_parsed(METRIC, self.pred, self.gold, Options(gold_print_fixes=self.beams if correction else None))

    def test_a_beam_across_the_staves_is_charged_against_kern_gold(self):
        self.assertGreater(self.score(None)[0], 0)

    def test_set_on_the_gold_it_matches_the_reading(self):
        self.assertEqual(self.score(beam_correction())[0], 0)

    def test_a_listed_note_not_in_the_gold_stops_the_page(self):
        with self.assertRaisesRegex(ValueError, "C6 at 3/2: 0 notes"):
            self.score(beam_correction("C6"))


def g_major_bar(sharp_drawn: bool) -> str:
    """F natural, then F-sharp with its sign drawn or not."""
    sign = "<accidental>sharp</accidental>" if sharp_drawn else ""
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<score-partwise version="3.1"><part-list><score-part id="P1"><part-name>P</part-name></score-part></part-list>
<part id="P1"><measure number="1"><attributes><divisions>1</divisions><key><fifths>1</fifths></key><time><beats>2</beats><beat-type>4</beat-type></time><clef><sign>G</sign><line>2</line></clef></attributes>
<note><pitch><step>F</step><octave>4</octave></pitch><duration>1</duration><voice>1</voice><type>quarter</type><accidental>natural</accidental></note>
<note><pitch><step>F</step><alter>1</alter><octave>4</octave></pitch><duration>1</duration><voice>1</voice><type>quarter</type>{sign}</note>
</measure></part></score-partwise>"""


class HiddenAccidental(unittest.TestCase):
    """The print leaves off the sharp the parser would draw after F natural; the reading too."""
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        folder = Path(self.folder.name)
        self.pred, self.gold, self.fixes = folder / "reading" / "x.musicxml", folder / "x.musicxml", folder / "fixes.jsonl"
        self.pred.parent.mkdir()
        self.pred.write_text(g_major_bar(sharp_drawn=False))
        self.gold.write_text(g_major_bar(sharp_drawn=True))

    def tearDown(self):
        self.folder.cleanup()

    def score(self, pitch: str | None) -> float:
        if pitch:
            self.fixes.write_text(json.dumps({"page": "x", "bar": 0, "kind": "hide_accidental", "reason": "test",
                                              "notes": [{"staff": "upper", "onset": "1", "pitch": pitch}]}) + "\n")
        return compare_parsed(METRIC, self.pred, self.gold, Options(gold_print_fixes=self.fixes if pitch else None))[0]

    def test_the_drawn_sign_is_charged(self):
        self.assertGreater(self.score(None), 0)

    def test_hidden_on_the_gold_it_matches(self):
        self.assertEqual(self.score("F#4"), 0)


def accented_bar(mark: str) -> str:
    """One C5 quarter with the articulation `mark` (accent or strong-accent)."""
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<score-partwise version="3.1"><part-list><score-part id="P1"><part-name>P</part-name></score-part></part-list>
<part id="P1"><measure number="1"><attributes><divisions>1</divisions><time><beats>1</beats><beat-type>4</beat-type></time><clef><sign>G</sign><line>2</line></clef></attributes>
<note><pitch><step>C</step><octave>5</octave></pitch><duration>1</duration><voice>1</voice><type>quarter</type><notations><articulations><{mark}/></articulations></notations></note>
</measure></part></score-partwise>"""


class StrongAccent(unittest.TestCase):
    """The print draws a strong accent; the gold writes kern's plain accent; the reading says strong accent."""
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        folder = Path(self.folder.name)
        self.pred, self.gold, self.fixes = folder / "reading" / "x.musicxml", folder / "x.musicxml", folder / "fixes.jsonl"
        self.pred.parent.mkdir()
        self.pred.write_text(accented_bar("strong-accent"))
        self.gold.write_text(accented_bar("accent"))

    def tearDown(self):
        self.folder.cleanup()

    def score(self, pitch: str | None) -> float:
        if pitch:
            self.fixes.write_text(json.dumps({"page": "x", "bar": 0, "kind": "strong_accent", "reason": "test",
                                              "notes": [{"staff": "upper", "onset": "0", "pitch": pitch}]}) + "\n")
        return compare_parsed(METRIC, self.pred, self.gold, Options(gold_print_fixes=self.fixes if pitch else None))[0]

    def test_the_plain_accent_is_charged(self):
        self.assertGreater(self.score(None), 0)

    def test_made_strong_on_the_gold_it_matches(self):
        self.assertEqual(self.score("C5"), 0)

    def test_a_note_with_no_accent_stops_the_page(self):
        self.gold.write_text(accented_bar("staccato"))
        with self.assertRaisesRegex(ValueError, "no accent to make strong"):
            self.score("C5")


def two_quarters(first: str, second: str, first_a_chord: bool = False) -> str:
    """C5 (or the chord C5 E5) then D5 quarters, each with the articulation named ("" for none)."""
    def note(step: str, mark: str) -> str:
        marks = f"<notations><articulations><{mark}/></articulations></notations>" if mark else ""
        return f"<note><pitch><step>{step}</step><octave>5</octave></pitch><duration>1</duration><voice>1</voice><type>quarter</type>{marks}</note>"
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<score-partwise version="3.1"><part-list><score-part id="P1"><part-name>P</part-name></score-part></part-list>
<part id="P1"><measure number="1"><attributes><divisions>1</divisions><time><beats>2</beats><beat-type>4</beat-type></time><clef><sign>G</sign><line>2</line></clef></attributes>
{note("C", first)}{note("E", first).replace("<pitch>", "<chord/><pitch>") if first_a_chord else ""}{note("D", second)}
</measure></part></score-partwise>"""


class EitherStaccato(unittest.TestCase):
    """The print strokes both notes, which gold codes staccato; only C5 is listed as accepting either mark."""
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        folder = Path(self.folder.name)
        self.pred, self.gold, self.fixes = folder / "reading" / "x.musicxml", folder / "x.musicxml", folder / "fixes.jsonl"
        self.pred.parent.mkdir()
        self.gold.write_text(two_quarters("staccato", "staccato"))

    def tearDown(self):
        self.folder.cleanup()

    def score(self, reading: tuple[str, str], listed: list[dict] | None, ambiguous_marks: bool = True, chord: bool = False) -> float:
        self.pred.write_text(two_quarters(*reading, first_a_chord=chord))
        if listed is not None:
            self.fixes.write_text(json.dumps({"page": "x", "bar": 0, "kind": "either_staccato", "reason": "test", "notes": listed}) + "\n")
        options = Options(ambiguous_marks=ambiguous_marks, gold_print_fixes=self.fixes if listed is not None else None)
        return compare_parsed(METRIC, self.pred, self.gold, options)[0]

    C5 = [{"staff": "upper", "onset": "0", "pitch": "C5"}]

    def test_a_staccatissimo_on_the_listed_note_is_refunded(self):
        self.assertGreater(self.score(("staccatissimo", "staccato"), None), 0)
        self.assertEqual(self.score(("staccatissimo", "staccato"), self.C5), 0)

    def test_a_listed_chord_is_refunded(self):
        self.gold.write_text(two_quarters("staccato", "staccato", first_a_chord=True))
        self.assertGreater(self.score(("staccatissimo", "staccato"), None, chord=True), 0)
        self.assertEqual(self.score(("staccatissimo", "staccato"), self.C5, chord=True), 0)

    def test_without_ambiguous_marks_it_is_charged(self):
        self.assertEqual(self.score(("staccatissimo", "staccato"), self.C5, ambiguous_marks=False),
                         self.score(("staccatissimo", "staccato"), None))

    def test_a_staccato_on_the_listed_note_still_matches(self):
        self.assertEqual(self.score(("staccato", "staccato"), self.C5), 0)

    def test_a_missing_mark_on_the_listed_note_is_still_charged(self):
        self.assertGreater(self.score(("", "staccato"), self.C5), 0)
        self.assertEqual(self.score(("", "staccato"), self.C5), self.score(("", "staccato"), None))

    def test_a_staccatissimo_on_an_unlisted_note_is_still_charged(self):
        self.assertGreater(self.score(("staccato", "staccatissimo"), self.C5), 0)
        self.assertEqual(self.score(("staccato", "staccatissimo"), self.C5), self.score(("staccato", "staccatissimo"), None))

    def test_a_listed_note_with_no_staccato_stops_the_page(self):
        self.gold.write_text(two_quarters("accent", "staccato"))
        with self.assertRaisesRegex(ValueError, "no staccato to accept either mark for"):
            self.score(("staccatissimo", "staccato"), self.C5)

    def test_a_key_the_kind_does_not_take_stops_the_page(self):
        with self.assertRaisesRegex(ValueError, r"either_staccato takes no \['types'\]"):
            self.score(("staccatissimo", "staccato"), [{**self.C5[0], "types": ["start"]}])

    def test_a_fix_listing_no_notes_stops_the_page(self):
        with self.assertRaisesRegex(ValueError, "either_staccato: no notes listed"):
            self.score(("staccatissimo", "staccato"), [])


def slurred_bar(first: int | None, last: int | None) -> str:
    """A 4/4 bar of quarters C5 D5 E5 F5, with a slur from note `first` to note `last` (from 0), or none."""
    def note(k: int, step: str) -> str:
        slur = {first: '<slur type="start" number="1"/>', last: '<slur type="stop" number="1"/>'}.get(k, "")
        return f"<note><pitch><step>{step}</step><octave>5</octave></pitch><duration>1</duration><voice>1</voice><type>quarter</type>" \
               f"<notations>{slur}</notations></note>"
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<score-partwise version="3.1"><part-list><score-part id="P1"><part-name>P</part-name></score-part></part-list>
<part id="P1"><measure number="1"><attributes><divisions>1</divisions><time><beats>4</beats><beat-type>4</beat-type></time><clef><sign>G</sign><line>2</line></clef></attributes>
{"".join(note(k, step) for k, step in enumerate("CDEF"))}
</measure></part></score-partwise>"""


class SlurDrawn(unittest.TestCase):
    """The reading's slur runs C5 to F5, as the print draws it."""
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        folder = Path(self.folder.name)
        self.pred, self.gold, self.fixes = folder / "reading" / "x.musicxml", folder / "x.musicxml", folder / "fixes.jsonl"
        self.pred.parent.mkdir()
        self.pred.write_text(slurred_bar(0, 3))

    def tearDown(self):
        self.folder.cleanup()

    def score(self, gold: list[str], drawn: list[str] | None) -> float:
        if drawn:
            on = lambda pitch: {"staff": "upper", "onset": str("CDEF".index(pitch[0])), "pitch": pitch}
            self.fixes.write_text(json.dumps({"page": "x", "bar": 0, "kind": "slur", "reason": "test",
                                              "notes": list(map(on, gold)), "drawn": list(map(on, drawn))}) + "\n")
        return compare_parsed(METRIC, self.pred, self.gold, Options(gold_print_fixes=self.fixes if drawn else None))[0]

    def test_a_gold_slur_a_note_short_is_charged(self):
        self.gold.write_text(slurred_bar(0, 2))
        self.assertGreater(self.score(["C5", "E5"], None), 0)

    def test_moved_onto_the_drawn_notes_it_matches(self):
        self.gold.write_text(slurred_bar(0, 2))
        self.assertEqual(self.score(["C5", "E5"], ["C5", "F5"]), 0)

    def test_a_slur_the_gold_lacks_is_added(self):
        self.gold.write_text(slurred_bar(None, None))
        self.assertEqual(self.score([], ["C5", "F5"]), 0)

    def test_no_gold_slur_between_the_listed_notes_stops_the_page(self):
        self.gold.write_text(slurred_bar(0, 2))
        with self.assertRaisesRegex(ValueError, "0 slurs from D5 to E5"):
            self.score(["D5", "E5"], ["C5", "F5"])


def slurred(score: m21.stream.Score, first: str, last: str) -> m21.stream.Score:
    note = {n.nameWithOctave: n for n in score.recurse().notes}
    score.parts[0].insert(0, m21.spanner.Slur(note[first], note[last]))
    return score


def slur_cost(pred: m21.stream.Score, gold: m21.stream.Score, by_note: bool) -> int:
    detail = Options().detail()
    pred_ann, gold_ann = METRIC.AnnScore(pred, detail), METRIC.AnnScore(gold, detail)
    operations, distance = METRIC.Comparison.annotated_scores_diff(pred_ann, gold_ann)
    return distance - (sum(slur_timing_refunds(operations, pred_ann, gold_ann, pred, gold, METRIC.Comparison).values()) if by_note else 0)


# Gold slurs D5 to E5; the reading holds C5 a half note, so the same D5 and E5 come a beat late.
GOLD_D_TO_E = lambda: slurred(bar([("C5", 0, 1), ("D5", 1, 1), ("E5", 2, 1)]), "D5", "E5")
C_TOO_LONG = lambda: bar([("C5", 0, 2), ("D5", 2, 1), ("E5", 3, 1)])
C_TOO_LONG_G_FOR_D = lambda: bar([("C5", 0, 2), ("G5", 2, 1), ("E5", 3, 1)])


def two_bars(first: list) -> m21.stream.Score:
    """A 3/4 bar of (pitch, onset, quarter length), then a bar of F5 held, as the gold has it."""
    score = bar(first)
    second = m21.stream.Measure(number=2)
    second.insert(0, m21.stream.Voice([m21.note.Note("F5", quarterLength=3)], id="1"))
    score.parts[0].append(second)
    return score


class SlursByNote(unittest.TestCase):
    def test_they_need_the_voice_by_voice_alignment(self):
        with self.assertRaisesRegex(ValueError, "pooled voices make none"):
            Options(voicing=False)

    def test_a_slur_on_the_right_notes_moved_by_a_rhythm_error_is_charged_twice_by_default(self):
        self.assertGreater(slur_cost(slurred(C_TOO_LONG(), "D5", "E5"), GOLD_D_TO_E(), by_note=False),
                           slur_cost(C_TOO_LONG(), bar([("C5", 0, 1), ("D5", 1, 1), ("E5", 2, 1)]), by_note=False))

    def test_by_note_it_costs_only_the_rhythm_error(self):
        self.assertEqual(slur_cost(slurred(C_TOO_LONG(), "D5", "E5"), GOLD_D_TO_E(), by_note=True),
                         slur_cost(C_TOO_LONG(), bar([("C5", 0, 1), ("D5", 1, 1), ("E5", 2, 1)]), by_note=False))

    def test_a_slur_into_a_bar_read_right_is_charged_only_for_the_rhythm_error(self):
        gold = lambda: two_bars([("C5", 0, 1), ("D5", 1, 1), ("E5", 2, 1)])
        pred = lambda: two_bars([("C5", 0, 2), ("D5", 2, 1), ("E5", 3, 1)])
        self.assertEqual(slur_cost(slurred(pred(), "E5", "F5"), slurred(gold(), "E5", "F5"), by_note=True),
                         slur_cost(pred(), gold(), by_note=False))

    def test_a_slur_on_another_note_is_still_charged(self):
        pred = lambda: slurred(C_TOO_LONG(), "C5", "E5")
        self.assertEqual(slur_cost(pred(), GOLD_D_TO_E(), by_note=True), slur_cost(pred(), GOLD_D_TO_E(), by_note=False))

    def test_a_slur_on_a_paired_note_of_another_pitch_is_still_charged(self):
        pred = lambda: slurred(C_TOO_LONG_G_FOR_D(), "G5", "E5")
        self.assertEqual(slur_cost(pred(), GOLD_D_TO_E(), by_note=True), slur_cost(pred(), GOLD_D_TO_E(), by_note=False))


def kern_rest_bar(rest: str) -> str:
    """A 3/4 bar holding `rest` (kern), then a bar of three quarters."""
    return "\n".join(["**kern", "*clefG2", "*M3/4", "=1", *rest.split("|"), "=2", "4c", "4d", "4e", "*-", ""])


def measure_rest_reading(beats: int = 3, beat_type: int = 4, eighths: int = 6) -> str:
    """A bar of the reader's <rest measure="yes"/> as it writes it, with no <type>, then a bar of three quarters."""
    return ("""<?xml version="1.0" encoding="UTF-8"?>
<score-partwise version="3.1"><part-list><score-part id="P1"><part-name>P</part-name></score-part></part-list>
<part id="P1"><measure number="1"><attributes><divisions>2</divisions>"""
            f"<time><beats>{beats}</beats><beat-type>{beat_type}</beat-type></time><clef><sign>G</sign><line>2</line></clef></attributes>"
            f"""<note><rest measure="yes"/><duration>{eighths}</duration><voice>1</voice></note></measure><measure number="2">"""
            + "".join(f"<note><pitch><step>{step}</step><octave>4</octave></pitch><duration>2</duration><voice>1</voice><type>quarter</type></note>"
                      for step in "CDE") + "</measure></part></score-partwise>")


def first_rest(score) -> m21.note.Rest:
    return score.recurse().getElementsByClass(m21.note.Rest).first()


def with_measure_rest(score, voice: int, written: float) -> m21.note.Rest:
    """A measure rest of `written` quarters put at the start of the bar's voice (from 1)."""
    rest = m21.note.Rest(quarterLength=3)
    rest.quarterLength, rest.fullMeasure = written, True  # zero cannot be given to the constructor
    score.parts[0].getElementsByClass("Measure").first().voices[voice - 1].insert(0, rest)
    return rest


class MeasureRestsFull(unittest.TestCase):
    """A reading's measure rest fills its bar, whatever length it is written with (the user, 2026-12-03). The meters
    are those of the 34 dev bars whose measure rest music21 typed by length: 3/4 (a dotted half, 29 bars), 2/4 (a
    half, 2), 3/8 (a dotted quarter, 3); and 4/4, already whole."""
    def test_a_measure_rest_filling_its_bar_is_drawn_whole_in_any_meter(self):
        for beats, beat_type, eighths in ((3, 4, 6), (2, 4, 4), (3, 8, 3), (4, 4, 8)):
            with self.subTest(meter=f"{beats}/{beat_type}"):
                score = m21.converter.parseData(measure_rest_reading(beats, beat_type, eighths), format="musicxml")
                self.assertEqual(with_measure_rests_full(score, m21), [])
                rest = first_rest(score)
                self.assertEqual((rest.duration.type, rest.duration.dots, rest.quarterLength), ("whole", 0, Fraction(eighths, 2)))

    def test_one_with_no_length_beside_another_voice_takes_the_bars(self):
        # music21 reads the reader's measure rest with no <duration> beside another voice as zero quarters (Polish 003
        # bar 15); alone in its bar it fills the bar instead
        score = bar([("C5", 0, 3)], [])
        rest = with_measure_rest(score, voice=2, written=0)
        self.assertEqual(with_measure_rests_full(score, m21), ["bar 1: no length made the bar's 3"])
        self.assertEqual((rest.quarterLength, rest.duration.type), (3, "whole"))

    def test_a_pickup_bar_gives_its_own_length_not_the_meters(self):
        score = bar([("C5", 0, 1)], [])
        rest = with_measure_rest(score, voice=2, written=3)
        self.assertEqual(with_measure_rests_full(score, m21), ["bar 1: 3 quarters made the bar's 1"])
        self.assertEqual((rest.quarterLength, rest.duration.type), (1, "whole"))

    def test_a_wrong_length_is_made_the_bars_and_reported(self):
        score = bar([("C5", 0, 3)], [])
        rest = with_measure_rest(score, voice=2, written=2)
        self.assertEqual(with_measure_rests_full(score, m21), ["bar 1: 2 quarters made the bar's 3"])
        self.assertEqual((rest.quarterLength, rest.duration.type), (3, "whole"))

    def test_one_sharing_its_voice_with_notes_is_left_as_typed_and_reported(self):
        score = bar([("C5", 1, 2)])
        rest = with_measure_rest(score, voice=1, written=1)
        self.assertEqual(with_measure_rests_full(score, m21), ["bar 1: beside 1 notes or rests in its voice, compared as typed"])
        self.assertEqual((rest.quarterLength, rest.duration.type), (1, "quarter"))

    def test_a_hidden_one_is_left_alone_and_not_reported(self):
        # the reader's blank staff: <note print-object="no"><rest measure="yes"/>, with no <duration> (Polish 057 bar 13)
        score = bar([("C5", 0, 3)], [])
        rest = with_measure_rest(score, voice=2, written=0)
        rest.style.hideObjectOnPrint = True
        self.assertEqual(with_measure_rests_full(score, m21), [])
        self.assertEqual(rest.quarterLength, 0)

    def test_a_plain_rest_filling_its_bar_is_left_alone(self):
        score = m21.converter.parseData(measure_rest_reading().replace('<rest measure="yes"/>', "<rest/>")
                                        .replace("<voice>1</voice></note></measure>", "<voice>1</voice><type>half</type><dot/></note></measure>"),
                                        format="musicxml")
        self.assertEqual(with_measure_rests_full(score, m21), [])
        self.assertEqual((first_rest(score).duration.type, first_rest(score).duration.dots), ("half", 1))


class WholeBarRest(unittest.TestCase):
    """The print draws a 3/4 bar of rest as the whole-rest glyph; the gold writes 2.r, a dotted half, and the reader
    a measure rest with no <type>."""
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        folder = Path(self.folder.name)
        self.pred, self.gold, self.fixes = folder / "reading" / "x.musicxml", folder / "x.krn", folder / "fixes.jsonl"
        self.pred.parent.mkdir()
        self.pred.write_text(measure_rest_reading())
        self.gold.write_text(kern_rest_bar("2.r"))

    def tearDown(self):
        self.folder.cleanup()

    def score(self, fixed: bool) -> float:
        self.fixes.write_text(json.dumps({"page": "x", "bar": 0, "kind": "whole_bar_rest", "reason": "test",
                                          "notes": [{"staff": "upper", "onset": "0", "rest": True}]}) + "\n")
        return compare_parsed(METRIC, self.pred, self.gold, Options(gold_print_fixes=self.fixes if fixed else None))[0]

    def test_gold_left_a_dotted_half_is_charged_against_the_whole_rest_read(self):
        self.assertGreater(self.score(fixed=False), 0)

    def test_drawn_whole_on_the_gold_it_matches(self):
        self.assertEqual(self.score(fixed=True), 0)

    def test_a_measure_rest_written_with_another_length_is_counted_in_the_page_result(self):
        # a pickup bar of one quarter: music21 makes the measure rest the meter's 3 quarters, the rule makes it 1
        beside = ("<note><pitch><step>C</step><octave>5</octave></pitch><duration>2</duration><voice>2</voice><type>quarter</type>"
                  "</note><backup><duration>2</duration></backup>")
        self.pred.write_text(measure_rest_reading().replace('<note><rest measure="yes"/>', beside + '<note><rest measure="yes"/>', 1))
        self.fixes.write_text("")
        result = compare_parsed(METRIC, self.pred, self.gold, Options(gold_print_fixes=self.fixes))
        self.assertEqual(result.measure_rests_written_otherwise, 1)

    def test_a_rest_that_does_not_fill_its_bar_stops_the_page(self):
        self.gold.write_text(kern_rest_bar("4r|2c"))
        with self.assertRaisesRegex(ValueError, "not its bar's 3"):
            self.score(fixed=True)

    def test_a_hidden_rest_is_found_nowhere(self):
        self.gold.write_text(kern_rest_bar("2.ryy"))
        with self.assertRaisesRegex(ValueError, "0 drawn rests"):
            self.score(fixed=True)


def meter_bar_reading(beats: int, beat_type: int, symbol: str | None) -> str:
    """One bar of four quarters C D E F in the given meter, its time signature drawn as `symbol` (common, cut) or as
    the numbers."""
    shown = f' symbol="{symbol}"' if symbol else ""
    return ("""<?xml version="1.0" encoding="UTF-8"?>
<score-partwise version="3.1"><part-list><score-part id="P1"><part-name>P</part-name></score-part></part-list>
<part id="P1"><measure number="1"><attributes><divisions>1</divisions>"""
            f"<time{shown}><beats>{beats}</beats><beat-type>{beat_type}</beat-type></time><clef><sign>G</sign><line>2</line></clef>"
            "</attributes>" + "".join(f"<note><pitch><step>{step}</step><octave>4</octave></pitch><duration>1</duration>"
                                      f"<voice>1</voice><type>quarter</type></note>" for step in "CDEF")
            + "</measure></part></score-partwise>")


def meter_bar_gold(meter: str, sign: str | None) -> str:
    """The same bar in kern, under `*M<meter>` and, if given, `*met(<sign>)`."""
    return "\n".join(["**kern", "*clefG2", f"*M{meter}", *([f"*met({sign})"] if sign else []), "=1", "4c", "4d", "4e", "4f",
                      "*-", ""])


class MensuralMeterSigns(unittest.TestCase):
    """Kern's *met(C) and *met(C|), which converter21 drops, are read as the common and cut time they print (the user,
    2026-12-03; Spec 5 Heller Op. 45 p039, Heller Op. 47 p036)."""
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        folder = Path(self.folder.name)
        self.pred, self.gold = folder / "reading" / "x.musicxml", folder / "x.krn"
        self.pred.parent.mkdir()

    def tearDown(self):
        self.folder.cleanup()

    def result(self, reading: str, gold: str):
        self.pred.write_text(reading)
        self.gold.write_text(gold)
        return compare_parsed(METRIC, self.pred, self.gold, Options())

    def test_c_read_against_met_capital_c_is_equal_and_counted(self):
        result = self.result(meter_bar_reading(4, 4, "common"), meter_bar_gold("4/4", "C"))
        self.assertEqual((result.score, result.mensural_meter_signs_read_modern), (0, 1))

    def test_cut_time_read_against_met_capital_c_bar_is_equal(self):
        result = self.result(meter_bar_reading(2, 2, "cut"), meter_bar_gold("2/2", "C|"))
        self.assertEqual((result.score, result.mensural_meter_signs_read_modern), (0, 1))

    def test_the_numbers_read_against_met_capital_c_are_still_charged(self):
        self.assertGreater(self.result(meter_bar_reading(4, 4, None), meter_bar_gold("4/4", "C")).score, 0)

    def test_c_read_against_a_gold_with_no_met_is_still_charged_and_not_counted(self):
        result = self.result(meter_bar_reading(4, 4, "common"), meter_bar_gold("4/4", None))
        self.assertGreater(result.score, 0)
        self.assertEqual(result.mensural_meter_signs_read_modern, 0)

    def test_lower_case_met_was_already_common_time_and_is_not_counted(self):
        result = self.result(meter_bar_reading(4, 4, "common"), meter_bar_gold("4/4", "c"))
        self.assertEqual((result.score, result.mensural_meter_signs_read_modern), (0, 0))


def rest_bar(*voices: float) -> m21.stream.Score:
    """A 3/4 bar of voices, each one rest of that many quarters from the bar's start."""
    score = bar(*[[] for _ in voices])
    for voice, length in zip(score.parts[0].getElementsByClass("Measure").first().voices, voices):
        voice.insert(0, m21.note.Rest(quarterLength=length))
    return score


class ListedRest(unittest.TestCase):
    def test_voice_tells_apart_two_voices_resting_from_the_start(self):
        score = rest_bar(3, 3)
        second = score.parts[0].getElementsByClass("Measure").first().voices[1]
        self.assertIs(listed_note(score, 0, {"staff": "upper", "onset": "0", "rest": True, "voice": 2}).activeSite, second)
        with self.assertRaisesRegex(ValueError, "2 drawn rests"):
            listed_note(score, 0, {"staff": "upper", "onset": "0", "rest": True})


class ListedNote(unittest.TestCase):
    def test_length_tells_apart_two_notes_of_one_onset_and_pitch(self):
        score = bar([("E-5", 0, 1)], [("E-5", 0, Fraction(1, 3)), ("A4", Fraction(1, 3), Fraction(1, 3))])
        self.assertEqual(listed_note(score, 0, {"staff": "upper", "onset": "0", "pitch": "E-5", "length": "1/3"}).quarterLength,
                         Fraction(1, 3))
        with self.assertRaisesRegex(ValueError, "2 notes"):
            listed_note(score, 0, {"staff": "upper", "onset": "0", "pitch": "E-5"})

    def test_voice_tells_apart_a_notehead_two_voices_share(self):
        score = bar([("C5", 0, 1), ("A4", 1, 1)], [("A3", 0, 1), ("A4", 1, 1)])
        second = score.parts[0].getElementsByClass("Measure").first().voices[1]
        self.assertIs(listed_note(score, 0, {"staff": "upper", "onset": "1", "pitch": "A4", "voice": 2}).activeSite, second)
        with self.assertRaisesRegex(ValueError, "2 notes"):
            listed_note(score, 0, {"staff": "upper", "onset": "1", "pitch": "A4"})
