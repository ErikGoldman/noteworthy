#!/usr/bin/env bash
# The headline dev score of a reading (docs/EVALUATION_PROTOCOL.md): OMR-NED with Voicing and slurs by note (omr_ned.py's
# defaults) and --whole-page-alignment, against print gold with --ambiguous-marks --either-ottava and the sets' print
# fixes. PRED_DIR holds P/ (Polish dev) and V/ (Spec 5 dev) of <page>.musicxml; writes PRED_DIR/{P,V}.json and .log, and
# links each page's gold into PRED_DIR/gold_{P,V}.
# Polish print gold is runs/analysis_2026-12-13/gold_rulings/gold_polish_print, rebuilt by eval/gold_overrides.py from
# data/raw/polish_scores/gold_terminated and eval/polish_overrides.jsonl on 2026-12-13 (the user's 27 rulings of
# 2026-12-13 on the dev pages: printed slurs gold lacked, grace slurs, two arcs on a chord pair as two slurs, octaves on
# one stem voiced as one chord); earlier builds (runs/analysis_2026-12-11/gold_rulings/gold_polish_print of 2026-12-11,
# the user's rulings of 2026-12-10: the gold review cards, and a natural printed once for two voices shown in both;
# runs/analysis_2026-12-07/polish096_gold/gold_polish_print of 2026-12-07, the user's ruling on Polish 096 bars 3 and 4:
# the stems-down 8ths regrouped with the half note, as bar 5;
# runs/analysis_2026-12-05/strokes_gold/gold_polish_print of 2026-12-05, the user's stroke rulings on Polish 065:
# either-mark staccatos on the strokes of bars 12, 16 and 38, plain staccatos in bars 20 and 36, bar 33's staccato
# removed; runs/analysis_2026-12-04/voicing_gold2/gold_polish_print of 2026-12-04, the voicing
# gold's second batch: Polish 096 bar 5 regrouped, 058 bar 18's half rest hidden; runs/analysis_2026-12-03/rest_gold_2/
# gold_polish_print of 2026-12-03 15:08, rest_gold/gold_polish_print of 13:00, runs/analysis_2026-12-01/crop_adopt/
# gold_polish_print) are chosen with POLISH_PRINT_GOLD=<dir>. Spec 5 is the tracked eval/spec5_dev_gold (copied byte
# for byte from runs/spec5/val_2026-11-22/gold's links on 2026-12-04; 5 pages regrouped there since by the voicing
# gold's second batch, Op. 19b p006 bar 44's lower staccato added on 2026-12-05, and 11 pages corrected on 2026-12-11 by
# the same rulings).
# NW_SCORE_JOBS sets omr_ned.py's --jobs (4: Spec 5 at 8 was killed at a 6 GB cap). Run it capped:
#   systemd-run --user --scope -q -p MemoryMax=6G -p MemorySwapMax=0 -- scripts/score_dev.sh PRED_DIR
# Moved here from runs/analysis_2026-12-01/crop_adopt/score.sh (2026-12-05), which now calls this.
# usage: score_dev.sh PRED_DIR
set -uo pipefail
source "$(dirname "$0")/common.sh"
D=$(cd "$1" && pwd)
P=${POLISH_PRINT_GOLD:-$ROOT/runs/analysis_2026-12-13/gold_rulings/gold_polish_print}; V=$ROOT/eval/spec5_dev_gold
jobs=${NW_SCORE_JOBS:-4}
for set in P V; do
  gold=${!set}; fixes=$ROOT/eval/$([ $set = P ] && echo polish || echo spec5)_print_fixes.jsonl
  sub=$D/gold_$set; mkdir -p "$sub"
  for f in "$D/$set"/*.musicxml; do n=$(basename "$f" .musicxml); ln -sf "$gold/$n.krn" "$sub/$n.krn"; done
  (cd "$ROOT/eval" && "$MUSICDIFF_PY" omr_ned.py "$D/$set" "$sub" --pred-format musicxml --out "$D/$set.json" --jobs "$jobs" \
     --whole-page-alignment --ambiguous-marks --either-ottava --gold-print-fixes "$fixes") > "$D/$set.log" 2>&1
  tail -1 "$D/$set.log"
done
