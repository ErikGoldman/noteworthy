"""The meter model's held-out renders (CPU): every system of the unseen held-out PDMX piano scores, drawn as training
draws systems and laid out like dev's, for the reader to read (meter_reads.py) and the meter model to be fitted on
(train/seq/meter_model/fit.py).

Scores: the unseen held-out PDMX scores (synthetic_benchmark.unseen_scores) less PDMX license conflicts, the synthetic
benchmark's dev and test splits and every score sharing a piece with them, and any score whose PDMX title names a work
of a dev set (DEV_WORKS). Each is cut into systems with dev's bars per system, and every system drawn as
build_seq_dataset's SystemDrawing draws training systems (the builder's engraving options, ties and slurs into the
neighbours, slashed graces, meters as symbols) with training's tuplet hiding: each score draws the "often" mix of
seq.tuplet_display, and every system holding a tuplet is drawn a second time with every number hidden ("<k>h"), so
hidden groups occur, as plain held-out renders hold almost none. Each system is justified out to a dev system's ink width
in interlines: of SEEDS engraving draws, the one whose natural width is nearest the target without passing it (else the
narrowest), then stretched to the target, never squeezed. Verovio leaves a lone line unjustified when it would fill
under minLastJustification of the page, so that is 0 here. Dev's layout: meter_render_layout.json.

Deterministic: every draw is seeded by the score's index and the system's name. A score's directory is written whole,
so a stopped run resumes.
Out: OUT/<index>/<k>[h].png|.lmx|.staves.json and OUT/<index>/meta.json (one entry a drawn system, or why it was not).
usage: meter_renders.py OUT [--workers N]   (CPU, from eval/, under a memory cap; about 2 GB with 8 workers)"""
from __future__ import annotations

import argparse, copy, csv, json, multiprocessing as mp, random, re, shutil, sys
from collections import Counter
from pathlib import Path

import numpy as np
import verovio

from synthetic_benchmark import split_scores, unseen_scores

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "train"))
import build_seq_dataset as bsd  # noqa: E402
from omr.pieces import PieceIndex, pdmx_license_conflicts, pdmx_pieces  # noqa: E402
from seq.tuplet_display import ScoreTuplets, TupletDrawing  # noqa: E402

LAYOUT = json.loads((Path(__file__).resolve().parent / "meter_render_layout.json").read_text())
# Works in dev sets (Spec 5's page names), as (composer word, title pattern). Polish dev's pieces are not known by title.
DEV_WORKS = [("mendelssohn", r"without words|ohne worte|songs without|lieder"), ("czerny", r"821"),
             ("heller", r"\b4[567]\b|etude|etüde"), ("gurlitt", r"101|album"), ("macdowell", r"woodland"),
             ("mussorgsky", r"night"), ("musorgsky", r"night")]
SEEDS = 8
NOT_SQUEEZED = 1.03     # stretched only where the dev width is this much wider than the natural one
WIDTH_TRIES = 3
SCORE_TIMEOUT_S = 900


def held_out_scores() -> list[tuple[int, str]]:
    """(index in render_scores.txt, path) of every score drawn, and the counts of those left out, printed."""
    listed = (bsd.DATA / "render_scores.txt").read_text().split()
    index_of = {s: i for i, s in enumerate(listed)}
    unseen = unseen_scores(bsd.DATA / "render_scores.txt")
    dev, test = set(map(str, split_scores(unseen, 100, "dev"))), set(map(str, split_scores(unseen, 100, "test")))
    pieces_of = pdmx_pieces(bsd.DATA / "raw" / "pdmx")
    pieces = lambda s: pieces_of.get(Path(s).name, [])
    taken = PieceIndex([p for s in sorted(dev | test) for p in pieces(s)])
    conflicts = pdmx_license_conflicts(bsd.DATA / "raw" / "pdmx")
    titles = pdmx_titles()
    left_out, kept = Counter(), []
    for s in map(str, unseen):
        text = " ".join(titles.get(Path(s).name, ("", ""))).lower()
        why = ("synthetic benchmark dev" if s in dev else "synthetic benchmark test" if s in test
               else "license conflict" if Path(s).name in conflicts
               else "shares a piece with those" if any(taken.contains(p) for p in pieces(s))
               else "a dev set's work by title" if any(c in text and re.search(t, text) for c, t in DEV_WORKS) else None)
        if why:
            left_out[why] += 1
        else:
            kept.append((index_of[s], s))
    print(f"{len(unseen)} unseen held-out scores; left out {dict(left_out)}; {len(kept)} kept", flush=True)
    return kept


def pdmx_titles() -> dict[str, tuple[str, str]]:
    csv.field_size_limit(1 << 30)
    with (bsd.DATA / "raw/pdmx/PDMX.csv").open() as f:
        return {Path(r["mxl"]).name: (r.get("title") or "", r.get("composer_name") or r.get("artist_name") or "")
                for r in csv.DictReader(f)}


def cut_like_dev(part, rng: random.Random) -> None:
    """System breaks with bar counts drawn from dev's systems."""
    measures = part.findall("measure")
    for m in measures:
        for p in m.findall("print"):
            m.remove(p)
    k = 0
    while k < len(measures):
        if k:
            measures[k].insert(0, bsd.ET.Element("print", {"new-system": "yes"}))
        k += rng.choice(LAYOUT["dev_bars"])


