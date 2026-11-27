#!/bin/bash
# 2026-11-27: seg9, seg8's recipe plus articulations and fermatas as keypoints (one per glyph); data seg_train11, seg_dev11; trained once
# seg8.sh has finished; evaluation and calibration.
set -e
cd "$(dirname "$0")"
PY=../../../.venv/bin/python
$PY build_seg_data.py ../../analysis_2026-11-25/arc_pairs/paired_names.txt seg_dev11 --workers 12 2>&1 | grep -v -i warn | tail -1
$PY build_seg_data.py ../../../data/raw/olimpic/olimpic-1.0-synthetic/samples.train.txt seg_train11 --workers 12 2>&1 | grep -v -i warn | tail -1
until grep -q "ALL DONE" /tmp/claude-1000/-home-erikg-projects-noteworthy/ac56e5eb-03bc-4db1-8281-3f6e470f3ce1/tasks/b8ef38cj5.output 2>/dev/null; do sleep 60; done
$PY train_seg_attr.py seg_train11 seg_dev11 seg9.pt --steps 20000 > seg9.log 2>&1
grep -v -i warn seg9.log | sed -n '/final dev/,$p'
$PY calibrate_seg.py seg9.pt seg_dev11 seg9_calibration.json --attributes 2>&1 | grep -v -i warn
echo ALL DONE
