"""The combined assembler (2026-11-26): columns from the model's same-moment pairs; times from the time rule where every staff is one voice that
does not overfill the bar (laid end to end it is exact), else from the model's onset head; voices by seating guided by the model: in time order each
event joins the free voice (ended by its onset) whose events the model most thinks it shares a voice with (mean P(same voice) at least 0.5),
else opens a voice. Scored as assemble.py. usage: assemble_model3.py NAMES X.jsonl MODEL.pt [--report]"""
import json, math, random, sys
from collections import Counter, defaultdict
from fractions import Fraction
from typing import NamedTuple
from pathlib import Path
import torch
import assemble as A
import drawn
from detector_sim import with_duration_noise, with_existence_noise
from drawn import Bar, bars_of
from grouping_data import features, grid_of
from grouping_model import Grouper, groups, load_grouper


def rule_fills(ev, bar, voice=None) -> bool:
    """Every staff is one voice whose drawn lengths do not overfill the bar (an overfill means a hidden tuplet): laid end to end, it is exact."""
    for s in {e.staff for e in ev}:
        mine = [e for e in ev if e.staff == s]
        if len(A.layers(mine, bar.length)) != 1 or any(e.drawn is None for e in mine) or sum(e.drawn for e in mine) > bar.length:
            if not (len(mine) == 1 and mine[0].drawn is None):
                return False
        if voice is not None:  # the model must see one voice on the staff too: a late second voice need not share an x with the first
            idx = [i for i, e in enumerate(ev) if e.staff == s]
            if len(set(groups(voice[idx][:, idx], len(idx)))) > 1:
                return False
    return True


SEARCH = "--search" in sys.argv
BEAM = 16


def seat_greedy(mine, onset_of, voice, index):
    """In time order each event joins the free voice whose events the model most thinks it shares a voice with (mean P >= 0.5), else opens one.
    Free: ended by its onset, or (a hidden tuplet makes drawn lengths overrun) started before it."""
    lanes, ends, starts = [], [], []
    for e in mine:
        free = [k for k in range(len(lanes)) if ends[k] <= onset_of[id(e)] or starts[k] < onset_of[id(e)]]
        score = {k: sum(float(voice[index[id(e)], index[id(o)]]) for o in lanes[k]) / len(lanes[k]) for k in free}
        k = max(score, key=score.get) if score and max(score.values()) >= 0.5 else None
        if k is None:
            lanes.append([]); ends.append(Fraction(0)); starts.append(Fraction(-1)); k = len(lanes) - 1
        lanes[k].append(e); ends[k] = onset_of[id(e)] + (e.drawn if e.drawn is not None else Fraction(10**6)); starts[k] = onset_of[id(e)]
    return lanes


def seat_by_search(mine, onset_of, voice, index, all_kept=False):
    """The likeliest seating under the model's pairwise voice probabilities: a partition costs -log P(same voice) for every pair seated together
    and -log(1 - P) for every pair seated apart; in time order, each event joins a free voice (as seat_greedy) or opens one; BEAM kept."""
    lp = torch.log(voice.clamp(1e-4, 1 - 1e-4)); ln = torch.log((1 - voice).clamp(1e-4, 1 - 1e-4))
    states = [(0.0, ())]  # (cost, lanes: tuple of (end, start, members))
    for e in mine:
        i, t = index[id(e)], onset_of[id(e)]
        end_e = t + (e.drawn if e.drawn is not None else Fraction(10**6))
        nxt = []
        for cost, lanes in states:
            apart = {k: -sum(float(ln[i, index[id(o)]]) for o in lane[2]) for k, lane in enumerate(lanes)}
            total_apart = sum(apart.values())
            for k, (end, start, members) in enumerate(lanes):
                if end <= t or start < t:
                    together = -sum(float(lp[i, index[id(o)]]) for o in members)
                    nxt.append((cost + total_apart - apart[k] + together, lanes[:k] + ((end_e, t, members + (e,)),) + lanes[k + 1:]))
            nxt.append((cost + total_apart, lanes + ((end_e, t, (e,)),)))
        nxt.sort(key=lambda s: s[0]); states = nxt[:BEAM]
    if all_kept:
        return [(cost, [list(l[2]) for l in lanes]) for cost, lanes in states]
    return [list(l[2]) for l in states[0][1]]


