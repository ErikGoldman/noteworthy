"""Tests for seq.shared_heads and build_shared_head_crops. Run from train/: python -m unittest test_shared_heads"""
from __future__ import annotations

import tempfile
import unittest
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

import cv2
import verovio

import build_shared_head_crops as builder
from build_seq_dataset import linearize
from seq.shared_heads import (headless_groups, headless_groups_shown, mark_headless, shared_heads,
                              short_notes_headless, short_voice_crosses_staves, stems_turned)


def note(step: str, octave: int, kind: str, duration: int, voice: int, stem: str | None, staff: int = 1,
         beam: str | None = None, extra: str = "") -> str:
    return (f"<note><pitch><step>{step}</step><octave>{octave}</octave></pitch><duration>{duration}</duration>"
            f"<voice>{voice}</voice><type>{kind}</type>{extra}{f'<stem>{stem}</stem>' if stem else ''}"
            f"<staff>{staff}</staff>{f'<beam number=\"1\">{beam}</beam>' if beam else ''}</note>")


def rest(kind: str, duration: int, voice: int, staff: int) -> str:
    return (f"<note><rest/><duration>{duration}</duration><voice>{voice}</voice><type>{kind}</type>"
            f"<staff>{staff}</staff></note>")


def eighths(steps: str, voice: int, stem: str, staff: int = 1) -> str:
    """A beamed group of eighths in octave 5, one per letter."""
    beams = ["begin", *["continue"] * (len(steps) - 2), "end"]
    return "".join(note(s, 5, "eighth", 1, voice, stem, staff, beam) for s, beam in zip(steps, beams))


def part(upper: str, voice_2: str) -> ET.Element:
    """One 4/4 bar (divisions 2): `upper` in voice 1 and `voice_2` against it on staff 1, a whole rest below."""
    return ET.fromstring(
        '<part><measure number="1"><attributes><divisions>2</divisions><key><fifths>0</fifths></key>'
        '<time><beats>4</beats><beat-type>4</beat-type></time><staves>2</staves>'
        '<clef number="1"><sign>G</sign><line>2</line></clef><clef number="2"><sign>F</sign><line>4</line></clef>'
        f'</attributes>{upper}<backup><duration>8</duration></backup>{voice_2}<backup><duration>8</duration></backup>'
        '<note><rest measure="yes"/><duration>8</duration><voice>5</voice><staff>2</staff></note></measure></part>')


HALVES = note("C", 5, "half", 4, 1, "up") + note("E", 5, "half", 4, 1, "up")
# The half C5 and the first eighth C5 share a head; the eighths' second group starts on E5 with the second half.
EIGHTHS = eighths("CDEF", 2, "down") + eighths("EDCB", 2, "down")


def stems(p: ET.Element) -> list[str | None]:
    return [n.findtext("stem") for n in p.iter("note")]


def heads(p: ET.Element) -> list[str | None]:
    return [n.findtext("notehead") for n in p.iter("note")]


