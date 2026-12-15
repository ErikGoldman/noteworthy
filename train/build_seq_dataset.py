"""Renders system crops with LMX transcriptions from our training scores, for the
sequence model (train_seq.py).

usage: build_seq_dataset.py --scores LIST.txt --out DIR [--systems-per-score K] [--workers W]
                            [--unmarked-tuplets] [--thick-beams] [--round-heads] [--marks]
                            [--tuplet-hiding {engravers,often}] [--varied-tuplet-looks] [--cross-staff-rests]
                            [--bars-per-system LOW-HIGH] [--fewest-bars N] [--widest RATIO]

Held-out scores (omr.held_out) and PDMX scores with a license conflict are left out. Each two-staff (piano) part is cut into systems of a few measures, which OLiMPiC's code
turns into self-contained parts: clefs and key repeated at each system start, the time
signature only where the score prints one (split_part_to_systems), as an engraver lays
them out. K random systems per score are rendered alone with Verovio under random
engraving options and cropped to their ink with random margins. Their LMX comes from
OLiMPiC's linearizer, as for the OLiMPiC and GrandStaff-LMX datasets.

With --unmarked-tuplets only systems with tuplets are taken, drawn without their numbers
(the first may stay): engravers mark the first triplets of a passage and leave the rest,
and a model that only ever saw numbers reads the others as plain notes.

Otherwise one system in five with tuplets hides every number (the first may stay), unless
--tuplet-hiding hides them by one of seq.tuplet_display's mixes: engravers, as real scores do (by
score, then by place in a run of like groups), or often, the same rule with far more scores hiding. --varied-tuplet-looks sets each score's printed numbers its own way: above
or below, bracketed or not, 3 or 3:2, some far from their notes, small, or in an arc (TODO 3c).

With --split-triplets only systems with triplet figures are taken, and some notes of each of their groups are
moved to the other staff (seq.split_triplets: one beamed group across the hands, as Mendelssohn writes a triplet
accompaniment), their numbers hidden as --unmarked-tuplets hides them; the label follows the print.

With --interlocking only systems with runs of sixteenths are taken, and a run a bar is split between two voices
whose notes alternate, each holding hidden rests where the other plays, on one staff or across the two
(seq.interlocking: Czerny's and Mendelssohn's figures); the label follows the print. --shared-beams is its successor
(seq.shared_beams): one voice's run crossing the staves under one beam, or two voices of a staff each running to the
barline, both beam levels labelled. With --turn-form FORM only systems that can take the form are taken, drawn as the
dev prints draw turn-taking (seq.turn_forms: a lone flagged note across the staves, a figure straddling the beat behind
a 16th rest, a lone voice over triplet pairs, graces stemmed down beside another voice); the label follows the print.

With --broken-beams only systems with a group whose second beam can break inside it are taken, and some such groups
are broken at the middle of the beats they span (seq.broken_beams: 2+2, 3+3, 4+4, as Op. 46 and Heller print them);
the label follows the print. With --long-accents only systems with accents are taken, and on most of them every
accent is drawn 2 to 5 interlines wide at its usual place (seq.long_accents), as Op. 46 and 138300 print them. With
--v-accents only systems with a strong accent on a stem-up note are taken, and those accents are placed below, drawn
as a V under the note (seq.v_accents), as Lemoine's plates print them. These two leave the label as it is, except
--v-accents dotted-rows, which also dots every note of each V note's beamed group, in drawing and label.

With --beamed-graces only systems with a beamed group are taken, and grace figures are put inside some groups
(seq.beamed_graces: Op. 67's slashed eighth among sixteenths); the label follows the print. Piloted 2026-12-02 and
not adopted: it invents graces on scans (MARKS.md). The set in the training mix is grace Q22's, drawn on --broken-beams'
systems by build_beamed_grace_crops.py. With --wide-staff-gaps the staves stand 8 to 11.5 interlines
apart (WIDE_STAFF_SPACING), as the Polish scans print them, the build otherwise drawn as without it.

With --thick-beams beams are drawn heavier, as on old plates and in copyists' hands, where
a single beam can be as thick as a printed double one. A model that only ever saw thin
beams counts them by thickness and reads such eighths as 16ths.

With --round-heads filled noteheads are round dots, as in copyists' hands.

With --marks random segnos and codas are added above bars, and an ottava passage over some
systems: 8va above either staff or 8vb below the lower, signed `8va` or `8` alone, its line dashed
or dotted, as plates vary (Polish 110 has a dotted `8` over each staff). A segno looks like an `8`,
and only 4% of real crops have any ottava. Bass-clef sharps follow old plates, with A sharp on the
top line: a model that knows only the modern layout reads five of them as three.

With --cross-staff-rests a cross-staff voice's rests are drawn on the staff of the notes beside them, as prints draw
them, in 2 of 3 systems holding such a rest (chosen by a hash, no random draw), wherever Verovio puts every moved glyph
on its staff; otherwise, and in the other systems, the system is drawn as written, exactly as without the option
(seq.cross_staff_rests; rests Solution Review option 2.1, MULTI_VOICE.md 2026-12-07). Each score's outcomes are counted
in its directory (CROSS_STAFF_RESTS_LOG) and summed at the end.

--bars-per-system puts another number of bars on a system (2-6 by default; 7-12 for long systems, on which a reader
trained on 2-6 loses bars: EXPERIMENTS.md 2026-12-11). A score's last system holds what is left, so a set of long
systems also needs --fewest-bars, which drops a system with fewer bars and draws the score's next one instead. --widest does the same for a crop wider than that many times its height: a 512-row
model squeezes a crop wider than 8 heights (seq.data.max_width), as 40% of 7-12-bar systems are. Each score's drops
are counted in its directory (KEPT_OUT_LOG) and summed at the end.

Labels give pitches as printed, ottavas as tokens (seq.ottava).

Writes DIR/samples/<score index>/s<k>.png + .lmx, and DIR/samples.train.txt listing
every sample. A score's directory is written whole or not at all, so an interrupted
run resumes where it stopped. Scores that hang inside Verovio are listed in
DIR/hung.txt and skipped by later runs. With --long-accents, a system dropped because one of its accents
could not be read is listed in its score's directory (UNREAD_ACCENTS_LOG), and the drops are counted at the end.
"""
from __future__ import annotations

import argparse
import copy
import json
import multiprocessing as mp
import os
import random
import re
import shutil
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import cairosvg
import cv2
import numpy as np
import verovio
from lxml import etree

from omr.fonts import use_smufl_fonts
from omr.held_out import is_held_out
from omr.pieces import pdmx_license_conflicts
from omr.render import FONTS, SVG_NS, UNITS_PER_INTERLINE_PER_UNIT, layout_svg
from seq.staff_positions import Staves, staff_count
from seq.joined_bars import with_bars_joined
from seq.beamed_graces import graces_in_beamed_groups
from seq.broken_beams import broken_second_beams
from seq.interlocking import interlocked
from seq.long_accents import UnreadAccent, has_accents, with_long_accents
from seq.shared_beams import shared_beams
from seq.turn_forms import FORMS as TURN_FORMS, turn_form
from seq.shared_heads import headless_groups_shown
from seq.split_triplets import split_triplets
from seq.note_x import head_x
from seq.ottava import TOKEN_ATTRIBUTE, move_octaves, notes_under_ottavas, written_part
from seq.barlines import barline_tokens_of, with_barline_tokens
from seq.time_symbols import TOKEN_OF_SYMBOL, token_of, with_time_symbol
from seq.tuplet_display import HIDING_MIXES, PLAIN_LOOK, ScoreTuplets, TupletDrawing, TupletLook, hide_as_engravers_do, set_look
from seq.tuplet_numbers import HIDDEN, START, starts_hidden_tuplet
from seq.tuplet_svg import restyle_tuplets
from seq.v_accents import V_ACCENT_DRAWINGS
from seq import cross_staff_rests, staccatissimo
from seq.break_slurs import slur_crosses_a_break, with_slurs_as_in_the_score
from seq.drawn_arcs import tag_arc_notes, with_arcs_as_drawn
from seq.grace_slash import SlashCounts, tag_slashed_graces, with_slashes_as_drawn

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("NW_DATA", ROOT / "data"))
sys.path.insert(0, str(DATA / "raw" / "olimpic" / "code" / "repo"))
from app.linearization.Linearizer import Linearizer  # noqa: E402
from app.linearization.vocabulary import PITCH_TOKENS  # noqa: E402
from app.symbolic.part_to_score import part_to_score  # noqa: E402
from app.symbolic.split_part_to_systems import split_part_to_systems  # noqa: E402

