"""Trains crop_net.CropNet on render_crop_masks.py pages: for a random system of a random page, the window around it
(scan-like degradation from the reader's own training, seq.data.degrade), and which of its ink is the system's.
Loss: binary cross-entropy on ink pixels, paper weighted PAPER_WEIGHT. Validation on the last --val-pages pages:
ink pixels right, and systems whose own ink's top and bottom rows the model gets within one interline.

usage: train_crop.py PAGES_DIR OUT_DIR --steps N [--batch B] [--workers W] [--seed S] [--squeeze P [--stretch IL]]
                     [--furniture P] [--move-class MASKS_DIR WEIGHT ...] [--move-chance P] [--move-corner P]
                     [--init CHECKPOINT]
  --seed S       the network's initial weights and the training stream (default 0)
  --squeeze P    each training system's gaps to its neighbours squeezed with probability P (gap_squeeze.py); 0 as
                 the adopted model was trained. Validation is never squeezed.
  --stretch IL   with each squeeze, up to IL interlines of paper inserted in the gap's other part (default 0)
  --furniture P  footers, page numbers, headers and margin lines, labelled nobody's, drawn on a share P of training
                 pages (page_furniture.py); 0 as the adopted model was trained
  --move-class   one class's ink (render_class_masks.py masks in MASKS_DIR: fingering, Ped., ...) moved near the other
                 system and away from its own (class_moves.py) with probability --move-chance (default 0.8), a share
                 --move-corner of the moves into the dev fingering's corner (default 0); the systems of pages
                 holding that class drawn WEIGHT times as often. Repeat it for each class.
  --init         start from these weights (a fine-tune) instead of random ones
scripts/train_crop.sh runs it as the adopted model was trained (README there). Writes OUT_DIR/best.pt (best validation
edges_within_1il), last.pt and log.jsonl.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader, IterableDataset, get_worker_info

from class_moves import ClassMove
from crop_net import INTERLINE, CropNet, band_channel, model_input, window_rows
from gap_squeeze import GapSqueeze
from page_furniture import Furniture
from render_crop_masks import OVERLAP
from seq.data import degrade

CROP_WIDTH = 512
MAX_BAND = 320          # px: systems taller than this (large ensembles) are not trained on
PAPER_WEIGHT = 0.02


def systems_of(paths: list[Path]) -> list[tuple[Path, int]]:
    items = []
    for p in paths:
        bands = np.load(p)["bands"]
        items += [(p, k) for k, (t, b) in enumerate(bands) if b - t <= MAX_BAND]
    return items


def sample(path: Path, k: int, rng: np.random.Generator | None, degrade=None, page_augments=()):
    """Window, band channel, target (own ink 1), weight; random width crop, degradation and the page augments (each
    (rng, path, page, owner, bands, k) -> (page, owner, bands), in order) when rng is given."""
    z = np.load(path)
    page, owner, bands = z["page"], z["owner"], [tuple(b) for b in z["bands"]]
    if rng is not None:
        for augment in page_augments:
            page, owner, bands = augment(rng, path, page, owner, bands, k)
    rows = window_rows(bands[k], page.shape[0])
    window, own = page[rows[0]:rows[1]], owner[rows[0]:rows[1]]
    if rng is not None and window.shape[1] > CROP_WIDTH:
        x = int(rng.integers(0, window.shape[1] - CROP_WIDTH + 1))
        window, own = window[:, x:x + CROP_WIDTH], own[:, x:x + CROP_WIDTH]
    if rng is not None and degrade is not None:
        window = degrade(rng, window.copy(), INTERLINE)
    channel = band_channel(rows, bands[k], [b for j, b in enumerate(bands) if j != k])
    target = (own == k + 1).astype(np.float32)
    weight = np.where(own == 0, PAPER_WEIGHT, np.where(own == OVERLAP, 0.0, 1.0)).astype(np.float32)
    return model_input(window, channel), target, weight


class Systems(IterableDataset):
    def __init__(self, items, seed, degrade, page_augments=()):
        self.items, self.seed, self.degrade, self.page_augments = items, seed, degrade, page_augments

    def __iter__(self):
        info = get_worker_info()
        rng = np.random.default_rng(self.seed + (info.id if info else 0))
        while True:
            path, k = self.items[int(rng.integers(len(self.items)))]
            yield sample(path, k, rng, self.degrade, self.page_augments)


def padded(batch):
    """Stacks samples of different heights, padding with paper and zero weight."""
    h = max(x.shape[1] for x, _, _ in batch)
    w = max(x.shape[2] for x, _, _ in batch)
    xs, ts, ws = [], [], []
    for x, t, wt in batch:
        dh, dw = h - x.shape[1], w - x.shape[2]
        xs.append(torch.nn.functional.pad(x, (0, dw, 0, dh)))
        ts.append(torch.nn.functional.pad(torch.from_numpy(t), (0, x.shape[2] - t.shape[1] + dw, 0, x.shape[1] - t.shape[0] + dh)))
        ws.append(torch.nn.functional.pad(torch.from_numpy(wt), (0, x.shape[2] - wt.shape[1] + dw, 0, x.shape[1] - wt.shape[0] + dh)))
    return torch.stack(xs), torch.stack(ts), torch.stack(ws)


@torch.no_grad()
def validate(model, items, device) -> dict:
    model.eval()
    right = total = rows_right = 0
    for path, k in items:
        x, target, weight = sample(path, k, None)
        logit = model(x[None].to(device))[0, :target.shape[0], :target.shape[1]].float().cpu().numpy()
        ink = weight == 1.0
        right += int(((logit > 0) == (target > 0.5))[ink].sum()); total += int(ink.sum())
        own_rows = np.nonzero((target > 0.5).any(axis=1))[0]
        said_rows = np.nonzero(((logit > 0) & ink).any(axis=1))[0]
        if len(own_rows) and len(said_rows):
            rows_right += abs(own_rows[0] - said_rows[0]) <= INTERLINE and abs(own_rows[-1] - said_rows[-1]) <= INTERLINE
    model.train()
    return {"ink_accuracy": right / max(total, 1), "edges_within_1il": rows_right / max(len(items), 1)}


def class_moves(args) -> list[tuple[ClassMove, int]]:
    """Each --move-class's hook, with its weight."""
    return [(ClassMove(Path(masks), args.move_chance, INTERLINE, args.move_corner), int(weight))
            for masks, weight in args.move_class]


