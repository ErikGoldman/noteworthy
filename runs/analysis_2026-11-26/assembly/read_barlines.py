"""Barlines from the detector's barline mask (2026-11-26; TODO "The new pipeline, single voice first", item 6): the bridge took bar edges
from the true bars until now. A barline is a run of columns where the barline mask covers most of a staff's height (BAR_COVER of the four
interlines between its outer lines) on every staff; runs closer than MERGE_INTERLINES (a double or final barline's two strokes) are one;
its style (final, double) from its strokes' widths. The bar edges are the barlines with drawn events on both sides (a system's closing barline has none after it).
usage (checks it against the true bars on dev): read_barlines.py SEG_MODEL.pt SEG_DEV_DIR CALIBRATION.json [N]"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "segmentation"))
from seg_targets import CHANNELS  # noqa: E402

BAR_COVER = 0.6
MERGE_INTERLINES = 1.0
STAFF_HALF_HEIGHT = 2.0


def barline_xs(masks: np.ndarray, staves: list[float], interline: float) -> list[float]:
    """The x (pixels) of each barline drawn across the system: column runs whose barline pixels cover BAR_COVER of every staff's height."""
    return [float(np.mean(np.concatenate(strokes))) for strokes in barline_strokes(masks, staves, interline)]


def barline_strokes(masks: np.ndarray, staves: list[float], interline: float) -> list[list[np.ndarray]]:
    """Each barline drawn across the system as its strokes (runs of adjacent covered columns); strokes closer than MERGE_INTERLINES are
    one barline's (a double or final barline)."""
    bar = masks[CHANNELS.index("barline")]
    covered = np.ones(bar.shape[1], bool)
    for centre in staves:
        top, bottom = int(centre - STAFF_HALF_HEIGHT * interline), int(centre + STAFF_HALF_HEIGHT * interline) + 1
        covered &= bar[max(top, 0):bottom].mean(0) >= BAR_COVER
    columns = np.nonzero(covered)[0]
    strokes = np.split(columns, np.nonzero(np.diff(columns) > 1)[0] + 1) if len(columns) else []
    out = []
    for stroke in strokes:
        if out and stroke[0] - out[-1][-1][-1] <= MERGE_INTERLINES * interline:
            out[-1].append(stroke)
        else:
            out.append([stroke])
    return out


THICK_INTERLINES = 0.4  # true masks on dev: a final barline's thick stroke 0.47-0.55 interlines wide, a thin one 0.08-0.27
STYLE_OF_STROKES = {(False, True): "light-heavy", (False, False): "light-light", (True, False): "heavy-light"}


def barline_style(strokes: list[np.ndarray], interline: float) -> str:
    """MusicXML's bar-style of a barline from its strokes' widths: two strokes, thin or thick, as STYLE_OF_STROKES; anything else regular."""
    return STYLE_OF_STROKES.get(tuple(len(s) >= THICK_INTERLINES * interline for s in strokes), "regular")


def right_barline_styles(masks: np.ndarray, staves: list[float], interline: float, edges: list[float], width: int) -> list[str]:
    """Per bar (between edges, shares of the width), the style of the barline that closes it: the one at its right edge, or for the last
    bar the last barline drawn after its left edge; regular where none is."""
    lines = [(float(np.mean(np.concatenate(strokes))), barline_style(strokes, interline))
             for strokes in barline_strokes(masks, staves, interline)]
    styles = []
    for left, right in zip(edges, edges[1:]):
        inside = [style for x, style in lines if left * width < x <= right * width + 1]  # + 1: the edge is this barline's x, rounded through a share
        styles.append(inside[-1] if inside else "regular")
    return styles


def bar_edges_from(barlines: list[float], event_xs: list[float], width: int) -> list[float]:
    """Bar edges as shares of the crop's width, as detected_bars.bar_edges gives them: -1, every barline with events on both sides, 2."""
    inner = [x for x in barlines if any(e < x for e in event_xs) and any(e > x for e in event_xs)]
    return [-1.0] + [x / width for x in inner] + [2.0]


def main():
    import cv2, torch
    sys.argv += ["--lattice"]
    import assemble as A
    import detected_bars as D
    from drawn import bars_of
    seg_model, dev_dir, calibration = sys.argv[1:4]
    limit = int(sys.argv[4]) if len(sys.argv) > 4 and sys.argv[4].isdigit() else None
    dev = torch.device("cuda")
    det = D.load_detector(seg_model, dev)
    exists_of = D.calibrated(json.loads(Path(calibration).read_text()))
    xs = {r["name"]: r["x"] for r in map(json.loads, open(D.HERE / "x_head.jsonl"))}
    c = Counter()
    for row in list(map(json.loads, open(Path(dev_dir) / "index.jsonl")))[:limit]:
        image = cv2.imread(str(Path(dev_dir) / f"{row['stem']}.png"), cv2.IMREAD_GRAYSCALE)
        found, labels = D.detections(det, image, row["interline"], dev)
        heads = [d["cx"] for d in found if ("head" in d["kind"] or "rest" in d["kind"]) and exists_of(d["height"]) >= 0.5]
        ours = bar_edges_from(barline_xs(labels["masks"], row["staves"], row["interline"]), heads, image.shape[1])
        truth = D.bar_edges(bars_of(str(A.SOURCE / f"{row['name']}.musicxml"), xs[row["name"]]))
        c["systems"] += 1
        if len(ours) != len(truth):
            c["bar count differs: " + ("fewer" if len(ours) < len(truth) else "more")] += 1
            continue
        c["bar count right"] += 1
        off = max(abs(a - b) for a, b in zip(ours[1:-1], truth[1:-1])) if len(ours) > 2 else 0
        c["edges within 2% of the width" if off < 0.02 else "an edge further off"] += 1
    print(dict(c))


if __name__ == "__main__":
    main()
