#!/bin/bash
# 2026-11-26: seg4, the detector with attribute heads (duration, dots, stem, accidental, grace, beamed, staff) and clefs, key accidentals and
# arc ends as keypoints (train_seg_attr.py), on data built with all of them (seg_train6, seg_dev6).
set -e
cd "$(dirname "$0")"
PY=../../../.venv/bin/python
$PY build_seg_data.py ../../analysis_2026-11-25/arc_pairs/paired_names.txt seg_dev6 2>&1 | grep -v -i warn | tail -1
$PY build_seg_data.py ../../../data/raw/olimpic/olimpic-1.0-synthetic/samples.train.txt seg_train6 2>&1 | grep -v -i warn | tail -1
$PY train_seg_attr.py seg_train6 seg_dev6 seg4.pt --steps 20000 > seg4.log 2>&1
grep -v -i warn seg4.log | sed -n '/final dev/,$p'
$PY calibrate_seg.py seg4.pt seg_dev6 seg4_calibration.json --attributes 2>&1 | grep -v -i warn
echo ALL DONE
