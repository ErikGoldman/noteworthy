"""System crops and their LMX transcriptions, as model inputs.

A sample is a directory entry `<root>/<sample>.png|.jpg` + `<sample>.lmx` (the OLiMPiC
and GrandStaff-LMX layout). Images are scaled to a fixed height, ink bright on black, and
padded on the right to the widest crop of the batch.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
import torch

from omr.augment import Bleed, FingeringBesideHeads, UnevenBeamInk, capture_degradation, stroke_weight

from .label_form import LabelForm
from .meter import with_meter
from .vocab import PAD, Vocab

HEIGHT = 256
MAX_WIDTH = 2048        # at HEIGHT; wider crops are squeezed horizontally
WIDTH_MULTIPLE = 32     # the encoder's horizontal stride
# A system crop is roughly this many interlines tall (two staves plus margins); the
# degradations are sized in interlines.
CROP_INTERLINES = 30


@dataclass(frozen=True)
class Sample:
    image: Path
    lmx: Path


def samples(root: Path, names: list[str]) -> list[Sample]:
    """OLiMPiC images are PNG, GrandStaff's JPEG."""
    extension = ".png" if (root / f"{names[0]}.png").exists() else ".jpg"
    return [Sample(root / f"{n}{extension}", root / f"{n}.lmx") for n in names]


def split_names(root: Path, split: str) -> list[str]:
    return (root / f"samples.{split}.txt").read_text().split()


def max_width(height: int) -> int:
    return MAX_WIDTH * height // HEIGHT


def scale_to_height(image: np.ndarray, height: int = HEIGHT) -> np.ndarray:
    width = min(max_width(height), max(1, round(image.shape[1] * height / image.shape[0])))
    return cv2.resize(image, (width, height), interpolation=cv2.INTER_AREA)


def load_scaled(path: Path, height: int = HEIGHT) -> np.ndarray:
    """Grayscale, black ink on white, scaled to `height`."""
    return scale_to_height(cv2.imread(str(path), cv2.IMREAD_GRAYSCALE), height)


def augment(rng: np.random.Generator, image: np.ndarray, bleed: Bleed | None = None,
            beam_ink: UnevenBeamInk | None = None, fingering: FingeringBesideHeads | None = None) -> np.ndarray:
    """What separates engraved scans from clean renders: margins and scale (crops are cut
    by hand), slight rotation, beam ink, fingering, stroke weight, ink bleed, scan tone, blur, noise, JPEG."""
    interline = image.shape[0] / CROP_INTERLINES
    return degrade(rng, reframe(rng, image)[0], interline, bleed, beam_ink, fingering)


def reframe(rng: np.random.Generator, image: np.ndarray) -> tuple[np.ndarray, Callable[[float], float]]:
    """New margins (the crop then scaled back to its height), slight rotation and a new width.
    A margin narrows only into blank rows: cutting ink would cut notes the label keeps (on
    OLiMPiC's tight crops, 36% of draws did). Also where each row went: a row moves with the top
    margin and scales with the height; the rotation, about the middle, moves rows there by under
    a twentieth of a pixel."""
    h, w = image.shape
    blank_above, blank_below = blank_margins(image)
    pad_top, pad_bottom = (max(int(rng.uniform(-0.08, 0.12) * h), -blank)
                           for blank in (blank_above, blank_below))
    image = cv2.copyMakeBorder(image[max(0, -pad_top):h - max(0, -pad_bottom)], max(0, pad_top), max(0, pad_bottom),
                               0, 0, cv2.BORDER_CONSTANT, value=255)
    padded = image.shape[0]
    angle = rng.uniform(-1.0, 1.0)
    m = cv2.getRotationMatrix2D((image.shape[1] / 2, image.shape[0] / 2), angle, 1.0)
    image = cv2.warpAffine(image, m, (image.shape[1], image.shape[0]), borderValue=255)
    width = min(max_width(h), round(image.shape[1] * h / image.shape[0] * rng.uniform(0.85, 1.15)))
    image = cv2.resize(image, (width, h), interpolation=cv2.INTER_AREA)
    return image, lambda row: (row + pad_top) * h / padded


def blank_margins(image: np.ndarray) -> tuple[int, int]:
    """Rows above the first and below the last with ink (darker than mid-grey)."""
    inked = np.flatnonzero((image < 128).any(axis=1))
    if len(inked) == 0:
        return image.shape[0], image.shape[0]
    return int(inked[0]), int(image.shape[0] - 1 - inked[-1])


