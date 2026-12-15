#!/usr/bin/env bash
# Trains the system-crop sequence model (train/seq) on the data build_seq_data.sh makes, on the samples with
# staff positions, monitoring it on OLiMPiC scanned dev. Result: $NW_RUNS/$NW_SEQ_RUN/: best.pt, and the
# averaged weights every 10,000 steps and at the last step ($SEQ_CHECKPOINT, what is scored). A run that stopped goes on from
# its last.pt; a new run takes its own NW_SEQ_RUN and NW_SEQ_DATA. benchmark_seq.sh scores it.
# The recipe is l_system_mix1202_100k's (EXPERIMENTS.md, 2026-12-03/04) with 2.1b's set in place of plain 2.1's,
# OLiMPiC's v2 labels, the shared-head set (2.8, MULTI_VOICE.md 2026-12-05) at weight 1, as every fix set, and grace Q22's
# beamed-grace sets (MARKS.md 2026-12-06) at 0.3, a fixed 30% of each, about 1.6% of the mix (the user's call 2026-12-07:
# Q22 moved no grace bar alone, and beamed-grace renders have invented graces). For the run after it (the user's calls of
# 2026-12-07, MULTI_VOICE.md and MARKS.md): the four Verovio sets drawn with cross-staff voices' rests where prints draw
# them (*_xs_rests, rests option 2.1), in their places, and also every such system in sets of their own (pdmx and beams
# *_cross_staff_rests at 1, about 0.8% of the mix: in place they reach only 74 crops), and the graces slurred into
# either voice (*_slurred_graces) at 0.15 each, about 1.5%, and lone notes whose voice only the stems name, the other
# voice's rests hidden (pdmx_lone_rests, lone-notes option 2.1) at 0.3, about 0.7%. The fix sets' grace slashes follow the
# drawing (seq.grace_slash, rebuilt 2026-12-07). Its sets keep that run's order, the new sets after the other
# fix sets: the order decides which sample each seeded draw takes. Added for l_system_mix1210_100k (the user's calls of
# 2026-12-10): one-stem chords across the staves (pdmx_cross_staff_chords_v2, A1, MULTI_VOICE.md 2026-12-10) at 0.4,
# and uneven beam ink (two tones) on 0.25 of crops (--uneven-beam-ink, EXPERIMENTS.md 2026-12-10 07:00).
# Added for the run after it (the user, 2026-12-11): fingering digits beside
# noteheads on 0.25 of crops (--fingering-beside-heads, MARKS.md 2026-12-11). The final run, l_system_mix1215_100k (the
# user, 2026-12-14 and 12-15, TODO.md "Next training run"): every Verovio fix set in its "_arcs2" build (arcs labelled as
# drawn, slurs over a break drawn as half arcs; build_seq_data.sh), the shared-beam sets as "_stems" (moved notes keep
# their stems); the bookmark (--bookmark, seq.bookmark; EXPERIMENTS.md 2026-12-12 22:30), its place taught on the crops
# with x files (pdmx_xs_rests_arcs2 and pdmx_long_systems_arcs2), with the taught crops' word numbers moved by one amount
# (--offset-numbers); long systems of 7-12 bars at LONG_SYSTEMS_WEIGHT; and the four turn-taking form sets (seq.turn_forms;
# MULTI_VOICE.md 2026-12-15) at the share of draws each had in the 2026-12-15 pilot's turn_forms arm, about 5% each.
# Options given are passed on to train_seq.py: --print-args prints the run's options and stops.
# usage: train_seq.sh [TRAIN_SEQ_OPTIONS...]
set -euo pipefail
source "$(dirname "$0")/common.sh"

olimpic="$RAW/olimpic"
clean_dev="$NW_DATA/olimpic_dev_clean.txt"

