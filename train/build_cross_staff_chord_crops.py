"""System crops of systems holding a lower-staff chord beamed with its top heads on the upper staff
(seq.cross_staff_chords; Solution Review "cross-staff figures and notes", option A1, approved 2026-12-08), for the
sequence model (train_seq.py). The base sets draw every chord on its own staff, as PDMX writes them; prints often draw
the top heads on the treble staff on the chord's one stem (Polish 062 b12), and the default reader drops them there.

usage: build_cross_staff_chord_crops.py --scores LIST.txt --out DIR [--systems-per-score K] [--renders R]
                                        [--thick-beams] [--round-heads] [--marks] [--workers W]

Up to K systems of every training score (build_seq_dataset.is_training_score) holding a candidate group, those whose
group's voice also rests first (taken_systems). Each is drawn R times, render r from a generator of its own (seeded by score, system and r) with
build_seq_dataset's per-system draws (meter symbols, tuplet numbers, marks in the marks style), always with the heads
moved; a render is kept only where Verovio drew every moved head by the upper staff (all_heads_above), and the label
follows the drawing.

Writes DIR/samples/<score index>/s<k>.png + .lmx + .staves.json, an outcome.json per score (systems taken, crops
written, groups and heads moved, groups whose voice also rests, renders dropped and why, systems and renders that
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
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

import verovio

import build_seq_dataset as b
from omr.pieces import pdmx_license_conflicts
from seq import cross_staff_chords
from seq.drawn_arcs import tag_arc_notes
from seq.grace_slash import tag_slashed_graces
from seq.tuplet_display import ScoreTuplets, TupletDrawing

TUPLETS = TupletDrawing(None, False)


def render(tk: verovio.toolkit, in_order: list, i: int, style: b.Style, tuplets: ScoreTuplets, rng: random.Random,
           outcome: Counter) -> b.Sample | None:
    """One drawing of system i with its candidate heads moved, from rng; None where it is not drawn as labelled."""
    systems = list(in_order)
    systems[i] = copy.copy(in_order[i])
    systems[i].part = copy.deepcopy(in_order[i].part)  # each render takes its own meter, tuplet and mark draws
    part = systems[i].part
    if style.marks:
        b.add_marks(part, rng)
    b.draw_some_meters_as_symbols(part, rng)
    b.draw_tuplet_numbers(part, False, tuplets, rng)
    moved, head_ids, groups = cross_staff_chords.with_heads_moved(part)
    if not head_ids:
        outcome["LOUD renders whose marks left no candidate"] += 1
        return None
    drawing = b.SystemDrawing(tk, systems, i, style, tuplets.look, False, False)
    sample = drawing.sample(moved, rng)
    if sample is None:
        outcome["LOUD renders not drawn as labelled"] += 1
        return None
    if not cross_staff_chords.all_heads_above(sample.drawn.svg, sample.drawn.origin[0], sample.drawn.staves, head_ids,
                                              b.rasterized):
        outcome["LOUD renders with a moved head drawn by the lower staff"] += 1
        return None
    outcome["groups moved"] += len(groups)
    outcome["heads moved"] += len(head_ids)
    outcome["groups whose voice also rests"] += sum(g.voice_has_rests for g in groups)
    return sample


def taken_systems(in_order: list, k: int, outcome: Counter) -> list[int]:
    """Up to k systems holding a candidate group: first those where a group's voice also rests (the print's shape), then
    the rest, each in the order they print."""
    found = []
    for i, system in enumerate(in_order):
        try:
            groups = cross_staff_chords.candidates(system.part)
            if groups:
                b.linearize(system.part)
        except Exception:  # noqa: BLE001  a label outside the vocabulary: the system cannot be taken
            outcome["systems that raised"] += 1
            continue
        if groups:
            found.append((not any(g.voice_has_rests for g in groups), i))
    return [i for _, i in sorted(found)[:k]]


def draw_systems(index: int, source: str, k: int, renders: int, style: b.Style, target: Path,
                 outcome: Counter) -> None:
    """Writes R drawings of each of the k systems taken_systems picks."""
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
    written = 0
    for i in taken_systems(in_order, k, outcome):
        outcome["systems taken"] += 1
        for r in range(renders):
            try:
                sample = render(tk, in_order, i, style, tuplets, random.Random(f"{index}:{i}:{r}"), outcome)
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