def degrade(rng: np.random.Generator, image: np.ndarray, interline: float, bleed: Bleed | None = None,
            beam_ink: UnevenBeamInk | None = None, fingering: FingeringBesideHeads | None = None) -> np.ndarray:
    """Two-tone beams, fingering beside heads and ink bleed (each on its share of crops), stroke weight, a
    binarized scan, and capture's tone, blur, noise and JPEG; sized by the interline, in pixels."""
    # Each drawn only when on, so the generator's draws, and every build's crops, stay as they were without it.
    # Beams are found before stroke weight, which can thicken staff lines to a beam's height.
    if beam_ink and rng.random() < beam_ink.share:
        image = beam_ink.apply(rng, image, interline)
    if fingering and rng.random() < fingering.share:
        image = fingering.apply(rng, image, interline)
    if rng.random() < 0.5:
        # Never thinned: a crop's staff lines are 1-3 px, which thinning erases, the label keeping
        # the notes on them (EXPERIMENTS.md).
        image = stroke_weight(rng, image, interline * 2, thin=False)
    if bleed and rng.random() < bleed.share:
        image = bleed.apply(rng, image, interline)
    if rng.random() < 0.3:
        image = binarize(rng, image)
    if rng.random() < 0.9:
        image = capture_degradation(rng, image, interline)
    return image


def binarize(rng: np.random.Generator, image: np.ndarray) -> np.ndarray:
    """A binarized scan, thresholded between the crop's own ink and paper tones: a fixed 100-200
    passed the grey paper of Smashcima and MusiCorpus (173-215) and blackened the page
    (EXPERIMENTS.md, 2026-11-19). On white paper and black ink, the same 100-200 as before."""
    ink, paper = np.percentile(image, 1), np.median(image)
    threshold = ink + rng.uniform(100 / 255, 200 / 255) * (paper - ink)
    return np.where(image < threshold, 0, 255).astype(np.uint8)


def to_tensor(image: np.ndarray) -> torch.Tensor:
    """(1, H, W) float, ink bright on black."""
    return torch.from_numpy(255 - image).float().div(255).unsqueeze(0)


def label_of(sample: Sample, form: LabelForm, meter_context: bool, rng: np.random.Generator | None) -> str:
    """A sample's label as a model with this form reads it; rng: training's, for the meter's spelling."""
    lmx = form.label(sample.lmx.read_text())
    return with_meter(lmx, rng) if meter_context else lmx


class SystemDataset(torch.utils.data.Dataset):
    def __init__(self, items: list[Sample], vocab: Vocab, train: bool, max_tokens: int, height: int = HEIGHT,
                 meter_context: bool = False, form: LabelForm = LabelForm(), bleed: Bleed | None = None,
                 beam_ink: UnevenBeamInk | None = None, fingering: FingeringBesideHeads | None = None):
        self.height = height
        self.bleed, self.beam_ink, self.fingering = bleed, beam_ink, fingering
        self.meter_context, self.form = meter_context, form
        self.items = items
        self.vocab = vocab
        self.train = train
        self.max_tokens = max_tokens
        self.rng: np.random.Generator | None = None

    def __len__(self) -> int:
        return len(self.items)

    def __getitem__(self, i: int):
        sample = self.items[i]
        image = load_scaled(sample.image, self.height)
        if self.train:
            image = augment(self.augmentation_rng(), image, self.bleed, self.beam_ink, self.fingering)
        lmx = label_of(sample, self.form, self.meter_context, self.augmentation_rng() if self.train else None)
        tokens = self.vocab.encode(lmx)[: self.max_tokens]
        return to_tensor(image), torch.tensor(tokens)

    def augmentation_rng(self) -> np.random.Generator:
        """One generator per loader worker, seeded with the worker's torch seed: the loader derives
        those from the training seed, and hands each worker its batches in a fixed order"""
        if self.rng is None:
            self.rng = np.random.default_rng(torch.initial_seed())
        return self.rng


def collate(batch):
    images, tokens = zip(*batch)
    width = max(im.shape[-1] for im in images)
    width = -(-width // WIDTH_MULTIPLE) * WIDTH_MULTIPLE
    image_batch = torch.zeros(len(images), 1, images[0].shape[1], width)
    widths = torch.tensor([im.shape[-1] for im in images])
    for k, im in enumerate(images):
        image_batch[k, :, :, : im.shape[-1]] = im
    token_batch = torch.full((len(tokens), max(map(len, tokens))), PAD)
    for k, t in enumerate(tokens):
        token_batch[k, : len(t)] = t
    return image_batch, widths, token_batch
