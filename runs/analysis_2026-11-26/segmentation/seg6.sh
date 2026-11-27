#!/bin/bash
# 2026-11-26: seg6, seg5's recipe on targets with beams across barlines and staves (<beamSpan>) in the beam channel and their notes beamed
# (seg_train8, seg_dev8); trained once seg5.sh has finished; evaluation and calibration.
set -e
cd "$(dirname "$0")"
PY=../../../.venv/bin/python
until grep -q "ALL DONE" /tmp/claude-1000/-home-erikg-projects-noteworthy/ac56e5eb-03bc-4db1-8281-3f6e470f3ce1/tasks/b5hzyt26q.output 2>/dev/null; do sleep 30; done
$PY train_seg_attr.py seg_train8 seg_dev8 seg6.pt --steps 20000 > seg6.log 2>&1
grep -v -i warn seg6.log | sed -n '/final dev/,$p'
$PY calibrate_seg.py seg6.pt seg_dev8 seg6_calibration.json --attributes 2>&1 | grep -v -i warn
echo ALL DONE
