#!/bin/bash
# 2026-11-26: detector data rebuilt with instance centres from each instance's largest blob (stray pixels of blended colours moved 6% of
# centres by over a quarter interline) and each instance's attributes (seg_targets.attributes); the same detector retrained, calibrated, broken down.
set -e
cd "$(dirname "$0")"
PY=../../../.venv/bin/python
D=../../../data/raw/olimpic/olimpic-1.0-synthetic
$PY build_seg_data.py ../../analysis_2026-11-25/arc_pairs/paired_names.txt seg_dev3 2>&1 | grep -v -i warn | tail -1
$PY build_seg_data.py $D/samples.train.txt seg_train3 2>&1 | grep -v -i warn | tail -1
$PY train_seg.py seg_train3 seg_dev3 seg2.pt --steps 20000 > seg2.log 2>&1
grep -v -i warn seg2.log | sed -n '/final dev/,$p' | tr -d '\n ' | head -c 1500; echo
$PY calibrate_seg.py seg2.pt seg_dev3 seg2_calibration.json 2>&1 | grep -v -i warn
$PY seg_errors.py seg2.pt seg_dev3 seg2_errors 2>&1 | grep -v -i warn
echo ALL DONE
