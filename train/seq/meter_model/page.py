"""The meter of a page's bars from its readings, and the bars counting is given where the meter is sure.

The chain (chain.py) runs over the page's segments, each a run of bars of one meter, with each voice's emission
(channel.py) and each read signature's (the signature channel), starting from the meter the page before ended on where
the page follows it in the same source. Per system, the chain's commonest bar on its best path replaces the bar
counting would use without it (todays_bars) only where the two differ and the chain's mean posterior of its bar over
the system's measures is at least THRESHOLD; the system then takes the path's bar measure by measure, signatures
included. Elsewhere the system keeps today's bars."""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction

import numpy as np

from ..lmx_tuplets import ALL_RULES, bar_at_end, bars_in_force, measure_spans, measures_of, with_page_rules
from . import chain
from .channel import Prior, page_voices
from .meters import COMPOUND_LENGTHS, Meter, written_meter
from .params import MeterParams

# The voices' summed evidence is raised to this power: they slip together (one misread value repeats in every bar), so
# summing them as independent overcounts. Set on held-out renders (2026-12-13): at 1 every threshold broke systems;
# at 0.2, none from 0.9999 up across natural readings, four systematic slips and misread signatures.
EVIDENCE_POWER = 0.2
MAX_SHARE_ITERATIONS, SHARE_TOLERANCE = 100, 1e-4
LEAST_METER_POSTERIOR = 1e-4   # meters below this posterior are left out where a bar's meters are summed over
METERS = [Fraction(x) for x in ("1/2", "3/4", "1", "3/2", "2", "9/4", "5/2", "3", "7/2", "4", "9/2", "5", "6", "8")]


def todays_bars(systems: list[str], carried: Fraction | None = None) -> list[list[Fraction | None]]:
    """Per system, per measure: the bar counting uses without the meter (seq_pages: page rules first, then
    bars_in_force on the ruled reading with the bar carried from earlier systems' signatures)."""
    out = []
    for lmx in systems:
        ruled = with_page_rules(lmx, carried, ALL_RULES).split()
        out.append(bars_in_force(ruled, carried, measures_of(ruled)))
        carried = bar_at_end(lmx.split(), carried)
    return out


def meter_states(systems: list[str], prior_meters: dict) -> list[Meter]:
    """Simple meters of METERS' lengths, compound meters of COMPOUND_LENGTHS, every meter of the held-out labels, and
    any other a signature on the page reads."""
    read = {written_meter(lmx.split()[s:e]) for lmx in systems for s, e in measure_spans(lmx.split())}
    return sorted({Meter(m, False) for m in METERS} | {Meter(m, True) for m in COMPOUND_LENGTHS}
                  | {Meter.parse(m) for m in prior_meters} | {m for m in read if m})


def log_initial(prior_meters: dict, states: list[Meter], carried: dict | None = None) -> np.ndarray:
    """The first bar's meter prior: the held-out labels' meters, or the meter posterior at the end of the page before,
    carried as whole-piece reading carries the bar."""
    p = np.array([(carried or prior_meters).get(str(m), 0.0) + 1e-3 for m in states])
    return np.log(p / p.sum())


def signature_emission(states: list[Meter], written: Meter, error: float | None,
                       log_meter_prior: np.ndarray) -> np.ndarray:
    """log P(the signature read | M): read right with probability 1 - error (fit.signature_channel), else as another
    meter drawn from the meter prior, as chain.py draws a changed meter (too few misreads to fit a confusion table).
    error None obeys the signature."""
    right = np.array([m == written for m in states])
    if error is None:
        return np.where(right, 0.0, -np.inf)
    q = np.exp(log_meter_prior)
    return np.where(right, np.log1p(-error), np.log(error * q[states.index(written)] / (1 - q)))


@dataclass
class PageMeters:
    states: list[Meter]
    rows: list              # per bar: (system, measure, signature read or None, voices' explanations per state)
    posterior: np.ndarray   # (bars, states)
    path: list[int]         # Viterbi
    theta: float            # the page's group share
    voices: list            # per bar: its voices' channels (channel.VoiceChannel)
    prior: object           # the rhythm prior with the page's group share in force

    def bar_distribution(self, b: int) -> dict:
        """Bar b's meter posterior, by str(Meter): what the next page starts from."""
        return {str(m): float(p) for m, p in zip(self.states, self.posterior[b])}

    def length_distribution(self, b: int) -> dict:
        """Bar b's posterior of each bar length (str), over both classes."""
        out: dict = {}
        for m, p in zip(self.states, self.posterior[b]):
            out[str(m.length)] = out.get(str(m.length), 0.0) + float(p)
        return out

    def likely_meters(self, b: int) -> dict:
        """Bar b's meters of posterior at least LEAST_METER_POSTERIOR, renormalised."""
        kept = {m: float(p) for m, p in zip(self.states, self.posterior[b]) if p >= LEAST_METER_POSTERIOR}
        total = sum(kept.values())
        return {m: p / total for m, p in kept.items()}


