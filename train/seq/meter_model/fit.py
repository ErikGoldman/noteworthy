"""Fits the meter model's parameters (params.py) on the reader's readings of held-out renders (eval/meter_reads.py):
every system of the unseen held-out PDMX piano scores eval/meter_renders.py draws, read clean and through training's
augmentation. Deterministic: fixed folds, one thread per fit.

- the slip model (slip_model): EM over alignments (alignment.py), its penalties chosen by cross-validated log-loss, five
  folds by score;
- dropped notes' value steps (drop_steps) and the "gap left out" slip (gap_slip);
- the rhythm prior of the renders' labels (rhythm_prior), clean drawings only;
- the signature channel (signature_channel).
The all-hidden second drawings of a system ("<k>h") are left out of the prior and the signature channel: copies, not
more music.

usage: python -m seq.meter_model.fit READS_DIR OUT_DIR [--workers N]   (from train/, CPU; peak about 7 GB)"""
from __future__ import annotations

import argparse, json, math, multiprocessing as mp
from collections import Counter, defaultdict
from dataclasses import asdict
from pathlib import Path

import numpy as np
import torch
from scipy.special import betaln

from ..lmx_tuplets import measure_spans
from .alignment import Pair, background_of, forward_backward, lattice, pairs_of, viterbi
from .events import voice_bars
from .meters import meters_in_force, written_meter
from .params import DROPS, PRIOR, SIGNATURE, save_gap, save_slip_model
from .rhythm import group_member_kinds, is_group, units
from .slips import (DROP, LABEL_NAMES, OTHER_EDIT_SHARE, OTHER_NAMES, READ_NAMES, SUBST, VALUE_STEPS, GapSlip, Logistic,
                    Model, Softmax, value_step)
from .timing import in_bar, interior_gaps, layout, timings

LOOKS = ("clean", "aug")
FOLDS = 5
EM_ITERS = 4
LAMBDAS = [(1e-6, 1e-5), (1e-5, 1e-4), (1e-4, 1e-3), (1e-3, 1e-2), (1e-2, 1e-1)]   # (family, own) penalties tried
PRIOR_SMOOTH = 0.5
SIGNATURE_PRIOR_RATE, SIGNATURE_PRIOR_WEIGHT = 0.01, 100


def reads(folder: Path, looks=LOOKS) -> list[tuple[str, str, str, str, str]]:
    """(score, look, name, label, reading) of every read system, in a fixed order."""
    rows = []
    for look in looks:
        for path in sorted(folder.glob(f"{look}_[0-9]*.json")):
            for name, r in json.loads(path.read_text()).items():
                rows.append((name.split("/")[0], look, name, r["label"], r["read"]))
    return rows


def is_second_drawing(name: str) -> bool:
    return name.endswith("h")


# ---- the slip model -------------------------------------------------------------------------------------------------

def built_pairs(rows) -> tuple[list[Pair], Counter]:
    pairs, counts = [], Counter()
    for unit, look, name, label, read in rows:
        ps, c = pairs_of(unit, look, name, label, read)
        pairs += ps; counts += Counter({f"{look} {k}": v for k, v in c.items()}); counts[f"{look} systems"] += 1
    return pairs, counts


def initial_model(pairs) -> Model:
    return Model(Softmax(len(LABEL_NAMES), 1e-3, 1e-2), Logistic(len(READ_NAMES), 1e-3),
                 Logistic(len(OTHER_NAMES), 1e-3, -3.0), background_of(pairs))


def mark_unalignable(pairs, model: Model) -> Counter:
    """A voice whose best alignment holds more unexplained edits than OTHER_EDIT_SHARE of its events (three or more)
    is a voice failure ("other"), not a run of slips."""
    c = Counter()
    for p in pairs:
        if p.other or len(p.lab.events) < 3:
            continue
        lt = lattice(p, model)
        # typed slips (a run of hidden triplets read plain changes every event) are not a voice failure: only edits
        # no slip type explains count (drops, additions, other substitutions)
        changed = sum(1 for mv in viterbi(lt, model) if mv[0] in ("D", "I") or (mv[0] == "M" and lt.typ[mv[1], mv[2]] == SUBST))
        if changed > OTHER_EDIT_SHARE * len(p.lab.events):
            p.other, p.red = "most of the voice unexplained", None
            c[f"{p.look} other: most of the voice unexplained"] += 1
    return c


