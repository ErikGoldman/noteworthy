#!/usr/bin/env bash
# Trains the learned system-crop model (train/crop_net.py), which eval/seq_pages.py uses to choose each system's crop
# rows: the ownership retrain of option E (Solution Reviews "Learned crop 3.3-3.6", adopted 2026-12-03). Needs
# build_data.sh's Verovio pages ($NW_DATA/synth/*.svg.gz with their .json).
#
#   1. render_crop_masks.py: the first NW_CROP_PAGES synth pages rendered whole and once per system alone, giving
#      each ink pixel its system ($NW_DATA/crop_masks, one npz per page; deterministic, kept across reruns).
#   2. render_class_masks.py: which ink of those pages is fingering and which is Ped. ($NW_DATA/crop_class_masks/fing
#      and /pedal; pages without the class get no file; deterministic).
#   3. train_crop.py: NW_CROP_STEPS steps at batch 16 from seed 0, validated every 2,000 on 600 systems of the last
#      300 pages, with the gap squeeze (0.5), fingering class moves (pages drawn 8 times as often) and Ped. class
#      moves at chance 0.8, and page furniture on half the pages.
#
# Result: $NW_RUNS/crop_model_own/best.pt (CROP_MODEL in common.sh). The adopted checkpoint was trained this way on
# 11,984 pages (16 of the first 12,000 have no staff a mask can find), 20,000 steps, locally on one RTX 5080 with 20
# loader workers, in 52 minutes; best.pt is step 18,000. GPU training is not bit-exact, so a rerun gives a model of the
# same recipe, not the same weights. Skipped when best.pt exists.
#
# E, the first network (adopted 2026-12-01; CROP_MODEL_E, $NW_RUNS/crop_model), is this recipe without step 2 and
# without train_crop.py's augment flags.
set -euo pipefail
source "$(dirname "$0")/common.sh"

out=$(dirname "$CROP_MODEL")
[ -f "$CROP_MODEL" ] && { log "crop model ready: $CROP_MODEL"; exit 0; }

masks="$NW_DATA/crop_masks"
classes="$NW_DATA/crop_class_masks"
mkdir -p "$masks"
(cd "$ROOT/train" && "$PY" render_crop_masks.py "$NW_DATA/synth" "$masks" 0 "$NW_CROP_PAGES" --jobs "$NW_RENDER_WORKERS")
for class in fing pedal; do
  (cd "$ROOT/train" && "$PY" render_class_masks.py "$NW_DATA/synth" "$classes/$class" 0 "$NW_CROP_PAGES" \
     --class "$class" --jobs "$NW_RENDER_WORKERS")
done

[ -e "$out" ] && { echo "$out exists without best.pt: move it aside first" >&2; exit 1; }
partial="$out.partial"
rm -rf "$partial" && mkdir -p "$partial"
(cd "$ROOT/train" && "$PY" train_crop.py "$masks" "$partial" --steps "$NW_CROP_STEPS" --batch 16 --seed 0 \
  --workers "$NW_TRAIN_WORKERS" --val-every 2000 --val-systems 600 --squeeze 0.5 --furniture 0.5 \
  --move-class "$classes/fing" 8 --move-class "$classes/pedal" 1 --move-chance 0.8) 2>&1 | tee -a "$partial/train.log"
mv "$partial" "$out"
log "crop model trained: $CROP_MODEL"
