#!/bin/bash
# 2026-11-26: the simulated detector's existence noise (faint true symbols, spurious ones), locked-in (threshold 0.5) against the lattice.
cd "$(dirname "$0")"
P=../../analysis_2026-11-25/arc_pairs/paired_names.txt
S=/tmp/claude-1000/-home-erikg-projects-noteworthy/4f812198-a044-467a-aa6f-b9c88d97d2e9/scratchpad
run() { out=$1; shift; ../../../.venv/bin/python assemble_model3.py $P x_head.jsonl grouper10.pt --dim 192 --layers 6 "$@" 2>&1 | grep -v -i "warn\|self.enc\|want of a meter" > $S/$out.txt; }
run clean & run e02_locked --existence-noise 0.02; wait
run e02_lattice --existence-noise 0.02 --lattice & run e05_locked --existence-noise 0.05; wait
run e05_lattice --existence-noise 0.05 --lattice & run e10_locked --existence-noise 0.10; wait
run e10_lattice --existence-noise 0.10 --lattice
for f in clean e02_locked e02_lattice e05_locked e05_lattice e10_locked e10_lattice; do echo "== $f"; cat $S/$f.txt; done
echo ALL DONE
