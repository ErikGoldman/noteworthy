"""A black head's written length from what its stem's far end carries (2026-11-26): the detector's duration attribute is read at the head,
and beams and flags are drawn at the stem's other end, three interlines and more away; 32nds come out wrong 41% of the time, beamed 16ths
8%, plain quarters 4% (called eighths). Here: follow the stem in the stem mask from beside the head (right of it for a stem up, left for
down) to its tip; count the beam mask's separate runs along the stem's last BEAM_SPAN interlines (each beam one run), else the flag mask's
runs beside the tip (each flag one hook); none: a quarter. usage (checks it on true masks and stems): stem_count.py SEG_DEV_DIR [N]"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "segmentation"))
from seg_targets import CHANNELS  # noqa: E402

HEAD_HALF_WIDTH = 0.6  # interlines from a black head's centre to the side its stem rises from
BEAM_SPAN = 3.5  # interlines from the stem's tip within which its beams lie
BESIDE = 0.1  # interlines: the width of the bands beside a stem where its beams are counted, and their distance from it
BEYOND_TIP = 0.6  # a stem stops at its outer beam's edge: the beam lies past the tip
LENGTH_OF_COUNT = {0: "4", 1: "8", 2: "16", 3: "32", 4: "64"}


def stem_column(masks: np.ndarray, cx: float, cy: float, up: bool, L: float) -> tuple[int, int] | None:
    """(x, tip row) of the stem beside a head: the column within a quarter interline of the head's side with the longest run of stem
    pixels from the head's centre row going up (or down); None if there is no stem. The run goes on through notehead pixels: a chord's
    stem passes its other heads, which the mask gives to the heads, not the stem."""
    stem = masks[CHANNELS.index("stem")] | masks[CHANNELS.index("notehead")]
    side = cx + (HEAD_HALF_WIDTH if up else -HEAD_HALF_WIDTH) * L
    best = None
    for x in range(int(side - 0.3 * L), int(side + 0.3 * L) + 1):
        if not 0 <= x < stem.shape[1]:
            continue
        y = int(cy)
        step = -1 if up else 1
        while 0 <= y + step < stem.shape[0] and (stem[y + step, x] or abs(y + step - cy) < 0.6 * L):
            y += step
        length = abs(y - cy)
        if length > 1.5 * L and (best is None or length > best[2]):
            best = (x, y, length)
    return None if best is None else (best[0], best[1])


def runs(column: np.ndarray, min_gap: int) -> int:
    """Separate runs of True in a 1-D array, gaps shorter than min_gap closed."""
    count, last = 0, None
    for i in np.nonzero(column)[0]:
        if last is None or i - last > min_gap:
            count += 1
        last = i
    return count


def beside_stem(beam: np.ndarray, x: int, L: float) -> list[np.ndarray]:
    """The beam mask just left and just right of a stem (rows as given; each band BESIDE interlines wide, its columns joined, which heals
    a pixel's hole in a line): where a beam's lines leave the stem. The stem's own column is left out: at a group's end the mask can
    fill it between two lines, merging them."""
    w = max(1, round(BESIDE * L))
    left = beam[:, max(x - 2 * w, 0):max(x - w, 0)]
    right = beam[:, min(x + 1 + w, beam.shape[1]):min(x + 1 + 2 * w, beam.shape[1])]
    return [band.any(1) if band.shape[1] else np.zeros(beam.shape[0], bool) for band in (left, right)]


def stem_count(masks: np.ndarray, cx: float, cy: float, up: bool, L: float) -> int | None:
    """How many beams cross the stem near its tip, else how many flags hang from it; None where no stem is found."""
    beam, flag = (masks[CHANNELS.index(c)] for c in ("beam", "flag"))
    found = stem_column(masks, cx, cy, up, L)
    if found is None:
        return None
    x, tip = found
    lo, hi = (int(tip - BEYOND_TIP * L), int(tip + BEAM_SPAN * L)) if up else (int(tip - BEAM_SPAN * L), int(tip + BEYOND_TIP * L))
    lo, hi = max(lo, 0), min(hi, beam.shape[0])
    gap = max(1, int(0.12 * L))
    beams = max(runs(band, gap) for band in beside_stem(beam[lo:hi], x, L))
    if beams:
        return beams
    side = slice(x, int(x + 1.5 * L))  # a flag hangs right of its stem, up or down
    return runs(flag[lo:hi, side].any(1), max(1, int(0.25 * L)))


def main():
    root = Path(sys.argv[1]); limit = int(sys.argv[2]) if len(sys.argv) > 2 else 300
    c = Counter()
    for row in list(map(json.loads, open(root / "index.jsonl")))[:limit]:
        packed = np.load(root / f"{row['stem']}.npz")
        masks = np.unpackbits(packed["masks"], axis=-1)[..., :int(packed["width"])].astype(bool)
        for t in row["instances"]:
            if t["kind"] != "notehead" or t["glyph"] != "E0A4" or t.get("stem") not in ("up", "down") or t.get("grace") or t.get("dur") not in LENGTH_OF_COUNT.values():
                continue
            n = stem_count(masks, t["cx"], t["cy"], t["stem"] == "up", row["interline"])
            said = LENGTH_OF_COUNT.get(n) if n is not None else None
            c[(t["dur"], "right" if said == t["dur"] else f"said {said}")] += 1
    for dur in ("4", "8", "16", "32"):
        total = sum(v for k, v in c.items() if k[0] == dur)
        if total:
            print(f"  {dur:>3}: right {100 * c[(dur, 'right')] / total:5.1f}% of {total}; wrong: " +
                  ", ".join(f"{k[1]} {v}" for k, v in sorted(c.items()) if k[0] == dur and k[1] != "right"))


if __name__ == "__main__":
    main()
