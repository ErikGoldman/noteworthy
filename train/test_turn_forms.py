"""Tests for seq.turn_forms. Run from train/: python -m unittest test_turn_forms"""
from __future__ import annotations

import random
import unittest
import xml.etree.ElementTree as ET

from seq.staff_place import placed_notes
from seq.turn_forms import (REST_GAP, SHOWN_TRIPLET_NUMBERS, System, across_flagged, beat_straddling, graces_down,
                            lone_triplet)
from test_interlocking import measure, note, voice_events


def stemmed(step: str, octave: int, stem: str, voice: int, duration: int = 4, kind: str = "quarter",
            grace: bool = False) -> str:
    body = note(step, octave, duration=0 if grace else duration, kind=kind, voice=voice).replace(
        "<stem>up</stem>", f"<stem>{stem}</stem>")
    return body.replace("<note>", "<note><grace/>").replace("<duration>0</duration>", "") if grace else body


def system_of(m: ET.Element, lone_place: int = 0) -> System:
    part = ET.Element("part")
    part.append(m)
    system = System(part, random.Random(0))
    system.lone_place = lone_place
    return system


def backup(length: int) -> str:
    return f"<backup><duration>{length}</duration></backup>"


def beams(n: ET.Element) -> list[str]:
    return [f"{b.get('number')}:{b.text}" for b in n.findall("beam")]


def pitched(m: ET.Element, voice: str) -> list[ET.Element]:
    return [n for n in m.findall("note") if n.findtext("voice") == voice and n.find("pitch") is not None]


TWO_BEATS = "".join(note(s, o) for s, o in (("E", 4), ("D", 4), ("E", 4), ("F", 4),
                                            ("C", 4), ("D", 4), ("E", 4), ("F", 4)))
HALF_NOTE = note("G", 4, duration=8, kind="half")


class AcrossFlaggedTest(unittest.TestCase):
    def test_the_lone_note_crosses_unbeamed_and_each_home_stretch_keeps_its_beam(self):
        m = measure(TWO_BEATS + HALF_NOTE)
        self.assertTrue(across_flagged(m, 0, system_of(m)))
        run = m.findall("note")[:8]
        self.assertEqual([n.findtext("staff") for n in run], ["1"] * 4 + ["2"] + ["1"] * 3)
        self.assertEqual(beams(run[4]), [])
        self.assertEqual([beams(n)[0] for n in run[:4]], ["1:begin", "1:continue", "1:continue", "1:end"])
        self.assertEqual([beams(n)[0] for n in run[5:]], ["1:begin", "1:continue", "1:end"])
        self.assertEqual({n.findtext("voice") for n in m.findall("note")}, {"1"})

    def test_a_lone_note_far_from_the_other_staff_is_refused(self):
        high = "".join(note("A", 5) for _ in range(8))
        m = measure(high + HALF_NOTE)
        before = ET.tostring(m)
        self.assertFalse(across_flagged(m, 0, system_of(m)))
        self.assertEqual(ET.tostring(m), before)


class BeatStraddlingTest(unittest.TestCase):
    RUN = "".join(note(s, 5) for s in "CEDFCEDF")

    def test_the_run_opens_behind_a_rest_and_alternates_between_two_voices_beamed_over_two_beats(self):
        m = measure(self.RUN + HALF_NOTE)
        self.assertTrue(beat_straddling(m, 0, system_of(m)))
        self.assertEqual([e for e in voice_events(m, "1")][:8],
                         [(0, "rest"), (1, "E"), (2, "rest"), (3, "F"), (4, "rest"), (5, "E"), (6, "rest"), (7, "F")])
        self.assertEqual([e for e in voice_events(m, "2") if e[1] != "rest"], [(2, "D"), (4, "C"), (6, "D")])
        upper, lower = pitched(m, "1")[:4], pitched(m, "2")
        self.assertEqual({n.findtext("stem") for n in upper} & {n.findtext("stem") for n in lower}, set())
        for voice in (upper, lower):
            self.assertEqual(beams(voice[0])[:2], ["1:begin", "2:begin"])
            self.assertEqual(beams(voice[-1])[:2], ["1:end", "2:end"])
        _, end = placed_notes(m)
        new = [p for p in placed_notes(m)[0] if p.note.findtext("voice") == "2"]
        self.assertEqual((new[0].onset, new[-1].onset + int(new[-1].note.findtext("duration"))), (0, end))

    def test_a_held_third_voice_is_taken_and_one_that_moves_is_refused(self):
        held = measure(self.RUN + HALF_NOTE + backup(16) + note("C", 4, duration=16, kind="whole", voice=3))
        self.assertTrue(beat_straddling(held, 0, system_of(held)))
        moving = measure(self.RUN + HALF_NOTE + backup(16)
                         + "".join(note("C", 4, duration=4, kind="quarter", voice=3) for _ in range(4)))
        self.assertFalse(beat_straddling(moving, 0, system_of(moving)))


def triplet_measure(steps: str) -> ET.Element:
    """A 2/4 bar at divisions 12: sixteenths of 3."""
    m = measure("".join(note(s, 5, duration=3) for s in steps))
    m.find("attributes/divisions").text = "12"
    return m


