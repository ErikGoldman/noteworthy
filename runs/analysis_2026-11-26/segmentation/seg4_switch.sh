#!/bin/bash
# 2026-11-26: at seg4's step-15,000 checkpoint, stop the run resumed at 10,000 and resume again from 15,000 with compact batches
# (train_seg_attr.widened), then the final evaluation and calibration.
cd "$(dirname "$0")"
PY=../../../.venv/bin/python
until grep -q "^step 15000 dev" seg4_resumed.log; do sleep 10; done
cp seg4.pt seg4_step15000.pt
for pid in $(ps -eo pid,args | awk '/[s]eg4_resume.sh/ {print $1}') $(ps -eo pid,args | awk '/[t]rain_seg_attr.py seg_train6/ {print $1}'); do kill $pid; done
sleep 5
$PY train_seg_attr.py seg_train6 seg_dev6 seg4.pt --steps 20000 --resume 15000 > seg4_resumed2.log 2>&1
grep -v -i warn seg4_resumed2.log | sed -n '/final dev/,$p'
$PY calibrate_seg.py seg4.pt seg_dev6 seg4_calibration.json --attributes 2>&1 | grep -v -i warn
echo ALL DONE
