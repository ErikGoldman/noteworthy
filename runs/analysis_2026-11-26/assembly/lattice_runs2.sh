#!/bin/bash
# 2026-11-26: counting before the time rule; clean, and the simulated duration detector locked-in / lattice.
cd "$(dirname "$0")"
P=../../analysis_2026-11-25/arc_pairs/paired_names.txt
run() { echo "== $*"; ../../../.venv/bin/python assemble_model3.py $P x_head.jsonl grouper10.pt --dim 192 --layers 6 "$@" 2>&1 | grep -v -i "warn\|self.enc\|want of a meter"; }
run --counted-first &
run --duration-noise 0.02 --lattice > /tmp/claude-1000/-home-erikg-projects-noteworthy/4f812198-a044-467a-aa6f-b9c88d97d2e9/scratchpad/l2.txt
wait; cat /tmp/claude-1000/-home-erikg-projects-noteworthy/4f812198-a044-467a-aa6f-b9c88d97d2e9/scratchpad/l2.txt
for rate in 0.02 0.05 0.10; do
  run --duration-noise $rate --counted-first > /tmp/claude-1000/-home-erikg-projects-noteworthy/4f812198-a044-467a-aa6f-b9c88d97d2e9/scratchpad/a$rate.txt &
  run --duration-noise $rate --lattice --counted-first > /tmp/claude-1000/-home-erikg-projects-noteworthy/4f812198-a044-467a-aa6f-b9c88d97d2e9/scratchpad/b$rate.txt
  wait; cat /tmp/claude-1000/-home-erikg-projects-noteworthy/4f812198-a044-467a-aa6f-b9c88d97d2e9/scratchpad/a$rate.txt /tmp/claude-1000/-home-erikg-projects-noteworthy/4f812198-a044-467a-aa6f-b9c88d97d2e9/scratchpad/b$rate.txt
done
echo ALL DONE