CHECKED = "--tiled" in sys.argv
ORDER_BY_START = "--order-by-start" in sys.argv
CANDIDATES = 3
TIMINGS = int(sys.argv[sys.argv.index("--timings") + 1]) if "--timings" in sys.argv else 64


SOURCE = Path(sys.argv[sys.argv.index("--source") + 1]) if "--source" in sys.argv else A.SOURCE  # where NAMES' MusicXML files are
RULE_MARGIN = float(sys.argv[sys.argv.index("--rule-margin") + 1]) if "--rule-margin" in sys.argv else 8.0  # 1-8 alike; 8 costs plain bars least


def rule_agrees(rule_of, ev, columns, logp) -> bool:
    """The model finds the rule's timing about as likely as its own best (within RULE_MARGIN of log-probability, summed over columns): a voice with
    a hidden tuplet that does not overfill looks like plain notes to the rule, and the model sees otherwise."""
    rule_score = best = 0.0
    for c in columns:
        t = rule_of[id(ev[c[0]])] * grid_of(logp)
        if t.denominator != 1 or t >= logp.shape[1]:
            return False
        scores = logp[c].sum(0)
        rule_score += float(scores[int(t)]); best += float(scores.max())
    return best - rule_score <= RULE_MARGIN


EXPLAINED = float(sys.argv[sys.argv.index("--explained") + 1]) if "--explained" in sys.argv else 6.0  # 1-6 tried, 6 best; 0 turns it off
RATIOS = (Fraction(1), Fraction(2, 3))  # a note's sounding length: as drawn, or in a triplet whose number is not printed


def explained_timing(ev, columns, logp):
    """The likeliest rising timing, with a bonus of EXPLAINED for every column whose time is where an earlier event ends (its drawn length, or
    two thirds of it): beam over columns, each column's CANDIDATES likeliest onsets."""
    options = []
    for c in columns:
        top = torch.topk(logp[c].sum(0), CANDIDATES)
        options.append([(float(v), Fraction(int(k), grid_of(logp))) for v, k in zip(top.values, top.indices)])
    beams = [(0.0, (), frozenset())]  # (score, times, ends reachable so far)
    for c, opts in zip(columns, options):
        nxt = []
        for score, times, ends in beams:
            for v, t in opts:
                if times and t <= times[-1]:
                    continue
                bonus = EXPLAINED if times and t in ends else 0.0
                new_ends = ends | {t + ev[i].drawn * r for i in c if ev[i].drawn is not None for r in RATIOS}
                nxt.append((score + v + bonus, times + (t,), new_ends))
        beams = sorted(nxt, key=lambda b: -b[0])[:TIMINGS]
        if not beams:
            return model_timing(ev, columns, logp)
    return {id(ev[i]): t for c, t in zip(columns, beams[0][1]) for i in c}


def model_timing(ev, columns, logp):
    onset_of = {}
    for c in columns:
        t = Fraction(int(logp[c].sum(0).argmax()), grid_of(logp))
        for i in c:
            onset_of[id(ev[i])] = t
    return onset_of


def does_not_tile(lanes, onset_of, bar) -> bool:
    """A voice does not tile the bar: each of its moments (a chord's events share one) must last until the next, or the bar's end, exactly its
    drawn length or two thirds of it (an unprinted triplet). Unprinted gaps break this, so a bar where no timing tiles keeps the model's own."""
    for lane in lanes:
        moments = sorted({onset_of[id(e)]: e for e in lane}.items())
        ends = [t for t, _ in moments[1:]] + [bar.length]
        for (t, e), end in zip(moments, ends):
            if e.drawn is None:
                if (t, end) != (0, bar.length):
                    return True
            elif end - t not in {e.drawn * r for r in RATIOS}:
                return True
    return False


