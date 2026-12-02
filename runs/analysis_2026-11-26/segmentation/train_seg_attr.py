"""The symbol detector with attribute heads, and clefs, key accidentals and arc ends as keypoints (2026-11-26, seg4): train_seg's U-Net, masks and keypoint heatmaps, plus per-pixel classifications of
what each notehead or rest draws besides its head (seg_targets.attributes), trained on a disc of ATTRIBUTE_RADIUS interlines around each
instance's centre and read at a detection's peak, so that each comes out as a probability over its classes (for the assembler's lattice):
  dur     written duration (whole-bar rest, breve, whole ... 128th)    dots    0, 1, 2 or more
  stem    up, down, none                                                accid   none, sharp, flat, natural, other (double sharps and flats)
  grace   no, yes                                                       beamed  no, yes
  staff   1, 2 (the staff the note belongs to, as read_pitch needs it; cross-staff notes as written)
  printed tuplet  none, 3:2, other (the note is in a tuplet whose number is drawn; seg7 on, data built after 2026-11-26 20:00)
  (accid: none, sharp, flat, natural, double sharp, double flat, other)
Evaluation as train_seg's, plus each attribute's accuracy at the matched peaks. Needs data built with attributes (build_seg_data.py after
2026-11-26 12:00). usage: train_seg_attr.py TRAIN_DIR DEV_DIR OUT.pt [--steps N] [--eval-only] [--resume STEP] [--init WEIGHTS.pt] [--max-lr LR]
[--beam-over-staff W]
--init starts from other weights with a fresh schedule (a fine-tune); --beam-over-staff weighs W times, in the mask loss, the beam
channel's pixels that are staff line too (2026-11-27: seg9's beam mask breaks where a slanted beam crosses a staff line).
Models are built with WiderReach on the bottleneck from 2026-11-30 (seg9_wide); load_detector still loads seg9 and older without it."""
from __future__ import annotations

import json
import math
import random
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

sys.path.insert(0, str(Path(__file__).resolve().parent))
from seg_targets import CHANNELS  # noqa: E402
import cv2  # noqa: E402
from train_seg import GLYPH_CLASS, KEYPOINTS as HEAD_AND_REST_KEYPOINTS, PATCH, SIGMA_INTERLINES, THRESHOLD, UNet, Systems, focal, padded, peaks  # noqa: E402

# keypoints: train_seg's heads and rests, then what pitch needs (read_pitch.py): clefs and key-signature accidentals
KEYPOINTS = HEAD_AND_REST_KEYPOINTS + ("G clef", "F clef", "C clef", "other clef", "key sharp", "key flat", "key natural",
                                      "arc start", "arc end") \
    + tuple(f"time {d}" for d in range(10)) + ("common time", "cut time") + tuple(f"tuplet {d}" for d in range(10)) \
    + ("staccato", "accent", "tenuto", "staccatissimo", "strong accent", "fermata", "other mark")  # seg8 on; marks seg9 on
MARK_OF_GLYPH = {"E4A2": "staccato", "E4A3": "staccato", "E4A0": "accent", "E4A1": "accent", "E4A4": "tenuto", "E4A5": "tenuto",
                 "E4A6": "staccatissimo", "E4A7": "staccatissimo", "E4A8": "staccatissimo", "E4A9": "staccatissimo",
                 "E4AC": "strong accent", "E4AD": "strong accent", "E4C0": "fermata", "E4C1": "fermata"}  # SMuFL, above and below alike
SIGN_CLASS = {"E050": "G clef", "E07A": "G clef", "E062": "F clef", "E07C": "F clef", "E05C": "C clef", "E262": "key sharp",
              "E260": "key flat", "E261": "key natural"}
ATTRIBUTES = {"dur": ("bar", "breve", "1", "2", "4", "8", "16", "32", "64", "128"), "dots": (0, 1, 2), "stem": ("up", "down", None),
              "accid": (None, "s", "f", "n", "x", "ff", "other"), "grace": (False, True), "beamed": (False, True), "staff": (1, 2),
              "printed tuplet": (None, "3:2", "other")}
TINY = 4  # instances of fewer pixels than this are no symbol (a clef group with nothing drawn)