def e_step(pairs, model: Model):
    """Weighted rows for the M-step: outcome rows (features, mask, class, weight) and added rows; the log-likelihood."""
    OX, OM, OY, OW, IX, IY, IW, loglik = [], [], [], [], [], [], [], 0.0
    for p in pairs:
        if p.other:
            continue
        lt = lattice(p, model)
        n, m = lt.typ.shape
        pM, pD, pI, Z, _ = forward_backward(lt, model)
        loglik += Z
        def outcome_row(i: int, j: int, outcome: int, weight: float) -> None:
            OX.append(np.concatenate([lt.lx[i], lt.cm[j]])); OM.append(lt.mask[i]); OY.append(outcome); OW.append(weight)
        for i in range(n):
            for j in range(m):
                if pM[i, j] > 1e-4:
                    outcome_row(i, j, lt.typ[i, j], pM[i, j])
            for j in range(m + 1):
                if pD[i, j] > 1e-4:
                    outcome_row(i, j if j < m else m - 1, DROP, pD[i, j])
        for j in range(m):
            IX.append(lt.rx[j]); IY.append(1.0); IW.append(pI[j])
            IX.append(lt.rx[j]); IY.append(0.0); IW.append(1 - pI[j])
    return (np.array(OX), np.array(OM), np.array(OY), np.array(OW)), (np.array(IX), np.array(IY), np.array(IW)), loglik


def fitted(pairs, lam, log=print) -> Model:
    model = initial_model(pairs)
    # the added and other logistics share the family penalty: a fixed 1e-3 for them, never cross-validated, made
    # added under-confident (calibration slope 2.6; 0.96 at 1e-5)
    model.out.lf, model.out.lo = lam
    model.ins.lam = model.oth.lam = lam[0]
    for it in range(EM_ITERS):
        (OX, OM, OY, OW), (IX, IY, IW), ll = e_step(pairs, model)
        model.out.fit(OX, OM, OY, OW)
        model.ins.fit(IX, IY, IW)
        log(f"  EM {it}: log-likelihood {ll:.1f}, outcome rows {len(OY)}")
    X = np.array([p.other_x for p in pairs]); y = np.array([float(p.other is not None) for p in pairs])
    model.oth.fit(X, y, np.ones(len(y)))
    return model


def predictions(pairs, model: Model):
    """Per label event on the best alignment: predicted distribution and observed class; per read event: P(added),
    added?; per voice-bar: P(other), other?"""
    P, Y, IP, IY, OP, OY = [], [], [], [], [], []
    for p in pairs:
        OP.append(math.exp(model.oth.logp(np.array([p.other_x]))[0][0])); OY.append(float(p.other is not None))
        if p.other:
            continue
        lt = lattice(p, model)
        m = lt.typ.shape[1]
        added = set()
        for mv in viterbi(lt, model):
            if mv[0] == "I":
                added.add(mv[1]); continue
            i, j = mv[1], mv[2]
            jj = j if mv[0] == "M" or j < m else m - 1
            x = np.concatenate([lt.lx[i], lt.cm[jj]])[None]
            P.append(np.exp(model.out.logprobs(x, lt.mask[i][None])[0]))
            Y.append(int(lt.typ[i, j]) if mv[0] == "M" else DROP)
        iy, _ = model.ins.logp(lt.rx)
        for j in range(m):
            IP.append(math.exp(iy[j])); IY.append(float(j in added))
    return np.array(P), np.array(Y), np.array(IP), np.array(IY), np.array(OP), np.array(OY)


def log_loss(P, Y, IP, IY, OP, OY) -> float:
    """Of every label event's outcome, every read event added or not and every voice-bar other or not (nats)."""
    return float(-(np.log(np.clip(P[np.arange(len(Y)), Y], 1e-12, 1)).sum()
                   + (IY * np.log(IP) + (1 - IY) * np.log(1 - IP)).sum() + (OY * np.log(OP) + (1 - OY) * np.log(1 - OP)).sum()))


_CV: dict = {}


def fold_job(job):
    """One (penalties, fold) fit in a worker: the fold's test predictions."""
    lam, k = job
    torch.set_num_threads(1)
    pairs, fold_of = _CV["pairs"], _CV["fold_of"]
    model = fitted([p for p in pairs if fold_of[p.unit] != k], lam, log=lambda s: None)
    return lam, k, predictions([p for p in pairs if fold_of[p.unit] == k], model)


