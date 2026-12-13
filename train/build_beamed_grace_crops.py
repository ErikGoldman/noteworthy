"""System crops with grace figures inside beamed groups (seq.beamed_graces), drawn as Grace Q22's set (Solution
Review "grace note's flag count", Q22, MARKS.md 2026-12-05 16:20; put in the full run's mix 2026-12-05), for the
sequence model (train_seq.py).

usage: build_beamed_grace_crops.py --scores LIST.txt --out DIR [--systems-per-score K] [--thick-beams] [--workers W]

Up to K systems of every training score (build_seq_dataset.is_training_score), chosen as Q22's builder chose them:
the systems build_seq_dataset.py --broken-beams --tuplet-hiding often takes (a group whose second beam can break),
cut, shuffled and with their random draws as there, the beams left unbroken. Each such system is drawn twice from one
random state:

  plain   build_seq_dataset's drawing, Q22's matched control; never written. A system is kept only where it is drawn
          right, and the systems after it draw from the random state it leaves.
  graced  the same system with grace figures put inside beamed groups, from a generator of its own (seed
          index * 1000 + k), so that every engraving draw is the plain drawing's; the label follows the print.

The scores of Q22's held-out render probe (lines Q22_HELD_OUT of the list) are left out, so that probe stays unseen
by models trained on this set.

Writes DIR/samples/<score index>/s<k>.png + .lmx + .staves.json for the k-th kept system, an outcome.json per score
(systems written, figures put in, systems lost because the graced copy took no figure, ran past MAX_TOKENS or was
drawn wrong, systems that raised, unreadable scores), and DIR/samples.train.txt. A score's directory is written whole
or not at all, so an interrupted run resumes where it stopped. Scores that hang inside Verovio are listed in
DIR/hung.txt and skipped by later runs.
"""
from __future__ import annotations

import argparse
import copy
import json
import multiprocessing as mp
import os
import random
import shutil
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import verovio

import build_seq_dataset as b
from omr.pieces import pdmx_license_conflicts
from seq.beamed_graces import graces_in_beamed_groups
from seq.broken_beams import broken_second_beams
from seq.drawn_arcs import tag_arc_notes, with_arcs_as_drawn
from seq.grace_slash import SlashCounts, tag_slashed_graces, with_slashes_as_drawn
from seq.staff_positions import Staves, staff_count
from seq.tuplet_display import ScoreTuplets, TupletDrawing

Q22_HELD_OUT = range(6400, 7000)
TUPLETS = TupletDrawing("often", False)
ADDED_GRACE_TAG = "nw-slash-added-"  # seq.grace_slash ids of the graces graces_in_beamed_groups puts in


@dataclass(frozen=True)
class Drawing:
    lmx: str  # grace slashes, slurs and ties as drawn (seq.grace_slash, seq.drawn_arcs)
    image: np.ndarray
    staves: Staves
    slashes: SlashCounts
    arcs: Counter


@dataclass(frozen=True)
class Score:
    """What every system of one score is drawn with."""
    index: int
    in_order: list  # its systems, in the order they print
    tuplets: ScoreTuplets
    style: b.Style
    tk: verovio.toolkit


def generator_at(state: tuple) -> random.Random:
    rng = random.Random()
    rng.setstate(state)
    return rng


def taken_by_broken_beams_builder(part: ET.Element, rng: random.Random) -> bool:
    """Whether build_seq_dataset.py --broken-beams takes the system, with the random draws it makes there; the beams
    are broken on a throwaway copy."""
    return broken_second_beams(copy.deepcopy(part), rng) > 0


def drawn_part_and_line(score: Score, i: int, part: ET.Element, lmx: str) -> tuple[ET.Element, tuple[int, int] | None]:
    """What Verovio draws for system i with `part` as its label part, and its neighbours (b.with_neighbours) when a
    tie or slur runs on from or into the systems beside it."""
    return b.drawn_part_and_line(score.in_order, i, part, lmx)


def drawing(score: Score, i: int, part: ET.Element, lmx: str, hide_name: bool, rng: random.Random) -> Drawing | None:
    """b.build_score's drawing of system i with `part` as its label part (linearized: lmx), or None where that builder
    drops it (staves not as labelled, ottavas not drawn as labelled); its label's grace slashes, slurs and ties are the
    drawing's."""
    drawn, neighbours = drawn_part_and_line(score, i, part, lmx)
    musicxml_score = b.part_to_score(drawn).getroot()
    if hide_name:
        b.hide_part_name(musicxml_score)
    musicxml = ET.tostring(musicxml_score, encoding="unicode", xml_declaration=True)
    rendered = b.drawn_system(score.tk, musicxml, rng, score.style, neighbours[0] if neighbours else None,
                              score.tuplets.look)
    if rendered is None or rendered.staves is None or len(rendered.staves.centres) != staff_count(lmx):
        return None
    if not b.ottavas_drawn_as_labelled(score.tk, part, neighbours or (0, 0)):
        return None
    labelled, slashes = with_slashes_as_drawn(part, rendered.svg)
    labelled, arcs = with_arcs_as_drawn(labelled, score.tk.getMEI(), rendered.svg)
    return Drawing(b.linearize(labelled), rendered.image, rendered.staves, slashes, arcs)


