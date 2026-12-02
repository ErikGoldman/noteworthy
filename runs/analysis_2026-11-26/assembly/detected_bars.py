"""The assembler fed by the symbol detector (2026-11-26; MULTI_VOICE.md): each OLiMPiC dev system's crop (the same render as the test bed's,
segmentation/build_seg_data.py) read by the detector with attribute heads (segmentation/train_seg_attr.py), its detections turned into the
assembler's events bar by bar, and the bars assembled and scored against the file as assemble_model3 scores perfect symbols.

From a detection to an event:
  heads     every keypoint above FLOOR; P(exists) from the detector's calibration (calibrate_seg.py's isotonic map); a head below 0.5 does not
            join a chord whose other heads are surer (it stays an event of its own, which counting may drop);
  chords    heads on one staff (the nearest staff centre) with the same stem direction within CHORD_INTERLINES of the chord's first head (stemless
            heads within 0.6 interline): one event;
  duration  the duration head's two likeliest written lengths with the dots head's likeliest count: the top as `drawn`, both as `alternatives`
            (the lattice); a whole-bar rest has none;
  beams     the detector's beam mask in connected blobs; a beamed chord's group is the beam line at its stem's tip (beam_of: the outermost,
            which the whole group shares);
  x         the head's left edge (its centre less half a black head's width) as a share of the crop's width, as the test bed's head_x gives it;
  bar       the detected barlines (read_barlines: the barline mask across every staff; those with events on both sides); a system whose
            bar count comes out wrong has all its bars scored wrong; --true-bars takes the true bars' extents instead;
  pitch     read_pitch.read_pitches from the detected clefs and key accidentals (above 0.5) and each head's staff and accidental attributes;
            with --true-pitch the pitch of the true head it matches (within half an interline), to measure everything but pitch; a head with no
            pitch (no clef in force, or invented under --true-pitch) gets one no bar has.
Printed tuplet numbers are not read: a printed triplet's notes come in at their plain written lengths (counting may still take them as
triplets). usage: detected_bars.py SEG_MODEL.pt SEG_DEV_DIR CALIBRATION.json GROUPER.pt [--locked] [--lattice] [--oracle] [--true-pitch] [--limit N]"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

import cv2
import numpy as np
import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "segmentation"))
import assemble as A  # noqa: E402
import assemble_model3 as M  # noqa: E402
from drawn import Bar, Event, bars_of  # noqa: E402
from grouping_data import features  # noqa: E402
from grouping_model import load_grouper  # noqa: E402
from seg_targets import CHANNELS  # noqa: E402
from read_barlines import bar_edges_from, barline_xs, right_barline_styles  # noqa: E402
from read_meter import RATIO_OF_NUMBER, bar_lengths, time_signatures, tuplet_numbers  # noqa: E402
from read_pitch import read_pitches, staff_index  # noqa: E402
from stem_count import BEAM_SPAN, BEYOND_TIP, LENGTH_OF_COUNT, stem_column, stem_count  # noqa: E402
from train_seg import padded, peaks  # noqa: E402
from train_seg_attr import ATTRIBUTES, KEYPOINTS, AttributeUNet, keypoint_class, load_detector, split  # noqa: E402

FLOOR = 0.05
CHORD_INTERLINES = 1.4
BEAM_REACH = 6.0
HALF_HEAD_INTERLINES = 0.59
LENGTH_OF = {"breve": Fraction(8), "1": Fraction(4), "2": Fraction(2), "4": Fraction(1), "8": Fraction(1, 2), "16": Fraction(1, 4),
             "32": Fraction(1, 8), "64": Fraction(1, 16), "128": Fraction(1, 32)}
GLYPH_OF_SIGN = {"G clef": "E050", "F clef": "E062", "C clef": "E05C", "other clef": "?", "key sharp": "E262", "key flat": "E260",
                 "key natural": "E261"}
TRUE_METER = "--true-meter" in sys.argv  # each bar's length from the file, in place of the time signatures read
TRUE_BARS = "--true-bars" in sys.argv  # bar edges from the true bars, in place of the detected barlines
TRUE_PITCH = "--true-pitch" in sys.argv  # each detected head given the pitch of the true head it matches, in place of read_pitch's
STEM_COUNT = "--no-stem-count" not in sys.argv  # black heads' lengths from their stems' far ends (stem_count.py)
GRACE_BY_DETECTOR = "--grace-by-detector" in sys.argv  # the grace attribute alone at 0.5, as before 2026-11-27 (no size, no doubt)
TRUE_GRACE = "--true-grace" in sys.argv  # a detected head matched to a true grace head is one, any other plain (the ceiling of reading graces)
ORACLE = "--oracle" in sys.argv  # the true instances in place of the detector's (oracle_detections)
NO_PITCH = "B9"  # spellable (the model reads its height), and in no real bar


def calibrated(table: dict):
    """The isotonic map as a function from peak height to P(exists)."""
    xs = np.array([b[0] for b in table["breakpoints"]]); ys = np.array([b[1] for b in table["breakpoints"]])
    return lambda h: float(ys[min(np.searchsorted(xs, h), len(ys) - 1)])


def with_dots(length: Fraction, dots: int) -> Fraction:
    return length * (2 - Fraction(1, 2 ** dots))


def detections(model, image, interline, device):
    """Every keypoint above FLOOR with its attribute probabilities, and the beam and arc masks' blobs (labels), by channel."""
    x, (H, W) = padded(torch.from_numpy(1 - image.astype(np.float32) / 255)[None, None].to(device))
    with torch.no_grad(), torch.autocast("cuda", dtype=torch.bfloat16):
        m, h, a = model(x)
    heat = torch.sigmoid(h[0, :, :H, :W].float()).cpu()
    probs = {name: torch.softmax(p[0, :, :H, :W].float(), 0).cpu() for name, p in split(a, model.attribute_spec).items()}
    out = []
    for cx, cy, cls, p, _ in peaks(heat, FLOOR, interline):
        px, py = int(round(cx)), int(round(cy))
        out.append({"cx": cx, "cy": cy, "kind": KEYPOINTS[cls], "height": p, **{name: probs[name][:, py, px].numpy() for name in probs}})
    drawn = (torch.sigmoid(m[0, :, :H, :W].float()) > 0.5).cpu().numpy()
    return out, {"beam": blobs(drawn[CHANNELS.index("beam")]), "arc": blobs(drawn[CHANNELS.index("arc")]), "masks": drawn}


