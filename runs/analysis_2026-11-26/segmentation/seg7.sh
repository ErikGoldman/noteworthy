#!/bin/bash
# 2026-11-26: seg7, seg6's recipe plus a printed-tuplet attribute (none, 3:2, other), on data built with it (seg_train9, seg_dev9);
# trained once seg6.sh has finished; evaluation and calibration.
set -e
cd "$(dirname "$0")"
PY=../../../.venv/bin/python
$PY build_seg_data.py ../../analysis_2026-11-25/arc_pairs/paired_names.txt seg_dev9 --workers 12 2>&1 | grep -v -i warn | tail -1
$PY build_seg_data.py ../../../data/raw/olimpic/olimpic-1.0-synthetic/samples.train.txt seg_train9 --workers 12 2>&1 | grep -v -i warn | tail -1
until grep -q "ALL DONE" /tmp/claude-1000/-home-erikg-projects-noteworthy/ac56e5eb-03bc-4db1-8281-3f6e470f3ce1/tasks/bmt09rh3r.output 2>/dev/null; do sleep 30; done
$PY train_seg_attr.py seg_train9 seg_dev9 seg7.pt --steps 20000 > seg7.log 2>&1
grep -v -i warn seg7.log | sed -n '/final dev/,$p'
$PY calibrate_seg.py seg7.pt seg_dev9 seg7_calibration.json --attributes 2>&1 | grep -v -i warn
echo ALL DONE
