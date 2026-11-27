"""The assembler with a grouping model on two engravers' layouts of OLiMPiC dev (2026-11-26): Verovio's (x_head.jsonl) and MuseScore's
(x_musescore.jsonl, notes only), on the bars without rests both can place, no hidden tuplet. usage: engravers.py MODEL.pt DIM LAYERS"""
import json, sys, torch
from pathlib import Path
from collections import Counter, defaultdict
import assemble as A
import assemble_model3 as M
from drawn import bars_of
from grouping_data import features
from grouping_model import Grouper, groups, load_grouper
names = Path('../../analysis_2026-11-25/arc_pairs/paired_names.txt').read_text().split()
dev = torch.device('cuda'); model = load_grouper(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), dev)
layouts = {src: {r["name"]: r["x"] for r in map(json.loads, open(src))} for src in ('x_head.jsonl', 'x_musescore.jsonl')}
both = {}
for src, xs in layouts.items():
    for name in names:
        for b, bar in enumerate(bars_of(str(A.SOURCE / f"{name}.musicxml"), xs[name])):
            ok = not any(e.rest for e in bar.events) and not any(e.x != e.x for e in bar.events) and features(bar) is not None \
                and len(features(bar)[2]) >= 2 and A.kind(bar)[1] == 'no hidden tuplet'
            both.setdefault((name, b), {})[src] = bar if ok else None
keys = [k for k, v in both.items() if all(v.get(s) is not None for s in layouts)]
for src in layouts:
    c = defaultdict(Counter)
    for k in keys:
        bar = both[k][src]; kind = A.kind(bar)[0]; t = A.truth(bar); a = M.assembled(bar, model, dev)
        c[kind]['n'] += 1; c[kind]['v'] += t == a; c[kind]['a'] += A.plain(t) == A.plain(a)
    print(f"{src:20}" + "   ".join(f"{k}: {v['n']} bars, {100*v['v']/v['n']:.1f}% (any voice {100*v['a']/v['n']:.1f}%)" for k, v in sorted(c.items())))
