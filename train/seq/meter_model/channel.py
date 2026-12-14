"""The meter's emission: log P(a bar's readings | its meter M), from the reader's slip model (slips.py) and the rhythm
prior of held-out render labels (fit.rhythm_prior).

Per voice of a bar, the true rhythm R is one of a few candidates built from the reading X, each with a known alignment:
X itself; X with one event's value doubled or halved or one dot added or dropped (a value or dot slip undone); X with
a tuplet group the reader marked left plain (tuplet invented undone); X without one read event (an added note undone);
X with one note inserted (a dropped note undone: its rhythm summed over the prior, its place over the voice);
counting's fillings under M (hidden_counting.fillings: hidden groups left unmarked); the beam-group rule's groups
marked (lmx_tuplets.tuplet_candidates, a candidate now, not a rule); and, for a voice short of M, a gap put back between
two drawn events (the gap left out undone, slips.GapSlip). One slip per candidate, as the Solution Review's
candidate table has it; combinations are left to "other". Candidates of the same rhythm are one (the likeliest kept).

    P(X | M) = (1 - P(other)) [ (1 - P(partial)) sum_{R fills M} pi(R) / F(M) P(X | R)
                                + P(partial) [X short of M] pi(X) / S(M) P(X | X) ]  +  P(other) bg(X) / F_typical

pi(R) is the product of R's units' prior (rhythm.units: a tuplet group of equal values is one unit), the share of group
units being the page's theta (Prior.with_group_rate); F(M) the probability that such a run ends exactly at M, so
pi(R)/F(M) is P(R | R fills M); S(M) the same summed below M (a partial voice). P(X | R) is the slip model's probability along the
candidate's alignment (one path, not the sum over alignments: the candidates differ from X in one place). An "other"
voice (the slip model's class: a voice that fails for reasons no slip explains) has the reading's own rhythm frequencies and
no meter. A measure rest, an empty voice or a voice of forwards alone says nothing about the meter."""
from __future__ import annotations

import json, math
from dataclasses import dataclass, replace
from fractions import Fraction
from pathlib import Path

import numpy as np

from ..hidden_counting import RATIO_TOKEN, fillings, timed_notes
from ..lmx_tuplets import measures_of, tuplet_candidates
from .events import Ev, VoiceBar, voice_bars
from .meters import Meter
from .rhythm import LONGEST, TICKS, duration, ev_duration, group_member_kinds, is_group, unit_duration, units
from .slips import (DOT_ADD, DOT_DROP, DROP, HALF, NO_READ_CONFIDENCE, SAME, T_INVENT, T_UNMARK, X2, Model, eligible,
                    label_features, other_features, read_features, value_step)
from .timing import Timing, in_bar, layout, timings

BASE_ORDER = ["whole", "half", "quarter", "eighth", "16th", "32nd", "64th"]


@dataclass(frozen=True)
class Rhythm:
    """A rhythm as the prior sees it: its units in order (rhythm.units) and its group members' kinds."""
    units: tuple
    member_kinds: tuple

    @property
    def groups(self) -> int:
        return sum(map(is_group, self.units))


# "Other" voice-bars are mostly the reader's voices disagreeing with the label's (3,578 of 5,131 on held-out renders: the bar's
# voice count differs), not mangled rhythm: on held-out renders 974 of 1,252 read voices in bars whose voice count
# differs, and 351 of 558 in systems whose bar count differs, still sum to the bar (1,325 of 1,810). Charged as
# unrelated to the meter, a right voice cost only log p_other under a wrong meter, cheaper than any slip.
OTHER_FILLS_BAR = 1325 / 1810

SUCCESSOR_SMOOTHING = 5.0   # pseudo-counts pulling each unit's successors toward the unigram


@dataclass
class ClassChain:
    """One meter class's chain over units (fit.rhythm_prior), with a group share in force, and its renewal sums."""
    start0: np.ndarray     # the first unit's distribution, group share p0
    step0: np.ndarray      # successors' distribution per unit, group share p0
    log_start: np.ndarray = None
    log_step: np.ndarray = None
    log_f: np.ndarray = None       # log F(t) per tick: a run of units ends exactly at t
    log_s: np.ndarray = None       # log S(t): F summed over 0 < t' < t
    log_f_typical: float = 0.0     # mean log F over the class's meters: the "other" voice's stand-in for a bar