def moment_lengths(ev, members, t, bar) -> list[tuple[Fraction, float, tuple]]:
    """What a lane's moment (its events `members` in a column), starting at t, may last, with each reading's log-probability from the detector: a whole-bar rest
    the bar (from its start only); else its shortest drawn length (a chord's notes may be drawn longer and held), as drawn or two thirds of
    it. With LATTICE, every reading the detector offers for that event (`alternatives`), not only its top choice. Each with the moment's
    (beam group, ratio), for group_ratio_change."""
    mine = [ev[i] for i in members]
    if any(e.drawn is None for e in mine):
        return [(bar.length, 0.0, (None, Fraction(1)))] if t == 0 else []
    shortest = min(mine, key=lambda e: e.drawn)
    readings = [(d, p) for d, _, p in shortest.alternatives] if LATTICE and hasattr(shortest, "alternatives") else [(shortest.drawn, 1.0)]
    return [(d * r, math.log(p), (shortest.beam, r)) for d, p in readings for r in RATIOS]


MIXED_GROUP = math.log(45 / 21565)  # OLiMPiC's gold, 3,000 systems: beam groups whose notes are not all in or all out of one tuplet


def group_ratio_change(before, now) -> float:
    """The log-probability of a lane's moment taking ratio `now` after its previous one's (`before`, each (beam group, ratio)): an
    unprinted tuplet spans whole beam groups (a group mixing tuplet and plain notes is 0.21% of OLiMPiC's), so a change of ratio
    within one group costs MIXED_GROUP."""
    return MIXED_GROUP if before and before[0] is not None and before[0] == now[0] and before[1] != now[1] else 0.0


CONFIDENT = 0.95  # an event at least this likely to exist is taken as drawn


def existence(e) -> float:
    return getattr(e, "exists", 1.0)


def lane_choices(ev, column, lane_of, lane) -> list[tuple[tuple[int, ...], float]]:
    """Which of a lane's events in a column are there, with the detector's log-probability: confident events always; with LATTICE each
    uncertain one there or not (at most MAX_DOUBTFUL of them branch, the rest by the threshold). An empty choice: the lane has no moment here."""
    mine = [i for i in column if lane_of[i] == lane]
    sure = tuple(i for i in mine if existence(ev[i]) >= CONFIDENT)
    doubtful = sorted((i for i in mine if existence(ev[i]) < CONFIDENT), key=lambda i: abs(existence(ev[i]) - 0.5))
    if not LATTICE:
        return [(tuple(mine), 0.0)]
    branching, settled = doubtful[:MAX_DOUBTFUL], doubtful[MAX_DOUBTFUL:]
    choices = [(sure + tuple(i for i in settled if existence(ev[i]) >= 0.5),
                sum(math.log(existence(ev[i]) if existence(ev[i]) >= 0.5 else 1 - existence(ev[i])) for i in settled))]
    for i in branching:
        choices = [(kept + (i,), lp + math.log(existence(ev[i]))) for kept, lp in choices] + \
                  [(kept, lp + math.log(1 - existence(ev[i]))) for kept, lp in choices]
    return choices


MAX_DOUBTFUL = 3


class Counting(NamedTuple):
    """A partial timing in the counting's search: its log-probability, each column's time (None: dropped), where each lane ends, each
    column's events present, and each lane's last (beam group, ratio)."""
    score: float
    times: tuple
    ends: dict
    present: tuple
    last_group: dict


