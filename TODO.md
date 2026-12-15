# To do

Status as of 2026-11-27. The dated "next" lists of 2026-11-16 to 2026-11-26 (the reader's experiments, Priority 1 on counting
beats, the segmenter pipeline's item list) were cleared on 2026-11-27 (the user); they are in git history (commit cd4beb5 and
before). Results and evidence: `EXPERIMENTS.md` (the reader), `SEGMENTER.md` (the detector pipeline), `MULTI_VOICE.md`, `MARKS.md`.
The standing rules, decisions and held items below are unchanged.

## Next training run (the user, 2026-12-14 22:10 ET)

- Recipe approved: the current mix with the 24 `_arcs2` sets (build_seq_data.sh, from 0080f2a's builders) in place of `_arcs`, UnevenBeamInk kept (0.25), and the shared_beams `<stem>`-in-`across` label fix folded into the rebuild.
- Turn-taking forms ADDED (the user, 2026-12-15 ~12:10 ET, after the pilot passed; MULTI_VOICE.md 2026-12-15): the four sets pdmx_turn_across_flagged, pdmx_turn_beat_straddling, pdmx_turn_lone_triplet and pdmx_turn_graces_down, built by build_seq_data.sh, at the pilot's dose. The pilot drew them from size-matched subsets at repeats 10/5/5/2 (scratch/2026-12-14_pilot_turns_gaps/sets.sh and data/fit/); set the full-size weights to give the same share when train_seq.sh moves to the _arcs2 recipe. Not with the staff-gap set: in the pilot both gap doses lost ~110 Op.38 turn-taking notes.
- FINAL RUN (the user, 2026-12-15 ~12:30 ET: "put everything useful into the next recipe and do one last run and then we'll write it up and publish"): the recipe above plus the bookmark with long systems (e972b28, 827278b; decided 2026-12-12). Not in it: shown-tuplets sets, graces against the voice, print naturals (all parked as too small, 2026-12-15), the staff-gap set. Waits for the knock-on Solution Review's result. Trains on a rented Vast RTX 5090 (approved). Then the write-up and publication.
- Staff-gap silences (pdmx_staff_gap_rests_arcs2, https://claude.ai/artifact/6C3ekCuZX9EnjAfc8HRKTy): NOT added. The 2026-12-15 pilot failed (4% short of its primary; 8% broke two guardrails).

## Open questions (the user, 2026-11-27)

The pipeline (seg9, grouper12) is at OMR-NED 6.54 on all OLiMPiC dev renders, the reader 4.23; one-voice systems 4.80 against 3.22
(SEGMENTER.md, "Where it stands"; the cost breakdown of 15:50 there).

1. **Can we move to a finer onset grid?** In flight: grouper13, grouper12's recipe on a grid of 72 a quarter (`assembly/grouper13.sh`;
   the grid is now read from a model's onset head, so either grouper runs). It decides whether nine-tuplets (song 4985973) count out.
2. **If the finer grid is a problem, is there another way to work with times finer than the grid?** (onsets the grouper cannot name
   are left out of its loss today; the counting needs every onset on the grid.)
3. **What is going wrong with beams?** 3,124 cost units against the reader's 330 on all of dev; 884 against 8 on one-voice systems.
   Answered in part (SEGMENTER.md, 16:30): of true beam groups read wrong, 39% because the `beamed` attribute stopped the bridge
   looking (fixed, dev run pending), 22% a group split across blobs of the beam mask, 17% split across voices.
4. **What is going wrong with arcs?** Slurs 2,666 against 1,220, ties 1,400 against 394. Answered in part (SEGMENTER.md, 18:40): of
   7,630 true arcs, 1,079 have their ends on different pieces of the arc mask (cut at barlines and stems, or a tip fragment), 639
   have the right notes and the wrong kind (258 ties across another voice's chord: fixed after assembly, 6.34 -> 6.29), 450 are
   attached or paired wrong. Pieces joined through ink: 6.29 -> 6.19. Left: 558 still split, 357 chord slurs read as ties, 450 attached or paired wrong.
5. **Can arpeggios, directions, dynamics and hairpins be read in the detector layer?** Together about 10,900 cost units (directions
   5,014, dynamics 1,709, hairpins 1,059, arpeggio marks and other expressions 1,154): neither system writes the middle three.

## Voices: to revisit (decided 2026-11-17, not now)

The Polish gold groups voices by musical line, our readings (and most training labels) by stem and
layout; every training source splits chordable notes across voices (16-20%), and the gold writes a
shared note in both voices 2-6 times as often (EXPERIMENTS.md, "How OMR-NED charges errors"). For
now four Polish measures are reported (`print`, `print_voicing`, and each with `--either-voices`),
and runs are judged as before. Later: decide the convention (print or line) and whether voices the
print leaves open are taught (labels made consistent first) or left uncharged; an unpenalised
statistic of agreement on open splits; stems against the image for the 10 most open pages.

## How every run is judged

- **Two sets, one metric.** Polish dev and, once step 1f has it, OLiMPiC's scanned pages, both by
  OMR-NED; a change counts when both move the same way. OLiMPiC's SER is a training check only
  ((m) and T6 were better on it and worse on Polish).
- **Against the seeds' spread** (step 2), paired by page with the baseline's seeds averaged per
  page, as for the staff baselines. A single-seed gap decides nothing under about 0.6 on Polish
  and 0.5 on OLiMPiC's pages at 100k, more at 60k-80k (measured 2026-11-17, EXPERIMENTS.md,
  "Step 2"); three seeds a side bring a mean's noise to 0.24 and 0.20.
- **With pages 003 and 096 shown apart,** and 071 for any staff-model run: between them they
  move by 400 to 1,100 from run to run and have decided three comparisons (docs/EVAL_SETS.md,
  "Why").
- **At 60k, 80k and 100k,** not the end alone: a lead that shrinks with training is a head start
  (the staff model's; perhaps (p)'s).
- **One change a run,** and by cause as well as in total, with one accounting named: tuplets by
  the wider count (`tuplet_kinds.py`), voices by `voice_metrics.py`, the rest by `note_causes.py`.
- **By page and by song** before a gain is believed: one song or page often holds it.
- **Augmentation fixed 2026-11-19** (`_smooth_field` and `seq.data.binarize`, EXPERIMENTS.md "The augmentation's lighting
  field"): every run from here on trains on different draws than (l)'s seeds. The next run that
  changes something carries it and says so; nothing is rerun for it alone.
- The gold's commit and the alignment stated with every number; a new training path's tests run
  on the pods' torch first. Polish from 2026-11-17 on: gold tag `gold_2026-11-17e` (`f` from 3b and 3d on, with 030) (overrides
  plus `polish_print_fixes.jsonl`), the baselines' seeds rescored on it (EXPERIMENTS.md, "Print fixes").

## Pods: lessons of the first night (2026-11-14)

- **Vast credit ran out 2026-11-18 about 8:48 AM ET** (balance −$0.05): Vast stops every instance,
  which `pod_watch.sh` reports as "gone", not as credit. Two runs died at once (3b's rerun at 95k,
  its 90k weights home; the seed-1 repeat at 12k), and new rentals fail with "Your account lacks
  credit". Check `vastai show user` (credit) before a night of runs, and when several pods go at once.
  Nothing is left on the account. To finish: 3b resumes from R2 (`NW_RESUME=1`, same name), and the
  seed-1 repeat starts again from scratch.

- **A pod now removes itself when its run ends** (`runs/overnight_2026-11-14/pod_side.sh`): exit
  status into the run, pushed to R2 (three tries), the push pulled back and checked, then
  `runpodctl remove pod`. The first night it waited for the session to delete it, and the session
  ran on the PC, which restarted at about 06:05 UTC: eleven finished pods idled until the account's
  balance ran out (about 09:00), $40.14 spent against about $15 needed, and T7 stopped at step
  75,800. If no push gets through, the pod stays up until its deadline so the run can be fetched.
- `pod_watch.sh` reads a run's end from R2 (it no longer needs the pod); `pod_run.sh` launches with
  `setsid` and a timeout (the SSH launch hung on the background run's open descriptors).
- Two Community hosts were bad (an SSH key not installed; a GPU PyTorch could not use): the
  environment check catches the second before any data is pulled.
- **Vast.ai (set up 2026-11-16):** `vast_launch.sh OFFER NAME [options]` rents (`vast_up.sh`),
  runs (`pod_run.sh`) and destroys the instance from the PC when the watcher returns. A Vast
  instance cannot remove itself: the key Vast injects is refused (401) for stop and destroy, the
  account key must not go to a stranger's host, and the account key may not mint a per-instance
  key. So, unlike Runpod, a PC down mid-batch leaves finished instances billing until it is back.
  Image `runpod/pytorch:1.0.2-cu1281-torch280-ubuntu2404` (the pods' own: plain PyTorch images
  have Python 3.11, the pins need 3.12). Same speed as Runpod (43 samples/s). The CLI exits 0 on
  refused calls; check the instance list. Bandwidth is billed apart ($0-0.05/GB by host, about
  40 GB a run); reliable 5090s were $0.45 in the morning and $0.65-0.76 by evening, when Runpod
  Community had none.

- **A fixed deadline cannot tell slow from hung** (2026-11-16): `pod_run.sh`'s deadline assumes
  4 steps a second; a Vast host at 3 (Thailand) passed it at step 95,000 of 100,000, and
  `pod_watch.sh` gave the run up and `vast_launch.sh` destroyed the instance. Resumed from R2 on
  another host (`NW_RESUME=1`, `NW_POD_DEADLINE=14400`). To do: call a run hung when its train.log
  has not moved for 30 minutes, not when a clock built from an assumed speed runs out; keep a
  deadline only as a far backstop. **Done 2026-11-17:** `pod_watch.sh` calls a run hung after 30
  minutes with nothing written (by the pod's clock), and the deadline is twice the expected training.
- **Pods run torch 2.8, the local GPU 2.11** (2026-11-15): a training change that passes locally
  can still break on a pod. `--own-readings` did (autocast's cast cache under no_grad). Run a new
  training path's tests on a pod's torch before a long run, or pin the local torch to the pods'.

## The outer-notes dev set (built 2026-11-13)

`data/olimpic_written_dev/{synthetic,scanned}`: OLiMPiC's 1,422 dev systems (of 1,438; systems
opening inside a sign left out), synthetic and scanned, relabelled with pitches as printed and
ottava tokens (`train/build_olimpic_written.py ROOT OUT dev`), staff positions found by
`train/find_staff_positions.py` (all 2,844 split). Read with
`eval/outer_notes.py CHECKPOINT --out READINGS.jsonl` (GPU, about 10 min; `--report` reprints
from saved readings). Built by `scripts/build_seq_data.sh` with the rest (always under
`$NW_DATA`, where `outer_notes.py` looks).

## Leakage to watch

- Benchmark music in new data (3-staff PDMX renders go through the held-out and overlap filters).
- Tuning on Polish dev (stopping, architecture, label form): its numbers grow optimistic; the
  sealed half decides.
- The staff count taken from the label: inference takes it from the layout, so staff positions
  for training must come from the renderer or the segmenter.
- Copies across splits (GrandStaff transpositions and distorted copies, OLiMPiC songs in PDMX);
  the segmenter's own training pages, to be checked before its staff positions are used.
- **Held-out PDMX has copies in other training sets (found 2026-11-16, to fix).**
  `list_scores.drop_copies_of_held_out` drops a held-out score's copies only among the render
  list's own scores (PDMX and ASAP), matched by `omr.pieces` metadata; GrandStaff, OLiMPiC,
  MusiCorpus (and the Lieder) are never compared. A melodic check (`melody_grams`, 0.10) found
  training copies of held-out scores: Mozart K279 in GrandStaff (0.20), Chopin's Sonata 2 in ASAP
  (0.37), the Moonlight sonata and Für Elise as PDMX copies under other titles (0.56, 0.26;
  sizing subagent, `scratchpad/spec5_sources/`, not yet re-run here). Anything that takes held-out
  PDMX as unseen is affected: `synthetic_benchmark.py`'s dev and test, spec 4's printed-tuplet
  set. To do: a filter that compares every held-out score with every training set by melody, both
  ways, at 0.10; the held-out scores with a copy leave the held-out list (they are not moved into
  training: their copies are already there). Then the count of what remains, and whether any past
  synthetic-benchmark number moves when they are left out.

## Held for the user

- Sealed test run. Numbers only, and only after gold and the model are frozen.
- SMB: **access granted 2026-11-19**; only its 30 unseen-piece pages are scored (`eval/smb_pages.txt`,
  EXPERIMENTS.md "SMB"), with the sealed test run.
- **Gold spot check: done 2026-11-19 (user), 19 of 20 right**; 071's grace-note override removed
  (EXPERIMENTS.md, "The user's spot check"; gold tag `gold_2026-11-19`).
- Beams across staves: **decided 2026-11-17 (user): a scorer flag**, done (`omr_ned.py
  --gold-print-fixes`, `eval/polish_print_fixes.jsonl`, also signs the print leaves off). Left:
  030 done (`move_down` from a two-voice upper staff, 2026-11-17). 056 bar 17 wants a fresh
  transcription (bass notes in an upper-staff voice, notes doubled across voices); 076 bar 18 (one
  notehead with two stems, in two voices).
  Sealed test pages not yet reviewed for these.
- C++ port: off plan until there is a good model.
- Spec 5's source and reviewer: decided 2026-11-18 (above, step 2b).
- **Parked 2026-12-11 (user): a Problem Review of notes missed in two-voice staff-bars.** They are missed about 4 times
  as often as in one-voice bars (adjusted odds 4.3 [2.3, 10.6]; real misses 0.155 pooled), and enough training labels
  have two voices, so data scarcity is not the reason (Problem Review "notes the reader misses or adds",
  https://claude.ai/artifact/XSsH8bqz9ZeoEXUraiRo39). Not started because the three reviews running on 2026-12-11
  (the lower staff, the other staff misleading the reader, the unexplained remainder) probably explain part of it.
  When they report, measure the two-voice effect left after them, then decide whether it needs its own review.

## Decided 2026-12-08 (user): the meter carried across pages

- When a piece's pages are read together, the bar length in force at the end of one page carries into the next, as it
  already carries from system to system; a page that prints no time signature no longer guesses its bar. Build it with
  whole-piece reading (the Night Album test is a whole PDF). Dev pages are scored alone, so dev cannot measure it
  without also reading each page's predecessor. Evidence: Solution Review "hidden tuplets counting leaves out"
  (https://claude.ai/artifact/YVJVssVBYhJp5dU5c3AUN5), section 3; with gold's meter standing in, pooled -0.012
  [-0.033, +0.001] on 12 of 78 unsigned pages. No per-piece meter given by hand.
- **Status 2026-12-10:** already true of whole-piece reading. `seq_pages.py ... score` reads every page's systems in one
  pass (page_readings, then ruled_systems), so the bar in force carries from system to system across page breaks with
  no page-level code. Measured on dev by carrying each Spec 5 page's bar from its previous dev page (33 pages; Polish has
  no page order): Spec 5 -0.059 [-0.123, -0.010], pooled -0.029 [-0.064, -0.005], 4 pages better, none worse
  (EXPERIMENTS.md 2026-12-10 13:45). Nothing left to build.

## Rules that are easy to forget

- Gold must be checked through converter21 (`eval/check_gold.py`), never music21's own kern reader.
- Sealed pages: gold and images only. No system output, no errors, nothing into heuristics or
  training. Corrections to gold are allowed.
- Scoring is plain OMR-NED throughout; only the gold differs between standards.
- Single-page locked scores can swing widely on correct changes (042): check unlocked too.
- **Disk: prune checkpoints once a run's scores are in** (decided 2026-11-19, user, after the disk
  filled): `scripts/prune_runs.py checkpoints runs/NAME --apply` keeps best.pt, the 60k/80k/100k
  averages and the last one, and removes only what R2 holds; `retire` pushes a run no longer used
  and removes it here. WSL's `ext4.vhdx` lives on C: and does not shrink by itself: after a big
  prune, tell the user to compact it (`wsl --shutdown`, then `Optimize-VHD`). Readers write only the
  pages scoring needs (`noteworthy --pages`); `--debug` (about 50 images a page) is for looking.

## Decided 2026-11-18 (user)

- **Whole-page alignment is the headline OMR-NED**, every system scored with it from its own
  predictions (Transcoda too); the authors' number reported beside it (docs/EVALUATION_PROTOCOL.md).
- **3c (i)'s relabel kept**; **3d's GrandStaff leave-out against the release's labels**.
- **Vast credit added**: training may run remotely again.
- `.venv-ly` and `requirements-ly.txt` deleted (python-ly was unused).

## Decided 2026-11-16 (user)

- **Cross-staff notes go on the staff they are printed on**, in gold as in readings (the print
  decides). Polish dev's whole-bar cost is 47% this (1g, page 110 most); gold corrected through
  `polish_overrides.jsonl` after checking how kern and converter21 carry a note printed on the other
  staff.
- **Spec 4's hidden-tuplet class: skipped for now, to revisit** (held-out PDMX has 4 scores that
  hide numbers). Its printed class stands.
- **Step 3a's defaults** (one `at:` token per position; small form first) agreed. A position behind
  its voice: no gap for scoring, and always reported (logged and counted), never dropped silently.
- **Spec 5's gold: Claude reviews every page against the image** and sends the user a few pages to
  spot-check the review's accuracy.

## Decided 2026-11-08 (user)

- Next run: `time:common` / `time:cut` tokens. Scoring the non-Print standards (As published,
  Corrected) must accept either the symbol or the numbers (like `--either-ottava`).
- Report the authors' OMR-NED and our whole-page alignment side by side; we steer by whole-page.
- Frozen candidate: after seq513's Polish comparison. Commit after that and the open decisions.
- Transcoda email: hold until results are in.
- Hidden tuplet numbers: before scoring seq513, make the non-Print scoring accept either a shown or a
  hidden number (E). Next run adds a `tuplet:hidden` token (B), and the Print gold marks tuplets whose number isn't
  printed (D).
- For publication: B can cost us on the authors' strict OMR-NED wherever their gold shows a tuplet
  number the page doesn't print, since we output it hidden. Say so next to that number. Our reasoning:
  the target is what's printed, and MusicXML can record the hidden number
  (`<tuplet show-number="none">`), so a hidden 3 is the faithful transcription and the rhythm is
  unchanged. Quantify how much of the gap comes from this when seq514 is scored.

- Rhythm-only beam search (2026-11-22, the user): branch only at duration, dot and tuplet-ratio tokens, greedy
  elsewhere, so the four slots compete on timing; with the beat clock, or a hard "bar must add up" rule. After the
  full-beam clock results (runs/beat_clock_2026-11-22/report.txt).
- Marks spec (doc "Slurs, ties and marks"): scorer rule for beams across spines (user's call); Spec 5 Op. 53 p017 beam
  marks (gold edit, approval); Polish grace-note slurs; by-eye samples of skipped ties, staccatos, Polish beams.

- Overnight 2026-11-23 (runs/overnight_2026-11-14/overnight_2026-11-23.sh): engraver seed 1 evaluated (Polish, Spec 5
  with print fixes, OLiMPiC quick evals); beam evals rerun with the fixed beam search (beat_clock_2026-11-22/beam_fixed).
  Then: does the clock help under the fixed beam (clock against control, both beam 4)? Does beam 4 beat greedy on
  hidden tuplets at all?

- Referee into the release pipeline, staged (the user, 2026-11-23: option 2).
  1. Release model up to the best single reader: train.sh's sequence model trained as (l) (staff positions v2,
     --staff-samples-only, height 512), with engraver hiding in its data (scripts/build_seq_data.sh), then the DPO
     fine-tune (runs/hidden_debug_2026-11-20/dpo_ft.py into train/ and scripts/). Reproducible from a fresh clone;
     docs/EVALUATION_PROTOCOL.md "The system" updated to the new frozen model. Needs a training run (days; Vast).
  2. The referee as an optional mode: count_vote's refereed/decisions and referee_pages into eval/ with tests;
     recognize.sh and benchmark_pages.sh take extra checkpoints (--referee CKPT ...), keep_filled + count_fill.
  3. Decide later whether the release trains the five readers (seeds and dpo_control) the referee was measured with.

## Last: the email to the Transcoda authors (decided 2026-11-18, user: after everything else)

- Draft at https://claude.ai/artifact/NDK3s41464hRbJP1ybf7Bp. Add the bar-pinning finding (017,
  042), dot-or-wedge, and the sealed results of the review as needed.
