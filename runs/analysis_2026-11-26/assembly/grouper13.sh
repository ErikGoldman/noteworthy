#!/bin/bash
# 2026-11-27: grouper13, grouper12's recipe (shuffled_train.sh) on an onset grid of 72 a quarter (grouping_data --grid 72), so nine-
# tuplets (eight ninths, song 4985973) have onsets on the grid and are trained on (on grid 24 their onsets were left out of the loss).
# While its data builds on the CPU, the pipeline with grouper12 on all of dev (the printed 9 now read as eight ninths); then training,
# then the pipeline with grouper13 on all of dev. One GPU job at a time.
set -e
cd /home/erikg/projects/noteworthy/runs/analysis_2026-11-26/assembly
PY=../../../.venv/bin/python; S=../segmentation; OLI=../../../data/raw/olimpic/olimpic-1.0-synthetic/samples.train.txt
$PY grouping_data.py $OLI x_train.jsonl train13_a.pt --noise --grid 72 > grid72_a.log 2>&1 &
$PY grouping_data.py $OLI x_train_b.jsonl train13_b.pt --noise --grid 72 > grid72_b.log 2>&1 &
$PY grouping_data.py $OLI x_train_musescore.jsonl train13_ms.pt --noise --grid 72 > grid72_ms.log 2>&1 &
$PY grouping_data.py pdmx_train_x.names.txt pdmx_train_x.jsonl train13_pdmx.pt --source pdmx_train --noise --grid 72 > grid72_pdmx.log 2>&1 &
$PY grouping_data.py ../../analysis_2026-11-25/arc_pairs/paired_names.txt x_head.jsonl dev13.pt --grid 72 > grid72_dev.log 2>&1 &
echo "== grouper12, nine read as eight ninths"
$PY score_pipeline.py $S/seg9.pt $S/seg_dev11 $S/seg9_calibration.json grouper12.pt pipeline_seg9_nine --jobs 16 2>&1 | grep -v -i "warn\|self.enc\|autocast" | tail -1
wait
$PY -c "
import torch; d = sum((torch.load(f) for f in ['train13_a.pt', 'train13_b.pt', 'train13_ms.pt', 'train13_pdmx.pt']), []); torch.save(d, 'train13.pt'); print(len(d), 'bars')"
$PY grouping_model.py train13.pt dev13.pt grouper13.pt --epochs 20 --layers 6 --dim 192 --jitter --seed 1 --grid 72 > grouper13.log 2>&1
grep -v -i "warn\|self.enc" grouper13.log | tail -2
echo "== grouper13"
$PY score_pipeline.py $S/seg9.pt $S/seg_dev11 $S/seg9_calibration.json grouper13.pt pipeline_seg9_g13 --jobs 16 2>&1 | grep -v -i "warn\|self.enc\|autocast" | tail -1
echo GROUPER13 DONE
