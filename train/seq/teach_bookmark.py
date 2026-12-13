"""Training the bookmark (seq.bookmark): which bookmark each crop is given, its words' numbers, and the loss that
teaches the place (scratch/2026-12-11_bookmark and 2026-12-12_bookmark_settle, EXPERIMENTS.md 2026-12-11/12).

A crop whose drawing tells where its notes stand (seq.places) is a taught crop; every other crop, scans among them, has
the words' loss only.
  own places    As in reading, a word's bookmark is where the model itself was one word earlier, found in a first pass
                without gradient. In that pass a taught crop has its true places for bookmarks and any other crop none.
  true places   TRUE_SHARE of the taught crops given a bookmark get the true ones in the second pass too, so that the hint
                learns before the place head is good.
  withheld      `withheld` of all crops get none, so that the model can also read without one (as at the first word).
  offset        `offset_share` of the taught crops given a bookmark have every word's number moved up by one amount, up to
                OFFSET_REACH: as on a long system, where the number has drifted and nothing shows it, only the place then
                tells where the next bar is. A crop without a bookmark keeps its numbers: it would have nothing to go by.
"""
from __future__ import annotations

import contextlib
from dataclasses import dataclass

import torch

from .bookmark import column_waves, next_words_bookmarks
from .model import COL_STRIDE

TRUE_SHARE = 0.5
OFFSET_REACH = 100    # words; up only, since <bos> is 0 and the first word cannot go below 1
HEAD_COLUMNS = 2      # a notehead, about 20 px wide, stands on the column of its left edge and the next
BOOKMARK_LR_FACTOR = 10.0  # the bookmark's own weights, new in a fine-tune, learn this many times faster (the pilots')


@contextlib.contextmanager
def without_grad_uncached(device: torch.device):
    """no_grad, under the autocast in force but without its cache of cast weights: before torch 2.11 a weight's cast
    first made under no_grad carries no gradient, and the next pass, with gradient, would reuse it and leave that weight
    untrained (the first run of own readings on torch 2.8, 2026-11-15)."""
    kind = device.type
    with torch.no_grad(), torch.autocast(kind, dtype=torch.get_autocast_dtype(kind),
                                         enabled=torch.is_autocast_enabled(kind), cache_enabled=False):
        yield


def offset_numbers(tokens: torch.Tensor, moved: torch.Tensor, limit: int, generator: torch.Generator) -> torch.Tensor:
    """(B, T) the words' numbers: 0, 1, 2, ... but on the moved crops (B,) each word's but <bos>'s up by the crop's own
    amount, 0 to OFFSET_REACH, at most limit - 1."""
    number = torch.arange(tokens.shape[1], device=tokens.device).expand_as(tokens)
    offset = torch.randint(0, OFFSET_REACH + 1, (len(tokens), 1), device=tokens.device, generator=generator)
    shifted = torch.where(number > 0, (number + offset).clamp(max=limit - 1), number)
    return torch.where(moved[:, None], shifted, number)


def place_loss(places: torch.Tensor, true_columns: torch.Tensor) -> torch.Tensor:
    """places (B, T, cols), the log-probabilities after each word; true_columns (B, T), where each word written leaves
    the reader, NaN unknown. The mean over known places of -log of the place's mass on the notehead."""
    known = ~true_columns.isnan()
    if not known.any():
        return places.new_zeros(())
    left = true_columns[known].long().clamp(0, places.shape[-1] - HEAD_COLUMNS)
    on_head = places[known].gather(1, left[:, None] + torch.arange(HEAD_COLUMNS, device=left.device))
    return -on_head.logsumexp(-1).mean()


@dataclass
class BookmarkTeaching:
    withheld: float
    offset_share: float
    generator: torch.Generator

    def drawn(self, crops: int, share: float) -> torch.Tensor:
        return torch.rand(crops, device=self.generator.device, generator=self.generator) < share

    def decode(self, model, tokens: torch.Tensor, memory: torch.Tensor, memory_padding: torch.Tensor,
               place_shares: torch.Tensor, widths: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        """Logits for tokens[:, 1:], and the place loss; place_shares (B, T) each token's place as a share of its
        crop's width (B,), NaN unknown (seq.places)."""
        inputs = tokens[:, :-1]
        true_columns = (place_shares * widths[:, None].to(place_shares) / COL_STRIDE)[:, 1:]
        known = ~true_columns.isnan()
        given = ~self.drawn(len(tokens), self.withheld)
        taught_given = known.any(1) & given
        given_true = (taught_given & self.drawn(len(tokens), TRUE_SHARE))[:, None] & known
        moved = taught_given & self.drawn(len(tokens), self.offset_share)
        numbers = offset_numbers(inputs, moved, model.max_tokens, self.generator) if self.offset_share else None
        true_marks = torch.where(known[..., None], column_waves(true_columns.nan_to_num()), 0.0)
        with without_grad_uncached(tokens.device):
            own_marks = model.bookmark.marks(
                model.placed(inputs, memory, memory_padding, next_words_bookmarks(true_marks), numbers)[1])
        marks = torch.where(given_true[..., None], true_marks, own_marks) * given[:, None, None]
        logits, places = model.decode_bookmarked(inputs, memory, memory_padding, next_words_bookmarks(marks), numbers)
        return logits, place_loss(places, true_columns)