def systems_of(index: int, source: str):
    part = bsd.piano_part(bsd.load_musicxml(Path(source)))
    if part is None:
        return None
    bsd.without_octave_clefs(part)
    bsd.tag_slashed_graces(part)
    cut_like_dev(part, random.Random(f"{index}-cut"))
    return [s for page in bsd.split_part_to_systems(part) for s in page.systems]


def ink_width(image: np.ndarray, interline: float) -> float:
    cols = np.nonzero((image < 128).sum(axis=0) > 2 * interline)[0]
    return float((cols[-1] - cols[0]) / interline) if len(cols) else 0.0


def drawn(tk, in_order, i, part, seed: str, look, stretch: float | None):
    """SystemDrawing.sample at its natural width (stretch None) or justified by stretch; the same draws for a seed."""
    style = bsd.Style(justified=0.0 if stretch is None else 1.0, justified_stretch=(stretch or 1, stretch or 1),
                      last_line_justified=0.0)
    return bsd.SystemDrawing(tk, in_order, i, style, look, False, False).sample(part, random.Random(seed))


def like_dev(tk, in_order, i, part, seed, look, target):
    """The system drawn, justified towards target interlines wide; (Sample or None, widths)."""
    naturals = {}
    for k in range(SEEDS):
        d = drawn(tk, in_order, i, part, f"{seed}-{k}", look, None)
        if d is not None:
            naturals[k] = (ink_width(d.drawn.image, d.drawn.staves.interline), d)
    if not naturals:
        return None, {}
    fitting = [k for k in naturals if naturals[k][0] <= target]
    k = max(fitting, key=lambda k: naturals[k][0]) if fitting else min(naturals, key=lambda k: naturals[k][0])
    seed = f"{seed}-{k}"
    widths = {"target": round(target, 1), "natural": round(naturals[k][0], 1), "seed": k}
    best = naturals[k][1]
    if target > widths["natural"] * NOT_SQUEEZED:
        stretch = target / widths["natural"]
        for _ in range(WIDTH_TRIES):
            d = drawn(tk, in_order, i, part, seed, look, stretch)
            if d is None:
                break
            best, got = d, ink_width(d.drawn.image, d.drawn.staves.interline)
            if abs(got - target) < 0.03 * target:
                break
            stretch *= target / got
    widths["drawn"] = round(float(ink_width(best.drawn.image, best.drawn.staves.interline)), 1)
    return best, widths


def draw_score(job) -> tuple[int, list]:
    index, source, out = job
    target_dir = out / f"{index:06d}"
    if target_dir.exists():
        return index, json.loads((target_dir / "meta.json").read_text())
    partial = target_dir.with_name(target_dir.name + ".partial")
    shutil.rmtree(partial, ignore_errors=True); partial.mkdir(parents=True)
    rng = random.Random(f"{index}-draw")
    meta = []
    try:
        systems = systems_of(index, source)
    except Exception as e:  # noqa: BLE001  counted
        systems = None; meta.append({"error": f"cut: {type(e).__name__}"})
    if systems:
        tuplets = ScoreTuplets.drawn(TupletDrawing("often", False), rng)
        tk = verovio.toolkit(); tk.setOptions({"xmlIdSeed": index})
        for i, system in enumerate(systems):
            target = rng.choice(LAYOUT["dev_widths"])
            for suffix, all_hidden in [("", False)] + ([("h", True)] if bsd.has_tuplets(system.part) else []):
                name = f"{i}{suffix}"
                try:
                    part = copy.deepcopy(system.part)
                    r = random.Random(f"{index}-{name}")
                    bsd.draw_some_meters_as_symbols(part, r)
                    bsd.draw_tuplet_numbers(part, all_hidden, tuplets, r)
                    sample, widths = like_dev(tk, systems, i, part, f"{index}-{name}-engrave", tuplets.look, target)
                except Exception as e:  # noqa: BLE001  counted, as the builder skips such systems
                    meta.append({"name": name, "dropped": f"raised {type(e).__name__}"}); continue
                if sample is None:
                    meta.append({"name": name, "dropped": "not drawn as labelled (builder's checks or > 1000 tokens)"})
                    continue
                bsd.write_sample(partial / name, sample.drawn.image, sample.drawn.staves, None, sample.lmx)
                meta.append({"name": name, "system": i, "all_hidden": all_hidden, "hiding": tuplets.hiding,
                             "interline": round(sample.drawn.staves.interline, 2), **widths,
                             "shape": list(sample.drawn.image.shape)})
    (partial / "meta.json").write_text(json.dumps(meta))
    partial.rename(target_dir)
    return index, meta


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("out", type=Path); ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    counts = Counter()
    with mp.get_context("spawn").Pool(a.workers) as pool:
        pending = [pool.apply_async(draw_score, ((i, s, a.out),)) for i, s in held_out_scores()]
        for done, result in enumerate(pending, 1):
            try:
                _, meta = result.get(timeout=SCORE_TIMEOUT_S)
            except mp.TimeoutError:
                counts["scores hung (left out, LOUD)"] += 1; continue
            for m in meta:
                counts["drawn" if "shape" in m else m.get("dropped") or m.get("error")] += 1
                counts["drawn, all hidden copy"] += "shape" in m and m["all_hidden"]
            if done % 50 == 0:
                print(f"{done}/{len(pending)} scores {dict(counts)}", flush=True)
        pool.terminate()
    for partial in a.out.glob("*.partial"):
        shutil.rmtree(partial)
    print("done", dict(counts), flush=True)
    (a.out / "counts.json").write_text(json.dumps(counts, indent=1))


if __name__ == "__main__":
    main()