@dataclass
class Prior:
    """The rhythm prior: per meter class (simple, compound: meters.Meter), a first-order Markov chain over units, with a
    share theta of tuplet-group units in force (the page's: one share for both classes, each class's own group rate
    scaled by theta / p0); F(t) per class."""
    vocab: dict            # unit -> index (both classes)
    chains: dict           # compound (bool) -> ClassChain
    group: np.ndarray      # whether each unit is a tuplet group
    ticks: np.ndarray      # each unit's length in ticks (0: not a whole number of ticks, left out of F)
    pi0: dict              # the pooled unigram, for a dropped note's rhythm
    log_member_kind: dict  # log P(kind) of an event inside a tuplet group
    pi_unseen: float
    p0: float
    alpha: float           # spread of the group share between scores (beta-binomial)
    partial: dict          # P(voice short of the bar) by position: first, inner, last
    meters: dict           # str(Meter) -> share of the labels' bars
    theta: float = 0.0     # the group share in force

    @classmethod
    def load(cls, path: Path) -> "Prior":
        d = json.loads(path.read_text())
        names = sorted(set(d["pi"]) | {u for c in d["classes"].values() for u in c["pi"]})
        vocab = {u: i for i, u in enumerate(names)}
        chains = {}
        for name, c in d["classes"].items():
            uni = class_unigram(c, d["pi"], d["pi_unseen"], names)
            starts = np.zeros(len(names)); step = np.zeros((len(names), len(names)))
            for u, n in c["start counts"].items():
                starts[vocab[u]] = n
            for u, row in c["successor counts"].items():
                for v, n in row.items():
                    step[vocab[u], vocab[v]] = n
            smooth = lambda counts: (counts + SUCCESSOR_SMOOTHING * uni) / (counts.sum(-1, keepdims=True) + SUCCESSOR_SMOOTHING)
            chains[name == "compound"] = ClassChain(smooth(starts), smooth(step))
        ticks = []
        for u in names:
            t = unit_duration(u) * TICKS
            ticks.append(int(t) if t.denominator == 1 and t <= LONGEST * TICKS else 0)
        kinds = d["group member kinds"]
        member = {k: math.log((n + 1) / (sum(kinds.values()) + len(kinds))) for k, n in kinds.items()}
        bare = cls(vocab, chains, np.array([is_group(u) for u in names]), np.array(ticks), d["pi"], member,
                   d["pi_unseen"], d["group share p0"], d["group share alpha"], d["partial"], d["meters"])
        return bare.with_group_rate(d["group share p0"])

    def rescaled(self, theta: float) -> "Prior":
        """The chains with group units rescaled by theta / p0 in each class (each distribution renormalised); F is left
        as it was (with_group_rate computes it)."""
        scale = np.where(self.group, theta / self.p0, (1 - theta) / (1 - self.p0))
        chains = {}
        for compound, c in self.chains.items():
            start = c.start0 * scale; start /= start.sum()
            step = c.step0 * scale[None, :]; step /= step.sum(1, keepdims=True)
            chains[compound] = replace(c, log_start=np.log(start), log_step=np.log(step))
        return replace(self, theta=theta, chains=chains)

    def with_group_rate(self, theta: float) -> "Prior":
        """The prior rescaled to the group share theta, and F."""
        out = self.rescaled(theta)
        for compound, c in out.chains.items():
            f = markov_renewal(np.exp(c.log_start), np.exp(c.log_step), self.ticks)
            s = np.concatenate([[0.0], np.cumsum(f)[:-1] - f[0]])  # S[k] = sum_{0<j<k} F[j]
            with np.errstate(divide="ignore"):
                log_f, log_s = np.log(f), np.log(s)
            lengths = [Meter.parse(m).length for m in self.meters if Meter.parse(m).compound == compound]
            typical = float(np.mean([log_f[int(m * TICKS)] for m in lengths if m <= LONGEST]))
            out.chains[compound] = replace(c, log_f=log_f, log_s=log_s, log_f_typical=typical)
        return out

    def page_group_rate(self, groups: float, units_seen: float) -> float:
        """The posterior mean of a page's group share after seeing (an expected number of) groups among its units."""
        return (self.alpha * self.p0 + groups) / (self.alpha + units_seen)

    @staticmethod
    def units(events: list[Ev]) -> Rhythm:
        return Rhythm(tuple(units(events)), tuple(group_member_kinds(events)))

    def fits(self, meter: Meter) -> bool:
        return meter.length * TICKS < len(self.chains[meter.compound].log_f)

    def log_F(self, meter: Meter) -> float:
        return float(self.chains[meter.compound].log_f[int(meter.length * TICKS)])

    def log_S(self, meter: Meter) -> float:
        return float(self.chains[meter.compound].log_s[int(meter.length * TICKS)])

    def log_f_typical(self, compound: bool) -> float:
        return self.chains[compound].log_f_typical

    def log_pi(self, rhythm: Rhythm, compound: bool) -> float:
        """log P(rhythm) under the meter class's chain, and each group member's kind (a unit or kind the labels never
        hold costs the unigram's floor). Summed over the kinds, the members' term is 1, so F needs no change."""
        c = self.chains[compound]
        idx = [self.vocab.get(u) for u in rhythm.units]
        out = c.log_start[idx[0]] if idx and idx[0] is not None else math.log(self.pi_unseen)
        for a, b in zip(idx, idx[1:]):
            out += c.log_step[a, b] if a is not None and b is not None else math.log(self.pi_unseen)
        return float(out) + sum(self.log_member_kind.get(k, math.log(self.pi_unseen)) for k in rhythm.member_kinds)

    def drop_rhythms(self) -> "DropRhythms":
        return DropRhythms(self.pi0)