MEASURES_PER_SYSTEM = (2, 6)  # a system's bars, at random in this range (--bars-per-system)
MAX_TOKENS = 1000          # the model's sequence limit, with room for <bos>/<eos>
INTERLINE_PX = (14.0, 26.0)
MARGIN_INTERLINES = (0.5, 3.0)
HUNG_SCORE_S = 300         # a score not done by then is hung inside Verovio
UNREAD_ACCENTS_LOG = "unread_accents.txt"  # in a score's directory: each system dropped for an accent it could not read
KEPT_OUT_LOG = "kept_out.json"  # in a score's directory: systems drawn but dropped by --fewest-bars or --widest, by reason
CROSS_STAFF_RESTS_LOG = "cross_staff_rests.json"  # in a score's directory: moved_rests_sample's counts
GRACE_SLASHES_LOG = "grace_slashes.json"  # in a score's directory: its written samples' seq.grace_slash counts
ARCS_LOG = "arcs.json"  # in a score's directory: its written samples' seq.drawn_arcs counts
PART_NAME_HIDDEN = 0.85    # only a score's first system shows the instrument name
KEEP_FIRST_TUPLET_NUMBER = 0.5
TUPLET_NUMBERS_HIDDEN = 0.2  # of systems with tuplets, as engravers do once a passage settles
# Only a few percent of PDMX scores mark C or cut time, and only a score's first system shows it.
METER_SYMBOL_DRAWN = 0.3
METERS_WITH_SYMBOLS = {("4", "4"): "common", ("2", "2"): "cut"}
SINGLE_BEAM_THICKENING = (1.0, 2.6)
STACKED_BEAM_THICKENING = 1.35  # beyond this, stacked beams touch and their number is lost
ROUND_HEAD_RADIUS_INTERLINES = (0.42, 0.55)
# Some plates cut naturals small and thin, and at a page scan's resolution they look like sharps
# (Polish 055, 022, 087); Verovio's are large and clear.
NATURALS_SHRUNK = 0.3
# French and other 19th-century plates draw the quarter rest as a mirrored eighth rest (SMuFL
# restQuarterOld). Verovio never does; on OLiMPiC's scans seq512 reads it as an eighth rest and
# seq513 as a half rest (197 of 8,314 visible rests).
OLD_QUARTER_RESTS = 0.2
QUARTER_REST, OLD_QUARTER_REST = "E4E5", "E4F2"
PRINT_STROKES = 0.5  # with Style.print_strokes, the share of systems whose staccatissimos are drawn as short strokes
NATURAL_SCALE = (0.6, 0.85)
FILLED_NOTEHEAD = "#E0A4"  # SMuFL noteheadBlack; Verovio appends a per-file suffix
XLINK_HREF = "{http://www.w3.org/1999/xlink}href"
SVG_UNITS_PER_INTERLINE = 180
NOTEHEAD_CENTRE_UNITS = 106  # a glyph is placed by its left edge
REPEAT_MARK_CHANCE = 0.4
REPEAT_MARKS = ("segno", "segno", "coda")
OTTAVA_PASSAGE_CHANCE = 0.5
PLAIN_LINE_CHANCE = 0.25
SYSTEM_END_PASSAGE_CHANCE = 0.4  # Polish 023: an 8va line across whole systems
HOOKLESS_OTTAVA_CHANCE = 0.3
OTTAVA_PASSAGE_NOTES = (3, 40)
OTTAVA_DASHES = ("36 72", "18 54", "18 36", "60 60", "90 45")  # Verovio's own is the first
DOTTED_OTTAVA_CHANCE = 0.5
OTTAVA_DOTS = ("1 40", "1 60", "1 90")  # round caps make each 1-unit dash a dot
OTTAVA_LINE_THICKNESS = (0.1, 0.35)  # Verovio's default is 0.2 interlines
ALTERNATIVE_OTTAVA_SYMBOL_CHANCE = 0.5  # `8` alone, as on older plates, for `8va`
# Polish 023: an upright bold `8` over a chain of short slanted dashes. The model reads the sign
# when both are made Verovio's (an italic `8`, dots) and misses it when either is left as printed,
# and every music font's glyph is italic: plates set the sign in their own type.
TEXT_OTTAVA_CHANCE = 0.4
TEXT_OTTAVA_INTERLINES = (1.3, 2.3)  # the font size
TEXT_OTTAVA_FONTS = ("DejaVu Serif", "DejaVu Sans", "Ubuntu")
# SMuFL 8, 8va, 8vb, 8ba, 8vb (not 15 or 22), and what plates print for each
TEXT_OF_OTTAVA_GLYPH = {"#E510": ("8", "8."), "#E511": ("8", "8va", "8va.", "8ve"), "#E512": ("8", "8vb"),
                        "#E513": ("8", "8ba"), "#E51C": ("8", "8vb")}
CHAINED_OTTAVA_CHANCE = 0.3
CHAIN_LINK_INTERLINES = (0.25, 0.45)  # one dash and the gap after it
HIGHEST_OCTAVE, LOWEST_OCTAVE = 7, 1
F_CLEF, SHARP, NATURAL = "#E062", "#E262", "#E261"  # SMuFL; Verovio appends a per-file suffix
OCTAVE_UNITS = 3.5 * SVG_UNITS_PER_INTERLINE


# Printed systems are stretched to the page's width; ours are drawn as tight as they go. A share is
# spread out instead, by laying the system out on a page this much wider than it needs.
JUSTIFIED = 0.6
JUSTIFIED_STRETCH = (1.05, 1.35)


@dataclass(frozen=True)
class Style:
    """Departures from Verovio's engraving, for hands it does not draw."""
    thick_beams: bool = False
    round_heads: bool = False
    marks: bool = False
    joined_bars: bool = False  # some bars drawn as one, the label keeping them (seq.joined_bars)
    split_triplets: bool = False  # triplet groups split across the staves, numbers hidden (seq.split_triplets)
    interlocking: bool = False  # sixteenth runs split between two alternating voices (seq.interlocking)
    shared_beams: bool = False  # sixteenth runs shared across the hands or between two voices (seq.shared_beams)
    turn_form: str | None = None  # a seq.turn_forms name: turn-taking drawn as the dev prints draw it
    beamed_graces: bool = False  # grace figures inside beamed groups (seq.beamed_graces)
    wide_staff_gaps: bool = False  # staves WIDE_STAFF_SPACING apart, as some scans print them (8 to 11.5 interlines)
    broken_beams: bool = False  # second beams broken inside groups (seq.broken_beams)
    long_accents: bool = False  # accents drawn 2 to 5 interlines wide (seq.long_accents)
    v_accents: str | None = None  # a V_ACCENT_DRAWINGS name: stem-up strong accents drawn as a V below (seq.v_accents)
    print_strokes: bool = False  # on a share of systems, staccatissimo drawn as a plate's short stroke (seq.staccatissimo)
    headless_stems_shown: bool = False  # head-none notes Verovio hid shown with their stems (seq.shared_heads)
    cross_staff_rests: bool = False  # cross-staff voices' rests drawn on their neighbour's staff (seq.cross_staff_rests)
    justified: float = JUSTIFIED  # share of systems laid out on a wider page (justify)
    justified_stretch: tuple[float, float] = JUSTIFIED_STRETCH  # how much wider, drawn uniformly
    last_line_justified: float | None = None  # Verovio's minLastJustification (None: its default)


@dataclass(frozen=True)
class Systems:
    """How a score is cut into systems, and which drawn systems are kept."""
    bars: tuple[int, int] = MEASURES_PER_SYSTEM
    fewest_bars: int | None = None  # a drawn system with fewer bars is dropped, the score's next one drawn
    widest: float | None = None  # likewise a crop wider than this many times its height

    def kept_out(self, image: np.ndarray, lmx: str) -> str | None:
        """Why a drawn system is dropped, or None."""
        if self.fewest_bars is not None and lmx.split().count("measure") < self.fewest_bars:
            return "too few bars"
        if self.widest is not None and image.shape[1] > self.widest * image.shape[0]:
            return "too wide"
        return None


def bar_range(text: str) -> tuple[int, int]:
    low, high = (int(n) for n in text.split("-"))
    if not 1 <= low <= high:
        raise argparse.ArgumentTypeError(f"bars per system are LOW-HIGH with 1 <= LOW <= HIGH, not {text!r}")
    return low, high


def is_training_score(source: str, conflicts: set[str]) -> bool:
    """Not held out, and not a PDMX score with a license conflict (pdmx_license_conflicts)."""
    return bool(source.strip()) and not is_held_out(Path(source)) and Path(source).name not in conflicts


