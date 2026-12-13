"""The bookmark: at every word the decoder is told where in the picture it stood when it wrote the word before.

Without it the decoder finds the next bar by matching its word's number against a place code in the picture's features,
and that code shifts with how much staff follows: on long systems the reader skips a bar (EXPERIMENTS.md, 2026-12-11). A
reader's own state knows its place only by that number, so the place has to come from where it looked one word earlier,
the way location-aware attention works in speech synthesis (scratch/2026-12-11_bookmark/PLAN.md).

  PlaceHead  after decoder layer PLACED_AFTER, points at a column of the picture: where the last note or rest written so
             far stands, the word being written included (seq.places). A stem, a barline or a backup leaves it where it was.
  marks      that pointer as a vector, its average of the columns' waves (column_waves): the next word's bookmark. Zeros,
             which hint nothing, at the first word.
  PlaceHint  adds to each cross-attention head's scores, in HINTED_LAYERS, a learned function of how far a column lies
             right or left of the bookmark. The function is made from the decoder's own state, so after a `backup` it can
             favour columns to the left; it is a preference added to the score, never a mask. It starts at zero, so a
             model given the bookmark starts out reading exactly as the run it came from.

One word's bookmark needs the word before it decoded first: reading does that anyway (seq.model, generate). Over a whole
given sequence, the bookmarks are the fixed point of "decode with these bookmarks, take the places it looked at"
(seq.model, settled_bookmarks).
"""
from __future__ import annotations

import math

import torch
from torch import nn
from torch.nn import functional as F

# Periods, in feature columns (16 px of a 512 px high crop), from finer than two neighbouring notes to four times the
# widest crop.
COLUMN_PERIODS = tuple(4.0 * 256 ** (k / 15) for k in range(16))
WAVES = 2 * len(COLUMN_PERIODS)
HINTED_LAYERS = (0, 1, 2)   # the layers that find the place; a hint in layers 3-5 changed nothing (2026-12-11 probes)
PLACED_AFTER = HINTED_LAYERS[-1]
# A padding column's score: at -inf a row of padding alone has no gradient (logsumexp gives NaN).
OUT_OF_THE_PICTURE = -1e4
PLACE_WIDTH = 64            # the place head's query and key width


def column_waves(columns: torch.Tensor) -> torch.Tensor:
    """(..., WAVES): cosines, then sines, of columns (...), which need not be whole."""
    angle = columns[..., None].float() * (2 * math.pi / columns.new_tensor(COLUMN_PERIODS, dtype=torch.float32))
    return torch.cat([angle.cos(), angle.sin()], dim=-1)


def next_words_bookmarks(marks: torch.Tensor) -> torch.Tensor:
    """(B, T, WAVES) each word's bookmark from the marks (B, T, WAVES) left at each word: the one before its own, none
    at the first."""
    return F.pad(marks[:, :-1], (0, 0, 1, 0))


class PlaceHead(nn.Module):
    def __init__(self, dim: int, rows: int):
        super().__init__()
        self.rows = rows
        self.norm, self.query, self.key = nn.LayerNorm(dim), nn.Linear(dim, PLACE_WIDTH), nn.Linear(dim, PLACE_WIDTH)

    def forward(self, x: torch.Tensor, memory: torch.Tensor, memory_padding: torch.Tensor) -> torch.Tensor:
        """(B, T, cols) log-probability of each column being the place, its rows taken together; memory is
        (B, rows * cols, dim) laid out row by row (Seq2Seq.encode)."""
        query, key = self.query(self.norm(x)), self.key(memory)
        scores = (query @ key.transpose(1, 2)).float() / math.sqrt(query.shape[-1])
        each = scores.masked_fill(memory_padding[:, None, :], OUT_OF_THE_PICTURE).log_softmax(-1)
        return each.unflatten(-1, (self.rows, -1)).logsumexp(2)


class PlaceHint(nn.Module):
    def __init__(self, dim: int, heads: int):
        super().__init__()
        self.preference = nn.Linear(dim, heads * WAVES)
        nn.init.zeros_(self.preference.weight)
        nn.init.zeros_(self.preference.bias)

    def forward(self, x: torch.Tensor, bookmarks: torch.Tensor) -> torch.Tensor:
        """(B, heads, T, WAVES): a vector whose product with column c's waves is the hint for c. For one period the
        preference (a, b) asks for a cos(w (c - place)) + b sin(w (c - place)); the place's own cosine and sine are the
        bookmark, so the hint depends on c - place alone."""
        ahead, aside = self.preference(x).float().unflatten(-1, (-1, 2, WAVES // 2)).transpose(1, 2).unbind(-2)
        cos, sin = bookmarks[:, None].chunk(2, dim=-1)
        return torch.cat([ahead * cos - aside * sin, ahead * sin + aside * cos], dim=-1)


class Bookmark(nn.Module):
    """The bookmark's weights: the place head and one hint per hinted layer. unsettled counts the given sequences whose
    bookmarks had not settled when settled_bookmarks stopped (seq.model), for the reports that read with it."""

    def __init__(self, dim: int, heads: int, rows: int):
        super().__init__()
        self.place_head = PlaceHead(dim, rows)
        self.hints = nn.ModuleList(PlaceHint(dim, heads) for _ in HINTED_LAYERS)
        self.unsettled = 0

    def memory_waves(self, memory: torch.Tensor) -> torch.Tensor:
        """(rows * cols, WAVES): each memory position's column's waves, laid out as memory is."""
        columns = memory.shape[1] // self.place_head.rows
        return column_waves(torch.arange(columns, device=memory.device)).repeat(self.place_head.rows, 1)

    @staticmethod
    def marks(places: torch.Tensor) -> torch.Tensor:
        """(B, T, WAVES): each word's place (B, T, cols), a spread over columns, as the next word's bookmark."""
        return places.exp() @ column_waves(torch.arange(places.shape[-1], device=places.device))


def attended_with_hint(attention: nn.MultiheadAttention, query: torch.Tensor, memory: torch.Tensor,
                       memory_padding: torch.Tensor, hint: torch.Tensor, waves: torch.Tensor) -> torch.Tensor:
    """attention(query, memory, memory) with the hint (B, heads, T, WAVES) added to its scores against the memory's
    waves (S, WAVES). The two ride along as more dimensions of the queries and the keys, so that PyTorch's fused
    attention still serves: a (B, heads, T, S) bias that needs a gradient would turn it off and hold gigabytes a layer."""
    def heads(x, weight, bias):
        return F.linear(x, weight, bias).unflatten(-1, (attention.num_heads, -1)).transpose(1, 2)
    (wq, wk, wv), (bq, bk, bv) = attention.in_proj_weight.chunk(3), attention.in_proj_bias.chunk(3)
    q, k, v = heads(query, wq, bq), heads(memory, wk, bk), heads(memory, wv, bv)
    q = torch.cat([q / math.sqrt(q.shape[-1]), hint.to(q.dtype)], dim=-1)
    k = torch.cat([k, waves.to(k.dtype).expand(*k.shape[:2], -1, -1)], dim=-1)
    out = F.scaled_dot_product_attention(q, k, F.pad(v, (0, WAVES)), attn_mask=~memory_padding[:, None, None, :],
                                         scale=1.0, dropout_p=attention.dropout if attention.training else 0.0)
    return attention.out_proj(out[..., :v.shape[-1]].transpose(1, 2).flatten(2))
