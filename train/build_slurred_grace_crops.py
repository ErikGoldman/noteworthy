"""System crops with graces slurred into either voice of a two-voice staff-bar (seq.slurred_graces), drawn as the graces
Q12 (a) rebuild drew its arm (Solution Review "reader groups against the print", option 2.1; MULTI_VOICE.md 2026-12-07
05:45; put in the full run's mix at a small share by the user 2026-12-07), for the sequence model (train_seq.py).

usage: build_slurred_grace_crops.py --scores LIST.txt --out DIR [--systems-per-score K] [--thick-beams] [--workers W]

Up to K systems of every training score (build_seq_dataset.is_training_score) that have a place for a slurred grace,
cut, shuffled and with their random draws as build_seq_dataset.py draws them (its default tuplet drawing). Each such
system is drawn twice from one random state:

  plain   build_seq_dataset's drawing, the rebuild's matched control; never written. A system is kept only where it is
          drawn right, and the systems after it draw from the random state it leaves.
  graced  the same system with slurred graces, from a generator of its own (seed index * 1000 + k), so that every
          engraving draw is the plain drawing's; the label follows the print, its grace slashes as drawn
          (seq.grace_slash: Verovio draws none on beamed graces).

The scores of the rebuild's held-out render probe (lines HELD_OUT of the list) are left out, so that probe stays unseen
by models trained on this set.

Writes DIR/samples/<score index>/s<k>.png + .lmx + .staves.json for the k-th kept system, an outcome.json per score
(systems written, grace notes and figures put in by kind and shape, places given up because no pitch could be spelled
for certain, systems lost because the graced copy took no grace, ran past MAX_TOKENS or was drawn wrong, systems that
raised, unreadable scores), and DIR/samples.train.txt. A score's directory is written whole or not at all, so an
interrupted run resumes where it stopped. Scores that hang inside Verovio are listed in DIR/hung.txt and skipped by
later runs.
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
from collections import Counter
from pathlib import Path

import verovio

import build_seq_dataset as b
from omr.pieces import pdmx_license_conflicts
from seq.drawn_arcs import tag_arc_notes
from seq.grace_slash import tag_slashed_graces
from seq.slurred_graces import places, slurred_graces
from seq.tuplet_display import ScoreTuplets, TupletDrawing

HELD_OUT = range(6400, 7000)  # the rebuild's held-out render probe: the same scores as grace Q22's
TUPLETS = TupletDrawing(None, False)
ADDED_GRACE_TAG = "nw-slash-added-"  # seq.grace_slash ids of the graces slurred_graces puts in
ADDED_ARC_TAG = "nw-arc-added-"  # seq.drawn_arcs ids of its slurred graces not slashed


def has_a_place(system) -> bool:
    return any(places(m) for m in system.part.findall("measure"))


def graced_sample(drawing: b.SystemDrawing, tuplets: ScoreTuplets, rng: random.Random, grace_seed: int,
                  outcome: Counter) -> b.Sample | None:
    """System drawing.i with slurred graces, drawn with the plain drawing's engraving draws; None where the system is
    not kept. Takes from rng exactly what the rebuild's builder took: the plain drawing's draws."""
    part = drawing.in_order[drawing.i].part
    b.draw_some_meters_as_symbols(part, rng)
    b.draw_tuplet_numbers(part, False, tuplets, rng)
    engraving = rng.getstate()
    if drawing.sample(part, rng) is None:
        return None
    after_plain = rng.getstate()
    graced = copy.deepcopy(part)
    counts = slurred_graces(graced, random.Random(grace_seed))
    outcome["places given up (unspellable)"] += counts.unspellable
    if not counts.graces:
        outcome["no grace"] += 1
        return None
    tag_slashed_graces(graced, ADDED_GRACE_TAG)
    tag_arc_notes(graced, ADDED_ARC_TAG)
    if len(b.linearize(graced).split()) > b.MAX_TOKENS:
        outcome["graced too long"] += 1
        return None
    rng.setstate(engraving)
    sample = drawing.sample(graced, rng)
    rng.setstate(after_plain)
    if sample is None:
        outcome["graced drawn wrong"] += 1
        return None
    outcome["grace notes"] += counts.graces
    outcome["figures"] += counts.figures
    outcome.update(counts.by)
    outcome.update(sample.slashes.as_dict())
    outcome.update(sample.arcs)
    return sample


def draw_systems(index: int, source: str, k: int, style: b.Style, rng: random.Random, target: Path,
                 outcome: Counter) -> None:
    """Writes up to k graced systems of the score, in the shuffled order build_seq_dataset takes them."""
    part = b.piano_part(b.load_musicxml(Path(source)))
    if part is None:
        return
    b.without_octave_clefs(part)
    tag_slashed_graces(part)
    tag_arc_notes(part)
    b.break_into_systems(part, rng)
    in_order = [s for page in b.split_part_to_systems(part) for s in page.systems]
    tuplets = ScoreTuplets.drawn(TUPLETS, rng)
    shuffled = list(in_order)
    rng.shuffle(shuffled)
    tk = verovio.toolkit()
    tk.setOptions({"xmlIdSeed": index})
    written = 0
    for system in shuffled:
        if written == k:
            break
        drawing = b.SystemDrawing(tk, in_order, in_order.index(system), style, tuplets.look, False, False)
        try:
            if not has_a_place(system):
                continue
            sample = graced_sample(drawing, tuplets, rng, index * 1000 + written, outcome)
        except Exception as e:  # noqa: BLE001  nothing may reach the pool (CairoError cannot be unpickled)
            print(f"score {index} system {drawing.i}: {type(e).__name__}: {e}", file=sys.stderr, flush=True)
            outcome["systems that raised"] += 1
            continue
        if sample is not None:
            b.write_sample(target / f"s{written}", sample.drawn.image, sample.drawn.staves, None, sample.lmx)
            outcome["systems"] += 1
            written += 1


def build_score(job: tuple[int, str, Path, int, b.Style]) -> Counter:
    """Draws up to K systems of one score; returns its outcome counts."""
    index, source, out, k, style = job
    target = out / "samples" / f"{index:06d}"
    if target.exists():
        return Counter(json.loads((target / "outcome.json").read_text()))
    outcome = Counter()
    partial = target.with_name(target.name + ".partial")
    shutil.rmtree(partial, ignore_errors=True)
    partial.mkdir(parents=True)
    try:
        draw_systems(index, source, k, style, random.Random(index), partial, outcome)
    except Exception:  # noqa: BLE001  an unreadable score is left out whole, as build_seq_dataset leaves it
        outcome["unreadable scores"] += 1
    (partial / "outcome.json").write_text(json.dumps(outcome, sort_keys=True))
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
            if i not in HELD_OUT and s not in hung and b.is_training_score(s, conflicts)]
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
    print(f"{len(names)} crops from {len(jobs)} scores: {dict(sorted(totals.items()))}")


if __name__ == "__main__":
    main()