def load_musicxml(path: Path) -> ET.Element:
    if path.suffix == ".mxl":
        with zipfile.ZipFile(path) as z:
            container = ET.fromstring(z.read("META-INF/container.xml"))
            rootfile = container.find(".//{*}rootfile").get("full-path")
            return ET.fromstring(z.read(rootfile))
    return ET.parse(path).getroot()


def piano_part(score: ET.Element) -> ET.Element | None:
    """The first part notated on two staves."""
    for part in score.findall("part"):
        staves = part.find("measure/attributes/staves")
        if staves is not None and staves.text == "2":
            return part
    return None


def without_octave_clefs(part: ET.Element) -> None:
    """Plain clefs for octave clefs (a treble clef with an 8 below, 2% of piano parts). Our clef
    tokens have no octave and labels give sounding pitch, so a crop drawn with the 8 would put
    every note an octave from its label's; drawn plain, the notes sit where they sound."""
    for clef in part.iter("clef"):
        for change in clef.findall("clef-octave-change"):
            clef.remove(change)


def break_into_systems(part: ET.Element, rng: random.Random, bars: tuple[int, int] = MEASURES_PER_SYSTEM) -> None:
    """Replaces the part's layout with system breaks every few measures, at random in bars (low, high)."""
    measures = part.findall("measure")
    for m in measures:
        for p in m.findall("print"):
            m.remove(p)
    k = 0
    while k < len(measures):
        if k:
            measures[k].insert(0, ET.Element("print", {"new-system": "yes"}))
        k += rng.randint(*bars)


def hide_part_name(score: ET.Element) -> None:
    for name in score.iter("part-name"):
        name.text = ""


def has_tuplets(part: ET.Element) -> bool:
    return part.find(".//time-modification") is not None


def hide_tuplet_numbers(part: ET.Element, rng: random.Random) -> None:
    starts = [t for t in part.iter("tuplet") if t.get("type") == "start"]
    keep_first = rng.random() < KEEP_FIRST_TUPLET_NUMBER
    for tuplet in starts[1:] if keep_first else starts:
        tuplet.set("show-number", "none")
        tuplet.set("bracket", "no")


def draw_tuplet_numbers(part: ET.Element, unmarked: bool, tuplets: ScoreTuplets, rng: random.Random) -> None:
    """Which numbers the system hides: all for the unmarked set (the first may stay), else as the
    score's engraver would (tuplets.hiding), else the blind rule; then the score's look."""
    if unmarked:
        hide_tuplet_numbers(part, rng)
    elif tuplets.hiding is not None:
        hide_as_engravers_do(part, tuplets.hiding, rng)
    elif has_tuplets(part) and rng.random() < TUPLET_NUMBERS_HIDDEN:
        hide_tuplet_numbers(part, rng)
    set_look(part, tuplets.look)


def draw_some_meters_as_symbols(part: ET.Element, rng: random.Random) -> None:
    """Some 4/4 and 2/2 signatures drawn as C and cut-C, for labels and image alike."""
    for time in part.iter("time"):
        symbol = METERS_WITH_SYMBOLS.get((time.findtext("beats"), time.findtext("beat-type")))
        if symbol and time.get("symbol") not in TOKEN_OF_SYMBOL and rng.random() < METER_SYMBOL_DRAWN:
            time.set("symbol", symbol)


class WrittenLinearizer(Linearizer):
    """OLiMPiC's linearizer, with each tagged note's ottava token straight after its pitch,
    each measure's barline signs as tokens (seq.barlines), time signatures' symbols
    (seq.time_symbols), tuplets whose number is not drawn (seq.tuplet_numbers) and, with staccatissimo, the
    staccatissimo token (seq.staccatissimo; without it the mark is labelled as nothing, as OLiMPiC's linearizer does)."""
    def __init__(self, labels_staccatissimo: bool = False):
        super().__init__(errout=None)
        self.labels_staccatissimo = labels_staccatissimo

    def process_measure(self, measure: ET.Element):
        start = len(self.output_tokens)
        super().process_measure(measure)
        self.output_tokens[start:] = with_barline_tokens(self.output_tokens[start:], *barline_tokens_of(measure))

    def process_time_signature(self, time: ET.Element):
        super().process_time_signature(time)
        self.output_tokens[:] = with_time_symbol(self.output_tokens, token_of(time))

    def process_note(self, note: ET.Element, measure: ET.Element):
        self._ottava_token = note.get(TOKEN_ATTRIBUTE)
        self._hides_tuplet_number = starts_hidden_tuplet(note)
        super().process_note(note, measure)

    def _process_extended_notations(self, note: ET.Element):
        start = len(self.output_tokens)
        super()._process_extended_notations(note)
        if self.labels_staccatissimo and staccatissimo.has_staccatissimo(note):
            self.output_tokens[start:] = staccatissimo.with_token(self.output_tokens[start:])

    def _emit(self, token: str):
        super()._emit(token)
        if token in PITCH_TOKENS and self._ottava_token:
            self.output_tokens.append(self._ottava_token)
        if token == START and self._hides_tuplet_number:
            self.output_tokens.append(HIDDEN)


def linearize(part: ET.Element, with_staccatissimo: bool = False) -> str:
    linearizer = WrittenLinearizer(with_staccatissimo)
    linearizer.process_part(written_part(part))
    return " ".join(linearizer.output_tokens)


def ottavas_drawn_as_labelled(tk: verovio.toolkit, part: ET.Element, neighbours: tuple[int, int] = (0, 0)) -> bool:
    """False if Verovio shifted other notes than the labels say. A sign holds for its whole
    staff, as in MuseScore, but Verovio leaves out some voices of the same staff. neighbours:
    the measures drawn before and after the system (with_neighbours), which are not counted."""
    labelled = len(notes_under_ottavas(part))
    if not labelled:
        return True
    measures = re.split(r"<measure\b", tk.getMEI())[1:]
    own = measures[neighbours[0]:len(measures) - neighbours[1]]
    notes = [dict(re.findall(r'(oct(?:\.ges)?)="(\d+)"', note)) for m in own for note in re.findall(r"<note [^>]*>", m)]
    return labelled == sum(note.get("oct") != note.get("oct.ges", note.get("oct")) for note in notes)


def direction(child: ET.Element, staff: int, placement: str = "above") -> ET.Element:
    element = ET.Element("direction", placement=placement)
    ET.SubElement(element, "direction-type").append(child)
    ET.SubElement(element, "staff").text = str(staff)
    return element


def add_repeat_mark(part: ET.Element, rng: random.Random) -> None:
    """A segno or coda at the start of a random bar. Neither changes a single label."""
    measure = rng.choice(part.findall("measure"))
    first_note = next(i for i, e in enumerate(measure) if e.tag == "note")
    measure.insert(first_note, direction(ET.Element(rng.choice(REPEAT_MARKS)), 1))


def first_voice_notes(measure: ET.Element, staff: int) -> list[int]:
    """Where in the measure the staff's first voice has a note, chord members and graces left out."""
    on_staff = [(i, e) for i, e in enumerate(measure) if e.tag == "note" and e.findtext("staff", "1") == str(staff)]
    voice = on_staff[0][1].findtext("voice", "1") if on_staff else None
    return [i for i, e in on_staff if e.findtext("voice", "1") == voice and e.find("chord") is None and e.find("grace") is None]


def passage(part: ET.Element, staff: int, rng: random.Random) -> tuple[tuple[ET.Element, int], tuple[ET.Element, int]] | None:
    """A random run of the staff's first voice, within a bar or across several: where its first
    note is, and where the element after its last note (and that note's chord) goes. Some runs
    take the whole system from one end, as a sign carried over a system break does."""
    places = [(m, i) for m in part.findall("measure") for i in first_voice_notes(m, staff)]
    shortest, longest = OTTAVA_PASSAGE_NOTES
    if len(places) < shortest:
        return None
    start = rng.randrange(len(places) - shortest + 1)
    stop = min(len(places), start + rng.randint(shortest, longest)) - 1
    if rng.random() < SYSTEM_END_PASSAGE_CHANCE:
        start, stop = (0, stop) if rng.random() < 0.5 else (start, len(places) - 1)
    (first_measure, first), (last_measure, last) = places[start], places[stop]
    after_last = last + 1
    while after_last < len(last_measure) and last_measure[after_last].find("chord") is not None:
        after_last += 1
    return (first_measure, first), (last_measure, after_last)


