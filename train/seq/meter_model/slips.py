"""The reader's slip model: P(reading | true rhythm, context) per voice-bar, fitted by EM over rhythm-level edit alignments
(alignment.py, fit.py) on the reader's readings of held-out renders.

Per voice-bar, the label's events (events.Ev) are aligned to the reading's on a lattice of three moves: a label event
read as some read event (its outcome, a slip type fixed by the pair, or "same"), a label event dropped, a read event
added. Probabilities:
- each label event's outcome, a masked softmax over OUTCOMES (types that cannot apply to the event masked, e.g. "dot
  dropped" for an undotted note) on its context; a class's weights are its family's plus its own, the own part
  penalised harder, so a rare type is smoothed toward its family (value, dot, tuplet, kind, substitution, drop);
- each read event added or not, a logistic on its own context;
- a read event that an outcome does not fix (value other, tuplet invented, ratio other, other substitution, added) is
  scored by its frequency among read events (BACKGROUND).
E-step: forward-backward over each lattice gives every move's posterior; M-step: the weighted softmax and logistic
refitted. Voice-bars that are not a rhythm slip ("other": the bar's voice count differs, a paired voice is on another
staff, the system's bar count differs, or most of a voice's events change) are left out of the alignment and modelled
apart by a logistic on the voice-bar's context."""
from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

import numpy as np
import torch

from .events import Ev, VoiceBar
from .rhythm import LENGTH

SAME, X2, HALF, VOTHER, DOT_ADD, DOT_DROP, T_UNMARK, T_INVENT, T_RATIO, KIND, SUBST, DROP = range(12)
OUTCOMES = ["same", "value x2", "value /2", "value other", "dot added", "dot dropped", "tuplet not marked",
            "tuplet invented", "tuplet ratio other", "note<->rest", "other substitution", "note dropped"]
FAMILY = {X2: "value", HALF: "value", VOTHER: "value", DOT_ADD: "dot", DOT_DROP: "dot", T_UNMARK: "tuplet",
          T_INVENT: "tuplet", T_RATIO: "tuplet", KIND: "kind", SUBST: "substitution", DROP: "drop"}
FAMILIES = ["value", "dot", "tuplet", "kind", "substitution", "drop"]
BASES = ["whole", "half", "quarter", "eighth", "16th", "32nd"]   # whole: whole and longer; 32nd: 32nd and shorter
VALUE_OTHER_SHARE = 1 / 4     # a "value other" read event among the few other values near it
OTHER_EDIT_SHARE = 0.5        # a voice whose best alignment changes more than this share of its events is "other"


def base_slot(base: str) -> int:
    v = LENGTH.get(base, 1)
    return 0 if v >= 4 else 5 if v <= Fraction(1, 8) else BASES.index(base)


def outcome(l: Ev, r: Ev) -> int:
    if l.rhythm() == r.rhythm():
        return SAME
    if l.kind != r.kind:
        return KIND if l.rhythm()[1:] == r.rhythm()[1:] else SUBST
    if l.dots == r.dots and l.ratio == r.ratio:
        q = Fraction(LENGTH.get(r.base, 1)) / Fraction(LENGTH.get(l.base, 1))
        return X2 if q == 2 else HALF if q == Fraction(1, 2) else VOTHER
    if l.base == r.base and l.ratio == r.ratio:
        return DOT_ADD if r.dots == l.dots + 1 else DOT_DROP if r.dots < l.dots else SUBST
    if l.base == r.base and l.dots == r.dots:
        return T_UNMARK if l.ratio and not r.ratio else T_INVENT if r.ratio and not l.ratio else T_RATIO
    return SUBST


def eligible(l: Ev) -> np.ndarray:
    m = np.ones(len(OUTCOMES), bool)
    m[DOT_DROP] = l.dots > 0
    m[T_UNMARK] = l.ratio is not None
    m[T_INVENT] = l.ratio is None
    m[T_RATIO] = l.ratio is not None
    return m


# ---- features -----------------------------------------------------------------------------------------------------

# The reader's confidence at a read event, as inputs the model keeps but never sees: readings are fitted and judged
# without token probabilities (a stored page keeps none), so every row is "no read event" (log(1 - p), p < 0.9,
# p < 0.5, no read event).
NO_READ_CONFIDENCE = [0.0, 0.0, 0.0, 1.0]


LABEL_NAMES = ([f"base {b}" for b in BASES] + ["dotted", "rest", "chord", "beamed", "beamed in 3", "beamed in 6+",
               "group shown", "group hidden",
               "shown number on staff in bar", "2+ voices on staff", "staff 2", "log events", "augmented",
               "first in voice-bar", "last in voice-bar"] + ["conf log(1-p)", "conf p<0.9", "conf p<0.5", "no read event"])