SIGN_MERGE_INTERLINES = {"clef": 1.0, "key": 0.5}  # same-sign peaks closer than this in x, on one staff, are one sign


def merged_signs(found, row, exists_of) -> list[dict]:
    """Clefs and key accidentals with the detector's split peaks merged: a clef spans about seven interlines and its training target is a
    small Gaussian at its centre, so the detector puts several weaker peaks near it (three G-clef peaks of P 0.10, 0.43, 0.28 where one
    clef is drawn), each below 0.5. Same-class peaks on one staff closer in x than SIGN_MERGE_INTERLINES are one sign, at their
    height-weighted mean, with P(exists) 1 - prod(1 - p)."""
    L, staves = row["interline"], row["staves"]
    staff_of = lambda d: min(range(len(staves)), key=lambda k: abs(d["cy"] - staves[k]))
    out = []
    for d in sorted(found, key=lambda d: d["cx"]):
        reach = SIGN_MERGE_INTERLINES["clef" if "clef" in d["kind"] else "key"] * L
        p = exists_of(d["height"])
        home = next((m for m in reversed(out) if m["kind"] == d["kind"] and m["staff"] == staff_of(d) and d["cx"] - m["last x"] <= reach), None)
        if home is None:
            out.append({"kind": d["kind"], "staff": staff_of(d), "cx": d["cx"], "cy": d["cy"], "weight": d["height"], "miss": 1 - p, "last x": d["cx"]})
            continue
        w = home["weight"] + d["height"]
        home["cx"] = (home["cx"] * home["weight"] + d["cx"] * d["height"]) / w
        home["cy"] = (home["cy"] * home["weight"] + d["cy"] * d["height"]) / w
        home["weight"], home["miss"], home["last x"] = w, home["miss"] * (1 - p), d["cx"]
    return [{**m, "p": 1 - m["miss"]} for m in out]


REST_MERGE = (0.6, 1.5)  # interlines apart in x and y within which two peaks of one rest class are one rest


def merged_rests(found, interline, exists_of) -> list[dict]:
    """Rests with the detector's split peaks merged: a 16th rest's two hooks (and a whole note's two halves) can each get a peak, both
    weak, each then dropped as doubtful, leaving a gap where a rest is drawn (OMR-NED: an inserted rest and a deleted spacer). Peaks of one
    rest class closer than REST_MERGE are one rest at the higher's place, its height raised to the noisy-or of their P(exists) read back
    through the calibration's order (the higher peak's height if that is higher)."""
    rests = sorted((d for d in found if "rest" in d["kind"]), key=lambda d: -d["height"])
    kept, merged_p = [], []
    for d in rests:
        home = next((k for k, m in enumerate(kept) if m["kind"] == d["kind"] and abs(m["cx"] - d["cx"]) <= REST_MERGE[0] * interline
                     and abs(m["cy"] - d["cy"]) <= REST_MERGE[1] * interline), None)
        if home is None:
            kept.append(dict(d)); merged_p.append(1 - exists_of(d["height"]))
        else:
            merged_p[home] *= 1 - exists_of(d["height"])
    for m, miss in zip(kept, merged_p):
        m["merged exists"] = 1 - miss
    return [d for d in found if "rest" not in d["kind"]] + kept


def blobs(mask: np.ndarray) -> np.ndarray:
    return cv2.connectedComponents(mask.astype(np.uint8), connectivity=8)[1]


INK_GAP_INTERLINES = 3.0  # the widest gap between two pieces of one beam line looked at
COLLINEAR_DEGREES = 3.0  # two pieces' slopes at most this far apart
COLLINEAR_INTERLINES = 0.25  # one piece's line carried across the gap meets the other's end within this
INK_DARK = 128  # a printed pixel: darker than this


@dataclass
class BeamPiece:
    id: int
    left: int  # first and last column
    right: int
    slope: float  # its centre line: y = slope * x + offset
    offset: float
    thickness: float  # rows it covers, the median over its columns

    def y(self, x: float) -> float:
        return self.slope * x + self.offset


def beam_piece(id_: int, ys: np.ndarray, xs: np.ndarray) -> BeamPiece | None:
    """A piece of the beam mask as a straight band: each column's middle row fitted with a line; None for a piece under three columns."""
    columns = np.unique(xs)
    if len(columns) < 3:
        return None
    middles = np.array([ys[xs == x].mean() for x in columns])
    heights = np.array([np.ptp(ys[xs == x]) + 1 for x in columns])
    slope, offset = np.polyfit(columns, middles, 1)
    return BeamPiece(id_, int(columns[0]), int(columns[-1]), float(slope), float(offset), float(np.median(heights)))


def joined_by_ink(a: BeamPiece, b: BeamPiece, image: np.ndarray, interline: float) -> bool:
    """b, to a's right, continues a's line: their slopes within COLLINEAR_DEGREES, each one's line carried across the gap meets the
    other's end within COLLINEAR_INTERLINES, and in every column of the gap the page is dark across the beam's thickness (a printed beam
    is unbroken ink; two groups side by side have paper between them, and a staff line under a level beam is too thin to fill it)."""
    gap = b.left - a.right
    if not 1 < gap <= INK_GAP_INTERLINES * interline:
        return False
    if abs(np.degrees(np.arctan(a.slope) - np.arctan(b.slope))) > COLLINEAR_DEGREES:
        return False
    if abs(a.y(b.left) - b.y(b.left)) > COLLINEAR_INTERLINES * interline or abs(b.y(a.right) - a.y(a.right)) > COLLINEAR_INTERLINES * interline:
        return False
    half = max(1, int(0.35 * min(a.thickness, b.thickness)))
    for x in range(a.right + 1, b.left):
        y = round(a.y(a.right) + (b.y(b.left) - a.y(a.right)) * (x - a.right) / gap)
        band = image[max(y - half, 0):y + half + 1, x]
        if len(band) == 0 or (band >= INK_DARK).any():
            return False
    return True


