"""The symbol detector, first version (2026-11-26): a small U-Net over a system crop at its own scale, with two kinds of output:
  masks      one logit per pixel per seg_targets.CHANNELS (multi-label: a stem crosses a notehead, an arc crosses notes);
  keypoints  one heatmap per KEYPOINT class, a Gaussian at each notehead's and rest's centre (sigma a quarter interline), so that a detection
             carries its glyph class (black, half or whole head; the rest's kind) as a probability.
Trained on random PATCH-square patches; evaluated on whole dev crops: keypoints as local maxima above a threshold, matched to the true
instances within half an interline; recall, precision, class accuracy, and x error as a share of the crop's width (the assembly test bed's
noise budget is about 0.1-0.2%). usage: train_seg.py TRAIN_DIR DEV_DIR OUT.pt [--steps N] [--eval-only]"""
from __future__ import annotations

import json
import math
import random
import sys
import time
from pathlib import Path

import cv2
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

sys.path.insert(0, str(Path(__file__).resolve().parent))
from seg_targets import CHANNELS  # noqa: E402

KEYPOINTS = ("black head", "half head", "whole head", "other head", "whole/half rest", "quarter rest", "eighth rest", "16th rest",
             "shorter rest", "other rest")
GLYPH_CLASS = {"E0A4": "black head", "E0A3": "half head", "E0A2": "whole head", "E4E3": "whole/half rest", "E4E4": "whole/half rest",
               "E4E5": "quarter rest", "E4E6": "eighth rest", "E4E7": "16th rest", "E4E8": "shorter rest", "E4E9": "shorter rest",
               "E4EA": "shorter rest"}
PATCH = 512
SIGMA_INTERLINES = 0.25
THRESHOLD = 0.3


def keypoint_class(instance: dict) -> int:
    name = GLYPH_CLASS.get(instance["glyph"], "other head" if instance["kind"] == "notehead" else "other rest")
    return KEYPOINTS.index(name)


class Systems(torch.utils.data.Dataset):
    """Crops with their masks and keypoint heatmaps; in training a random PATCH-square patch of each."""

    def __init__(self, root: Path, train: bool):
        self.root, self.train = root, train
        self.rows = [r for r in map(json.loads, open(root / "index.jsonl")) if "failed" not in r]

    def __len__(self):
        return len(self.rows)

    def full(self, k):
        row = self.rows[k]
        image = cv2.imread(str(self.root / f"{row['stem']}.png"), cv2.IMREAD_GRAYSCALE)
        packed = np.load(self.root / f"{row['stem']}.npz")
        masks = np.unpackbits(packed["masks"], axis=-1)[..., :int(packed["width"])]
        heat = np.zeros((len(KEYPOINTS),) + image.shape, np.float32)
        sigma = SIGMA_INTERLINES * row["interline"]
        r = int(3 * sigma) + 1
        for inst in row["instances"]:
            c, x, y = keypoint_class(inst), inst["cx"], inst["cy"]
            x0, x1, y0, y1 = max(int(x) - r, 0), min(int(x) + r + 1, image.shape[1]), max(int(y) - r, 0), min(int(y) + r + 1, image.shape[0])
            if x0 >= x1 or y0 >= y1:
                continue
            yy, xx = np.mgrid[y0:y1, x0:x1]
            heat[c, y0:y1, x0:x1] = np.maximum(heat[c, y0:y1, x0:x1], np.exp(-((xx - x) ** 2 + (yy - y) ** 2) / (2 * sigma ** 2)))
            cy, cx = min(max(int(round(y)), 0), image.shape[0] - 1), min(max(int(round(x)), 0), image.shape[1] - 1)
            heat[c, cy, cx] = 1.0  # the one positive pixel of the focal loss
        return image, masks, heat

    def __getitem__(self, k):
        image, masks, heat = self.full(k)
        if self.train:
            image, masks, heat = patch_of(image, masks, heat, random.Random())
        return torch.from_numpy(1 - image.astype(np.float32) / 255)[None], torch.from_numpy(masks.astype(np.float32)), torch.from_numpy(heat)