def segments(bars: list[tuple]) -> list[list[int]]:
    """The page's bars in runs of one meter: a system, cut where a signature is read (unprinted changes never happen
    in the labels)."""
    out = []
    for i, (s, _, written, _) in enumerate(bars):
        if not out or written is not None or s != bars[out[-1][-1]][0]:
            out.append([])
        out[-1].append(i)
    return out


def segment_emissions(rows: list[tuple], runs: list[list[int]], states: list[Meter], signature_error: float | None,
                      log_meter_prior: np.ndarray, evidence_power: float) -> np.ndarray:
    """log P(a segment's readings | M) per segment: its voices' evidence summed, raised to evidence_power; at a read
    signature, the signature channel's evidence beside them (signature_error None: the signature decides the meter
    and the readings are not evidence)."""
    emits = []
    for run in runs:
        e = evidence_power * sum((np.array([x.log_likelihood for x in explained]) for i in run
                                  for explained in rows[i][3]), np.zeros(len(states)))
        written = rows[run[0]][2]
        if written:
            signature = signature_emission(states, written, signature_error, log_meter_prior)
            e = signature + (0.0 if signature_error is None else e)
        emits.append(e)
    return np.array(emits)


def page_group_share(prior: Prior, drops, voices_by_bar: list, meter_posteriors: list[dict]) -> float:
    """The page's group share theta: the posterior mean of the beta-binomial fitted on held-out scores (groups cluster
    in few scores) given the groups the reader marked on the page, each counted as far as the voice's whole emission
    keeps it (VoiceChannel.marked_groups_kept), over the bar's meter posterior (meter_posteriors, from a first chain
    pass at p0). Counted naively, a page whose reader marked every beamed three raised theta to 0.62 and made its own
    invented triplets cheap (score 006442); weighed out of the bar's context, a printed 4in3 in 6/8 was taken for an
    invented one, because unmarked its four quarters fill a 4/4 bar (score 016669, 2026-12-13). theta and the marks'
    posteriors depend on each other: iterated to the fixed point theta = E[groups | readings, theta] (EM), from p0."""
    units_seen = sum(len(v.units_x.units) for voices in voices_by_bar for v in voices)
    marked = [(v, meters) for voices, meters in zip(voices_by_bar, meter_posteriors) for v in voices if v.units_x.groups]
    theta = prior.p0
    for _ in range(MAX_SHARE_ITERATIONS):
        at = prior.with_group_rate(theta)
        expected = sum(p * v.marked_groups_kept(m, at, drops) for v, meters in marked for m, p in meters.items())
        new = prior.page_group_rate(expected, units_seen)
        if abs(new - theta) <= SHARE_TOLERANCE * theta:
            return new
        theta = new
    print(f"LOUD page group share not settled after {MAX_SHARE_ITERATIONS} iterations: {theta}", flush=True)
    return theta


def page_posterior(model, prior: Prior, drops, systems: list[str], *, signature_error: float | None = None,
                   carried: dict | None = None, evidence_power: float = EVIDENCE_POWER) -> PageMeters:
    """The page's meter chain over its segments (one meter each), at the page's group share (page_group_share). Where
    the reader marked a group, the chain runs first at the labels' share p0 to weigh each bar's meter class, then again
    at the page's share. signature_error: the signature channel's (None: a read signature fixes its segment's meter);
    carried: the page before's last meter posterior (PageMeters.bar_distribution)."""
    states = meter_states(systems, prior.meters)
    bars = []
    for s, b, voices in page_voices(model, prior, systems):
        tokens = systems[s].split()
        start, end = measure_spans(tokens)[b]
        bars.append((s, b, written_meter(tokens[start:end]), voices))
    voices_by_bar = [voices for _, _, _, voices in bars]
    runs = segments(bars)
    meter_prior = log_initial(prior.meters, states)
    trans = [chain.transitions(meter_prior, bars[run[0]][2] is not None) for run in runs]
    first = log_initial(prior.meters, states, carried)
    seg_of_bar = [j for j, run in enumerate(runs) for _ in run]

    def run_chain(at: Prior) -> PageMeters:
        rows = [(s, b, written, [[v.log_likelihood(m, at, drops) for m in states] for v in voices])
                for s, b, written, voices in bars]
        emit = segment_emissions(rows, runs, states, signature_error, meter_prior, evidence_power)
        post, path = chain.posteriors(first, trans, emit), chain.viterbi(first, trans, emit)
        return PageMeters(states, rows, post[seg_of_bar], [path[j] for j in seg_of_bar], at.theta, voices_by_bar, at)

    if not any(v.units_x.groups for voices in voices_by_bar for v in voices):
        return run_chain(prior.with_group_rate(prior.page_group_rate(0, sum(len(v.units_x.units)
                                                                            for voices in voices_by_bar for v in voices))))
    at_p0 = run_chain(prior)
    meters = [at_p0.likely_meters(b) for b in range(len(bars))]
    return run_chain(prior.with_group_rate(page_group_share(prior, drops, voices_by_bar, meters)))


