#!/bin/bash
# 2026-11-27: seg8, seg7's recipe plus time-signature and tuplet-number glyphs as keypoints (one instance per glyph), and the rare double
# sharps and flats weighted up in the accidental loss; data seg_train10, seg_dev10; evaluation and calibration.
set -e
cd "$(dirname "$0")"
PY=../../../.venv/bin/python
$PY build_seg_data.py ../../analysis_2026-11-25/arc_pairs/paired_names.txt seg_dev10 2>&1 | grep -v -i warn | tail -1
$PY build_seg_data.py ../../../data/raw/olimpic/olimpic-1.0-synthetic/samples.train.txt seg_train10 2>&1 | grep -v -i warn | tail -1
$PY train_seg_attr.py seg_train10 seg_dev10 seg8.pt --steps 20000 > seg8.log 2>&1
grep -v -i warn seg8.log | sed -n '/final dev/,$p'
$PY calibrate_seg.py seg8.pt seg_dev10 seg8_calibration.json --attributes 2>&1 | grep -v -i warn
echo ALL DONE