def keypoint_class(instance: dict) -> int | None:
    """The instance's keypoint class index, None for one too small to be a symbol."""
    if instance["area"] < TINY:
        return None
    if instance["kind"] in ("notehead", "rest"):
        name = GLYPH_CLASS.get(instance["glyph"], "other head" if instance["kind"] == "notehead" else "other rest")
    elif instance["kind"] == "clef":
        name = SIGN_CLASS.get(instance["glyph"], "other clef")
    elif instance["kind"] == "time digit":  # SMuFL E080-E089 the digits, E08A common time, E08B cut time
        code = int(instance["glyph"], 16) - 0xE080 if instance["glyph"] not in ("?",) else -1
        name = f"time {code}" if 0 <= code <= 9 else "common time" if code == 10 else "cut time" if code == 11 else None
        if name is None:
            return None
    elif instance["kind"] == "tuplet digit":  # E880-E889
        code = int(instance["glyph"], 16) - 0xE880 if instance["glyph"] not in ("?",) else -1
        if not 0 <= code <= 9:
            return None
        name = f"tuplet {code}"
    elif instance["kind"] == "mark":
        name = MARK_OF_GLYPH.get(instance["glyph"], "other mark")
    else:
        name = SIGN_CLASS.get(instance["glyph"], "key natural")
    return KEYPOINTS.index(name)
ATTRIBUTE_RADIUS = 0.3


def keypoint_targets(row: dict) -> list[tuple[float, float, int, dict | None]]:
    """Every keypoint of a system: (x, y, class, the instance it is, None for an arc's end)."""
    out = [(t["cx"], t["cy"], keypoint_class(t), t) for t in row["instances"] if keypoint_class(t) is not None]
    for a in row.get("arcs", []):
        left, right = sorted((a["start"], a["end"]), key=lambda p: p[0])
        out += [(left[0], left[1], KEYPOINTS.index("arc start"), None), (right[0], right[1], KEYPOINTS.index("arc end"), None)]
    return out


def attribute_class(name: str, instance: dict) -> int:
    """The instance's class index for an attribute, -100 (ignored) where it has none (clefs and key accidentals have none)."""
    if instance["kind"] not in ("notehead", "rest"):
        return -100
    if name == "beamed":
        value = instance.get("beam") is not None
    elif name == "printed tuplet":  # a tuplet whose number is drawn: triplets apart, other ratios together
        if instance.get("tuplet") != "shown":
            value = None
        else:
            value = "3:2" if instance.get("tuplet ratio") == "3:2" else "other"
    elif name == "dots":
        value = min(instance.get("dots", 0), 2)
    elif name == "accid":
        accid = {"ss": "x"}.get(instance.get("accid"), instance.get("accid"))
        value = accid if accid in ATTRIBUTES["accid"] else "other"
    else:
        value = instance.get(name)
    classes = ATTRIBUTES[name]
    return classes.index(value) if value in classes else -100