def graced_drawing(score: Score, i: int, rng: random.Random, figure_seed: int, outcome: Counter) -> Drawing | None:
    """System i with grace figures inside its beamed groups, drawn with the plain drawing's engraving draws; None
    where the system is not kept. Takes from rng exactly what Q22's builder took."""
    part = score.in_order[i].part
    if not taken_by_broken_beams_builder(part, rng):
        return None
    b.draw_some_meters_as_symbols(part, rng)
    b.draw_tuplet_numbers(part, False, score.tuplets, rng)
    lmx = b.linearize(part)  # before the next draw: a label outside the vocabulary raises, and Q22 drew nothing more
    hide_name = rng.random() < b.PART_NAME_HIDDEN
    if not 10 <= len(lmx.split()) <= b.MAX_TOKENS:
        return None
    engraving = rng.getstate()
    if drawing(score, i, part, lmx, hide_name, rng) is None:
        return None
    graced = copy.deepcopy(part)
    figures = graces_in_beamed_groups(graced, random.Random(figure_seed))
    if not figures:
        outcome["no figure"] += 1
        return None
    tag_slashed_graces(graced, ADDED_GRACE_TAG)
    graced_lmx = b.linearize(graced)
    if len(graced_lmx.split()) > b.MAX_TOKENS:
        outcome["graced too long"] += 1
        return None
    drawn = drawing(score, i, graced, graced_lmx, hide_name, generator_at(engraving))
    if drawn is None:
        outcome["graced drawn wrong"] += 1
        return None
    outcome["figures"] += figures
    outcome.update(drawn.slashes.as_dict())
    outcome.update(drawn.arcs)
    return drawn


def score_of(index: int, source: str, style: b.Style, rng: random.Random) -> Score | None:
    """The score's systems as build_seq_dataset.build_score cuts them, and its tuplet drawing; None without a piano
    part."""
    part = b.piano_part(b.load_musicxml(Path(source)))
    if part is None:
        return None
    b.without_octave_clefs(part)
    tag_slashed_graces(part)
    tag_arc_notes(part)
    b.break_into_systems(part, rng)
    systems = [s for page in b.split_part_to_systems(part) for s in page.systems]
    tk = verovio.toolkit()
    tk.setOptions({"xmlIdSeed": index})
    return Score(index, systems, ScoreTuplets.drawn(TUPLETS, rng), style, tk)


def draw_systems(score: Score, k: int, rng: random.Random, target: Path, outcome: Counter) -> None:
    """Writes up to k graced systems of the score, in the shuffled order build_seq_dataset takes them."""
    order = list(range(len(score.in_order)))
    rng.shuffle(order)
    written = 0
    for i in order:
        if written == k:
            break
        try:
            drawn = graced_drawing(score, i, rng, score.index * 1000 + written, outcome)
        except Exception as e:  # noqa: BLE001  nothing may reach the pool (CairoError cannot be unpickled)
            print(f"score {score.index} system {i}: {type(e).__name__}: {e}", file=sys.stderr, flush=True)
            outcome["systems that raised"] += 1
            continue
        if drawn is not None:
            b.write_sample(target / f"s{written}", drawn.image, drawn.staves, None, drawn.lmx)
            outcome["systems"] += 1
            written += 1


def build_score(job: tuple[int, str, Path, int, b.Style]) -> Counter:
    """Draws up to K systems of one score; returns its outcome counts."""
    index, source, out, k, style = job
    target = out / "samples" / f"{index:06d}"
    if target.exists():
        return Counter(json.loads((target / "outcome.json").read_text()))
    outcome = Counter()
    rng = random.Random(index)
    try:
        score = score_of(index, source, style, rng)
    except Exception:  # noqa: BLE001  an unreadable score is left out whole, as build_seq_dataset leaves it
        score = None
        outcome["unreadable scores"] += 1
    partial = target.with_name(target.name + ".partial")
    shutil.rmtree(partial, ignore_errors=True)
    partial.mkdir(parents=True)
    if score is not None:
        draw_systems(score, k, rng, partial, outcome)
    (partial / "outcome.json").write_text(json.dumps(outcome))
    partial.rename(target)
    return outcome


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scores", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--systems-per-score", type=int, default=4)
    ap.add_argument("--thick-beams", action="store_true")
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    args = ap.parse_args()
    sources = args.scores.read_text().split("\n")
    hung_log = args.out / "hung.txt"
    hung = set(hung_log.read_text().split("\n")) if hung_log.exists() else set()
    conflicts = pdmx_license_conflicts(b.DATA / "raw" / "pdmx")
    style = b.Style(thick_beams=args.thick_beams)
    jobs = [(i, s, args.out, args.systems_per_score, style) for i, s in enumerate(sources)
            if i not in Q22_HELD_OUT and s not in hung and b.is_training_score(s, conflicts)]
    totals = Counter()
    # "spawn", not fork: Verovio's font resources do not survive a fork (build_seq_dataset.main).
    with mp.get_context("spawn").Pool(args.workers) as pool:
        pending = [(job, pool.apply_async(build_score, (job,))) for job in jobs]
        for done, (job, result) in enumerate(pending, 1):
            try:
                totals += result.get(timeout=b.HUNG_SCORE_S)
            except mp.TimeoutError:
                with hung_log.open("a") as f:
                    f.write(job[1] + "\n")
                totals["hung scores"] += 1
            if done % 1000 == 0:
                print(f"{done}/{len(jobs)} scores, {dict(totals)}", flush=True)
        pool.terminate()
    for partial in (args.out / "samples").glob("*.partial"):
        shutil.rmtree(partial)
    kept = {f"{job[0]:06d}" for job in jobs}
    names = sorted(f"samples/{p.parent.name}/{p.stem}" for p in (args.out / "samples").glob("[0-9]*/*.lmx")
                   if p.parent.name in kept)
    (args.out / "samples.train.txt").write_text("\n".join(names) + "\n")
    print(f"{len(names)} crops from {len(jobs)} scores: {dict(totals)}")


if __name__ == "__main__":
    main()