def counted_timings(ev, columns, logp, bar, limit, lane_of) -> list[Counting]:
    """The TIMINGS likeliest complete timings built by counting over lanes (lane_of: each event's; a staff where it is one voice, else a
    voice): columns in x order; a column starts where each of its present lanes' previous moment ends (they must agree), and each of its
    moments then lasts its drawn length or two thirds of it (an unprinted triplet); no lane may run past `limit` (None: no limit). A moment
    the detector is unsure of may be dropped (lane_choices). Ranked by the onset head (summed log-probabilities) and the detector's."""
    beams = [Counting(0.0, (), {lane: Fraction(0) for lane in set(lane_of)}, (), {})]
    still_to_come = least_still_to_come(ev, columns, lane_of)
    for k, c in enumerate(columns):
        lanes = sorted({lane_of[i] for i in c})
        nxt = []
        for score, times, ends, present, last_group in beams:
            combos = [((), 0.0)]
            for lane in lanes:
                combos = [(kept + members, prior + lp) for kept, prior in combos for members, lp in lane_choices(ev, c, lane_of, lane)]
            for kept, prior in combos:
                if not kept:
                    nxt.append(Counting(score + prior, times + (None,), ends, present + ((),), last_group))
                    continue
                kept_lanes = sorted({lane_of[i] for i in kept})
                last = next((x for x in reversed(times) if x is not None), None)
                for t, gaps in column_starts(kept_lanes, ends, logp[list(kept)].sum(0)):
                    if last is not None and t <= last or (t * grid_of(logp)).denominator != 1 or t * grid_of(logp) >= logp.shape[1]:
                        continue
                    gain = float(logp[list(kept)].sum(0)[int(t * grid_of(logp))]) - (GAP_PENALTY * gaps if gaps else 0.0)
                    nxt += moments_from(ev, kept, kept_lanes, lane_of, t, ends, bar, limit, score + gain, prior, times, present, last_group)
        if limit is not None:
            nxt = [b for b in nxt if all(end + still_to_come[k].get(lane, 0) <= limit for lane, end in b.ends.items())]
        beams = sorted(best_per_state(nxt), key=lambda b: -b.score)[:TIMINGS]
    return beams


def least_still_to_come(ev, columns, lane_of) -> list[dict]:
    """After each column, per lane, the least time its later columns must still take: each later column where the lane has an event
    the detector is sure of (it cannot be dropped) lasts at least two thirds of the shortest length that event may be read as. A timing
    already past the bar's end less this can never fill it, and kept it crowds out ones that can (an unprinted sextuplet's 32nds,
    read plain, look likelier to the onset head until the bar overflows, by then the right timing pruned)."""
    out, total = [], {}
    for c in reversed(columns):
        out.append(dict(total))
        for lane in {lane_of[i] for i in c}:
            sure = [ev[i] for i in c if lane_of[i] == lane and existence(ev[i]) >= CONFIDENT and ev[i].drawn is not None]
            if sure:
                total[lane] = total.get(lane, Fraction(0)) + min(shortest_reading(e) for e in sure) * min(RATIOS)
    return out[::-1]


def shortest_reading(e) -> Fraction:
    """The shortest length the event may be read as: its drawn length, or with LATTICE, any of the detector's alternatives."""
    return min([e.drawn] + ([d for d, _, _ in e.alternatives] if LATTICE and hasattr(e, "alternatives") else []))


def best_per_state(beams: list[Counting]) -> list[Counting]:
    """The likeliest beam of those that reach the same state (where each lane ends, its last beam group and ratio, and the last column's
    time): what can follow
    depends on nothing else, so the others can never win, and kept they crowd out other states (24 unprinted sextuplet 32nds: each
    note's two lengths give many paths to the same few ends, and the one timing that fills the bar was pushed out)."""
    best = {}
    for b in beams:
        state = (tuple(sorted(b.ends.items(), key=str)), tuple(sorted(b.last_group.items(), key=str)),
                 next((x for x in reversed(b.times) if x is not None), None))
        if state not in best or b.score > best[state].score:
            best[state] = b
    return list(best.values())


def column_starts(lanes, ends, scores) -> list[tuple[Fraction, int]]:
    """Where a column may start, with how many of its lanes leave an unprinted gap before it: where its lanes' previous moments end, if
    they agree; with gaps allowed (GAP_PENALTY), also at any of their ends or the onset head's likeliest times, each lane ending earlier
    leaving a gap."""
    starts = {ends[lane] for lane in lanes}
    if GAP_PENALTY is None:
        return [(starts.pop(), 0)] if len(starts) == 1 else []
    candidates = starts | {Fraction(int(k), grid_of(scores)) for k in torch.topk(scores, CANDIDATES).indices}
    return [(t, sum(ends[lane] < t for lane in lanes)) for t in sorted(candidates) if all(ends[lane] <= t for lane in lanes)]


