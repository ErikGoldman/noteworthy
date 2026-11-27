#!/bin/bash
# 2026-11-26: the simulated duration detector, locked-in (top choice only) against the lattice (counting over its alternatives), OLiMPiC dev.
cd "$(dirname "$0")"
P=../../analysis_2026-11-25/arc_pairs/paired_names.txt
for rate in 0.02 0.05 0.10; do
  for arm in locked lattice; do
    flag=$([ $arm = lattice ] && echo --lattice)
    echo "== duration error $rate, $arm"
    ../../../.venv/bin/python assemble_model3.py $P x_head.jsonl grouper10.pt --dim 192 --layers 6 --duration-noise $rate $flag 2>&1 | grep -v -i "warn\|self.enc"
  done
done
echo ALL DONE
