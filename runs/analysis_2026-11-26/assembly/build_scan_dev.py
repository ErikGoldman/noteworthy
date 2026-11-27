"""OLiMPiC's scanned twins of a detector dev set's systems, laid out as one (2026-11-27, the first real-scan measurement; nothing trains
on them): OUT/<stem>.png, the scan of each system scaled so its interline is SCAN_INTERLINE (the detector reads at its native scale and
trained on interlines of 14 to 26 pixels; scans run from about 5 to 47), and OUT/index.jsonl with the staves found on the scan
(seq.staves.system_staves, as many as the render has). No true instances: on a scan the bridge reads pitch from pixels alone, and nothing
there is matched to the truth. A scan whose staves are not found is a failed row, counted.
usage: build_scan_dev.py SEG_DEV_DIR OUT"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "train"))
from seq.staves import system_staves  # noqa: E402

SCANNED = ROOT / "data/raw/olimpic/olimpic-1.0-scanned"
SCAN_INTERLINE = 20.0  # the middle of the detector's training interlines (seg_dev11 median 19.9)


def scan_row(row, out: Path) -> dict:
    image = cv2.imread(str(SCANNED / f"{row['name']}.png"), cv2.IMREAD_GRAYSCALE)
    staves = system_staves(image, len(row["staves"]))
    if staves is None:
        return {"name": row["name"], "stem": row["stem"], "failed": "staves not found on the scan"}
    scale = SCAN_INTERLINE / staves.interline
    image = cv2.resize(image, (round(image.shape[1] * scale), round(image.shape[0] * scale)),
                       interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC)
    cv2.imwrite(str(out / f"{row['stem']}.png"), image)
    return {"name": row["name"], "stem": row["stem"], "size": list(image.shape), "staves": [c * scale for c in staves.centres],
            "interline": SCAN_INTERLINE, "scan interline": staves.interline, "instances": [], "arcs": []}


def main():
    dev_dir, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=False)
    rows = [r for r in map(json.loads, open(dev_dir / "index.jsonl")) if "failed" not in r]
    with open(out / "index.jsonl", "w") as index:
        scanned = [scan_row(r, out) for r in rows]
        index.writelines(json.dumps(r) + "\n" for r in scanned)
    failed = sum("failed" in r for r in scanned)
    print(f"{len(scanned) - failed} scans laid out, {failed} with no staves found", flush=True)


if __name__ == "__main__":
    main()