def beam_lines_joined(labels: np.ndarray, image: np.ndarray, interline: float) -> np.ndarray:
    """The beam mask's pieces with those that continue one printed line joined (joined_by_ink; one id, the smaller): the mask can break
    a slanted beam where it crosses a staff line (seg9, 6491377's two-note 16ths), and each half then reads as a group of its own."""
    ys, xs = np.nonzero(labels)
    ids = labels[ys, xs]
    pieces = [p for k in np.unique(ids) if (p := beam_piece(int(k), ys[ids == k], xs[ids == k])) is not None]
    pieces.sort(key=lambda p: p.left)
    merged = {}
    for i, a in enumerate(pieces):
        for b in pieces[i + 1:]:
            if b.left - a.right > INK_GAP_INTERLINES * interline:
                continue
            if joined_by_ink(a, b, image, interline):
                merged[b.id] = merged.get(a.id, a.id)
    if not merged:
        return labels
    STATS["beam pieces joined by unbroken ink"] += len(merged)
    out = labels.copy()
    for k, target in merged.items():
        out[labels == k] = target
    return out


ARC_GAP_INTERLINES = 1.0  # the widest gap between two pieces of one arc looked at (a barline or a stem cutting it)
ARC_TURN_DEGREES = 25.0  # an arc's direction may turn at most this much across the gap
ARC_SHIFT_INTERLINES = 0.5  # one piece's end carried across the gap meets the other's within this
ARC_END_CLEAR_INTERLINES = 0.6  # no arc end or start read within this of the gap: there one arc ends and another begins


def arc_tips(ys: np.ndarray, xs: np.ndarray, interline: float):
    """A piece of the arc mask's two tips as ((x, y, slope) at its left, at its right): the middle row of its outermost column, and its
    slope over the last half interline of columns."""
    columns = np.unique(xs)
    span = max(2, int(0.5 * interline))
    left, right = columns[:span], columns[-span:]
    lm = np.array([ys[xs == x].mean() for x in left]); rm = np.array([ys[xs == x].mean() for x in right])
    ls = float(np.polyfit(left, lm, 1)[0]) if len(left) >= 2 else 0.0
    rs = float(np.polyfit(right, rm, 1)[0]) if len(right) >= 2 else 0.0
    return (float(left[0]), float(lm[0]), ls), (float(right[-1]), float(rm[-1]), rs)


def arc_continues(a_right, b_left, image: np.ndarray, ends: list[dict], interline: float) -> bool:
    """A piece's right tip runs on into another's left tip: the gap at most ARC_GAP_INTERLINES wide, the two directions within
    ARC_TURN_DEGREES, each tip carried across the gap meeting the other within ARC_SHIFT_INTERLINES, the page dark along the straight
    line between them, and no arc end or start read near the gap (a tie ending where a slur begins also meets over a notehead's ink)."""
    (x0, y0, s0), (x1, y1, s1) = a_right, b_left
    gap = x1 - x0
    if not 1 < gap <= ARC_GAP_INTERLINES * interline:
        return False
    if abs(np.degrees(np.arctan(s0) - np.arctan(s1))) > ARC_TURN_DEGREES:
        return False
    if abs(y0 + s0 * gap - y1) > ARC_SHIFT_INTERLINES * interline or abs(y1 - s1 * gap - y0) > ARC_SHIFT_INTERLINES * interline:
        return False
    for x in range(int(x0) + 1, int(x1)):
        y = round(y0 + (y1 - y0) * (x - x0) / gap)
        if not (0 <= y < image.shape[0]) or image[max(y - 1, 0):y + 2, x].min() >= INK_DARK:
            return False
    mid = ((x0 + x1) / 2, (y0 + y1) / 2)
    return not any(((e["cx"] - mid[0]) ** 2 + (e["cy"] - mid[1]) ** 2) ** 0.5 <= ARC_END_CLEAR_INTERLINES * interline for e in ends)


def arc_pieces_joined(labels: np.ndarray, image: np.ndarray, ends: list[dict], interline: float) -> np.ndarray:
    """The arc mask's pieces with those that continue one printed arc joined (arc_continues; one id, the smaller): the mask cuts an arc
    where a barline or stem crosses it, and its thin tip can break off, and then its start and end are on different pieces (1,079 of
    dev's 7,630 arcs with seg9)."""
    ys, xs = np.nonzero(labels)
    ids = labels[ys, xs]
    tips = {int(k): arc_tips(ys[ids == k], xs[ids == k], interline) for k in np.unique(ids)}
    parent = {}
    def root(k):
        while parent.get(k, k) != k:
            k = parent[k]
        return k
    for a, (_, a_right) in tips.items():
        for b, (b_left, _) in tips.items():
            if a != b and root(a) != root(b) and arc_continues(a_right, b_left, image, ends, interline):
                hi, lo = sorted((root(a), root(b)), reverse=True)
                parent[hi] = lo
    if not parent:
        return labels
    STATS["arc pieces joined"] += len(parent)
    out = labels.copy()
    for k in parent:
        out[labels == k] = root(k)
    return out


def oracle_detections(row, dev_dir):
    """The true instances and arc ends as if detected with certainty (each attribute one-hot), and the true beam and arc masks' blobs: what
    the bridge loses on its own, with a perfect detector."""
    from train_seg_attr import attribute_class
    out = []
    for t in row["instances"]:
        c = keypoint_class(t)
        if c is None:
            continue
        d = {"cx": t["cx"], "cy": t["cy"], "kind": KEYPOINTS[c], "height": 1.0}
        for name, classes in ATTRIBUTES.items():
            v = np.zeros(len(classes)); k = attribute_class(name, t)
            v[k if k != -100 else 0] = 1.0
            d[name] = v
        out.append(d)
    for a in row.get("arcs", []):
        left, right = sorted((a["start"], a["end"]), key=lambda p: p[0])
        for point, kind in ((left, "arc start"), (right, "arc end")):
            out.append({"cx": point[0], "cy": point[1], "kind": kind, "height": 1.0, **{name: np.eye(len(c))[0] for name, c in ATTRIBUTES.items()}})
    packed = np.load(Path(dev_dir) / f"{row['stem']}.npz")
    masks = np.unpackbits(packed["masks"], axis=-1)[..., :int(packed["width"])]
    return out, {"beam": blobs(masks[CHANNELS.index("beam")]), "arc": blobs(masks[CHANNELS.index("arc")]), "masks": masks.astype(bool)}


