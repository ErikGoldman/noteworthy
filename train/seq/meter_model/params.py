"""The meter model's fitted parameters, one directory beside the reader they were fitted for (fit.py writes it):

- slips.npz: the slip model's weights (fit.slip_model);
- background.json: read events' frequencies, for read events no slip fixes;
- gap.json, drops.json: the "gap left out" and dropped-note slips (fit.gap_slip, fit.drop_steps);
- prior.json: the rhythm prior of held-out render labels (fit.rhythm_prior);
- signature.json: how often a printed time signature is read as another meter (fit.signature_channel).
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from .channel import DropRhythms, Prior
from .slips import LABEL_NAMES, OTHER_NAMES, OUTCOMES, READ_NAMES, DropSteps, GapSlip, Logistic, Model, Softmax

SLIPS, BACKGROUND, GAP, DROPS, PRIOR, SIGNATURE = (
    "slips.npz", "background.json", "gap.json", "drops.json", "prior.json", "signature.json")


@dataclass
class MeterParams:
    model: Model
    prior: Prior
    drops: DropRhythms
    signature_error: float

    @classmethod
    def load(cls, folder: Path) -> "MeterParams":
        prior = Prior.load(folder / PRIOR)
        return cls(load_model(folder), prior, prior.drop_rhythms(),
                   json.loads((folder / SIGNATURE).read_text())["error (smoothed)"])


def load_model(folder: Path) -> Model:
    z = np.load(folder / SLIPS)
    assert list(z["other_names"]) == OTHER_NAMES and list(z["label_names"]) == LABEL_NAMES, \
        f"{folder}: a slip model of another feature set"
    out = Softmax(len(LABEL_NAMES), 0, 0); out.U, out.V = z["U"], z["V"]
    ins = Logistic(len(READ_NAMES), 0); ins.w = z["ins"]
    oth = Logistic(len(OTHER_NAMES), 0); oth.w = z["oth"]
    raw = json.loads((folder / BACKGROUND).read_text())
    background = {"_unseen": raw.pop("_unseen")}
    for key, p in raw.items():
        kind, base, dots, ratio = key.split()
        background[(kind, base, int(dots), None if ratio == "None" else ratio)] = p
    gap = json.loads((folder / GAP).read_text())
    drops = json.loads((folder / DROPS).read_text())
    return Model(out, ins, oth, background, GapSlip(gap["share"], gap["left_out"], gap["aligned"]), DropSteps(drops["p"]))


def save_slip_model(folder: Path, model: Model) -> None:
    np.savez(folder / SLIPS, U=model.out.U, V=model.out.V, ins=model.ins.w, oth=model.oth.w,
             label_names=LABEL_NAMES, read_names=READ_NAMES, other_names=OTHER_NAMES, outcomes=OUTCOMES)
    (folder / BACKGROUND).write_text(json.dumps({" ".join(map(str, k)) if isinstance(k, tuple) else k: v
                                                 for k, v in model.background.items()}))


def save_gap(folder: Path, gap: GapSlip, counts: dict) -> None:
    (folder / GAP).write_text(json.dumps({**asdict(gap), "counts": counts}, indent=1))
