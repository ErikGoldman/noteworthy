#!/usr/bin/env bash
# Builds the sequence model's training data in $NW_SEQ_DATA (default $NW_DATA): our PDMX system
# crops engraved by Verovio (build_seq_dataset.py) in four styles and by MuseScore
# (build_musescore_crops.py; without a display, on a virtual one), handwritten crops drawn by our
# Smashcima fork (build_smashcima_crops.py), real piano grand staves from MusiCorpus
# (build_musicorpus_crops.py), OLiMPiC synthetic relabelled with pitches as
# printed, and GrandStaff-LMX rebuilt with its sources' clefs, keys and meters
# (rebuild_grandstaff_lmx.py), time symbols and barlines as tokens; and every crop's staff positions
# (find_staff_positions.py), which train_seq.sh keeps its samples by.
# Safe to stop and run again: the crop builders skip scores already built, and the relabelled sets
# are rewritten whole. A changed builder needs a fresh data directory. Before training on new or
# changed crops, check them by eye: docs/TRAINING_DATA_CHECKS.md.
# usage: build_seq_data.sh
set -euo pipefail
source "$(dirname "$0")/common.sh"

olimpic="$RAW/olimpic"
data="${NW_SEQ_DATA:-$NW_DATA}"
crops="$data/seq2"
build_crops() {
  local name=$1; shift
  (cd "$ROOT/train" && "$PY" build_seq_dataset.py --scores "$NW_DATA/render_scores.txt" --out "$crops/$name" \
    --workers "$NW_RENDER_WORKERS" "$@" 2>&1 | grep -v '^\[Warning\]')
}
make_score_list
build_crops pdmx
build_crops beams --systems-per-score 2 --thick-beams
build_crops round --systems-per-score 2 --thick-beams --round-heads
build_crops marks --systems-per-score 2 --thick-beams --marks
# Prints often number the first tuplets of a run and no more: systems with tuplets, numbers hidden.
build_crops unmarked --systems-per-score 2 --unmarked-tuplets
# Figures the prints have and the sources almost never do (MARKS.md, 2026-12-02), each set in the styles its pilot
# used, tuplet numbers hidden "often" as there: second beams broken inside groups (seq.broken_beams), accents 2 to 5
# interlines wide (seq.long_accents), stem-up strong accents drawn as a V below with each V note's beamed group
# dotted (seq.v_accents' dotted-rows, option 2.1b, MARKS.md 2026-12-03; up to 10 systems a score, as few scores have
# one). 2.1b replaced plain 2.1 (pdmx_v_accents, l_system_mix1202_100k's set) on the same systems, as its pilot did.
build_crops pdmx_broken_beams --broken-beams --tuplet-hiding often
build_crops beams_broken_beams --systems-per-score 2 --thick-beams --broken-beams --tuplet-hiding often
build_crops pdmx_long_accents --long-accents --tuplet-hiding often
build_crops beams_long_accents --systems-per-score 2 --thick-beams --long-accents --tuplet-hiding often
build_crops pdmx_v_accents_dotted_rows --systems-per-score 10 --v-accents dotted-rows --tuplet-hiding often
# Sixteenth runs shared across the hands or between two voices of a staff (seq.shared_beams; MULTI_VOICE.md, 2026-12-02),
# in Q13's pilot styles. "_full": the pilot's sets, on scores 1-16,000, hold the plain names.
build_crops pdmx_shared_beams_full --shared-beams
build_crops beams_shared_beams_full --systems-per-score 2 --thick-beams --shared-beams
build_crops round_shared_beams_full --systems-per-score 2 --thick-beams --round-heads --shared-beams
build_crops marks_shared_beams_full --systems-per-score 2 --thick-beams --marks --shared-beams
# One printed notehead serving two voices of different lengths, drawn as one open head in both stem layouts
# (seq.shared_heads; option 2.8, MULTI_VOICE.md 2026-12-04 13:45 and 2026-12-05). Its own builder: Q14's pilot drew
# every system that holds such a head, twice, and the set reproduces it.
(cd "$ROOT/train" && "$PY" build_shared_head_crops.py --scores "$NW_DATA/render_scores.txt" \
  --out "$crops/pdmx_shared_heads" --workers "$NW_RENDER_WORKERS" 2>&1 | grep -v '^\[Warning\]')
