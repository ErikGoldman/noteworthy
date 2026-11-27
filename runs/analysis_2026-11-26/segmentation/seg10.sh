#!/bin/bash
# 2026-11-27: seg10, seg9's recipe and data (seg_train11, seg_dev11) with grace heads weighted x10 in the grace attribute's loss
# (train_seg_attr.CLASS_WEIGHTS: seg9 read 103 of 132 true grace heads on 400 dev systems as grace); evaluation and calibration.
# Alone on the GPU (a CUDA error at 07:19 ET came with training and scoring sharing it).
set -e
cd "$(dirname "$0")"
PY=../../../.venv/bin/python
$PY train_seg_attr.py seg_train11 seg_dev11 seg10.pt --steps 20000 > seg10.log 2>&1
grep -v -i warn seg10.log | sed -n '/final dev/,$p'
$PY calibrate_seg.py seg10.pt seg_dev11 seg10_calibration.json --attributes 2>&1 | grep -v -i warn
echo ALL DONE
