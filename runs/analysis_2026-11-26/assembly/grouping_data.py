"""Bars as tensors for the grouping model (2026-11-26): per bar, every drawn, non-grace event of both staves with features, and its true
onset. Bars with an event Verovio drew that head_x could not place are left out. usage: grouping_data.py NAMES X.jsonl OUT.pt [--source DIR] [--noise]
[--grid N]"""
import json, math, random, sys
from fractions import Fraction
from pathlib import Path
import torch
import zlib
import drawn
from detector_sim import with_duration_noise, with_existence_noise
from drawn import bars_of
SOURCE = Path("/home/erikg/projects/noteworthy/data/raw/olimpic/olimpic-1.0-synthetic")
STEPS = {c: i for i, c in enumerate("CDEFGAB")}
# onset classes per quarter when building data and training (--grid): 24 holds sixteenths and triplets of eighths and sixteenths, 72 nine-
# tuplets too. A trained model's grid is its onset head's width over MAX_BEATS (grid_of), so models of either grid read alike.
GRID = int(sys.argv[sys.argv.index("--grid") + 1]) if "--grid" in sys.argv else 24
MAX_BEATS = 12
MAX_ONSET = MAX_BEATS * GRID


def grid_of(onset_scores) -> int:
    """The onset grid of a model's onset scores (their last dimension: MAX_BEATS quarters' classes)."""
    return onset_scores.shape[-1] // MAX_BEATS
FEATURES = ["x in bar", "x (crop)", "gap before", "gap after", "staff 2", "rest", "whole-bar rest", "log2 length", "dots", "printed tuplet",
            "chord size", "low pitch", "high pitch", "accidentals", "stem up", "stem down", "beamed", "bar length",
            "beam group size", "place in beam group", "group lengths all equal",
            "exists"]  # the detector's P(the event is there); 1 for symbols read from a file


def height(p):
    return STEPS[p[0]] + 7 * int(p[-1])


def features(bar):
    ev = sorted([e for e in bar.events if not e.grace], key=lambda e: e.x)
    if not ev or any(e.x != e.x for e in ev):
        return None
    x0, x1 = ev[0].x, ev[-1].x
    span = max(x1 - x0, 1e-3)
    group = {}
    for e in ev:
        if e.beam is not None:
            group.setdefault((e.staff, e.beam), []).append(e)
    rows = []
    for i, e in enumerate(ev):
        members = group.get((e.staff, e.beam), [e]) if e.beam is not None else [e]
        hs = [height(p) for p in e.pitches] or [0]
        length = e.drawn if e.drawn is not None else bar.length
        rows.append([(e.x - x0) / span, e.x * 10, (e.x - ev[i - 1].x) * 100 if i else 0.0, (ev[i + 1].x - e.x) * 100 if i + 1 < len(ev) else 0.0,
                     float(e.staff == "2"), float(e.rest), float(e.drawn is None), math.log2(float(length)), e.dots, float(e.drawn is not None and
                     e.drawn.denominator % 3 == 0), len(e.pitches), (min(hs) - 28) / 10, (max(hs) - 28) / 10, e.accidentals,
                     float(e.stem == "up"), float(e.stem == "down"), float(e.beam is not None), float(bar.length),
                     float(len(members)), float(members.index(e)) / max(1, len(members) - 1), float(len({m.drawn for m in members}) == 1),
                     getattr(e, "exists", 1.0)])
    return torch.tensor(rows, dtype=torch.float32), [e.onset for e in ev], ev


NOISE = "--noise" in sys.argv
NOISE_RATES = (0.0, 0.02, 0.05, 0.10)


def with_simulated_detector(bar, key: str) -> None:
    """A training bar as a simulated detector might give it (detector_sim): per bar one rate from NOISE_RATES, for existence (faint and
    spurious events) and durations alike. Spurious events get no targets: no moment or voice shared, onset and rank ignored."""
    rate = NOISE_RATES[zlib.crc32(key.encode()) % len(NOISE_RATES)]
    if rate:
        with_existence_noise(bar, rate, key)
        with_duration_noise(bar, rate, key)


def main():
    global SOURCE
    if "--source" in sys.argv:
        SOURCE = Path(sys.argv[sys.argv.index("--source") + 1])
    names = Path(sys.argv[1]).read_text().split()
    xs = {r["name"]: r["x"] for r in map(json.loads, open(sys.argv[2]))}
    bars = []
    for name in names:
        if not xs.get(name):
            continue
        try:
            got = bars_of(str(SOURCE / f"{name}.musicxml"), xs[name])
        except Exception:
            continue
        for b, bar in enumerate(got):
            random.Random(f"{name}/{b}").shuffle(bar.events)  # file order (voice 1 before voice 2 at one x) is not on the page
            if NOISE:
                with_simulated_detector(bar, f"{name}/{b}")
            f = features(bar)
            if f is None or len(f[1]) < 2 or len(f[1]) > 96:
                continue
            ev = f[2]
            real = [not getattr(e, "spurious", False) for e in ev]
            onsets = f[1]
            same = torch.tensor([[ra and rc and a == c for c, rc in zip(onsets, real)] for a, ra in zip(onsets, real)], dtype=torch.bool)
            multi = any(len({e.voice for e in bar.events if e.staff == s and not e.grace and not getattr(e, "spurious", False)}) > 1 for s in ("1", "2"))
            voice = torch.tensor([[ra and rc and a.staff == c.staff and a.voice == c.voice for c, rc in zip(ev, real)] for a, ra in zip(ev, real)],
                                 dtype=torch.bool)
            onset = torch.tensor([min(int(o * GRID), MAX_ONSET - 1) if r and (o * GRID).denominator == 1 else -100 for o, r in zip(onsets, real)])
            ranks = {}
            for staff in {e.staff for e in ev}:
                for r, v in enumerate(sorted({e.voice for e, re_ in zip(ev, real) if re_ and e.staff == staff}, key=int)):
                    ranks[staff, v] = r
            rank = torch.tensor([min(ranks[e.staff, e.voice], 2) if r else -100 for e, r in zip(ev, real)])
            bars.append({"name": name, "bar": b, "x": f[0], "same": same, "voice": voice, "onset": onset, "rank": rank, "multi": multi})
    torch.save(bars, sys.argv[3])
    print(len(bars), "bars", sum(b["multi"] for b in bars), "multi-voice;", len(drawn.METER_UNKNOWN), "systems given 4/4 for want of a meter")


if __name__ == "__main__":
    main()