def beam_of(c, labels, masks, interline) -> int | None:
    """The beam group a chord's stem ends in, or None: the beam line met first coming in from past the stem's tip (stem_column, from the
    head the stem leaves) is the outermost, the primary line every note of the group shares; a 16th's stem crosses its secondary line
    first, a blob of its own in the mask. Where no stem is found in the mask, the walk out from the head (beam_walk), counted."""
    far = far_head(c)
    pieces = pieces_along_stem(c, labels, masks, interline)
    if pieces is None:
        STATS["beamed chords with no stem found: beam walked to"] += 1
        return beam_walk(far, labels, interline, c["stem"])
    return pieces[0] if pieces else None


def far_head(c) -> dict:
    """The head the chord's stem leaves from (the lowest for a stem up, the highest for one down)."""
    return max(c["heads"], key=lambda d: d["cy"]) if c["stem"] == "up" else min(c["heads"], key=lambda d: d["cy"])


def pieces_along_stem(c, labels, masks, interline) -> list[int] | None:
    """The beam-mask pieces the chord's stem meets, coming in from BEYOND_TIP past its tip to BEAM_SPAN inside it, in that order (the
    first the outermost line); None where no stem is found in the mask."""
    up = c["stem"] == "up"
    far = far_head(c)
    found = stem_column(masks, far["cx"], far["cy"], up, interline)
    if found is None:
        return None
    x, tip = found
    outer, inner = (tip - BEYOND_TIP * interline, tip + BEAM_SPAN * interline) if up else (tip + BEYOND_TIP * interline, tip - BEAM_SPAN * interline)
    out = []
    for y in range(int(outer), int(inner), 1 if up else -1):
        if 0 <= y < labels.shape[0]:
            hit = labels[y, max(x - 1, 0):x + 2]
            out += [int(k) for k in hit[hit > 0] if int(k) not in out]
    return out


def beam_groups(chords, events, labels, masks, interline) -> dict[int, int]:
    """Each beam-mask piece's beam group (the smallest piece id in it): pieces one stem runs through are one group's lines. A group's
    lines are drawn apart, so each is a piece of its own, and a stem whose tip is placed a line off meets an inner line first
    (4985973's 32nds, four lines: one run read as several groups); the stems tie the lines together. Events' beams become their group's."""
    parent = {}
    def root(k):
        while parent.get(k, k) != k:
            k = parent[k]
        return k
    for c, e in zip(chords, events):
        if e.beam is None or not c["stem"]:
            continue
        for k in pieces_along_stem(c, labels, masks, interline) or []:
            a, b = sorted((root(e.beam), root(k)))
            if a != b:
                parent[b] = a
    for e in events:
        if e.beam is not None:
            e.beam = root(e.beam)
    return {k: root(k) for k in parent}


def beam_walk(d, labels, interline, stem):
    """The outermost of the beam lines met going out from the head along its stem, within BEAM_REACH interlines; the run ends at the first
    stretch of BEAM_GAP interlines with no beam after the first one met. A long stem's primary line can lie beyond the reach."""
    reach = int(BEAM_REACH * interline)
    x0, x1 = max(int(d["cx"] - 0.8 * interline), 0), int(d["cx"] + 0.8 * interline) + 1
    rows = range(int(d["cy"]), max(int(d["cy"]) - reach, -1), -1) if stem == "up" else range(int(d["cy"]), min(int(d["cy"]) + reach, labels.shape[0]))
    last, since = None, 0
    for y in rows:
        found = labels[y, x0:x1]
        if found.any():
            last, since = int(found[found > 0][0]), 0
        elif last is not None:
            since += 1
            if since > BEAM_GAP * interline:
                break
    return last


BEAM_GAP = 1.0


def rests_in_beams(events) -> None:
    """A rest between two notes of one beam group, on their staff, joins the group (the gold beams such rests: a 16th rest inside a group
    of 16ths)."""
    for staff in {e.staff for e in events}:
        mine = sorted((e for e in events if e.staff == staff), key=lambda e: e.x)
        for k, e in enumerate(mine):
            if not e.rest or e.beam is not None:
                continue
            left = next((m for m in reversed(mine[:k]) if not m.rest), None)
            right = next((m for m in mine[k + 1:] if not m.rest), None)
            if left is not None and right is not None and left.beam is not None and left.beam == right.beam:
                e.beam = left.beam


SMALL_WIDTH = 0.85  # a black head narrower than this share of its system's median black head is grace-sized
# P(width | grace) / P(width | plain) for a head under and over SMALL_WIDTH: seg9's notehead mask on 120 dev systems with grace notes
# (553 of 562 grace heads under, 27 of 5,295 plain ones; SEGMENTER.md 2026-11-27)
GRACE_LIKELIHOOD_RATIO = {True: (553 / 562) / (27 / 5295), False: (9 / 562) / (5268 / 5295)}


def head_width(mask: np.ndarray, cx: float, cy: float) -> int:
    """The notehead mask's run through a head's centre, in its centre row (0 where the centre is not in the mask)."""
    row, x = mask[int(round(cy))], int(round(cx))
    if not row[x]:
        return 0
    left, right = x, x
    while left > 0 and row[left - 1]:
        left -= 1
    while right + 1 < len(row) and row[right + 1]:
        right += 1
    return right - left + 1


def with_width_ratios(found, masks) -> None:
    """Each black head's `width ratio`: its width in the notehead mask over the median of the system's black heads (a grace head is
    about three quarters as wide). Heads at the same height side by side (a second) merge in the mask and come out wide: plain."""
    heads = [d for d in found if d["kind"] == "black head"]
    widths = {id(d): head_width(masks[CHANNELS.index("notehead")], d["cx"], d["cy"]) for d in heads}
    median = float(np.median([w for w in widths.values() if w])) if any(widths.values()) else 0.0
    for d in heads:
        d["width ratio"] = widths[id(d)] / median if median else None


