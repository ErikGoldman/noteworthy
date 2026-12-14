"""Rhythm-level alignments of a label's voice-bars to the reader's, for the slip model's EM (fit.py): pairs of voice-bars
(or why a pair is "other"), each pair's lattice of match, drop and add moves, its forward-backward posteriors and its
best path."""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass

import numpy as np

from .events import VoiceBar, voice_bars
from .slips import (DROP, NO_READ_CONFIDENCE, SUBST, T_INVENT, T_RATIO, VALUE_OTHER_SHARE, VOTHER, Model, eligible,
                    label_features, other_features, outcome, read_features)


@dataclass
class Pair:
    """One label voice-bar and its reading's, aligned (other is None) or not (other: why)."""
    unit: str            # score or song: the cross-validation unit
    look: str
    key: str
    lab: VoiceBar
    red: VoiceBar | None
    ctx: dict
    other: str | None
    other_x: list[float]


def pairs_of(unit: str, look: str, key: str, label: str, read: str) -> tuple[list[Pair], Counter]:
    """A system's voice-bars, paired; counts of what was left out and why."""
    c = Counter()
    lab, _ = voice_bars(label)
    try:
        red, _ = voice_bars(read)
    except Exception:  # noqa: BLE001  an unparseable reading: every voice-bar "other", counted
        red = None
    out = []
    system_other = None if red is not None and len(lab) == len(red) else "system's bar count differs"
    aug = look == "aug"
    system_events = sum(len(v.events) for row in lab for v in row)
    most_voices = max((len(row) for row in lab), default=0)
    for b, lvoices in enumerate(lab):
        rvoices = red[b] if system_other is None else None
        bar_other = system_other or (None if len(lvoices) == len(rvoices) else "bar's voice count differs")
        tuplet_in_bar = any(e.ratio for v in lvoices for e in v.events)
        for k, lv in enumerate(lvoices):
            if not lv.events:
                continue
            on_staff = [v for v in lvoices if v.staff == lv.staff]
            ctx = {"aug": aug, "voices_on_staff": len(on_staff),
                   "shown_on_staff": any(e.group == "shown" for v in on_staff for e in v.events)}
            other_x = other_features(len(on_staff), len(lv.events), lv.staff, aug, tuplet_in_bar, b == 0, b == len(lab) - 1,
                                     system_events, len(lvoices), most_voices, len(lab))
            rv = rvoices[k] if bar_other is None else None
            why = bar_other or (None if rv.staff == lv.staff or rv.staff is None else "paired voice on another staff")
            if why is None and not rv.events:
                why = "read voice holds no note or rest"
            out.append(Pair(unit, look, f"{key}#{b}.{k}", lv, rv if why is None else None, ctx, why, other_x))
            c["voice-bars"] += 1
            if why:
                c["other: " + why] += 1
    return out, c


def background_of(pairs: list[Pair]) -> dict:
    c = Counter(e.rhythm() for p in pairs if p.red for e in p.red.events)
    n = sum(c.values()) + 1
    out = {k: v / n for k, v in c.items()}
    out["_unseen"] = 1 / n
    return out


# ---- alignment ----------------------------------------------------------------------------------------------------

@dataclass
class Lattice:
    """A pair's per-edge quantities: features and outcome per match/drop edge, read-event features."""
    lx: np.ndarray        # (n, Fl) label features without the read confidence
    cm: np.ndarray        # (m + 1, 4) the read confidence inputs per read event and "none" (slips.NO_READ_CONFIDENCE)
    mask: np.ndarray      # (n, C)
    typ: np.ndarray       # (n, m) outcome of each match
    emit: np.ndarray      # (n, m) log emission of the read event under that outcome
    rx: np.ndarray        # (m, Fr)
    bg: np.ndarray        # (m,) log background of each read event


def lattice(p: Pair, model: Model) -> Lattice:
    n, m = len(p.lab.events), len(p.red.events)
    lx = np.array([label_features(p.lab, i, p.ctx) for i in range(n)])
    cm = np.tile(NO_READ_CONFIDENCE, (m + 1, 1))
    mask = np.array([eligible(e) for e in p.lab.events])
    typ = np.array([[outcome(l, r) for r in p.red.events] for l in p.lab.events]).reshape(n, m)
    bg = np.log([model.bg(r) for r in p.red.events])
    emit = np.zeros((n, m))
    for i in range(n):
        for j in range(m):
            t = typ[i, j]
            emit[i, j] = (bg[j] if t in (T_INVENT, T_RATIO, SUBST) else math.log(VALUE_OTHER_SHARE) if t == VOTHER else 0.0)
    rx = np.array([read_features(p.red, j, p.ctx) for j in range(m)])
    return Lattice(lx, cm, mask, typ, emit, rx, bg)


