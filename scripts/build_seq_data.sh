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
# "_arcs2": a set built again after labels came to mark only the slurs and ties the crop draws (seq.drawn_arcs,
# MARKS.md 2026-12-12 16:00) and slurs over a system break came to be drawn as their half arcs however far their other
# end lies (seq.break_slurs, 2026-12-13). The builders now draw and label every copy so; the plain name stays for
# train_seq.sh until its mix moves to the _arcs2 sets. (The _arcs sets of 2026-12-13 had the label rule only.)
build_crops_and_arcs() {
  build_crops "$@"
  local name=$1; shift
  build_crops "${name}_arcs2" "$@"
}
make_score_list
build_crops pdmx
build_crops beams --systems-per-score 2 --thick-beams
build_crops round --systems-per-score 2 --thick-beams --round-heads
build_crops marks --systems-per-score 2 --thick-beams --marks
# The four sets again with a cross-staff voice's rests drawn on the staff of the notes beside them, as prints draw them,
# in 2 of 3 systems holding one, where Verovio puts the glyph there (seq.cross_staff_rests; rests option 2.1,
# MULTI_VOICE.md 2026-12-07). Every other system is drawn exactly as in the sets above, which build_onestaff_data.sh
# reads; train_seq.sh trains these.
build_crops pdmx_xs_rests --cross-staff-rests
build_crops_and_arcs beams_xs_rests --systems-per-score 2 --thick-beams --cross-staff-rests
build_crops_and_arcs round_xs_rests --systems-per-score 2 --thick-beams --round-heads --cross-staff-rests
build_crops_and_arcs marks_xs_rests --systems-per-score 2 --thick-beams --marks --cross-staff-rests
# pdmx_xs_rests again with each label head's x across its crop beside it (<sample>.x.json, seq.note_x), the crops the
# same to the byte: train_seq.py --bookmark teaches the reader its place on the crops that have them. "_arcs2" as
# above; pdmx_xs_rests_x is the set with x before it, pdmx_xs_rests_arcs the one with the label rule only.
build_crops pdmx_xs_rests_arcs2 --cross-staff-rests --note-x
# Long systems, 7-12 bars, one a score, none shorter or wider than a 512-row model reads unsqueezed (a reader trained on
# 2-6 bars loses bars on them: Solution Review "skipped and repeated bars", EXPERIMENTS.md 2026-12-11 and 12-12), with x.
# "_arcs2" as above. The sets before it: pdmx_long_systems kept a score's short last system (3,899 of 13,324 under 7
# bars), pdmx_long_systems_v2 the marks of undrawn arcs, pdmx_long_systems_arcs no break half arcs past the bar beside.
build_crops pdmx_long_systems_arcs2 --systems-per-score 1 --bars-per-system 7-12 --fewest-bars 7 --widest 8 --cross-staff-rests \
  --note-x
# Prints often number the first tuplets of a run and no more: systems with tuplets, numbers hidden.
build_crops_and_arcs unmarked --systems-per-score 2 --unmarked-tuplets
# Figures the prints have and the sources almost never do (MARKS.md, 2026-12-02), each set in the styles its pilot
# used, tuplet numbers hidden "often" as there: second beams broken inside groups (seq.broken_beams), accents 2 to 5
# interlines wide (seq.long_accents), stem-up strong accents drawn as a V below with each V note's beamed group
# dotted (seq.v_accents' dotted-rows, option 2.1b, MARKS.md 2026-12-03; up to 10 systems a score, as few scores have
# one). 2.1b replaced plain 2.1 (pdmx_v_accents, l_system_mix1202_100k's set) on the same systems, as its pilot did.
build_crops_and_arcs pdmx_broken_beams --broken-beams --tuplet-hiding often
build_crops_and_arcs beams_broken_beams --systems-per-score 2 --thick-beams --broken-beams --tuplet-hiding often
build_crops_and_arcs pdmx_long_accents --long-accents --tuplet-hiding often
build_crops_and_arcs beams_long_accents --systems-per-score 2 --thick-beams --long-accents --tuplet-hiding often
build_crops_and_arcs pdmx_v_accents_dotted_rows --systems-per-score 10 --v-accents dotted-rows --tuplet-hiding often
# Sixteenth runs shared across the hands or between two voices of a staff (seq.shared_beams; MULTI_VOICE.md, 2026-12-02),
# in Q13's pilot styles. "_full": the pilot's sets, on scores 1-16,000, hold the plain names. "_stems": drawn as "_arcs2"
# is, and with the notes a run moves to the other staff keeping their stems (seq.shared_beams.across, 2026-12-15): the
# sets before it, the plain names and "_arcs2" (this script's history), left those stems to Verovio, which drew 0.5% of
# them against their labels (keeping them, 0.15%: Verovio still settles a group whose stems conflict).
build_crops pdmx_shared_beams_full_stems --shared-beams
build_crops beams_shared_beams_full_stems --systems-per-score 2 --thick-beams --shared-beams
build_crops round_shared_beams_full_stems --systems-per-score 2 --thick-beams --round-heads --shared-beams
build_crops marks_shared_beams_full_stems --systems-per-score 2 --thick-beams --marks --shared-beams
# One printed notehead serving two voices of different lengths, drawn as one open head in both stem layouts
# (seq.shared_heads; option 2.8, MULTI_VOICE.md 2026-12-04 13:45 and 2026-12-05). Its own builder: Q14's pilot drew
# every system that holds such a head, twice, and the set reproduces it. Each of the own builders' sets below is also
# built as <name>_arcs2, as above.
for name in pdmx_shared_heads pdmx_shared_heads_arcs2; do
  (cd "$ROOT/train" && "$PY" build_shared_head_crops.py --scores "$NW_DATA/render_scores.txt" \
    --out "$crops/$name" --workers "$NW_RENDER_WORKERS" 2>&1 | grep -v '^\[Warning\]')
