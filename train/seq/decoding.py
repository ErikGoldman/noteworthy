"""How a reading is decoded: greedy, or a beam that may charge broken reading checks (seq.bar_checks) and may
branch on timing tokens alone.

Branching on timing alone: a branch takes its likeliest token, as greedy does, and is offered alternatives only
among the tokens that place notes in time (lengths, dots, tuplet ratios and marks, rests, hidden rests, backups,
forwards, voices, bar ends, the reading's end). Where beam 4 left greedy on OLiMPiC dev v2 (2026-11-23,
runs/analysis_2026-11-23/beam_divergence), 86% of the bars it won first parted there, while many crops it changed
for no gain parted at slurs, ties, marks and chords: the full beam spends its slots on those. Durations, dots and
ratios alone held only 52% of the wins: the rest are how a voice's gap is filled and where the bar ends.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from fractions import Fraction
from typing import Sequence

import torch

from .bar_checks import ReadingChecks
from .label_form import LabelForm
from .lmx_tuplets import LENGTHS, TUPLET
from .vocab import EOS

BRANCHES = ("all", "timing")
# The second reading's check weight by default: the one measured for the retry on both dev sets (2026-11-30).
RETRY_WEIGHT = 5.0
TIMING_WORDS = {"dot", "rest", "print-object:no", "backup", "forward", "measure"}
TIMING_PREFIXES = ("tuplet:", "rest:", "voice:", "backup:")


def is_timing(token: str) -> bool:
    return (token in LENGTHS or token in TIMING_WORDS or bool(TUPLET.match(token))
            or token.startswith(TIMING_PREFIXES))


@dataclass(frozen=True)
class Decoding:
    beam: int = 1               # readings kept side by side; 1: greedy
    check_weight: float = 0.0   # log-probability charged per broken reading check; 0: no checks
    branch: str = "all"         # "all": every token may branch; "timing": timing tokens only
    retry_weight: float = 0.0   # check_weight of the second reading of systems with missed bars (seq.missed_bars); 0: none

    def __post_init__(self):
        if self.branch not in BRANCHES:
            raise ValueError(f"branch must be one of {BRANCHES}, not {self.branch!r}")
        if self.beam == 1 and (self.check_weight or self.retry_weight or self.branch != "all"):
            raise ValueError("reading checks, retries and timing branches need a beam (beam > 1)")

    def retry(self) -> Decoding | None:
        """How a system with a missed bar is read again (seq.missed_bars): as before, with the checks at retry_weight."""
        return Decoding(self.beam, self.retry_weight, self.branch) if self.retry_weight else None

    def checks(self, tokens_by_id: Sequence[str], label_form: LabelForm,
               bars: list[Fraction | None]) -> list[ReadingChecks] | None:
        if not self.check_weight:
            return None
        return [ReadingChecks(tokens_by_id, label_form, bar, self.check_weight) for bar in bars]

    def branch_on(self, tokens_by_id: Sequence[str]) -> torch.Tensor | None:
        """Which token ids a branch may take besides its likeliest (None: any)."""
        if self.branch == "all":
            return None
        return torch.tensor([i == EOS or is_timing(t) for i, t in enumerate(tokens_by_id)])


def add_arguments(ap: argparse.ArgumentParser) -> None:
    ap.add_argument("--beam", type=int, default=1, help="readings kept side by side (beam search); 1: greedy")
    ap.add_argument("--check-weight", type=float, default=0.0,
                    help="log-probability a beam branch is charged per broken reading check (seq.bar_checks); 0: none")
    ap.add_argument("--branch", choices=BRANCHES, default="all",
                    help="which tokens a beam branches on: all, or timing tokens only (seq.decoding)")
    ap.add_argument("--retry-weight", type=float, default=None,
                    help=f"check weight of the second reading of a system with a missed bar (seq.missed_bars); 0: no "
                         f"second reading. Default {RETRY_WEIGHT} with a beam; greedy has no branches to charge, so none")


def from_arguments(args: argparse.Namespace) -> Decoding:
    retry = args.retry_weight if args.retry_weight is not None else RETRY_WEIGHT if args.beam > 1 else 0.0
    return Decoding(args.beam, args.check_weight, args.branch, retry)