def cross_validated_log_loss(pairs, workers: int, log) -> dict:
    """Each penalty pair's log-loss over five folds by score, the folds fitted in parallel (fork: the pairs shared)."""
    units = sorted({p.unit for p in pairs})
    np.random.default_rng(0).shuffle(units)
    _CV["pairs"], _CV["fold_of"] = pairs, {u: k % FOLDS for k, u in enumerate(units)}
    with mp.get_context("fork").Pool(workers) as pool:
        done = pool.map(fold_job, [(lam, k) for lam in LAMBDAS for k in range(FOLDS)])
    out = {}
    for lam in LAMBDAS:
        folds = sorted((d for d in done if d[0] == lam), key=lambda d: d[1])
        out[lam] = log_loss(*(np.concatenate([f[2][i] for f in folds]) for i in range(6)))
        log(f" penalties {lam}: cross-validated log-loss {out[lam]:.1f}")
    return out


def slip_model(rows, workers: int, log) -> tuple[Model, dict]:
    torch.set_num_threads(1)
    pairs, counts = built_pairs(rows)
    log(f"voice-bars: {dict(counts)}")
    unalignable = mark_unalignable(pairs, initial_model(pairs))
    log(f"marked unalignable: {dict(unalignable)}")
    cv = cross_validated_log_loss(pairs, workers, log)
    lam = min(cv, key=cv.get)
    log(f"chosen penalties {lam}")
    report = {"counts": counts + unalignable, "cross-validated log-loss": {str(k): v for k, v in cv.items()},
              "penalties": lam}
    return fitted(pairs, lam, log), report


# ---- dropped notes and gaps -----------------------------------------------------------------------------------------

def dropped_places(label: list, read: list) -> list[int]:
    """Indices i with read == label without label[i] (by rhythm)."""
    if len(label) != len(read) + 1:
        return []
    lr, rr = [e.rhythm() for e in label], [e.rhythm() for e in read]
    return [i for i in range(len(lr)) if lr[:i] + lr[i + 1:] == rr]


def paired_rows(rows):
    """(label voice-bars row, reading's row) per bar, in systems of equal bar count and bars of equal voice count."""
    for _, _, _, label, read in rows:
        (lrows, _), (rrows, _) = voice_bars(label), voice_bars(read)
        if len(lrows) == len(rrows):
            yield from ((lrow, rrow) for lrow, rrow in zip(lrows, rrows) if len(lrow) == len(rrow))


def drop_steps(rows) -> dict:
    """slips.DropSteps from voices whose reading is the label with exactly one event left out (where equal neighbours
    make several places fit, each counts equally): the dropped event's value step from its neighbour, by whether
    that neighbour is beamed; smoothed by one per step."""
    steps, c = defaultdict(Counter), Counter()
    for lrow, rrow in paired_rows(rows):
        for lv, rv in zip(lrow, rrow):
            places = dropped_places(lv.events, rv.events)
            if not places or len(lv.events) < 2:
                continue
            c["voices with one event dropped"] += 1
            for i in places:
                e, nb = lv.events[i], lv.events[i - 1] if i else lv.events[i + 1]
                steps["beamed" if nb.beamed else "plain"][value_step(e.base, nb.base)] += 1 / len(places)
    table = {ctx: {s: (steps[ctx][s] + 1) / (sum(steps[ctx].values()) + len(VALUE_STEPS)) for s in VALUE_STEPS}
             for ctx in ("beamed", "plain")}
    return {"p": table, "counts": {k: dict(v) for k, v in steps.items()}, **c}


def drawn_rhythms(events, timing):
    return [e.rhythm() for e, shown in zip(events, timing.drawn) if shown]


def paired_timed_voices(label: str, read: str):
    """(label voice, its timing, reading voice, its timing, the label bar's other voices' drawn onsets) per pair."""
    (lrows, _), (rrows, _) = voice_bars(label), voice_bars(read)
    if len(lrows) != len(rrows):
        return
    for lrow, rrow, ltr, rtr in zip(lrows, rrows, timings(label), timings(read)):
        if len(lrow) != len(rrow):
            continue
        onsets = [in_bar(layout(v.events, t), t) for v, t in zip(lrow, ltr)]
        for i, (lv, rv, ltim, rtim) in enumerate(zip(lrow, rrow, ltr, rtr)):
            others = set().union(*(o for j, o in enumerate(onsets) if j != i)) | {0}
            yield lv, ltim, rv, rtim, others