def spanned(part: ET.Element, staff: int, placement: str, start: ET.Element, stop: ET.Element, rng: random.Random) -> bool:
    """Puts start and stop around a random passage of the staff; False if it has none."""
    found = passage(part, staff, rng)
    if found is None:
        return False
    (first_measure, first), (last_measure, after_last) = found
    # Stop first: in a one-bar passage the start's insertion would move it.
    last_measure.insert(after_last, direction(stop, staff, placement))
    first_measure.insert(first, direction(start, staff, placement))
    return True


def add_ottava_passage(part: ET.Element, rng: random.Random) -> None:
    """An 8va over a run of either staff or an 8vb under the lower one. The notes move the other
    way first, so they are drawn where the music has them and only the sign is new."""
    if next(part.iter("octave-shift"), None) is not None:
        return
    staff, kind, placement = rng.choice([(1, "down", "above"), (2, "up", "below"), (2, "down", "above")])
    if not spanned(part, staff, placement, ET.Element("octave-shift", type=kind, size="8"),
                   ET.Element("octave-shift", type="stop", size="8"), rng):
        return
    for note, octaves in notes_under_ottavas(part):
        move_octaves(note, octaves)
        if not LOWEST_OCTAVE <= int(note.findtext("pitch/octave")) <= HIGHEST_OCTAVE:
            raise ValueError("the passage leaves the piano's range")


def add_plain_line(part: ET.Element, rng: random.Random) -> None:
    """A solid line with no sign between the staves, over a run of notes, and no label: plates
    have such lines, and a model that knows only 8va lines reads one as a sign (Polish 049)."""
    staff, placement = rng.choice([(1, "below"), (2, "above")])
    spanned(part, staff, placement, ET.Element("bracket", type="start", number="2", **{"line-end": "none", "line-type": "solid"}),
            ET.Element("bracket", type="stop", number="2", **{"line-end": "none"}), rng)


def add_marks(part: ET.Element, rng: random.Random) -> None:
    if rng.random() < REPEAT_MARK_CHANCE:
        add_repeat_mark(part, rng)
    if rng.random() < OTTAVA_PASSAGE_CHANCE:
        add_ottava_passage(part, rng)
    if rng.random() < PLAIN_LINE_CHANCE:
        add_plain_line(part, rng)


EDGE_MARGINS = ("rightMarginClef", "rightMarginKeySig", "rightMarginMeterSig", "leftMarginRightBarLine")
EDGE_MARGIN_UNITS = (1.0, 2.0)   # Verovio's default and its maximum, in half staff spaces


STAFF_SPACING = (6, 16)  # Verovio's spacingStaff, half interlines between the staves: 3 to 8 interlines
WIDE_STAFF_SPACING = (16, 23)  # 8 to 11.5 interlines, the Polish dev scans' gaps


def staff_spacing(rng: random.Random, wide: bool) -> int:
    """The gap between the staves. The wide range maps the usual draw onto its own, so a wide build takes the same
    random draws as a plain one and differs from it in the gap alone."""
    drawn = rng.randint(*STAFF_SPACING)
    if not wide:
        return drawn
    (lo, hi), (wide_lo, wide_hi) = STAFF_SPACING, WIDE_STAFF_SPACING
    return round(wide_lo + (drawn - lo) * (wide_hi - wide_lo) / (hi - lo))


def engraving_options(rng: random.Random, wide_staff_gaps: bool = False) -> dict:
    return {
        "font": rng.choice(FONTS), "breaks": "none", "adjustPageWidth": True, "adjustPageHeight": True,
        "pageMarginLeft": 0, "pageMarginRight": 0, "pageMarginTop": 0, "pageMarginBottom": 0,
        "header": "none", "footer": "none", "unit": 9.0, "scale": 100,
        "spacingStaff": staff_spacing(rng, wide_staff_gaps), "spacingLinear": rng.uniform(0.15, 0.4),
        "spacingNonLinear": rng.uniform(0.45, 0.75), "staffLineWidth": rng.uniform(0.1, 0.3),
        "stemWidth": rng.uniform(0.1, 0.35), "barLineWidth": rng.uniform(0.15, 0.5),
        "ledgerLineThickness": rng.uniform(0.15, 0.4), "beamMaxSlope": rng.randint(5, 20),
        "svgBoundingBoxes": False, "svgHtml5": False,
        # Room at a system's edges, from Verovio's tightest to as much as it allows (prints leave more):
        # where a tie or slur runs on from or to the next system (with_neighbours), its half arc
        # fills it. Every system gets it, so that the room itself tells nothing.
        **{margin: rng.uniform(*EDGE_MARGIN_UNITS) for margin in EDGE_MARGINS},
    }


def ottava_options(rng: random.Random) -> dict:
    return {"octaveAlternativeSymbols": rng.random() < ALTERNATIVE_OTTAVA_SYMBOL_CHANCE,
            "octaveLineThickness": rng.uniform(*OTTAVA_LINE_THICKNESS)}


def polygon_points(polygon: etree._Element) -> list[tuple[float, float]]:
    return [tuple(map(float, point.split(","))) for point in polygon.get("points").split()]


def thickened(corners: list[tuple[float, float]], factor: float) -> list[tuple[float, float]]:
    """A beam's four corners, spread about its centre line at each end."""
    by_x = sorted(range(4), key=lambda i: corners[i][0])
    out = list(corners)
    for top, bottom in (by_x[:2], by_x[2:]):
        middle = (corners[top][1] + corners[bottom][1]) / 2
        for i in (top, bottom):
            out[i] = (corners[i][0], middle + (corners[i][1] - middle) * factor)
    return out


def overlap_in_x(a: list[tuple[float, float]], b: list[tuple[float, float]]) -> bool:
    return min(x for x, _ in a) < max(x for x, _ in b) and min(x for x, _ in b) < max(x for x, _ in a)


def thicken_beams(svg: bytes, factor: float) -> bytes:
    """The SVG with single beams thickened by factor, stacked ones as far as they stay apart."""
    root = etree.fromstring(svg)
    for group in root.iter(f"{{{SVG_NS}}}g"):
        if "beam" not in group.get("class", "").split():
            continue
        polygons = [p for p in group.findall(f"{{{SVG_NS}}}polygon") if len(p.get("points").split()) == 4]
        corners = [polygon_points(p) for p in polygons]
        for polygon, own in zip(polygons, corners):
            stacked = any(other is not own and overlap_in_x(own, other) for other in corners)
            drawn = thickened(own, min(factor, STACKED_BEAM_THICKENING) if stacked else factor)
            polygon.set("points", " ".join(f"{x:.1f},{y:.1f}" for x, y in drawn))
    return etree.tostring(root)


def round_noteheads(svg: bytes, radius_interlines: float) -> bytes:
    """The SVG with filled noteheads drawn as circles."""
    root = etree.fromstring(svg)
    for group in root.iter(f"{{{SVG_NS}}}g"):
        if "notehead" not in group.get("class", "").split():
            continue
        for glyph in group.findall(f"{{{SVG_NS}}}use"):
            position = re.match(r"translate\(([-\d.]+),\s*([-\d.]+)\)", glyph.get("transform", ""))
            if position and glyph.get(XLINK_HREF, "").startswith(FILLED_NOTEHEAD):
                circle = etree.Element(f"{{{SVG_NS}}}circle", cx=str(float(position[1]) + NOTEHEAD_CENTRE_UNITS),
                                       cy=position[2], r=str(radius_interlines * SVG_UNITS_PER_INTERLINE))
                group.replace(glyph, circle)
    return etree.tostring(root)


def chained(line: etree._Element, link: float) -> None:
    """The straight line as a chain of short dashes slanted up to the right."""
    x0, y, x1, _ = map(float, re.findall(r"[-\d.]+", line.get("d")))
    rise = link * 0.3
    links = [f"M{x:.0f} {y + rise:.0f} L{x + link * 0.6:.0f} {y - rise:.0f}" for x in np.arange(x0, x1 - link * 0.6, link)]
    line.set("d", " ".join(links))
    line.attrib.pop("stroke-dasharray", None)
    line.set("stroke-linecap", "round")


@dataclass(frozen=True)
class OttavaType:
    font: str
    bold: bool
    italic: bool
    size_interlines: float
    choice: float  # picks the wording among a glyph's

    @staticmethod
    def drawn(rng: random.Random) -> "OttavaType":
        return OttavaType(rng.choice(TEXT_OTTAVA_FONTS), rng.random() < 0.6, rng.random() < 0.3,
                          rng.uniform(*TEXT_OTTAVA_INTERLINES), rng.random())


