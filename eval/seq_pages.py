"""The sequence model (train/seq) on whole pages: the recognizer's layout finds the systems,
each is cropped and transcribed, and their measures are joined into one score.

usage: seq_pages.py CHECKPOINT mutopia --binary NOTEWORTHY --model MODEL.onnx --out DIR
                    [--split dev|test] [--batch N]
       seq_pages.py CHECKPOINT olimpic --layouts DIR --out DIR [--split dev|test] [--batch N]
       seq_pages.py CHECKPOINT olimpic-pages --layouts DIR --out DIR [--batch N]
       seq_pages.py CHECKPOINT pages --pages DIR --binary NOTEWORTHY --model MODEL.onnx --out DIR
       seq_pages.py CHECKPOINT rendered --pages DIR --scores LIST --binary NOTEWORTHY --model MODEL.onnx
                    --out DIR [--count N] [--split dev|test]
       seq_pages.py CHECKPOINT score --inputs SCORE.pdf|PAGE.png... --binary NOTEWORTHY --model MODEL.onnx
                    --out SCORE.musicxml

Mutopia PDFs are rendered by the recognizer, so the pages it normalized are cropped; OLiMPiC
scans are cropped as they are, with the layouts olimpic_benchmark.py pages left behind.
The model reads two-staff systems (piano_staff_pairs chooses them: the voice of a
song sits above the piano), at each of CROP_HEIGHT_RATIOS. The U-Net model is used only for finding systems. Results go
to DIR/results.json for scorecard.py, in the row's own directory:
  DIR=$RUN/mutopia or $RUN/olimpic-pages
"""
from __future__ import annotations

import argparse
import itertools
import json
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace
from fractions import Fraction
from pathlib import Path

import cv2
import numpy as np
import torch

from crop_rows import INK, MARGIN_INTERLINES, Cropping, EmptiestRows  # noqa: F401  MARGIN_INTERLINES: crop_edge_labels
from learned_crop import LearnedRows
from mutopia_benchmark import MUTOPIA, pieces
from mutopia_truth import midi_events, pickup_quarters
from note_scoring import report, score
from olimpic_benchmark import SOURCES, clean_dev_songs, song_document, song_of, song_systems, song_truth, split_samples
from results_file import save_results
from score_events import NoteEvent, parse_musicxml
from page_musicxml import finish_score, mark_new_system
from seq_predict import delinearize, delinearized, load_model
from synthetic_benchmark import f1_counts, unseen_scores, split_scores

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "train"))
from seq import decoding  # noqa: E402
from seq.decoding import Decoding  # noqa: E402
from seq.data import collate, scale_to_height, to_tensor  # noqa: E402
from seq.hidden_counting import CountingTally, Scorer, counted_tuplets  # noqa: E402
from seq.lmx_tuplets import ALL_RULES, PageRule, bar_at_end, bar_fill, with_page_rules, written_bar  # noqa: E402
from seq.meter import meter_tokens  # noqa: E402
from seq.meter_model.page import MeterTally, PagesInOrder  # noqa: E402
from seq.meter_model.params import MeterParams  # noqa: E402
from seq.missed_bars import bar_to_check, missed_bars, with_filled_bars  # noqa: E402
from seq.model import StaffSeq2Seq  # noqa: E402
from seq.ottava import sounding  # noqa: E402
from seq.staff_data import at_interline, at_staff_scale, collate_staves, collate_systems, cut_staves  # noqa: E402
from seq.staves import Staves  # noqa: E402
from seq.vocab import BOS, EOS, Vocab  # noqa: E402
from train_seq import VOCABULARY, as_lmx  # noqa: E402

SIDE_MARGIN_INTERLINES = 1.0
# White left of the brace, over crop height. A signature against the crop's edge reads as no
# key: training crops have a margin there, and on Polish this alone took keys of 3 and 4
# accidentals from 66 to 75 of 75. More adds nothing.
LEFT_MARGIN_HEIGHTS = 0.1
# Crop height over system height, tried in this order. 2.06 is OLiMPiC's crops, median over
# the dev songs: crops are scaled to one height, so a tighter crop shows larger staves than
# the model trained on. It helps most systems and wrecks a few, which the tight crop (0: no
# padding) reads well, so each system is read at both and the better reading kept.
CROP_HEIGHT_RATIOS = (2.06, 0.0)
CROP_MODEL = ROOT / "runs/crop_model_own/best.pt"   # scripts/train_crop.sh; common.sh's CROP_MODEL (E: runs/crop_model)


@dataclass(frozen=True)
class SystemCrop:
    page: int                  # 1-based, in the order given to the recognizer
    top_staff: tuple[float, float]       # in the coordinates of the page as given
    bottom_staff: tuple[float, float]
    scale: float               # from those to the pixels of the page image being cropped


