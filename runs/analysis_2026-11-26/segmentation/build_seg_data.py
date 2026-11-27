"""Training data for the symbol detector (2026-11-26): OLiMPiC systems drawn as the reader's crops are (build_seq_dataset.drawn_system, the
same random draw per system as the assembly test bed's renders, seed = the system's place in NAMES), with seg_targets' channel masks and
notehead and rest instances. Per system, OUT/<n>.png (the crop), OUT/<n>.npz (masks, packed bits, CHANNELS order) and a line of OUT/index.jsonl
(name, size, staves, instances with what each draws besides its head: seg_targets.attributes, and the ties and slurs: seg_targets.arcs). usage: build_seg_data.py NAMES OUT [--workers N]"""
from __future__ import annotations

import dataclasses
import json
import multiprocessing as mp
import random
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE = ROOT / "data/raw/olimpic/olimpic-1.0-synthetic"


def work(job):
    k, name, out = job
    sys.path[:0] = [str(ROOT / "train"), str(HERE)]
    import verovio
    from build_seq_dataset import drawn_system
    import seg_targets as T
    global TK
    if "TK" not in globals():
        TK = verovio.toolkit()
    text = (SOURCE / f"{name}.musicxml").read_text()
    try:
        drawn = drawn_system(TK, text, random.Random(k), label_part=ET.fromstring(text.encode()).find("part"))
    except Exception as e:
        return {"name": name, "failed": repr(e)[:200]}
    if drawn is None or drawn.staves is None:
        return {"name": name, "failed": "not drawn on one page in staves of five lines"}
    stem = name.replace("/", "_")
    masks = T.channel_masks(drawn.svg, drawn.origin, drawn.image.shape)
    found = T.instances(drawn.svg, drawn.origin, drawn.image.shape)
    drawn_as = T.attributes(TK.getMEI())
    cv2.imwrite(str(Path(out) / f"{stem}.png"), drawn.image)
    np.savez_compressed(Path(out) / f"{stem}.npz", masks=np.packbits(masks, axis=-1), width=drawn.image.shape[1])
    return {"name": name, "stem": stem, "size": list(drawn.image.shape), "staves": list(drawn.staves.centres), "interline": drawn.staves.interline,
            "instances": [{**dataclasses.asdict(i), **drawn_as.get(i.id, {"unmatched": True})} for i in found],
            "arcs": T.arcs(drawn.svg, TK.getMEI(), drawn.origin)}


def main():
    names = Path(sys.argv[1]).read_text().split()
    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=False)
    workers = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 24
    failed = 0
    with mp.get_context("spawn").Pool(workers) as pool, open(out / "index.jsonl", "w") as index:
        for row in pool.imap(work, [(k, n, str(out)) for k, n in enumerate(names)], chunksize=8):
            index.write(json.dumps(row) + "\n")
            failed += "failed" in row
    print(f"{len(names) - failed} systems written, {failed} failed (reasons in index.jsonl)")


if __name__ == "__main__":
    main()
