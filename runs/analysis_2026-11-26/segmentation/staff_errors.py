"""Where the detector's staff attribute goes wrong (2026-11-26): for every true notehead and rest it finds (matched within half an interline),
its staff attribute against the true staff (the MEI's: cross-staff notes as written), by kind, by where the symbol sits (inside its own
staff's five lines, on ledger lines outside them, or between the two staves, nearer the other one), and against the plain rule "the
nearest staff". Then the rule read_pitch would use: the nearest staff unless the symbol is between the staves, where the attribute decides.
usage: staff_errors.py MODEL.pt DEV_DIR"""
from __future__ import annotations

import math
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from train_seg import padded, peaks  # noqa: E402
from train_seg_attr import ATTRIBUTES, THRESHOLD, AttributeSystems, load_detector, split  # noqa: E402

OVERRIDE = 0.95  # the attribute overrides the nearest staff only between the staves, naming the other staff with this confidence
STAFF_HALF_HEIGHT = 2.0  # interlines from the middle line to the top or bottom line


def where(t, staves, L) -> str:
    own = staves[t["staff"] - 1]
    other = staves[2 - t["staff"]] if len(staves) == 2 else None
    if abs(t["cy"] - own) <= STAFF_HALF_HEIGHT * L + 0.25 * L:
        return "inside its staff"
    if other is not None and min(own, other) < t["cy"] < max(own, other):
        return "between the staves, nearer the other" if abs(t["cy"] - other) < abs(t["cy"] - own) else "between the staves, nearer its own"
    return "on ledger lines outside"


def main():
    device = torch.device("cuda")
    model = load_detector(sys.argv[1], device)
    dev = AttributeSystems(Path(sys.argv[2]), train=False)
    c = Counter()
    with torch.no_grad():
        for k in range(len(dev)):
            row = dev.rows[k]; L = row["interline"]; staves = row["staves"]
            if len(staves) != 2:
                continue
            image = dev.full(k)[0]
            x, (H, W) = padded(torch.from_numpy(1 - image.astype(np.float32) / 255)[None, None].to(device))
            with torch.autocast("cuda", dtype=torch.bfloat16):
                _, h, a = model(x)
            staff_p = torch.softmax(split(a, model.attribute_spec)["staff"][0, :, :H, :W].float(), 0).cpu()
            found = peaks(torch.sigmoid(h[0, :, :H, :W].float()).cpu(), THRESHOLD, L)
            used = set()
            for t in row["instances"]:
                if t["kind"] not in ("notehead", "rest") or t.get("staff") not in (1, 2) or t["area"] < 4:
                    continue
                best = min(((math.hypot(f[0] - t["cx"], f[1] - t["cy"]), j) for j, f in enumerate(found) if j not in used), default=(99, None))
                if best[0] > 0.5 * L:
                    continue
                used.add(best[1]); f = found[best[1]]
                p = staff_p[:, int(round(f[1])), int(round(f[0]))]
                said = ATTRIBUTES["staff"][int(p.argmax())]
                nearest = 1 + int(np.argmin([abs(t["cy"] - s) for s in staves]))
                place = where(t, staves, L)
                between = place.startswith("between")
                combined = said if between else nearest
                key = (t["kind"], place)
                c[key + ("total",)] += 1
                c[key + ("attribute right",)] += said == t["staff"]
                c[key + ("nearest right",)] += nearest == t["staff"]
                c[key + ("combined right",)] += combined == t["staff"]
                c[key + ("attribute unsure (p < 0.9)",)] += float(p.max()) < 0.9
                overridden = said if between and said != nearest and float(p.max()) >= OVERRIDE else nearest
                c[key + ("override right",)] += overridden == t["staff"]
    print(f"{'kind':9} {'where':40} {'symbols':>8} {'attribute':>10} {'nearest':>8} {'combined':>9} {'unsure':>7}")
    for kind, place in sorted({k[:2] for k in c}):
        n = c[(kind, place, "total")]
        pct = lambda what: f"{100 * c[(kind, place, what)] / n:7.1f}%"
        print(f"{kind:9} {place:40} {n:8} {pct('attribute right'):>10} {pct('nearest right'):>8} {pct('combined right'):>9} {pct('attribute unsure (p < 0.9)'):>7}")
    total = sum(v for k, v in c.items() if k[2] == "total")
    for what in ("attribute right", "nearest right", "combined right", "override right"):
        print(f"all: {what} {100 * sum(v for k, v in c.items() if k[2] == what) / total:.2f}%")


if __name__ == "__main__":
    main()