def grace_probability(c) -> float:
    """P(the chord is a grace note): the detector's grace attribute, its odds times the likelihood ratio of the heads' size (their
    median width ratio under SMALL_WIDTH or not); the attribute alone where no black head's width is read."""
    p = float(np.clip(np.mean([d["grace"][1] for d in c["heads"]]), 1e-4, 1 - 1e-4))
    ratios = [d["width ratio"] for d in c["heads"] if d.get("width ratio")]
    if not ratios:
        return p
    odds = p / (1 - p) * GRACE_LIKELIHOOD_RATIO[float(np.median(ratios)) < SMALL_WIDTH]
    return odds / (1 + odds)


def events_of(found, row, truth_heads, exists_of, W):
    """The detections as events (one per chord), each with its truth-matched pitches; detections not matched get NO_PITCH."""
    L = row["interline"]
    pitch_of = {}  # each detection the nearest true head's pitch, within half an interline: a second detection of one head shares it
    for j, d in enumerate(found):
        best = min((((d["cx"] - t["cx"]) ** 2 + (d["cy"] - t["cy"]) ** 2) ** 0.5, i) for i, t in enumerate(truth_heads)) if truth_heads else (99, None)
        if best[0] <= 0.5 * L:
            pitch_of[j] = truth_heads[best[1]].get("pitch")
            d["true grace"] = bool(truth_heads[best[1]].get("grace"))
    def staff_of(d):
        """As read_pitch decides it: the nearest staff, unless the detector confidently puts a head between the staves on the other."""
        given = {"staff": ATTRIBUTES["staff"][int(d["staff"].argmax())], "staff_p": float(d["staff"].max())} if "staff" in d else {}
        return str(1 + staff_index({"cy": d["cy"], **given}, row["staves"], L))
    chords = []
    for j in sorted(range(len(found)), key=lambda j: found[j]["cx"]):
        d = found[j]
        stem = ATTRIBUTES["stem"][int(d["stem"].argmax())]
        rest = "rest" in d["kind"]
        p = exists_of(d["height"])
        home = None
        if not rest:
            for c in reversed(chords):
                if c["rest"] or c["staff"] != staff_of(d) or c["stem"] != stem:
                    continue
                reach = CHORD_INTERLINES if stem else 0.6
                if abs(d["cx"] - c["heads"][0]["cx"]) <= reach * L and (p >= 0.5 or max(exists_of(h["height"]) for h in c["heads"]) < 0.5):
                    home = c
                break
        if home is None:
            chords.append({"staff": staff_of(d), "stem": stem, "rest": rest, "heads": [d], "pitches": []})
            home = chords[-1]
        else:
            home["heads"].append(d)
        if not rest:
            home["pitches"].append((pitch_of.get(j) if TRUE_PITCH else d.get("read pitch")) or NO_PITCH)
    return chords


def near_label(labels: np.ndarray, x: float, y: float, reach: int) -> int:
    """The commonest non-zero label within `reach` pixels of (x, y), 0 if none."""
    y0, x0 = max(int(y) - reach, 0), max(int(x) - reach, 0)
    window = labels[y0:int(y) + reach + 1, x0:int(x) + reach + 1]
    found = window[window > 0]
    return int(np.bincount(found).argmax()) if found.size else 0


def chord_reach(c, masks, interline) -> tuple[list[tuple[float, float]], tuple[float, float, float] | None]:
    """Where an arc may meet a chord: its heads, and its stem (x, from row, to row) as the mask draws it, from the head it leaves to its
    tip (a slur is drawn at the heads or past the stem's end)."""
    heads = [(h["cx"], h["cy"]) for h in c["heads"]]
    if not c["stem"] or masks is None:
        return heads, None
    far = far_head(c)
    found = stem_column(masks, far["cx"], far["cy"], c["stem"] == "up", interline)
    return heads, (None if found is None else (float(found[0]), far["cy"], float(found[1])))


def distance_to_chord(e, reach) -> float:
    heads, stem = reach
    d = min(((x - e["cx"]) ** 2 + (y - e["cy"]) ** 2) ** 0.5 for x, y in heads)
    if stem is not None:
        x, y0, y1 = stem
        y = min(max(e["cy"], min(y0, y1)), max(y0, y1))
        d = min(d, ((x - e["cx"]) ** 2 + (y - e["cy"]) ** 2) ** 0.5)
    return d


def arcs_of(ends, chords, arc_labels, interline, masks=None) -> list[tuple[int, int, str]]:
    """Arcs as (start chord, end chord, kind): each arc start paired with the arc end on the same blob of the arc mask (the nearest to its right
    if several), each end joined to the nearest chord, by its heads and its stem (chord_reach: a slur's end lies by the stem's tip as often
    as by a head, a median of 4.3 interlines from its head where the nearest head was another chord's); a tie where the two chords share a pitch and are adjacent, else a slur
    (in one voice a tie joins consecutive notes; on dev with true pitches this calls 33 of 33 ties right, and 5 of 162 slurs ties: slurs
    between two adjacent notes of one pitch)."""
    reach = max(1, int(0.3 * interline))
    starts = [e for e in ends if e["kind"] == "arc start"]; finishes = [e for e in ends if e["kind"] == "arc end"]
    reaches = {k: chord_reach(c, masks, interline) for k, c in enumerate(chords) if not c["rest"]}
    if not reaches:
        return []
    chord_at = lambda e: min(reaches, key=lambda k: distance_to_chord(e, reaches[k]))
    used, out = set(), []
    for s in starts:
        label = near_label(arc_labels, s["cx"], s["cy"], reach)
        options = [i for i, f in enumerate(finishes) if i not in used and f["cx"] > s["cx"] and label
                   and near_label(arc_labels, f["cx"], f["cy"], reach) == label]
        if not options:
            continue
        i = min(options, key=lambda i: finishes[i]["cx"])
        used.add(i); f = finishes[i]
        a, b = chord_at(s), chord_at(f)
        if a != b:
            out.append((a, b, "tie" if shares_pitch(chords[a], chords[b]) and adjacent(chords, a, b, interline) else "slur"))
    return out


def shares_pitch(a, b) -> bool:
    """On one line or space (letter and octave): a tie's end may have had its alteration misread, which the tie then corrects."""
    return bool({letter_and_octave(p) for p in a["pitches"] if p != NO_PITCH} & {letter_and_octave(p) for p in b["pitches"] if p != NO_PITCH})