class DropRhythms:
    """Plain rhythms a dropped note could have had, by duration: (kind, base, dots, log unigram); and the unigram's mass
    per value step from a neighbour's value, to share a DropSteps probability among the rhythms of that step."""

    def __init__(self, pi0: dict):
        self.by_length: dict[Fraction, list] = {}
        for key, p in pi0.items():
            kind, base, dots, ratio = key.split()
            if kind != "group" and ratio == "-" and base in BASE_ORDER:
                self.by_length.setdefault(duration(base, int(dots), None), []).append((kind, base, int(dots), math.log(p)))
        self.step_masses: dict[str, dict[str, float]] = {}

    def step_mass(self, neighbour_base: str) -> dict[str, float]:
        if neighbour_base not in self.step_masses:
            mass: dict[str, float] = {}
            for rhythms in self.by_length.values():
                for _, base, _, lp in rhythms:
                    step = value_step(base, neighbour_base)
                    mass[step] = mass.get(step, 0.0) + math.exp(lp)
            self.step_masses[neighbour_base] = mass
        return self.step_masses[neighbour_base]


def class_unigram(cls: dict, pooled: dict, pi_unseen: float, names: list[str]) -> np.ndarray:
    """A meter class's unigram backed off to the pooled one (Witten-Bell: the class keeps n / (n + types) of its mass,
    its count of units over units plus distinct units). A unit the class's labels never hold, but the other class's
    do, costs the pooled share, not the floor: half B's compound labels hold one tuplet group in 14013 units."""
    n, types = cls["units"], len(cls["pi"])
    keep = n / (n + types)
    pooled_p = np.array([pooled.get(u, pi_unseen) for u in names]); pooled_p /= pooled_p.sum()
    uni = keep * np.array([cls["pi"].get(u, 0.0) for u in names]) + (1 - keep) * pooled_p
    return uni / uni.sum()


def markov_renewal(start: np.ndarray, step: np.ndarray, ticks: np.ndarray) -> np.ndarray:
    """F[k]: probability that a run of units from the chain (start, step) ends exactly at tick k. g[k, v] is that
    probability with v the last unit; units of one length are advanced together."""
    n = LONGEST * TICKS + 1
    g = np.zeros((n, len(start)))
    by_length = {}
    for v, t in enumerate(ticks):
        if t:
            by_length.setdefault(int(t), []).append(v)
    by_length = {t: np.array(vs) for t, vs in by_length.items()}
    for t, vs in by_length.items():
        g[t, vs] += start[vs]
    reached = np.zeros(n, bool); reached[[t for t in by_length]] = True
    for k in range(1, n):
        for t, vs in by_length.items():
            if t < k and reached[k - t]:
                g[k, vs] += g[k - t] @ step[:, vs]
                reached[k] = True
    return g.sum(1)


