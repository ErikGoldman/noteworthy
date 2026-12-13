"""System crops of every system whose cross-staff voice has a rest the print would draw on the other staff
(seq.cross_staff_rests), drawn as the rests pilot's arm drew them (rests option 2.1, scratch/2026-12-05_rests_q12/
build_xs.py and the rerun's 2-in-3 choice; MULTI_VOICE.md 2026-12-07), for the sequence model (train_seq.py). The
base sets draw such systems in place (build_seq_dataset.py --cross-staff-rests), but they draw only a few random
systems a score and few scores hold one; this set takes them all, as the pilot's arm did.

usage: build_cross_staff_rest_crops.py --scores LIST.txt --out DIR [--systems-per-score K] [--renders R]
                                       [--thick-beams] [--round-heads] [--marks] [--workers W]

Up to K systems of every training score (build_seq_dataset.is_training_score), in the order they print, whose
candidate rests change the label when moved. Each is drawn R times, render r from a generator of its own (seeded by
score, system and r) with build_seq_dataset's per-system draws (meter symbols, tuplet numbers, marks in the marks
style): build_seq_dataset.moved_rests_sample draws it moved where the hash of `<score>/<system>/r<r>` picks it (2 in
3) and every moved glyph lands on its staff, and as written otherwise; the label follows the drawing.

Writes DIR/samples/<score index>/s<k>.png + .lmx + .staves.json, an outcome.json per score (systems taken, crops
written, moved_rests_sample's counts, grace slashes, systems that raised, unreadable scores), and
DIR/samples.train.txt. A score's directory is written whole or not at all, so an interrupted run resumes where it
stopped. Scores that hang inside Verovio are listed in DIR/hung.txt and skipped by later runs.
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
from pathlib import Path

import verovio

import build_seq_dataset as b
from omr.pieces import pdmx_license_conflicts
from seq import cross_staff_rests
from seq.drawn_arcs import tag_arc_notes
from seq.grace_slash import tag_slashed_graces
from seq.tuplet_display import ScoreTuplets, TupletDrawing

TUPLETS = TupletDrawing(None, False)


def moves_a_rest(part: ET.Element) -> bool:
    """Whether moving the part's candidate rests changes its label."""
    moved, rests = cross_staff_rests.with_rests_moved(part)
    return bool(rests) and b.linearize(moved) != b.linearize(part)


def render(tk: verovio.toolkit, in_order: list, i: int, style: b.Style, tuplets: ScoreTuplets, name: str,
           rng: random.Random, outcome: Counter) -> b.Sample | None:
    """One drawing of system i, moved or as written (b.moved_rests_sample), from rng."""
    systems = list(in_order)
    systems[i] = copy.copy(in_order[i])
    systems[i].part = copy.deepcopy(in_order[i].part)  # each render takes its own meter, tuplet and mark draws
    part = systems[i].part
    if style.marks:
        b.add_marks(part, rng)
    b.draw_some_meters_as_symbols(part, rng)
    b.draw_tuplet_numbers(part, False, tuplets, rng)
    drawing = b.SystemDrawing(tk, systems, i, style, tuplets.look, False, False)
    sample = b.moved_rests_sample(drawing, name, rng, outcome) or drawing.sample(part, rng)
    if sample is None:
        outcome["renders not drawn as labelled"] += 1
    return sample


def draw_systems(index: int, source: str, k: int, renders: int, style: b.Style, target: Path,
                 outcome: Counter) -> None:
    """Writes R drawings of each of the score's first k systems that move a rest."""
    rng = random.Random(index)
    part = b.piano_part(b.load_musicxml(Path(source)))
    if part is None:
        return
    b.without_octave_clefs(part)
    tag_slashed_graces(part)
    tag_arc_notes(part)
    b.break_into_systems(part, rng)
    in_order = [s for page in b.split_part_to_systems(part) for s in page.systems]
    tuplets = ScoreTuplets.drawn(TUPLETS, rng)
    tk = verovio.toolkit()
    tk.setOptions({"xmlIdSeed": index})
    taken = written = 0
    for i, system in enumerate(in_order):
        if taken == k:
            break
        try:
            if not moves_a_rest(system.part):
                continue
        except Exception:  # noqa: BLE001  a label outside the vocabulary: the system cannot be taken
            outcome["systems that raised"] += 1
            continue
        taken += 1
        outcome["systems taken"] += 1
        for r in range(renders):
            try:
                sample = render(tk, in_order, i, style, tuplets, f"{index:06d}/{i}/r{r}",
                                random.Random(f"{index}:{i}:{r}"), outcome)
            except Exception as e:  # noqa: BLE001  nothing may reach the pool (CairoError cannot be unpickled)
                print(f"score {index} system {i} render {r}: {type(e).__name__}: {e}", file=sys.stderr, flush=True)
                outcome["renders that raised"] += 1
                continue
            if sample is not None:
                b.write_sample(target / f"s{written}", sample.drawn.image, sample.drawn.staves, None, sample.lmx)
                outcome.update(sample.slashes.as_dict())
                outcome.update(sample.arcs)
                outcome["crops"] += 1
                written += 1


def build_score(job: tuple[int, str, Path, int, int, b.Style]) -> Counter:
    """Draws one score's systems; returns its outcome counts."""
    index, source, out, k, renders, style = job
    target = out / "samples" / f"{index:06d}"
    if target.exists():
        return Counter(json.loads((target / "outcome.json").read_text()))
    outcome = Counter()
    partial = target.with_name(target.name + ".partial")
    shutil.rmtree(partial, ignore_errors=True)
    partial.mkdir(parents=True)
    try:
        draw_systems(index, source, k, renders, style, partial, outcome)
    except Exception:  # noqa: BLE001  an unreadable score is left out whole, as build_seq_dataset leaves it
        outcome["unreadable scores"] += 1
    (partial / "outcome.json").write_text(json.dumps(outcome, sort_keys=True))
    partial.rename(target)
    return outcome


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scores", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--systems-per-score", type=int, default=8)
    ap.add_argument("--renders", type=int, default=2)
    ap.add_argument("--thick-beams", action="store_true")
    ap.add_argument("--round-heads", action="store_true")
    ap.add_argument("--marks", action="store_true")
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    args = ap.parse_args()
    sources = args.scores.read_text().split("\n")
    hung_log = args.out / "hung.txt"
    hung = set(hung_log.read_text().split("\n")) if hung_log.exists() else set()
    conflicts = pdmx_license_conflicts(b.DATA / "raw" / "pdmx")
    style = b.Style(thick_beams=args.thick_beams, round_heads=args.round_heads, marks=args.marks)
    jobs = [(i, s, args.out, args.systems_per_score, args.renders, style) for i, s in enumerate(sources)
            if s not in hung and b.is_training_score(s, conflicts)]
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
            if done % 2000 == 0:
                print(f"{done}/{len(jobs)} scores, {dict(totals)}", flush=True)
        pool.terminate()
    for partial in (args.out / "samples").glob("*.partial"):
        shutil.rmtree(partial)
    kept = {f"{job[0]:06d}" for job in jobs}
    names = sorted(f"samples/{p.parent.name}/{p.stem}" for p in (args.out / "samples").glob("[0-9]*/*.lmx")
                   if p.parent.name in kept)
    (args.out / "samples.train.txt").write_text("\n".join(names) + "\n")
    print(f"{len(names)} crops from {len(jobs)} scores: {dict(sorted(totals.items()))}")


if __name__ == "__main__":
    main()
