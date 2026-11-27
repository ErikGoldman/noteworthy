"""Assembly by rule and search from drawn symbols (2026-11-26). Per bar: times first, then voices. Every event of both staves in x order,
grouped into columns (x within TOL); a column's time is where the earliest event still sounding ends (drawn lengths only, no voices needed).
Then per staff, voices seated in time order: an event takes a free voice (one that has ended by its onset), preferring its beam group, then
its stem, or opens a new one. Hidden tuplets are not inferred yet (their bars are reported apart). Scored as Voicing scores: each pitched, non-grace
note's (staff, voice rank, pitch, onset), voices ranked per staff (truth: by voice number; ours: the upper voice first).
usage: assemble.py NAMES X.jsonl [--limit N]   (X.jsonl: render_x.py's positions)"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

from drawn import Bar, Event, bars_of

SOURCE = Path("/home/erikg/projects/noteworthy/data/raw/olimpic/olimpic-1.0-synthetic")
TOL = 0.003  # share of the crop's width: events this close stand together (same-onset heads across staves: within 0.002 in 95.5%)


def layers(events: list[Event], bar: Fraction) -> list[list[Event]]:
    """A staff's events split into voices, upper first. One voice unless two of its events stand at one x (a single voice turns its
    stems with the pitch, so a stem says which voice an event is in only where two voices sound together); then by stem, a beam group
    kept together, a rest by its height against the notes'."""
    seq = sorted(events, key=lambda e: e.x)
    xs = [e.x for e in seq]
    if not any(b - a < TOL for a, b in zip(xs, xs[1:])):
        return [seq]
    by_beam = defaultdict(list)
    for e in seq:
        if e.beam is not None:
            by_beam[e.beam].append(e)
    stem_of_beam = {b: Counter(e.stem for e in es).most_common(1)[0][0] for b, es in by_beam.items()}
    notes_y = [e.y for e in seq if not e.rest and e.y is not None]
    mid = sorted(notes_y)[len(notes_y) // 2] if notes_y else 0.0
    up, down = [], []
    for e in seq:
        stem = stem_of_beam.get(e.beam, e.stem)
        if e.rest:
            (up if (e.y or 0) > mid else down).append(e)
        elif stem == "down":
            down.append(e)
        elif stem == "up":
            up.append(e)
        else:  # no stem (a whole note): the voice with nothing at its x
            (down if any(abs(o.x - e.x) < TOL for o in up) else up).append(e)
    return [l for l in (up, down) if l]


def column_times(columns: list[list[Event]], bar: Fraction) -> list[Fraction]:
    """Each column's time from the drawn lengths alone: the next column starts where the earliest event still sounding ends."""
    times, sounding = [], []  # end times of events started so far
    t = Fraction(0)
    for col in columns:
        times.append(t)
        sounding += [t + (e.drawn if e.drawn is not None else bar) for e in col]
        later = [end for end in sounding if end > t]
        t = min(later) if later else t
    return times


def seated(events: list[Event], onset: dict) -> list[list[Event]]:
    """A staff's events as voices: in time order, each takes the free voice (ended by its onset) that suits it best (same beam group, then
    same stem, then the voice that ended last), or a new one; voices ranked by the height of their notes, upper first. (A seating search
    with costs for new voices and stem changes, tried 2026-11-26, did worse: 67.3% of multi-voice bars against 70.1%.)"""
    lanes: list[list[Event]] = []
    ends: list[Fraction] = []
    for e in sorted(events, key=lambda e: (onset[id(e)], -max((pitch_height(p) for p in e.pitches), default=-99))):
        free = [k for k in range(len(lanes)) if ends[k] <= onset[id(e)]]
        def fit(k):
            last = lanes[k][-1]
            return (e.beam is not None and last.beam == e.beam, e.stem is not None and last.stem == e.stem, ends[k])
        if free:
            k = max(free, key=fit)
        else:
            lanes.append([]); ends.append(Fraction(0)); k = len(lanes) - 1
        lanes[k].append(e)
        ends[k] = onset[id(e)] + (e.drawn if e.drawn is not None else Fraction(10**6))
    def height(lane):
        hs = [pitch_height(p) for e in lane for p in e.pitches]
        return sum(hs) / len(hs) if hs else -99
    return sorted(lanes, key=height, reverse=True)


STEPS = {c: i for i, c in enumerate("CDEFGAB")}


def pitch_height(p: str) -> int:
    return STEPS[p[0]] + 7 * int(p[-1])


NEAR = 0.02  # columns closer than this may be one moment drawn apart (an accidental, a rest beside a long note): both groupings are tried
MAX_CHOICES = 10


def grouped(events: list[Event]) -> list[list[Event]]:
    columns, col = [], []
    for e in sorted(events, key=lambda e: e.x):
        if col and e.x - col[0].x >= TOL:
            columns.append(col); col = []
        col.append(e)
    if col:
        columns.append(col)
    return columns


def merged(columns: list[list[Event]], joins: set[int]) -> list[list[Event]]:
    out = []
    for i, col in enumerate(columns):
        if i - 1 in joins:
            out[-1] = out[-1] + col
        else:
            out.append(list(col))
    return out


def timing(columns: list[list[Event]], bar: Bar) -> tuple[dict, list]:
    """Onsets by the time rule (one-voice staves end to end) and each staff's voices."""
    onset = {id(e): t for col, t in zip(columns, column_times(columns, bar.length)) for e in col}
    events = [e for col in columns for e in col]
    voices = {}
    for staff in sorted({e.staff for e in events}):
        mine = [e for e in events if e.staff == staff]
        if len(layers(mine, bar.length)) == 1:
            t = Fraction(0)
            for e in sorted(mine, key=lambda e: e.x):
                onset[id(e)] = t
                t += e.drawn if e.drawn is not None else bar.length
        voices[staff] = seated(mine, onset)
    return onset, voices


def badness(columns, onset, voices, bar: Bar) -> tuple:
    """Lower is better: voices that overrun the bar or end short of it, then how many voices, then joins made far apart."""
    over = short = 0
    for lanes in voices.values():
        for lane in lanes:
            end = max(onset[id(e)] + (e.drawn if e.drawn is not None else bar.length) for e in lane)
            over += end > bar.length
            short += end < bar.length
    two_in_column = sum(len({e.staff for e in col}) < len([e for e in col if not e.rest]) and False for col in columns)
    return (over, sum(len(l) for l in voices.values()), short, two_in_column)


def assembled(bar: Bar) -> dict:
    """(staff, rank) -> set of (pitch, onset) for the bar's pitched, non-grace notes. Columns by x; where two neighbours are near enough
    to be one moment drawn apart, both are tried, and the grouping whose timing fits the bar best is kept."""
    events = [e for e in bar.events if not e.grace]
    columns = grouped(events)
    near = [i for i in range(len(columns) - 1) if columns[i + 1][0].x - columns[i][-1].x < NEAR][:MAX_CHOICES]
    best = None
    for mask in range(2 ** len(near)):
        joins = {near[k] for k in range(len(near)) if mask >> k & 1}
        cols = merged(columns, joins)
        onset, voices = timing(cols, bar)
        score = badness(cols, onset, voices, bar) + (len(joins),)
        if best is None or score < best[0]:
            best = (score, onset, voices)
    _, onset, voices = best
    out = defaultdict(set)
    for staff, lanes in voices.items():
        for rank, lane in enumerate(lanes):
            for e in lane:
                for p in e.pitches:
                    out[staff, rank].add((p, onset[id(e)]))
    return {k: v for k, v in out.items() if v}


def truth(bar: Bar) -> dict:
    by = defaultdict(lambda: defaultdict(set))
    for e in bar.events:
        if e.grace or e.rest:
            continue
        for p in e.pitches:
            by[e.staff][e.voice].add((p, e.onset))
    out = {}
    for staff, voices in by.items():
        for rank, v in enumerate(sorted(voices, key=int)):
            out[staff, rank] = voices[v]
    return out


def plain(d: dict) -> set:
    """Each staff's notes and times, whatever voices they are in."""
    return {(k[0], p, o) for k, v in d.items() for p, o in v}


def unordered(d: dict) -> set:
    """Each staff's voices as sets of notes and times, whatever their order."""
    return {(k[0], frozenset(v)) for k, v in d.items() if v}


def kind(bar: Bar) -> tuple[str, str, str]:
    staffs = defaultdict(set)
    for e in bar.events:
        if not e.grace:
            staffs[e.staff].add(e.voice)
    multi = 'multi-voice' if any(len(v) >= 2 for v in staffs.values()) else 'one-voice'
    hidden_tuplet = 'hidden tuplet' if any(e.hidden_ratio for e in bar.events) else 'no hidden tuplet'
    return multi, hidden_tuplet


def main() -> None:
    names = Path(sys.argv[1]).read_text().split()
    if "--limit" in sys.argv:
        names = names[:int(sys.argv[sys.argv.index("--limit") + 1])]
    xs = {r["name"]: r["x"] for r in map(json.loads, open(sys.argv[2]))}
    c = defaultdict(Counter)
    for name in names:
        if not xs.get(name):
            continue
        try:
            bars = bars_of(str(SOURCE / f"{name}.musicxml"), xs[name])
        except Exception as error:
            c['failed', type(error).__name__]['bars'] += 1
            continue
        for bar in bars:
            if any(e.x != e.x for e in bar.events):  # no default-x
                c['no layout', '']['bars'] += 1
                continue
            t, a = truth(bar), assembled(bar)
            k = kind(bar)
            c[k]['bars'] += 1
            c[k]['right in voices'] += t == a
            c[k]['right, any voice'] += plain(t) == plain(a)
    for k, v in sorted(c.items()):
        if 'right in voices' in v:
            print(f"  {k[0]:12} {k[1]:17} {v['bars']:5} bars: right in their voices {100*v['right in voices']/v['bars']:5.1f}%, any voice {100*v['right, any voice']/v['bars']:5.1f}%")
        else:
            print('  ', k, dict(v))


if __name__ == "__main__":
    main()
