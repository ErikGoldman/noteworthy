#!/bin/bash
# 2026-11-26: seg4 resumed at step 10,000 (its weights; seg4_step10000.pt kept) with train_seg_attr's windowed loader, then its final
# evaluation and calibration as seg4.sh would have run them.
set -e
cd "$(dirname "$0")"
PY=../../../.venv/bin/python
$PY train_seg_attr.py seg_train6 seg_dev6 seg4.pt --steps 20000 --resume 10000 > seg4_resumed.log 2>&1
grep -v -i warn seg4_resumed.log | sed -n '/final dev/,$p'
$PY calibrate_seg.py seg4.pt seg_dev6 seg4_calibration.json --attributes 2>&1 | grep -v -i warn
echo ALL DONE
