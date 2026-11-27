"""Pitch from what a detector sees (2026-11-26; TODO "The new pipeline, single voice first", item 2): per staff, left to right, the clef and the
key signature in force, each head's staff position (half-interlines from the middle line, from its centre and the staff's), and accidentals
carried through the bar on the same line or space. What it does not know: ottava lines (8va brackets), cross-staff notes (a head belongs to
the nearest staff), accidentals tied across a barline. usage (checks it on true instances): read_pitch.py SEG_DEV_DIR"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

STEPS = "CDEFGAB"
SHARP_ORDER, FLAT_ORDER = "FCGDAEB", "BEADGCF"
# the diatonic number (7 * octave + step) of the staff's middle line under each clef glyph; a C clef's depends on its line, found from it
MIDDLE_LINE = {"E050": 7 * 4 + 6, "E052": 7 * 3 + 6, "E053": 7 * 5 + 6, "E062": 7 * 3 + 1, "E064": 7 * 2 + 1, "E065": 7 * 4 + 1,
               "E07A": 7 * 4 + 6, "E07C": 7 * 3 + 1}  # E07A, E07C: the smaller G and F clefs of a change within a system
C_CLEFS = {"E05C": 0, "E05D": -7, "E05E": 7}  # plain, 8vb, 8va
KEY_GLYPH = {"E262": 1, "E260": -1, "E261": 0}
ACCID_ALTER = {"s": 1, "f": -1, "n": 0, "x": 2, "ss": 2, "ff": -2}
KEY_GAP_INTERLINES = 2.5  # key accidentals further apart than this belong to different signatures
OVERRIDE_STAFF = 0.95
STAFF_HALF_HEIGHT = 2.0  # interlines from the middle line to the top or bottom line


def staff_position(cy: float, centre: float, interline: float) -> int:
    return round((centre - cy) / (interline / 2))


def middle_line(clef: dict, centre: float, interline: float) -> int | None:
    """The middle line's diatonic number under a detected clef; None for a clef glyph not known."""
    if clef["glyph"] in MIDDLE_LINE:
        return MIDDLE_LINE[clef["glyph"]]
    if clef["glyph"] in C_CLEFS:  # a C clef is centred on middle C's line
        return 7 * 4 + 0 - staff_position(clef["cy"], centre, interline) + C_CLEFS[clef["glyph"]]
    return None


def staff_index(d: dict, staves: list[float], interline: float) -> int:
    """A symbol's staff (0-based): the nearest, unless it is between the staves and its given staff (1-based; the detector's attribute,
    with its confidence `staff_p`, 1 if absent) names the other one at OVERRIDE_STAFF or more: a G3 four ledger lines under the treble
    staff is nearer the bass staff. On dev's heads and rests: the attribute alone 89.9% (a 512-pixel patch often holds one staff), the
    nearest staff 99.75%, this rule 99.92% (segmentation/staff_errors.py)."""
    nearest = min(range(len(staves)), key=lambda k: abs(d["cy"] - staves[k]))
    given = d.get("staff")
    if given not in range(1, len(staves) + 1) or given - 1 == nearest or d.get("staff_p", 1.0) < OVERRIDE_STAFF:
        return nearest
    between = min(staves) < d["cy"] < max(staves) and abs(d["cy"] - staves[nearest]) > (STAFF_HALF_HEIGHT + 0.25) * interline
    return given - 1 if between else nearest


def known_clef(c) -> bool:
    return c["glyph"] in MIDDLE_LINE or c["glyph"] in C_CLEFS


def key_signatures(accidentals: list[dict], interline: float) -> list[tuple[float, dict[str, int]]]:
    """Key accidentals on one staff grouped into signatures (runs closer than KEY_GAP_INTERLINES), each as (x where it starts, alteration per
    step): its sharps or flats in the standard order; naturals (a signature cancelled) count for nothing."""
    out, run = [], []
    for a in sorted(accidentals, key=lambda a: a["cx"]) + [None]:
        if a is not None and (not run or a["cx"] - run[-1]["cx"] <= KEY_GAP_INTERLINES * interline):
            run.append(a); continue
        if run:
            alters = [KEY_GLYPH.get(r["glyph"], 0) for r in run]
            sharps, flats = alters.count(1), alters.count(-1)
            steps = {s: 1 for s in SHARP_ORDER[:sharps]} if sharps >= flats else {s: -1 for s in FLAT_ORDER[:flats]}
            out.append((run[0]["cx"], steps))
        run = [a] if a is not None else []
    return out


