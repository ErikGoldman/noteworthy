# Evaluation protocol

Written before the final evaluation. Changing anything here after that run is a new
experiment, to be reported as one alongside the original result.

## The claim under test

Zero-shot transcription of real scans of engraved piano music, by OMR-NED, against systems
with public weights. Orchestral, quartet and handwritten music are outside it.

Zero-shot means that nothing of a benchmark is trained on: none of its pages, and none of its
pieces or editions (checked by melodic overlap, see Overlap). Training data is otherwise chosen
for what helps, real scans included. *Amended 2026-11-10, before any test run; it read "All
synthetic. No labelled real scans." until then.*

## The system

- Sequence model: `runs/seq513/last.pt` (192,000 steps, `scripts/train_seq.sh`, frozen
  2026-11-08), the final step of its fixed schedule, with no checkpoint selection: `best.pt` is
  chosen on real scans (OLiMPiC scanned dev), so it is not used. Here they differ: best.pt is
  step 160,000. seq512 (`runs/seq512/last.pt`) was the candidate before it.
- Dev reader, the default for experiments from 2026-12-08 (the user's decision):
  `runs/l_system_mix1207_100k/average_100000.pt`, trained by `scripts/train_seq.sh` as committed
  with it (EXPERIMENTS.md 2026-12-07 19:30 and 2026-12-08 10:15). It reads with the learned
  ownership crop (`runs/crop_model_own/best.pt`) and with counting plus the reader's choice
  (`train/seq/hidden_counting.py`, on by default in `eval/seq_pages.py`, `--no-counting` turns it
  off). Greedy, against the previous default: Polish −0.008, Spec 5 −0.333, pooled −0.171
  [−0.392, +0.048]; adopted although the interval crosses zero.
  - Previous default (2026-12-04 to 12-07), now a comparison only:
    `runs/l_system_mix1202_100k/average_100000.pt`, trained by `scripts/staff_experiment.sh`
    with the extra sets. It replaced dpo_control (crop E, greedy: −0.157 [−0.414, +0.091]).
- Dev sets: Polish dev (the dev half, two-staff pages, Print gold) and, from 2026-11-22, Spec 5
  (90 pages of other public-domain piano editions, gold in `eval/spec5_dev_gold/`, reviewed
  from the images, about 0.8% wrong in an audit, with `eval/spec5_print_fixes.jsonl` for what
  the print draws and kern cannot say; Spec 5 gold edits go to `eval/spec5_dev_gold/`, the
  tracked copy, not to the untracked `runs/spec5/gold*` it was copied from on 2026-12-04). Decisions use both: each set is reported, with a pooled
  figure (the two sets' page means averaged, since Spec 5's pages carry about twice the errors),
  and a change is adopted only when the pooled paired interval excludes zero and neither set gets
  clearly worse. *Amended 2026-11-23, before any test run; Polish dev alone until then. Why: per
  page the two sets are equally noisy, but Spec 5 separates real gains better and the seeds'
  order flips between them.* Spec 5 is a dev set, not an untouched check; the sealed sets stay
  sealed.
- Experiment runs (an A/B of data or model, not the published model) may stop early on the dev
  sets, to leave more time for iterating: once a run is reasonably trained, its averaged weights
  are scored on the dev pages at each 10,000-step snapshot, and the run stops when the pooled
  score has flattened (no gain beyond page noise over a few snapshots). Runs being compared are
  compared at the same step. The published model is never stopped, chosen or tuned on the dev
  sets; it trains its fixed schedule, and the sealed half is scored once, for the claim.
- Training data: OLiMPiC synthetic, GrandStaff, PDMX crops without held-out scores or
  `license_conflict` scores (all synthetic for seq513-515). From seq516 on, also handwritten crops
  drawn by Smashcima and 53 real piano grand staves from MusiCorpus 1.0's OmniOMR training split
  (39 handwritten, 14 engraved; Moravian Library), none from a benchmark. Reports list each
  system's training data.
- Pipeline: `eval/seq_pages.py` at the commit that adds this file's frozen tag, reading each
  system at `CROP_HEIGHT_RATIOS`, cutting between systems at the middle of their gap, restoring
  tuplets and overbeamed groups (`train/seq/lmx_tuplets.py`, in `eval/` until 2026-11-10), and finishing the page's MusicXML (`eval/page_musicxml.py`:
  slurs paired per staff, grace slashes and tuplet brackets stated, ties mended, a slur between events of the same pitches written as a tie, a clef change at a barline put before it).
