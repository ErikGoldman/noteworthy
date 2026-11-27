#!/bin/bash
# 2026-11-27: seg9 resumed at step 10,000 (its weights; seg9_step10000.pt kept) after a CUDA "unknown error" at 07:19 ET while a pipeline
# scoring run shared the GPU; then its final evaluation and calibration as seg9.sh would have run them. Nothing else on the GPU meanwhile.
set -e
cd "$(dirname "$0")"
PY=../../../.venv/bin/python
$PY train_seg_attr.py seg_train11 seg_dev11 seg9.pt --steps 20000 --resume 10000 > seg9_resumed.log 2>&1
grep -v -i warn seg9_resumed.log | sed -n '/final dev/,$p'
$PY calibrate_seg.py seg9.pt seg_dev11 seg9_calibration.json --attributes 2>&1 | grep -v -i warn
echo ALL DONE
