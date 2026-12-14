"""The meter chain: a hidden Markov model over a page's steps in reading order (page.segments: runs of bars of one
meter), one meter state per step.

Where a step starts without a read signature the meter stays with probability 1 - EPSILON (EPSILON a prior: an unprinted change
never happens in the labels). At a bar where a signature is read (weighed by the signature channel,
page.signature_emission) the meter changes from the bar before with probability CHANGE_AT_SIGNATURE (2,213 of 3,118
signatures printed mid-system in training labels changed the bar).
A changed meter is drawn from the meter prior (the labels' bar lengths) less the meter left: drawn uniformly, a change to
15/4 or 13/4 cost what a change to 4 did, and the reader's slips in a bar of 4 read as those. Forward-backward
gives each step's posterior; Viterbi the best path."""
from __future__ import annotations

import numpy as np

EPSILON = 1e-3
CHANGE_AT_SIGNATURE = 2213 / 3118


def transitions(log_meter_prior: np.ndarray, signature_read: bool) -> np.ndarray:
    """log P(M_b = j | M_{b-1} = i): stay with 1 - change; else j in proportion to its prior among the others."""
    change = CHANGE_AT_SIGNATURE if signature_read else EPSILON
    q = np.exp(log_meter_prior)
    t = change * q[None, :] / (1 - q[:, None])
    np.fill_diagonal(t, 1 - change)
    return np.log(t)


def logsumexp(a: np.ndarray, axis: int) -> np.ndarray:
    m = np.max(a, axis=axis, keepdims=True)
    m = np.where(np.isfinite(m), m, 0.0)
    return np.squeeze(m, axis) + np.log(np.sum(np.exp(a - m), axis=axis))


def posteriors(log_init: np.ndarray, log_trans: list[np.ndarray], emit: np.ndarray) -> np.ndarray:
    """Each bar's state posterior (B, S). log_trans[b]: log P(state_b | state_{b-1}) for b >= 1 (log_trans[0] unused);
    emit: log P(bar b's readings | state), -inf where a read signature rules a meter out."""
    B, S = emit.shape
    alpha = np.zeros((B, S)); beta = np.zeros((B, S))
    alpha[0] = log_init + emit[0]
    for b in range(1, B):
        alpha[b] = logsumexp(alpha[b - 1][:, None] + log_trans[b], 0) + emit[b]
    for b in range(B - 2, -1, -1):
        beta[b] = logsumexp(log_trans[b + 1] + (emit[b + 1] + beta[b + 1])[None, :], 1)
    post = alpha + beta
    return np.exp(post - logsumexp(post, 1)[:, None])


def viterbi(log_init: np.ndarray, log_trans: list[np.ndarray], emit: np.ndarray) -> list[int]:
    B, S = emit.shape
    score = log_init + emit[0]; back = np.zeros((B, S), int)
    for b in range(1, B):
        cand = score[:, None] + log_trans[b]
        back[b] = np.argmax(cand, 0)
        score = cand[back[b], np.arange(S)] + emit[b]
    path = [int(np.argmax(score))]
    for b in range(B - 1, 0, -1):
        path.append(int(back[b][path[-1]]))
    return path[::-1]


def log_evidence(log_init: np.ndarray, log_trans: list[np.ndarray], emit: np.ndarray) -> float:
    """log P(all steps' readings): the forward pass summed."""
    alpha = log_init + emit[0]
    for b in range(1, len(emit)):
        alpha = logsumexp(alpha[:, None] + log_trans[b], 0) + emit[b]
    return float(logsumexp(alpha, 0))
