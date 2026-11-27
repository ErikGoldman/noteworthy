"""The meter a PDMX system starts in, written beside each delinearized system as <stem>.meter for drawn.meter_at_start (2026-11-26): its first
bar's time signature, else what the bars before its first time signature add up to (likely_bar). Not seq.meter.bar_of, the reader's meter
prefix: that takes the first time signature written anywhere in the label, which for a system that changes meter partway is not the meter it
starts in (441 of the two-voice test's bars). usage: pdmx_meters.py LABEL_ROOT NAMES OUT_DIR"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "train"))
from seq.lmx_tuplets import likely_bar, measure_spans, measures_of, written_bar  # noqa: E402



def starting_meter(lmx: str):
    tokens = lmx.split()
    spans = measure_spans(tokens)
    timed = [k for k, (a, b) in enumerate(spans) if any(t.startswith("beats:") for t in tokens[a:b])]
    if timed and timed[0] == 0:
        return written_bar(tokens)
    before = tokens[:spans[timed[0]][0]] if timed else tokens
    return likely_bar(measures_of(before))


root, names, out_dir = Path(sys.argv[1]), Path(sys.argv[2]).read_text().split(), Path(sys.argv[3])
written = missing = 0
for name in names:
    stem = name.replace("/", "_")
    if not (out_dir / f"{stem}.musicxml").exists():
        continue
    bar = starting_meter((root / f"{name}.lmx").read_text())
    if bar is None:
        missing += 1
        continue
    (out_dir / f"{stem}.meter").write_text(f"{bar}\n")
    written += 1
print(written, "meters written,", missing, "labels give none")
