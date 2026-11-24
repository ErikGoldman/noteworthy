"""Tests for seq.interlocking. Run from train/: python -m unittest test_interlocking"""
from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET

from seq.interlocking import first_run, interlock
from seq.staff_place import Clefs, placed_notes


def note(step: str, octave: int, duration: int = 1, kind: str = "16th", voice: int = 1, staff: int = 1,
         chord: bool = False) -> str:
    return (f"<note>{'<chord/>' if chord else ''}<pitch><step>{step}</step><octave>{octave}</octave></pitch>"
            f"<duration>{duration}</duration><voice>{voice}</voice><type>{kind}</type><stem>up</stem>"
            f"<staff>{staff}</staff></note>")


def measure(body: str, upper: str = "G", lower: str = "F") -> ET.Element:
    clefs = "".join(f'<clef number="{n}"><sign>{s}</sign><line>{2 if s == "G" else 4}</line></clef>'
                    for n, s in ((1, upper), (2, lower)))
    return ET.fromstring(f'<measure number="1"><attributes><divisions>4</divisions><staves>2</staves>{clefs}'
                         f'</attributes>{body}</measure>')


def split(m: ET.Element, form: str) -> bool:
    part = ET.Element("part")
    part.append(m)
    return interlock(m, form, 4, Clefs(part), 0)


RUN = "".join(note(s, 5) for s in "CEDF")                 # four sixteenths, one beat (divisions 4)
BASS = note("C", 3, duration=4, kind="quarter", voice=5, staff=2)


def voice_events(m: ET.Element, voice: str) -> list[tuple[int, str]]:
    """(onset, pitch or 'rest') of a voice's notes, hidden rests included."""
    placed, _ = placed_notes(m)
    return [(p.onset, "rest" if p.note.find("rest") is not None else p.note.findtext("pitch/step"))
            for p in placed if p.note.findtext("voice") == voice]


class Interlocking(unittest.TestCase):
    def test_a_run_needs_four_plain_sixteenths_back_to_back(self):
        self.assertIsNotNone(first_run(measure(RUN)))
        self.assertIsNone(first_run(measure("".join(note(s, 5) for s in "CED"))))
        self.assertIsNone(first_run(measure("".join(note(s, 5, duration=2, kind="eighth") for s in "CEDF"))))
        chorded = note("C", 5) + note("E", 5, chord=True) + "".join(note(s, 5) for s in "DFG")  # a chord breaks it
        self.assertIsNone(first_run(measure(chorded)))

    def test_the_odd_notes_move_to_a_new_voice_with_hidden_rests_between(self):
        m = measure(RUN + "<backup><duration>4</duration></backup>" + BASS)
        self.assertTrue(split(m, "same staff"))
        self.assertEqual(voice_events(m, "1"), [(0, "C"), (1, "rest"), (2, "D"), (3, "rest")])
        self.assertEqual(voice_events(m, "6"), [(0, "rest"), (1, "E"), (2, "rest"), (3, "F")])
        hidden = [n for n in m.iter("note") if n.find("rest") is not None]
        self.assertTrue(all(n.get("print-object") == "no" for n in hidden))

    def test_each_voice_is_beamed_over_its_own_notes_with_stems_apart(self):
        m = measure(RUN + "<backup><duration>4</duration></backup>" + BASS)
        split(m, "same staff")
        for voice in ("1", "6"):
            notes = [n for n in m.iter("note") if n.findtext("voice") == voice and n.find("pitch") is not None]
            self.assertEqual([n.findtext("beam") for n in notes], ["begin", "end"])
        stems = {n.findtext("voice"): n.findtext("stem") for n in m.iter("note") if n.find("pitch") is not None
                 and n.findtext("voice") in ("1", "6")}
        self.assertNotEqual(stems["1"], stems["6"])

    def test_across_the_new_voice_stands_on_the_other_staff(self):
        low_run = "".join(note(s, 4) for s in "GCAD")  # its odd notes C4 and D4 sit near the bass staff
        m = measure(low_run)
        self.assertTrue(split(m, "across"))
        moved = [n for n in m.iter("note") if n.findtext("voice") == "2" and n.find("pitch") is not None]
        self.assertEqual([(n.findtext("pitch/step"), n.findtext("staff")) for n in moved], [("C", "2"), ("D", "2")])

    def test_across_a_high_figure_does_not_move_to_the_bass(self):
        m = measure(RUN)
        self.assertFalse(split(m, "across"))
        self.assertEqual([n.findtext("staff") for n in m.iter("note")], ["1"] * 4)

    def test_across_a_treble_clef_lower_staff_takes_a_high_figure(self):
        self.assertFalse(split(measure(RUN), "across"))            # E5 and F5: 5 ledger lines over a bass staff
        self.assertTrue(split(measure(RUN, lower="G"), "across"))  # on a treble staff

    def test_across_a_bass_clef_upper_staff_takes_a_low_figure(self):
        bass_run = "".join(note(s, 2, staff=2) for s in "CEGB")     # its odd notes E2 and B2 move up
        self.assertFalse(split(measure(bass_run), "across"))         # 6-7 ledger lines under a treble staff
        self.assertTrue(split(measure(bass_run, upper="F"), "across"))

    def test_a_note_beamed_with_the_run_is_left_unbeamed_not_dangling(self):
        def beamed(step, kind, beam, duration=1, rest=False):
            n = ET.fromstring(note(step, 5, duration=duration, kind=kind))
            b = ET.SubElement(n, "beam", number="1")
            b.text = beam
            return ET.tostring(n, encoding="unicode")
        body = (beamed("C", "16th", "begin") + beamed("E", "16th", "continue") + beamed("D", "16th", "continue")
                + beamed("F", "16th", "continue") + beamed("G", "eighth", "end", duration=2))
        m = measure(body)
        self.assertTrue(split(m, "same staff"))
        eighth = next(n for n in m.iter("note") if n.findtext("type") == "eighth")
        self.assertIsNone(eighth.find("beam"))
        for voice in ("1", "2"):  # every voice's level-1 beams pair up
            kinds = [n.findtext("beam[@number='1']") for n in m.iter("note") if n.findtext("voice") == voice
                     and n.find("beam[@number='1']") is not None]
            self.assertEqual(kinds.count("begin"), kinds.count("end"))

    def test_a_staff_already_holding_another_voice_is_left_alone(self):
        alto = note("C", 4, duration=4, kind="quarter", voice=2)
        m = measure(RUN + "<backup><duration>4</duration></backup>" + alto)
        self.assertFalse(split(m, "same staff"))

    def test_across_the_moving_notes_stem_away_from_the_other_staffs_notes(self):
        low_run = "".join(note(s, 4) for s in "GCAD")
        m = measure(low_run + "<backup><duration>4</duration></backup>" + BASS)  # C3 below the moved C4 and D4
        self.assertTrue(split(m, "across"))
        moved = [n for n in m.iter("note") if n.findtext("voice") == "6" and n.find("pitch") is not None]
        self.assertEqual({n.findtext("stem") for n in moved}, {"up"})


if __name__ == "__main__":
    unittest.main()
