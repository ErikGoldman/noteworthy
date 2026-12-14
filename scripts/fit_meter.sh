#!/usr/bin/env bash
# Fits the meter model (train/seq/meter_model) for the sequence model $SEQ_CHECKPOINT: draws every system of the unseen
# held-out PDMX piano scores laid out like dev's (eval/meter_renders.py, CPU, $NW_DATA/meter_renders), has the reader
# read each clean and augmented (eval/meter_reads.py, GPU, $NW_RUNS/$NW_SEQ_RUN/meter_reads, eight shards a look), and
# fits the meter model's parameters on those readings (seq.meter_model.fit, CPU, peak about 7 GB) into
# $NW_RUNS/$NW_SEQ_RUN/meter, where seq_pages.py finds them beside the checkpoint. Each step skips what is done.
# Every step is seeded; the readings are bf16 on the GPU, which can differ in a token between GPUs, and the fitted
# parameters with them. train/seq/meter_model/params/l_system_mix1207_100k holds the published reader's parameters.
# usage: fit_meter.sh
set -euo pipefail
source "$(dirname "$0")/common.sh"

renders="$NW_DATA/meter_renders"
reads="$NW_RUNS/$NW_SEQ_RUN/meter_reads"
out="$NW_RUNS/$NW_SEQ_RUN/meter"
shards=8

[ -f "$out/signature.json" ] && { log "meter model: done ($out)"; exit 0; }
make_score_list
if [ ! -f "$renders/counts.json" ]; then
  log "meter model: drawing held-out renders"
  (cd "$ROOT/eval" && "$PY" meter_renders.py "$renders" --workers "$(( NW_RENDER_WORKERS < 8 ? NW_RENDER_WORKERS : 8 ))")
fi
log "meter model: reading them"
jobs=()
for look in clean aug; do for k in $(seq 0 $((shards - 1))); do jobs+=("$look:$k:$shards"); done; done
(cd "$ROOT/eval" && "$PY" meter_reads.py "$SEQ_CHECKPOINT" "$renders" "$reads" "${jobs[@]}")
log "meter model: fitting"
(cd "$ROOT/train" && "$PY" -m seq.meter_model.fit "$reads" "$out")