class AttributeSystems(Systems):
    """train_seg.Systems with an attribute map per ATTRIBUTES (class indices, -100 away from instances). In training each sample is a random
    PATCH-square window, and its targets are drawn for that window alone (drawing them for the whole crop and then cutting made the GPU
    wait on the loader: seg4 trained at 0.41 s a step, the GPU 23% busy)."""

    def full(self, k, window: tuple[int, int, int, int] | None = None):
        """Image, masks, heatmaps and attribute maps of crop k, or of its window (top, left, height, width; white and empty beyond the
        crop)."""
        row = self.rows[k]
        image = cv2.imread(str(self.root / f"{row['stem']}.png"), cv2.IMREAD_GRAYSCALE)
        packed = np.load(self.root / f"{row['stem']}.npz")
        masks = np.unpackbits(packed["masks"], axis=-1)[..., :int(packed["width"])]
        top, left, h, w = window or (0, 0) + image.shape
        image, masks = cut_window(image, top, left, h, w, 255), cut_window(masks, top, left, h, w, 0)
        heat = np.zeros((len(KEYPOINTS), h, w), np.float32)
        sigma = SIGMA_INTERLINES * row["interline"]
        g = int(3 * sigma) + 1
        for x, y, c, _ in keypoint_targets(row):
            x, y = x - left, y - top
            x0, x1, y0, y1 = max(int(x) - g, 0), min(int(x) + g + 1, w), max(int(y) - g, 0), min(int(y) + g + 1, h)
            if x0 >= x1 or y0 >= y1:
                continue
            yy, xx = np.mgrid[y0:y1, x0:x1]
            heat[c, y0:y1, x0:x1] = np.maximum(heat[c, y0:y1, x0:x1], np.exp(-((xx - x) ** 2 + (yy - y) ** 2) / (2 * sigma ** 2)))
            if 0 <= round(y) < h and 0 <= round(x) < w:
                heat[c, int(round(y)), int(round(x))] = 1.0
        attrs = np.full((len(ATTRIBUTES), h, w), -100, np.int64)
        r = ATTRIBUTE_RADIUS * row["interline"]
        for inst in row["instances"]:
            x, y = inst["cx"] - left, inst["cy"] - top
            y0, y1, x0, x1 = max(int(y - r), 0), min(int(y + r) + 1, h), max(int(x - r), 0), min(int(x + r) + 1, w)
            if y0 >= y1 or x0 >= x1:
                continue
            yy, xx = np.mgrid[y0:y1, x0:x1]
            disc = (yy - y) ** 2 + (xx - x) ** 2 <= r * r
            for a, name in enumerate(ATTRIBUTES):
                attrs[a, y0:y1, x0:x1][disc] = attribute_class(name, inst)
        return image, masks, heat, attrs

    def __getitem__(self, k):
        window = None
        if self.train:
            H, W = self.rows[k]["size"]
            rng = random.Random()
            window = (rng.randint(0, max(H - PATCH, 0)), rng.randint(0, max(W - PATCH, 0)), PATCH, PATCH)
        image, masks, heat, attrs = self.full(k, window)
        # compact types (uint8 image and masks, half heatmaps, int8 classes: -100 and every class fit), widened on the GPU: as float32 and
        # int64 a batch was ~550 MB and the main process, at 100% of a core, kept the GPU at 30%
        return torch.from_numpy(image)[None], torch.from_numpy(masks.astype(np.uint8)), torch.from_numpy(heat.astype(np.float16)), \
            torch.from_numpy(attrs.astype(np.int8))


def widened(image, masks, heat, attrs, device):
    """A batch from AttributeSystems as the model and losses take it, on the device."""
    image = 1 - image.to(device, non_blocking=True).float() / 255
    return image, masks.to(device, non_blocking=True).float(), heat.to(device, non_blocking=True).float(), \
        attrs.to(device, non_blocking=True).long()


def cut_window(a: np.ndarray, top: int, left: int, h: int, w: int, fill) -> np.ndarray:
    """a's last two axes cut to the window, padded with fill where the window runs past them."""
    out = np.full(a.shape[:-2] + (h, w), fill, a.dtype)
    part = a[..., top:top + h, left:left + w]
    out[..., :part.shape[-2], :part.shape[-1]] = part
    return out


class WiderReach(nn.Module):
    """A residual block of 3x3 convolutions dilated 2, 4 and 8 on the 1/16-scale bottleneck: +448 px of receptive field, so that a head
    sees its group's third beam (a far 32nd's stem runs up to 8 interlines; seg9 saw about 5 and read 44% of beamed 32nds one or two
    beams short, Problem Review 2026-11-29). Its last convolution starts at zero, so a model without it fine-tunes from where it was."""

    def __init__(self, width: int, dilations=(2, 4, 8)):
        super().__init__()
        layers = []
        for k, d in enumerate(dilations):
            layers.append(nn.Conv2d(width, width, 3, padding=d, dilation=d))
            if k < len(dilations) - 1:
                layers += [nn.BatchNorm2d(width), nn.ReLU(inplace=True)]
        nn.init.zeros_(layers[-1].weight); nn.init.zeros_(layers[-1].bias)
        self.body = nn.Sequential(*layers)

    def forward(self, x):
        return x + self.body(x)


class AttributeUNet(UNet):
    def __init__(self, attributes: dict = ATTRIBUTES, keypoints: int = len(KEYPOINTS), wider_reach: bool = True):
        super().__init__()
        width = self.masks.in_channels
        self.keypoints = KEYPOINTS[:keypoints]  # an older checkpoint has a prefix of KEYPOINTS (classes are only ever added at the end)
        self.heat = nn.Conv2d(width, keypoints, 1)
        self.heat.bias.data.fill_(-4.0)
        self.attribute_spec = attributes  # the attributes it was built with: ATTRIBUTES, or for an older checkpoint a prefix of it
        self.attributes = nn.Conv2d(width, sum(len(c) for c in attributes.values()), 1)
        bottleneck_width = self.down[-1][0].out_channels
        self.reach = WiderReach(bottleneck_width) if wider_reach else nn.Identity()  # seg9 and before have none

    def forward(self, x):
        skips = []
        for k, d in enumerate(self.down):
            x = d(x)
            if k < len(self.down) - 1:
                skips.append(x); x = F.max_pool2d(x, 2)
        x = self.reach(x)
        for up, merge in zip(self.up, self.merge):
            x = up(x); s = skips.pop()
            x = merge(torch.cat([x[..., :s.shape[-2], :s.shape[-1]], s], 1))
        return self.masks(x), self.heat(x), self.attributes(x)