def logsumexp(xs) -> float:
    xs = [x for x in xs if x > -math.inf]
    if not xs:
        return -math.inf
    m = max(xs)
    return m + math.log(sum(math.exp(x - m) for x in xs))


# Slips whose undoing can be written out: the pitch of a dropped note is unknown, and an added one, a partial voice or
# an "other" voice leaves the voice as read (Solution Review, candidate table).
WRITABLE = {"none", "value x2", "value /2", "dot added", "dot dropped", "tuplet invented", "tuplet not marked (counting)",
            "beam groups marked", "gap left out"}


@dataclass
class Candidate:
    """A true rhythm R built from the reading: its length, log P(X | R), its prior units, the slip it undoes, and its
    events (with a gap of `gap` put back before event gap_at, for a gap left out)."""
    total: Fraction
    log_channel: float
    units: Rhythm
    slip: str
    events: tuple
    gap_at: int | None = None
    gap: Fraction = Fraction(0)


@dataclass
class Part:
    """One explanation of a voice under a meter: its log probability, the slip, its prior units, and the rhythm it
    writes (None where the voice stays as read: a slip that cannot be written, or "other")."""
    log_p: float
    slip: str
    units: Rhythm
    candidate: Candidate | None


@dataclass
class Explained:
    """log P(X | M), and the explanation carrying most of it with its prior units (for the page's group share)."""
    log_likelihood: float
    why: str
    units: Rhythm