def gap_slip(rows) -> tuple[GapSlip, dict]:
    """slips.GapSlip: share, of label voices with a gap between two drawn events (timing.interior_gaps); left_out, of
    label voices with one such gap whose drawn events the reading has with the same rhythms, those whose reading has
    every note from the gap on earlier by the gap; aligned, of label voices with one such gap, those whose notes from
    the gap on all start where a drawn note of another voice of the bar starts. The last two smoothed by one each way."""
    c = Counter()
    for _, _, _, label, read in rows:
        for lv, ltim, rv, rtim, others in paired_timed_voices(label, read):
            gaps = interior_gaps(lv.events, ltim)
            c["label voices"] += 1
            c["label voices with a gap"] += bool(gaps)
            if len(gaps) != 1:
                continue
            k, d = gaps[0]
            lay = layout(lv.events, ltim)
            first_after = sum(ltim.drawn[:k])
            c["one gap"] += 1
            c["one gap, aligned"] += all(ltim.start + o in others for o, *_ in lay[first_after:])
            if drawn_rhythms(lv.events, ltim) != drawn_rhythms(rv.events, rtim):
                continue
            read_layout = layout(rv.events, rtim)
            left_out = tuple((o - d if i >= first_after else o, *rest) for i, (o, *rest) in enumerate(lay))
            c["one gap, same drawn rhythms"] += 1
            c["one gap, same drawn rhythms: " + ("kept" if read_layout == lay else "left out" if read_layout == left_out
                                                 else "other timing")] += 1
    gap = GapSlip(share=c["label voices with a gap"] / c["label voices"],
                  left_out=(c["one gap, same drawn rhythms: left out"] + 1) / (c["one gap, same drawn rhythms"] + 2),
                  aligned=(c["one gap, aligned"] + 1) / (c["one gap"] + 2))
    return gap, dict(c)


# ---- the rhythm prior -----------------------------------------------------------------------------------------------

def group_rate_spread(groups: list[int], totals: list[int]) -> tuple[float, float]:
    """p0 and alpha of the beta-binomial that fits each score's group units out of its units best."""
    p0 = sum(groups) / sum(totals)
    best = None
    for alpha in np.exp(np.linspace(math.log(0.01), math.log(1e4), 400)):
        ll = sum(betaln(k + alpha * p0, n - k + alpha * (1 - p0)) - betaln(alpha * p0, alpha * (1 - p0))
                 for k, n in zip(groups, totals))
        if best is None or ll > best[0]:
            best = (ll, float(alpha))
    return p0, best[1]


def labels_by_score(clean_rows) -> list[tuple[str, list[str]]]:
    """Per score, its systems' labels in order."""
    by = defaultdict(dict)
    for score, _, name, label, _ in clean_rows:
        if not is_second_drawing(name):
            by[score][int(name.split("/")[1])] = label
    return [(score, [systems[k] for k in sorted(systems)]) for score, systems in sorted(by.items())]


def rhythm_prior(clean_rows) -> dict:
    """The renders' labels as the prior channel.Prior loads:
    - the rhythm of a voice-bar as a first-order Markov chain over units (rhythm.units), one chain per meter class
      (simple, compound), each voice-bar's class its label's signature in force, carried across the score's systems
      (voice-bars before any signature left out, counted): the first unit's counts and each unit's successors';
    - how much the share of tuplet-group units varies from score to score: a Beta(alpha p0, alpha (1 - p0)) fitted to
      the scores' group counts by maximum likelihood (beta-binomial), p0 the pooled share;
    - the meters in force, and voices short of the bar by position in the system."""
    classes = {c: {"units": Counter(), "starts": Counter(), "pairs": defaultdict(Counter)} for c in ("simple", "compound")}
    meters, short, voices, member_kinds, c = Counter(), Counter(), Counter(), Counter(), Counter()
    score_groups, score_units = defaultdict(int), defaultdict(int)
    for score, labels in labels_by_score(clean_rows):
        for label, in_force in zip(labels, meters_in_force(labels)):
            rows, _ = voice_bars(label)
            for b, (row, meter) in enumerate(zip(rows, in_force)):
                if meter is None:
                    c["voice-bars before any signature (left out)"] += len(row)
                    continue
                meters[str(meter)] += 1
                table = classes["compound" if meter.compound else "simple"]
                position = "first" if b == 0 else "last" if b == len(rows) - 1 else "inner"
                for vb in row:
                    if vb.measure_rest or not vb.events:
                        continue
                    us = units(vb.events)
                    table["units"].update(us); table["starts"][us[0]] += 1
                    member_kinds.update(group_member_kinds(vb.events))
                    for u, v in zip(us, us[1:]):
                        table["pairs"][u][v] += 1
                    score_units[score] += len(us); score_groups[score] += sum(map(is_group, us))
                    voices[position] += 1
                    short[position] += vb.total < meter.length
    pooled = sum((t["units"] for t in classes.values()), Counter())
    total = sum(pooled.values())
    p0, alpha = group_rate_spread([score_groups[s] for s in score_units], [score_units[s] for s in score_units])
    return {"pi": {k: v / total for k, v in pooled.items()}, "pi_unseen": PRIOR_SMOOTH / total,
            "classes": {name: {"pi": {k: v / sum(t["units"].values()) for k, v in t["units"].items()},
                               "start counts": dict(t["starts"]),
                               "successor counts": {u: dict(x) for u, x in t["pairs"].items()},
                               "units": sum(t["units"].values())} for name, t in classes.items()},
            "group member kinds": dict(member_kinds), "group share p0": p0, "group share alpha": alpha,
            "scores holding a group": sum(1 for s in score_groups if score_groups[s]), "scores": len(score_units),
            "meters": {k: v / sum(meters.values()) for k, v in meters.items()},
            "partial": {k: (short[k] + PRIOR_SMOOTH) / (voices[k] + 1) for k in voices},
            "voices by position": dict(voices), "short by position": dict(short), "units": total, "counts": dict(c)}


