"""Time signatures and printed tuplet numbers from detected glyphs (2026-11-27; the detector's time and tuplet digit keypoints, seg8 on).

Time signatures: digits on one staff within GROUP_INTERLINES of each other in x are one signature; those above the staff's middle line are
its top number, those below its bottom (each read left to right: "12"); common time is 4/4, cut time 2/2. The bar length is top * 4 /
bottom quarters. A system's signatures take effect from their x; before the first, the meter in force from the song's earlier systems.

Tuplet numbers: a digit's beam group is the beam-mask blob met first going down or up from it within TUPLET_REACH interlines (a number sits
over or under its beam); that group's events are drawn at the tuplet's ratio (3 and 6 two thirds, 5 four fifths, 7 four sevenths; other
numbers not applied) and written with its number. A number with no beam under or over it (a bracketed tuplet of unbeamed
notes) is not applied, and counted."""
from __future__ import annotations

from fractions import Fraction

import numpy as np

GROUP_INTERLINES = 1.5
TUPLET_REACH = 5.0
# 9 is eight ninths: its onsets fall between grid 24's steps, so it counts only with a grouper on a grid of ninths (grid 72, grouper13)
RATIO_OF_NUMBER = {3: Fraction(2, 3), 6: Fraction(2, 3), 5: Fraction(4, 5), 7: Fraction(4, 7), 9: Fraction(8, 9)}


def time_signatures(digits: list[dict], staves: list[float], interline: float) -> list[tuple]:
    """(x where it is drawn, bar length in quarters, beats, beat type, symbol: "common", "cut" or None) for each time signature, read on the staff with the most digits; digits carry cx, cy
    and kind ('time 4', 'common time', 'cut time')."""
    if not digits:
        return []
    staff_of = lambda d: min(range(len(staves)), key=lambda k: abs(d["cy"] - staves[k]))
    best = max(range(len(staves)), key=lambda k: sum(staff_of(d) == k for d in digits))
    mine = sorted((d for d in digits if staff_of(d) == best), key=lambda d: d["cx"])
    groups, out = [], []
    for d in mine:
        if groups and d["cx"] - groups[-1][-1]["cx"] <= GROUP_INTERLINES * interline:
            groups[-1].append(d)
        else:
            groups.append([d])
    for g in groups:
        symbol = next((d["kind"] for d in g if d["kind"] in ("common time", "cut time")), None)
        if symbol:
            out.append((g[0]["cx"], Fraction(4), 4, 4, "common") if symbol == "common time" else (g[0]["cx"], Fraction(4), 2, 2, "cut"))  # 2/2: four quarters
            continue
        top = "".join(d["kind"].split()[1] for d in sorted(g, key=lambda d: d["cx"]) if d["cy"] < staves[best])
        bottom = "".join(d["kind"].split()[1] for d in sorted(g, key=lambda d: d["cx"]) if d["cy"] >= staves[best])
        if top and bottom and int(bottom) > 0:
            out.append((g[0]["cx"], Fraction(4 * int(top), int(bottom)), int(top), int(bottom), None))
    return out


def bar_lengths(signatures: list[tuple[float, Fraction]], edges_px: list[float], carried: Fraction | None) -> tuple[list[Fraction | None], Fraction | None]:
    """Each bar's length (bars between consecutive edges, in pixels) and the meter in force at the system's end: a signature takes effect
    in the bar it is drawn in and after; before it, `carried`."""
    lengths, current = [], carried
    pending = sorted(signatures)
    for left, right in zip(edges_px, edges_px[1:]):
        while pending and pending[0][0] < right:
            current = pending.pop(0)[1]
        lengths.append(current)
    return lengths, current


def tuplet_numbers(numbers: list[dict], beam_labels: np.ndarray, interline: float) -> tuple[dict[int, int], int]:
    """The tuplet number printed over or under each beam blob (one with a ratio in RATIO_OF_NUMBER), and how many numbers found no beam."""
    out, unattached = {}, 0
    reach = int(TUPLET_REACH * interline)
    for d in numbers:
        n = int(d["kind"].split()[1])
        if n not in RATIO_OF_NUMBER:
            continue
        x0, x1 = max(int(d["cx"] - 0.5 * interline), 0), int(d["cx"] + 0.5 * interline) + 1
        y = int(d["cy"])
        found = None
        for dy in range(reach):
            for row in (y + dy, y - dy):
                if 0 <= row < beam_labels.shape[0]:
                    hit = beam_labels[row, x0:x1]
                    if hit.any():
                        found = int(hit[hit > 0][0]); break
            if found:
                break
        if found:
            out[found] = n
        else:
            unattached += 1
    return out, unattached
