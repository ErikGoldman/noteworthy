"""System crops where one printed notehead serves two voices of different lengths, drawn with both stem layouts
(seq.shared_heads; Solution Review "one notehead shared by two voices", option 2.8, adopted 2026-12-05), for the
sequence model (train_seq.py).

usage: build_shared_head_crops.py --scores LIST.txt --out DIR [--workers W]

Every system of every training score (build_seq_dataset.is_training_score) that holds a one-head place
(seq.shared_heads.SharedHead.drawn_as_one_head) is drawn twice, from one engraving draw:

  one_head      the filled note headless, its stem hanging from the open head; the label as the source has it,
                grace slashes as drawn (seq.grace_slash)
  stems_turned  the same with the long note's stem and the short voice's stems in the place's bar turned over; the
                label follows the stems

Systems are cut as build_seq_dataset.py cuts them (its seed per score index), and kept where that builder keeps a
system drawn alone (10 to MAX_TOKENS tokens, nothing open at an edge); each drawing is otherwise Verovio's plain one.
A turned drawing is left out where Verovio drew no turn (its image equals one_head's) or the short voice crosses
staves in the place's bar (seq.shared_heads.short_voice_crosses_staves). Q14 pilot's builder (MULTI_VOICE.md
2026-12-04 13:45) did the same on every score of the list, except that it turned the long note's stem alone, not its
whole chord (seq.shared_heads.stems_turned).

The scores of Q9's held-out render probe (the first Q9_PROBE_SCORES of the list in its SHUFFLE_SEED order) are left
out, so that probe stays unseen by models trained on this set.

Writes DIR/samples/<score index>/s<k>_<drawing>.png + .lmx + .staves.json for system k, an outcome.json per score
(counts of written and left-out drawings, systems that raised, short-note groups Verovio had hidden), and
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
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import verovio

import build_seq_dataset as b
from omr.pieces import pdmx_license_conflicts
from seq.drawn_arcs import tag_arc_notes, with_arcs_as_drawn
from seq.grace_slash import SlashCounts, tag_slashed_graces, with_slashes_as_drawn
from seq.shared_heads import (headless_groups, mark_headless, short_notes_headless, short_voice_crosses_staves,
                              stems_turned)
from seq.staff_positions import Staves, staff_count

Q9_PROBE_SCORES = 5999
SHUFFLE_SEED = 20261203
HEADLESS_SHOWN = b.Style(headless_stems_shown=True)


@dataclass(frozen=True)
class Drawing:
    lmx: str  # grace slashes, slurs and ties as drawn (seq.grace_slash, seq.drawn_arcs)
    source_lmx: str  # as the edited part writes it
    image: np.ndarray
    staves: Staves
    hidden: int  # short-note groups Verovio hid, shown again
    slashes: SlashCounts
    arcs: Counter


def turned_one_head(part: ET.Element) -> bool:
    return stems_turned(part) and short_notes_headless(part)


def drawing(tk: verovio.toolkit, system_part: ET.Element, edit: Callable[[ET.Element], bool], seed: int
            ) -> Drawing | None:
    """The system edited by `edit` on a copy and drawn; None where the edit does not apply or the drawing's staves
    are not the label's."""
    part = copy.deepcopy(system_part)
    if not edit(part):
        return None
    source_lmx = b.linearize(part)
    marked = mark_headless(part)
    musicxml = ET.tostring(b.part_to_score(part).getroot(), encoding="unicode", xml_declaration=True)
    rendered = b.drawn_system(tk, musicxml, random.Random(seed), HEADLESS_SHOWN)
    if rendered is None or rendered.staves is None or len(rendered.staves.centres) != staff_count(source_lmx):
        return None
    groups, hidden = headless_groups(tk.renderToSVG(1).encode())
    if groups != marked:
        raise ValueError(f"{groups} headless note groups in the SVG, {marked} marked")
    labelled, slashes = with_slashes_as_drawn(part, rendered.svg)
    labelled, arcs = with_arcs_as_drawn(labelled, tk.getMEI(), rendered.svg)
    return Drawing(b.linearize(labelled), source_lmx, rendered.image, rendered.staves, hidden, slashes, arcs)


