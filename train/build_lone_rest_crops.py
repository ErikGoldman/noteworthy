"""System crops with the other voice's rests hidden beside lone notes (seq.lone_rests), so that only stems name a lone
stretch's voice, as lone notes Q4's arm 2.1 drew them (MULTI_VOICE.md 2026-12-07 17:10; put in the full run's mix by
the user 2026-12-07), for the sequence model (train_seq.py). With --form staff_gap it hides instead the rests of a voice whose staff is left
blank while the other staff plays (seq.hidden_staff_rests; silent-voices Solution Review, resumed 2026-12-14); the default
form, lone, is the set above, unchanged.

usage: build_lone_rest_crops.py --scores LIST.txt --out DIR [--form lone|staff_gap] [--systems-per-score K] [--workers W]

Up to K systems of every training score (build_seq_dataset.is_training_score) that hold a candidate of the form, cut,
shuffled and with their random draws as build_seq_dataset.py draws them (its default tuplet drawing). Each such system
is drawn twice from one random state:

  plain   build_seq_dataset's drawing, the pilot's twin; never written. A system is kept only where it is drawn
          right, and the systems after it draw from the random state it leaves.
  hidden  the same system with the form's rests hidden, from the same engraving draws; kept only if it draws as intended
          (seq.lone_rests.drawn_as_intended: label and image differ from plain only by the hidden rests).

The scores of the graces rebuild's held-out render probe (lines HELD_OUT of the list) are left out, as Q22 and the
slurred-graces set leave them out, so that every probe on those scores stays unseen by models trained on this set.

Writes DIR/samples/<score index>/s<k>.png + .lmx + .staves.json for the k-th kept system, an outcome.json per score
(systems written, candidate stretches by form, position and staff, systems lost because the hidden copy drew
otherwise than intended or was drawn wrong, systems that raised, unreadable scores), and DIR/samples.train.txt. A
score's directory is written whole or not at all, so an interrupted run resumes where it stopped. Scores that hang
inside Verovio are listed in DIR/hung.txt and skipped by later runs.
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
from seq import hidden_staff_rests, lone_rests
from seq.drawn_arcs import tag_arc_notes
from seq.grace_slash import tag_slashed_graces
from seq.lone_rests import drawn_as_intended
from seq.tuplet_display import ScoreTuplets, TupletDrawing

HELD_OUT = range(6400, 7000)  # the graces rebuild's held-out render probe: the same scores as grace Q22's
TUPLETS = TupletDrawing(None, False)
FORMS = {  # name: (the part's candidates, hide them in place and return them)
    "lone": (lone_rests.candidates, lone_rests.hide_rests_beside_lone_notes),
    "staff_gap": (hidden_staff_rests.candidates, hidden_staff_rests.hide_rests_in_staff_gaps),
}


def hidden_sample(drawing: b.SystemDrawing, tuplets: ScoreTuplets, rng: random.Random, outcome: Counter,
                  form: str) -> b.Sample | None:
    """System drawing.i with the form's rests hidden, drawn with the plain drawing's engraving draws;
    None where the system is not kept. Takes from rng exactly the plain drawing's draws."""
    part = drawing.in_order[drawing.i].part
    b.draw_some_meters_as_symbols(part, rng)
    b.draw_tuplet_numbers(part, False, tuplets, rng)
    engraving = rng.getstate()
    plain = drawing.sample(part, rng)
    if plain is None:
        return None
    after_plain = rng.getstate()
    hidden_part = copy.deepcopy(part)
    found = FORMS[form][1](hidden_part)
    rng.setstate(engraving)
    sample = drawing.sample(hidden_part, rng)
    rng.setstate(after_plain)
    if sample is None:
        outcome["LOUD hidden copy drawn wrong"] += 1
        return None
    if not drawn_as_intended(plain.lmx, plain.drawn.image, sample.lmx, sample.drawn.image):
        outcome["LOUD hidden copy not drawn as intended (layout moved)"] += 1
        return None
    outcome["rests hidden"] += sum(len(c.rests) for c in found)
    outcome.update(f"stretches {c.form} {c.position} staff {c.staff}" for c in found)
    outcome.update(sample.slashes.as_dict())
    outcome.update(sample.arcs)
    return sample


def draw_systems(index: int, source: str, k: int, style: b.Style, form: str, rng: random.Random, target: Path,
                 outcome: Counter) -> None:
    """Writes up to k systems of the score with hidden rests, in the shuffled order build_seq_dataset takes them."""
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
            if not FORMS[form][0](system.part):
                continue
            outcome["candidate systems"] += 1
            sample = hidden_sample(drawing, tuplets, rng, outcome, form)
        except Exception as e:  # noqa: BLE001  nothing may reach the pool (CairoError cannot be unpickled)
            print(f"score {index} system {drawing.i}: {type(e).__name__}: {e}", file=sys.stderr, flush=True)
            outcome["systems that raised"] += 1
            continue
        if sample is not None:
            b.write_sample(target / f"s{written}", sample.drawn.image, sample.drawn.staves, None, sample.lmx)
            outcome["systems"] += 1
            written += 1


def build_score(job: tuple[int, str, Path, int, b.Style, str]) -> Counter:
    """Draws up to K systems of one score; returns its outcome counts."""
    index, source, out, k, style, form = job
    target = out / "samples" / f"{index:06d}"
    if target.exists():
        return Counter(json.loads((target / "outcome.json").read_text()))
    outcome = Counter()
    partial = target.with_name(target.name + ".partial")
    shutil.rmtree(partial, ignore_errors=True)
    partial.mkdir(parents=True)
    try:
        draw_systems(index, source, k, style, form, random.Random(index), partial, outcome)
    except Exception:  # noqa: BLE001  an unreadable score is left out whole, as build_seq_dataset leaves it
        outcome["unreadable scores"] += 1
    (partial / "outcome.json").write_text(json.dumps(outcome, sort_keys=True))
    partial.rename(target)
    return outcome


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scores", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--form", choices=sorted(FORMS), default="lone")
    ap.add_argument("--systems-per-score", type=int, default=2)
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    args = ap.parse_args()
    sources = args.scores.read_text().split("\n")
    hung_log = args.out / "hung.txt"
    hung = set(hung_log.read_text().split("\n")) if hung_log.exists() else set()
    conflicts = pdmx_license_conflicts(b.DATA / "raw" / "pdmx")
    jobs = [(i, s, args.out, args.systems_per_score, b.Style(), args.form) for i, s in enumerate(sources)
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