# ---- the signature channel ------------------------------------------------------------------------------------------

def signature_pairs(read: str, label: str):
    """(printed, read) meter per measure, where the reading has the label's number of measures; else None."""
    r, l = read.split(), label.split()
    rs, ls = measure_spans(r), measure_spans(l)
    if len(rs) != len(ls):
        return None
    return [(written_meter(l[a:b]), written_meter(r[c:d])) for (a, b), (c, d) in zip(ls, rs)]


def signature_outcome(printed, read) -> str | None:
    if printed is None:
        return "invented" if read is not None else None
    if read is None:
        return "missed"
    return "right" if read == printed else "misread"


def signature_channel(rows) -> dict:
    """How often a printed signature is read as another meter, smoothed toward SIGNATURE_PRIOR_RATE with
    SIGNATURE_PRIOR_WEIGHT signatures' worth of weight (too few misreads to fit a confusion table: a misread's meter is
    drawn from the meter prior, page.signature_emission). Missed and invented signatures are counted, not modelled."""
    c, misreads = Counter(), []
    for _, look, name, label, read in rows:
        if is_second_drawing(name):
            continue
        pairs = signature_pairs(read, label)
        if pairs is None:
            c[f"{look} systems, measure count differs (not counted)"] += 1
            continue
        for printed, got in pairs:
            o = signature_outcome(printed, got)
            if o:
                c[f"{look} {o}"] += 1
            if o == "misread":
                misreads.append(f"{look} {name}: printed {printed}, read {got}")
    k = sum(v for key, v in c.items() if key.endswith(" misread"))
    n = k + sum(v for key, v in c.items() if key.endswith(" right"))
    return {"counts": dict(sorted(c.items())), "misreads": misreads, "signatures read (right or misread)": n,
            "misread": k, "error (smoothed)": (k + SIGNATURE_PRIOR_RATE * SIGNATURE_PRIOR_WEIGHT) / (n + SIGNATURE_PRIOR_WEIGHT)}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("reads", type=Path); ap.add_argument("out", type=Path)
    ap.add_argument("--workers", type=int, default=5, help="cross-validation folds fitted at once")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []

    def log(s: str) -> None:
        print(s, flush=True); lines.append(s)
    rows = reads(a.reads)
    if not rows:
        raise SystemExit(f"no readings in {a.reads}")
    log(f"{len(rows)} readings of {len({r[0] for r in rows})} scores")
    model, report = slip_model(rows, a.workers, log)
    save_slip_model(a.out, model)
    drops = drop_steps(rows)
    (a.out / DROPS).write_text(json.dumps(drops, indent=1))
    gap, gap_counts = gap_slip(rows)
    save_gap(a.out, gap, gap_counts)
    prior = rhythm_prior([r for r in rows if r[1] == "clean"])
    (a.out / PRIOR).write_text(json.dumps(prior))
    signature = signature_channel(rows)
    (a.out / SIGNATURE).write_text(json.dumps(signature, indent=1))
    report |= {"gap": asdict(gap), "drops": drops["p"], "signature error": signature["error (smoothed)"],
               "prior": {k: v for k, v in prior.items() if k not in ("pi", "meters", "classes")}}
    (a.out / "fit_report.json").write_text(json.dumps(report, indent=1, default=str))
    (a.out / "fit_log.txt").write_text("\n".join(lines) + "\n")
    log(f"signature error {signature['error (smoothed)']:.5f}, gap {asdict(gap)}")


if __name__ == "__main__":
    main()
