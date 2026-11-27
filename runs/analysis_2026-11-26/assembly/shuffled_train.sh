#!/bin/bash
# 2026-11-26: grouper12, grouper11's recipe (simulated detector noise, P(exists)) with each bar's events in a seeded random order, so that
# the order of events at one x (file order: voice 1 first) gives nothing away.
set -e
cd /home/erikg/projects/noteworthy/runs/analysis_2026-11-26/assembly
../../../.venv/bin/python grouping_data.py ../../../data/raw/olimpic/olimpic-1.0-synthetic/samples.train.txt x_train.jsonl train12_a.pt --noise > shuffled_a.log 2>&1 &
../../../.venv/bin/python grouping_data.py ../../../data/raw/olimpic/olimpic-1.0-synthetic/samples.train.txt x_train_b.jsonl train12_b.pt --noise > shuffled_b.log 2>&1 &
../../../.venv/bin/python grouping_data.py ../../../data/raw/olimpic/olimpic-1.0-synthetic/samples.train.txt x_train_musescore.jsonl train12_ms.pt --noise > shuffled_ms.log 2>&1 &
../../../.venv/bin/python grouping_data.py pdmx_train_x.names.txt pdmx_train_x.jsonl train12_pdmx.pt --source pdmx_train --noise > shuffled_pdmx.log 2>&1 &
../../../.venv/bin/python grouping_data.py ../../analysis_2026-11-25/arc_pairs/paired_names.txt x_head.jsonl dev12.pt > shuffled_dev.log 2>&1 &
wait
../../../.venv/bin/python -c "
import torch; d = sum((torch.load(f) for f in ['train12_a.pt', 'train12_b.pt', 'train12_ms.pt', 'train12_pdmx.pt']), []); torch.save(d, 'train12.pt'); print(len(d), 'bars')"
../../../.venv/bin/python grouping_model.py train12.pt dev12.pt grouper12.pt --epochs 20 --layers 6 --dim 192 --jitter --seed 1 > grouper12.log 2>&1
echo TRAINED
for args in "" "--existence-noise 0.05 --lattice" "--duration-noise 0.05 --lattice"; do
  echo "== grouper12 $args"; ../../../.venv/bin/python assemble_model3.py ../../analysis_2026-11-25/arc_pairs/paired_names.txt x_head.jsonl grouper12.pt --dim 192 --layers 6 $args 2>&1 | grep -v -i "warn\|self.enc\|want of"
done
echo "== grouper12 PDMX"; ../../../.venv/bin/python assemble_model3.py pdmx_names.txt pdmx_x.jsonl grouper12.pt --dim 192 --layers 6 --source pdmx 2>&1 | grep -v -i "warn\|self.enc\|want of"
echo "== grouper11 PDMX, shuffled"; ../../../.venv/bin/python assemble_model3.py pdmx_names.txt pdmx_x.jsonl grouper11.pt --dim 192 --layers 6 --source pdmx 2>&1 | grep -v -i "warn\|self.enc\|want of"
echo ALL DONE