def adjacent(chords, a, b, interline) -> bool:
    """No chord on the same staff between the two (half an interline clear of each): a tie joins consecutive notes of one voice."""
    lo, hi = chords[a]["heads"][0]["cx"] + 0.5 * interline, chords[b]["heads"][0]["cx"] - 0.5 * interline
    return not any(c["staff"] == chords[a]["staff"] and not c["rest"] and lo < c["heads"][0]["cx"] < hi for c in chords)


def score_arcs(found, chords, row, counts) -> None:
    """Each true arc against the found ones: found if one joins the chords holding its two true heads (a chord holds a head when one of its
    detected heads is within half an interline of it); then whether its kind is right."""
    L = row["interline"]
    by_id = {i["id"]: i for i in row["instances"] if i["kind"] == "notehead"}
    holds = lambda k, t: any(abs(h["cx"] - t["cx"]) <= 0.5 * L and abs(h["cy"] - t["cy"]) <= 0.5 * L for h in chords[k]["heads"])
    matched = set()
    for arc in row.get("arcs", []):
        a, b = by_id.get(arc["start_id"]), by_id.get(arc["end_id"])
        if a is None or b is None:
            continue
        counts["true"] += 1; counts[arc["kind"]] += 1
        hit = next((j for j, (x, y, kind) in enumerate(found) if holds(x, a) and holds(y, b)), None)
        if hit is not None:
            matched.add(hit); counts["joined"] += 1; counts[arc["kind"] + " joined"] += 1; counts["kind right"] += found[hit][2] == arc["kind"]
    counts["found"] += len(found); counts["unmatched found"] += len(found) - len(matched)


def counted_length(c, masks, L) -> str | None:
    """A black-headed chord's written length from its stem's far end (stem_count: beams crossing it, else flags; none, a quarter), None
    where no stem is found or the chord is not black-headed."""
    if c["rest"] or not c["stem"] or not any(d["kind"] == "black head" for d in c["heads"]):
        return None
    far = min(c["heads"], key=lambda d: d["cy"]) if c["stem"] == "down" else max(c["heads"], key=lambda d: d["cy"])  # the head the stem leaves from
    n = stem_count(masks, far["cx"], far["cy"], c["stem"] == "up", L)
    return LENGTH_OF_COUNT.get(n) if n is not None else None


def chord_grace_p(c) -> float:
    """The chord's P(grace) as the options give it: the truth (--true-grace), the detector's attribute rounded at 0.5
    (--grace-by-detector), else grace_probability."""
    if c["rest"]:
        return 0.0
    if TRUE_GRACE:
        return float(any(d.get("true grace") for d in c["heads"]))
    if GRACE_BY_DETECTOR:
        return float(np.mean([d["grace"][1] for d in c["heads"]]) > 0.5)
    return grace_probability(c)


GRACE_SURE = 0.95  # a chord at least this likely a grace note is one; at most 1 - GRACE_SURE, plain; between, the counting decides


def with_grace_reading(e, grace_p: float) -> None:
    """A sure grace note is one (`grace`, kept out of the bar's count). A doubtful one stays in the count as an event that may be dropped:
    its `exists` becomes P(a plain note drawn) = P(drawn) * P(not grace); one the counting drops is written as a grace note where that is
    likelier than its not being there (`grace_if_dropped`)."""
    e.grace_p = grace_p
    e.symbol_exists = e.exists
    if grace_p >= GRACE_SURE:
        e.grace = True
    elif grace_p > 1 - GRACE_SURE:
        e.exists = e.symbol_exists * (1 - grace_p)
        STATS["chords in doubt between grace and plain"] += 1


def grace_if_dropped(e) -> bool:
    """A doubtful-grace event the counting left out: a grace note if P(drawn and grace) exceeds P(not drawn)."""
    return 1 - GRACE_SURE < getattr(e, "grace_p", 0.0) < GRACE_SURE and e.symbol_exists * e.grace_p > 1 - e.symbol_exists


def as_event(c, row, labels, exists_of, W, masks=None) -> Event:
    L = row["interline"]
    first = min(c["heads"], key=lambda d: d["cx"])
    dur_p, dots_p = np.mean([d["dur"] for d in c["heads"]], 0), np.mean([d["dots"] for d in c["heads"]], 0)
    dots = int(dots_p.argmax())
    top = [(ATTRIBUTES["dur"][k], float(dur_p[k])) for k in np.argsort(-dur_p)[:2]]
    counted = counted_length(c, masks, L) if STEM_COUNT and masks is not None else None
    beamed = np.mean([d["beamed"][1] for d in c["heads"]]) > 0.5
    if counted is not None and beamed and LENGTH_OF[counted] >= 1:  # a beamed note is shorter than a quarter: the count missed its beam
        counted = None
    if counted is not None:  # the stem's far end decides; the detector's reading, if another, stays as the alternative
        other = next((name for name, _ in top if name != counted), None)
        top = [(counted, 0.95)] + ([(other, 0.05)] if other else [])
    drawn = None if top[0][0] == "bar" or top[0][0] not in LENGTH_OF else with_dots(LENGTH_OF[top[0][0]], dots)
    beam = beam_of(c, labels, masks, L) if c["stem"] else None  # beamed where its stem's tip meets a beam line, whatever the attribute
    e = Event(c["staff"], (first["cx"] - HALF_HEAD_INTERLINES * L) / W, c["rest"], [p for p in c["pitches"]], drawn, None, c["stem"], beam,
              False, None,
              int(sum(ATTRIBUTES["accid"][int(d["accid"].argmax())] is not None for d in c["heads"])), dots)
    e.exists = max(d.get("merged exists", exists_of(d["height"])) for d in c["heads"])
    with_grace_reading(e, chord_grace_p(c))
    e.written = drawn  # its length as written (type and dots), before a printed tuplet's ratio is applied
    e.accidental_of = {p: ATTRIBUTES["accid"][int(h["accid"].argmax())] for h, p in zip(c["heads"], c["pitches"])}  # the sign drawn
    if drawn is not None:
        alternatives = [(with_dots(LENGTH_OF[name], dots), dots, p) for name, p in top if name in LENGTH_OF]
        total = sum(p for _, _, p in alternatives)
        e.alternatives = [(d, k, p / total) for d, k, p in alternatives]
    return e