@dataclass(frozen=True)
class Crop:
    image: np.ndarray
    staves: Staves  # the system's staff centres and interline, in the crop's rows: StaffSeq2Seq's cut


def page_scales(layout: dict) -> dict[int, float]:
    """The layout is in input coordinates; its pages are as the recognizer read them. Inferring
    this from staff heights drifts by up to a tenth, which moves a low system off its crop."""
    return {system["page"]: system["scale"] for system in layout["systems"]}


def piano_staff_pairs(staves: list[list[float]], piano_page: bool) -> list[tuple[list[float], list[float]]]:
    """The two-staff systems in one of the layout's systems. On a page of piano systems, more
    than two staves are piano systems the layout ran together, which a page without brackets
    invites. Elsewhere the piano is the last two: the voice of a song sits above it."""
    if piano_page and len(staves) % 2 == 0:
        return list(zip(staves[::2], staves[1::2]))
    return [(staves[-2], staves[-1])]


def without_duplicate_staves(systems: list[dict]) -> list[dict]:
    """The layout's systems without a staff found twice. Real staves never overlap; the layout can
    find one tilted staff as two chains side by side, a little apart in height, which its own
    duplicate test (one chain within the other's extent) misses (Polish 097, 106: the second copy
    in a system of its own, or both in one). Of staves covering over half of each other's height
    on a page, the one in the system with more staves stays; systems keep their order."""
    kept_spans: dict[int, list[tuple[float, float]]] = {}
    kept: dict[int, list[list[float]]] = {}
    for i in sorted(range(len(systems)), key=lambda i: -len(systems[i]["staves"])):
        spans = kept_spans.setdefault(systems[i]["page"], [])
        kept[i] = []
        for top, bottom in systems[i]["staves"]:
            if all(min(bottom, b) - max(top, t) <= (bottom - top) / 2 for t, b in spans):
                kept[i].append([top, bottom])
                spans.append((top, bottom))
    return [{**system, "staves": kept[i]} for i, system in enumerate(systems)]


def piano_systems(layout: dict, scales: dict[int, float]) -> list[SystemCrop]:
    systems = [s for s in without_duplicate_staves(layout["systems"]) if len(s["staves"]) >= 2]
    piano_pages = {s["page"] for s in systems if len(s["staves"]) == 2}
    return [SystemCrop(s["page"], tuple(top), tuple(bottom), scales[s["page"]])
            for s in systems for top, bottom in piano_staff_pairs(s["staves"], s["page"] in piano_pages)]


def crop_at_rows(page: np.ndarray, system: SystemCrop, top: int, bottom: int, height_ratio: float) -> Crop:
    """The system's band, page rows [top, bottom) (crop_rows), trimmed to the ink at the sides; with its staves'
    positions."""
    interline = (system.bottom_staff[1] - system.bottom_staff[0]) / 4 * system.scale
    first_line, last_line = system.top_staff[0] * system.scale, system.bottom_staff[1] * system.scale
    band = page[top:bottom]
    centres = tuple(sum(staff) / 2 * system.scale - top for staff in (system.top_staff, system.bottom_staff))
    columns = np.nonzero((band < INK).any(axis=0))[0]
    if len(columns) == 0:
        return Crop(band, Staves(centres, interline))
    margin = int(SIDE_MARGIN_INTERLINES * interline)
    trimmed = band[:, max(0, columns[0] - margin):columns[-1] + margin]
    tall = padded_to_height(trimmed, round(height_ratio * (last_line - first_line)))
    added_above = (tall.shape[0] - trimmed.shape[0]) // 2
    return Crop(with_left_margin(tall), Staves(tuple(c + added_above for c in centres), interline))


