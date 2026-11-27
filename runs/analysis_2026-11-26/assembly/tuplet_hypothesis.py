"""Hidden triplets as a hypothesis (2026-11-26, the user's idea): in a voice whose drawn lengths overfill the bar, beam groups of equal notes are
read as triplets (two thirds of their drawn length), the fewest groups that make the voice fit, groups of 3 and 6 tried before groups of 2.
Checked here on the true voices (oracle voices; what the hypothesis alone can do): a voice is right when every event's length comes out its true
length. usage: tuplet_hypothesis.py NAMES X.jsonl"""
import itertools, json, sys
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path
import assemble as A
from drawn import bars_of


def as_triplets(events, bar_length):
    """The events' lengths with the fewest beam groups read as triplets that make them fill the bar no more than its length (exactly, if possible);
    None if no choice fits."""
    drawn = {id(e): (e.drawn if e.drawn is not None else bar_length) for e in events}
    total = sum(drawn.values())
    if total <= bar_length:
        return drawn
    groups = defaultdict(list)
    for e in events:
        if e.beam is not None and not e.rest:
            groups[e.beam].append(e)
    candidates = [g for g in groups.values() if len({e.drawn for e in g}) == 1 and len(g) in (2, 3, 6)]
    candidates.sort(key=lambda g: len(g) == 2)  # groups of 3 and 6 first
    for k in range(1, len(candidates) + 1):
        fits = []
        for chosen in itertools.combinations(candidates, k):
            lengths = dict(drawn)
            for g in chosen:
                for e in g:
                    lengths[id(e)] = drawn[id(e)] * Fraction(2, 3)
            t = sum(lengths.values())
            if t == bar_length:
                return lengths
            if t < bar_length:
                fits.append(lengths)
        if fits:
            return fits[0]
    return None


def main():
    names = Path(sys.argv[1]).read_text().split()
    xs = {r["name"]: r["x"] for r in map(json.loads, open(sys.argv[2]))}
    c = Counter()
    for name in names:
        for bar in bars_of(str(A.SOURCE / f"{name}.musicxml"), xs[name]):
            if A.kind(bar)[1] != 'hidden tuplet':
                continue
            by = defaultdict(list)
            for e in bar.events:
                if not e.grace:
                    by[e.staff, e.voice].append(e)
            all_ok = True
            for events in by.values():
                if not any(e.hidden_ratio for e in events):
                    continue
                c['voices with a hidden tuplet'] += 1
                lengths = as_triplets(events, bar.length)
                if lengths is None:
                    c['no choice fits'] += 1; all_ok = False; continue
                ok = all(lengths[id(e)] == e.true_length for e in events if e.drawn is not None)
                c['lengths right' if ok else 'lengths wrong'] += 1
                all_ok &= ok
            c['bars'] += 1; c['bars with every voice right'] += all_ok
    print(dict(c))


if __name__ == "__main__":
    main()
