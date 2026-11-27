# To do

Status as of 2026-11-25 (the list just below; the 2026-11-23 list after it); the Priority 1 notes after it are as of 2026-11-22. The reader is Seq2Seq; StaffSeq2Seq was retired on 2026-11-15
(EXPERIMENTS.md, "(l): Seq2Seq matched to T7"), and its own experiment list is in git history
(`TODO_STAFF_MODEL.md` before this commit). Results and evidence are in `EXPERIMENTS.md`. The
list from before the staff model (seq512 to seq516, 2026-11-06 onward) is
`docs/history/TODO_2026-11-06.md`: its standing rules and decisions are below; its other open
items have not been re-checked since.

## Next, from 2026-11-25 (arcs and voices: root causes; details in MARKS.md and MULTI_VOICE.md, logs of 2026-11-25)

The metric is OMR-NED with `--voicing`. Analyses and runs are in `runs/analysis_2026-11-25/`.

### In flight (night of 2026-11-25, local GPU; `runs/analysis_2026-11-25/hidden_gaps/`)

1. **Hidden voice gaps** (`run.sh`, then `overnight.sh`): PDMX systems whose later voices' rests are hidden (2,739 of 11,327 have
   one) against the same systems with every rest printed; long fine-tunes of dpo_control (8,000 steps at 1.5e-4). Read on
   OLiMPiC's Verovio renders and scans: do bars with an unprinted voice gap (32% of OLiMPiC's multi-voice bars, about half right
   today) improve against the control? Then both arms on Polish and Spec 5 (greedy, Voicing, the adoption rule), then a
   second seed of both arms. Done about 03:00. To read in the morning: `voice_bars.py` split by unprinted gap
   (MULTI_VOICE.md 2026-11-25 "which music, and why"), `pair_slurs/compare.py` on the dev costs.
2. **Slur-bias sweep** (`arc_pairs/run_bias.sh`, after 1): greedy with +0, +0.5, +1, +2 on the slur marks' log-probabilities, first 500 paired
   scans: under-confidence or not (count missed and invented slurs).
3. ~~`late_night.sh`~~ done 02:36 (MARKS.md, MULTI_VOICE.md 2026-11-26): l_system_100k (before the hidden-tuplet tuning) on OLiMPiC's Verovio renders and scans: does it invent fewer tuplets
   in all-printed multi-voice bars (MULTI_VOICE.md 2026-11-26)? Then the real-scan ceiling again with seed 1, both arms. Done about 04:30.

### Next, in order

1. ~~Read the hidden-gap results~~: no gain against the control (MULTI_VOICE.md 2026-11-26); dev reads still running, seed 1 dropped.
2. **Multi-voice bars with every rest printed** lose 15 points on OLiMPiC's music against ours (91 to 76) for reasons not named:
   compare OLiMPiC's fully printed bars with our renders' (rhythm, register, chords in a voice, crossing voices).
3. **More labelled real prints.** The real-scan ceiling (MARKS.md, 2026-11-25 night) showed real print teaches what renders
   do not: ties read as slurs -11 points, bars right +3 to +4. The OLiMPiC label check against the print (pending since
   2026-11-23; OLiMPiC dev is no longer an untouched measure) and other labelled scan sources.
4. **Slurs on scans, still open:** grace-note slurs; about half the cost clusters by edition with no slur feature found;
   a slur over a tie is lost on scans and neither more data nor 741 real systems fixed it.
5. **Matched arc simulation** (MARKS.md, plan): only if real print proves to fix slurs at a larger scale.
6. **Spec 5 beam print fixes** (MARKS.md 2026-11-26 "Spec 5's beam cost, page by page"): check the 138300 pp. 008-009 candidates against
   the print and add the right ones to `eval/spec5_print_fixes.jsonl`; then Heller BNE 019-020, Czerny 046, Op. 38 p. 020, Op. 19b p. 011.
   Op. 46 pp. 016-017 need none (the gold is right; the reader does not break secondary beams: a reader problem to note).
8. **dpo_control invents hidden triplets on OLiMPiC-like music** (MULTI_VOICE.md 2026-11-26): 7.7-8.6% of all-printed bars against 0.3-1.6% before
   the tuning; about 6 points of bars. Weigh the hidden-tuplet gain against it; try a reader that keeps the gain without the false triplets (e.g. tuplet
   examples balanced with plain groups that look alike, or the referee rule preferring the plain reading where bar fill allows both).
7. **Accents and tenuti** have a real-print gap (96 to 86% in clean bars); **strong accents** are a training gap (two thirds right even on
   clean renders) (MARKS.md 2026-11-26).

### Assembly by search (the user's direction, 2026-11-26; MULTI_VOICE.md "assembly by search, from perfect symbols")