done
# Grace figures inside beamed groups (seq.beamed_graces; grace Q22, MARKS.md 2026-12-05 16:20 and 2026-12-06), in Q22's
# two styles. Its own builder: Q22 drew the graces on its matched control's systems, and the set reproduces it.
build_beamed_graces() {
  local name=$1; shift
  (cd "$ROOT/train" && "$PY" build_beamed_grace_crops.py --scores "$NW_DATA/render_scores.txt" --out "$crops/$name" \
    --workers "$NW_RENDER_WORKERS" "$@" 2>&1 | grep -v '^\[Warning\]')
}
build_beamed_graces pdmx_beamed_graces
build_beamed_graces beams_beamed_graces --systems-per-score 2 --thick-beams
build_beamed_graces pdmx_beamed_graces_arcs2
build_beamed_graces beams_beamed_graces_arcs2 --systems-per-score 2 --thick-beams
# Graces slurred into either voice of a two-voice staff-bar (seq.slurred_graces; option 2.1 of "reader groups against
# the print", MULTI_VOICE.md and MARKS.md 2026-12-07), in the graces Q12 (a) rebuild's two styles. Its own builder: the
# rebuild drew the graces on its matched control's systems, and the set reproduces it.
build_slurred_graces() {
  local name=$1; shift
  (cd "$ROOT/train" && "$PY" build_slurred_grace_crops.py --scores "$NW_DATA/render_scores.txt" --out "$crops/$name" \
    --workers "$NW_RENDER_WORKERS" "$@" 2>&1 | grep -v '^\[Warning\]')
}
build_slurred_graces pdmx_slurred_graces
build_slurred_graces beams_slurred_graces --systems-per-score 2 --thick-beams
build_slurred_graces pdmx_slurred_graces_arcs2
build_slurred_graces beams_slurred_graces_arcs2 --systems-per-score 2 --thick-beams
# Every system whose cross-staff voice has a rest the print draws on the other staff, up to 8 a score, each drawn twice,
# 2 in 3 drawings moved where Verovio puts the glyph there (seq.cross_staff_rests; rests option 2.1's pilot arm, which
# the *_xs_rests sets above reach only a few dozen times), in the pdmx and beams styles: a weight of 1 for both is
# about 0.8% of train_seq.sh's mix (each crop is repeated as a two-voice sample), the user's 0.5-1%.
build_cross_staff_rests() {
  local name=$1; shift
  (cd "$ROOT/train" && "$PY" build_cross_staff_rest_crops.py --scores "$NW_DATA/render_scores.txt" --out "$crops/$name" \
    --workers "$NW_RENDER_WORKERS" "$@" 2>&1 | grep -v '^\[Warning\]')
}
build_cross_staff_rests pdmx_cross_staff_rests
build_cross_staff_rests beams_cross_staff_rests --thick-beams
build_cross_staff_rests pdmx_cross_staff_rests_arcs2
build_cross_staff_rests beams_cross_staff_rests_arcs2 --thick-beams
# Systems with a lower-staff chord's top heads drawn on the upper staff on the chord's one beamed stem, as prints draw
# them (seq.cross_staff_chords; cross-staff Solution Review option A1, approved 2026-12-08: Polish 062 b12's dropped
# treble heads, reproduced on renders in scratch/2026-12-08_a0_render_repro). Up to 2 systems a score, drawn once. v2:
# a chord's high heads move all together (the set before it, pdmx_cross_staff_chords, drew some chords upside down).
for name in pdmx_cross_staff_chords_v2 pdmx_cross_staff_chords_v2_arcs2; do
  (cd "$ROOT/train" && "$PY" build_cross_staff_chord_crops.py --scores "$NW_DATA/render_scores.txt" \
    --out "$crops/$name" --systems-per-score 2 --renders 1 --workers "$NW_RENDER_WORKERS" 2>&1 \
    | grep -v '^\[Warning\]')