def label_features(vb: VoiceBar, i: int, ctx: dict) -> list[float]:
    e = vb.events[i]
    one = [0.0] * len(BASES); one[base_slot(e.base)] = 1.0
    # a plain beam of three looks like a hidden triplet: the reader marks some 3in2 (1,860 invented events, 87% in five
    # scores of three-beamed eighths); without the beam's size the model could not tell where
    return one + [float(e.dots > 0), float(e.kind == "rest"), float(e.chord > 0), float(e.beamed),
                  float(e.beam_size == 3), float(e.beam_size >= 6), float(e.group == "shown"), float(e.group == "hidden"), float(ctx["shown_on_staff"]),
                  float(ctx["voices_on_staff"] >= 2), float(vb.staff == 2), math.log(len(vb.events)) / 3,
                  float(ctx["aug"]), float(i == 0), float(i == len(vb.events) - 1)]


READ_NAMES = ([f"base {b}" for b in BASES] + ["dotted", "rest", "chord", "beamed", "ratio marked", "2+ voices on staff",
              "staff 2", "log events", "augmented"] + ["conf log(1-p)", "conf p<0.9", "conf p<0.5", "no read event"])


def read_features(vb: VoiceBar, j: int, ctx: dict) -> list[float]:
    e = vb.events[j]
    one = [0.0] * len(BASES); one[base_slot(e.base)] = 1.0
    return one + [float(e.dots > 0), float(e.kind == "rest"), float(e.chord > 0), float(e.beamed),
                  float(e.ratio is not None), float(ctx["voices_on_staff"] >= 2), float(vb.staff == 2),
                  math.log(len(vb.events)) / 3, float(ctx["aug"])] + NO_READ_CONFIDENCE


VOICE_LEVELS = [1, 2, 3, 4, 5]            # one-hot, the last "or more": the share of "other" is not monotone in these
BAR_LEVELS = [2, 3, 4, 5, 6, 7, 8, 9, 10, 11]
OTHER_NAMES = (["2+ voices on staff", "log events", "staff 2", "augmented", "tuplet in bar", "first bar", "last bar",
                "log system events"] + [f"voices in bar {k}" for k in VOICE_LEVELS]
               + [f"most voices in a bar of the system {k}" for k in VOICE_LEVELS] + [f"system's bars {k}" for k in BAR_LEVELS])


def one_hot(value: int, levels: list[int]) -> list[float]:
    """value's level, the first level also taking anything below it and the last anything above."""
    k = min(max(value, levels[0]), levels[-1])
    return [float(k == level) for level in levels]


def other_features(voices_on_staff: int, events: int, staff: int | None, aug: bool, tuplet_in_bar: bool, first: bool,
                   last: bool, system_events: int, voices_in_bar: int, most_voices: int, system_bars: int) -> list[float]:
    """A voice-bar's context for the "other" logistic. Counts as linear features missed their
    shape (one voice in a bar: 5.3% other observed, 0.9% predicted; eleven bars in a system: 85% against 10%)."""
    return ([float(voices_on_staff >= 2), math.log(events) / 3, float(staff == 2), float(aug), float(tuplet_in_bar),
             float(first), float(last), math.log(system_events + 1) / 6] + one_hot(voices_in_bar, VOICE_LEVELS)
            + one_hot(most_voices, VOICE_LEVELS) + one_hot(system_bars, BAR_LEVELS))


# ---- the model ----------------------------------------------------------------------------------------------------