# Grace figures inside beamed groups (seq.beamed_graces; grace Q22, MARKS.md 2026-12-05 16:20 and 2026-12-06), in Q22's
# two styles. Its own builder: Q22 drew the graces on its matched control's systems, and the set reproduces it.
build_beamed_graces() {
  local name=$1; shift
  (cd "$ROOT/train" && "$PY" build_beamed_grace_crops.py --scores "$NW_DATA/render_scores.txt" --out "$crops/$name" \
    --workers "$NW_RENDER_WORKERS" "$@" 2>&1 | grep -v '^\[Warning\]')
}
build_beamed_graces pdmx_beamed_graces
build_beamed_graces beams_beamed_graces --systems-per-score 2 --thick-beams
# v2: tuplet numbers drawn as the scores draw them (2026-11-17). The sets before it, olimpic_written
# and olimpic_written_dev, are built by this script's history (git log scripts/build_seq_data.sh).
(cd "$ROOT/train" && "$PY" build_olimpic_written.py "$olimpic/olimpic-1.0-synthetic" "$olimpic/lieder" "$data/olimpic_written_v2")
# OLiMPiC's dev systems, synthetic and scanned, labelled the same way: eval/outer_notes.py's set.
outer_dev="$NW_DATA/olimpic_written_dev_v2"
for source in synthetic scanned; do
  (cd "$ROOT/train" && "$PY" build_olimpic_written.py "$olimpic/olimpic-1.0-$source" "$olimpic/lieder" "$outer_dev/$source" dev)
done
(cd "$ROOT/train" && with_display "$PY" rebuild_grandstaff_lmx.py "$olimpic/grandstaff-lmx" "$data/grandstaff_rebuilt")
# v2: systems with a tie across an edge left out (2026-11-13); the set before it is grandstaff_written.
(cd "$ROOT/train" && "$PY" build_grandstaff_written.py "$olimpic/grandstaff-lmx" "$data/grandstaff_written_v2" --rebuilt "$data/grandstaff_rebuilt")
(cd "$ROOT/train" && with_display "$PY" build_musescore_crops.py --scores "$NW_DATA/render_scores.txt" \
  --out "$crops/musescore")
(cd "$ROOT/train" && "$SMASHCIMA_PY" build_smashcima_crops.py --scores "$NW_DATA/render_scores.txt" \
  --out "$crops/smashcima" --systems-per-score 1 --workers "$NW_SMASHCIMA_WORKERS")
(cd "$ROOT/train" && "$PY" build_musicorpus_crops.py "$RAW/musicorpus/musicorpus_v1.0" --out "$data/musicorpus")
# Each crop's staff positions (train_seq.py --staff-samples-only or --staves), and OLiMPiC scanned dev's. v2: the
# line finder of 2026-11-13 (whole-strip lines); staff_positions holds an earlier finder's.
(cd "$ROOT/train" && "$PY" find_staff_positions.py "$data/staff_positions_v2" "$data/olimpic_written_v2:train" \
  "$data/grandstaff_written_v2:train" "$crops/pdmx:train" "$crops/beams:train" "$crops/round:train" "$crops/marks:train" \
  "$crops/musescore:train" "$crops/unmarked:train" "$crops/smashcima:train" "$data/musicorpus:train" \
  "$crops/pdmx_broken_beams:train" "$crops/beams_broken_beams:train" "$crops/pdmx_long_accents:train" \
  "$crops/beams_long_accents:train" "$crops/pdmx_v_accents_dotted_rows:train" \
  "$crops/pdmx_shared_beams_full:train" "$crops/beams_shared_beams_full:train" \
  "$crops/round_shared_beams_full:train" "$crops/marks_shared_beams_full:train" "$crops/pdmx_shared_heads:train" \
  "$crops/pdmx_beamed_graces:train" "$crops/beams_beamed_graces:train" "$olimpic/olimpic-1.0-scanned:dev")
(cd "$ROOT/train" && "$PY" find_staff_positions.py "$outer_dev/staff_positions" "$outer_dev/synthetic:dev" \
  "$outer_dev/scanned:dev")