done
# Systems with the other voice's rests hidden beside lone notes, so that only stems name the lone notes' voice
# (seq.lone_rests; lone notes option 2.1, MULTI_VOICE.md 2026-12-07). Its own builder: each system is drawn plain and
# hidden from one random state and kept only where the two differ by the hidden rests alone.
for name in pdmx_lone_rests pdmx_lone_rests_arcs2; do
  (cd "$ROOT/train" && "$PY" build_lone_rest_crops.py --scores "$NW_DATA/render_scores.txt" \
    --out "$crops/$name" --workers "$NW_RENDER_WORKERS" 2>&1 | grep -v '^\[Warning\]')
done
# Systems with a voice's rests hidden where its staff is otherwise blank while the other staff plays, the Czerny form the
# reader loses (seq.hidden_staff_rests; silent-voices Solution Review, resumed 2026-12-14), from the same builder.
(cd "$ROOT/train" && "$PY" build_lone_rest_crops.py --form staff_gap --scores "$NW_DATA/render_scores.txt" \
  --out "$crops/pdmx_staff_gap_rests_arcs2" --workers "$NW_RENDER_WORKERS" 2>&1 | grep -v '^\[Warning\]')
# Turn-taking forms the dev prints draw and the sources almost never do, one set a form (seq.turn_forms; turn-forms
# Solution Review, 2026-12-14), pdmx style. across_flagged takes up to 8 systems a score: it finds its form in fewer
# scores than the others, which take the default 4.
build_crops pdmx_turn_across_flagged --turn-form across_flagged --systems-per-score 8
for form in beat_straddling lone_triplet graces_down; do
  build_crops "pdmx_turn_$form" --turn-form "$form"
done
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
  "$crops/pdmx_shared_beams_full_stems:train" "$crops/beams_shared_beams_full_stems:train" \
  "$crops/round_shared_beams_full_stems:train" "$crops/marks_shared_beams_full_stems:train" "$crops/pdmx_shared_heads:train" \
  "$crops/pdmx_beamed_graces:train" "$crops/beams_beamed_graces:train" "$crops/pdmx_xs_rests:train" \
  "$crops/beams_xs_rests:train" "$crops/round_xs_rests:train" "$crops/marks_xs_rests:train" \
  "$crops/pdmx_slurred_graces:train" "$crops/beams_slurred_graces:train" "$crops/pdmx_cross_staff_rests:train" \
  "$crops/beams_cross_staff_rests:train" "$crops/pdmx_cross_staff_chords_v2:train" \
  "$crops/pdmx_lone_rests:train" "$crops/pdmx_xs_rests_arcs2:train" "$crops/pdmx_long_systems_arcs2:train" \
  "$crops/beams_xs_rests_arcs2:train" "$crops/round_xs_rests_arcs2:train" "$crops/marks_xs_rests_arcs2:train" \
  "$crops/unmarked_arcs2:train" "$crops/pdmx_broken_beams_arcs2:train" "$crops/beams_broken_beams_arcs2:train" \
  "$crops/pdmx_long_accents_arcs2:train" "$crops/beams_long_accents_arcs2:train" "$crops/pdmx_v_accents_dotted_rows_arcs2:train" \
  "$crops/pdmx_shared_heads_arcs2:train" "$crops/pdmx_beamed_graces_arcs2:train" \
  "$crops/beams_beamed_graces_arcs2:train" "$crops/pdmx_slurred_graces_arcs2:train" "$crops/beams_slurred_graces_arcs2:train" \
  "$crops/pdmx_cross_staff_rests_arcs2:train" "$crops/beams_cross_staff_rests_arcs2:train" \
  "$crops/pdmx_cross_staff_chords_v2_arcs2:train" "$crops/pdmx_lone_rests_arcs2:train" \
  "$crops/pdmx_staff_gap_rests_arcs2:train" "$crops/pdmx_turn_across_flagged:train" \
  "$crops/pdmx_turn_beat_straddling:train" "$crops/pdmx_turn_lone_triplet:train" "$crops/pdmx_turn_graces_down:train" \
  "$olimpic/olimpic-1.0-scanned:dev")
(cd "$ROOT/train" && "$PY" find_staff_positions.py "$outer_dev/staff_positions" "$outer_dev/synthetic:dev" \
  "$outer_dev/scanned:dev")
