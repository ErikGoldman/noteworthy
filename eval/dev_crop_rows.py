"""Each dev system's crop rows under one cropping, for crop_edges.py: every page of Polish dev and Spec 5 that
crop_edges.READS holds, its systems as the stored readings' layouts give them.

usage: dev_crop_rows.py learned|emptiest OUT.json [--crop-model CHECKPOINT] [--no-give-back] [--device cuda|cpu]
Writes OUT.json {"<set>/<page>/<system index>": [top, bottom]} and prints the time per page of each set.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import torch

import seq_pages as s
from crop_edges import READS


def dev_pages():
    """(set, page name, page images, systems) for every dev page crop_edges scores."""
    for set_, read in READS.items():
        for lmx_path in sorted(read.glob("*.lmx.json")):
            name = lmx_path.name[:-len(".lmx.json")]
            layout, pages = s.layout_of(None, [], read / "work" / name)
            yield set_, name, pages, s.piano_systems(layout, s.page_scales(layout))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("crop", choices=["learned", "emptiest"])
    ap.add_argument("out", type=Path)
    ap.add_argument("--crop-model", type=Path, default=s.CROP_MODEL)
    s.add_give_back_argument(ap)
    ap.add_argument("--device", default="cuda")
    args = ap.parse_args()
    cropping = s.cropping_from_arguments(args, torch.device(args.device))
    rows, seconds, pages_read = {}, {}, {}
    for set_, name, pages, systems in dev_pages():
        started = time.time()
        page_rows = cropping.page_rows(pages, systems)
        seconds[set_] = seconds.get(set_, 0.0) + time.time() - started
        pages_read[set_] = pages_read.get(set_, 0) + 1
        rows.update({f"{set_}/{name}/{k}": [int(top), int(bottom)] for k, (top, bottom) in enumerate(page_rows)})
    args.out.write_text(json.dumps(rows))
    for set_ in pages_read:
        print(f"{set_}: {pages_read[set_]} pages, {seconds[set_] / pages_read[set_]:.2f} s per page", flush=True)


if __name__ == "__main__":
    main()
