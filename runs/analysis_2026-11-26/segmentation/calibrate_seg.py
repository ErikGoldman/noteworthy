"""How honest the detector's keypoint heights are, and how far down a threshold may go (2026-11-26). On the dev crops: every peak above
FLOOR, matched to the true noteheads and rests as train_seg.evaluate matches them (greedy, nearest first, within half an interline); then
  recall and precision as the threshold falls (how many misses become low-confidence candidates, at what cost in spurious ones);
  calibration: per band of peak height, the share of peaks that are a real symbol;
  a monotone map from height to that share (pool-adjacent-violators), written to OUT.json for the assembler to use as P(exists).
usage: calibrate_seg.py MODEL.pt DEV_DIR OUT.json [--attributes]"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from train_seg import UNet, Systems, padded, peaks  # noqa: E402

FLOOR = 0.02
THRESHOLDS = (0.02, 0.05, 0.1, 0.2, 0.3, 0.5, 0.7)
BANDS = (0.02, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 1.0)


def matched_heights(model, dev: Systems, device):
    """(height, is a real symbol) for every peak, and how many true symbols no peak matched."""
    rows, unmatched = [], 0
    with torch.no_grad():
        for k in range(len(dev)):
            row = dev.rows[k]
            image = dev.full(k)[0]
            x, (H, W) = padded(torch.from_numpy(1 - image.astype(np.float32) / 255)[None, None].to(device))
            with torch.autocast("cuda", dtype=torch.bfloat16):
                h = model(x)[1]
            found = peaks(torch.sigmoid(h[0, :, :H, :W].float()).cpu(), FLOOR, row["interline"])
            truth = row.get("targets", row["instances"])
            pairs = sorted(((math.hypot(px - t["cx"], py - t["cy"]), j, i) for i, t in enumerate(truth)
                            for j, (px, py, *_r) in enumerate(found)), key=lambda p: p[0])
            used_p, used_t = set(), set()
            for d, j, i in pairs:
                if d > 0.5 * row["interline"] or j in used_p or i in used_t:
                    continue
                used_p.add(j); used_t.add(i)
            unmatched += len(truth) - len(used_t)
            rows += [(f[3], j in used_p) for j, f in enumerate(found)]
    return rows, unmatched


def isotonic(xs, ys):
    """Pool-adjacent-violators: the non-decreasing fit of ys over sorted xs, as (x, fitted) breakpoints."""
    order = np.argsort(xs)
    blocks = []  # [sum, count, x_max]
    for x, y in zip(np.asarray(xs)[order], np.asarray(ys, float)[order]):
        blocks.append([y, 1, x])
        while len(blocks) > 1 and blocks[-2][0] / blocks[-2][1] > blocks[-1][0] / blocks[-1][1]:
            s, n, xm = blocks.pop(); blocks[-1][0] += s; blocks[-1][1] += n; blocks[-1][2] = xm
    return [(float(xm), float(s / n)) for s, n, xm in blocks]


def main():
    device = torch.device("cuda")
    if "--attributes" in sys.argv:  # train_seg_attr's model: heads, rests, clefs and key accidentals
        from train_seg_attr import AttributeSystems, load_detector
        model, dev = load_detector(sys.argv[1], device), AttributeSystems(Path(sys.argv[2]), train=False)
        from train_seg_attr import keypoint_targets
        for row in dev.rows:  # matched against every keypoint: heads, rests, clefs, key accidentals, arc ends
            row["targets"] = [{"cx": x, "cy": y} for x, y, _, _ in keypoint_targets(row)]
    else:
        model, dev = UNet().to(device), Systems(Path(sys.argv[2]), train=False)
    if "--attributes" not in sys.argv:
        model.load_state_dict(torch.load(sys.argv[1])); model.eval()
    rows, unmatched = matched_heights(model, dev, device)
    heights = np.array([h for h, _ in rows]); real = np.array([r for _, r in rows])
    total_true = int(real.sum()) + unmatched
    print(f"{len(rows)} peaks above {FLOOR}; {total_true} true symbols, {unmatched} with no peak at all")
    print("threshold  recall   precision  spurious per 100 true")
    for t in THRESHOLDS:
        keep = heights >= t
        tp = int((keep & real).sum()); fp = int((keep & ~real).sum())
        print(f"  {t:5.2f}   {100 * tp / total_true:6.2f}%  {100 * tp / max(tp + fp, 1):6.2f}%   {100 * fp / total_true:6.2f}")
    print("calibration: peak height band -> share that is a real symbol (peaks)")
    for lo, hi in zip(BANDS, BANDS[1:]):
        inside = (heights >= lo) & (heights < hi) if hi < 1 else (heights >= lo)
        if inside.any():
            print(f"  {lo:.2f}-{hi:.2f}: {100 * real[inside].mean():6.1f}%  ({int(inside.sum())})")
    fit = isotonic(heights, real)
    Path(sys.argv[3]).write_text(json.dumps({"floor": FLOOR, "breakpoints": fit}))
    print(f"isotonic map: {len(fit)} breakpoints, written to {sys.argv[3]}")


if __name__ == "__main__":
    main()