def system_events(row, image, detector, device, exists_of, dev_dir, locked=False):
    """One system's crop read through the detector (or the true instances, ORACLE): a SystemReading."""
    W = image.shape[1]
    found, labels = oracle_detections(row, dev_dir) if ORACLE else detections(detector, image, row["interline"], device)
    labels["beam"] = beam_lines_joined(labels["beam"], image, row["interline"])
    arc_ends = [d for d in found if d["kind"] in ("arc start", "arc end") and exists_of(d["height"]) >= 0.5]
    found = [d for d in found if d["kind"] not in ("arc start", "arc end")]
    if locked:
        found = [d for d in found if exists_of(d["height"]) >= 0.5]
    signs = [d for d in merged_signs([d for d in found if d["kind"] in GLYPH_OF_SIGN], row, exists_of) if d["p"] >= 0.5]
    digits = [d for d in found if is_digit(d) and exists_of(d["height"]) >= 0.5]
    marks = [d for d in found if d["kind"] in MARKS and exists_of(d["height"]) >= 0.5]
    found = merged_rests([d for d in found if d["kind"] not in GLYPH_OF_SIGN and not is_digit(d) and d["kind"] not in MARKS],
                         row["interline"], exists_of)
    edges = system_bar_edges(row, found, labels, exists_of, W)
    if not TRUE_PITCH:
        read = read_pitches([{"cx": d["cx"], "cy": d["cy"], "accid": ATTRIBUTES["accid"][int(d["accid"].argmax())],
                              "staff": ATTRIBUTES["staff"][int(d["staff"].argmax())], "staff_p": float(d["staff"].max())} for d in found],
                            [{"cx": d["cx"], "cy": d["cy"], "glyph": GLYPH_OF_SIGN[d["kind"]]} for d in signs if "clef" in d["kind"]],
                            [{"cx": d["cx"], "cy": d["cy"], "glyph": GLYPH_OF_SIGN[d["kind"]]} for d in signs if "key" in d["kind"]],
                            row["staves"], row["interline"], [e * W for e in edges[1:-1]])
        for j, d in enumerate(found):
            d["read pitch"] = read[j]
    with_width_ratios(found, labels["masks"])
    chords = events_of(found, row, [t for t in row["instances"] if t["kind"] == "notehead"], exists_of, W)
    arcs = arcs_of(arc_ends, chords, arc_pieces_joined(labels["arc"], image, arc_ends, row["interline"]), row["interline"], labels["masks"])
    if not TRUE_PITCH:
        carry_through_ties(chords, arcs)
    detected = [as_event(ch, row, labels["beam"], exists_of, W, labels["masks"]) for ch in chords]
    group_of = beam_groups(chords, detected, labels["beam"], labels["masks"], row["interline"])
    rests_in_beams(detected)
    with_marks(detected, marks, row, W)
    numbers, unattached = tuplet_numbers([d for d in digits if d["kind"].startswith("tuplet")], labels["beam"], row["interline"])
    numbers = {group_of.get(k, k): n for k, n in numbers.items()}
    STATS["tuplet numbers with no beam"] += unattached
    for e in detected:
        if e.beam in numbers and e.drawn is not None:
            ratio = RATIO_OF_NUMBER[numbers[e.beam]]
            e.drawn *= ratio
            e.printed_tuplet = numbers[e.beam]
            if hasattr(e, "alternatives"):
                e.alternatives = [(d * ratio, k, p) for d, k, p in e.alternatives]
    signatures = time_signatures([d for d in digits if not d["kind"].startswith("tuplet")], row["staves"], row["interline"])
    if locked:
        for e in detected:
            e.exists = 1.0
            if hasattr(e, "alternatives"):
                del e.alternatives
    styles = right_barline_styles(labels["masks"], row["staves"], row["interline"], edges, W)
    return SystemReading(detected, chords, arcs, edges, signatures, signs, styles)


MARKS = ("staccato", "accent", "tenuto", "staccatissimo", "strong accent", "fermata", "other mark")


def with_marks(events, marks, row, width) -> None:
    """Each articulation or fermata read joined to the nearest event on its staff (the nearest staff: the detector's staff attribute is
    trained on heads and rests alone) within an interline in x (a fermata may sit on a rest, the rest only on notes): the event's `marks`.
    One with none near is counted."""
    L = row["interline"]
    for m in marks:
        staff = str(1 + min(range(len(row["staves"])), key=lambda k: abs(m["cy"] - row["staves"][k])))
        near = [e for e in events if e.staff == staff and (not e.rest or m["kind"] == "fermata") and not e.grace
                and abs(e.x * width + HALF_HEAD_INTERLINES * L - m["cx"]) <= L]
        if not near:
            STATS["marks with no note near"] += 1
            continue
        e = min(near, key=lambda e: abs(e.x * width + HALF_HEAD_INTERLINES * L - m["cx"]))
        if not hasattr(e, "marks"):
            e.marks = []
        if m["kind"] not in e.marks:
            e.marks.append(m["kind"])


def is_digit(d) -> bool:
    return d["kind"].startswith(("time ", "tuplet ")) or d["kind"] in ("common time", "cut time")


def system_bar_edges(row, found, labels, exists_of, W) -> list[float]:
    """Where the system's bars begin and end, as shares of its width: from the detected barlines (read_barlines), or with TRUE_BARS from the
    true bars (midway between one bar's last event and the next one's first)."""
    if TRUE_BARS or ORACLE:
        xs = X_OF.setdefault("x", {r["name"]: r["x"] for r in map(json.loads, open(HERE / "x_head.jsonl"))})
        return bar_edges(bars_of(str(A.SOURCE / f"{row['name']}.musicxml"), xs[row["name"]]))
    events = [d["cx"] for d in found if ("head" in d["kind"] or "rest" in d["kind"]) and exists_of(d["height"]) >= 0.5]
    return bar_edges_from(barline_xs(labels["masks"], row["staves"], row["interline"]), events, W)


def carry_through_ties(chords, arcs) -> None:
    """A tied note keeps its pitch: each tie's end head on the same line or space as one of its start chord's, with no accidental drawn
    of its own, takes that head's pitch (an alteration carries across the barline with the tie, where the bar's accidentals reset)."""
    for a, b, kind in arcs:
        if kind != "tie":
            continue
        by_step = {letter_and_octave(p): p for p in chords[a]["pitches"] if p != NO_PITCH}
        for k, (h, p) in enumerate(zip(chords[b]["heads"], chords[b]["pitches"])):
            if p == NO_PITCH or ATTRIBUTES["accid"][int(h["accid"].argmax())] is not None:
                continue
            chords[b]["pitches"][k] = by_step.get(letter_and_octave(p), p)


