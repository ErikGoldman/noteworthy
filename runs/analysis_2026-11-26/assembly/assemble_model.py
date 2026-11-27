"""The assembler with the grouping model's columns (2026-11-26): the bar's events grouped by the model (connected pairs above 0.5),
columns ordered by their mean x, then assemble.py's time rule, one-voice staves end to end, and seating. Scored as assemble.py.
usage: assemble_model.py NAMES X.jsonl GROUPER.pt"""
import json, sys
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path
import torch
import assemble as A
from drawn import bars_of
from grouping_data import features
from grouping_model import Grouper, groups


def assembled(bar, model, device):
    f = features(bar)
    ev = f[2]
    with torch.no_grad():
        p = torch.sigmoid(model(f[0][None].to(device), torch.zeros(1, len(ev), dtype=torch.bool, device=device)))[0].cpu()
    p = (p + p.T) / 2
    g = groups(p, len(ev))
    cols = defaultdict(list)
    for e, k in zip(ev, g):
        cols[k].append(e)
    columns = sorted(cols.values(), key=lambda c: sum(e.x for e in c) / len(c))
    onset, voices = A.timing(columns, bar)
    out = defaultdict(set)
    for staff, lanes in voices.items():
        for rank, lane in enumerate(lanes):
            for e in lane:
                for p_ in e.pitches:
                    out[staff, rank].add((p_, onset[id(e)]))
    return {k: v for k, v in out.items() if v}


def main():
    names = Path(sys.argv[1]).read_text().split()
    xs = {r["name"]: r["x"] for r in map(json.loads, open(sys.argv[2]))}
    device = torch.device("cuda")
    model = Grouper().to(device); model.load_state_dict(torch.load(sys.argv[3])); model.eval()
    c = defaultdict(Counter)
    for name in names:
        if not xs.get(name):
            continue
        for bar in bars_of(str(A.SOURCE / f"{name}.musicxml"), xs[name]):
            if any(e.x != e.x for e in bar.events) or features(bar) is None:
                continue
            k = A.kind(bar); t = A.truth(bar)
            a = assembled(bar, model, device) if k[1] == 'no hidden tuplet' else {}
            c[k]['bars'] += 1; c[k]['right in voices'] += t == a; c[k]['any voice'] += A.plain(t) == A.plain(a)
    for k, v in sorted(c.items()):
        print(f"  {k[0]:12} {k[1]:17} {v['bars']:5} bars: right in their voices {100*v['right in voices']/v['bars']:5.1f}%, any voice {100*v['any voice']/v['bars']:5.1f}%")


if __name__ == "__main__":
    main()