def padded_to_height(crop: np.ndarray, height: int) -> np.ndarray:
    """White above and below (the odd row below) rather than more of the page, which would bring
    in the neighbours."""
    missing = max(0, height - crop.shape[0])
    return cv2.copyMakeBorder(crop, missing // 2, missing - missing // 2, 0, 0, cv2.BORDER_CONSTANT, value=255)


def with_left_margin(crop: np.ndarray) -> np.ndarray:
    return cv2.copyMakeBorder(crop, 0, 0, round(LEFT_MARGIN_HEIGHTS * crop.shape[0]), 0, cv2.BORDER_CONSTANT, value=255)


def page_crops(pages: list[np.ndarray], systems: list[SystemCrop], height_ratio: float,
               rows: list[tuple[int, int]]) -> list[Crop]:
    """Each system cropped at its rows (a cropping's page_rows for these systems)."""
    return [crop_at_rows(pages[x.page - 1], x, top, bottom, height_ratio) for x, (top, bottom) in zip(systems, rows)]


def add_give_back_argument(ap) -> None:
    ap.add_argument("--no-give-back", action="store_true",
                    help="--crop learned: keep its rows as its search leaves them (before 2026-12-02), without moving "
                         "them inward past ink nobody owns")


def cropping_from_arguments(args, device) -> Cropping:
    """The crop rows' chooser --crop names: the learned crop (default; with give-back unless --no-give-back) or the
    emptiest row, as before 2026-12-01."""
    if args.crop == "emptiest":
        return EmptiestRows()
    return LearnedRows(args.crop_model, device, give_back=not args.no_give_back)


def model_input(model, crop: Crop):
    """A crop as the model reads it: scaled to its height, at staff scale with its staves, or for
    StaffSeq2Seq cut into staves, as in training (seq.staff_data)."""
    if isinstance(model, StaffSeq2Seq):
        staves = cut_staves(*at_staff_scale(crop.image, crop.staves), outward=model.staff_outward,
                            cut_between=model.staff_cut_between)
        return torch.stack([to_tensor(s) for s in staves])
    if model.interline_scaled:
        image, staves = at_interline(crop.image, crop.staves)
        return to_tensor(image), staves
    return to_tensor(scale_to_height(crop.image, model.height))


def transcribe(model, vocab: Vocab, crops: list[Crop], device, batch: int,
               bars: list[Fraction | None] | None = None, how: Decoding = Decoding()) -> list[str]:
    """LMX of each crop; widest together, so a batch pads little. bars: each crop's meter in force, for a
    model that reads one (seq.meter) and for the reading checks (seq.bar_checks)."""
    batched = (collate_staves if isinstance(model, StaffSeq2Seq) else collate_systems if model.interline_scaled
               else collate)
    order = sorted(range(len(crops)), key=lambda i: crops[i].image.shape[1] / crops[i].image.shape[0])
    out = [""] * len(crops)
    empty = torch.tensor([BOS, EOS])
    for start in range(0, len(order), batch):
        chosen = order[start:start + batch]
        images, widths, _ = batched([(model_input(model, crops[i]), empty) for i in chosen])
        bars_here = [bars[i] if bars else None for i in chosen]
        starts = [vocab.encode(" ".join(meter_tokens(bar)))[1:-1] if bar and model.meter_context else [] for bar in bars_here]
        with torch.autocast("cuda", dtype=torch.bfloat16):
            predicted = model.generate(images.to(device), widths, starts=starts, beam=how.beam,
                                       checks=how.checks(vocab.tokens, model.label_form, bars_here),
                                       branch_on=how.branch_on(vocab.tokens))
        for i, tokens in zip(chosen, predicted):
            out[i] = as_lmx(model, vocab, tokens)
    return out


def meters_in_force(lmx_of_systems: list[str]) -> list[Fraction | None]:
    """Each system's meter: its own first time signature, as a label's meter is given in training
    (seq.meter.bar_of), or the one in force after the systems before it (their last)."""
    bars, carried = [], None
    for lmx in lmx_of_systems:
        tokens = lmx.split()
        bars.append(written_bar(tokens) or carried)
        carried = bar_at_end(tokens, carried)
    return bars


@dataclass(frozen=True)
class PageReadings:
    """The LMX of each wanted system, and the retry's tally for the page's report line (seq.missed_bars)."""
    lmx: list[str]
    bars_missed: int = 0   # bars whose voices did not fill them, their systems read again with the checks
    bars_taken: int = 0    # of those, bars the second reading filled and that replaced the first's
    crops: list[list[Crop]] = field(default_factory=list)  # each system's crop at each height, for the reader's choice


def best_readings(model, vocab: Vocab, pages: list[np.ndarray], systems: list[SystemCrop], wanted, device,
                  batch: int, cropping: Cropping, how: Decoding = Decoding()) -> list[str]:
    """LMX of each wanted system, as page_readings reads it."""
    return page_readings(model, vocab, pages, systems, wanted, device, batch, cropping, how).lmx


def page_readings(model, vocab: Vocab, pages: list[np.ndarray], systems: list[SystemCrop], wanted, device,
                  batch: int, cropping: Cropping, how: Decoding = Decoding()) -> PageReadings:
    """LMX of each wanted system: of its reading at each crop height, the one that fills its
    bars best, the earlier height among equals; then, with how.retry(), its missed bars read again
    (with_missed_bars_reread). The crops' rows are cropping's (cropping_from_arguments); neighbours bound a
    crop, wanted or not."""
    rows = cropping.page_rows(pages, systems)
    crops_by_ratio = [[c for s, c in zip(systems, page_crops(pages, systems, ratio, rows)) if wanted(s)]
                      for ratio in CROP_HEIGHT_RATIOS]

    def read(bars=None) -> tuple[list[str], list[Crop]]:
        """Each system's best reading and the crop it was read from."""
        readings = [transcribe(model, vocab, crops, device, batch, bars, how) for crops in crops_by_ratio]
        best = [max(range(len(reads)), key=lambda r: bar_fill(sounding(reads[r]))) for reads in zip(*readings)]
        return [readings[r][i] for i, r in enumerate(best)], [crops_by_ratio[r][i] for i, r in enumerate(best)]
    chosen, crops = read()
    # A model that reads the meter, or a beam checking bars against it, reads again given what the first reading
    # found in force.
    if model.meter_context or how.check_weight:
        chosen, crops = read(meters_in_force(chosen))
    retry = how.retry()
    read = with_missed_bars_reread(model, vocab, chosen, crops, device, batch, retry) if retry else PageReadings(chosen)
    return replace(read, crops=[list(heights) for heights in zip(*crops_by_ratio)])


def bars_carried_in(lmx_of_systems: list[str]) -> list[Fraction | None]:
    """The bar in force as each system starts: the last time signature of the systems before it."""
    carried = [None]
    for lmx in lmx_of_systems[:-1]:
        carried.append(bar_at_end(lmx.split(), carried[-1]))
    return carried


def retried(read: PageReadings) -> str:
    """The retry's part of a report line: bars it read again, and how many of the second readings it took."""
    return f"{read.bars_missed} missed bars read again, {read.bars_taken} taken"


def with_missed_bars_reread(model, vocab: Vocab, lmx_of_systems: list[str], crops: list[Crop], device, batch: int,
                            retry: Decoding) -> PageReadings:
    """The systems with each missed bar replaced by a second reading's where that one fills it
    (seq.missed_bars). Only systems with a missed bar are read again, from the crop their reading came from,
    with the checks held to the bar their reading has in force or suggests."""
    carried = bars_carried_in(lmx_of_systems)
    missed = [missed_bars(lmx, bar) for lmx, bar in zip(lmx_of_systems, carried)]
    again = [k for k, bars in enumerate(missed) if bars]
    second = transcribe(model, vocab, [crops[k] for k in again], device, batch,
                        [bar_to_check(lmx_of_systems[k], carried[k], missed[k]) for k in again], retry)
    out, taken = list(lmx_of_systems), 0
    for k, lmx in zip(again, second):
        out[k], replaced = with_filled_bars(out[k], lmx, carried[k], missed[k])
        taken += len(replaced)
    return PageReadings(out, sum(map(len, missed)), taken)


def measure_count(musicxml: str) -> int:
    part = ET.fromstring(musicxml).find("part")
    return 0 if part is None else len(part.findall("measure"))


def joined_events(lmx_of_systems: list[str], work: Path) -> list[NoteEvent]:
    """The systems as one score, measures numbered on across them."""
    events, offset, bar = [], 0, None
    work.mkdir(parents=True, exist_ok=True)
    for k, lmx in enumerate(lmx_of_systems):
        path = work / f"system{k}.musicxml"
        path.with_suffix(".lmx").write_text(lmx + "\n")
        musicxml = delinearize(lmx, bar)
        bar = bar_at_end(lmx.split(), bar)
        path.write_text(musicxml)
        events += [NoteEvent(e.measure + offset, e.onset, e.midi, e.duration, e.staff) for e in parse_musicxml(path)]
        offset += measure_count(musicxml)
    return events


def drop_repeated_signatures(part: ET.Element, in_force: dict[tuple, str]) -> None:
    """Removes clefs, keys and times equal to those in force: a system restates its clefs and
    key, which in one continuous score are not new symbols."""
    for attributes in part.iter("attributes"):
        for element in list(attributes):
            if element.tag not in ("clef", "key", "time"):
                continue
            slot = (element.tag, element.get("number"))
            content = ET.tostring(element, encoding="unicode").strip()
            if in_force.get(slot) == content:
                attributes.remove(element)
            in_force[slot] = content


class ReadersChoice:
    """The reader's own log-probability of a system's reading and of counting's alternatives to it (seq.hidden_counting:
    a voice with several fillings takes the one the reader scores highest), teacher-forced on the system's crop at the
    height where the reading itself scores best. Seconds spent, for the page's report line."""

    def __init__(self, model, vocab: Vocab, device, chunk: int = 8):
        self.model, self.vocab, self.device, self.chunk = model, vocab, device, chunk
        self.seconds = 0.0

    @staticmethod
    def available(model) -> bool:
        """Only a whole-system reader is scored here; a staff or interline reader leaves several fillings as read."""
        return not isinstance(model, StaffSeq2Seq) and not model.interline_scaled

    def scorer(self, crops: list[Crop]) -> Scorer:
        return lambda reading, alternatives: self.scores(crops, reading, alternatives)

    @torch.no_grad()
    def scores(self, crops: list[Crop], reading: list[str], alternatives: list[list[str]]) -> list[float]:
        start = time.perf_counter()
        sequences = [reading] + alternatives
        by_height = [self.on_crop(crop, sequences) for crop in crops]
        if self.device.type == "cuda":
            torch.cuda.synchronize()
        self.seconds += time.perf_counter() - start
        return max(by_height, key=lambda scores: scores[0])

    def on_crop(self, crop: Crop, sequences: list[list[str]]) -> list[float]:
        """Each sequence's summed log-probability on one crop: the crop encoded once, the sequences decoded in chunks."""
        image, widths, _ = collate([(model_input(self.model, crop), torch.tensor([BOS]))])
        with torch.autocast(self.device.type, dtype=torch.bfloat16):
            memory, padding = self.model.encode(image.to(self.device), widths)
        out = []
        for first in range(0, len(sequences), self.chunk):
            part = sequences[first:first + self.chunk]
            _, _, ids = collate([(image[0], torch.tensor([BOS] + [self.vocab.index[t] for t in s])) for s in part])
            ids = ids.to(self.device)
            with torch.autocast(self.device.type, dtype=torch.bfloat16):
                logits = self.model.decode(ids, memory.expand(len(part), -1, -1), padding.expand(len(part), -1))
            logp = logits.float().log_softmax(-1)
            for row, s in enumerate(part):
                targets = ids[row, 1:len(s) + 1]
                out.append(float(logp[row, torch.arange(len(s), device=logp.device), targets].sum()))
        return out


def ruled_systems(lmx_of_systems: list[str], rules: frozenset[PageRule] = ALL_RULES, carried: Fraction | None = None,
                  scorers: list[Scorer | None] | None = None, tally: CountingTally | None = None,
                  meter_bars: list[list[Fraction] | None] | None = None) -> list[str]:
    """Each system's reading with the page rules in rules applied: with_page_rules, then counting where
    COUNTED_TUPLETS is in rules (scorers: each system's reader's choice, or None). carried: the bar in force before
    the first system. tally: counts counting's outcomes. meter_bars: each system's bars from the meter model, or None
    where it keeps today's (seq.meter_model.page)."""
    ruled, bar = [], carried
    for k, lmx in enumerate(lmx_of_systems):
        given = meter_bars[k] if meter_bars else None
        ruled_lmx = with_page_rules(lmx, bar, rules, given)
        if PageRule.COUNTED_TUPLETS in rules:
            ruled_lmx = counted_tuplets(ruled_lmx, bar, scorers[k] if scorers else None, tally, given)
        ruled.append(ruled_lmx)
        bar = bar_at_end(lmx.split(), bar)
    return ruled


def joined_musicxml(lmx_of_systems: list[str], rules: frozenset[PageRule] = ALL_RULES,
                    carried: Fraction | None = None) -> str:
    """The systems as one score, the page rules in rules applied to each (ruled_systems: counting without the
    reader's choice; pass already ruled systems with rules=frozenset() for it). Each keeps its own <divisions>,
    which apply until replaced. carried: the bar in force before the first system (from an earlier page), for the
    rules."""
    joined, in_force, bar = None, {}, carried
    for lmx, ruled in zip(lmx_of_systems, ruled_systems(lmx_of_systems, rules, carried)):
        score = ET.fromstring(delinearize(ruled, bar, frozenset()))
        bar = bar_at_end(lmx.split(), bar)
        part = score.find("part")
        drop_repeated_signatures(part, in_force)
        if joined is None:
            joined, target = score, part
        else:
            measures = part.findall("measure")
            if measures:
                mark_new_system(measures[0])
            target.extend(measures)
    if joined is None:
        return ""
    for number, measure in enumerate(target.findall("measure"), 1):
        measure.set("number", str(number))
    finish_score(joined)
    return ET.tostring(joined, encoding="unicode", xml_declaration=True)


def mended_beams(lmx_of_systems: list[str], rules: frozenset[PageRule] = ALL_RULES,
                 carried: Fraction | None = None) -> int:
    """How many beams the delinearizer mends on a page (seq_predict.BeamMendingDelinearizer), for its report line."""
    count, bar = 0, carried
    for lmx, ruled in zip(lmx_of_systems, ruled_systems(lmx_of_systems, rules, carried)):
        count += len(delinearized(ruled, bar, frozenset())[1])
        bar = bar_at_end(lmx.split(), bar)
    return count


def rules_from_arguments(args) -> frozenset[PageRule]:
    return ALL_RULES - {PageRule.COUNTED_TUPLETS} if args.no_counting else ALL_RULES


def written_page(read: PageReadings, rules: frozenset[PageRule], choice: ReadersChoice | None,
                 tally: CountingTally, meter_bars: list[list[Fraction] | None] | None = None) -> tuple[str, int]:
    """A page's MusicXML and its mended beams, counting's choices asked of the reader where it can be, and the bars
    the meter model gives counting (ruled_systems)."""
    scorers = [choice.scorer(crops) for crops in read.crops] if choice else None
    ruled = ruled_systems(read.lmx, rules, None, scorers, tally, meter_bars)
    return joined_musicxml(ruled, frozenset()), mended_beams(ruled, frozenset())


def meter_from_arguments(args) -> PagesInOrder | None:
    """The meter model fitted for the checkpoint (scripts/fit_meter.sh puts it beside it, in meter/) or --meter's,
    over pages read in order; None with --no-meter."""
    if args.no_meter:
        return None
    folder = args.meter or args.checkpoint.parent / "meter"
    if not folder.is_dir():
        raise SystemExit(f"no meter model in {folder}: scripts/fit_meter.sh fits one; --no-meter reads without it")
    return PagesInOrder(MeterParams.load(folder))


def meter_bars_of_score(meter: PagesInOrder, lmx_of_systems: list[str], systems: list[SystemCrop],
                        tally: MeterTally) -> list[list[Fraction] | None]:
    """The meter's bars for each system of a score, page by page, each page told the bar in force from the pages
    before, as counting carries it."""
    out, bar = [], None
    for page, numbers in itertools.groupby(range(len(systems)), key=lambda k: systems[k].page):
        page_lmx = [lmx_of_systems[k] for k in numbers]
        out += meter.bars(str(page), page_lmx, tally, bar)
        for lmx in page_lmx:
            bar = bar_at_end(lmx.split(), bar)
    return out


def transcribe_pages(args, model, vocab, device, cropping) -> None:
    """<page>.musicxml for each image of a directory, for a scorer outside this environment, and
    <page>.lmx.json, each system's reading before the page rules (seq_predict.delinearize), so a
    rule can be judged on the CPU without reading the page again. Pages are read in name order, each starting from
    the meter the page before ended on where it follows that page in the same source (seq.meter_model.page)."""
    args.out.mkdir(parents=True, exist_ok=True)
    rules = rules_from_arguments(args)
    choice = ReadersChoice(model, vocab, device) if PageRule.COUNTED_TUPLETS in rules and ReadersChoice.available(model) else None
    meter = meter_from_arguments(args)
    for image in sorted(args.pages.glob("*.png")):
        layout, pages = layout_of(args, [image], args.out / "work" / image.stem)
        systems = piano_systems(layout, page_scales(layout))
        read = page_readings(model, vocab, pages, systems, lambda _: True, device, args.batch, cropping,
                             decoding.from_arguments(args))
        tally, meter_tally = CountingTally(), MeterTally()
        seconds = choice.seconds if choice else 0.0
        meter_bars = meter.bars(image.stem, read.lmx, meter_tally) if meter else None
        musicxml, mended = written_page(read, rules, choice, tally, meter_bars)
        (args.out / f"{image.stem}.lmx.json").write_text(json.dumps(read.lmx))
        (args.out / f"{image.stem}.musicxml").write_text(musicxml)
        (args.out / f"{image.stem}.counting.json").write_text(json.dumps(tally))
        spent = f", reader's choice {choice.seconds - seconds:.1f} s" if choice else ""
        unsettled = f", {model.bookmark.unsettled} unsettled bookmarks so far" if model.bookmark else ""
        metered = f", {meter_tally.line()}" if meter else ""
        print(image.stem, f"{len(systems)} systems, {retried(read)}, {mended} beams mended, {tally.line()}{metered}{spent}"
              f"{unsettled}", flush=True)


def transcribe_score(args, model, vocab, device, cropping) -> None:
    """One MusicXML score from a PDF or page images, in the order given. The layout is found
    afresh in a temporary directory: a cached one may belong to another input of the same name."""
    with tempfile.TemporaryDirectory() as work:
        layout, pages = layout_of(args, args.inputs, Path(work))
        systems = piano_systems(layout, page_scales(layout))
        read = page_readings(model, vocab, pages, systems, lambda _: True, device, args.batch, cropping,
                             decoding.from_arguments(args))
    rules = rules_from_arguments(args)
    choice = ReadersChoice(model, vocab, device) if PageRule.COUNTED_TUPLETS in rules and ReadersChoice.available(model) else None
    meter = meter_from_arguments(args)
    tally, meter_tally = CountingTally(), MeterTally()
    meter_bars = meter_bars_of_score(meter, read.lmx, systems, meter_tally) if meter else None
    musicxml, mended = written_page(read, rules, choice, tally, meter_bars)
    args.out.write_text(musicxml)
    metered = f", {meter_tally.line()}" if meter else ""
    print(f"{len(systems)} systems, {retried(read)}, {mended} beams mended, {tally.line()}{metered}: {args.out}")


def layout_of(args, inputs: list[Path], work: Path) -> tuple[dict, list[np.ndarray]]:
    """Systems found by the recognizer, and the pages they refer to, as it saw them."""
    work.mkdir(parents=True, exist_ok=True)
    layout, pages = work / "layout.json", work / "pages"
    if not layout.exists():
        subprocess.run([args.binary, *map(str, inputs), "--model", args.model, "-o", str(work / "v5.musicxml"), "--layout", str(layout),
                        "--pages", str(pages), "--threads", "6"], capture_output=True, check=True)
    names = sorted(pages.glob("page*.png"), key=lambda p: int(p.stem[4:]))
    return json.loads(layout.read_text()), [cv2.imread(str(p), cv2.IMREAD_GRAYSCALE) for p in names]


def bench_mutopia(args, model, vocab, device, cropping) -> dict[str, Counter]:
    results = {}
    for piece in pieces(args.split):
        name = Path(piece).name
        layout, pages = layout_of(args, [MUTOPIA / "pieces" / f"{name}-a4.pdf"], args.out / "work" / name)
        systems = piano_systems(layout, page_scales(layout))
        read = page_readings(model, vocab, pages, systems, lambda _: True, device, args.batch, cropping,
                             decoding.from_arguments(args))
        source = (MUTOPIA / "repo" / "ftp" / piece / f"{name}.ly").read_text(errors="replace")
        truth = midi_events(MUTOPIA / "pieces" / f"{name}.mid", pickup_quarters(source))
        results[piece] = score(truth, joined_events(read.lmx, args.out / "work" / name / "systems"))
        print(piece, dict(results[piece].most_common(3)), retried(read), flush=True)
    return results


def bench_rendered(args, model, vocab, device, cropping) -> dict[str, Counter]:
    """synthetic_benchmark.py's pages, truth and matching, so its row compares with the recognizer's."""
    scores = split_scores(unseen_scores(args.scores), args.count, args.split)
    results = {}
    for i, score_path in enumerate(scores):
        page, measures = args.pages / f"{i:03d}.png", args.pages / f"{i:03d}.measures"
        if not measures.exists():
            continue
        layout, pages = layout_of(args, [page], args.out / "work" / page.stem)
        systems = piano_systems(layout, page_scales(layout))
        read = page_readings(model, vocab, pages, systems, lambda _: True, device, args.batch, cropping,
                             decoding.from_arguments(args))
        truth = [e for e in parse_musicxml(score_path) if e.measure < int(measures.read_text())]
        correct, predicted, gold = f1_counts(truth, joined_events(read.lmx, args.out / "work" / page.stem / "systems"))
        results[score_path.name] = Counter(correct=correct, pred=predicted, missed=gold - correct)
        print(page.stem, dict(results[score_path.name]), retried(read), flush=True)
    return results


class OlimpicSong:
    """A song's IMSLP pages, as read: the images (page_numbers: the IMSLP page of each), the
    segmenter's systems on them, and which of those lie inside OLiMPiC's annotated boxes (a page
    may also hold a neighbouring song's)."""

    def __init__(self, song: str, layouts: Path):
        annotated = song_systems(song)
        document = song_document(song)
        self.page_numbers = sorted({page for _, page, _ in annotated})
        self.pages = [cv2.imread(str(SOURCES / "imslp_pngs" / document[p]["image"]), cv2.IMREAD_GRAYSCALE)
                      for p in self.page_numbers]
        self._boxes = [[document[p]["systems"][n - 1]["boundingBox"] for _, page, n in annotated if page == p]
                       for p in self.page_numbers]
        self.systems = piano_systems(json.loads((layouts / f"{song}.json").read_text()), defaultdict(lambda: 1.0))

    def annotated(self, system: SystemCrop) -> bool:
        middle = sum(system.bottom_staff) / 2
        return any(b["top"] <= middle <= b["top"] + b["height"] for b in self._boxes[system.page - 1])

    def read(self, args, model, vocab, device, cropping) -> list[tuple[SystemCrop, str]]:
        """Each annotated system with its LMX, in reading order."""
        return list(zip(self.annotated_systems(), self.readings(args, model, vocab, device, cropping).lmx))

    def readings(self, args, model, vocab, device, cropping) -> PageReadings:
        """The annotated systems' readings, in reading order (annotated_systems)."""
        return page_readings(model, vocab, self.pages, self.systems, self.annotated, device, args.batch, cropping,
                             decoding.from_arguments(args))

    def annotated_systems(self) -> list[SystemCrop]:
        return list(filter(self.annotated, self.systems))


def bench_olimpic(args, model, vocab, device, cropping) -> dict[str, Counter]:
    samples, _ = split_samples(args.split)
    results = {}
    for song in sorted(set(map(song_of, samples))):
        read = OlimpicSong(song, args.layouts).readings(args, model, vocab, device, cropping)
        results[song] = score(song_truth(song_systems(song)), joined_events(read.lmx, args.out / "work" / song / "systems"))
        print(song, dict(results[song].most_common(3)), retried(read), flush=True)
    return results


def transcribe_olimpic_pages(args, model, vocab, device, cropping) -> None:
    """Spec 2 (docs/EVAL_SETS.md): each IMSLP page of the clean dev songs as <song>-p<page>.musicxml,
    beside olimpic_pages_gold.py's gold, and <song>-p<page>.lmx.json (as transcribe_pages). A song is
    read whole and the meter carried from page to page, as a reader would; it is written by page
    because musicdiff's time and memory grow with the score."""
    args.out.mkdir(parents=True, exist_ok=True)
    for song in clean_dev_songs():
        olimpic = OlimpicSong(song, args.layouts)
        read = olimpic.readings(args, model, vocab, device, cropping)
        print(song, retried(read), flush=True)
        bar = None
        for index, number in enumerate(olimpic.page_numbers, 1):
            lmx = [reading for system, reading in zip(olimpic.annotated_systems(), read.lmx) if system.page == index]
            name = f"{song}-p{number}"
            tally = CountingTally()
            ruled = ruled_systems(lmx, rules_from_arguments(args), bar, None, tally)
            (args.out / f"{name}.lmx.json").write_text(json.dumps(lmx))
            (args.out / f"{name}.musicxml").write_text(joined_musicxml(ruled, frozenset(), carried=bar))
            mended = mended_beams(ruled, frozenset(), carried=bar)
            for reading in lmx:
                bar = bar_at_end(reading.split(), bar)
            print(name, f"{len(lmx)} systems, {mended} beams mended, {tally.line()}", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("checkpoint", type=Path)
    ap.add_argument("source", choices=["mutopia", "olimpic", "olimpic-pages", "pages", "rendered", "score"])
    ap.add_argument("--binary", help="mutopia: finds the systems")
    ap.add_argument("--model", help="mutopia: the recognizer's model")
    ap.add_argument("--layouts", type=Path, help="olimpic, olimpic-pages: <song>.json from olimpic_benchmark.py pages")
    ap.add_argument("--pages", type=Path, help="pages, rendered: a directory of page images")
    ap.add_argument("--inputs", type=Path, nargs="+", help="score: a PDF or page images, in order")
    ap.add_argument("--scores", help="rendered: the list given to synthetic_benchmark.py")
    ap.add_argument("--count", type=int, default=100, help="rendered: as for synthetic_benchmark.py")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--split", choices=["dev", "test"], default="dev")
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--crop", choices=["learned", "emptiest"], default="learned",
                    help="each system's crop rows: the learned crop model, or the emptiest row (the crop before 2026-12-01)")
    ap.add_argument("--crop-model", type=Path, default=CROP_MODEL, help="--crop learned: its checkpoint")
    add_give_back_argument(ap)
    ap.add_argument("--no-counting", action="store_true",
                    help="pages, score, olimpic-pages: leave overfull voices as read (seq.hidden_counting, on by default since 2026-12-04)")
    ap.add_argument("--meter", type=Path,
                    help="pages, score: the meter model's parameters (seq.meter_model; default: meter/ beside the checkpoint)")
    ap.add_argument("--no-meter", action="store_true",
                    help="pages, score: counting without the meter model's bars (on by default since 2026-12-13)")
    decoding.add_arguments(ap)
    args = ap.parse_args()
    device = torch.device("cuda")
    vocab = Vocab.load(VOCABULARY)
    model = load_model(args.checkpoint, device)
    cropping = cropping_from_arguments(args, device)
    if args.source == "pages":
        transcribe_pages(args, model, vocab, device, cropping)
        return
    if args.source == "score":
        transcribe_score(args, model, vocab, device, cropping)
        return
    if args.source == "olimpic-pages":
        transcribe_olimpic_pages(args, model, vocab, device, cropping)
        return
    bench = {"mutopia": bench_mutopia, "olimpic": bench_olimpic, "rendered": bench_rendered}[args.source]
    results = bench(args, model, vocab, device, cropping)
    save_results(results, args.out / "results.json", lambda item: item)
    report(results, "pieces", show_worst=args.split != "test")


if __name__ == "__main__":
    main()
