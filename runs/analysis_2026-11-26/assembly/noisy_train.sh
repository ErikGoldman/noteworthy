#!/bin/bash
# 2026-11-26: grouper11, grouper10's data with the simulated detector's noise (per bar 0, 2, 5 or 10%; P(exists) as a 22nd feature).
set -e
cd /home/erikg/projects/noteworthy/runs/analysis_2026-11-26/assembly
../../../.venv/bin/python grouping_data.py ../../../data/raw/olimpic/olimpic-1.0-synthetic/samples.train.txt x_train.jsonl train11_a.pt --noise > noisy_a.log 2>&1 &
../../../.venv/bin/python grouping_data.py ../../../data/raw/olimpic/olimpic-1.0-synthetic/samples.train.txt x_train_b.jsonl train11_b.pt --noise > noisy_b.log 2>&1 &
../../../.venv/bin/python grouping_data.py ../../../data/raw/olimpic/olimpic-1.0-synthetic/samples.train.txt x_train_musescore.jsonl train11_ms.pt --noise > noisy_ms.log 2>&1 &
../../../.venv/bin/python grouping_data.py pdmx_train_x.names.txt pdmx_train_x.jsonl train11_pdmx.pt --source pdmx_train --noise > noisy_pdmx.log 2>&1 &
../../../.venv/bin/python grouping_data.py ../../analysis_2026-11-25/arc_pairs/paired_names.txt x_head.jsonl dev11.pt > noisy_dev.log 2>&1 &
wait
../../../.venv/bin/python -c "
import torch; d = sum((torch.load(f) for f in ['train11_a.pt', 'train11_b.pt', 'train11_ms.pt', 'train11_pdmx.pt']), []); torch.save(d, 'train11.pt'); print(len(d), 'bars')"
../../../.venv/bin/python grouping_model.py train11.pt dev11.pt grouper11.pt --epochs 20 --layers 6 --dim 192 --jitter --seed 1 > grouper11.log 2>&1
echo TRAINED