class LoneTripletTest(unittest.TestCase):
    def test_each_quarter_becomes_two_triplet_groups_and_a_lone_note_on_the_second(self):
        m = triplet_measure("CDEFGABC")
        system = system_of(m)
        self.assertTrue(lone_triplet(m, 0, system))
        lower = [n for n in m.findall("note") if n.findtext("voice") == "1"]
        self.assertEqual(len(lower), 12)
        self.assertEqual([n.findtext("pitch/step") or "r" for n in lower[:6]], ["r", "E", "F", "r", "E", "F"])
        self.assertEqual([e for e in voice_events(m, "2") if e[1] != "rest"], [(6, "D"), (18, "A")])
        lone = pitched(m, "2")
        self.assertEqual({n.findtext("stem") for n in lone}, {"up"})
        self.assertEqual({n.findtext("stem") for n in lower if n.find("pitch") is not None}, {"down"})
        shown = [n.find("notations/tuplet").get("show-number") for n in lower if n.find("rest") is not None]
        self.assertEqual(shown, ["actual"] * SHOWN_TRIPLET_NUMBERS + ["none"] * (4 - SHOWN_TRIPLET_NUMBERS))

    def test_the_pairs_rests_sit_under_the_lone_note(self):
        m = triplet_measure("CDEFGABC")
        lone_triplet(m, 0, system_of(m))
        rest = next(n for n in m.findall("note") if n.find("rest") is not None and n.findtext("voice") == "1")
        self.assertEqual(REST_GAP, 4)
        self.assertEqual((rest.findtext("rest/display-step"), rest.findtext("rest/display-octave")), ("G", "4"))  # D5 - 4

    def test_a_bar_whose_sixteenths_cannot_be_split_in_three_is_refused(self):
        m = measure("".join(note(s, 5) for s in "CDEFGABC"))
        self.assertFalse(lone_triplet(m, 0, system_of(m)))


BEGIN, MIDDLE, END = ('<beam number="1">%s</beam><beam number="2">%s</beam>' % (k, k)
                      for k in ("begin", "continue", "end"))


class GracesDownTest(unittest.TestCase):
    UPPER = stemmed("E", 5, "up", 1, duration=16, kind="whole")

    def test_a_lower_voice_beside_another_draws_its_graces_down(self):
        lower = stemmed("C", 4, "up", 2, grace=True, kind="16th") + stemmed("A", 4, "down", 2, duration=16, kind="whole")
        m = measure(self.UPPER + backup(16) + lower)
        self.assertTrue(graces_down(m, 0, system_of(m)))
        grace = next(n for n in m.findall("note") if n.find("grace") is not None)
        self.assertEqual(grace.findtext("stem"), "down")

    def test_a_lower_voice_without_graces_is_given_a_figure_inside_a_beamed_group_stemmed_down(self):
        run = "".join(stemmed(s, 4, "down", 2, kind="16th", duration=1).replace("</staff>", f"</staff>{b}")
                      for s, b in (("A", BEGIN), ("G", MIDDLE), ("F", MIDDLE), ("E", END)))
        m = measure(self.UPPER + backup(16) + run + 3 * stemmed("D", 4, "down", 2))
        self.assertTrue(graces_down(m, 0, system_of(m)))
        graces = [n for n in m.findall("note") if n.find("grace") is not None]
        self.assertTrue(graces)
        self.assertEqual({(n.findtext("voice"), n.findtext("stem")) for n in graces}, {("2", "down")})

    def test_a_grace_takes_the_stem_of_the_note_it_leads_to_not_its_voices_majority(self):
        lower = (stemmed("C", 4, "down", 2, duration=8, kind="half") + stemmed("F", 4, "up", 2, grace=True, kind="16th")
                 + stemmed("G", 4, "up", 2, duration=8, kind="half"))
        m = measure(self.UPPER + backup(16) + lower)
        graces_down(m, 0, system_of(m))
        grace = next(n for n in m.findall("note") if n.find("grace") is not None and n.findtext("pitch/step") == "F")
        self.assertEqual(grace.findtext("stem"), "up")

    def test_graces_already_stemmed_down_do_not_count(self):
        lower = stemmed("C", 4, "down", 2, grace=True, kind="16th") + stemmed("A", 4, "down", 2, duration=16, kind="whole")
        m = measure(self.UPPER + backup(16) + lower)
        self.assertFalse(graces_down(m, 0, system_of(m)))

    def test_a_voice_alone_on_its_staff_or_stemmed_up_keeps_its_graces(self):
        alone = measure(stemmed("C", 4, "up", 2, grace=True, kind="16th") + stemmed("A", 4, "down", 2, duration=16,
                                                                                   kind="whole"))
        self.assertFalse(graces_down(alone, 0, system_of(alone)))
        upper_graces = measure(stemmed("D", 5, "up", 1, grace=True, kind="16th") + self.UPPER + backup(16)
                               + stemmed("A", 4, "down", 2, duration=16, kind="whole"))
        self.assertFalse(graces_down(upper_graces, 0, system_of(upper_graces)))


if __name__ == "__main__":
    unittest.main()