def patch_of(image, masks, heat, rng):
    """A random PATCH-square window, padded with white where the crop is smaller."""
    H, W = image.shape
    y = rng.randint(0, max(H - PATCH, 0)); x = rng.randint(0, max(W - PATCH, 0))
    def window(a, fill):
        out = np.full(a.shape[:-2] + (PATCH, PATCH), fill, a.dtype)
        part = a[..., y:y + PATCH, x:x + PATCH]
        out[..., :part.shape[-2], :part.shape[-1]] = part
        return out
    return window(image, 255), window(masks, 0), window(heat, 0)


def block(i, o):
    return nn.Sequential(nn.Conv2d(i, o, 3, padding=1), nn.BatchNorm2d(o), nn.ReLU(inplace=True),
                         nn.Conv2d(o, o, 3, padding=1), nn.BatchNorm2d(o), nn.ReLU(inplace=True))


class UNet(nn.Module):
    def __init__(self, widths=(32, 64, 128, 256, 384)):
        super().__init__()
        self.down = nn.ModuleList()
        prev = 1
        for w in widths:
            self.down.append(block(prev, w)); prev = w
        self.up = nn.ModuleList(); self.merge = nn.ModuleList()
        for w in reversed(widths[:-1]):
            self.up.append(nn.ConvTranspose2d(prev, w, 2, stride=2)); self.merge.append(block(2 * w, w)); prev = w
        self.masks = nn.Conv2d(prev, len(CHANNELS), 1)
        self.heat = nn.Conv2d(prev, len(KEYPOINTS), 1)
        self.heat.bias.data.fill_(-4.0)  # rare positives: start near zero

    def forward(self, x):
        skips = []
        for k, d in enumerate(self.down):
            x = d(x)
            if k < len(self.down) - 1:
                skips.append(x); x = F.max_pool2d(x, 2)
        for up, merge in zip(self.up, self.merge):
            x = up(x); s = skips.pop()
            x = merge(torch.cat([x[..., :s.shape[-2], :s.shape[-1]], s], 1))
        return self.masks(x), self.heat(x)


def focal(logits, target, alpha=2, beta=4):
    """CenterNet's penalty-reduced focal loss on Gaussian heatmaps, per positive."""
    p = torch.sigmoid(logits).clamp(1e-4, 1 - 1e-4)
    pos = target.eq(1).float()
    pos_loss = -((1 - p) ** alpha) * torch.log(p) * pos
    neg_loss = -((1 - target) ** beta) * (p ** alpha) * torch.log(1 - p) * (1 - pos)
    return (pos_loss.sum() + neg_loss.sum()) / pos.sum().clamp(min=1)


def padded(x, multiple=16):
    H, W = x.shape[-2:]
    return F.pad(x, (0, (-W) % multiple, 0, (-H) % multiple)), (H, W)


NMS_INTERLINES = 0.35  # one symbol's heat spreads wider than 3x3; a chord's heads are a whole interline apart or more


def peaks(heat: torch.Tensor, threshold=THRESHOLD, interline: float | None = None):
    """Local maxima above threshold over all classes at once (per pixel the likeliest class), each the highest within NMS_INTERLINES of
    the interline (3x3 without one); (x, y, class, p, class probabilities), x and y refined by the 3x3 heat-weighted centroid."""
    best, cls = heat.max(0)
    r = max(1, int(round(NMS_INTERLINES * interline))) if interline else 1
    is_peak = (best == F.max_pool2d(best[None, None], 2 * r + 1, 1, r)[0, 0]) & (best > threshold)
    out = []
    kept = []  # equal heights on neighbouring pixels (bfloat16 output) both pass the max-pool test: keep the higher, then the first
    for y, x in sorted(is_peak.nonzero().tolist(), key=lambda yx: -float(best[yx[0], yx[1]])):
        if any((y - ky) ** 2 + (x - kx) ** 2 <= r * r for ky, kx in kept):
            continue
        kept.append((y, x))
    for y, x in kept:
        y0, y1, x0, x1 = max(y - 1, 0), y + 2, max(x - 1, 0), x + 2
        w = best[y0:y1, x0:x1]
        yy, xx = torch.meshgrid(torch.arange(y0, y0 + w.shape[0]), torch.arange(x0, x0 + w.shape[1]), indexing="ij")
        out.append((float((w * xx).sum() / w.sum()), float((w * yy).sum() / w.sum()), int(cls[y, x]), float(best[y, x]), heat[:, y, x].tolist()))
    return out


