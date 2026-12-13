"""Where each word of a label leaves the reader in its crop, for teaching the bookmark's place head (seq.bookmark), from
the x files the crop builder writes beside a sample (<sample>.x.json, build_seq_dataset.py --note-x, seq.note_x).

A word's place is where the last note or rest written so far stands, that word included, as a share of the crop's
width. A stem, a barline or a backup leaves it where it was. It is NaN where the drawing does not tell: before the first
note, after a note that is not drawn until the next one that is, and on every word of a crop without an x file.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

import torch

from .data import SystemDataset, collate
from .vocab import UNK, Vocab

PITCH = re.compile(r"^[A-G][#b]*-?\d$")
UNKNOWN = math.nan


def names_a_note(word: str) -> bool:
    """A note's pitch or a rest; a whole-bar rest is written `rest ... rest:measure`, and its first word names it."""
    return bool(PITCH.match(word)) or word == "rest"


def x_file(lmx: Path) -> Path:
    return lmx.with_suffix(".x.json")


def load_note_x(path: Path) -> list[float]:
    return [UNKNOWN if x is None else x for x in json.loads(path.read_text())]


def places_of(words: list[str], note_x: list[float]) -> list[float]:
    """Each word's place; note_x: each note's and rest's x, in the label's order. The words may stop short of the
    label (max_tokens), never run past it: more notes than places is a label that is not the drawing's."""
    named = sum(map(names_a_note, words))
    if named > len(note_x):
        raise ValueError(f"{named} notes and rests in the label, {len(note_x)} places")
    x_of_notes = iter(note_x)
    places, last = [], UNKNOWN
    for word in words:
        last = next(x_of_notes) if names_a_note(word) else last
        places.append(last)
    return places


class PlacedSystems(torch.utils.data.Dataset):
    """SystemDataset's crops, each with its words' places (B, T) beside its tokens. The images, tokens and draws are the
    wrapped dataset's own, so a run with places sees the same crops in the same order as one without."""

    def __init__(self, systems: SystemDataset, vocab: Vocab):
        self.systems, self.vocab = systems, vocab

    def __len__(self) -> int:
        return len(self.systems)

    def __getitem__(self, i: int) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        image, tokens = self.systems[i]
        path = x_file(self.systems.items[i].lmx)
        if not path.exists():
            return image, tokens, torch.full((len(tokens),), UNKNOWN)
        if (tokens == UNK).any():
            raise ValueError(f"{path}: the label has a word outside the vocabulary, which may be a note: its places cannot be told")
        words = [self.vocab.tokens[t] for t in tokens.tolist()]
        return image, tokens, torch.tensor(places_of(words, load_note_x(path)))


def collate_placed(batch):
    """collate's (images, widths, tokens), and the places (B, T) beside the tokens."""
    images, widths, tokens = collate([(image, t) for image, t, _ in batch])
    places = torch.full(tokens.shape, UNKNOWN)
    for k, (_, _, p) in enumerate(batch):
        places[k, :len(p)] = p
    return images, widths, tokens, places
