"""Why one-voice bars fail end to end (2026-11-26): detected_bars' pipeline (detected_bars.system_events, pitch read as it is by default) on
dev, each failing one-voice bar sorted by the first thing found wrong in it:
  pitch     a detected head whose read pitch differs from the true head's it sits on (within half an interline): its step or octave, or only
            its alteration;
  pitches   a head missed or invented (the bar's pitches differ otherwise);
  times     a detected event's drawn length differs from the true one at its place (a duration misread; a printed tuplet's notes are drawn
            with its ratio, so a printed tuplet read at its plain length counts here and is named), a rest missed or invented, or neither
            (assembly).
usage: e2e_failures.py SEG_MODEL.pt SEG_DEV_DIR CALIBRATION.json GROUPER.pt [N_SYSTEMS]"""
import json, math, sys
from collections import Counter
from pathlib import Path
import cv2, torch
sys.argv += ["--lattice"]
import assemble as A
import assemble_model3 as M
import detected_bars as D
from drawn import Bar, bars_of
from grouping_data import features
from read_pitch import STEPS


def pitch_mistake(chords, row, bar_range, W) -> str | None:
    """The first head in the bar whose read pitch is not the true head's under it: 'step or octave' or 'alteration'; None if none."""
    L = row["interline"]
    truth = [t for t in row["instances"] if t["kind"] == "notehead" and t.get("pitch")]
    for ch in chords:
        if ch["rest"]:
            continue
        for h, p in zip(ch["heads"], ch["pitches"]):
            x = (h["cx"] - D.HALF_HEAD_INTERLINES * L) / W
            if not bar_range[0] <= x < bar_range[1] or p == D.NO_PITCH:
                continue
            t = min(truth, key=lambda t: math.hypot(t["cx"] - h["cx"], t["cy"] - h["cy"]), default=None)
            if t is None or math.hypot(t["cx"] - h["cx"], t["cy"] - h["cy"]) > 0.5 * L or p == t["pitch"]:
                continue
            same_step = STEPS.index(p[0]) + 7 * int(p[-1]) == STEPS.index(t["pitch"][0]) + 7 * int(t["pitch"][-1])
            return "alteration" if same_step else "step or octave"
    return None


def main():
    seg_model, dev_dir, calibration, grouper = sys.argv[1:5]
    limit = int(sys.argv[5]) if len(sys.argv) > 5 and sys.argv[5].isdigit() else None
    dev = torch.device("cuda")
    det = D.load_detector(seg_model, dev)
    model = D.load_grouper(grouper, 192, 6, dev)
    exists_of = D.calibrated(json.loads(Path(calibration).read_text()))
    c, examples, meter_of_song = Counter(), {}, {}
    rows = sorted((r for r in map(json.loads, open(Path(dev_dir) / "index.jsonl")) if "failed" not in r), key=D.reading_order)[:limit]
    for row in rows:
        image = cv2.imread(str(Path(dev_dir) / f"{row['stem']}.png"), cv2.IMREAD_GRAYSCALE); W = image.shape[1]
        reading = D.system_events(row, image, det, dev, exists_of, dev_dir)
        chords = reading.chords
        for bar, mine_bar, aligned in D.system_bars(row, W, reading, meter_of_song):
            if A.kind(bar)[0] != "one-voice":
                continue
            c["bars"] += 1
            if not aligned:
                c["bar count read wrong"] += 1; examples.setdefault("bar count read wrong", []).append((row["name"], [])); continue
            mine = mine_bar.events
            t = A.truth(bar)
            a = M.assembled(mine_bar, model, dev) if len(mine) >= 2 else {}
            if t == a:
                continue
            span = (min((e.x for e in mine), default=0), max((e.x for e in mine), default=0) + 1e-9)
            why = pitch_mistake(chords, row, span, W)
            if why:
                why = "pitch: " + why
            elif mine_bar.length != bar.length:
                why = "bar length read wrong"
            else:
                true_p = Counter(p for v in t.values() for p, _ in v); our_p = Counter(p for v in a.values() for p, _ in v)
                if true_p != our_p:
                    missing, extra = true_p - our_p, our_p - true_p
                    why = "pitches: " + ("a head missed" if missing and not extra else "a head invented" if extra and not missing else "missed and invented")
                else:
                    real = [e for e in bar.events if not e.grace and e.x == e.x]
                    at = lambda e: min(mine, key=lambda o: abs(o.x - e.x) + (o.staff != e.staff), default=None)
                    wrong = [(e, o) for e in real if (o := at(e)) is not None and abs(o.x - e.x) < 0.01 and o.rest == e.rest and o.drawn != e.drawn]
                    printed = [e for e, o in wrong if e.drawn is not None and e.drawn.denominator % 3 == 0]
                    rests_true = sum(e.rest for e in real); rests_ours = sum(e.rest and getattr(e, "exists", 1) >= 0.5 for e in mine)
                    why = ("times: a printed tuplet read at its plain length" if printed else "times: a duration misread" if wrong else
                           "times: a rest missed" if rests_true > rests_ours else "times: a rest invented" if rests_ours > rests_true else
                           "times: neither (assembly)")
            c[why] += 1
            examples.setdefault(why, []).append((row["name"], [round(e.x, 4) for e in mine][:1]))
    n = c.pop("bars")
    print(f"{n} one-voice bars, {sum(c.values())} wrong ({100 * sum(c.values()) / n:.1f}%):")
    for k, v in c.most_common():
        print(f"  {v:5}  {100 * v / n:5.1f}% of bars  {k}   e.g. {examples[k][0]}")
    Path("e2e_failure_examples.json").write_text(json.dumps(examples))


if __name__ == "__main__":
    main()