Test bed in `runs/analysis_2026-11-26/assembly/`: OLiMPiC music drawn by Verovio, the assembler given only drawn symbols. Rules alone: one-voice
100%, multi-voice 70.1%. With the grouping model (`grouping_model.py`: a transformer over the bar's events; pairwise same-moment and same-voice heads,
an onset head; `grouper4.pt`, trained on two Verovio renderings of OLiMPiC's training systems, jittered): one-voice 99.8%, **multi-voice 86-88% (any
voice 97-98%)** over two seeds (`grouper6.pt`, `grouper6_s1.pt`: beam-group features and a voice-rank head), hidden-tuplet bars 53-65% (65-67% with the rule only where the model agrees and timings explained by durations); the reader on the same renders 67.9%. On MuseScore's layout 84% trained on Verovio alone, 90% with MuseScore's layout in training too (`grouper7.pt`). On unseen PDMX music (spec 4's two-voice renders): 80.0% trained on OLiMPiC only, 89.2% with PDMX renders in training. **After the meter fix
(2026-11-26: earlier test-bed numbers used wrong bar lengths) and counted timings, `grouper10.pt`: OLiMPiC multi-voice 89.4% (with a
leak: file order gave voice order away; shuffled 69.9%, any voice 98.3%; see MULTI_VOICE.md), one-voice
hidden-tuplet bars 100%, multi-voice hidden-tuplet 87.5%, PDMX multi-voice 89.1%.** Next: a finer onset grid (now 1/24 beat: triplets and 32nds, not 64ths or quintuplets; 3 one-voice dev/test bars, 2026-11-26; 1/240 covers
all three, a retrain); counting for multi-voice staves; rerun the noise
tests; a probabilistic detector simulated in the test bed (alternatives kept through assembly). Reader side, unmeasured: `seq.meter.bar_of`
gives a system that changes meter partway its later meter as the starting one (441 bars of the PDMX two-voice test). Next: hidden-tuplet ratio
hypotheses where a voice overfills; the bar's rules in training (a loss on overfill); voice order; then a symbol detector on renders, and its noise
against `noise.py`'s table.

### Closed 2026-11-25 (MARKS.md, MULTI_VOICE.md)

- Arc kind by look, not order: the neutral `arc:start` (`train/seq/neutral_arcs.py`, `--neutral-arcs`) made slurs -2.3
  [-3.6, -1.1]; merged tie/slur probabilities at decode changed 30 of 1,413 readings; beam 4 does not recover slurs.
- Arc cases in training (`arc_cases_set/`): only slurs over a barline gain (-3.6 to -4.6 points missed); on the dev sets pooled
  -0.128 [-0.329, +0.077], not adopted. Varied arc shapes hurt slurs (-1.8). Ties under slurs in training: no gain on scans.
- Pairing of a stop with the wrong start: 5% of wrong slurs. Neighbouring systems' ink: no effect.
- Multi-voice is mostly the music (31% of multi-voice bars wrong on clean renders); the scan's extra 6.5 points are pitch and
  timing, not voices.

Uncommitted: `eval/page_musicxml.py` (pair_slurs per system, adopted 2026-11-24), `eval/omr_ned.py` (Voicing default),
`train/seq/neutral_arcs.py` and its option (not adopted; kept for the record), `train/seq/vocabulary.txt` (+`arc:start`),
MARKS.md, MULTI_VOICE.md, EXPERIMENTS.md, this file.

## Next, from 2026-11-23 (by priority)

Where things stand (EXPERIMENTS.md, from "Beam search fixed" on): decoding moved readings where training did not.
Best so far: the referee (keep_filled, count_fill) with dpo_control at beam 4 first and four greedy readers
(engraver, seeds 0, 2, 1) after it: Polish 4.67, Spec 5 6.77, pooled 5.72. One model read twice (beam 4, then beam 4
with the bar checks as second reader): Polish 5.04, Spec 5 7.48. dpo_control at beam 4 alone: 6.51 pooled. What is
left (best recipe): multi-voice bars 34% of Polish's cost and 47% of Spec 5's, two thirds of it in bars with a tuplet
inside a voice; Spec 5's tuplet-only cost is cadenza runs on a few pages. Closed: the beat clock, the position head,
interleaving, the bar checks inside the beam, seed 0's checked page run, beam-4 reads of all five readers.

### In flight (night of 2026-11-23, local GPU; runs/night_2026-11-23)

1. **The engraver run at beam 4 as second reader: done 2026-11-24, no gain** (EXPERIMENTS.md, "The engraver run at
   beam 4 as second reader"): Polish +0.17, Spec 5 -0.14, pooled 5.93 against 5.91. Seeds not read at beam 4.
2. **The timing-only beam: done 2026-11-24, not adopted** (EXPERIMENTS.md, "The timing-only beam on crops"): at
   widths 4 and 8 no better than the full beam 4 on OLiMPiC dev v2 scans (hidden-number bars 54.3 / 54.5 against 57.3).
3. **The inner-voice tuplet specialist: done 2026-11-24, not adopted** (EXPERIMENTS.md, "The inner-voice tuplet
   specialist": second reader after dpo_control at beam 4 -0.29 / -0.50, weaker than the greedy engraver there; nothing
   on the best five; no kind of tuplet bar improves on both sets: the third case below). Was: (`inner_tuplets.sh`, after 1): (l) + 1,500 steps on about 3,500 existing crops
   with a hidden-number tuplet inside a voice of a 2+ voice staff (runs/analysis_2026-11-23/inner_tuplet_inventory),
   and as many two-voice PDMX crops. Scored alone, as second reader after dpo_control at beam 4, and as a sixth reader
   in the best five, with its multi-voice cost broken out. Expect at most the two thirds of multi-voice cost that sits
   in tuplet bars (EXPERIMENTS.md, "Correction to 'the earlier error is likely the inner voice's tuplet'"). If it
   helps, a second seed before adopting.
   **Read its result by kind of tuplet bar** (item 6a's classes, `runs/analysis_2026-11-23/tuplet_voice_failures/`:
   rest-opening groups, groups split across the staves, single-staff groups in a voice), then (decided with the user,
   2026-11-23):
   - *Rest-opening bars improve, split bars stay wrong* (the expected case: split groups are 3.6% of its crops):
     **build a rendered set of triplets split across the staves**: PDMX pieces with a triplet accompaniment in one
     staff, alternate notes moved to the other staff as Op. 38 and Op. 85 write it, numbers hidden, drawn by Verovio;
     a specialist on it, scored as item 3 was. Split groups are 0.09% of training crops (288 of 318,463), so
     hiding numbers in existing pieces cannot supply them.
   - *It helps on every kind but looks data-starved* (gains grow with more steps, or the hidden-number bars still
     lag): **scale it up**: re-render every PDMX piece with a tuplet in a multi-voice staff with all numbers hidden
     (a few CPU-hours), several times its 3,500 crops, and fine-tune again. Its false tuplets do not matter: the
     referee keeps only bars that add up.
   - *It helps nowhere*: the data-gap reading is wrong for these bars; back to item 6d's probe (fed probability of the
     ratio, first fed error) before building anything.

4b. **Specialists on the two new rendered sets** (in flight, `new_set_specialists.sh`, after item 3): split triplets
   across the staves (`*_split_triplets_v3`, 6,976 crops) and interlocking voices (`*_interlocking_v3`, 15,295 crops),
   built 2026-11-23 by `train/seq/split_triplets.py` and `train/seq/interlocking.py` (`build_seq_dataset.py
   --split-triplets / --interlocking`, `scripts/build_tuplet_experiments.sh split_triplets interlocking`), checked by
   eye (v1 and v2 had notes many ledger lines off the staff, dangling beams, looping slurs: not to be trained on).
   Known: their source scores carry more far-off notes than the baseline (a note 3+ ledger lines out in 49-65% of crops
   against 33%); the interlocking set's new voice stops after its run (bar fill 0.90). Each scored alone, as second
   reader after dpo_control at beam 4, and sixth in the best five.
   **Split triplets, scored 2026-11-24 03:22** (EXPERIMENTS.md): second after beam 4 pooled -0.57 [-0.89, -0.29]
   (as good as the engraver there); sixth in the best five Polish +0.01, Spec 5 -0.25 [-0.63, -0.02], pooled -0.12
   [-0.30, +0.00], just short of the rule. Split bars improve on both sets (Polish -34%, Spec 5 -18%); single-staff
   tuplet bars get worse. Next if the user agrees: a second seed (or 3,000 steps) to see whether the pooled interval
   clears 0, and the split set folded into the main mix at its natural rate times ~20.
   **Seed 1 (05:32) replicates**: split bars better on both sets again (-43% / -22%), second reader pooled -0.56
   [-0.88, -0.27], sixth -0.07 [-0.19, +0.00]. Proposed next: the split set in the main mix (a 100k run, Vast).
   **Interlocking, scored 2026-11-24 04:30**: alone much worse (pooled +3.52), nothing as a second or sixth reader,
   and worse on Op. 53 p017 (258 -> 380). Not adopted; item 9 waits on a look at whether the rendered set resembles
   the dev pages' texture.

### Next, in order

4. **Record the night's results; commit** the beam stopping fix, `train/seq/bar_checks.py`, `train/seq/decoding.py`,
   their tests, and the eval scripts' `Decoding` options (asking the user first). Uncommitted code is growing.
5. **A learned chooser for the referee, per bar: checked 2026-11-23, not adopted** (EXPERIMENTS.md, "The learned
   chooser's first checks"). A perfect chooser leaves 1.4-1.6 a set beyond count_fill, mostly in bars where 2+
   readings add up. Agreement between readers loses (they share mistakes). The models' log-probabilities separate
   right from wrong in those bars (AUC 0.65-0.67), but every rule and the linear chooser held out by edition help one
   set and not the other: summed log-probability Polish -0.31 [-0.57, -0.09], Spec 5 +0.44; per token -0.17 / 0.00.
   Left open, if wanted: features of what a bar holds (tuplet ratios, voices, rests against the meter), or readers that
   differ in kind (item 3's specialist) rather than in seed, then 5d again.
6. **Diagnose why tuplets inside multi-voice bars fail** (the user, 2026-11-23). Multi-voice tuplet bars carry 66% of
   multi-voice cost (4.4× per head, 5× rarer in training) and item 3 (`inner_tuplets.sh`) tests the data-gap hypothesis,
   but we do not yet know *which* link in the chain breaks (dropped ratio vs. `backup`/voice serialization vs. polyphonic
   clutter vs. `imply_tuplets` missing rest-opening triplets). Four cheap checks, cheapest first:
   a. **Failure-mode & voice-order breakdown on the 612 dev bars** (CPU, ~30 min, saved readings +
      `runs/analysis_2026-11-23/multivoice_features/{polish,spec5}.jsonl`). Classify each failing multi-voice tuplet bar
      into: (i) right notes/pitches/values with only the ratio missing — and why `imply_tuplets` did not rescue it (e.g.,
      rest-opening triplets like eighth rest + two eighths, mixed note values, or cross-staff groups, which could be a
      nearly free deterministic fix); (ii) inner voice dropped outright vs. notes shifted; (iii) voice 1 vs. voice 2+
      (after `backup`) failure rate, to test whether LMX's voice-serialization / `backup` transition is the culprit.
   b. **By-eye printed-vs-hidden & texture check on ~30 failing bars** (15 min; half from the top 5 pages — Op. 38
      pp. 005–007 alone hold nearly half of Spec 5's tuplet-voice cost — half sampled from the other 58 pages). The
      feature script could not tell printed from hidden tuplet numbers in the parsed gold: check what fraction print `3`,
      hide it after beat 1, or hide it everywhere, and how many are rest-opening or cross-staff accompaniment triplets.
   c. **Controlled 2×2 ablation on rendered bars** (no training, ~10 min GPU). Take ~100–200 held-out rendered bars with
      a tuplet inside a 2-voice staff and evaluate `(l)` and `dpo_control` on four versions of the *exact same* bars:
      (tuplet voice alone vs. both voices) × (number printed vs. number hidden). Separates the hidden-number penalty, the
      polyphony/`backup` penalty, and their interaction with no edition confounds.
   d. **Teacher-forced first-error probe specifically on multi-voice tuplet bars** (~10 min GPU; extending
      `runs/analysis_2026-11-23/multivoice_probe/probe.py`, whose OLiMPiC sample only had 69 tuplet bars and did not break
      them out). Measure `P(3in2 | gold prefix)` and locate the *first* teacher-forced error (`backup`/voice switch vs.
      first inner-voice rest vs. the `3in2` token itself). Low `P(3in2)` points to a data/representation gap; an earlier
      error at `backup`/voice entry points to an autoregressive cascade that tuplet fine-tuning alone will not fix.
   **6a-b done 2026-11-23** (EXPERIMENTS.md, "Why tuplets inside multi-voice bars fail"): the costly failures drop the
   ratio *and* lose notes (Spec 5 75% of this cost), in hidden-number triplets split across the staves (Op. 38, Op. 85)
   or opening with a rest (Trente études, Op. 53, 138300); not the voice switch (first and later voices fail alike).
   Split groups are 0.09% of training crops (288 of 318,463); rest-opening ones are common in item 3's crops. Next if
   item 3 helps only on rest-opening bars: **a rendered set of triplet accompaniments split across the staves, numbers
   hidden** (a triplet figure whose notes alternate between the hands, as Op. 38's; MusicXML from PDMX pieces with
   triplet accompaniment, alternate notes moved to the other staff, drawn by Verovio), then a specialist on it.
   RUNS_OF_THREE (off by the user's call, 2026-11-20) would touch a third of the cost; not scored, not re-enabled.
   **6c-d done 2026-11-23/24** (EXPERIMENTS.md, "Tuplets inside a voice, teacher-forced" to "The per-bar probe on the
   hidden set"): on held-out rendered systems with the numbers drawn, a tuplet inside a voice is read right 44.6% (one-
   voice 92.3%; two voices without a tuplet 70.9-72.7%): polyphony costs by itself and compounds with a tuplet. The
   hidden-tuplet fine-tune (dpo_control) lifts hidden one-voice tuplets 50 -> 76% and leaves printed tuplets inside a
   voice at 44.6%: what is left is the polyphony. A busy other voice is worst (hidden, other voice in short notes: 5%).
   Errors are made in the bar (failing bars fed the label: 5-8% read right), not carried in. Untested: the tuplet voice
   rendered alone (6c's other half).
7. **The release recipe** (for the user, once 1-3 and 5a-b are in): one model read twice (cheap, 6.26 pooled) or the
   multi-reader referee (5.61-5.72 pooled, about five reads a page), and whether the published system may read
   more than once at all (held for the user since 2026-11-21).
   **Third sets, 2026-11-24 03:43** (EXPERIMENTS.md, "Release candidates on two more sets"): the five-reader referee
   beats dpo_control at beam 4 alone on OLiMPiC (+0.006 F1 [+0.001, +0.011], 25 songs) and Mutopia (+0.004
   [+0.000, +0.009], 10 pieces); on Mutopia beam 4 alone is the weakest single reader. Recommendation: the five.
8. **Distill the ensemble into one model** (after 5 and 7 settle which readers): read unlabeled scans with the chosen
   referee and fine-tune one model on the refereed readings, so one read carries the ensemble's gain. The way to
   keep the gain if the release must read once.
9. **The multi-voice cost outside tuplet bars: interlocking voices** (EXPERIMENTS.md, "Multi-voice cost outside
   tuplet bars" and "Interlocking voices in training"). 35% of that cost is three pages (Op. 53 p017, Czerny p046,
   p049) of one texture: a sixteenth figure whose notes alternate between two voices (or the two hands), each voice
   full of hidden rests; the reader keeps one voice and drops the other. 0.05% of training's bars. If worth it: a
   rendered set of the texture (two voices alternating notes and hidden rests, within a staff and across staves),
   then a specialist fine-tune as item 3's. Narrow: three pages of Spec 5, none of Polish's top pages. The rest of
   this cost is spread (on OLiMPiC dev v2: pitch, voice structure, lengths, marks).

10. **Two voices without a tuplet** (EXPERIMENTS.md, "Two voices without a tuplet" and "Two-voice failures by kind"): read
   right 64-73% against 95% for one voice, on scans and renders alike, and fed the label the model still errs in 93-95%
   of the failing bars. Not convention (costs nothing on the dev sets) and not cascades. A first look (40 bars, 6 seen
   in the image) puts dropped short inner voices first, then late voices at the wrong onset, then chord against second
   voice. Judged against the images (40 bars): 25 reading errors (dropped short inner voices 7, late voices at the wrong
   onset 5 lead), 7 OLiMPiC label errors (undrawn dots, wrong pitches, duplicate notes), 7 convention. Next: count the
   dropped-inner-voice kind on the dev sets' cost (the feature analysis found late entry no predictor there) before
   building a set of short inner voices; and an OLiMPiC label check against the print (its labels bias crop-level
   measures, and its training labels likely carry the same errors).

### Done 2026-11-23

- The bar checks as a second reader (EXPERIMENTS.md, "The bar checks as a second reader"): Polish -0.19, Spec 5 -0.32
  against beam 4 alone; added to the best five -0.05 / -0.18, not significant.
- Five checks from saved readings; Spec 5 by cause; the best recipe's cost by kind; multi-voice features and the
  teacher-forced probe (EXPERIMENTS.md, from "Five checks from saved readings").

Held: no more engraver-hiding seeds unless it is chosen as the base model; the fine-tune from (l) gets the same gain
for 25 minutes. Polish's own pitch and plain-bar timing (concentrated on 087, 093, 065, 051, 083; varying by seed;
absent from Spec 5) wait. Spec 5's cadenza runs (Czerny Op. 821 p038 and a few pages like it) wait: rare and bound
to a few editions.

## Priority 1: counting beats and recognizing tuplets (the user, 2026-11-20)

Until this is solved, other problems wait unless one has a very clear path to a fix.

What is known (EXPERIMENTS.md, from "Hidden tuplets: what goes wrong, and the first fine-tunes" on):
hiding a tuplet's number costs about 15 points on the same bars (spec 4's hidden_tuplets set, 271
systems, against printed_tuplets). 75-83% of the failures drop the tuplet and leave a bar overfull
for its meter, whether or not the crop draws the time signature: the model does not count beats.
It closes an overfull bar as readily as a right one (probe 1). Clock tokens make it decline overfull
bars 3-4 times as often but move no readings at 10k steps, and the clock it writes is mostly read
off the page, not counted from its notes. Hiding a note or a group while its length is written
(masking) taught it to fill gaps from neighbours, not to count.

Done: probes 1 and 3 (2026-11-20); hidden-only fine-tune (+20 on hidden bars, four times the false
tuplets, no counting); masking, three ways (closed at this size); clock tokens at 10k, two seeds.

**Order.** No-training diagnostics first, as they decide which training bets are worth making;
then the bets, the best-founded first; the biggest build last.

**Results of the night of 2026-11-21/22** (EXPERIMENTS.md, from "Polish dev costs after the referee"):
- **Best recipe so far: the engraver-hiding run first, the 25-minute second reader (dpo_control) second,
  the count as referee with keep_filled.** Polish dev corrected 21.27 → **20.32 (−0.95 [−1.84, −0.25])**;
  OLiMPiC pages F1 0.931 → 0.940; Mutopia 0.873 → 0.872 (the guard removes the referee's Mutopia loss).
  One seed of the engraver run (alone 20.79): **a second seed of l_system_engraver_hiding_100k on Vast
  (~$4-5) is the next spend to ask for.** A second reader made from the engraver run itself does worse
  (20.58): readers from different trainings disagree more.
- **keep_filled** (count_vote.voices_fill): the first's bar is kept where each voice fills it. Free on Polish
  and OLiMPiC; Mutopia 0.870 → 0.874 for seed 0 first. Adopt with the referee.
- After the referee, Polish cost has no dominant cause: later voice 10.6%, whole bars replaced 10.0%,
  tuplets 9.5%, chord notes 7.7%, off the staff 7.0%.
- Not adopted: tuplet looks (21.68), the plain-tuplets first reader, interleaved labels (fine-tune 24.23 against its
  control's 21.95; from scratch at 100k 22.12, hidden-tuplet test 51.4 against 67.5), the position head (columns from
  x too imprecise; the fine-tune costs reading, both through its narrow mix and its loss).

**Decided 2026-11-22 (day):** interleaving dropped (EXPERIMENTS.md, "Interleaving: dropped"); canonical gaps alone
were already tested from scratch, run (p), three seeds, not adopted (2026-11-17). The position head lives on as a pointer over the frozen reader's
memory (`runs/position_2026-11-21/pointer_x.py`, x median error 0.0007 of the width); its test is the count
with page columns (`pointer_count.sh`).

**Results of 2026-11-21, and what they leave open** (EXPERIMENTS.md, from "The night's runs, local"):
- Not adopted: onset tokens (two seeds), the deeper encoder (two seeds), DPO, the clock variants,
  joined bars (closes bars without a line, but not by adding), synthetic bars and masks for stage 2,
  the count as a repair of one end-to-end reading (about even with imply_tuplets).
- **The count as a referee between two readings** works on the headline: the release model's
  reading first, a second from (l) + 1,500 steps on hidden-group crops (`dpo_ft.py --no-dpo`, about
  25 minutes; reproduced with seed 1), each bar the two differ on taken from the first that adds up.
  Polish dev corrected OMR-NED 21.27 → 20.66-20.68 (outside chance); dev v2 scans hidden-number bars
  54.3 → 65.0, plain 80.0 → 80.4. Scratch scripts: `runs/stage2_gold_2026-11-21/referee_pages.py`,
  `polish_referee*.sh`. **Held for the user:** adopt it (a referee option in seq_pages.py and
  benchmark_pages.sh, the second checkpoint built by the recipe), and whether the published system
  may read twice.
- **Stage 2 on gold symbols** (item 7's test): columns (what stands together) beat exact positions;
  with every common ratio a class and the count, 88.3% of real tuplet bars right
  (`run_columns_wide`). It cannot run on real pages without columns from the page.
- **A position output** (open, a day or more): the builder records each note's x from Verovio's SVG,
  a head on the decoder predicts it, columns come from the page. The decoder's layer-2 attention
  already locates notes roughly (AUC 0.95; too coarse to use as is). It would make the count's
  alignment check evidence, the cause of 58% of the bars the count could not fix.

0. **In flight** (2026-11-20 evening): the clock variants on Vast (30k steps, clock weight 3, clock
   with `--meter-context`, clock with often-hidden data) and clock-consistency training stage 1
   (local, against its control; "dot removed" is the held-out test of whether it learned to add).
   `--meter-context` is tested as the clock + meter variant.
1. **Backtracking at decoding** (the user's idea). No training, a few hours to build. Where a bar's
   sum, computed from the notes the model wrote (not its clock tokens, which are read off the page),
   misses the meter, decode that bar again among the model's own candidates and keep the most
   probable that fills it. The model chooses the fix; code only finds the bar. *Why first:* it says
   whether the right reading is within the model's reach. If it is, training need only move the
   model's preference (favours 5, RL); if not, the knowledge is missing (favours 3, a new label form).
   It is also a ceiling for any decoding check (the earlier "rerank the beam by bar length" item).
   Variant: block `measure` in the bar's beam until the sum fits (an FSA mask), careful with
   pickup bars and voices that stop early. The bar sum always from code, never the model's clock.
2. **Barline check, no training** (the user's idea; first step of 4). About an hour. Erase one
   barline per system of the hidden-tuplet set in the pixels and score `measure` teacher-forced; a
   decoy column of the same width erased elsewhere tells whether the gap alone gives it away.
   Barlines located from the render's positions if the pipeline records them, else detected (a thin
   line across the whole staff, unlike stems), checked by eye. *Why now:* if the model still places
   bars right without the line, hiding barlines teaches nothing and 4 drops out.
2b. **Lookahead probe, no training.** Linear probes on the frozen encoder's features at each bar's
   first notehead, and on the decoder's states there: does the bar hold a hidden tuplet, how many
   onsets and beats does it hold? If the 2-layer encoder cannot tell, that is the case for a deeper
   one (3b).
3. **Each note's position before the note** (the user's idea), factorized: `beat:N` (whole quarters)
   plus `sub:p/q` (0, 1/4, 1/3, 1/2, 2/3, 3/4, ...; about 40 tokens), on onsets only, not chord
   members (sequences grow 30-40%: watch max_tokens). E.g. `beat:1 sub:1/3 B4 eighth 3in2 ...`, so a
   length is the gap to the next position (local arithmetic) instead of a running sum. *Why the
   strongest bet:* the model already reads positions off the page (it writes the image's clock
   66-89% of the time where that differs from its notes'), so the shortcut does the work; and there
   is precedent in symbolic music generation: REMI (Huang & Yang, ACM MM 2020) replaced time-shift
   events with Bar and Position tokens and kept bars and beats steadier; Compound Word (Hsiao et al.,
   AAAI 2021) and OctupleMIDI (MusicBERT, Zeng et al., ACL 2021) keep bar and position with each
   note. Their 16-step grid has no triplets: ours needs fractional positions (seq.label_form's `at:`
   tokens exist). Weak where nothing aligns with a lone triplet (engraved spacing is not
   proportional); strongest against the other hand. A label form like the clock's, then a 10k
   fine-tune on Vast.
3b. **A deeper encoder, if 2b says the encoder cannot see a bar's whole**: the encoder has 2 layers
   (seq/model.py). Layers inserted with their output projections at zero start as (l) exactly, so a
   10k fine-tune tests depth without a 100k run. A looped (recurrent-depth) block is the larger version.
4. **Hide barlines in training** (the user's idea). The barline check (2026-11-20 night) says the line
   is the model's only cue for a bar's end: fed every note before it right, (l) closes a bar 98% of
   the time with its barline and 18% without. **Done as joined bars, engraved sets only** (the user:
   pixel erasing has too many edge cases: ties and slurs cut where they cross, paper texture on
   scans, and the engraver's extra space around an erased line): `build_seq_dataset.py --joined-bars`
   (seq.joined_bars) joins some boundaries of each system in the MusicXML before Verovio draws it
   (it does not count beats, and spaces a long bar evenly: an invisible barline alone still leaves
   a gap 26% wider), the label keeping every bar. `build_tuplet_experiments.sh joined_bars` builds
   hidden_often's Verovio sets so; `ft_l_joined_10k` is hidden_often's fine-tune with them in place
   of their printed-barline twins, against `ft_l_hidden_often_10k` (71.2 on the hidden-tuplet test).
   Still to build: **the counting-vs-spacing test** (a bar's end with its barline gone and one length
   before it changed: a counting model moves the bar's end, a looking one does not), on (l) and on
   the joined model, before its gains are believed. Cues left: beams never cross a joined boundary;
   a whole-bar rest drawn as a plain one; real scans keep their barlines.
4b. **Preference fine-tuning on the model's own overfull bars** (DPO or unlikelihood): pairs of the
   right bar and the model's overfull reading of it (the evaluations already hold them), no sampling
   loop; gradient straight onto "do not close an overfull bar". A local 1,500-step test, before 5.
5. **RL fine-tuning** (the user's idea). Reward bars that add up to the meter, checkable without
   gold, so unlabeled real scans can train; with a label-match reward on synthetic data (self-critical
   sequence training, as in captioning) against reward hacking by invented tuplets or dropped notes,
   and false tuplets watched. *Why last:* the biggest build, and worth it only if 1 shows right
   readings are within sampling reach.
5b. **Two-pass deliberation**: Pass 2 attends to the whole of Pass 1's draft (bidirectionally) and
   the image, and writes the final reading. Trained on Pass 1's real readings of the training set (a
   few GPU-hours), never on gold, or it learns to copy. After 1 says how much a second look is worth.
6. **Real scans: the same failure sort** on OLiMPiC dev v2's hidden-number bars and Polish's.
   Cheap but it does not change direction: whenever the GPU is idle, and before any win is claimed,
   since dev v2's real-scan numbers have been noisy.
7. **Two stages: symbols, then rhythm across the bar** (the user, 2026-11-21). Stage 1 reads the
   symbols ({x, staff, pitch, notehead, flags or beams, dots, barlines}), stage 2 assigns each its
   onset, length and voice with the whole bar in view (bidirectional), so hidden tuplets are the
   one assignment that fills the meter. *Why:* the lookahead probe found the decoder knows nothing
   of a bar before writing it (chance at its `measure`): it decides rhythm note by note from looks.
   Classical OMR (Audiveris) detects symbols and then solves each bar's rhythm, which is how it finds
   unmarked tuplets; this learns both. Costs: symbol positions in the labels (Verovio's SVG and MEI
   give them for rendered data; none for real scans, so stage 1 renders-only or an order-only loss
   such as CTC), voices assigned in stage 2 (the scorer charges them), the result written back as
   LMX; a new decoder, one to two weeks, then full runs.
   - **First, stage 2 alone on gold symbols** (a few hours, no rebuild): from rendered bars, the true
     symbols (never the ratio or a hidden number) into a small bidirectional model that predicts
     onsets and lengths. If it gets hidden tuplets nearly all right, the design holds and the risk is
     stage 1's perception, which the model already does well; if not, the rebuild would not help.
   - After tonight's runs (joined bars, onsets, deeper encoder): if they show the current model can
     learn to count, this may not be needed.

Parked (2026-11-20): events serialized in time order across both staves (the other hand's lengths
in the token history; but LMX, the delinearizer and the voice scoring are voice by voice: after 3
shows positions help); a bar header or countdown clock (the meter is the header, and `--meter-context`
added nothing; a "this bar holds a tuplet" bit is the one piece worth a look).

## Where the cost is (Polish dev, 2026-11-16)

(p), canonical gaps, at 100,000 steps, corrected gold, whole-page alignment, 49 two-staff pages
(EXPERIMENTS.md, "OMR-NED cost by root cause for (p)"): tuplets 15.4% (notes and marks; 22% by
the wider count of "How tuplets are misread", and they led for (l) too), a staff's later voice
11.0% (a third less than (l)'s), chord notes 9.9%, whole bars replaced 9.6%. Later: spanning
marks and beams, ledger lines. The order of 2026-11-15 (polyphony, hidden tuplets, chord tones)
is in git history; what follows replaces it.

These shares are to be made again (step 1h): on the Print standard, since nearly half of "whole
bars replaced" is cross-staff notes the Corrected gold files by hand and the reading by the print
(1g); and for (l), if step 2 drops (p). At 60,000 page 003 is seed luck ((l) seeds 28.4, 4.3,
12.9; (p) seeds 0 and 2: 2.2, 17.7; Print standard, whole-page), and (p)'s seed 2 is the worst
of the five, so "a third less than (l)'s" is one seed's figure.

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

## Done 2026-11-19: the run-to-run noise is mostly the test set

EXPERIMENTS.md, "Where the run-to-run noise comes from": of the variance between two runs of one
recipe, the test set's part is 87% on Polish whole-page (sd 0.43; 0.50 needed with 3 seeds a side)
and 59% on hidden-number tuplet bars (sd 9.19; 10.6 needed, too few bars to rank recipes). So the
"test set dominates" branch below: bigger sets by cause (step 2b, spec 4's tuplet renders and spec
5), probes with the gold fed in (1h item 7), error bars by song on every comparison. 3d's second
seed may go. Was: before more seeds: split the spread of the five runs of one recipe ((l)'s three seeds, the seed-1
repeat, (l) seed 0's repeat) into the test set's part (resampling songs, from saved readings) and
training's, on hidden-number tuplet bars and Polish whole-page. Each measure's smallest detectable
effect follows. If the test set dominates: bigger sets by cause (spec 5; a synthetic hidden-tuplet
set from held-out scores once the leakage filter is fixed), probes with the gold fed in (1h item 7),
error bars by song on every comparison. If training dominates: find why a same-seed repeat differs
(GPU kernels, data-loader seeding, torch 2.8 against 2.11), then matched seeds. The second seed of
3d's GrandStaff run waits on this.

**Recheck done 2026-11-19: no GrandStaff copies** (EXPERIMENTS.md, "Benchmark overlap rechecked"). Next: 3d's OLiMPiC dev v2 reading. Was: recheck Polish and OLiMPiC test for GrandStaff overlap. Their check of
2026-11-05 pooled GrandStaff crops by piece, and pooling events across crops (bars numbered from 0
in each) finds nothing (EXPERIMENTS.md, "SMB"); the script was not kept. Melody per crop as
`eval/smb_benchmark.py` does, plus GrandStaff names where the benchmark names its pieces.

## Next steps, in order

### 1. Before any training run (saved readings and checkpoints; no pod)

These decide what step 3 trains, and 1a and 1b whether (p)'s tuplet results stand.

a. **Done 2026-11-16: yes, one song and one page** (OLiMPiC 6801790, Polish 003; EXPERIMENTS.md,
   "Is (p)'s tuplet gain one song?"); the claim is dropped until step 2's seeds. Was: **Is (p)'s tuplet gain one song?** `tuplet_values.py` and `tuplet_kinds.py` split by song
   (OLiMPiC) and by page (Polish). `32nd 6in4` read as plain 32nds falls from 264 to 16, nearly
   all of (p)'s gain in notes kept (77.6% to 87.0%), and looks like 6801790 alone; Polish's 504 to
   190 may be 096 or 003. If one song and one page hold it, "(p) reads hidden tuplets better" is
   dropped until step 2's seeds say otherwise.
b. **Done 2026-11-16: mostly the rule** (implied tuplets write 152 of (p)'s 232, on pages it left
   alone for (l); the model's own 80 are fewer than (l)'s 110; every rule still pays; EXPERIMENTS.md,
   "(p)'s invented tuplets"). Next: mend `imply_tuplets` for (p)'s short voices and for a meter the bars
   contradict (1c, 071). Was: **(p)'s invented tuplets: the model or the page rules?** Tuplet notes added where the gold has
   none cost 232 ((l) less: that row is 144 against 258). (p) leaves out the padding to a bar's
   end, so `lmx_tuplets`' rules, which go by whether a voice fills its bar, may see short voices.
   Each rule switched off in turn on (l)'s and (p)'s saved readings (as "Page-output rules
   re-measured on seq514"), and the 232 split by whether the ratio is in the raw reading. The
   rules: mend how they read (p)'s form, no training. The model: it joins T6's question (1c).
c. **Done 2026-11-16: one page, a misread 9/8 that `imply_tuplets` filled with triplets** (071, +1,102 of
   +1,882; T6 wrote no ratio there; without 071, seed-sized; EXPERIMENTS.md, "Why `unmarked` at weight 3
   hurt Polish"). Hidden numbers are not shown to teach false tuplets; the rule's trust in a read meter
   goes to 1b. Was: **Why `unmarked` at weight 3 hurt Polish** (T6, +1.49 [-0.32, +3.80]): its saved Polish
   readings through `tuplet_kinds.py`; tuplets added where the gold has none, by page, against the
   baseline seeds. Decides whether step 3's tuplet data may raise hidden numbers at all.
d. **(i) done 2026-11-16: OLiMPiC's labels** (EXPERIMENTS.md, "Do tuplet-number labels match the
   training images?"): 73 of 109 sampled groups labelled printed draw no number; every other
   source agrees. Next, before 3c: confirm the cause (OpenScore MusicXML not recording hidden numbers;
   the scores' own MuseScore files do), relabel OLiMPiC train and dev tuplets from those files (the
   `.mscx` route of spec 4), check a sample by eye, rebuild, one run. (ii) the probe is still open.
   Was: **A hidden number drawn about half the time** (44% / 55% of OLiMPiC's hidden groups; a printed
   one hidden 5-7%). Two checks tell labels from reading. (i) Per training source, tuplet groups
   whose image draws no number against what the label says, 20 crops a source by eye
   (docs/TRAINING_DATA_CHECKS.md); OLiMPiC's 21 systems with no `<tuplet>` element show sources
   differ. (ii) Labels fed, the decoder's first choice at each hidden group's number token
   (as `backup_probe.py`). Wrong when fed: labels or perception, and (i) says which. Right when
   fed: a slip of free reading, and no label fix will cure it.
e. **By eye done 2026-11-16** (EXPERIMENTS.md, "Printed tuplets whose ratio is left out, by eye"):
   a third are 6801790, whose print shows no numbers (labels wrong: hidden, not printed); most of
   the rest is how the number is set (far up a slur, small arc over unbeamed groups, once for a run):
   training data, not a rule. The probe (labels fed) is still open. Was: **Printed tuplets whose ratio is left out** (OLiMPiC, 34 / 30 bars; printed-number bars are
   right about half the time against 80% of plain bars). The 30 by eye (`bar_image.py`), sorted
   as looked at: number far from its notes or inside a slur, sextuplets and mixed groups,
   tremolos (`half 2in1`), a number printed once for a run. Labels fed, the ratio token's rank at
   those groups: right when fed means compounding, wrong means the number is not read. And
   printed against hidden bars matched by notes and voices in the bar, since printed bars are
   denser music and that alone may be the difference.
f. **Done 2026-11-17: built, checked, read at 100k** (EXPERIMENTS.md, "Step 2"; `olimpic_at.sh`,
   9 minutes a checkpoint). 60k and 80k still to read. Was: **The second set:** OLiMPiC's scanned dev pages through `seq_pages.py`, scored by OMR-NED
   against their MusicXML. Then (l) and (p) at 60k, 80k and 100k on it: a second opinion on (p)
   from checkpoints already here. Spec: docs/EVAL_SETS.md, "2. OLiMPiC scanned dev pages, by
   OMR-NED" (the 46 clean songs, 163 pages; gold per page from the as-printed labels; four checks
   before it is used). The dev labels share 1d(i)'s fault (unnumbered groups called printed:
   6801790), so until they are relabelled (1h) this set is scored with `--either-display`, and the
   spec's "no `--either-display`" holds from the relabel on.
g. **By eye done 2026-11-16** (EXPERIMENTS.md, "The whole bars musicdiff replaces, by eye"): for (p)
   54 bars, 806; 47% cross-staff notes (gold by hand, reading by print), 19% a missed clef change,
   6% `rest:measure` without its head; four suspected gold errors. Was: **The whole bars musicdiff replaces, by eye:** 9.6% of the cost, 58 bars for the best model,
   110, 042 and 093 holding 57%. What each needs (a rule, gold, training) is not known.

h. **What 1a to 1g leave to do** (2026-11-16), in this order; none needs a pod.
   1. **Done 2026-11-17: 46% of all groups** (10,622 of 23,308; EXPERIMENTS.md, "OLiMPiC's tuplet
      labels against the scores' own MuseScore files"). Was: *Size OLiMPiC's tuplet-label fault.* The 73 of 109 is 6 crops. Over the whole source, train
      and dev: each group's label against the score's own MuseScore file, counted by song. Confirms
      the cause (OpenScore's MusicXML not recording a hidden number) and says how much of the
      20,901 groups the relabel moves.
   2. **Built 2026-11-17** (`olimpic_written_v2`, `olimpic_written_dev_v2`; 9 train songs left out,
      decided with the user; 30 crops by eye, all right). Next: the run (step 3c (i)), and the
      re-measures below. Was: *Relabel OLiMPiC's tuplets,* train and dev, from those files (1d); 20 crops by eye
      (docs/TRAINING_DATA_CHECKS.md); rebuild. Then re-measure what rested on the old labels:
      "a hidden number drawn 44% / 55%" (1d), "printed bars right half the time" (1e), the 98.6%
      with labels fed ("Hide tuplet numbers", below), and `tuplet_kinds.py`'s printed and hidden
      columns on OLiMPiC. Until then each is read as unsure which way.
   3. **Closed 2026-11-17:** only (p)'s form wrote it (23 of 63 on OLiMPiC dev; (l) 0 of 66), and
      `with_hidden_bar_rests_restored` (2026-11-16) mends (p)'s readings. Was: *`rest:measure` without its `rest` head* (1g: about 22 on dev, 19 bars, 46 of (p)'s cost)
      converts to a pitchless zero-length note. Mend the conversion (`seq_predict.delinearize`),
      with a test; measured on saved raw readings, as the implied-tuplets rule was.
   4. **Done 2026-11-17** (EXPERIMENTS.md, "Baselines for step 3c (i), and the cost shares"): (l), three
      seeds; tuplets 21.3%, notes at another onset 19.1%, later voice 13.1%; step 3's order holds.
      Was: *The cost shares again, on the Print standard* (`ned_costs.py --whole-page`,
      `note_causes.py`, `tuplet_kinds.py`), for the form step 2 keeps, on the code of step 2a.
      Expect the cross-staff bars (376 of 806, page 110 holding 322) to go; "Where the cost is"
      is rewritten from it, and step 3's order checked against it.
   5. **Done 2026-11-17** (076 bar 14, 065 bars 39-40, 083 bar 15 corrected or moved; 067 was right;
      110's cross-staff triplets and 051 moved too; gold check 0 failures). Was: *Suspected gold errors, from the image alone,* no reading consulted: 110 bar 25 (upper
      notes printed on the lower staff outside the 8va, an octave high), 076 bars 14 and 17
      (chords in the wrong spine for where they are printed), 065 bars 39-40 (two-note chords
      encoded as single notes), 083 bar 15 (GG# or F#2; low confidence). Each kept or dropped as
      an entry in `eval/polish_overrides.jsonl` with its reason.
   6. *Label oddities seen in 1d:* tuplet groups with no ratio token (`musescore 000018/s3`,
      `pdmx 012769/s0`, `smashcima 000443/s0`): how many in each source, and whether the builder
      or the score is at fault; Smashcima's quarter rests that look like a 3: how often, against
      real handwriting.
   7. *The two probes still open,* labels fed: 1d(ii), the first choice at a hidden group's number
      token, and 1e's, the ratio token's rank where the ratio was left out. After the relabel
      (item 2), or their groups are sorted by wrong labels.

### 2. The noise, and whether (p) stands (5 runs)

**Done 2026-11-17: (p) does not stand; step 3 builds on (l)** (EXPERIMENTS.md, "Step 2"). (p) − (l)
at 100k, three seeds: Polish -0.13 [-0.62, +0.36], OLiMPiC pages +0.20 [-0.08, +0.51].

(p)'s lead over (l) shrinks: 1.26, 0.99, 0.33 at 60k, 80k, 100k (authors' alignment).
- (l) and (p), seeds 1 and 2, 100,000 steps, same data and schedule as seed 0 (4 runs). The
  spread of each form's three seeds, on both sets at 60k, 80k and 100k, is the noise every later
  run is read against.
- (p) on the 150,000-step schedule, seed 0, against `l_system_150k` (6.73 at 120,000).
- (p) is the form to build on if its three seeds average below (l)'s at 100,000 with the paired
  range clear of zero, on both sets, and it is not behind at 150,000. Otherwise step 3 builds on
  (l) and (p)'s gain is logged as a head start.

### 2a. Overnight (local GPU): fix the meter in force, then score step 2 on the fixed code

**Done 2026-11-17** (26 readings; no rebuild was needed: the hidden-rest fix was in the code
before the canonical-gaps readings started).

Found 2026-11-16 by spec 2's gold check (correct labels through the page rules: song 6259566
pages 2 and 4 cost 38 and 30). `lmx_tuplets.written_bar` gives a system's *first* time signature,
and every caller takes it as the bar for the whole system: bars after a change of meter inside a
system are judged by the old one, and the meter carried into the next system is the first of the
last system, not its last (6259566 alternates 6/8 and 2/4: 2/4 is carried while 6/8 is in force,
and `imply_tuplets` makes plain 16ths triplets). `seq_pages.meters_in_force` has the same flaw.
Training: only the meter context reads it (`seq.meter.with_meter`, runs with `--meter-context`:
(m), T8, (n)), on systems that open without a signature and change inside; (l), (p), (o) and
step 2's runs are untouched. Evaluation: every page's rules, `bar_fill`'s choice of crop height,
and (m)/(n)'s meter given when reading. Polish dev's two-staff gold has one page with two meters
(043, 6/8 and 2/4); OLiMPiC's has at least 6259566.

1. The fix: one bar length per bar (each time signature from its bar on), the last carried to the
   next system; in `lmx_tuplets` (`imply_tuplets`, `extra_beams_dropped`, `dots_mended`, `bar_fill`,
   which take a bar per measure) and `seq_pages.meters_in_force`. Tests: a system changing meter
   inside; a carried meter after a change. Check: spec 2's rules-on-gold check goes to 0 on
   6259566, and the other pages do not move.
   With it, the implied-tuplets check of 2026-11-16 (only where another voice fills the bar; kept,
   EXPERIMENTS.md), already in the code: both change the numbers, so both are on the code these
   readings use.
2. Score on the fixed code, in fresh `polish_steps` folders (new `*_fixed` run links, as the
   `*_raw` ones; nothing overwritten): seed 0 of (l) and (p) at 60k, 80k, 100k, and every step-2
   checkpoint at 60k, 80k, 100k (and 120k, 150k for `p_system_canonical_gaps_150k`), each also on
   the corrected gold (`rescore_polish.sh gold_rests`). About 24 readings of about 17 minutes on
   the local GPU. A crop's reading can change with the fix (`bar_fill` picks the crop height), so
   these are read again, not rebuilt from saved `.lmx.json`.
   Started 2026-11-16 21:33 (`runs/overnight_2026-11-14/overnight_fixed.sh`, log beside it), on the
   meter fix. Afterwards, on the CPU: every page rebuilt from its `.lmx.json` with the final code
   (for canonical-gaps runs, `label_form.with_hidden_bar_rests_restored` first: added after the
   queue started, idempotent) and scored against the final gold (the cross-staff and other gold
   corrections of 1g), then the corrected-gold reports.
3. Then step 2's comparison and spec 1's table (`eval/seed_noise.py`), all on the fixed code.
4. EXPERIMENTS.md: the fix, its date, and that every Polish number before it is on the old code.
   1a, 1b and 1c rest on the old code; none of their pages holds a change of meter (003, 071, 096
   and (p)'s rule pages each have one), so they should stand; say so.

The step-2 Polish queue was stopped 2026-11-16 at about 7:45 PM (the GPU needed); what it had
scored on the old code: `p_system_canonical_gaps_150k` at 60k and 80k, `l_system_seed1_100k` at
60k and 80k, `l_system_seed2_100k` and `p_system_canonical_gaps_seed2_100k` at 60k (corrected-gold
reports in each folder). `p_system_canonical_gaps_seed1_100k_60000` was stopped half-read. The
Vast runs go on to their ends and come home on their own (`vast_launch.sh`).

### 2b. A sharper measure, before the training batch (docs/EVAL_SETS.md)

The week's single-seed verdicts were undecided, and three came apart into one page or song. Step
3's runs are worth about what (p)'s was, so they wait for these, in this order. None needs a pod.

- **Done 2026-11-17 (Polish and OLiMPiC pages, 100k).** **The noise floor** (spec 1), as each of step 2's seeds is scored: the differences between
  seeds of one form, the page resampling's error against the spread seen, where the spread sits
  by page. `eval/seed_noise.py`; its figure replaces the 0.7 above. Seed 0 ran on another commit
  and host: seeds 1 against 2 is the clean pair.
- **Done (found 2026-11-18: `delinearize(..., rules)`, `joined_musicxml(labels, rules)`,
  `olimpic_pages_gold.py --rules`).** **The page rules as a parameter** of `seq_predict.delinearize` and `joined_musicxml` (spec 2,
  "Gold"): step 1f's gold, `rule_ablation.py` and the mending of `imply_tuplets` (1b, 1c) all
  need it. Then 1f, at 100,000 first (6 checkpoints, about 5 hours of the local GPU).
- **Done 2026-11-18, dropped on Polish** (signal/noise 1.11 against OMR-NED's 2.89; EXPERIMENTS.md;
  OLiMPiC's half needs 60k readings). **Bars read right, beside OMR-NED** (spec 3): a measure one collapsed page cannot move, by what
  the bar holds. From saved readings and cost files. First the edits that name no bar (7.4% of
  (p)'s cost) placed or reported apart, and the bar numbering shown on pickups and repeats. Kept
  only if its signal against the seeds' noise beats OMR-NED's; `eval/bars_right.py`.
- **Sets by cause** (spec 4): **two voices and chords done 2026-11-18** (`cause_bars.py`; signal/noise
  2.97 and 4.16, EXPERIMENTS.md); held-out PDMX leak fixed (`eval/held_out_copies.py`, 92 copies);
  **rendered sets built 2026-11-19** from unseen held-out PDMX (`eval/build_cause_sets.py`,
  `data/cause_sets/held_out_2026-11-19c`): printed tuplets 40 pieces, two voices 261, chords 541; 20
  crops a set by eye, all agree. Scorer tracked as `eval/cause_bars.py` (EXPERIMENTS.md, "Spec 4's
  rendered sets": the test is rhythm). A bar's voices from one parser for every caller, checked
  against the MusicXML on 567,437 bars with no disagreement (EXPERIMENTS.md, "One parser for a
  bar's voices"); run `eval/check_bar_voices.py` before changing `parse_measure` or `seq.bar_voices`. Next: (l)'s three seeds read on
  the three sets (`outer_notes.py --data .../<set> --sources clean degraded`, local GPU) for their
  baselines and noise, and the OLiMPiC two-voice signal/noise measured again on the fixed classes. The hidden class is not built: unseen PDMX hides numbers in 6 scores, so it waits for
  spec 5's scans (user, 2026-11-19). Was: two voices and chords on OLiMPiC's 46 clean songs, averaged by
  song; tuplets, printed and hidden, on rendered held-out PDMX scores (40 or more a class),
  numbers shown or hidden as each score's author set them and never by our rule, since OLiMPiC's
  clean songs hold hidden numbers in 8 songs and three of those hold 85%.
  `eval/build_cause_sets.py`, the lists committed.
- **More real print pages** (spec 5): **decided 2026-11-18 (user):** IMSLP scans, from Mutopia's
  transcriptions and transcribed afresh; Claude reviews, then Transcoda's and our disagreements are
  settled from the print; all validation, no sealed half (docs/EVAL_SETS.md). About 150-200 pages
  (EXPERIMENTS.md noise: pages help to about there). Building.
  **New pages paused 2026-11-18 (token quota):** 50 of phase 1's 90 have checked gold (pairs 00–23
  and the two pilots, `runs/spec5/gold/`); pairs 24–43 wait, and pairs 25 and 26 left unchecked
  drafts of Op. 30 pp. 003 and 006. The rest of spec 5 goes ahead on the 50: the review pass, the
  melody check, Transcoda's and our disagreements settled from the print, the print fixes, and
  committing gold and images. Scored once already (EXPERIMENTS.md, "Spec 5's first 50 gold pages
  through the scorer"). When pages resume, one pair at a time, with each pair's token cost measured. Was: held until the three above size it. The source (outside
  GrandStaff's and ASAP's repertoire, or pieces taken out of training) and the gold's reviewer
  are the user's to decide (below, "Held for the user").

### 3. The training batch (each against step 2's baselines, 100,000 steps)

Each run is judged first on its own cause's set (step 2b), then on the two whole-page sets.

In this order if pods are short; (a) and (b) can run with step 2.

a. **Set aside 2026-11-17** (EXPERIMENTS.md, "How OMR-NED charges errors"): an early error's aftermath is
   the metric's charge, not a model problem, and the small form would mostly repeat (p). Was:
   **No-GPU checks done 2026-11-17** (EXPERIMENTS.md, "Step 3a's checks"): round trip clean, 4.2% shorter;
   389 distinct positions, 125 on a 1/16-and-1/12 grid covering 97%: grid or not is the user's call.
   **Defaults decided 2026-11-16 (user):** one `at:` token per position if the labels hold under
   about 200 (else ask); a position earlier than its voice has reached is read as no gap for
   scoring, but never silently: each one is logged where it happens (page, system, bar, voice) and
   counted in every report beside the score; the small form first, kern-like interleaving only if it
   helps. **A voice's gaps as positions in the bar.** Compounding is the main rhythm cause (92% of plain
   bars right when fed), beam search and (n) did not cure it, and what (p) gave back is notes
   shifted after a misread value. `seq.label_form`, on the form step 2 keeps ((l), as the seeds
   stand at 60,000: (p)'s seed 2 is the worst run; then the positions replace (l)'s backups and
   forwards, and the check below is made on (l)'s labels): each voice's entry and every gap inside
   it written as where the next event starts (`at:` a position in the bar), not as forwards to
   add up. First, with no GPU: the distinct positions in the training labels (the vocabulary it
   needs), label lengths against the 1,023-token limit, and the round trip over the 32,040 labels.
   Measures: `p_patterns.py`'s first event out of place (after a misread value: 159 / 187), the
   moved-onset rows of `ned_causes.py`, `entry_probe.py`. If it helps, the larger form follows:
   a staff's voices written together in time order, as kern does (Copisteria had half our
   moved-onset cost early on, 1,689 against 3,676).
b. **Not adopted 2026-11-19** (EXPERIMENTS.md, "Where the run-to-run noise comes from"): three seeds,
   no tuplet effect, Polish 5.97 against (l)'s 6.20 (0.50 needed). Was: **Seeds 1 and 2 launched 2026-11-18 evening** (Vast, `l_system_two_voice_100k_seed1`/`_seed2`; seed 0 finished locally from its 95k checkpoint); the seed-1 repeat says (l)'s seeds stay the baseline (EXPERIMENTS.md, "The seed-1 repeat"). Was: **Rerunning 2026-11-18** as `l_system_two_voice_100k_r3` (r2 got no SSH and was destroyed): the first run's repeat never reached
   the mix (EXPERIMENTS.md, "Step 3b's first run"). (`l_system_two_voice_100k`, Vast, seed 0, (l), 100k, OLiMPiC labels v1
   as (l)'s seeds; `train_seq.py --two-voice-repeat 4`: each system with a two-voice staff-bar
   four times in the mix, two-voice staff-bars 16.4% of the mix to 28.2%). **Two-voice systems
   weighted up,** to Polish's share (27.9% of staff-bars; training 14-20%, the same textures). One
   run; `voice_metrics.py` and the two-voice rows.
c. **Tuplet data: step 1 has decided,** three runs, one change each, in this order.
   (i) **Verdict withdrawn 2026-11-18** (EXPERIMENTS.md, "Correction: step 3c (i)"): a repeat of (l)
   seed 0 shows the same tuplet drop, so it was run-to-run noise; the relabel marks hidden numbers
   far better and reads rhythm alike. **Kept (decided 2026-11-18, user):** the labels now match the images and nothing measured got worse; no more runs.
   (`l_system_relabel_100k`, Vast, seed 0, (l), 100k; baseline (l)'s three
   seeds): OLiMPiC's tuplets relabelled (1h items 1 and 2): the only source whose labels disagree
   with its images, and the real-scan one. (ii) "Hide tuplet numbers as engravers do" (below)
   across the synthetic sets, `unmarked` at weight 1: 1c cleared hidden numbers of teaching false
   tuplets (071 was the page rule). (iii) Numbers set as in 1e's bars: far up a slur, in a small
   arc over unbeamed quarter-plus-eighth groups, once for a run. Measures: tuplet bars printed
   and hidden on the tuplet set of step 2b, a hidden number drawn, tuplets added where none are;
   Polish 003 and 096 shown apart.
   **(ii) and (iii) ready 2026-11-19, data building** (EXPERIMENTS.md, "Tuplet hiding, tuplet looks and
   synthetic bars: built"; `scripts/build_tuplet_experiments.sh`, about 5 hours locally): the Verovio
   and MuseScore sets rebuilt as `<set>_engraver_hiding` (`--engraver-hiding`) and `<set>_tuplet_looks`
   (`--varied-tuplet-looks`, rebuilt as `_tuplet_looks_v2` after far numbers fell off the page), each
   differing from the baseline's by that option alone. By eye: engraver hiding 100 of 100; looks v2 and
   the synthetic MuseScore set still to check. Left: the push to R2, then one run each against (l)'s seeds:
   `NW_EXPERIMENT_ENGRAVED=engraver_hiding` (or `tuplet_looks_v2`) with `NW_EXPERIMENT_PULL` naming the
   five sets and their `staff_positions_v2/*.json`.
e. **Synthetic pieces ready 2026-11-19, data building** (user's idea and design: one feature a
   system, in otherwise plausible music, features not overlapping for now): `train/synthetic_bars.py`,
   8,000 eight-bar pieces, each plain (20%) or holding one of tuplets (30%: passages in the melody,
   or triplet broken chords), two voices on a staff (25%) or dense chords (25%); engraved two systems
   a piece by Verovio (`features`) and MuseScore (`features_musescore`), about 30,000 crops, a tenth
   of the mix. One run against (l)'s seeds with
   `NW_EXPERIMENT_EXTRA_DATA="features:train features_musescore:train"`. Judged on the printed-tuplet
   set, OLiMPiC dev v2's tuplet bars and spec 4's two-voice and chord classes, Polish as the check
   that nothing got worse. Left: 20 crops a set by eye, the push, the run. (`bars`, the first design,
   held a tuplet in 96% of bars, every beat drawn alone: not used.)
d. **`unmarked` left out: done 2026-11-18, no effect seen** (EXPERIMENTS.md, "Correction: step 3c (i)").
   Was: **`unmarked` left out: running 2026-11-17** (`l_system_no_unmarked_100k`, Vast, seed 0, (l), 100k,
   `NW_UNMARKED_WEIGHT=0`; against (l)'s three seeds). **Smashcima and MusiCorpus left out: done 2026-11-18, no headline effect** (tuplets pending the
   seed-1 repeat, EXPERIMENTS.md "Leave-outs of Smashcima and MusiCorpus"). Was: **running 2026-11-18**
   (`l_system_no_smashcima_100k`, `l_system_no_musicorpus_100k`; `NW_EXPERIMENT_SMASHCIMA_WEIGHT=0`,
   `NW_EXPERIMENT_MUSICORPUS_WEIGHT=0`). **The GrandStaff cleaning left out: home 2026-11-19, undecided on one seed** (Polish 5.84 at 100k,
   6.12 at 80k, 6.50 at 60k, against (l)'s 6.20; 0.86 needed with one seed; exit status 2, cause
   unknown, scores intact). Next: its OLiMPiC dev v2 reading, then a second seed. Was: **running 2026-11-18 night** (`l_system_grandstaff_release_100k`, Vast,
   seed 0, (l), 100k, `NW_EXPERIMENT_GRANDSTAFF=…/grandstaff_release`: `build_grandstaff_written.py
   --release-labels`, 32,034 systems against the cleaned 29,500, 10,736 of the shared ones relabelled; on R2
   with positions; the first host gave no SSH, running on a second since 21:40 ET). Was: the GrandStaff cleaning's run needs the release's labels
   with staff positions on R2 first, and a choice: the cleaning mended signatures and also left out
   systems (grace notes, tuplets, unlike their source), **decided 2026-11-18 (user): the release's own labels** (`data/seq516_data`), the cleaning left out whole; its two parts apart only if that shows a difference. **seq516's data changes, each left out once** (Smashcima, MusiCorpus, `unmarked`, the
   GrandStaff cleaning; 4 runs): they went in together, worth about 2 points, and the handwriting
   share and `unmarked`'s weight rest on guesses until they are apart. `unmarked` first.

### 4. Later

Chord tones left out or added (9.9%, few pages, 051's octave doublings: gold or reading, by eye
first; the share to be made again on the Print standard, 1h item 4); systems of more than two
staves (below); spanning marks and beams; ledger lines.

## Hide tuplet numbers as engravers do

From EXPERIMENTS.md, "When real scores hide a tuplet's number".
`build_seq_dataset.hide_tuplet_numbers` today: one system in five with tuplets, every number hidden (half the time keeping the first), whatever the tuplet. Real
MuseScore scores choose per score (about three in four show all, a few hide all), and the
rest hide by place in a run of like groups (about half at the first, 85-89% from the fifth),
print again at a voice's first tuplet in a system and for a lone tuplet in a bar, and mostly
keep 5s and 7s printed. Rewrite the rule from those rates and rebuild the synthetic sets;
`unmarked` stays as the stress set. Metric: tuplet bars with a number hidden, false tuplet
tokens on plain notes; Polish 003. Once judged low priority (Seq2Seq reads OLiMPiC's real hidden
triplets at a group's first note 98.6% of the time, labels fed), but reading on its own (p) draws
the number on 55% of the groups whose print hides it (EXPERIMENTS.md, "How tuplets are misread").
Both figures rest on OLiMPiC's labels, which call many unnumbered groups printed (1d(i)): to be
measured again after the relabel (1h item 2). This is step 3c's second run, after the relabel.

## Next: Seq2Seq for systems of any number of staves (decided 2026-11-14)

Seq2Seq was chosen (2026-11-15); attention is to be explored so that systems of more than two
staves can be read. The meter stays off by default: on Polish it read worse ((m), 2026-11-15).

- **Built (2026-11-14, tests pass, not yet trained):**
  - `--interline-scale` (Seq2Seq, needs `--relative-rows` and `--staff-samples-only` for the
    positions): each system at staff scale (`seq.staff_data.at_interline`, about 17 px an
    interline), its height following its staves, batched by `collate_systems` (white below,
    unmasked); read the same way by `seq_pages.py` (the segmenter's interline) and through
    `seq_predict.reading_dataset` (one place now chooses every reader's dataset).
  - `--row-windows W` (with `--relative-rows`): the encoder attends within bands of W feature rows
    (8 rows is about a staff at staff scale), within the bands shifted by half, then down each
    column: three rotary-row layers (27.8M parameters against 26.0M). On the CPU at 512-1,024 px
    the CNN dominates and windows are not faster yet; their case at 3-4 staves is the structure,
    at 6 or more the cost.
- **Needs: training data of three staves.** The builders take two-staff piano parts only. Source:
  PDMX songs and duos (a voice or instrument part above a piano part), rendered as one system;
  check by eye (docs/TRAINING_DATA_CHECKS.md). Polish dev's 7 three-staff pages (about 91 for
  every model today) are the measure.
- **Then, at 50,000 steps, all Seq2Seq with `--meter-context` (`unmarked` stays at weight 1: at 3 it
  cost Polish 1.5, T6):**
  (a) today's architecture; (b) relative rows (T10); (c) `--interline-scale` on two-staff data;
  (d) (c) with `--row-windows 8`; (e) (c) or (d) with the three-staff data. Then the long run
  (about 100,000 steps: T7 and seq516 both stop gaining there on Polish).
- **Layout probe** (`runs/overnight_2026-11-14/layout_probe.py`): dev crops read with 25% white
  margin added above, below or both; a model reading by where things sit in its crop suffers.
  Run on the race arms and baseline seed 0; T4 and T10 when they land.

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

## Open questions

- Whether the worst Polish pages (096, 093, 110, 056) have staff positions from the segmenter
  that are off: a bad position reads the whole page badly, and would look like a crop problem.
- Tie and slur confusion (about 320 swaps on OLiMPiC dev, both ways) and arpeggios, tremolos,
  strong accents: frequent in SER, cheap in OMR-NED.
- Errors rise mildly along medium-length crops (5.2% to 8.2%): decoder drift or the right side
  of the page; not told apart.
- A clef change right after the key signature at a system's start (081 bars 13-15: treble on the
  lower staff missed, every note a 10th low, 153 of (p)'s cost; 1g). How often training crops
  hold a clef change in that place, by source, before it is called a reading problem.
- Why page 003's hidden tuplets are read by some seeds and not others (five runs at 60,000: 28.4,
  4.3, 12.9, 2.2, 17.7), and 096's by none: what differs between the two passages.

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

## The new pipeline, single voice first (from 2026-11-26; results in SEGMENTER.md)

Detector (`runs/analysis_2026-11-26/segmentation/`) feeding the counting assembler (`runs/analysis_2026-11-26/assembly/`), proven end to end on
single-voice bars before any multi-voice work (multi-voice deferred as its own project: voices right up to order ~85%, in order ~77% on
perfect symbols once the file-order leak was removed; MULTI_VOICE.md 2026-11-26).
1. In flight: `seg2` (detector retrained on corrected instance centres), then `seg3` (attribute heads: duration, dots, stem, accidental,
   grace, beamed). Then `assembly/detected_bars.py` on one-voice bars (true pitch per detected head), locked-in and lattice.
2. Pitch from the detector: staff position at each head, clef and key signature, accidentals carried through the bar.
3. Printed tuplet numbers (now in the "other" channel): detect and attach to their notes.
4. Arcs: the arc channel's endpoints attached to heads; tie or slur decided by pitch (neutral arcs).
5. Then degraded renders and scans; the finer onset grid (1/240 beat) where the literal reading does not cover it.
6. State at 2026-11-26 23:00 (SEGMENTER.md, the pipeline's own log from 2026-11-27): seg6 + bridge + grouper12, one-voice bars from pixels **90.9%** (dev renders; bar edges
   and meter still from the truth). Next, by bars lost: alterations (2.9%: double accidentals rare in training, accidentals carried
   within a bar), printed tuplets (1.8%: detect the number as a keypoint, attach to the beam group by geometry), durations (1.5%),
   heads invented or missed (2%). Then barlines and time signatures (not read yet), a MusicXML writer and OMR-NED --voicing.
7. State at 2026-11-27 09:45: OMR-NED --voicing on all of dev **6.98** (seg9), the reader 4.23; one-voice systems 5.43 (reader
   3.22). Open, by what they cost on one-voice systems:
   - Staves split into voices where a bar does not count out (23%): a missed barline, a beam group split by the mask. Grace heads
     (2026-11-27, 13:35): read by size in the counting, 6.98 -> 6.91 (true flags 6.87); seg10's grace weighting scored worse (7.16).
   - The counting's grace choice compares grace with "not there"; a sure chord at grace 0.12-0.19 that the counting drops becomes a
     grace note (samples_6801790_p3-s2). Measured (SEGMENTER.md, 14:00): dropped doubtful chords are 41 grace, 37 plain, 17
     nothing, and the grace probability does not sort them; at most 0.04 left (true flags 6.87). Low priority.
   - Chords by shared stem, not distance: two close grace notes (1.4 interlines apart) merge into one chord under CHORD_INTERLINES.
   - Bracketed tuplets over unbeamed notes (106 numbers on dev find no beam; song 5098732): attach a number to the notes under its
     bracket (the bracket is not detected yet).
   - Tuplet 9 (eight ninths; song 4985973): needs the finer onset grid and DIVISIONS divisible by 9.
   - Directions, dynamics, hairpins (about 25% of one-voice cost; the reader does not write them either).
   - Head size as a grouper feature (append-only; retrain, simulating sizes since training comes from symbolic files): the network
     could learn how small heads behave (before a full-size note, beamed among themselves). After the counting's grace choice is
     scored (2026-11-27: size ratio vs grace on seg9's mask, SEGMENTER.md).
