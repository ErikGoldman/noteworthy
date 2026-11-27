"""The pipeline scored by OMR-NED with Voicing (2026-11-27; the project's metric): every dev system read by the detector and the bridge
(detected_bars.system_events), each detected bar assembled (assemble_model3, its placements kept), the system written as MusicXML
(write_musicxml), and OUT/pred scored against OLiMPiC's own MusicXML of the same systems (copied to OUT/gold) by eval/omr_ned.py in its own
environment. Systems in song order, the meter carrying. Prints the counts of what is not written yet.
usage: score_pipeline.py SEG_MODEL.pt SEG_DEV_DIR CALIBRATION.json GROUPER.pt OUT_DIR [--limit N] [--jobs N] [--no-score]"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

import cv2
import torch

sys.argv += ["--lattice"]
import assemble as A  # noqa: E402
import assemble_model3 as M  # noqa: E402
import detected_bars as D  # noqa: E402
from drawn import Bar  # noqa: E402
from read_meter import bar_lengths  # noqa: E402
from read_pitch import key_signatures, staff_index  # noqa: E402
import write_musicxml as W  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]


def key_fifths(reading, row) -> list[tuple[float, int]]:
    """The key signatures read on the upper staff, each as (x in pixels, MusicXML's fifths); a signature of naturals alone is 0."""
    keys = [{"cx": d["cx"], "glyph": D.GLYPH_OF_SIGN[d["kind"]]} for d in reading.signs
            if "key" in d["kind"] and staff_index(d, row["staves"], row["interline"]) == 0]
    return [(x, sum(steps.values())) for x, steps in key_signatures(keys, row["interline"])]


def read_as_graces(playable, placements, stats) -> None:
    """Events in doubt between grace and plain that the counting left out of the bar, become grace notes where that is likelier than
    their not being there (detected_bars.grace_if_dropped)."""
    for e in playable:
        if id(e) not in placements and D.grace_if_dropped(e):
            e.grace = True
            stats["grace notes read by the counting"] += 1


def grace_notes_before(events, placements, stats) -> dict:
    """Each grace note joined to the next seated main event on its staff in the bar (written before it, in its voice); one with none after
    it is counted and left out."""
    out = {}
    for g in sorted((e for e in events if e.grace), key=lambda e: e.x):
        main = min((e for e in events if not e.grace and e.staff == g.staff and e.x > g.x and id(e) in placements), key=lambda e: e.x, default=None)
        if main is None:
            stats["grace notes with no note after them"] += 1
            continue
        out.setdefault(id(main), []).append(g)
    return out


def written_system(row, image, reading, model, device, meter_of_song, stats) -> str:
    width = image.shape[1]
    song = row["name"].split("/")[1]
    lengths, meter_of_song[song] = bar_lengths([(x, length) for x, length, *_ in reading.signatures],
                                               [e * width for e in reading.edges], meter_of_song.get(song))
    bars = []
    for b in range(len(reading.edges) - 1):
        events = [e for e in reading.events if reading.edges[b] <= e.x < reading.edges[b + 1]]
        length = D.read_length(lengths[b], reading.events, reading.edges, b)
        placements = {}
        playable = [e for e in events if not e.grace]
        if playable:
            M.assembled(Bar(length, playable), model, device, placements)
        read_as_graces(playable, placements, stats)
        graces = grace_notes_before(events, placements, stats)
        bars.append((length, playable, placements, graces))
    clefs = [(staff_index(d, row["staves"], row["interline"]) + 1, d["cx"], D.GLYPH_OF_SIGN[d["kind"]]) for d in reading.signs if "clef" in d["kind"]]
    return W.system_musicxml(reading, bars, width, key_fifths(reading, row), clefs)


def main():
    seg_model, dev_dir, calibration, grouper, out = sys.argv[1:6]
    limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None
    jobs = sys.argv[sys.argv.index("--jobs") + 1] if "--jobs" in sys.argv else "16"
    out = Path(out); (out / "pred").mkdir(parents=True, exist_ok=False); (out / "gold").mkdir()
    device = torch.device("cuda")
    detector = D.load_detector(seg_model, device)
    model = D.load_grouper(grouper, 192, 6, device)
    exists_of = D.calibrated(json.loads(Path(calibration).read_text()))
    rows = sorted((r for r in map(json.loads, open(Path(dev_dir) / "index.jsonl")) if "failed" not in r), key=D.reading_order)[:limit]
    meter_of_song, stats = {}, Counter()
    for row in rows:
        image = cv2.imread(str(Path(dev_dir) / f"{row['stem']}.png"), cv2.IMREAD_GRAYSCALE)
        reading = D.system_events(row, image, detector, device, exists_of, dev_dir)
        (out / "pred" / f"{row['stem']}.musicxml").write_text(written_system(row, image, reading, model, device, meter_of_song, stats))
        shutil.copy(A.SOURCE / f"{row['name']}.musicxml", out / "gold" / f"{row['stem']}.musicxml")
    print(f"{len(rows)} systems written; not written: {dict(stats)}; the bridge's fallbacks: {dict(D.STATS)}; the writer's: {dict(W.STATS)}", flush=True)
    if "--no-score" in sys.argv:
        return
    subprocess.run([str(ROOT / ".venv-musicdiff/bin/python"), str(ROOT / "eval/omr_ned.py"), str(out / "pred"), str(out / "gold"),
                    "--out", str(out / "results.json"), "--pred-format", "musicxml", "--gold-format", "musicxml", "--jobs", jobs], check=True)


if __name__ == "__main__":
    main()