# The posterior a system's changed bar needs: on held-out renders the lowest at which no system right without the meter
# turns wrong (2026-12-13, natural readings, four systematic slips and misread signatures; again on the refit of all
# eight augmented shards). On dev it changed 7 of 768 systems (6 fixed, 1 broken).
THRESHOLD = 0.9999


@dataclass(frozen=True)
class SystemMeter:
    """One system's decision: today's bar (todays_bars' commonest), the chain's (its best path's commonest), the
    chain's mean posterior of its bar over the system's measures, and the bars counting is given (None: today's)."""
    today: str
    chain: str
    posterior: float
    bars: list[Fraction] | None

    @property
    def replaced(self) -> bool:
        return self.bars is not None

    @property
    def kept_below_threshold(self) -> bool:
        return self.chain != self.today and not self.replaced


@dataclass(frozen=True)
class PageDecision:
    """Each system's decision, and the meter posterior the page ends on, for the page after it."""
    systems: list[SystemMeter]
    carry: dict

    @property
    def bars(self) -> list[list[Fraction] | None]:
        return [s.bars for s in self.systems]


def commonest(values) -> str:
    return Counter(values).most_common(1)[0][0]


def page_decision(params: MeterParams, systems: list[str], carried: dict | None = None,
                  bar_before: Fraction | None = None, threshold: float = THRESHOLD) -> PageDecision:
    """The meter's decision for each system of a page. carried: the carry of the page before's decision, where this
    page follows it; bar_before: the bar in force from earlier systems' signatures, as counting has it."""
    today = todays_bars(systems, bar_before)
    pm = page_posterior(params.model, params.prior, params.drops, systems, signature_error=params.signature_error,
                        carried=carried)
    assert sum(map(len, today)) == len(pm.path), "the ruled reading has another number of measures"
    decided, first = [], 0
    for bars in today:
        span = range(first, first + len(bars))
        first += len(bars)
        decided.append(system_meter(bars, [pm.states[pm.path[b]].length for b in span],
                                    [pm.length_distribution(b) for b in span], threshold))
    return PageDecision(decided, pm.bar_distribution(len(pm.path) - 1))


def system_meter(today: list[Fraction | None], path: list[Fraction], lengths: list[dict],
                 threshold: float = THRESHOLD) -> SystemMeter:
    """One system's decision from today's bar per measure, the chain's best path's bar per measure, and each
    measure's posterior of each bar length (str): the path's bars where its commonest bar differs from today's
    commonest and its mean posterior over the measures reaches the threshold."""
    today_bar, chain_bar = commonest(str(b) for b in today), commonest(str(b) for b in path)
    p = float(np.mean([d.get(chain_bar, 0.0) for d in lengths]))
    replaced = chain_bar != today_bar and p >= threshold
    return SystemMeter(today_bar, chain_bar, p, path if replaced else None)


PAGE_NUMBER = re.compile(r"^(.*?)(\d+)$")


def follows_on(before: str | None, page: str) -> bool:
    """Whether page is the page after before in the same source, by their names: 'Op.38__006' follows 'Op.38__005',
    Polish '096' follows '095'."""
    if before is None:
        return False
    b, p = PAGE_NUMBER.match(before), PAGE_NUMBER.match(page)
    return bool(b and p) and b[1] == p[1] and int(p[2]) == int(b[2]) + 1


class MeterTally(Counter):
    """Systems the meter replaced and kept below the threshold, and pages it failed on, over one or more pages."""

    def line(self) -> str:
        """For a page's report line."""
        return (f"meter: {self['replaced']} systems replaced, {self['kept below the threshold']} kept below the "
                f"threshold, {self['failed']} pages failed")


class PagesInOrder:
    """The meter over a source's pages read in order, each starting from the meter the page before ended on where it
    follows that page (follows_on); a tally of every system replaced, every one kept below the threshold, and every
    page the meter failed on (kept with today's bars)."""

    def __init__(self, params: MeterParams):
        self.params = params
        self.before: str | None = None
        self.carry: dict | None = None

    def bars(self, page: str, systems: list[str], tally: MeterTally,
             bar_before: Fraction | None = None) -> list[list[Fraction] | None]:
        """Per system, the bars counting is given (None: today's)."""
        carried = self.carry if follows_on(self.before, page) else None
        self.before, self.carry = page, None
        try:
            decision = page_decision(self.params, systems, carried, bar_before)
        except Exception as e:  # noqa: BLE001  any failure leaves today's bars, counted and printed loud
            print(f"LOUD meter failed on page {page}, today's bars kept: {e!r}", flush=True)
            tally["failed"] += 1
            return [None] * len(systems)
        self.carry = decision.carry
        tally["replaced"] += sum(s.replaced for s in decision.systems)
        tally["kept below the threshold"] += sum(s.kept_below_threshold for s in decision.systems)
        return decision.bars
