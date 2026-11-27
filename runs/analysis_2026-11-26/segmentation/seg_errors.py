"""What the detector misses and what it invents (2026-11-26), on the dev crops at a threshold (default train_seg.THRESHOLD):
  misses     by glyph class; small (under 60% of the crop's median notehead area: grace and cue notes); in a chord cluster (another head within
             one interline); off the staff (more than 2.5 interlines from the nearest staff centre: ledger lines);
  inventions duplicates (within one interline of a matched head), else by the mask channel most of the true ink under them belongs to.
Writes up to 40 example crops of each with the error circled to OUT_DIR. usage: seg_errors.py MODEL.pt DEV_DIR OUT_DIR [--threshold T] [--attributes]"""
from __future__ import annotations

import math
import sys
from collections import Counter
from pathlib import Path

import cv2
import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from seg_targets import CHANNELS  # noqa: E402
from train_seg import KEYPOINTS, THRESHOLD, UNet, Systems, keypoint_class, padded, peaks  # noqa: E402


def main():
    threshold = float(sys.argv[sys.argv.index("--threshold") + 1]) if "--threshold" in sys.argv else THRESHOLD
    out = Path(sys.argv[3]); out.mkdir(parents=True, exist_ok=True)
    device = torch.device("cuda")
    global KEYPOINTS
    if "--attributes" in sys.argv:  # train_seg_attr's detector; only noteheads and rests are looked at
        from train_seg_attr import KEYPOINTS as ALL_KEYPOINTS, AttributeSystems, load_detector
        KEYPOINTS = ALL_KEYPOINTS
        model, dev = load_detector(sys.argv[1], device), AttributeSystems(Path(sys.argv[2]), train=False)
    else:
        model = UNet().to(device); model.load_state_dict(torch.load(sys.argv[1])); model.eval()
        dev = Systems(Path(sys.argv[2]), train=False)
    misses, inventions = Counter(), Counter()
    shown = Counter()
    with torch.no_grad():
        for k in range(len(dev)):
            row = dev.rows[k]
            image, masks = dev.full(k)[:2]
            x, (H, W) = padded(torch.from_numpy(1 - image.astype(np.float32) / 255)[None, None].to(device))
            with torch.autocast("cuda", dtype=torch.bfloat16):
                h = model(x)[1]
            found = peaks(torch.sigmoid(h[0, :, :H, :W].float()).cpu(), threshold, row["interline"])
            truth = [t for t in row["instances"] if t["kind"] in ("notehead", "rest") and t["area"] >= 4]
            found = [f for f in found if "head" in KEYPOINTS[f[2]] or "rest" in KEYPOINTS[f[2]]]
            pairs = sorted(((math.hypot(f[0] - t["cx"], f[1] - t["cy"]), j, i) for i, t in enumerate(truth) for j, f in enumerate(found)))
            used_f, used_t = {}, set()
            for d, j, i in pairs:
                if d <= 0.5 * row["interline"] and j not in used_f and i not in used_t:
                    used_f[j] = i; used_t.add(i)
            heads = [t["area"] for t in truth if t["kind"] == "notehead"]
            median_area = float(np.median(heads)) if heads else 1.0
            for i, t in enumerate(truth):
                if i in used_t:
                    continue
                near = sum(1 for o in truth if o is not t and math.hypot(o["cx"] - t["cx"], o["cy"] - t["cy"]) < row["interline"])
                off = min(abs(t["cy"] - c) for c in row["staves"]) > 2.5 * row["interline"]
                key = (KEYPOINTS[keypoint_class(t)], "small" if t["kind"] == "notehead" and t["area"] < 0.6 * median_area else "full size",
                       "in a cluster" if near else "alone", "off the staff" if off else "on the staff")
                misses[key] += 1
                if shown["miss"] < 40:
                    shown["miss"] += 1; save(out / f"miss_{shown['miss']:02d}.png", image, t["cx"], t["cy"], row["interline"], " ".join(key))
            for j, f in enumerate(found):
                if j in used_f:
                    continue
                dup = any(math.hypot(f[0] - truth[i]["cx"], f[1] - truth[i]["cy"]) < row["interline"] for i in used_f.values())
                if dup:
                    key = ("duplicate of a found symbol", KEYPOINTS[f[2]])
                else:
                    r = max(1, int(0.3 * row["interline"]))
                    y0, x0 = max(int(f[1]) - r, 0), max(int(f[0]) - r, 0)
                    ink = masks[:, y0:int(f[1]) + r + 1, x0:int(f[0]) + r + 1].reshape(len(CHANNELS), -1).sum(1)
                    key = ("on " + (CHANNELS[int(ink.argmax())] if ink.max() else "blank page"), KEYPOINTS[f[2]])
                inventions[key] += 1
                if shown["inv"] < 40:
                    shown["inv"] += 1; save(out / f"invented_{shown['inv']:02d}.png", image, f[0], f[1], row["interline"], f"{key} p={f[3]:.2f}")
    print(f"threshold {threshold}: {sum(misses.values())} missed, {sum(inventions.values())} invented")
    print("missed:"); [print(f"  {v:5}  {k}") for k, v in misses.most_common(15)]
    print("invented:"); [print(f"  {v:5}  {k}") for k, v in inventions.most_common(15)]


def save(path, image, cx, cy, interline, text):
    """A window of the crop around (cx, cy), the place circled and the reason written above."""
    r = int(6 * interline)
    y0, x0 = max(int(cy) - r, 0), max(int(cx) - r, 0)
    window = cv2.cvtColor(image[y0:int(cy) + r, x0:int(cx) + r], cv2.COLOR_GRAY2BGR)
    cv2.circle(window, (int(cx) - x0, int(cy) - y0), int(interline), (0, 0, 255), 2)
    window = cv2.copyMakeBorder(window, 22, 0, 0, 0, cv2.BORDER_CONSTANT, value=(255, 255, 255))
    cv2.putText(window, text[:70], (2, 15), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 0), 1)
    cv2.imwrite(str(path), window)


if __name__ == "__main__":
    main()