class Softmax:
    """Masked multinomial logistic, SAME the reference class; class weights = family weights + own weights."""

    def __init__(self, n_features: int, lam_family: float, lam_own: float):
        self.d, self.lf, self.lo = n_features + 1, lam_family, lam_own
        self.U = np.zeros((len(FAMILIES), self.d)); self.V = np.zeros((len(OUTCOMES), self.d))
        self.U[:, -1] = -5.0  # start: slips rare

    def weights(self) -> np.ndarray:
        W = np.zeros((len(OUTCOMES), self.d))
        for c, f in FAMILY.items():
            W[c] = self.U[FAMILIES.index(f)] + self.V[c]
        return W

    def logprobs(self, X: np.ndarray, mask: np.ndarray) -> np.ndarray:
        Xb = np.concatenate([X, np.ones((len(X), 1))], 1)
        z = Xb @ self.weights().T
        z = np.where(mask, z, -np.inf)
        return z - np.logaddexp.reduce(z, axis=1, keepdims=True)

    def fit(self, X: np.ndarray, mask: np.ndarray, Y: np.ndarray, w: np.ndarray, iters: int = 200) -> None:
        """Y: class per row; w: row weights (posteriors)."""
        Xt = torch.tensor(np.concatenate([X, np.ones((len(X), 1))], 1), dtype=torch.float64)
        M, Yt, wt = torch.tensor(mask), torch.tensor(Y), torch.tensor(w, dtype=torch.float64)
        U = torch.tensor(self.U, requires_grad=True); V = torch.tensor(self.V, requires_grad=True)
        fam = torch.tensor([FAMILIES.index(FAMILY[c]) if c != SAME else 0 for c in range(len(OUTCOMES))])
        is_slip = torch.tensor([c != SAME for c in range(len(OUTCOMES))], dtype=torch.float64)[:, None]
        opt = torch.optim.LBFGS([U, V], max_iter=iters, line_search_fn="strong_wolfe", tolerance_change=1e-10)
        total = wt.sum()

        def closure():
            opt.zero_grad()
            W = (U[fam] + V) * is_slip
            z = (Xt @ W.T).masked_fill(~M, float("-inf"))
            nll = -(wt * (z.gather(1, Yt[:, None])[:, 0] - torch.logsumexp(z, 1))).sum() / total
            loss = nll + self.lf * (U[:, :-1] ** 2).sum() + self.lo * (V[:, :-1] ** 2).sum() + 1e-6 * (V[:, -1] ** 2).sum()
            loss.backward()
            return loss
        opt.step(closure)
        self.U, self.V = U.detach().numpy(), V.detach().numpy()
        self.V[SAME] = 0.0


class Logistic:
    def __init__(self, n_features: int, lam: float, start: float = -4.0):
        self.w = np.zeros(n_features + 1); self.w[-1] = start; self.lam = lam

    def logp(self, X: np.ndarray) -> np.ndarray:
        """log P(yes) and log P(no) per row."""
        z = np.concatenate([X, np.ones((len(X), 1))], 1) @ self.w
        return -np.logaddexp(0, -z), -np.logaddexp(0, z)

    def fit(self, X: np.ndarray, y: np.ndarray, w: np.ndarray, iters: int = 200) -> None:
        Xt = torch.tensor(np.concatenate([X, np.ones((len(X), 1))], 1), dtype=torch.float64)
        yt, wt = torch.tensor(y, dtype=torch.float64), torch.tensor(w, dtype=torch.float64)
        wv = torch.tensor(self.w, requires_grad=True)
        opt = torch.optim.LBFGS([wv], max_iter=iters, line_search_fn="strong_wolfe", tolerance_change=1e-10)

        def closure():
            opt.zero_grad()
            z = Xt @ wv
            nll = (wt * (torch.nn.functional.softplus(-z) * yt + torch.nn.functional.softplus(z) * (1 - yt))).sum() / wt.sum()
            loss = nll + self.lam * (wv[:-1] ** 2).sum()
            loss.backward()
            return loss
        opt.step(closure)
        self.w = wv.detach().numpy()


@dataclass
class Model:
    out: Softmax
    ins: Logistic
    oth: Logistic
    background: dict
    gap: "GapSlip | None" = None             # fitted apart (fit.gap_slip)
    drop_steps: "DropSteps | None" = None    # fitted apart (fit.drop_steps)

    def bg(self, r: Ev) -> float:
        return self.background.get(r.rhythm(), self.background["_unseen"])


@dataclass(frozen=True)
class GapSlip:
    """The reader writing a voice's drawn events without the invisible time between two of them, every later note
    moved earlier (Problem Review "why the other staff misleads the reader", 6.9-6.10). Rates, not a logistic: held-out
    render labels hold few mid-bar gaps (about 0.2% of voices). Fitted by fit.gap_slip."""
    share: float      # label voices with a gap between two drawn events
    left_out: float   # P(the reading leaves the gap out | the voice has one)
    aligned: float    # P(every note after a true gap starts where a note of another voice of the bar starts)


VALUE_STEPS = ["much shorter", "-2", "-1", "0", "1", "2", "much longer"]


def value_step(base: str, neighbour_base: str) -> str:
    """How a value stands to its neighbour's, in halvings: "1" is twice as long, "-2" a quarter as long."""
    d = round(math.log2(LENGTH[base] / LENGTH[neighbour_base]))
    return str(d) if abs(d) <= 2 else "much longer" if d > 2 else "much shorter"


@dataclass(frozen=True)
class DropSteps:
    """A dropped note's value given where it stood: P(its value step from its neighbour (the event before it, or after
    it at the voice's start) | that neighbour beamed or not), fitted on held-out alignments by fit.drop_steps. A half
    note dropped inside a run of beamed eighths is unlikely; the unigram alone did not know."""
    p: dict           # {"beamed"|"plain": {step: probability}}
