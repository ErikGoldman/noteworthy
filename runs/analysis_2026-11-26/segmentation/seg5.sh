#!/bin/bash
# 2026-11-26: seg5, seg4's recipe on targets whose centres are each instance's own pixels (seg_targets.own_pixels: a hollow head's broken
# ring, a clef's pieces), with the fast loader (windowed targets, compact batches); evaluation, calibration, staff check.
set -e
cd "$(dirname "$0")"
PY=../../../.venv/bin/python
$PY build_seg_data.py ../../../data/raw/olimpic/olimpic-1.0-synthetic/samples.train.txt seg_train7 2>&1 | grep -v -i warn | tail -1
$PY train_seg_attr.py seg_train7 seg_dev7 seg5.pt --steps 20000 > seg5.log 2>&1
grep -v -i warn seg5.log | sed -n '/final dev/,$p'
$PY calibrate_seg.py seg5.pt seg_dev7 seg5_calibration.json --attributes 2>&1 | grep -v -i warn
echo ALL DONE
