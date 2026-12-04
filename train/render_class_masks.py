"""Which ink of a crop-training page (render_crop_masks.py) is one class of mark, such as Verovio's "pedal" (Ped.,
release stars and pedal brackets): the page rendered as render_crop_masks.py renders it, and again with that class
hidden; the ink that disappears is the class's. Used by class_moves.py (train_crop.py --move-class).

Writes one compressed npz per page that holds the class (`ink`: packed bits of the page's shape, `shape`); pages
without it get no file. Deterministic: a page's npz depends only on its SVG. Pages already written are kept.

usage: render_class_masks.py SVG_DIR OUT_DIR FIRST COUNT --class pedal [--jobs N]
"""
from __future__ import annotations

import argparse
import gzip
import json
import multiprocessing as mp
import re
from pathlib import Path

import numpy as np

from render_crop_masks import INK, INTERLINE, rendered


def with_class_hidden(svg: str, name: str) -> str:
    return re.sub(f'(<g [^>]*class="{name}")', r'\1 style="display:none"', svg)


def class_ink(svg: str, name: str, scale: float) -> np.ndarray:
    return (rendered(svg, scale) < INK) & ~(rendered(with_class_hidden(svg, name), scale) < INK)


def page_sample(job: tuple[Path, Path, str]) -> str:
    svg_path, out, name = job
    if out.exists():
        return "kept"
    svg = gzip.open(svg_path).read().decode()
    if f'class="{name}"' not in svg:
        return "no class"
    meta = json.loads(svg_path.with_name(svg_path.name.replace(".svg.gz", ".json")).read_text())
    ink = class_ink(svg, name, INTERLINE / meta["interline_px"])
    np.savez_compressed(out, ink=np.packbits(ink), shape=np.array(ink.shape))
    return "ok"


def load(path: Path) -> np.ndarray:
    z = np.load(path)
    shape = tuple(int(v) for v in z["shape"])
    return np.unpackbits(z["ink"], count=shape[0] * shape[1]).reshape(shape).astype(bool)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("svgs", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("first", type=int)
    ap.add_argument("count", type=int)
    ap.add_argument("--class", dest="name", required=True)
    ap.add_argument("--jobs", type=int, default=8)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    svgs = sorted(args.svgs.glob("*.svg.gz"))[args.first:args.first + args.count]
    jobs = [(p, args.out / p.name.replace(".svg.gz", ".npz"), args.name) for p in svgs]
    outcomes = {}
    with mp.Pool(args.jobs) as pool:
        for outcome in pool.imap_unordered(page_sample, jobs, chunksize=8):
            outcomes[outcome] = outcomes.get(outcome, 0) + 1
    print(outcomes)


if __name__ == "__main__":
    main()
