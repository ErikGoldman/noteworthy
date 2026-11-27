"""The end-to-end reader on the very crops the pipeline reads (2026-11-27), for the OMR-NED comparison: the detector's dev crops laid out
as a reader dataset (OUT/data: samples/<song>/<system>.png, its OLiMPiC label .lmx, .staves.json from the crop's staves), read by
read_crops.py (greedy; given the label's meter prefix, as in its training, where the pipeline reads the meter), each reading delinearized
(seq_predict.delinearize, the reader's own) to OUT/pred/<stem>.musicxml. Scoring as score_pipeline.py does, against the same gold.
usage: reader_baseline.py SEG_DEV_DIR CHECKPOINT OUT_DIR"""
import json, shutil, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "train"), str(ROOT / "eval")]
from seq_predict import delinearize  # noqa: E402
SOURCE = ROOT / "data/raw/olimpic/olimpic-1.0-synthetic"
dev_dir, checkpoint, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
data = out / "data"; (data / "samples").mkdir(parents=True, exist_ok=False)
names = []
for row in map(json.loads, open(dev_dir / "index.jsonl")):
    if "failed" in row:
        continue
    target = data / f"{row['name']}.png"; target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(dev_dir / f"{row['stem']}.png", target)
    shutil.copy(SOURCE / f"{row['name']}.lmx", target.with_suffix(".lmx"))
    target.with_suffix(".staves.json").write_text(json.dumps([*row["staves"], row["interline"]]))
    names.append(row["name"])
(data / "samples.dev.txt").write_text("\n".join(names) + "\n")
readings = out / "readings.jsonl"
subprocess.run([str(ROOT / ".venv/bin/python"), str(ROOT / "runs/analysis_2026-11-25/arc_pairs/read_crops.py"), checkpoint, str(data),
                str(readings)], check=True)
(out / "pred").mkdir(); (out / "gold").mkdir()
for r in map(json.loads, open(readings)):
    stem = r["name"].replace("/", "_")
    (out / "pred" / f"{stem}.musicxml").write_text(delinearize(" ".join(r["free"]) if isinstance(r["free"], list) else r["free"]))
    shutil.copy(SOURCE / f"{r['name']}.musicxml", out / "gold" / f"{stem}.musicxml")
subprocess.run([str(ROOT / ".venv-musicdiff/bin/python"), str(ROOT / "eval/omr_ned.py"), str(out / "pred"), str(out / "gold"), "--out",
                str(out / "results.json"), "--pred-format", "musicxml", "--gold-format", "musicxml", "--jobs", "16"], check=True)