def letter_and_octave(pitch: str) -> str:
    return pitch[0] + pitch[-1]


@dataclass
class SystemReading:
    """One system as the pipeline reads it: the assembler's events (one per chord or rest, in chord order), the chords they come from, the
    arcs (start chord, end chord, kind), the bar edges (shares of the width), the time signatures (x, bar length, beats, beat type, symbol),
    the clefs and key accidentals read (merged_signs), and per bar the style of the barline closing it (read_barlines.barline_style)."""
    events: list
    chords: list
    arcs: list
    edges: list
    signatures: list
    signs: list
    barline_styles: list


STATS = Counter()  # loud fallbacks, printed at the end
X_OF: dict = {}  # the test bed's head positions, loaded once (bar edges come from the true bars until barlines are read)


def main():
    seg_model, dev_dir, calibration, grouper = sys.argv[1:5]
    locked = "--locked" in sys.argv
    limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None
    device = torch.device("cuda")
    detector = None
    if not ORACLE:
        detector = load_detector(seg_model, device)
    model = load_grouper(grouper, 192, 6, device)
    exists_of = calibrated(json.loads(Path(calibration).read_text()))
    rows = sorted((r for r in map(json.loads, open(Path(dev_dir) / "index.jsonl")) if "failed" not in r), key=reading_order)[:limit]
    meter_of_song = {}
    c = defaultdict(Counter)
    arc_counts = Counter()
    for row in rows:
        image = cv2.imread(str(Path(dev_dir) / f"{row['stem']}.png"), cv2.IMREAD_GRAYSCALE)
        reading = system_events(row, image, detector, device, exists_of, dev_dir, locked)
        score_arcs(reading.arcs, reading.chords, row, arc_counts)
        for bar, mine, _ in system_bars(row, image.shape[1], reading, meter_of_song):
            k = A.kind(bar); t = A.truth(bar)
            a = M.assembled(mine, model, device) if features(mine) is not None and len(features(mine)[2]) >= 2 else {}
            c[k]["bars"] += 1; c[k]["voices"] += t == a; c[k]["any"] += A.plain(t) == A.plain(a)
    print(f"  systems with the bar count read wrong (their bars all scored wrong): {STATS.pop('systems with the bar count wrong', 0)}; "
          f"fallbacks: {dict(STATS)}")
    for k, v in sorted(c.items()):
        print(f"  {k[0]:12} {k[1]:17} {v['bars']:5} bars: right in their voices {100*v['voices']/v['bars']:5.1f}%, any voice {100*v['any']/v['bars']:5.1f}%")
    a = arc_counts
    print(f"  arcs: {a['true']} true, {a['found']} found; joining the right chords {100 * a['joined'] / max(a['true'], 1):.1f}% of true "
          f"(ties {100 * a['tie joined'] / max(a['tie'], 1):.1f}%, slurs {100 * a['slur joined'] / max(a['slur'], 1):.1f}%), and of these the "
          f"right kind {100 * a['kind right'] / max(a['joined'], 1):.1f}%; found arcs joining no true pair {100 * a['unmatched found'] / max(a['found'], 1):.1f}%")


def system_bars(row, width, reading: SystemReading, meter_of_song):
    """Each true bar of the system the test bed scores (drawn events all placed, two or more), with the detected bar paired with it (its
    events between the edges read, its length as read) and whether the system's bar count came out right (if not, an empty bar: its bars
    cannot be paired, and all count wrong). Systems must come in reading order (reading_order) for the meter to carry."""
    xs = X_OF.setdefault("x", {r["name"]: r["x"] for r in map(json.loads, open(HERE / "x_head.jsonl"))})
    song = row["name"].split("/")[1]
    detected, edges = reading.events, reading.edges
    lengths, meter_of_song[song] = bar_lengths([(x, length) for x, length, *_ in reading.signatures], [e * width for e in edges],
                                               meter_of_song.get(song))
    truth_bars = bars_of(str(A.SOURCE / f"{row['name']}.musicxml"), xs[row["name"]])
    aligned = len(edges) == len(truth_bars) + 1
    STATS["systems with the bar count wrong"] += not aligned
    for b, bar in enumerate(truth_bars):
        if any(e.x != e.x for e in bar.events) or features(bar) is None or len(features(bar)[2]) < 2:
            continue
        if not aligned:
            yield bar, Bar(bar.length, []), False
            continue
        length = bar.length if TRUE_METER else read_length(lengths[b], detected, edges, b)
        yield bar, Bar(length, [e for e in detected if edges[b] <= e.x < edges[b + 1]]), True


def reading_order(row) -> tuple:
    """A system's place in its song: (song, page, system), from OLiMPiC's samples/<song>/p<page>-s<system>."""
    _, song, rest = row["name"].split("/")
    page, system = rest[1:].split("-s")
    return song, int(page), int(system)


def read_length(length, detected, edges, b) -> Fraction:
    """A bar's length as read (the time signature in force); with none read yet in the song, what the bar's own events add up to on its
    fuller staff (counted in STATS: a loud fallback)."""
    if length is not None:
        return length
    STATS["bars with no time signature read: their own sum"] += 1
    mine = [e for e in detected if edges[b] <= e.x < edges[b + 1] and e.drawn is not None and not e.grace]
    sums = [sum(e.drawn for e in mine if e.staff == s) for s in ("1", "2")]
    return max(sums) if any(sums) else Fraction(4)


def bar_edges(bars) -> list[float]:
    """Where each bar begins and ends in x: midway between the last drawn event of one bar and the first of the next."""
    spans = [(min(e.x for e in b.events if e.x == e.x), max(e.x for e in b.events if e.x == e.x)) if any(e.x == e.x for e in b.events) else None
             for b in bars]
    edges = [-1.0]
    for here, after in zip(spans, spans[1:]):
        edges.append((here[1] + after[0]) / 2 if here and after else edges[-1])
    return edges + [2.0]


if __name__ == "__main__":
    main()