class VoiceChannel:
    """One read voice-bar's candidates and their slip-model scores; log P(X | M) for any meter."""

    def __init__(self, model: Model, prior: Prior, vb: VoiceBar, ctx: dict, voice, tokens: list[str],
                 p_other: float, position: str, timing: Timing, other_onsets: set):
        self.model, self.prior, self.vb, self.ctx = model, prior, vb, ctx   # prior: for its pi0 units only
        self.timing, self.other_onsets = timing, other_onsets
        self.fillings_by_meter: dict[Fraction, list[Candidate]] = {}
        self.voice, self.tokens, self.position = voice, tokens, position
        self.p_other = p_other
        ev = vb.events
        self.total = vb.total
        self.lx = np.array([label_features(vb, i, ctx) for i in range(len(ev))])
        self.cm = np.tile(NO_READ_CONFIDENCE, (len(ev), 1))
        self.out = model.out.logprobs(np.concatenate([self.lx, self.cm], 1), np.array([eligible(e) for e in ev]))
        rx = np.array([read_features(vb, j, ctx) for j in range(len(ev))])
        self.ins_yes, self.ins_no = model.ins.logp(rx)
        self.log_bg = [math.log(model.bg(e)) for e in ev]
        self.base = float(self.out[:, SAME].sum() + self.ins_no.sum())
        self.units_x = prior.units(ev)
        self.reading = Candidate(self.total, self.base, self.units_x, "none", tuple(ev))
        self.candidates = [self.reading] + self.one_slip_candidates()

    def candidate(self, events: list[Ev], log_channel: float, slip: str) -> Candidate:
        """R from its events: its length (with the voice's forwards) and prior."""
        skipped = self.total - sum((ev_duration(e) for e in self.vb.events), Fraction(0))
        return Candidate(skipped + sum((ev_duration(e) for e in events), Fraction(0)), log_channel,
                         self.prior.units(events), slip, tuple(events))

    def layout(self, c: Candidate) -> tuple:
        """The candidate's drawn events at their onsets (timing.layout), the reading's invisible time kept."""
        return layout(list(c.events), self.timing, c.gap_at, c.gap)

    # ---- candidates ---------------------------------------------------------------------------------------------

    def outcome_logp(self, i: int, label: Ev, outcome: int) -> float:
        """log P(outcome) for label event `label` standing at reading position i (its own features)."""
        events = list(self.vb.events); events[i] = label
        x = np.concatenate([label_features(VoiceBar(events, self.vb.staff, self.total), i, self.ctx), self.cm[i]])
        return float(self.model.out.logprobs(x[None], eligible(label)[None])[0, outcome])

    def one_slip_candidates(self) -> list[Candidate]:
        ev, out = self.vb.events, []
        for i, x in enumerate(ev):
            rest_of = self.base - self.out[i, SAME]
            for label, outcome, slip in self.value_and_dot_labels(x):
                out.append(self.candidate(ev[:i] + [label] + ev[i + 1:], rest_of + self.outcome_logp(i, label, outcome), slip))
            # an added read event undone: it is no label event, and it was added
            out.append(self.candidate(ev[:i] + ev[i + 1:], rest_of - self.ins_no[i] + self.ins_yes[i] + self.log_bg[i],
                                      "note added"))
        out += self.invented_group_candidates() + self.beam_group_candidates()
        return out

    def beam_group_candidates(self) -> list[Candidate]:
        """The beam-group rule's tuplets (every beam group of 3, 5 or 6 equal plain notes, or its inner groups) marked
        hidden: the reader left them unmarked."""
        groups = tuplet_candidates(self.voice)
        index = {e.at: k for k, e in enumerate(self.vb.events)}
        runs = []
        for notes, token, _ in groups:
            ks = sorted(index[n.duration_at] for n in notes if n.advances and n.duration_at in index)
            if ks:
                runs.append((range(ks[0], ks[-1] + 1), token))
        if not runs:
            return []
        label = list(self.vb.events)
        for run, token in runs:
            for k in run:
                label[k] = Ev(**{**label[k].__dict__, "ratio": token, "group": "hidden"})
        logc = self.base + sum(self.group_slip(label, run, T_UNMARK) - self.base for run, _ in runs)
        return [self.candidate(label, logc, "beam groups marked")]

    @staticmethod
    def value_and_dot_labels(x: Ev) -> list[tuple[Ev, int, str]]:
        """Labels that the reading x is one value or dot slip away from: (label, outcome as the slip model names it, slip)."""
        out = []
        if x.base in BASE_ORDER:
            k = BASE_ORDER.index(x.base)
            if k + 1 < len(BASE_ORDER):   # read twice the label's value
                out.append((Ev(**{**x.__dict__, "base": BASE_ORDER[k + 1]}), X2, "value x2"))
            if k > 0:                     # read half the label's value
                out.append((Ev(**{**x.__dict__, "base": BASE_ORDER[k - 1]}), HALF, "value /2"))
        if x.dots:
            out.append((Ev(**{**x.__dict__, "dots": x.dots - 1}), DOT_ADD, "dot added"))
        if x.dots < 2:
            out.append((Ev(**{**x.__dict__, "dots": x.dots + 1}), DOT_DROP, "dot dropped"))
        return out

    def group_slip(self, label_events: list[Ev], run: range, outcome: int) -> float:
        """log P(X | R) for R = label_events, which differ from the reading by a tuplet mark on the run: the slip
        is charged once, at the run's first event; the run's other events follow it. The reader leaves or marks a group
        whole: of 713 held-out voice-bars with "tuplet not marked", 479 hold a multiple of 3 or 5 such events and 95
        one or two (mixed-value groups among them); charged per event, a hidden triplet group cost three slips."""
        first = run[0]
        logc = self.base - sum(self.out[k, SAME] for k in run) + self.outcome_logp(first, label_events[first], outcome)
        if outcome == T_INVENT:   # the ratio the reader wrote is scored by its frequency among read events
            logc += self.log_bg[first]
        return logc

    def invented_group_candidates(self) -> list[Candidate]:
        """Each run of read events marked with one ratio, read as plain: a tuplet the reader invented, undone."""
        ev, out, i = self.vb.events, [], 0
        while i < len(ev):
            if ev[i].ratio is None:
                i += 1
                continue
            j = i
            while j < len(ev) and ev[j].ratio == ev[i].ratio:
                j += 1
            label = ev[:i] + [Ev(**{**e.__dict__, "ratio": None, "group": "none"}) for e in ev[i:j]] + ev[j:]
            out.append(self.candidate(label, self.group_slip(label, range(i, j), T_INVENT), "tuplet invented"))
            i = j
        return out

    def dropped_note(self, gap: Fraction, drops: DropRhythms) -> float:
        """log [ sum over a note or rest of length gap, and over the voice's n+1 places, of P(it | where it stood)
        P(dropped) ], without pi(X) and the base; -inf if no plain rhythm has that length. P(it | where) is the
        DropSteps probability of its value step from its neighbour (the event before the place, or after it at the
        voice's start), by whether that neighbour is beamed, shared among the unigram's rhythms of that step."""
        ev, n = self.vb.events, len(self.vb.events)
        rhythms = drops.by_length.get(gap, [])
        if not rhythms:
            return -math.inf
        log_dropped = []
        for kind, base, dots, lp in rhythms:
            label = Ev(kind, base, dots, None, False, 0, "none", self.vb.staff, -1)
            x = np.concatenate([label_features(VoiceBar(ev + [label], self.vb.staff, self.total), n, self.ctx),
                                NO_READ_CONFIDENCE])
            log_dropped.append(float(self.model.out.logprobs(x[None], eligible(label)[None])[0, DROP]))
        terms = []
        for place in range(n + 1):
            neighbour = ev[place - 1] if place else ev[0]
            steps = self.model.drop_steps.p["beamed" if neighbour.beamed else "plain"]
            mass = drops.step_mass(neighbour.base)
            for (_, base, _, lp), ld in zip(rhythms, log_dropped):
                step = value_step(base, neighbour.base)
                terms.append(math.log(steps[step]) + lp - math.log(mass[step]) + ld)
        return logsumexp(terms)

    def marked_groups_kept(self, meter: Meter, prior: "Prior", drops: "DropRhythms") -> float:
        """E[the reader's marked groups that are true | X, M = meter]: each explanation's posterior share times the
        marked groups it keeps (an explanation that unmarks a run keeps fewer; counting's added groups are not marks)."""
        parts = [p for p in self.parts(meter, prior, drops) if p.log_p > -math.inf]
        if not parts:
            return 0.0
        top = max(p.log_p for p in parts)
        weights = [math.exp(p.log_p - top) for p in parts]
        kept = [min(p.units.groups, self.units_x.groups) for p in parts]
        return sum(w * k for w, k in zip(weights, kept)) / sum(weights)

    def counting_fillings(self, meter: Fraction) -> list[Candidate]:
        """Counting's fillings under the meter, each a candidate whose filled runs the reader left unmarked."""
        if meter not in self.fillings_by_meter:
            self.fillings_by_meter[meter] = self.fillings_under(meter)
        return self.fillings_by_meter[meter]

    def fillings_under(self, meter: Fraction) -> list[Candidate]:
        timed = timed_notes(self.voice, self.tokens)
        if timed is None or len(timed) != len(self.vb.events):
            return []
        found, _ = fillings(timed, Fraction(0), meter)
        out = []
        for runs in found:
            label = list(self.vb.events)
            for first, size in runs:
                for k in range(first, first + size):
                    label[k] = Ev(**{**label[k].__dict__, "ratio": RATIO_TOKEN[size], "group": "hidden"})
            logc = self.base + sum(self.group_slip(label, range(first, first + size), T_UNMARK) - self.base
                                   for first, size in runs)
            out.append(self.candidate(label, logc, "tuplet not marked (counting)"))
        return out

    def gap_candidates(self, gap: Fraction) -> list[tuple[Candidate, float]]:
        """The reading with a gap put back before each drawn event after its first drawn one, each with log P(that
        place | a gap of that length): GapSlip.aligned shared among the places whose later notes all start where
        another voice's note does, the rest among the others."""
        drawn = [k for k, shown in enumerate(self.timing.drawn) if shown]
        places = []
        for k in drawn[1:]:
            c = replace(self.reading, total=self.total + gap, slip="gap left out", gap_at=k, gap=gap)
            later = [self.timing.start + o for o, *_ in self.layout(c)][drawn.index(k):]
            places.append((c, all(o in self.other_onsets for o in later)))
        n_aligned = sum(a for _, a in places)
        share = {True: self.model.gap.aligned, False: 1 - self.model.gap.aligned}
        count = {True: n_aligned, False: len(places) - n_aligned}
        return [(c, math.log(share[a] / count[a])) for c, a in places]

    # ---- the emission -------------------------------------------------------------------------------------------

    def parts(self, meter: Meter, prior: Prior, drops: DropRhythms) -> list[Part]:
        """Every explanation of the voice under M = meter, the prior in force (its group share, the meter's class)."""
        if not prior.fits(meter):
            return [Part(-math.inf, "longer than the prior's bars", self.units_x, None)]
        bar, cls = meter.length, meter.compound
        log_f = prior.log_F(meter)
        pi_x = prior.log_pi(self.units_x, cls)
        full_ok = math.log1p(-self.p_other) + math.log1p(-prior.partial[self.position])
        fills = [c for c in self.candidates if c.total == bar]
        if self.total > bar:
            fills += self.counting_fillings(bar)
        parts = [Part(full_ok + c.log_channel + prior.log_pi(c.units, cls) - log_f, c.slip, c.units,
                      c if c.slip in WRITABLE else None) for c in fills]
        if self.total < bar:
            short = math.log1p(-self.p_other) + self.base + pi_x - prior.log_S(meter)
            parts.append(Part(full_ok + self.base + pi_x + self.dropped_note(bar - self.total, drops) - log_f,
                              "note dropped", self.units_x, None))
            parts.append(Part(short + math.log(prior.partial[self.position]), "partial", self.units_x, None))
            gap = self.model.gap
            parts += [Part(short + math.log(gap.share * gap.left_out) + log_place, "gap left out", self.units_x, c)
                      for c, log_place in self.gap_candidates(bar - self.total)]
        if self.total == bar:
            parts.append(Part(math.log(self.p_other * OTHER_FILLS_BAR) + pi_x - log_f, "other, fills the bar",
                              self.units_x, None))
        parts.append(Part(math.log(self.p_other * (1 - OTHER_FILLS_BAR)) + sum(self.log_bg) - prior.log_f_typical(cls),
                          "other", self.units_x, None))
        return one_per_rhythm(parts, self.layout)

    def log_likelihood(self, meter: Meter, prior: Prior, drops: DropRhythms) -> Explained:
        """log P(X | M = meter), and the explanation carrying most of it."""
        parts = self.parts(meter, prior, drops)
        best = max(parts, key=lambda p: p.log_p)
        return Explained(logsumexp([p.log_p for p in parts]), best.slip, best.units)