def attribute_prefix(width: int) -> dict:
    """The leading attributes of ATTRIBUTES whose classes number `width` in all: what an older checkpoint was trained with (attributes are
    only ever added at the end)."""
    out, total = {}, 0
    for name, classes in ATTRIBUTES.items():
        if total == width:
            break
        out[name] = classes; total += len(classes)
    if total != width:
        raise ValueError(f"no prefix of ATTRIBUTES has {width} classes")
    return out


def load_detector(path, device) -> AttributeUNet:
    """A saved detector with the attribute heads, keypoint classes and reach it was trained with."""
    state = torch.load(path)
    model = AttributeUNet(attribute_prefix(state["attributes.weight"].shape[0]), state["heat.weight"].shape[0],
                          wider_reach=has_wider_reach(state)).to(device)
    model.load_state_dict(state)
    return model.eval()


def has_wider_reach(state: dict) -> bool:
    return any(key.startswith("reach.") for key in state)


def fine_tune_start(model: AttributeUNet, path) -> None:
    """Loads the weights to fine-tune from. A detector saved before WiderReach keeps the new block as it was built (the identity); every
    other weight must match exactly."""
    state = torch.load(path)
    new_block = {} if has_wider_reach(state) else {f"reach.{k}": v for k, v in model.reach.state_dict().items()}
    model.load_state_dict(state | new_block)


def split(logits, attributes: dict = ATTRIBUTES):
    """The attribute logits as {name: (N, classes, H, W)}, for the attributes the model has."""
    out, at = {}, 0
    for name, classes in attributes.items():
        out[name] = logits[:, at:at + len(classes)]; at += len(classes)
    return out


CLASS_WEIGHTS = {"accid": (1.0, 1.0, 1.0, 1.0, 10.0, 10.0, 3.0),  # double sharps and flats: rare, and read as single ones (seg5-7)
                 "grace": (1.0, 10.0)}  # from seg10: grace heads, 0.3% of heads, read as plain ones 22% of the time by seg9


def attribute_loss(logits, attrs):
    total = 0
    for a, (name, part) in enumerate(split(logits).items()):
        weight = torch.tensor(CLASS_WEIGHTS[name], device=part.device) if name in CLASS_WEIGHTS else None
        total = total + F.cross_entropy(part.float(), attrs[:, a], weight=weight, ignore_index=-100)
    return total


def evaluate(model, dev: AttributeSystems, device, limit=None):
    """Keypoints as train_seg.evaluate (non-maximum suppression over the interline), and each attribute's accuracy at matched peaks."""
    model.eval()
    tp = fp = fn = 0
    spec = model.attribute_spec
    right = {name: [0, 0] for name in spec}
    by_kind = {}
    class_right = [0, 0]
    with torch.no_grad():
        for k in range(min(len(dev), limit or len(dev))):
            row = dev.rows[k]
            image, _, _, _ = dev.full(k)
            x, (H, W) = padded(torch.from_numpy(1 - image.astype(np.float32) / 255)[None, None].to(device))
            with torch.autocast("cuda", dtype=torch.bfloat16):
                _, h, a = model(x)
            found = peaks(torch.sigmoid(h[0, :, :H, :W].float()).cpu(), THRESHOLD, row["interline"])
            parts = {name: p[0, :, :H, :W].float().argmax(0).cpu() for name, p in split(a, spec).items()}
            truth = keypoint_targets(row)
            pairs = sorted((math.hypot(f[0] - t[0], f[1] - t[1]), j, i) for i, t in enumerate(truth) for j, f in enumerate(found))
            used_f, used_t = set(), set()
            for d, j, i in pairs:
                if d > 0.5 * row["interline"] or j in used_f or i in used_t:
                    continue
                used_f.add(j); used_t.add(i)
                class_right[0] += found[j][2] == truth[i][2]; class_right[1] += 1
                px, py = int(round(found[j][0])), int(round(found[j][1]))
                for name in spec if truth[i][3] is not None else ():
                    want = attribute_class(name, truth[i][3])
                    if want != -100:
                        right[name][1] += 1; right[name][0] += int(parts[name][py, px]) == want
            for i, t in enumerate(truth):
                kind = t[3]["kind"] if t[3] is not None else "arc end"
                by_kind.setdefault(kind, [0, 0]); by_kind[kind][0] += i in used_t; by_kind[kind][1] += 1
            tp += len(used_t); fn += len(truth) - len(used_t); fp += len(found) - len(used_f)
    model.train()
    return {"recall": tp / max(tp + fn, 1), "precision": tp / max(tp + fp, 1), "class right": class_right[0] / max(class_right[1], 1),
            "recall by kind": {k: round(r / max(n, 1), 4) for k, (r, n) in by_kind.items()},
            "attribute accuracy": {name: round(r / max(n, 1), 4) for name, (r, n) in right.items()}}