def moments_from(ev, kept, kept_lanes, lane_of, t, ends, bar, limit, score, prior, times, present, last_group) -> list[Counting]:
    """The beams a column started at t leads to: each kept lane's moment lasting each length it may (moment_lengths), a change of
    ratio within a beam group weighed by group_ratio_change."""
    options = [(dict(ends), prior, dict(last_group))]
    for lane in kept_lanes:
        options = [({**o, lane: t + d}, p + lp + group_ratio_change(g.get(lane), group), {**g, lane: group}) for o, p, g in options
                   for d, lp, group in moment_lengths(ev, [i for i in kept if lane_of[i] == lane], t, bar)]
    return [Counting(score + p, times + (t,), o, present + (kept,), g) for o, p, g in options
            if limit is None or all(v <= limit for v in o.values())]


def counted_timing(ev, columns, logp, bar, lane_of):
    """Times built by counting over lanes (counted_timings) and ranked by the model, the likeliest where every lane ends at the bar line; events it drops (a staff's uncertain moment) get no time. None where none counts out (an unprinted gap, another tuplet, a pickup or irregular bar), for the caller to fall back
    on the model's own times: those already get pickups right (47 of 49 short one-voice bars in OLiMPiC dev); accepting timings whose staves
    end together short of the bar or past it recovered none of the rest (2026-11-26)."""
    finished = counted_timings(ev, columns, logp, bar, bar.length, lane_of)
    filled = [b for b in finished if all(v == bar.length for v in b.ends.values())]
    if GAP_PENALTY is not None:
        filled = sorted(filled + [b._replace(score=b.score - GAP_PENALTY * sum(v < bar.length for v in b.ends.values()))
                                  for b in finished if any(v < bar.length for v in b.ends.values())],
                        key=lambda b: -b.score)
    if not filled:
        return None
    best = filled[0]
    return {id(ev[i]): t for t, kept in zip(best.times, best.present) if t is not None for i in kept}


GAP_PENALTY = float(sys.argv[sys.argv.index("--gap-penalty") + 1]) if "--gap-penalty" in sys.argv else None  # per unprinted gap in a lane
COUNT_VOICES = "--no-count-voices" not in sys.argv  # count in each voice of a multi-voice staff too


def counting_lanes(ev, voice) -> list | None:
    """Each event's lane for counting: its staff where the model sees every staff as one voice; with COUNT_VOICES, else its voice (the
    model's same-voice groups among the confident events of its staff; a doubtful event joins the group it most likely shares a voice with).
    None where counting does not apply."""
    if one_voice_per_staff(ev, voice):
        return [e.staff for e in ev]
    if not COUNT_VOICES:
        return None
    lane_of = [None] * len(ev)
    for s in {e.staff for e in ev}:
        sure = [i for i, e in enumerate(ev) if e.staff == s and existence(e) >= CONFIDENT]
        for i, g in zip(sure, groups(voice[sure][:, sure], len(sure)) if sure else []):
            lane_of[i] = (s, g)
        for i, e in enumerate(ev):
            if e.staff == s and lane_of[i] is None:
                lane_of[i] = max(((s, g) for g in {lane_of[j][1] for j in sure}), key=lambda lane: float(
                    voice[i, [j for j in sure if lane_of[j] == lane]].mean()), default=(s, 0))
    return lane_of


def one_voice_per_staff(ev, voice) -> bool:
    """The model sees each staff as one voice, among the events the detector is sure of (a doubtful one may be noise)."""
    for s in {e.staff for e in ev}:
        idx = [i for i, e in enumerate(ev) if e.staff == s and existence(e) >= CONFIDENT]
        if len(idx) > 1 and len(set(groups(voice[idx][:, idx], len(idx)))) > 1:
            return False
    return True