def systems_of(index: int, source: str) -> list:
    """The score's systems as build_seq_dataset.build_score cuts them."""
    part = b.piano_part(b.load_musicxml(Path(source)))
    if part is None:
        return []
    b.without_octave_clefs(part)
    tag_slashed_graces(part)
    tag_arc_notes(part)
    b.break_into_systems(part, random.Random(index))
    return [s for page in b.split_part_to_systems(part) for s in page.systems]


def write(target: Path, k: int, name: str, drawn: Drawing, outcome: Counter) -> None:
    """System k's drawing `name` as s<k>_<name>."""
    b.write_sample(target / f"s{k}_{name}", drawn.image, drawn.staves, None, drawn.lmx)
    outcome[name] += 1
    outcome["hidden groups shown"] += drawn.hidden > 0
    outcome.update(drawn.slashes.as_dict())
    outcome.update(drawn.arcs)


def draw_system(tk: verovio.toolkit, system_part: ET.Element, seed: int, target: Path, k: int,
                outcome: Counter) -> None:
    """Writes the system's one-head drawing and, unless left out, its turned one."""
    lmx = b.linearize(system_part)
    if b.open_at_an_edge(lmx) or not 10 <= len(lmx.split()) <= b.MAX_TOKENS:
        return
    one_head = drawing(tk, system_part, short_notes_headless, seed)
    if one_head is None:
        return
    if one_head.source_lmx != lmx:
        raise ValueError("short_notes_headless changed the label")
    write(target, k, "one_head", one_head, outcome)
    turned = drawing(tk, system_part, turned_one_head, seed)
    if turned is None:
        return
    if np.array_equal(turned.image, one_head.image):
        outcome["turn not drawn"] += 1
    elif short_voice_crosses_staves(system_part):
        outcome["short voice crosses staves"] += 1
    else:
        write(target, k, "stems_turned", turned, outcome)


def build_score(job: tuple[int, str, Path]) -> Counter:
    """Draws every system of one score; returns its outcome counts."""
    index, source, out = job
    target = out / "samples" / f"{index:06d}"
    if target.exists():
        return Counter(json.loads((target / "outcome.json").read_text()))
    outcome = Counter()
    try:
        systems = systems_of(index, source)
    except Exception:  # noqa: BLE001  an unreadable score is left out whole, as build_seq_dataset leaves it
        systems = []
        outcome["unreadable scores"] += 1
    partial = target.with_name(target.name + ".partial")
    shutil.rmtree(partial, ignore_errors=True)
    partial.mkdir(parents=True)
    tk = verovio.toolkit()
    tk.setOptions({"xmlIdSeed": index})
    for k, system in enumerate(systems):
        try:
            draw_system(tk, system.part, index * 1000 + k, partial, k, outcome)
        except Exception as e:  # noqa: BLE001  nothing may reach the pool (CairoError cannot be unpickled)
            print(f"score {index} system {k}: {type(e).__name__}: {e}", file=sys.stderr, flush=True)
            outcome["systems that raised"] += 1
    (partial / "outcome.json").write_text(json.dumps(outcome))
    partial.rename(target)
    return outcome


def q9_probe_indices(sources: list[str]) -> set[int]:
    order = list(range(len(sources)))
    random.Random(SHUFFLE_SEED).shuffle(order)
    return set(order[:Q9_PROBE_SCORES])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scores", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    args = ap.parse_args()
    sources = args.scores.read_text().split("\n")
    hung_log = args.out / "hung.txt"
    hung = set(hung_log.read_text().split("\n")) if hung_log.exists() else set()
    conflicts = pdmx_license_conflicts(b.DATA / "raw" / "pdmx")
    probe = q9_probe_indices(sources)
    jobs = [(i, s, args.out) for i, s in enumerate(sources)
            if i not in probe and s not in hung and b.is_training_score(s, conflicts)]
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