data="${NW_SEQ_DATA:-$NW_DATA}"
crops="$data/seq2"
# v2 draws tuplet numbers as the songs' scores do; v1 labels many unnumbered groups as numbered (hidden-digit
# Problem Review, EXPERIMENTS.md 2026-12-04 18:20).
OLIMPIC_WRITTEN="$data/olimpic_written_v2"
grandstaff="$data/grandstaff_written_v2"
# Handwriting, about 10% of samples: drawn by Smashcima, and real (MusiCorpus: 53 grand staves,
# about 0.5%, each seen often; more would teach those pages rather than handwriting).
SMASHCIMA_WEIGHT=2
MUSICORPUS_WEIGHT=30
LONG_SYSTEMS_WEIGHT=2  # about 5% of the mix (the bookmark landing's weight; its Solution Review asked for about 5%)
# PDMX holds copies of some OLiMPiC songs: monitor on the dev songs without one. The list is fixed by the OLiMPiC split
# and the training sources, so it is made once; a cloud machine gets it from R2, without the sources it is made from.
[ -s "$clean_dev" ] || (cd "$ROOT/eval" && "$PY" olimpic_benchmark.py list --split dev > "$clean_dev")
(cd "$ROOT/train" && "$PY" train_seq.py --data "$OLIMPIC_WRITTEN:train:2" "$grandstaff:train" \
  "$crops/pdmx_xs_rests_arcs2:train" "$crops/beams_xs_rests_arcs2:train" "$crops/round_xs_rests_arcs2:train" \
  "$crops/marks_xs_rests_arcs2:train" "$crops/musescore:train" \
  "$crops/pdmx_broken_beams_arcs2:train" "$crops/beams_broken_beams_arcs2:train" "$crops/pdmx_long_accents_arcs2:train" \
  "$crops/beams_long_accents_arcs2:train" "$crops/pdmx_v_accents_dotted_rows_arcs2:train" \
  "$crops/pdmx_shared_beams_full_stems:train" "$crops/beams_shared_beams_full_stems:train" \
  "$crops/round_shared_beams_full_stems:train" "$crops/marks_shared_beams_full_stems:train" "$crops/pdmx_shared_heads_arcs2:train" \
  "$crops/pdmx_beamed_graces_arcs2:train:0.3" "$crops/beams_beamed_graces_arcs2:train:0.3" \
  "$crops/pdmx_slurred_graces_arcs2:train:0.15" "$crops/beams_slurred_graces_arcs2:train:0.15" \
  "$crops/pdmx_cross_staff_rests_arcs2:train:1" "$crops/beams_cross_staff_rests_arcs2:train:1" \
  "$crops/pdmx_lone_rests_arcs2:train:0.3" "$crops/pdmx_cross_staff_chords_v2_arcs2:train:0.4" \
  "$crops/pdmx_long_systems_arcs2:train:$LONG_SYSTEMS_WEIGHT" \
  "$crops/unmarked_arcs2:train:1" "$crops/smashcima:train:$SMASHCIMA_WEIGHT" "$data/musicorpus:train:$MUSICORPUS_WEIGHT" \
  "$crops/pdmx_turn_across_flagged:train:10" "$crops/pdmx_turn_beat_straddling:train:5" \
  "$crops/pdmx_turn_lone_triplet:train:5" "$crops/pdmx_turn_graces_down:train:2" \
  --staff-samples-only "$data/staff_positions_v2" \
  --dev "$olimpic/olimpic-1.0-scanned:dev" --dev-samples "$clean_dev" --dev-count 615 \
  --out "$NW_RUNS/$NW_SEQ_RUN" --height 512 --batch 10 --lr 3e-4 --warmup 4800 --steps "$NW_SEQ_STEPS" \
  --uneven-beam-ink 0.25 --fingering-beside-heads 0.25 \
  --bookmark --place-weight 0.2 --withheld-bookmarks 0.15 --offset-numbers 1.0 --eval-every 5000 --workers "$NW_TRAIN_WORKERS" --seed 0 "$@") 2>&1 | tee -a "$NW_RUNS/$NW_SEQ_RUN.log"