def with_text_ottava(group: etree._Element, glyph: etree._Element, wordings: tuple[str, ...], kind: OttavaType) -> None:
    """The sign set in a text font in place of Verovio's glyph, centred on its line, which then
    starts just after it."""
    x = float(re.match(r"translate\(([-\d.]+),", glyph.get("transform"))[1])
    size = kind.size_interlines * SVG_UNITS_PER_INTERLINE
    wording = wordings[int(kind.choice * len(wordings))]
    lines = group.findall(f"{{{SVG_NS}}}path")
    line_y = float(re.findall(r"[-\d.]+", lines[0].get("d"))[1]) if lines else float(re.search(r",\s*([-\d.]+)\)", glyph.get("transform"))[1])
    text = etree.Element(f"{{{SVG_NS}}}text", x=f"{x:.0f}", y=f"{line_y + 0.36 * size:.0f}",
                         attrib={"font-family": kind.font, "font-size": f"{size:.0f}",
                                 "font-weight": "bold" if kind.bold else "normal", "font-style": "italic" if kind.italic else "normal"})
    text.text = wording
    group.replace(glyph, text)
    for line in lines:
        _, y, x1, _ = re.findall(r"[-\d.]+", line.get("d"))
        line.set("d", f"M{x + (0.6 * len(wording) + 0.15) * size:.0f} {y} L{x1} {y}")


def with_headroom(root: etree._Element, units: float) -> None:
    """More room above the drawing, at the same scale: a sign set in type can stand taller than
    the glyph Verovio sized the page for."""
    inner = root.find(f"{{{SVG_NS}}}svg")
    x, y, width, height = map(float, inner.get("viewBox").split())
    px_per_unit = float(root.get("height").removesuffix("px")) / height
    inner.set("viewBox", f"{x} {y - units} {width} {height + units}")
    root.set("height", f"{int(round((height + units) * px_per_unit))}px")


def restyle_ottava_lines(svg: bytes, rng: random.Random) -> bytes:
    """Dashed, dotted or chained, as plates vary, and at times set in a text font; Verovio draws
    only its own dashes and its music font's italic glyph."""
    dotted = rng.random() < DOTTED_OTTAVA_CHANCE
    dashes = rng.choice(OTTAVA_DOTS if dotted else OTTAVA_DASHES)
    chain = rng.uniform(*CHAIN_LINK_INTERLINES) * SVG_UNITS_PER_INTERLINE if rng.random() < CHAINED_OTTAVA_CHANCE else None
    text_type = OttavaType.drawn(rng) if rng.random() < TEXT_OTTAVA_CHANCE else None
    set_in_type = False
    root = etree.fromstring(svg)
    for group in root.iter(f"{{{SVG_NS}}}g"):
        if "octave" in group.get("class", "").split():
            if text_type:
                for glyph in group.findall(f"{{{SVG_NS}}}use"):
                    wordings = TEXT_OF_OTTAVA_GLYPH.get(glyph.get(XLINK_HREF, "")[:5])
                    if wordings:
                        with_text_ottava(group, glyph, wordings, text_type)
                        set_in_type = True
            for line in group.findall(f"{{{SVG_NS}}}path"):
                if chain:
                    chained(line, chain)
                else:
                    line.set("stroke-dasharray", dashes)
                    line.set("stroke-linecap", "round" if dotted else "butt")
            if rng.random() < HOOKLESS_OTTAVA_CHANCE:  # the sign goes on past the system's end
                for hook in group.findall(f"{{{SVG_NS}}}polyline"):
                    group.remove(hook)
    if set_in_type:
        with_headroom(root, text_type.size_interlines * SVG_UNITS_PER_INTERLINE)
    return etree.tostring(root)


def groups_of_class(root: etree._Element, name: str) -> list[etree._Element]:
    return [g for g in root.iter(f"{{{SVG_NS}}}g") if name in g.get("class", "").split()]


def raise_bass_a_sharp(svg: bytes) -> bytes:
    """The SVG with the fifth sharp of bass-clef signatures an octave up, on the top line."""
    root = etree.fromstring(svg)
    for staff in groups_of_class(root, "staff"):
        glyphs = lambda group: group.findall(f".//{{{SVG_NS}}}use")
        if not any(u.get(XLINK_HREF, "").startswith(F_CLEF) for clef in groups_of_class(staff, "clef") for u in glyphs(clef)):
            continue
        for signature in groups_of_class(staff, "keySig"):
            sharps = [u for u in glyphs(signature) if u.get(XLINK_HREF, "").startswith(SHARP)]
            if len(sharps) >= 5:
                x, y = re.match(r"translate\(([-\d.]+),\s*([-\d.]+)\)", sharps[4].get("transform")).groups()
                sharps[4].set("transform", sharps[4].get("transform").replace(f"translate({x}, {y})", f"translate({x}, {float(y) - OCTAVE_UNITS})"))
    return etree.tostring(root)


def shrink_naturals(svg: bytes, factor: float) -> bytes:
    """The SVG with the naturals before notes drawn smaller, from their left edge."""
    root = etree.fromstring(svg)
    for accidental in groups_of_class(root, "accid"):
        for glyph in accidental.findall(f"{{{SVG_NS}}}use"):
            if glyph.get(XLINK_HREF, "").startswith(NATURAL):
                glyph.set("transform", re.sub(r"scale\(([-\d.]+),\s*([-\d.]+)\)",
                                              lambda m: f"scale({float(m[1]) * factor}, {float(m[2]) * factor})",
                                              glyph.get("transform", "")))
    return etree.tostring(root)


def glyph_path(font: str, code: str) -> str:
    """The outline of a SMuFL glyph in one of Verovio's fonts (its files have no namespace)."""
    return etree.parse(str(Path(verovio.__file__).parent / "data" / font / f"{code}.xml")).find("path").get("d")


def old_quarter_rests(svg: bytes, font: str) -> bytes:
    """The SVG with its quarter rests drawn in the old style, by redefining the glyph."""
    root = etree.fromstring(svg)
    for definition in root.iter(f"{{{SVG_NS}}}g"):
        if definition.get("id", "").startswith(QUARTER_REST + "-"):
            definition.find(f"{{{SVG_NS}}}path").set("d", glyph_path(font, OLD_QUARTER_REST))
    return etree.tostring(root)


PITCH_TOKEN = re.compile(r"^[A-G]\d$")


def open_at_an_edge(lmx: str) -> bool:
    """A tie or slur that runs on from the system before or into the one after: a page draws it as
    a half arc from or to the system's edge"""
    open_ties, slurs, pitch = set(), 0, None
    for token in lmx.split():
        if PITCH_TOKEN.match(token):
            pitch = token
        elif token == "tied:start":
            open_ties.add(pitch)
        elif token == "tied:stop":
            if pitch not in open_ties:
                return True
            open_ties.discard(pitch)
        elif token == "slur:start":
            slurs += 1
        elif token == "slur:stop":
            if slurs == 0:
                return True
            slurs -= 1
    return bool(open_ties) or slurs > 0


def notes_only(measure: ET.Element) -> ET.Element:
    """A neighbouring measure with nothing but its notes: no clef, key or time of its own (Verovio
    would draw a courtesy signature at the line's end) and no directions (an ottava would reach
    into the system, against its label). Only ties and slurs then cross the break."""
    measure = copy.deepcopy(measure)
    for child in list(measure):
        if child.tag == "direction":
            measure.remove(child)
        elif child.tag == "attributes":
            for change in child.findall("clef") + child.findall("key") + child.findall("time"):
                child.remove(change)
    return measure


def notes_only_attributes(attributes: ET.Element) -> ET.Element:
    """The system's opening attributes for the measure set before it, without its time signature:
    a time change that opens the system must still be drawn there"""
    attributes = copy.deepcopy(attributes)
    for time in attributes.findall("time"):
        attributes.remove(time)
    return attributes


def with_neighbours(systems: list, i: int) -> tuple[ET.Element, tuple[int, int]]:
    """The system's part between the last measure of the system before and the first of the one
    after, each on a line of its own, so that Verovio splits the ties and slurs across the breaks
    as on a page (its slurs paired as in the whole score, those running further closed in those
    measures: seq.break_slurs); and how many measures stand before and after it (the first is
    also the system's line among those drawn)"""
    part = copy.deepcopy(systems[i].part)
    first = part.find("measure")
    before = after = None
    if i > 0:
        before = notes_only(systems[i - 1].part.findall("measure")[-1])
        before.insert(0, notes_only_attributes(first.find("attributes")))
        part.insert(list(part).index(first), before)
        first.insert(0, ET.Element("print", {"new-system": "yes"}))
    if i + 1 < len(systems):
        after = notes_only(systems[i + 1].part.find("measure"))
        after.insert(0, ET.Element("print", {"new-system": "yes"}))
        part.append(after)
    earlier = [m for system in systems[:i] for m in system.part.findall("measure")][:-1]
    later = [m for system in systems[i + 1:] for m in system.part.findall("measure")][1:]
    with_slurs_as_in_the_score(part, before, after, earlier, later)
    return part, (int(before is not None), int(after is not None))


