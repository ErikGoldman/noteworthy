"""How the assembler with the grouping model holds up when the symbols are imperfect, as a detector's would be (2026-11-26). Each kind of
noise applied to the drawn events before assembly: x moved by Gaussian noise (share of the crop's width), a share of events dropped, a share of
stems flipped. Scored as assemble.py on dev's no-hidden-tuplet bars (a dropped note counts as an error, as it would be).
usage: noise.py NAMES X.jsonl MODEL.pt [--dim N --layers N]"""
import copy, json, random, sys
from collections import Counter, defaultdict
from pathlib import Path
import torch
import assemble as A
import assemble_model3 as M
from drawn import bars_of
from grouping_data import features
from grouping_model import Grouper, load_grouper

NOISES = [("none", 0, 0, 0), ("x 0.0005", 0.0005, 0, 0), ("x 0.001", 0.001, 0, 0), ("x 0.002", 0.002, 0, 0), ("x 0.004", 0.004, 0, 0),
          ("drop 1%", 0, 0.01, 0), ("drop 3%", 0, 0.03, 0), ("stems 5% flipped", 0, 0, 0.05), ("x 0.001 + drop 1% + stems 5%", 0.001, 0.01, 0.05)]


def noisy(bar, sx, drop, flip, rng):
    b = copy.deepcopy(bar)
    b.events = [e for e in b.events if e.grace or rng.random() >= drop]
    for e in b.events:
        e.x += rng.gauss(0, sx) if sx else 0
        if flip and e.stem in ("up", "down") and rng.random() < flip:
            e.stem = "down" if e.stem == "up" else "up"
    return b


def main():
    args = sys.argv
    names = Path(args[1]).read_text().split()
    xs = {r["name"]: r["x"] for r in map(json.loads, open(args[2]))}
    dim = int(args[args.index("--dim") + 1]) if "--dim" in args else 128
    layers = int(args[args.index("--layers") + 1]) if "--layers" in args else 4
    device = torch.device("cuda")
    model = load_grouper(args[3], dim, layers, device)
    bars = []
    for name in names:
        if xs.get(name):
            bars += [b for b in bars_of(str(A.SOURCE / f"{name}.musicxml"), xs[name])
                     if not any(e.x != e.x for e in b.events) and features(b) is not None and len(features(b)[2]) >= 2 and A.kind(b)[1] == 'no hidden tuplet']
    for label, sx, drop, flip in NOISES:
        rng = random.Random(0); c = defaultdict(Counter)
        for bar in bars:
            nb = noisy(bar, sx, drop, flip, rng)
            k = A.kind(bar)[0]; t = A.truth(bar)
            a = M.assembled(nb, model, device) if features(nb) is not None and len(features(nb)[2]) >= 2 else {}
            c[k]['n'] += 1; c[k]['v'] += t == a; c[k]['a'] += A.plain(t) == A.plain(a)
        print(f"{label:32}" + "   ".join(f"{k}: {100*v['v']/v['n']:5.1f}% (any voice {100*v['a']/v['n']:5.1f}%)" for k, v in sorted(c.items())), flush=True)


if __name__ == "__main__":
    main()