class SharedHeadsTest(unittest.TestCase):
    def test_places_are_found_where_lengths_differ(self):
        sites = shared_heads(part(HALVES, EIGHTHS))
        self.assertEqual([(s.long.kind, s.short.kind, s.short.pitch, str(s.short.onset)) for s in sites],
                         [("half", "eighth", ("C", 5), "0"), ("half", "eighth", ("E", 5), "2")])
        self.assertTrue(all(s.drawn_as_one_head for s in sites))
        same_length = note("C", 5, "eighth", 1, 1, "up") + rest("eighth", 1, 1, 1) + rest("half", 6, 1, 1)
        self.assertEqual(shared_heads(part(same_length, EIGHTHS)), [])

    def test_one_head_leaves_only_the_open_head_and_keeps_the_label(self):
        p, before = part(HALVES, EIGHTHS), part(HALVES, EIGHTHS)
        self.assertTrue(short_notes_headless(p))
        self.assertEqual(heads(p), [None, None, "none", None, None, None, "none", None, None, None, None])
        self.assertEqual(linearize(p), linearize(before))

    def test_no_one_head_for_two_filled_heads_or_a_short_note_with_an_accidental(self):
        quarters = note("C", 5, "quarter", 2, 1, "up") + rest("quarter", 2, 1, 1) + rest("half", 4, 1, 1)
        self.assertFalse(short_notes_headless(part(quarters, EIGHTHS)))
        half_and_rest = note("C", 5, "half", 4, 1, "up") + rest("half", 4, 1, 1)
        sharp = (note("C", 5, "eighth", 1, 2, "down", extra="<accidental>sharp</accidental>") + rest("eighth", 1, 2, 1)
                 + rest("quarter", 2, 2, 1) + rest("half", 4, 2, 1))
        self.assertFalse(short_notes_headless(part(half_and_rest, sharp)))

    def test_stems_turned_turn_the_long_note_and_the_short_voice_and_the_label_follows(self):
        p = part(HALVES, EIGHTHS)
        self.assertTrue(stems_turned(p))
        self.assertEqual(stems(p), ["down", "down"] + ["up"] * 8 + [None])
        self.assertEqual(linearize(p).split().count("stem:down"), 1)  # the halves' stem, written once

    def test_stems_are_not_turned_where_one_is_missing(self):
        p = part(note("C", 5, "half", 4, 1, None) + note("E", 5, "half", 4, 1, "up"), EIGHTHS)
        self.assertTrue(stems_turned(p))  # the second place still turns
        self.assertEqual(stems(p)[:3], [None, "down", "up"])

    def test_the_long_notes_whole_chord_turns_so_the_label_has_one_stem_for_it(self):
        for long_first in (True, False):  # the shared head as the chord's first note, or as a member above another
            shared = note("C", 5, "half", 4, 1, "up", extra="" if long_first else "<chord/>")
            other = note("A", 4, "half", 4, 1, "up", extra="<chord/>" if long_first else "")
            chord = shared + other if long_first else other + shared
            p = part(chord + note("E", 5, "half", 4, 1, "up"), EIGHTHS)
            self.assertTrue(stems_turned(p))
            self.assertEqual(stems(p)[:3], ["down", "down", "down"])
            tokens = linearize(p).split()
            self.assertEqual(tokens.count("stem:up"), 1)  # the eighths' only: none inside the chord

    def test_the_short_voice_crossing_staves_is_found_by_its_pitched_notes(self):
        self.assertFalse(short_voice_crosses_staves(part(HALVES, EIGHTHS)))
        crossing = eighths("CDEF", 2, "down") + eighths("EDC", 2, "down") + note("B", 3, "eighth", 1, 2, "up", 2)
        self.assertTrue(short_voice_crosses_staves(part(HALVES, crossing)))
        rest_below = eighths("CDEF", 2, "down") + eighths("EDC", 2, "down") + rest("eighth", 1, 2, 2)
        self.assertFalse(short_voice_crosses_staves(part(HALVES, rest_below)))

    def test_mark_headless_ids_head_none_notes_and_drops_a_source_head_beside_it(self):
        p = part(HALVES, eighths("CDEF", 2, "down") + eighths("EDCB", 2, "down"))
        first_eighth = list(p.iter("note"))[2]
        ET.SubElement(first_eighth, "notehead").text = "normal"
        short_notes_headless(p)
        self.assertEqual(mark_headless(p), 2)
        self.assertEqual([h.text for h in first_eighth.findall("notehead")], ["none"])
        self.assertEqual([n.get("id") for n in p.iter("note") if n.get("id")], ["headless-0", "headless-1"])

    def test_hidden_marked_groups_are_counted_and_shown(self):
        svg = (b'<svg><g id="headless-0" class="note" visibility="hidden"><path/></g>'
               b'<g id="headless-1" class="note"><path/></g><g id="n2" class="note" visibility="hidden"/></svg>')
        self.assertEqual(headless_groups(svg), (2, 1))
        shown = headless_groups_shown(svg)
        self.assertEqual(headless_groups(shown), (2, 0))
        self.assertIn(b'<g id="n2" class="note" visibility="hidden"/>', shown)


class BuilderTest(unittest.TestCase):
    def draw(self, p: ET.Element, out: Path) -> Counter:
        tk = verovio.toolkit()
        tk.setOptions({"xmlIdSeed": 7})
        outcome = Counter()
        builder.draw_system(tk, p, 7000, out, 0, outcome)
        return outcome

    def test_both_drawings_are_written_with_their_labels_the_same_every_time(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            outcome = self.draw(part(HALVES, EIGHTHS), Path(a))
            self.draw(part(HALVES, EIGHTHS), Path(b))
            self.assertEqual(outcome["one_head"], 1)
            self.assertEqual(outcome["stems_turned"], 1)
            names = sorted(p.name for p in Path(a).iterdir())
            self.assertEqual(names, sorted(f"s0_{d}.{s}" for d in ("one_head", "stems_turned")
                                           for s in ("png", "lmx", "staves.json")))
            for name in names:
                self.assertEqual((Path(a) / name).read_bytes(), (Path(b) / name).read_bytes(), name)
            self.assertEqual((Path(a) / "s0_one_head.lmx").read_text().strip(), linearize(part(HALVES, EIGHTHS)))
            turned = part(HALVES, EIGHTHS)
            stems_turned(turned)
            self.assertEqual((Path(a) / "s0_stems_turned.lmx").read_text().strip(), linearize(turned))
            one_head, other = (cv2.imread(str(Path(a) / f"s0_{d}.png")) for d in ("one_head", "stems_turned"))
            self.assertFalse(one_head.shape == other.shape and (one_head == other).all())

    def test_a_turned_drawing_whose_short_voice_crosses_staves_is_left_out(self):
        crossing = eighths("CDEF", 2, "down") + eighths("EDC", 2, "down") + note("B", 3, "eighth", 1, 2, "down", 2)
        with tempfile.TemporaryDirectory() as a:
            outcome = self.draw(part(HALVES, crossing), Path(a))
            self.assertEqual(outcome["one_head"], 1)
            self.assertEqual(outcome["stems_turned"], 0)
            self.assertEqual(outcome["short voice crosses staves"], 1)

    def test_a_system_without_a_one_head_place_writes_nothing(self):
        quarters = note("C", 5, "quarter", 2, 1, "up") + rest("quarter", 2, 1, 1) + rest("half", 4, 1, 1)
        with tempfile.TemporaryDirectory() as a:
            self.assertEqual(sum(self.draw(part(quarters, EIGHTHS), Path(a)).values()), 0)
            self.assertEqual(list(Path(a).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