- Layout: the v5 U-Net in `cpp/`, used only to find systems.

## What was developed on real scans (disclosed)

No model weights were fitted to real scans, but these choices were made looking at OLiMPiC's
scanned dev split and Mutopia dev: `CROP_HEIGHT_RATIOS`, the rules in `lmx_tuplets.py`,
`rewind_to_measure_start`, and the decision to read twice. On the 56 Polish dev pages (and,
from 2026-11-22, Spec 5's 90): the crop cut at the gap's middle, `extra_beams_dropped` (removed 2026-11-30), and every
rule in `eval/page_musicxml.py`, the referee choosing among several readings (2026-11-22) and its
order of readings. The U-Net model was trained with
PDMX scores flagged `license_conflict`, and on handwritten pages (MUSCIMA++).

Earlier looks at held-out data: Polish was run once with run C (OMR-NED 37.24). The final
Polish run is therefore a second look, and is reported as such. Night Album has been scored
for v5 and Transcoda.

## Benchmarks

Each runs once, on the frozen system. Numbers only; errors are not read.

| benchmark | pages | gold | notes |
|---|---|---|---|
| Polish (`btrkeks/polish-scores`) | 112 | corrected `**kern` | also as published and to the print standard (see Polish split) |
| OLiMPiC scanned test | 100 songs | LMX and MusicXML | crops and pages; Zeus is the baseline |
| Mutopia test | 7 pieces | MIDI | note F1, not OMR-NED |
| SMB pianoform, unseen pieces only | `eval/smb_pages.txt` | `**kern` | only pieces no training source holds (`eval/smb_benchmark.py`); the rest is not scored (decided 2026-11-19, user) |

The synthetic Verovio benchmark is not used for any claim: its sources overlap our training.

## Polish split

Copisteria leads run C on all 112 pages by 10.51, and the cause cannot be found without reading
errors, so Polish is divided by `eval/polish_split.py` into `eval/polish_split.txt`: 56 dev, 56
test, from the gold alone, before any error was read, committed first. Pages sharing melodic
fragments stay on one side; the dataset names no pieces, so this may miss some.

- Dev: errors may be read and fixes tested. It never enters training: the dataset's card says
  evaluation only, and no Polish page or anything derived from one is trained on.
- Test: numbers only, and any Polish claim is made on these 56 pages, for every system.
- Gold changes: `eval/polish_overrides.jsonl`, applied by `eval/gold_overrides.py`, may cover both
  halves, because a wrong page misstates every system's score. Each is decided from the printed
  page, without any system's read, and is kept whichever system it helps. On test pages gold is
  compared with the image only: no system's output or errors are read, and nothing seen there
  feeds a heuristic, a rule or training. Reports say that test gold was reviewed.
- Three scores, always for every system, all OMR-NED, differing only in the gold:
  - As published: the authors' setup, to reproduce their figures.
  - Corrected, the headline: terminators, beam groups left open or closed twice (a stray end goes,
    or the group before it runs on to it; added 2026-11-08, before any test run), and errors under any convention, such as silent staff
    swaps. Gold's conventions stay: notes filed by hand, ottavas folded into pitch.
  - Print standard: Corrected, with notes on the staff they are drawn on and the print's ottavas
    as `*8va` lines, which the scorer's parser (converter21) reads for gold and kern predictions
    alike. The rule: a note belongs to the staff it is drawn on. Rests gold pads with that the
    print does not draw are hidden, one slur per chord as drawn, printed slurs gold leaves open
    are added, and accidentals the print restates are shown.
- Print standard gold also holds what the print draws and kern cannot write: beams across the
  staves, and signs the print leaves off where the parser would draw them.
  `eval/polish_print_fixes.jsonl`, set on the parsed gold by `omr_ned.py --gold-print-fixes`
  (a listed note not found fails the page). Added 2026-11-17, before any test run; so far dev
  pages only.
- Print standard gold records staccatos, accents and wedges from the print. Where a mark is
  clearly there but a reviewer cannot tell a dot from a wedge, the note is flagged, and
  `omr_ned.py --ambiguous-marks` accepts either; a missing mark is still charged. Each flag is an
  entry in `eval/polish_overrides.jsonl` with its reason.
- Corrected and Print standard both take each page's better score of signed and sounding
  ottavas (`omr_ned.py --either-ottava`): Corrected gold folds every ottava and Print signs the
  print's, so a system is scored in whichever form the gold uses. A missed sign with
  the printed pitches costs 2 however long the passage, though it sounds an octave off: reports
  say so. These rules were fixed after dev results and before any test run; the Corrected half
  of the ottava rule was added on 2026-11-07, also before any test run.
- Corrected takes a tuplet's number and bracket as either shown or hidden, and C or cut time
  as either the symbol or its numbers (`omr_ned.py --either-display`): its gold does not record
  the first, and the user asked for the second, so a system is not charged for how it spells
  them. The ratio and the meter are still charged. Print standard charges both (its gold marks
  unprinted tuplet numbers from the next model on). Added 2026-11-08, before any test run.
- A number over all 112 pages is reported only with the note that half were developed against.
- The card also says Transcoda used no Polish for selection. Ours does, for its fixes, and
  every report says so.

## Metric

OMR-NED from the authors' `src/evaluation/omr_ned.py` at Transcoda commit d4e2e68, unchanged,
with musicdiff 5.0.2, music21 9.9.1 and converter21 3.5.0. A page that fails to parse, compare
or finish in 900 s, or that has no prediction, scores 100. Scores are means over pages.
MusicXML predictions are compared directly with the `**kern` gold (floor 0.54 on Polish).

Beside each OMR-NED, the same metric with bars aligned over the whole page
(`omr_ned.py --whole-page-alignment`), for every system. musicdiff first pins the longest run of
identical bars and aligns by cost only between those pins; on pages of repeated bars it pins
the wrong copies, so a correct change can raise the score (Polish dev 017: 14.2 to 33.0 for
correct slurs). The whole-page number is the minimum under the same costs, never above the
authors'. Added 2026-11-07, before any test run.

**The whole-page number is the headline (decided with the user, 2026-11-18).** The pinning is a
fault in the metric as published, not a choice of ours: it can charge a correct reading more than
a wrong one. Every system, Transcoda included, is scored with the same alignment from its own
predictions, so the comparison is like for like. The authors' number is reported beside it, for
comparison with their paper, with the reason the two differ.

Comparisons are paired, with a 95% range from 5,000 resamples of pages (of songs or pieces
where those are the unit). A difference counts only if its range excludes zero. Every page
stays in the mean, including pages with more staves than the system reads.

## Baselines

Each runs with its authors' recommended settings, through the same scorer, and is reported
whether or not it helps our case: Transcoda 59M at beam 3, and every other public system we
can run. A published number is quoted only as published, never as a comparison on corrected
gold. Models fine-tuned on a benchmark are not zero-shot baselines.

## Overlap

Before scoring, each benchmark is checked for copies of training pieces with
`select_mutopia.melody_grams`: the share of a page's or song's fragments found in one training
piece, 0.10 as the threshold, on the known copy in OLiMPiC dev (share 0.81) as positive control.
Results are given with and without flagged pages. Rechecked 2026-11-19 against every training
unit as trained on, fragments pooled per file (GrandStaff's crops and OLiMPiC's systems number
their bars from 0): Polish 7 pages flagged (097, 023, 010, 091, 049, 067 dev; 007 test), largest
0.202; OLiMPiC test 4 songs, largest 0.195; GrandStaff alone reaches none (largest 0.105, page 091,
flagged by PDMX already). The shares: `eval/benchmark_overlap.tsv`.
Each new training source is checked the same way before it is trained on
(`eval/benchmark_overlap.py`). MusiCorpus' 53 training grand staves (from seq516), 2026-11-10:
none of Polish's 112 pages (largest share 0.061), OLiMPiC scanned's 200 dev and test songs
(0.077) or Mutopia's 17 pieces (0.001) reaches 0.10. Smashcima crops are drawn from the PDMX
scores already checked.

## Reporting

All rows are published, including those we lose. Predictions and per-page scores go with them.