def one_per_rhythm(parts: list[Part], layout_of) -> list[Part]:
    """The parts with one per written rhythm (the likeliest): the beam-group rule and counting can propose the same."""
    best: dict = {}
    for p in parts:
        key = layout_of(p.candidate) if p.candidate else ("as read", p.slip, id(p))
        if key not in best or p.log_p > best[key].log_p:
            best[key] = p
    return list(best.values())


def page_voices(model: Model, prior: Prior, systems: list[str]):
    """Every read voice-bar of a page with its channel, per bar in page order: (system, measure in system, voices)."""
    for s, lmx in enumerate(systems):
        tokens = lmx.split()
        rows, _ = voice_bars(lmx)
        timing_rows = timings(lmx)
        measures = measures_of(tokens)
        system_events = sum(len(v.events) for row in rows for v in row)
        most = max((len(row) for row in rows), default=0)
        for b, (row, measure, timing_row) in enumerate(zip(rows, measures, timing_rows)):
            voices = [v for v in measure if v.notes or v.skipped]   # events.voice_bars keeps these, in this order
            assert len(voices) == len(row) == len(timing_row)
            onsets = [in_bar(layout(vb.events, t), t) for vb, t in zip(row, timing_row)]
            tuplet_in_bar = any(e.ratio for v in row for e in v.events)
            out = []
            for i, (vb, voice, timing) in enumerate(zip(row, voices, timing_row)):
                if vb.measure_rest or not vb.events:
                    continue
                others = set().union(*(o for j, o in enumerate(onsets) if j != i)) | {Fraction(0)}
                on_staff = [v for v in row if v.staff == vb.staff]
                ctx = {"aug": False, "voices_on_staff": len(on_staff),
                       "shown_on_staff": any(e.group == "shown" for v in on_staff for e in v.events)}
                ox = other_features(len(on_staff), len(vb.events), vb.staff, False, tuplet_in_bar, b == 0,
                                    b == len(rows) - 1, system_events, len(row), most, len(rows))
                p_other = math.exp(model.oth.logp(np.array([ox]))[0][0])
                position = "first" if b == 0 else "last" if b == len(rows) - 1 else "inner"
                out.append(VoiceChannel(model, prior, vb, ctx, voice, tokens, p_other, position, timing, others))
            yield s, b, out
