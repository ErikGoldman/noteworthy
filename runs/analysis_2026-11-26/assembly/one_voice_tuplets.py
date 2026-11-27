"""Why one-voice bars with a hidden tuplet fail (2026-11-26), with grouper9.pt and assemble_model3's defaults. Per bar: which timing path ran (the
time rule, or the model's onsets explained by durations), whether the columns were right, and at the first column whose time is wrong: what the
event is (a hidden-triplet note or rest, or a plain one), whether its true time is in the model's 3 likeliest for that column, and whether it is
where an earlier event ends (drawn length or two thirds of it). usage: one_voice_tuplets.py NAMES X.jsonl MODEL.pt [--show N]"""
import json, sys
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path
import torch
import assemble as A
import assemble_model3 as M
from drawn import bars_of
from grouping_data import GRID, features
from grouping_model import Grouper, groups, load_grouper


def timings(bar, model, device):
    f = features(bar); ev = f[2]; m = len(ev)
    with torch.no_grad():
        same, voice, onset, _ = model(f[0][None].to(device), torch.zeros(1, m, dtype=torch.bool, device=device))
    same = torch.sigmoid(same[0]).cpu(); same = (same + same.T) / 2
    voice = torch.sigmoid(voice[0]).cpu(); voice = (voice + voice.T) / 2
    logp = torch.log_softmax(onset[0].float(), -1).cpu()
    cols = defaultdict(list)
    for i, k in enumerate(groups(same, m)):
        cols[k].append(i)
    columns = sorted(cols.values(), key=lambda c: sum(ev[i].x for i in c) / len(c))
    rule_of = A.timing([[ev[i] for i in c] for c in columns], bar)[0] if M.rule_fills(ev, bar, voice) else None
    if rule_of is not None and M.rule_agrees(rule_of, ev, columns, logp):
        return ev, columns, logp, rule_of, 'time rule'
    return ev, columns, logp, M.explained_timing(ev, columns, logp), 'rule offered, model disagreed' if rule_of else 'model'


def first_wrong(ev, columns, logp, onset_of):
    """(column index, column) of the first column whose time is wrong, in x order; None if all are right."""
    for k, c in enumerate(columns):
        if any(onset_of[id(ev[i])] != ev[i].onset for i in c):
            return k, c
    return None


def describe(e):
    what = 'rest' if e.rest else 'note'
    return f"hidden-triplet {what}" if e.hidden_ratio else f"plain {what}"


def main():
    names = Path(sys.argv[1]).read_text().split()
    xs = {r["name"]: r["x"] for r in map(json.loads, open(sys.argv[2]))}
    show = int(sys.argv[sys.argv.index("--show") + 1]) if "--show" in sys.argv else 0
    device = torch.device('cuda'); model = load_grouper(sys.argv[3], 192, 6, device)
    right, wrong, details = Counter(), Counter(), Counter(); shown = 0
    for name in names:
        for b, bar in enumerate(bars_of(str(A.SOURCE / f"{name}.musicxml"), xs[name])):
            if A.kind(bar) != ('one-voice', 'hidden tuplet') or any(e.x != e.x for e in bar.events):
                continue
            f = features(bar)
            if f is None or len(f[2]) < 2:
                continue
            ev, columns, logp, onset_of, path = timings(bar, model, device)
            ok = A.truth(bar) == M.assembled(bar, model, device)
            gaps = any(sum(e.true_length for e in ev if e.staff == s and not e.grace) < bar.length for s in {e.staff for e in ev})
            if ok:
                right[path, 'a staff underfills' if gaps else 'staves fill'] += 1
                continue
            grouping_ok = all((columns_of := {i: k for k, c in enumerate(columns) for i in c}) and
                              (columns_of[i] == columns_of[j]) == (ev[i].onset == ev[j].onset) for i in range(len(ev)) for j in range(len(ev)))
            fw = first_wrong(ev, columns, logp, onset_of)
            if not grouping_ok:
                cause = 'columns wrong'
            elif fw is None:
                cause = 'times right, notes or seating wrong'
            else:
                k, c = fw; e = ev[c[0]]
                top = torch.topk(logp[c].sum(0), 3).indices.tolist()
                in_top = e.onset * GRID in top
                ends = {x.onset + x.drawn * r for x in ev if x.drawn is not None and x.onset < e.onset for r in M.RATIOS} | {Fraction(0)}
                cause = (f"first wrong time on a {describe(e)}; truth {'in' if in_top else 'not in'} the model's top 3; "
                         f"{'an earlier event ends there' if e.onset in ends else 'no earlier event ends there'}")
                if path == 'time rule':
                    cause = 'time rule used, ' + cause
            wrong[cause] += 1
            details[path] += 1
            details['a staff underfills' if gaps else 'staves fill'] += 1
            if shown < show and fw is not None and grouping_ok:
                shown += 1
                k, c = fw
                print(f"--- {name} bar {b} ({bar.length} beats), {path}; first wrong column {k}")
                for i, e in sorted(enumerate(ev), key=lambda ie: (ie[1].staff, ie[1].onset)):
                    mark = '  <-- first wrong' if i in c else ''
                    print(f"   staff {e.staff} {('rest' if e.rest else ' '.join(e.pitches)):12} drawn {str(e.drawn):5} "
                          f"{'triplet' if e.hidden_ratio else '       '} true {str(e.onset):5} ours {str(onset_of[id(e)]):5}{mark}")
    n_r, n_w = sum(right.values()), sum(wrong.values())
    print(f"\n{n_r} right, {n_w} wrong of {n_r + n_w}")
    print("right, by path:", dict(right))
    print("wrong, by path and fill:", dict(details))
    for k, v in wrong.most_common():
        print(f"{v:4}  {k}")


if __name__ == "__main__":
    main()
