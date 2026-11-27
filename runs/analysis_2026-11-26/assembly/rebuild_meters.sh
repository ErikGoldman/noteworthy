#!/bin/bash
# 2026-11-26: the grouping features rebuilt with each system's true starting meter (drawn.meter_at_start), then grouper10 trained as grouper9.
set -e
cd /home/erikg/projects/noteworthy/runs/analysis_2026-11-26/assembly
../../../.venv/bin/python grouping_data.py ../../../data/raw/olimpic/olimpic-1.0-synthetic/samples.train.txt x_train.jsonl train10_a.pt > rebuild_a.log 2>&1 &
../../../.venv/bin/python grouping_data.py ../../../data/raw/olimpic/olimpic-1.0-synthetic/samples.train.txt x_train_b.jsonl train10_b.pt > rebuild_b.log 2>&1 &
../../../.venv/bin/python grouping_data.py ../../../data/raw/olimpic/olimpic-1.0-synthetic/samples.train.txt x_train_musescore.jsonl train10_ms.pt > rebuild_ms.log 2>&1 &
../../../.venv/bin/python grouping_data.py pdmx_train_x.names.txt pdmx_train_x.jsonl train10_pdmx.pt --source pdmx_train > rebuild_pdmx.log 2>&1 &
../../../.venv/bin/python grouping_data.py ../../analysis_2026-11-25/arc_pairs/paired_names.txt x_head.jsonl dev10.pt > rebuild_dev.log 2>&1 &
wait
../../../.venv/bin/python -c "
import torch; d = sum((torch.load(f) for f in ['train10_a.pt', 'train10_b.pt', 'train10_ms.pt', 'train10_pdmx.pt']), []); torch.save(d, 'train10.pt'); print(len(d), 'bars')"
../../../.venv/bin/python grouping_model.py train10.pt dev10.pt grouper10.pt --epochs 20 --layers 6 --dim 192 --jitter --seed 1 > grouper10.log 2>&1
echo TRAINED