def spelled(diatonic: int, alter: int) -> str:
    return STEPS[diatonic % 7] + {1: "#", -1: "b", 2: "##", -2: "bb"}.get(alter, "") + str(diatonic // 7)


def read_pitches(heads: list[dict], clefs: list[dict], keys: list[dict], staves: list[float], interline: float,
                 bar_starts: list[float]) -> dict[int, str | None]:
    """Each head's pitch (by its index in heads), None where no clef is in force. heads carry cx, cy and `accid` (MEI's s, f, n, x, ff, other or
    None); clefs and keys cx, cy and glyph; bar_starts the x where each bar after the first begins."""
    staff_of = lambda d: staff_index(d, staves, interline)
    out = {}
    for s, centre in enumerate(staves):
        mine_clefs = sorted((c for c in clefs if staff_of(c) == s and known_clef(c)), key=lambda c: c["cx"])
        signatures = key_signatures([k for k in keys if staff_of(k) == s], interline)
        carried, bar = {}, 0
        for i in sorted((i for i, h in enumerate(heads) if staff_of(h) == s), key=lambda i: heads[i]["cx"]):
            h = heads[i]
            while bar < len(bar_starts) and h["cx"] >= bar_starts[bar]:
                bar += 1; carried = {}
            clef = next((c for c in reversed(mine_clefs) if c["cx"] <= h["cx"]), mine_clefs[0] if mine_clefs else None)
            middle = middle_line(clef, centre, interline) if clef else None
            if middle is None:
                out[i] = None; continue
            diatonic = middle + staff_position(h["cy"], centre, interline)
            key = next((steps for x, steps in reversed(signatures) if x <= h["cx"]), {})
            if h.get("accid") in ACCID_ALTER:
                carried[diatonic] = ACCID_ALTER[h["accid"]]
            alter = carried.get(diatonic, key.get(STEPS[diatonic % 7], 0))
            out[i] = spelled(diatonic, alter)
    return out


def main():
    """On true instances (SEG_DEV_DIR built with clef and key-accidental instances and pitches): how often the reader gives the true pitch."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import assemble as A
    from drawn import bars_of
    from detected_bars import bar_edges
    xs = {r["name"]: r["x"] for r in map(json.loads, open(Path(__file__).resolve().parent / "x_head.jsonl"))}
    c, wrong = Counter(), Counter()
    for row in map(json.loads, open(Path(sys.argv[1]) / "index.jsonl")):
        if "failed" in row:
            continue
        W = row["size"][1]
        heads = [i for i in row["instances"] if i["kind"] == "notehead" and i.get("pitch")]
        clefs = [i for i in row["instances"] if i["kind"] == "clef"]
        keys = [i for i in row["instances"] if i["kind"] == "key accidental"]
        edges = bar_edges(bars_of(str(A.SOURCE / f"{row['name']}.musicxml"), xs[row["name"]]))
        read = read_pitches(heads, clefs, keys, row["staves"], row["interline"], [e * W for e in edges[1:-1]])
        for i, h in enumerate(heads):
            c["heads"] += 1
            if read[i] == h["pitch"]:
                c["right"] += 1
            else:
                same_step = read[i] and read[i][0] == h["pitch"][0] and read[i][-1] == h["pitch"][-1]
                wrong["alteration only" if same_step else "step or octave" if read[i] else "no clef"] += 1
    print(f"{c['heads']} heads: pitch right {100 * c['right'] / c['heads']:.2f}%; wrong: {dict(wrong)}")


if __name__ == "__main__":
    main()