def evaluate(model, dev: Systems, device, limit=None):
    """Keypoints against the true instances (greedy nearest match within half an interline), and mask IoU per channel."""
    model.eval()
    tp = fp = fn = right_class = 0
    x_err = []; inter = np.zeros(len(CHANNELS)); union = np.zeros(len(CHANNELS))
    per_kind = {"notehead": [0, 0], "rest": [0, 0]}
    with torch.no_grad():
        for k in range(min(len(dev), limit or len(dev))):
            row = dev.rows[k]
            image, masks, _ = dev.full(k)
            x, (H, W) = padded(torch.from_numpy(1 - image.astype(np.float32) / 255)[None, None].to(device))
            with torch.autocast("cuda", dtype=torch.bfloat16):
                m, h = model(x)
            m = torch.sigmoid(m[0, :, :H, :W].float()).cpu().numpy() > 0.5
            heat = torch.sigmoid(h[0, :, :H, :W].float()).cpu()
            inter += (m & masks.astype(bool)).reshape(len(CHANNELS), -1).sum(1); union += (m | masks.astype(bool)).reshape(len(CHANNELS), -1).sum(1)
            found = peaks(heat, interline=row["interline"])
            truth = row["instances"]
            used = set()
            for t in truth:
                d_best, j_best = None, None
                for j, (px, py, *_rest) in enumerate(found):
                    if j in used:
                        continue
                    d = math.hypot(px - t["cx"], py - t["cy"])
                    if d <= 0.5 * row["interline"] and (d_best is None or d < d_best):
                        d_best, j_best = d, j
                per_kind[t["kind"]][1] += 1
                if j_best is None:
                    fn += 1
                    continue
                used.add(j_best); tp += 1; per_kind[t["kind"]][0] += 1
                right_class += found[j_best][2] == keypoint_class(t)
                x_err.append(abs(found[j_best][0] - t["cx"]) / W)
            fp += len(found) - len(used)
    model.train()
    x_err = np.array(x_err) * 100
    return {"recall": tp / max(tp + fn, 1), "precision": tp / max(tp + fp, 1), "class right": right_class / max(tp, 1),
            "recall by kind": {k: v[0] / max(v[1], 1) for k, v in per_kind.items()},
            "x error % of width: median, 95th, 99th": [float(np.median(x_err)), float(np.percentile(x_err, 95)), float(np.percentile(x_err, 99))] if len(x_err) else None,
            "mask IoU": {c: round(float(i / max(u, 1)), 3) for c, i, u in zip(CHANNELS, inter, union)}}


def main():
    train_dir, dev_dir, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    steps = int(sys.argv[sys.argv.index("--steps") + 1]) if "--steps" in sys.argv else 20000
    device = torch.device("cuda")
    torch.manual_seed(0); random.seed(0)
    model = UNet().to(device)
    dev = Systems(dev_dir, train=False)
    if "--eval-only" in sys.argv:
        model.load_state_dict(torch.load(out))
        print(json.dumps(evaluate(model, dev, device), indent=1))
        return
    train = Systems(train_dir, train=True)
    loader = torch.utils.data.DataLoader(train, batch_size=12, shuffle=True, num_workers=12, drop_last=True, persistent_workers=True)
    opt = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=1e-3, total_steps=steps, pct_start=0.05)
    step, t0 = 0, time.time()
    while step < steps:
        for image, masks, heat in loader:
            image, masks, heat = image.to(device), masks.to(device), heat.to(device)
            with torch.autocast("cuda", dtype=torch.bfloat16):
                m, h = model(image)
            loss_masks = F.binary_cross_entropy_with_logits(m.float(), masks)
            loss_heat = focal(h.float(), heat)
            loss = 10 * loss_masks + loss_heat
            opt.zero_grad(); loss.backward(); opt.step(); sched.step(); step += 1
            if step % 500 == 0:
                print(f"step {step}: masks {loss_masks.item():.4f} keypoints {loss_heat.item():.3f}  {time.time() - t0:.0f}s", flush=True)
            if step % 5000 == 0 or step == steps:
                torch.save(model.state_dict(), out)
                print(f"step {step} dev (200 crops): {json.dumps(evaluate(model, dev, device, limit=200))}", flush=True)
            if step >= steps:
                break
    torch.save(model.state_dict(), out)
    print("final dev:", json.dumps(evaluate(model, dev, device), indent=1))


if __name__ == "__main__":
    main()