def drop_conf_index(j: int, m: int) -> int:
    """The read event whose confidence a drop between read events j-1 and j sees: the next one, else the last."""
    return j if j < m else m - 1


def edge_logprobs(lt: Lattice, model: Model):
    """log P(outcome) for every (label event, read event) match edge (n, m, C) and every drop edge (n, m+1, C)."""
    n, m = lt.typ.shape
    X = np.concatenate([np.repeat(lt.lx, m, 0), np.tile(lt.cm[:m], (n, 1))], 1)
    match = model.out.logprobs(X, np.repeat(lt.mask, m, 0)).reshape(n, m, -1)
    di = [drop_conf_index(j, m) for j in range(m + 1)]
    Xd = np.concatenate([np.repeat(lt.lx, m + 1, 0), np.tile(lt.cm[di], (n, 1))], 1)
    drop = model.out.logprobs(Xd, np.repeat(lt.mask, m + 1, 0)).reshape(n, m + 1, -1)
    ins_yes, ins_no = model.ins.logp(lt.rx)
    return match, drop, ins_yes, ins_no


def forward_backward(lt: Lattice, model: Model):
    """Posteriors of match (n, m), drop (n, m+1: drop of i with j read events consumed) and add (m+1? no: (n+1, m))
    moves, and the log-likelihood."""
    n, m = lt.typ.shape
    match, drop, ins_yes, ins_no = edge_logprobs(lt, model)
    sM = match[np.arange(n)[:, None], np.arange(m)[None], lt.typ] + lt.emit + ins_no[None, :]   # (n, m)
    sD = drop[:, :, DROP]                                                                     # (n, m+1)
    sI = ins_yes + lt.bg                                                                     # (m,)
    NEG = -np.inf
    a = np.full((n + 1, m + 1), NEG); a[0, 0] = 0.0
    for i in range(n + 1):
        for j in range(m + 1):
            if i == 0 and j == 0:
                continue
            terms = []
            if i and j: terms.append(a[i - 1, j - 1] + sM[i - 1, j - 1])
            if i: terms.append(a[i - 1, j] + sD[i - 1, j])
            if j: terms.append(a[i, j - 1] + sI[j - 1])
            a[i, j] = np.logaddexp.reduce(terms)
    bt = np.full((n + 1, m + 1), NEG); bt[n, m] = 0.0
    for i in range(n, -1, -1):
        for j in range(m, -1, -1):
            if i == n and j == m:
                continue
            terms = []
            if i < n and j < m: terms.append(bt[i + 1, j + 1] + sM[i, j])
            if i < n: terms.append(bt[i + 1, j] + sD[i, j])
            if j < m: terms.append(bt[i, j + 1] + sI[j])
            bt[i, j] = np.logaddexp.reduce(terms)
    Z = a[n, m]
    pM = np.exp(a[:-1, :-1] + sM + bt[1:, 1:] - Z)            # match of label i-1.. : a[i,j] + s + b[i+1,j+1]
    pD = np.exp(a[:-1, :] + sD + bt[1:, :] - Z)                # (n, m+1)
    pI = np.exp(a[:, :-1] + sI[None, :] + bt[:, 1:] - Z)       # (n+1, m)
    return pM, pD, pI.sum(0), Z, (match, drop)


def viterbi(lt: Lattice, model: Model) -> list[tuple]:
    """The best alignment: ("M", i, j), ("D", i, j) (j: the read event its confidence comes from), ("I", j)."""
    n, m = lt.typ.shape
    match, drop, ins_yes, ins_no = edge_logprobs(lt, model)
    sM = match[np.arange(n)[:, None], np.arange(m)[None], lt.typ] + lt.emit + ins_no[None, :]
    sD, sI = drop[:, :, DROP], ins_yes + lt.bg
    a = np.full((n + 1, m + 1), -np.inf); a[0, 0] = 0.0; back = {}
    for i in range(n + 1):
        for j in range(m + 1):
            if i == 0 and j == 0:
                continue
            best = (-np.inf, None)
            if i and j and a[i - 1, j - 1] + sM[i - 1, j - 1] > best[0]: best = (a[i - 1, j - 1] + sM[i - 1, j - 1], "M")
            if i and a[i - 1, j] + sD[i - 1, j] > best[0]: best = (a[i - 1, j] + sD[i - 1, j], "D")
            if j and a[i, j - 1] + sI[j - 1] > best[0]: best = (a[i, j - 1] + sI[j - 1], "I")
            a[i, j], back[i, j] = best
    path, i, j = [], n, m
    while i or j:
        move = back[i, j]
        if move == "M": path.append(("M", i - 1, j - 1)); i, j = i - 1, j - 1
        elif move == "D": path.append(("D", i - 1, j)); i -= 1
        else: path.append(("I", j - 1)); j -= 1
    return path[::-1]
