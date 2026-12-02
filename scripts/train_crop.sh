#!/usr/bin/env bash
# Trains the learned system-crop model (train/crop_net.py; option E of the Solution Review "system crops", adopted
# 2026-12-01), which eval/seq_pages.py uses to choose each system's crop rows. Needs build_data.sh's Verovio pages
# ($NW_DATA/synth/*.svg.gz with their .json).
#
#   1. render_crop_masks.py: the first NW_CROP_PAGES synth pages rendered whole and once per system alone, giving
#      each ink pixel its system ($NW_DATA/crop_masks, one npz per page; deterministic, kept across reruns).
#   2. train_crop.py: NW_CROP_STEPS steps at batch 16, validated every 2,000 on 600 systems of the last 300 pages.
#
# Result: $NW_RUNS/crop_model/best.pt (CROP_MODEL in common.sh). The adopted checkpoint was trained this way on
# 11,984 pages (16 of the first 12,000 have no staff a mask can find), 20,000 steps, on one rented GPU with 22 loader
# workers, in about an hour; best.pt is step 16,000. GPU training is not bit-exact, so a rerun gives a model of the
# same recipe, not the same weights. Skipped when best.pt exists.
set -euo pipefail
source "$(dirname "$0")/common.sh"

out="$NW_RUNS/crop_model"
[ -f "$CROP_MODEL" ] && { log "crop model ready: $CROP_MODEL"; exit 0; }

masks="$NW_DATA/crop_masks"
mkdir -p "$masks"
(cd "$ROOT/train" && "$PY" render_crop_masks.py "$NW_DATA/synth" "$masks" 0 "$NW_CROP_PAGES" --jobs "$NW_RENDER_WORKERS")

[ -e "$out" ] && { echo "$out exists without best.pt: move it aside first" >&2; exit 1; }
partial="$out.partial"
rm -rf "$partial" && mkdir -p "$partial"
(cd "$ROOT/train" && "$PY" train_crop.py "$masks" "$partial" --steps "$NW_CROP_STEPS" --batch 16 \
  --workers "$NW_TRAIN_WORKERS" --val-every 2000 --val-systems 600) 2>&1 | tee -a "$partial/train.log"
mv "$partial" "$out"
log "crop model trained: $CROP_MODEL"