def drawn_part_and_line(in_order: list, i: int, label_part: ET.Element, lmx: str
                        ) -> tuple[ET.Element, tuple[int, int] | None]:
    """What Verovio draws for system i of the score's systems (in_order) with label_part (linearized: lmx) as its
    label part, and the measures drawn before and after it (with_neighbours) when a tie or slur runs on from or into
    the systems beside it: a tie as the label shows (open_at_an_edge), a slur as the score pairs it, which the label's
    count of slur marks misses where a continued slur's stop and an open one's start cancel out."""
    systems = list(in_order)
    systems[i] = copy.copy(systems[i])
    systems[i].part = label_part
    if not open_at_an_edge(lmx) and not slur_crosses_a_break([s.part for s in systems], i):
        return label_part, None
    return with_neighbours(systems, i)


def only_line(svg: bytes, line: int) -> bytes:
    """The page with one system left on it"""
    root = etree.fromstring(svg)
    for k, system in enumerate(groups_of_class(root, "system")):
        if k != line:
            system.getparent().remove(system)
    return etree.tostring(root)


def justify(tk: verovio.toolkit, musicxml: str, options: dict, stretch: float) -> None:
    """Lays the loaded score out again, its lines spread over a page `stretch` times their natural
    width (in Verovio's units, the width of the page it drew). Verovio justifies a lone line only
    with encoded breaks."""
    natural = float(re.search(r'width="([\d.]+)px"', tk.renderToSVG(1)).group(1))
    options |= {"adjustPageWidth": False, "pageWidth": round(natural * stretch), "breaks": "encoded"}
    tk.setOptions(options)
    tk.loadData(musicxml)


def staff_lines_only(svg: bytes) -> bytes:
    """The page with nothing drawn but its staves' lines (each staff group's own paths), and the
    styles and definitions they are drawn with."""
    root = etree.fromstring(svg)
    lines = [p for staff in groups_of_class(root, "staff") for p in staff if p.tag == f"{{{SVG_NS}}}path"]
    styling = [e for e in root.iter(f"{{{SVG_NS}}}style", f"{{{SVG_NS}}}defs")]
    keep = set(lines) | set(styling) | {a for e in lines + styling for a in e.iterancestors()}
    for element in [e for e in root.iter() if e not in keep and e.getparent() in keep]:
        element.getparent().remove(element)
    return etree.tostring(root)


def drawn_staves(lines: np.ndarray) -> Staves | None:
    """Staff centres and interline in an image of staff lines alone: its rows of ink, five to a
    staff. None unless the lines come in fives."""
    rows = np.nonzero((lines < 250).any(axis=1))[0]
    if len(rows) == 0:
        return None
    centres = [run.mean() for run in np.split(rows, np.nonzero(np.diff(rows) > 1)[0] + 1)]
    if len(centres) % 5:
        return None
    staves = [centres[i:i + 5] for i in range(0, len(centres), 5)]
    return Staves(tuple(float(s[2]) for s in staves), float(np.mean([np.diff(s).mean() for s in staves])))


def rasterized(svg: bytes) -> np.ndarray:
    return cv2.imdecode(np.frombuffer(cairosvg.svg2png(bytestring=svg, background_color="white"), np.uint8),
                        cv2.IMREAD_GRAYSCALE)


@dataclass(frozen=True)
class DrawnSystem:
    """A rendered system: the crop, its staves, its label heads' x (see render_system), and the SVG it
    was rasterized from with where the crop's top-left corner falls in that raster (row, column), so that
    anything else drawn from the same SVG lines up with the crop."""
    image: np.ndarray
    staves: Staves | None
    x: list[float | None] | None
    svg: bytes
    origin: tuple[int, int]


def render_system(tk: verovio.toolkit, musicxml: str, rng: random.Random, style: Style = Style(),
                  line: int | None = None, look: TupletLook = PLAIN_LOOK, label_part: ET.Element | None = None
                  ) -> tuple[np.ndarray, Staves | None, list[float | None] | None] | None:
    """The system as a grayscale image cropped to its ink plus a random margin, its staves there, from
    the drawing (None if its lines do not come in fives), and with label_part (the part the label was
    written from, drawn as it is) each label head's x across the crop (seq.note_x.head_x). With line,
    the score holds neighbouring measures on lines of their own (with_neighbours), and only that line is
    drawn."""
    drawn = drawn_system(tk, musicxml, rng, style, line, look, label_part)
    return None if drawn is None else (drawn.image, drawn.staves, drawn.x)