COUNTED = "--no-counted" not in sys.argv
LATTICE = "--lattice" in sys.argv  # the counting search branches over the detector's alternative readings
ORDER_BY_STEMS = "--order-by-stems" in sys.argv
SHUFFLE = "--file-order" not in sys.argv  # events in file order give away voice order (MULTI_VOICE.md 2026-11-26): shuffled unless asked
EXISTENCE_NOISE = float(sys.argv[sys.argv.index("--existence-noise") + 1]) if "--existence-noise" in sys.argv else 0.0
DURATION_NOISE = float(sys.argv[sys.argv.index("--duration-noise") + 1]) if "--duration-noise" in sys.argv else 0.0


def best_timing(ev, columns, logp, bar, voice):
    """The likeliest timing whose seated voices break no rule: each column's CANDIDATES likeliest onsets (summed log-probabilities over its
    events), times rising column to column, the TIMINGS likeliest kept; each complete timing seated (seat_greedy) and checked; the
    likeliest that passes, else the model's own."""
    index = {id(e): i for i, e in enumerate(ev)}
    options = []
    for c in columns:
        scores = logp[c].sum(0)
        top = torch.topk(scores, CANDIDATES)
        options.append([(float(v), Fraction(int(k), grid_of(logp))) for v, k in zip(top.values, top.indices)])
    beams = [(0.0, ())]
    for opts in options:
        beams = sorted(((score + v, times + (t,)) for score, times in beams for v, t in opts if not times or t > times[-1]), key=lambda b: -b[0])[:TIMINGS]
        if not beams:
            return model_timing(ev, columns, logp)
    for score, times in beams:
        onset_of = {id(ev[i]): t for c, t in zip(columns, times) for i in c}
        lanes = [l for s_ in sorted({e.staff for e in ev}) for l in seat_greedy(sorted([e for e in ev if e.staff == s_],
                 key=lambda e: (onset_of[id(e)], -max((A.pitch_height(p) for p in e.pitches), default=-99))), onset_of, voice, index)]
        if not does_not_tile(lanes, onset_of, bar):
            return onset_of
    return model_timing(ev, columns, logp)


def assembled(bar, model, device, placements: dict | None = None):
    f = features(bar)
    if f is None:  # nothing drawn: every event was doubtful and dropped
        return {}
    ev = f[2]; m = len(ev)
    with torch.no_grad():
        same, voice, onset, rank = model(f[0][None].to(device), torch.zeros(1, m, dtype=torch.bool, device=device))
    rank_p = torch.softmax(rank[0].float(), -1).cpu()
    same = torch.sigmoid(same[0]).cpu(); same = (same + same.T) / 2
    voice = torch.sigmoid(voice[0]).cpu(); voice = (voice + voice.T) / 2
    logp = torch.log_softmax(onset[0].float(), -1).cpu()
    cols = defaultdict(list)
    for i, k in enumerate(groups(same, m)):
        cols[k].append(i)
    columns = sorted(cols.values(), key=lambda c: sum(ev[i].x for i in c) / len(c))
    lane_of = counting_lanes(ev, voice)
    counted = counted_timing(ev, columns, logp, bar, lane_of) if COUNTED and lane_of else None
    rule_of = A.timing([[ev[i] for i in c] for c in columns], bar)[0] if not counted and rule_fills(ev, bar, voice) else None
    if counted:
        onset_of = counted
    elif rule_of is not None and rule_agrees(rule_of, ev, columns, logp):
        onset_of = rule_of
    else:
        onset_of = (best_timing(ev, columns, logp, bar, voice) if CHECKED else explained_timing(ev, columns, logp) if EXPLAINED
                    else model_timing(ev, columns, logp))
    if not counted and any(existence(e) < 0.5 for e in ev):
        # counting could not weigh the doubtful events: read the bar without them, as the detector's threshold would have given it
        return assembled(Bar(bar.length, [e for e in bar.events if existence(e) >= 0.5]), model, device, placements)
    index = {id(e): i for i, e in enumerate(ev)}
    out = defaultdict(set)
    for staff in sorted({e.staff for e in ev}):
        mine = sorted([e for e in ev if e.staff == staff and id(e) in onset_of], key=lambda e: (onset_of[id(e)], -max((A.pitch_height(p) for p in e.pitches), default=-99)))
        lanes = seat_by_search(mine, onset_of, voice, index) if SEARCH else seat_greedy(mine, onset_of, voice, index)
        def order(lane):
            if ORDER_BY_STEMS:  # stems up first, then the higher: OLiMPiC's first voice is the stem-up one in 94% of two-voice staves
                hs = [A.pitch_height(p) for e in lane for p in e.pitches]
                return (-(sum(e.stem == "up" for e in lane) - sum(e.stem == "down" for e in lane)) / len(lane), -(sum(hs) / len(hs) if hs else -99))
            if ORDER_BY_START:  # the voice that starts first first, then the higher
                hs = [A.pitch_height(p) for e in lane for p in e.pitches]
                return (min(onset_of[id(e)] for e in lane), -(sum(hs) / len(hs) if hs else -99))
            # the rank head: the mean expected place of the lane's events among the staff's voices
            return sum(float((rank_p[index[id(e)]] * torch.arange(3)).sum()) for e in lane) / len(lane)
        for rank, lane in enumerate(sorted(lanes, key=order)):
            for e in lane:
                if placements is not None:  # each seated event's (staff, voice rank, onset), rests too: what a writer needs
                    placements[id(e)] = (staff, rank, onset_of[id(e)])
                for p in e.pitches:
                    out[staff, rank].add((p, onset_of[id(e)]))
    return {k: v for k, v in out.items() if v}