def mask_weights(masks: torch.Tensor, beam_over_staff: float) -> torch.Tensor | None:
    """Per-pixel weights of the mask loss: beam_over_staff on the beam channel where the target is staff line too, else 1."""
    if beam_over_staff == 1.0:
        return None
    weights = torch.ones_like(masks)
    beam, staff = CHANNELS.index("beam"), CHANNELS.index("staff line")
    weights[:, beam][(masks[:, beam] > 0.5) & (masks[:, staff] > 0.5)] = beam_over_staff
    return weights


def main():
    train_dir, dev_dir, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    steps = int(sys.argv[sys.argv.index("--steps") + 1]) if "--steps" in sys.argv else 20000
    device = torch.device("cuda")
    torch.manual_seed(0); random.seed(0)
    model = AttributeUNet().to(device)
    dev = AttributeSystems(dev_dir, train=False)
    if "--eval-only" in sys.argv:
        print(json.dumps(evaluate(load_detector(out, device), dev, device), indent=1))
        return
    loader = torch.utils.data.DataLoader(AttributeSystems(train_dir, train=True), batch_size=12, shuffle=True, num_workers=12, drop_last=True,
                                         persistent_workers=True, pin_memory=True)
    max_lr = float(sys.argv[sys.argv.index("--max-lr") + 1]) if "--max-lr" in sys.argv else 1e-3
    beam_over_staff = float(sys.argv[sys.argv.index("--beam-over-staff") + 1]) if "--beam-over-staff" in sys.argv else 1.0
    if "--init" in sys.argv:
        fine_tune_start(model, sys.argv[sys.argv.index("--init") + 1])
    opt = torch.optim.AdamW(model.parameters(), lr=max_lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=max_lr, total_steps=steps, pct_start=0.05)
    step, t0 = 0, time.time()
    if "--resume" in sys.argv:  # the weights saved at that step; the schedule moved on to it, Adam's moments start afresh (not saved)
        step = int(sys.argv[sys.argv.index("--resume") + 1])
        model.load_state_dict(torch.load(out))
        for _ in range(step):
            sched.step()
        print(f"resumed at step {step} from {out}, learning rate {sched.get_last_lr()[0]:.2e}", flush=True)
    while step < steps:
        for batch in loader:
            image, masks, heat, attrs = widened(*batch, device)
            with torch.autocast("cuda", dtype=torch.bfloat16):
                m, h, a = model(image)
            loss_masks = F.binary_cross_entropy_with_logits(m.float(), masks, weight=mask_weights(masks, beam_over_staff))
            loss_heat = focal(h.float(), heat)
            loss_attr = attribute_loss(a, attrs)
            loss = 10 * loss_masks + loss_heat + 0.5 * loss_attr
            opt.zero_grad(); loss.backward(); opt.step(); sched.step(); step += 1
            if step % 500 == 0:
                print(f"step {step}: masks {loss_masks.item():.4f} keypoints {loss_heat.item():.3f} attributes {loss_attr.item():.3f}  "
                      f"{time.time() - t0:.0f}s", flush=True)
            if step % 5000 == 0 or step == steps:
                torch.save(model.state_dict(), out)
                print(f"step {step} dev (200 crops): {json.dumps(evaluate(model, dev, device, limit=200))}", flush=True)
            if step >= steps:
                break
    torch.save(model.state_dict(), out)
    print("final dev:", json.dumps(evaluate(model, dev, device), indent=1))


if __name__ == "__main__":
    main()
