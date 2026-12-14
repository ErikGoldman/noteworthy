"""The reader's readings of the meter model's held-out renders (meter_renders.py), for fitting the meter model
(train/seq/meter_model/fit.py) (GPU). Each crop is read alone, greedy, as seq_pages.transcribe reads a crop (scaled to
the model's height, bf16 autocast), by seq.cached_greedy for speed; widest together, BATCH at a time.

Each render is first padded with white rows above and below (never cut) to a width-to-height ratio drawn from dev's
system crops (meter_render_layout.json: dev's crops hold more room above and below a system than the builder's ink-tight
crops, median ratio 3.7 against 4.75), then read as drawn ("clean") and through training's augmentation ("aug",
seq.data.augment), both seeded by the crop's name.

Deterministic on one GPU and software stack; bf16 arithmetic can differ between GPUs, so a reading may differ in a token
there, and the fitted parameters with it.
Out: OUT/<look>_<shard>.json {name: {"read": LMX, "label": LMX}}; a shard written whole is skipped when run again.
usage: meter_reads.py CHECKPOINT RENDERS OUT LOOK:SHARD:SHARDS ...   (from eval/, GPU)"""
from __future__ import annotations

import argparse, json, random, sys, time, zlib
from pathlib import Path

import cv2, numpy as np, torch

from seq_pages import Crop, model_input
from seq_predict import load_model

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "train"))
from seq.cached_greedy import greedy_tokens  # noqa: E402
from seq.data import augment, collate, scale_to_height  # noqa: E402
from seq.staves import Staves  # noqa: E402
from seq.vocab import BOS, EOS, Vocab  # noqa: E402
from train_seq import VOCABULARY, as_lmx  # noqa: E402

BATCH = 48
DEV_ASPECTS = json.loads((Path(__file__).resolve().parent / "meter_render_layout.json").read_text())["dev_aspects"]
LOOKS = ("clean", "aug")


def padded_like_dev(image: np.ndarray, staves: list[float], name: str) -> tuple[np.ndarray, list[float]]:
    """White rows added evenly above and below to a dev crop's width-to-height ratio (drawn by the crop's name),
    where the crop is wider than that; staff centres moved with it (the last entry is the interline)."""
    target = random.Random(zlib.crc32(name.encode())).choice(DEV_ASPECTS)
    h, w = image.shape
    extra = round(w / target) - h
    if extra <= 0:
        return image, staves
    top = extra // 2
    image = cv2.copyMakeBorder(image, top, extra - top, 0, 0, cv2.BORDER_CONSTANT, value=255)
    return image, [c + top for c in staves[:-1]] + [staves[-1]]


def render_names(renders: Path) -> list[str]:
    return sorted(str(p.relative_to(renders))[:-4] for p in renders.glob("[0-9]*/*.png"))


def crop_of(renders: Path, look: str, name: str) -> tuple[Crop, str]:
    stem = renders / name
    image, staves = padded_like_dev(cv2.imread(f"{stem}.png", 0), json.loads(Path(f"{stem}.staves.json").read_text()), name)
    if look == "aug":
        image = augment(np.random.default_rng(zlib.crc32(name.encode())), scale_to_height(image, 512))
    return Crop(image, Staves(tuple(staves[:-1]), staves[-1])), Path(f"{stem}.lmx").read_text().strip()


def read_shard(model, vocab: Vocab, device, renders: Path, out: Path, look: str, shard: int, shards: int) -> None:
    target = out / f"{look}_{shard}.json"
    if target.exists():
        print("exists", target, flush=True)
        return
    t0 = time.time()
    names = render_names(renders)[shard::shards]
    crops = [crop_of(renders, look, n) for n in names]
    order = sorted(range(len(crops)), key=lambda i: crops[i][0].image.shape[1] / crops[i][0].image.shape[0])
    result = {}
    empty = torch.tensor([BOS, EOS])
    for start in range(0, len(order), BATCH):
        chosen = order[start:start + BATCH]
        images, widths, _ = collate([(model_input(model, crops[i][0]), empty) for i in chosen])
        with torch.autocast("cuda", dtype=torch.bfloat16):
            tokens = greedy_tokens(model, images.to(device), widths)
        for i, seq in zip(chosen, tokens):
            result[names[i]] = {"read": as_lmx(model, vocab, seq), "label": crops[i][1]}
    target.with_suffix(".tmp").write_text(json.dumps(result))
    target.with_suffix(".tmp").rename(target)
    print(f"{target.name}: {len(result)} crops in {time.time() - t0:.0f} s", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("checkpoint", type=Path); ap.add_argument("renders", type=Path); ap.add_argument("out", type=Path)
    ap.add_argument("jobs", nargs="+", help="LOOK:SHARD:SHARDS, LOOK clean or aug")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    device = torch.device("cuda")
    model, vocab = load_model(a.checkpoint, device).eval(), Vocab.load(VOCABULARY)
    for job in a.jobs:
        look, shard, shards = job.split(":")
        if look not in LOOKS:
            raise SystemExit(f"look {look!r}: one of {LOOKS}")
        read_shard(model, vocab, device, a.renders, a.out, look, int(shard), int(shards))


if __name__ == "__main__":
    main()