def page_augments(args) -> tuple:
    """The page augments in the order they apply: furniture, class moves, then the squeeze, which moves what the
    others drew."""
    augments = []
    if args.furniture > 0:
        augments.append(Furniture(args.furniture, INTERLINE))
    augments += [move for move, _ in class_moves(args)]
    if args.squeeze > 0:
        augments.append(GapSqueeze(args.squeeze, int(round(args.stretch * INTERLINE))))
    return tuple(augments)


def weighted(items: list[tuple[Path, int]], args) -> list[tuple[Path, int]]:
    """items, each repeated WEIGHT - 1 more times for every --move-class whose class its page holds."""
    extra = []
    for move, weight in class_moves(args):
        extra += [item for item in items if move.has_class(item[0])] * (weight - 1)
    return items + extra


def argument_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser()
    ap.add_argument("pages", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--steps", type=int, required=True)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--lr", type=float, default=2e-3)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--squeeze", type=float, default=0.0)
    ap.add_argument("--stretch", type=float, default=0.0)
    ap.add_argument("--furniture", type=float, default=0.0)
    ap.add_argument("--move-class", nargs=2, action="append", default=[], metavar=("MASKS_DIR", "WEIGHT"))
    ap.add_argument("--move-chance", type=float, default=0.8)
    ap.add_argument("--move-corner", type=float, default=0.0)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--init", type=Path)
    ap.add_argument("--val-every", type=int, default=1000)
    ap.add_argument("--val-systems", type=int, default=400)
    ap.add_argument("--val-pages", type=int, default=300)
    return ap


def main() -> None:
    args = argument_parser().parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    paths = sorted(args.pages.glob("*.npz"))
    train_items, val_items = systems_of(paths[:-args.val_pages]), systems_of(paths[-args.val_pages:])
    val_items = [val_items[i] for i in np.random.default_rng(1).permutation(len(val_items))[:args.val_systems]]
    train_items = weighted(train_items, args)
    print(f"{len(train_items)} training systems, {len(val_items)} validation", flush=True)
    device = torch.device("cuda")
    torch.manual_seed(args.seed)
    model = CropNet().to(device)
    if args.init:
        model.load_state_dict(torch.load(args.init, map_location=device))
    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=args.lr, total_steps=args.steps, pct_start=0.05)
    loader = DataLoader(Systems(train_items, args.seed, degrade, page_augments(args)), batch_size=args.batch, num_workers=args.workers,
                        collate_fn=padded, persistent_workers=True, prefetch_factor=4)
    log = open(args.out / "log.jsonl", "a")
    started, best = time.time(), -1.0
    for step, (x, t, w) in enumerate(loader, 1):
        x, t, w = x.to(device, non_blocking=True), t.to(device), w.to(device)
        with torch.autocast("cuda", dtype=torch.bfloat16):
            logit = model(x)
        loss = (torch.nn.functional.binary_cross_entropy_with_logits(logit.float(), t, reduction="none") * w).sum() / w.sum()
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step(); sched.step()
        if step % 100 == 0:
            print(f"step {step} loss {loss.item():.4f} {time.time() - started:.0f}s", flush=True)
        if step % args.val_every == 0 or step == args.steps:
            v = validate(model, val_items, device)
            log.write(json.dumps({"step": step, "loss": loss.item(), **v, "seconds": time.time() - started}) + "\n"); log.flush()
            print("val", step, v, flush=True)
            torch.save(model.state_dict(), args.out / "last.pt")
            if v["edges_within_1il"] > best:
                best = v["edges_within_1il"]
                torch.save(model.state_dict(), args.out / "best.pt")
        if step >= args.steps:
            break
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
