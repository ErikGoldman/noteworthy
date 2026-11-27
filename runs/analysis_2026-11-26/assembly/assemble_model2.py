"""The assembler with all three of the model's heads (2026-11-26): columns from same-moment pairs; each column's time from the onset head
(the class with the highest summed log-probability over the column's events) or from the time rule; each staff's voices from same-voice
pairs (connected above 0.5) or from seating. Every combination is scored, as assemble.py scores. usage: assemble_model2.py NAMES X.jsonl MODEL.pt"""
import json, sys
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path
import torch
import assemble as A
from drawn import bars_of
from grouping_data import GRID, features
from grouping_model import Grouper, groups


def readings(bar, model, device):
    f = features(bar); ev = f[2]; m = len(ev)
    with torch.no_grad():
        same, voice, onset = model(f[0][None].to(device), torch.zeros(1, m, dtype=torch.bool, device=device))
    same = torch.sigmoid(same[0]).cpu(); same = (same + same.T) / 2
    voice = torch.sigmoid(voice[0]).cpu(); voice = (voice + voice.T) / 2
    logp = torch.log_softmax(onset[0].float(), -1).cpu()
    g = groups(same, m)
    cols = defaultdict(list)
    for i, k in enumerate(g):
        cols[k].append(i)
    columns = sorted(cols.values(), key=lambda c: sum(ev[i].x for i in c) / len(c))
    col_events = [[ev[i] for i in c] for c in columns]
    rule_onset, rule_voices = A.timing(col_events, bar)
    model_onset = {}
    for c in columns:
        t = Fraction(int(logp[c].sum(0).argmax()), GRID)
        for i in c:
            model_onset[id(ev[i])] = t
    def model_voices(onset):
        out = {}
        for staff in sorted({e.staff for e in ev}):
            idx = [i for i, e in enumerate(ev) if e.staff == staff]
            sub = groups(voice[idx][:, idx], len(idx))
            lanes = defaultdict(list)
            for i, k in zip(idx, sub):
                lanes[k].append(ev[i])
            lanes = list(lanes.values())
            def height(lane):
                hs = [A.pitch_height(p) for e in lane for p in e.pitches]
                return sum(hs) / len(hs) if hs else -99
            out[staff] = sorted(lanes, key=height, reverse=True)
        return out
    def seated(onset):
        return {staff: A.seated([e for e in ev if e.staff == staff], onset) for staff in sorted({e.staff for e in ev})}
    return {"rule times, seating": (rule_onset, rule_voices), "rule times, model voices": (rule_onset, model_voices(rule_onset)),
            "model times, seating": (model_onset, seated(model_onset)), "model times, model voices": (model_onset, model_voices(model_onset))}


def as_sets(onset, voices):
    out = defaultdict(set)
    for staff, lanes in voices.items():
        for rank, lane in enumerate(lanes):
            for e in lane:
                for p in e.pitches:
                    out[staff, rank].add((p, onset[id(e)]))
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
            if any(e.x != e.x for e in bar.events) or features(bar) is None or len(features(bar)[2]) < 2:
                continue
            k = A.kind(bar); t = A.truth(bar)
            for way, (onset, voices) in readings(bar, model, device).items():
                a = as_sets(onset, voices)
                c[k, way]['bars'] += 1; c[k, way]['voices'] += t == a; c[k, way]['any'] += A.plain(t) == A.plain(a)
    for k, v in sorted(c.items()):
        print(f"  {k[0][0]:12} {k[0][1]:17} {k[1]:28} {v['bars']:5} bars: right in their voices {100*v['voices']/v['bars']:5.1f}%, any voice {100*v['any']/v['bars']:5.1f}%")


if __name__ == "__main__":
    main()
