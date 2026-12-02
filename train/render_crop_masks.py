"""Training pages for the learned system-crop model (crop_net.py, train_crop.py): each Verovio page of data/synth (its SVG, every system a
`class="system"` group) rendered whole and once per system alone, at INTERLINE px per interline. Writes one
compressed npz per page: `page` (grey, uint8), `owner` (per pixel: 0 paper, k = system k's ink (1-based),
OVERLAP where two systems' ink meet, OTHER for ink in no system, such as the page header), `bands` (each
system's top and bottom staff line rows).

Deterministic: a page's npz depends only on its SVG. Pages already written are kept, so a rerun finishes the rest.

usage: render_crop_masks.py SVG_DIR OUT_DIR FIRST COUNT [--jobs N]
"""
from __future__ import annotations

import argparse
import gzip
import json
import multiprocessing as mp
import re
from pathlib import Path

import cairosvg
import cv2
import numpy as np

INTERLINE = 8.0       # px per interline in the stored pages
INK = 200             # grey below which a rendered pixel is ink (thin strokes are pale once scaled down)
STAFF_LINE_COVER = 0.4  # a row is a staff line when the system's ink covers this share of its width
OVERLAP, OTHER = 254, 255
SYSTEM_TAG = re.compile(r'<g id="[^"]*" class="system">')


def rendered(svg: str, scale: float) -> np.ndarray:
    png = cairosvg.svg2png(bytestring=svg.encode(), scale=scale, background_color="white")
    return cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_GRAYSCALE)


def with_only(svg: str, keep: int | None) -> str:
    """The SVG with every system but `keep` hidden (None: all hidden), and the page header and footer too."""
    count = [-1]

    def hide(match: re.Match) -> str:
        count[0] += 1
        tag = match.group(0)
        return tag if count[0] == keep else tag[:-1] + ' style="display:none">'
    hidden = SYSTEM_TAG.sub(hide, svg)
    return re.sub(r'(<g [^>]*class="pg(?:Head|Foot)\d?")', r'\1 style="display:none"', hidden)


def staff_band(ink: np.ndarray) -> tuple[int, int] | None:
    columns = np.nonzero(ink.any(axis=0))[0]
    if len(columns) == 0:
        return None
    rows = np.nonzero(ink.sum(axis=1) >= STAFF_LINE_COVER * (columns[-1] - columns[0] + 1))[0]
    return (int(rows[0]), int(rows[-1])) if len(rows) else None


def page_sample(job: tuple[Path, Path]) -> str:
    svg_path, out = job
    if out.exists():
        return "kept"
    try:
        meta = json.loads(svg_path.with_name(svg_path.name.replace(".svg.gz", ".json")).read_text())
        svg = gzip.open(svg_path).read().decode()
        scale = INTERLINE / meta["interline_px"]
        page = rendered(svg, scale)
        systems = len(SYSTEM_TAG.findall(svg))
        owner = np.zeros(page.shape, np.uint8)
        bands = []
        for k in range(systems):
            ink = rendered(with_only(svg, k), scale) < INK
            band = staff_band(ink)
            if band is None:
                return "no staff"
            bands.append(band)
            owner[ink & (owner > 0)] = OVERLAP
            owner[ink & (owner == 0)] = k + 1
        owner[(page < INK) & (owner == 0)] = OTHER
        np.savez_compressed(out, page=page, owner=owner, bands=np.array(bands, np.int16))
        return "ok"
    except Exception as e:  # noqa: BLE001  a page that cannot be rendered is left out, and counted
        return f"failed: {type(e).__name__}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("svgs", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("first", type=int)
    ap.add_argument("count", type=int)
    ap.add_argument("--jobs", type=int, default=8)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    svgs = sorted(args.svgs.glob("*.svg.gz"))[args.first:args.first + args.count]
    jobs = [(p, args.out / (p.name.replace(".svg.gz", ".npz"))) for p in svgs]
    outcomes = {}
    with mp.Pool(args.jobs) as pool:
        for outcome in pool.imap_unordered(page_sample, jobs, chunksize=4):
            outcomes[outcome] = outcomes.get(outcome, 0) + 1
    print(outcomes)


if __name__ == "__main__":
    main()