def drawn_system(tk: verovio.toolkit, musicxml: str, rng: random.Random, style: Style = Style(),
                 line: int | None = None, look: TupletLook = PLAIN_LOOK, label_part: ET.Element | None = None
                 ) -> DrawnSystem | None:
    """render_system's drawing, with the SVG and the crop's place in its raster."""
    options = engraving_options(rng, style.wide_staff_gaps)
    if style.last_line_justified is not None:
        options["minLastJustification"] = style.last_line_justified
    if style.marks:
        options |= ottava_options(rng)
    if line is not None:
        options["breaks"] = "encoded"
    tk.setOptions(options)
    if not tk.loadData(musicxml) or tk.getPageCount() != 1:
        return None
    if rng.random() < style.justified:
        justify(tk, musicxml, options, rng.uniform(*style.justified_stretch))
        if tk.getPageCount() != 1:
            return None
    interline = rng.uniform(*INTERLINE_PX)
    drawn = tk.renderToSVG(1)
    if look != PLAIN_LOOK:
        drawn = restyle_tuplets(drawn.encode(), look, UNITS_PER_INTERLINE_PER_UNIT * options["unit"], rng).decode()
    svg = layout_svg(tk, drawn, interline / (UNITS_PER_INTERLINE_PER_UNIT * options["unit"]))
    if style.thick_beams:
        svg = thicken_beams(svg, rng.uniform(*SINGLE_BEAM_THICKENING))
    if style.round_heads:
        svg = round_noteheads(svg, rng.uniform(*ROUND_HEAD_RADIUS_INTERLINES))
    if style.marks:
        svg = raise_bass_a_sharp(restyle_ottava_lines(svg, rng))
    if rng.random() < NATURALS_SHRUNK:
        svg = shrink_naturals(svg, rng.uniform(*NATURAL_SCALE))
    if rng.random() < OLD_QUARTER_RESTS:
        svg = old_quarter_rests(svg, options["font"])
    if style.print_strokes and rng.random() < PRINT_STROKES:
        svg = staccatissimo.as_print_strokes(svg, options["font"], rng)
    if line is not None:
        svg = only_line(svg, line)
    if style.long_accents:
        svg = with_long_accents(svg, rng, SVG_UNITS_PER_INTERLINE)
    if style.headless_stems_shown:
        svg = headless_groups_shown(svg)
    use_smufl_fonts()  # music symbols in text (tempo marks) need the SMuFL fonts in cairo
    image = rasterized(svg)
    ys, xs = np.nonzero(image < 128)
    if len(ys) == 0:
        return None
    m = [int(rng.uniform(*MARGIN_INTERLINES) * interline) for _ in range(4)]
    crop = image[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    staves = drawn_staves(rasterized(staff_lines_only(svg)))
    in_crop = staves and Staves(tuple(c - ys.min() + m[0] for c in staves.centres), staves.interline)
    x = (head_x(label_part, tk.getMEI(), svg, xs.min() - m[2], crop.shape[1] + m[2] + m[3])
         if label_part is not None else None)
    image = cv2.copyMakeBorder(crop, m[0], m[1], m[2], m[3], cv2.BORDER_CONSTANT, value=255)
    return DrawnSystem(image, in_crop, x, svg, (int(ys.min()) - m[0], int(xs.min()) - m[2]))


def write_sample(stem: Path, image: np.ndarray, staves: Staves, x: list[float | None] | None, lmx: str) -> None:
    """A crop, its label, its staves as drawn (find_staff_positions.py reads them), and where given each
    label head's x across the crop (<stem>.x.json, seq.note_x)."""
    cv2.imwrite(str(stem.with_suffix(".png")), image)
    stem.with_suffix(".lmx").write_text(lmx + "\n")
    stem.with_suffix(".staves.json").write_text(json.dumps([*staves.centres, staves.interline]))
    if x is not None:
        stem.with_suffix(".x.json").write_text(json.dumps(x))


def row_resized(row: float, factor: float) -> float:
    """Where a row lands when its image is resized by factor: cv2.resize scales pixel centres,
    not edges, so row 0 of an image halved lies between rows 0 and 1 of the original."""
    return (row + 0.5) * factor - 0.5


@dataclass(frozen=True)
class Sample:
    drawn: DrawnSystem
    lmx: str
    slashes: SlashCounts = SlashCounts()
    arcs: Counter = field(default_factory=Counter)


@dataclass(frozen=True)
class SystemDrawing:
    """What build_score draws system i of a score with (in_order: the score's systems as they print)."""
    tk: verovio.toolkit
    in_order: list
    i: int
    style: Style
    look: TupletLook
    note_x: bool
    with_staccatissimo: bool

    def drawn_part_and_line(self, label_part: ET.Element, lmx: str) -> tuple[ET.Element, tuple[int, int] | None]:
        return drawn_part_and_line(self.in_order, self.i, label_part, lmx)

    def sample(self, label_part: ET.Element, rng: random.Random) -> Sample | None:
        """The system drawn and labelled from label_part, or None where it is not drawn as labelled."""
        lmx = linearize(label_part, self.with_staccatissimo)
        drawn, neighbours = self.drawn_part_and_line(label_part, lmx)
        if self.style.joined_bars:
            drawn = copy.deepcopy(drawn)  # label_part is the label's, and the ottava check reads it
            if not with_bars_joined(drawn, rng, neighbours or (0, 0)):
                return None  # nothing joinable: a set of joined bars holds none without
        score = part_to_score(drawn).getroot()
        if rng.random() < PART_NAME_HIDDEN:
            hide_part_name(score)
        if not 10 <= len(lmx.split()) <= MAX_TOKENS:
            return None
        musicxml = ET.tostring(score, encoding="unicode", xml_declaration=True)
        line = neighbours[0] if neighbours else None
        drawn_as_labelled = neighbours is None and not self.style.joined_bars  # the drawing holds the label's measures only
        rendered = drawn_system(self.tk, musicxml, rng, self.style, line, self.look,
                                label_part if self.note_x and drawn_as_labelled else None)
        # A system Verovio broke over several lines draws more staves than the label has.
        if (rendered is None or rendered.staves is None or len(rendered.staves.centres) != staff_count(lmx)
                or not ottavas_drawn_as_labelled(self.tk, label_part, neighbours or (0, 0))):
            return None
        labelled, slashes = with_slashes_as_drawn(label_part, rendered.svg)
        labelled, arcs = with_arcs_as_drawn(labelled, self.tk.getMEI(), rendered.svg)
        return Sample(rendered, linearize(labelled, self.with_staccatissimo), slashes, arcs)


def moved_rests_sample(drawing: SystemDrawing, name: str, rng: random.Random, counts: Counter) -> Sample | None:
    """The system drawn with its cross-staff voices' rests moved (seq.cross_staff_rests), where it holds such a rest,
    the hash of its name picks it, and every moved glyph lands on its staff; else None, rng left as it was, so that
    the system is drawn as written exactly as without the option. Every outcome is counted."""
    written = drawing.in_order[drawing.i].part
    moved, rests = cross_staff_rests.with_rests_moved(written)
    if not rests:
        return None
    if linearize(moved, drawing.with_staccatissimo) == linearize(written, drawing.with_staccatissimo):
        counts["LOUD label unchanged by the move"] += 1
        return None
    counts["candidate systems"] += 1
    if not cross_staff_rests.drawn_moved(name):
        counts["drawn as written by the hash"] += 1
        return None
    state = rng.getstate()
    outcome = moved_rests_outcome(drawing, moved, rests, rng)
    if isinstance(outcome, Sample):
        counts["drawn moved"] += 1
        counts["rests moved"] += len(rests)
        return outcome
    counts[f"LOUD {outcome}, drawn as written"] += 1
    rng.setstate(state)
    return None


def moved_rests_outcome(drawing: SystemDrawing, moved: ET.Element, rests: list[cross_staff_rests.MovedRest],
                        rng: random.Random) -> Sample | str:
    """The moved drawing, or why it is not used."""
    try:
        sample = drawing.sample(moved, rng)
    except Exception:  # noqa: BLE001  the written drawing follows, and handles the same failure as without the option
        return "moved drawing raised"
    if sample is None:
        return "moved drawing dropped"
    if not cross_staff_rests.all_on_target(sample.drawn.svg, sample.drawn.origin[0], sample.drawn.staves, rests,
                                           rasterized):
        return "moved rest off its staff"
    return sample


def build_score(job: tuple[int, str, Path, int, bool, Style, TupletDrawing, bool, bool, Systems]) -> int:
    """Renders up to K systems of one score; returns how many."""
    index, source, out, k, unmarked_tuplets, style, drawing, note_x, with_staccatissimo, cut = job
    target = out / "samples" / f"{index:06d}"
    if target.exists():
        return len(list(target.glob("*.lmx")))
    rng = random.Random(index)
    try:
        part = piano_part(load_musicxml(Path(source)))
        if part is None:
            return 0
        without_octave_clefs(part)
        tag_slashed_graces(part)
        tag_arc_notes(part)
        break_into_systems(part, rng, cut.bars)
        systems = [s for page in split_part_to_systems(part) for s in page.systems]
        in_order = list(systems)
        if unmarked_tuplets:
            systems = [s for s in systems if has_tuplets(s.part)]
    except Exception:
        return 0
    tuplets = ScoreTuplets.drawn(drawing, rng)
    rng.shuffle(systems)
    partial = target.with_name(target.name + ".partial")
    shutil.rmtree(partial, ignore_errors=True)
    partial.mkdir(parents=True)
    tk = verovio.toolkit()
    tk.setOptions({"xmlIdSeed": index})
    written = 0
    rest_counts = Counter()
    slash_counts = Counter()
    arc_counts = Counter()
    kept_out = Counter()
    for system in systems:
        if written == k:
            break
        try:
            if style.marks:
                add_marks(system.part, rng)
            if style.split_triplets and not split_triplets(system.part, rng):
                continue  # no triplet figure to split: the set holds split figures only
            if style.interlocking and not interlocked(system.part, rng):
                continue  # no run of sixteenths to split
            if style.shared_beams and not shared_beams(system.part, rng):
                continue  # no run of sixteenths to share
            if style.turn_form and not turn_form(system.part, rng, style.turn_form):
                continue  # no bar that can take the form
            if style.beamed_graces and not graces_in_beamed_groups(system.part, rng):
                continue  # no beamed group to hold a grace
            if style.broken_beams and not broken_second_beams(system.part, rng):
                continue  # no group whose second beam can break
            if style.long_accents and not has_accents(system.part):
                continue  # no accent to draw long
            if style.v_accents and not V_ACCENT_DRAWINGS[style.v_accents](system.part):
                continue  # no strong accent on a stem-up note
            draw_some_meters_as_symbols(system.part, rng)
            draw_tuplet_numbers(system.part, unmarked_tuplets or style.split_triplets, tuplets, rng)
            system_drawing = SystemDrawing(tk, in_order, in_order.index(system), style, tuplets.look, note_x,
                                           with_staccatissimo)
            sample = (moved_rests_sample(system_drawing, f"{index:06d}/{system_drawing.i}", rng, rest_counts)
                      if style.cross_staff_rests else None)
            sample = sample or system_drawing.sample(system.part, rng)
        except UnreadAccent as unread:
            with (partial / UNREAD_ACCENTS_LOG).open("a") as log:
                log.write(f"{unread}\n")
            continue
        except Exception:
            # Nothing may escape to the pool: CairoError cannot be unpickled, which kills
            # the pool's result thread and silently stalls every later score.
            continue
        if sample is None:
            continue
        reason = cut.kept_out(sample.drawn.image, sample.lmx)
        if reason:
            kept_out[reason] += 1
            continue
        write_sample(partial / f"s{written}", sample.drawn.image, sample.drawn.staves, sample.drawn.x, sample.lmx)
        slash_counts.update(sample.slashes.as_dict())
        arc_counts.update(sample.arcs)
        written += 1
    if rest_counts:
        (partial / CROSS_STAFF_RESTS_LOG).write_text(json.dumps(rest_counts, sort_keys=True))
    if kept_out:
        (partial / KEPT_OUT_LOG).write_text(json.dumps(kept_out, sort_keys=True))
    if any(slash_counts.values()):
        (partial / GRACE_SLASHES_LOG).write_text(json.dumps(slash_counts, sort_keys=True))
    if arc_counts:
        (partial / ARCS_LOG).write_text(json.dumps(arc_counts, sort_keys=True))
    partial.rename(target)
    return written


def unread_accent_drops(out: Path, scores: set[str]) -> int:
    """How many systems of the listed scores were dropped for an unreadable accent (seq.long_accents.UnreadAccent)."""
    return sum(len(log.read_text().splitlines()) for log in (out / "samples").glob(f"[0-9]*/{UNREAD_ACCENTS_LOG}")
               if log.parent.name in scores)


def logged_counts(out: Path, scores: set[str], log: str) -> Counter:
    """A per-score count log summed over the listed scores."""
    return sum((Counter(json.loads(path.read_text())) for path in (out / "samples").glob(f"[0-9]*/{log}")
                if path.parent.name in scores), Counter())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scores", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--systems-per-score", type=int, default=4)
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    ap.add_argument("--unmarked-tuplets", action="store_true")
    ap.add_argument("--thick-beams", action="store_true")
    ap.add_argument("--round-heads", action="store_true")
    ap.add_argument("--marks", action="store_true")
    ap.add_argument("--tuplet-hiding", choices=sorted(HIDING_MIXES),
                    help="hide tuplet numbers by a mix of seq.tuplet_display: as engravers do, or often")
    ap.add_argument("--varied-tuplet-looks", action="store_true", help="set printed tuplet numbers in varied ways")
    ap.add_argument("--joined-bars", action="store_true",
                    help="draw some bars of each system as one, the label keeping them (seq.joined_bars)")
    ap.add_argument("--split-triplets", action="store_true",
                    help="systems with triplet figures only, some notes of each group moved to the other staff and "
                         "numbers hidden (seq.split_triplets)")
    ap.add_argument("--interlocking", action="store_true",
                    help="systems with runs of sixteenths only, a run a bar split between two alternating voices "
                         "(seq.interlocking)")
    ap.add_argument("--shared-beams", action="store_true",
                    help="systems with runs of sixteenths only, a run a bar shared across the staves in one voice or "
                         "between two voices of a staff, both beam levels labelled (seq.shared_beams)")
    ap.add_argument("--turn-form", choices=sorted(TURN_FORMS),
                    help="systems that can take the form only, drawn as the dev prints draw that turn-taking "
                         "(seq.turn_forms)")
    ap.add_argument("--beamed-graces", action="store_true",
                    help="systems with beamed groups only, grace figures put inside some groups (seq.beamed_graces)")
    ap.add_argument("--wide-staff-gaps", action="store_true",
                    help="staves 8 to 11.5 interlines apart (WIDE_STAFF_SPACING) in place of 3 to 8")
    ap.add_argument("--broken-beams", action="store_true",
                    help="systems with a breakable group only, the second beam of some groups broken inside "
                         "(seq.broken_beams)")
    ap.add_argument("--long-accents", action="store_true",
                    help="systems with accents only, most drawn 2 to 5 interlines wide (seq.long_accents)")
    ap.add_argument("--v-accents", nargs="?", const="plain", choices=sorted(V_ACCENT_DRAWINGS),
                    help="systems with a strong accent on a stem-up note only, those placed below as a V "
                         "(seq.v_accents); dotted-rows also dots each V note's beamed group, in drawing and label")
    ap.add_argument("--note-x", action="store_true",
                    help="write each label head's x across its crop (<sample>.x.json, seq.note_x) where the drawing "
                         "holds the label's measures only")
    ap.add_argument("--print-strokes", action="store_true",
                    help=f"on {PRINT_STROKES:.0%}% of systems draw staccatissimo as a plate's short thin stroke in place of "
                         "Verovio's wedge (seq.staccatissimo.as_print_strokes)")
    ap.add_argument("--cross-staff-rests", action="store_true",
                    help="draw a cross-staff voice's rests on the staff of the notes beside them in 2 of 3 systems "
                         "holding one, where Verovio draws them there (seq.cross_staff_rests)")
    ap.add_argument("--staccatissimo", action="store_true",
                    help="label staccatissimo marks with their token (seq.staccatissimo); without it the stroke Verovio "
                         "draws is labelled as nothing")
    ap.add_argument("--bars-per-system", type=bar_range, default=MEASURES_PER_SYSTEM, metavar="LOW-HIGH",
                    help=f"bars on a system, at random in this range (default {MEASURES_PER_SYSTEM[0]}-{MEASURES_PER_SYSTEM[1]})")
    ap.add_argument("--fewest-bars", type=int,
                    help="drop systems with fewer bars than this, drawing the score's next system instead")
    ap.add_argument("--widest", type=float,
                    help="drop crops wider than this many times their height, drawing the score's next system instead "
                         "(8: what a 512-row model reads unsqueezed, seq.data.max_width)")
    args = ap.parse_args()
    sources = args.scores.read_text().split("\n")
    hung_log = args.out / "hung.txt"
    hung = set(hung_log.read_text().split("\n")) if hung_log.exists() else set()
    conflicts = pdmx_license_conflicts(DATA / "raw" / "pdmx")
    style = Style(thick_beams=args.thick_beams, round_heads=args.round_heads, marks=args.marks,
                  joined_bars=args.joined_bars, split_triplets=args.split_triplets, interlocking=args.interlocking,
                  shared_beams=args.shared_beams, turn_form=args.turn_form, beamed_graces=args.beamed_graces,
                  wide_staff_gaps=args.wide_staff_gaps, broken_beams=args.broken_beams,
                  long_accents=args.long_accents, v_accents=args.v_accents, print_strokes=args.print_strokes,
                  cross_staff_rests=args.cross_staff_rests)
    drawing = TupletDrawing(args.tuplet_hiding, args.varied_tuplet_looks)
    cut = Systems(args.bars_per_system, args.fewest_bars, args.widest)
    jobs = [(i, s, args.out, args.systems_per_score, args.unmarked_tuplets, style, drawing, args.note_x,
             args.staccatissimo, cut)
            for i, s in enumerate(sources)
            if s not in hung and is_training_score(s, conflicts)]
    total = 0
    # "spawn", not fork: Verovio keeps its font resources in C++ static state that forked
    # workers cannot use ("font resources are not available"); see build_dataset.py.
    with mp.get_context("spawn").Pool(args.workers) as pool:
        pending = [(job, pool.apply_async(build_score, (job,))) for job in jobs]
        for done, (job, result) in enumerate(pending, 1):
            try:
                total += result.get(timeout=HUNG_SCORE_S)
            except mp.TimeoutError:
                # Verovio occasionally never returns on a score. Its worker stays stuck
                # until the pool is terminated; the score is skipped from now on.
                with hung_log.open("a") as f:
                    f.write(job[1] + "\n")
            if done % 500 == 0:
                print(f"{done}/{len(jobs)} scores, {total} systems", flush=True)
        pool.terminate()
    for partial in (args.out / "samples").glob("*.partial"):
        shutil.rmtree(partial)
    kept = {f"{job[0]:06d}" for job in jobs}
    names = sorted(f"samples/{p.parent.name}/{p.stem}" for p in (args.out / "samples").glob("[0-9]*/*.lmx")
                   if p.parent.name in kept)
    (args.out / "samples.train.txt").write_text("\n".join(names) + "\n")
    print(f"{len(names)} systems from {len(jobs)} scores")
    if style.long_accents:
        print(f"{unread_accent_drops(args.out, kept)} systems dropped for an accent that could not be read "
              f"(samples/*/{UNREAD_ACCENTS_LOG})")
    if style.cross_staff_rests:
        print(f"cross-staff rests (samples/*/{CROSS_STAFF_RESTS_LOG}): {dict(logged_counts(args.out, kept, CROSS_STAFF_RESTS_LOG))}")
    if cut.fewest_bars is not None or cut.widest is not None:
        print(f"systems drawn and dropped (samples/*/{KEPT_OUT_LOG}): {dict(logged_counts(args.out, kept, KEPT_OUT_LOG))}")
    print(f"grace slashes (samples/*/{GRACE_SLASHES_LOG}): {dict(logged_counts(args.out, kept, GRACE_SLASHES_LOG))}")
    print(f"slur and tie marks (samples/*/{ARCS_LOG}): {dict(logged_counts(args.out, kept, ARCS_LOG))}")


if __name__ == "__main__":
    main()