def main():
    names = Path(sys.argv[1]).read_text().split()
    xs = {r["name"]: r["x"] for r in map(json.loads, open(sys.argv[2]))}
    device = torch.device("cuda")
    dim = int(sys.argv[sys.argv.index("--dim") + 1]) if "--dim" in sys.argv else 128
    layers = int(sys.argv[sys.argv.index("--layers") + 1]) if "--layers" in sys.argv else 4
    model = load_grouper(sys.argv[3], dim, layers, device)
    c = defaultdict(Counter)
    for name in names:
        if not xs.get(name):
            continue
        for b, bar in enumerate(bars_of(str(SOURCE / f"{name}.musicxml"), xs[name])):
            if any(e.x != e.x for e in bar.events) or features(bar) is None or len(features(bar)[2]) < 2:
                continue
            k = A.kind(bar); t = A.truth(bar)
            if SHUFFLE:  # events at one x come in file order otherwise, which an image does not give
                random.Random(f"{name}/{b}").shuffle(bar.events)
            if DURATION_NOISE:
                with_duration_noise(bar, DURATION_NOISE, f"{name}/{b}")
            if EXISTENCE_NOISE:
                with_existence_noise(bar, EXISTENCE_NOISE, f"{name}/{b}")
                if not LATTICE:  # locked-in: the detector's threshold decides
                    bar.events = [e for e in bar.events if existence(e) >= 0.5]
            if features(bar) is None or len(features(bar)[2]) < 2:
                c[k]['bars'] += 1
                continue
            a = assembled(bar, model, device)
            c[k]['bars'] += 1; c[k]['voices'] += t == a; c[k]['grouped'] += A.unordered(t) == A.unordered(a); c[k]['any'] += A.plain(t) == A.plain(a)
    for k, v in sorted(c.items()):
        print(f"  {k[0]:12} {k[1]:17} {v['bars']:5} bars: right in their voices {100*v['voices']/v['bars']:5.1f}%, voices right up to order "
              f"{100*v['grouped']/v['bars']:5.1f}%, notes and times right {100*v['any']/v['bars']:5.1f}%")
    print(f"  systems given 4/4 for want of a meter: {len(drawn.METER_UNKNOWN)}")


if __name__ == "__main__":
    main()
