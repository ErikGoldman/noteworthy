# Experiment log

Benchmarks (all on scores the network never trained on):
- **verovio-100**: page 1 of the first 100 validation-split PDMX piano scores, rendered by Verovio
  (same engraver as training). `eval/synthetic_benchmark.py --count 100`
- **musescore-100**: same scores rendered by MuseScore 4 (different engraver and font).
  `--renderer musescore`
- Metric: note F1 on (measure, onset, pitch, duration). `eval/diagnose.py` aligns measures and
  breaks errors down by kind (onset, pitch, octave, ...).
- Night Album ("Sleepless", `eval/sleepless.gt`) is held out and not used for tuning.

## 2026-11-03

### prelim model (runs/prelim: 8k steps, ~1.7k pages, 42 channels)
| change | verovio-100 F1 | musescore-100 F1 |
|---|---|---|
| baseline | 0.794 | — |
| time-signature digit grouping overflow fix (every signature read as 0 → 4/4) | 0.786* | — |
| time/key signatures read per measure; touching digits split at middle line | 0.799 | 0.802 |

\*Correct signatures exposed scores whose 4/4 fallback had masked mid-system changes.

Findings:
- MuseScore ≈ Verovio: engraver change costs nothing measurable; errors are pipeline/model.
- Error mix (verovio-100, aligned accuracy 0.836): onset 1741, pitch 1213, missed 787,
  extra 506, octave 396.
- Labeling bugs found in training data: mid-system clef changes (SMuFL E07A–E07C, 14% of clefs),
  tuplet numbers and ottava lines were all labeled `other`. Fixed; added channels
  `tuplet_3`, `tuplet_other`, `ottava` (45 channels). v1 run aborted at 4k steps.
- Rests: the network fires rest_8/16/32 together on one eighth rest → duplicate items break
  rhythm chains (score 005).
- 4/2 time signature: prelim net can't tell the 2 (rare as denominator).
- Octave-transposing clefs (G8vb) unsupported (score 037).

Infrastructure:
- Dataset renderer ~6× faster (in-memory cairo surfaces, SVG parsed once per page).
- Datasets store laid-out SVGs; `train/relabel_dataset.py` regenerates masks after
  labeling changes without Verovio.

### pipeline fixes (prelim model, spot checks)
- Rival-kind suppression (rest_8/16/32 etc. firing on one symbol): of 6 spot-checked scores,
  4 improved (005 0.260→0.296, 045 0.426→0.434, 075 0.697→0.728, 084 0.828→0.847),
  063 unchanged, 021 0.368→0.344.
- Barlines accepted when they bridge two staves of the system even if only partly
  predicted (a missed barline shifted every later measure): 005 0.296→0.524.
- Clef changes now recorded at any position (MusicXML inline attributes); opening clefs no
  longer depend on the detected staff start.
- Dataset build: a few scores hang Verovio in C++ (SIGALRM cannot interrupt); the parent now
  stops waiting after 300 s instead of the whole build stalling at 11995/12000.

### v2 training (runs/v2)
- Data: data/synth_v2 (11995 pages, 45 channels, corrected clef-change labels, tuplet/ottava
  channels) + MUSCIMA ×20. 60k steps, batch 16, crop 384, lr 2e-3 one-cycle.
- ~100 crops/s on a quiet machine (vs 22 crops/s when the CPU was shared).
- Baseline after pipeline fixes, prelim model: **verovio-100 0.811, musescore-100 0.811**
  (from 0.799 / 0.802). Onset errors 1741 → 1328.
- v2 @10k steps (verovio-100): 0.803. 8va handled (score 008 first measures now exact,
  0.175 → 0.316); triplets and inline clef changes appear in the output.
- Semitone errors rose to 772 at 10k: stray clef_c specks on time-signature digits counted as
  a clef, which pushed the key-signature search window past the key accidentals of the
  first system. Fix: clef blobs must be ≥ 2 interlines tall (smallest real clef ≈ 2.4).
  Spot checks @10k: 033 0.63→1.0, 042 0.46→1.0, 007 0.47→0.97, 066 0.63→0.92, 047 0.81→1.0.
- Class frequencies (share of pages containing the class): ts_0 0%, tuplet_other 0.7%,
  ts_cut 0.7%, clef_c 0.8%, flag_32 1.7%, ts_common 2.7%, rest_32 3.2%, ottava 4.3%,
  double_flat 5.5%. Added `--balanced-crops` (crops centred on a uniformly chosen class
  present on the page) for the next run; in a smoke test it doubles rare-class crops.
- v2 @20k steps (with clef height filter): **verovio-100 0.872, musescore-100 0.852**.
  Plain pitch errors 1247 → 23; onset errors now dominate (1174 / 1413).
- Tuplets: tuplet_other (val F1 0.00 at every eval; 0.7% of pages) fires on 3s with mass
  equal to tuplet_3, so rival suppression dropped real triplets. Only tuplet_3 is extracted
  now (075 0.587→0.755, 083 0.573→0.787). A triplet beamed together with plain notes is
  the 3 notes centred under the number (075 → 0.79).
- Time signatures decoded under constraints: each glyph keeps per-digit probability mass and a
  number is the allowed value with the highest total (beats 1–32, beat types powers of two).
  063 (4/2, the 2 read as 3): 0.58 → 0.819. Remaining: 6 vs 9 near-ties at 20k (066).
- Found: Verovio sets music symbols inside text (the note of "♩ = 120") in the SMuFL font
  as text; with no such font installed cairo drew an empty box, so training never showed
  a tempo-mark note. MuseScore prints a real note there and the network reads it as one
  (069: spurious first note shifts every onset of the measure). Fix: omr/fonts.py extracts
  Verovio's embedded WOFF2 fonts into data/fonts and points fontconfig at them.
  relabel_dataset.py now rewrites images as well as masks; synth_v2 to be re-rasterized
  after the v2 run. (The verovio-100 benchmark renders still show the box; kept for
  comparability until re-baselined.)
- Rests carry a voice side (raised → upper voice, lowered → lower voice, by engraving
  convention), used with stem direction for polyphony detection and voice chains.
  Spot checks: 003 0.712→0.998, 086 0.697→0.848.
- v2 @20k with tuplet/time-signature/voice-side changes: **verovio-100 0.887 (from 0.872),
  musescore-100 0.861 (from 0.852)**. Onset errors 1174 → 902 (verovio).
- MuseScore draws ottava extensions as thin, sparse dashes; v2 only finds the "8", so the
  shift covered one note (088: 42 octave errors). Rasterization now varies the ottava dash
  pattern and stroke width per page (seeded from the page SVG, so relabeling reproduces
  it); C++ joins dashes across gaps up to 2 interlines.
- Key signatures validated by spelling: accidentals must follow the standard order
  (sharps F C G D A E B, flats B E A D G C F) at the clef's steps. Mid-system changes need an
  exact spelling or naturals cancelling exactly the current key (064 flipped -2/+1 every
  measure from note accidentals after barlines).
- A head in reach of several accidentals takes the nearest (a key-signature flat just before
  the first note used to override the note's own natural).
- Barlines with no note or rest before them (start-repeat after clef/key/time) no longer
  open an empty measure that shifted the whole page: 064 0.30 → 0.90.

### v2 final (runs/v2: 60k steps; val mean F1 0.712 @60k, best 0.721 @30k)
- model_last (60k), before the key fix below: **verovio-100 0.920**, musescore-100 0.856.
  The verovio jump (0.887 → 0.920) is mostly the opening-barline fix (whole-page measure
  shifts); semitone errors on musescore doubled (242 → 521).
- Cause: strict key spelling at system starts. MuseScore's flats (Leland) put the note
  reference a step off for this pipeline, so the ordered run stopped early (4 flats read
  as 2). System starts now count accidentals again; strict spelling is kept for
  mid-system changes only. MuseScore spot checks: 077 0.675→0.795, 099 0.771→0.922,
  059 0.770→0.919, 080 0.307→0.433.
- synth_v2 re-rasterized (fonts + ottava line styles); mask packing 8.3 s → 2.3 s per page.
- v3 started: fine-tune of v2 last.pt, 20k steps, lr 5e-4, --balanced-crops 0.5.
- **Root cause found for rare-class false positives.** v2 @60k vs @20k with the same binary:
  verovio-100 0.920 vs 0.921, onset errors 1346 vs 858. 30% of first time signatures were
  misread (6/8 → 9/8 or 5/8, 4/4 → 9/1 or 5/1). On a "6", ts_5, ts_6, ts_9, ts_common and
  ts_cut all fire with near-equal mass, though the labels never overlap. The soft Dice term
  was computed only for channels present in the batch, so rare channels were almost never
  penalized for false positives (BCE averaged over 45 channels × all pixels is too weak).
  This also explains tuplet_other on 3s and clef_c specks on digits. Fix: Dice over all
  channels (absent → 1 − 1/(mass+1)). v4 = fine-tune of v3 with the corrected loss.

### v3 (runs/v3: v2 + 20k fine-tune, balanced crops 0.5, re-rasterized data with fonts and
### ottava styles; old present-only Dice)
- **verovio-100 0.941, musescore-100 0.926** (v2 final: 0.920 / 0.856). MuseScore onset
  errors 1267 → 501.

### v4 (aborted at 10k): all-channel Dice over-corrected
- The 6 vanished entirely (ts_5/ts_6/ts_9 val F1 0.00; 6/8 read as 4/4): penalizing rare
  false positives made the network give up on confusable classes.

### v5 (running): exclusive-family softmax
- Mutually exclusive glyph families (heads, flags, accidentals, clefs, rests, time-signature
  glyphs, tuplet numbers) share a softmax with an implicit "none" class (omr/heads.py);
  Dice back to present channels only. ONNX now outputs probabilities (C++ no longer applies
  a sigmoid); old checkpoints re-export with plain sigmoids — v3 re-exported, outputs
  unchanged on spot checks. Fine-tune of v3, 20k steps, balanced crops 0.5.
- v5 @5k: val F1 ts_5 0.87, ts_6 0.86, ts_9 0.87 (v3: 0.70 / 0.35 / 0.28), tuplet_other
  0.35 (never above 0.09 before). Score 095 now reads 6/8 (v2/v3: 9/8 or 5/8).
- **v5 final (20k): verovio-100 0.947, musescore-100 0.928** (v3: 0.941 / 0.926); val mean F1
  0.796 (v3 0.740). Onset errors 782 → 625 (verovio), 501 → 466 (musescore).
  First-time-signature misreads 30/100 → 2/100 (verovio), 1/97 (musescore); the rest are
  cut time read as common time, which gives the same measure length.
- Mid-system key changes must cancel (with naturals) every accidental of the old key they
  drop, as engravers print them; a lone note accidental after a barline spelled a 1-sharp
  key (083 flipped 4 → 1 sharp mid-system). 083 0.785 → 0.834. All 5 genuine first-page key
  changes in verovio-100 still read (005's two measures late).
- v5 + key-change rule: **verovio-100 0.948, musescore-100 0.928** (aligned accuracy
  0.951 / 0.954). Remaining onset errors are now case-specific (triplet placement in 083,
  a chord split across two values in 034, column merging in 019), not one systematic cause.

## Summary of the session (2026-11-03/04)
| model + pipeline | verovio-100 | musescore-100 |
|---|---|---|
| prelim, start of session | 0.794 | — |
| prelim, pipeline fixes | 0.811 | 0.811 |
| v2 final | 0.920 | 0.856 |
| v3 | 0.941 | 0.926 |
| **v5 (current)** | **0.948** | **0.928** |

## 2026-11-04

### Night Album (held out), v5 + key-change rule
- **Note F1 0.992** (633 GT notes, 633 predicted); onset+pitch 0.998; 57/62 measures exact;
  all matched notes on the right staff. Pages 2-4 read in 45 s (8 threads).
- The 5 wrong measures: m0 one note an octave high (B4 for B3); m26, m41 a quarter read as
  an eighth; m43, m60 a long note given the wrong duration. Not investigated, so the
  score stays held out.
- At 633 notes this score can no longer separate models (5 errors); the PDMX benchmarks
  remain the development signal.

### Reproducible pipeline (`./reproduce.sh`)
- One command from a fresh clone: environment, downloads (md5-checked, ASAP pinned),
  score lists, render, MUSCIMA++ conversion, training, export, C++ build, benchmarks.
  Smoke configuration (64 pages, 300 steps) runs end to end in about 10 minutes.
- Recipe = base 60k steps from scratch + fine-tune 20k (lr 5e-4, balanced crops 0.5)
  with the current code. v5's own lineage differed (v2 sigmoid heads on pre-font-fix
  labels → v3 → v5 softmax heads), so a reproduced model will differ somewhat from v5.
- Regenerated PDMX lists are byte-identical; the ASAP list is now sorted (it was in
  filesystem order), which changes which scores the render samples.

### Held-out rule and deduplication (breaks comparability with earlier results)
- Held-out scores are now chosen by hash of file name + size (`train/omr/held_out.py`),
  not absolute path, so every checkout and data location holds out the same scores.
- Copies of held-out pieces are dropped from training (`train/omr/pieces.py`: equal
  distinctive title words, composers not contradicting): 228 of 20,872 listed scores
  (re-uploads and arrangements, e.g. several "Megalovania", Schubert D 899). Lieder
  benchmark candidates exclude any song with a copy in PDMX or ASAP.
- Consequence: v5 trained on 91 of the new verovio/musescore-100 scores, so v5 cannot be
  benchmarked on them. All numbers above are on the old split; the next reference is a
  fresh `./reproduce.sh` model. `data/synth_v2` was sampled from the old list
  (`data/render_scores_synth_v2.txt`) and should not be used for new held-out comparisons.
- Pipeline stages now check their own outputs instead of stamp files: a second
  `./reproduce.sh` downloads nothing, renders nothing, and `train.py` returns at once on a
  finished checkpoint. MuseScore is found via `$MUSESCORE` or PATH.

### Real scans: OLiMPiC (`eval/olimpic_benchmark.py`)
- OLiMPiC (ÚFAL, CC BY-SA): OpenScore Lieder piano accompaniments with the IMSLP scans
  they were transcribed from. Its release also ships the IMSLP page images, system boxes
  and a sample→page map, so both system crops and full pages are scored, all automated
  (replaces the manual IMSLP download plan; IMSLP blocks scripted downloads).
- Dev split, songs with any copy in PDMX/ASAP left out (780 of 1,438 systems; most
  Lieder songs are on PDMX). Test split held out like Night Album.
- v5, systems (658 crops, 36.5k notes): **F1 0.532**; right pitch in the right measure
  regardless of timing 0.875.
- v5, pages (48 songs, the voice staff and lyrics on the page, only annotated piano staves
  scored): **F1 0.565**; right pitch 0.884; 25 extra measures, none missed, so page
  layout holds up. Carrying the time signature across systems is worth +0.03 over crops.
- Error mix is timing: onset 4756, onset+duration 4049, duration 2744 vs missed 1982,
  extra 2345, semitone 1357. Worst songs are implied triplets (6474359: every pitch
  right, triplet eighths read as plain eighths once the "3" stops being printed) —
  the same top failure the OLiMPiC authors report for their end-to-end model.
- Synthetic-vs-real gap: 0.95 → 0.56. Next: implied tuplets (beam groups whose durations
  overfill the beat), then a scan-like augmentation check.
- Recognizer: several inputs are read as consecutive pages; `--layout` writes where each
  system's staves lie on the input pages (used to score only annotated staves).

### Implied tuplets (C++ `imply_tuplets`)
- An unmarked beam group of 3 or 6 equal plain values becomes a triplet when the staff
  overfills its measure and making all such groups triplets fills it exactly.
- v5, verovio-100: 0.937 → **0.938** (040 0.887 → 0.942, 058 0.901 → 0.956, nothing worse).
  Night Album unchanged (0.992). Worst OLiMPiC song 6474359: 0.104 → 0.18.
- A looser test (accept any fill ≥ the measure) catches more scans, where grace notes read
  as 32nds spoil the exact fill (6474359 system p3-s1 0.04 → 0.57), but verovio-100 drops
  to 0.932: on three interleaved voices (017, 0.715 → 0.338) the column timeline overfills
  with no tuplet and plain 16th groups were turned into triplets. Exact kept. The scan
  cases need grace notes recognized as such.
- Exact rule, rest of the A/B (v5): musescore-100 0.925 → 0.925 (tolerant 0.921); OLiMPiC
  dev pages 0.565 → **0.569** (tolerant 0.579: +0.01 on scans, but −0.005/−0.004 on the
  synthetic benchmarks from wrongly tripleted polyphony; exact kept).

### Zeus comparison (`scripts/compare_zeus.sh`, `eval/zeus_comparison.py`)
- Zeus (released model, CNN + BiLSTM encoder, attention LSTM decoder, LMX output) runs on
  the same OLiMPiC system crops; 1,438 dev crops in 86 s on CPU (SER 15.8%).
- Dev, 658 crops of songs without a copy in our training sources, our note F1:
  **Zeus 0.767 vs v5 0.532**; right pitch regardless of timing 0.902 vs 0.875. Zeus is
  better on 455 crops, v5 on 95. The gap is timing: implied triplets (Zeus reads
  6474359 perfectly), mid-song crops without a time signature (we assume 4/4 and place
  onsets by x over the wrong measure length), mixed 16th/32nd beaming.
- Zeus trained on synthetic renders of other Lieder songs (in-domain), we on PDMX.
- TEDn (the paper's metric, their code) is wired up for the test split; numbers pending a
  reference model. TEDn also counts stems, beams, slurs and articulations, which we do
  not output, so our note F1 is reported for both as well.

### Handwritten benchmark (`eval/handwritten_benchmark.py`, `eval/muscima_truth.py`)
- Goal: handwritten scores at about their real-world share, 5-10% of training pages;
  print remains the gate. MUSCIMA++ was 19% of the mix (140 pages x 20); now 100 pages x 9,
  about 7%.
- MUSCIMA++ splits (omr.muscima): writer-independent test set (20 pages, 7 writers seen
  nowhere else) held out like Night Album; writer-dependent test set (20 pages) is the
  handwritten dev set; both out of training (previously a 5% hash). All writers copied
  the same 20 pieces, so pieces always leak; only the handwriting is unseen.
- Ground truth from the MuNG graphs: pitch by mung2midi (ties dropped first; it rejects
  ties over three notes), durations from each head's links (its own duration inference
  fails on two-stem notes), measures from measure separators, onsets by chaining each
  staff left to right, or per stem direction. A measure is scored only when every staff
  fills the time signature (or, without one, the page's most common fill; pickups at the
  page's ends). 2,138 of 2,862 measures scored. The 7 copies of each piece agree at
  pairwise F1 0.946 on measures both score; the rest are one-note writer/annotation slips
  and a few pieces (05, 17, 18, 20: few or no separators/legible rhythm).
- v5 (which trained on all 140 pages, dev included, so optimistic): **dev F1 0.296**,
  right pitch timing aside 0.601, over 1,610 scored notes on 20 pages. Print is 0.94.

## 2026-11-04 (afternoon): system-crop transformer (train/seq, train_seq.py)
- Model: ResNet encoder (stride 32 rows x 16 columns, 384 channels) + 2 transformer
  encoder layers over the 2D grid (learned row + sinusoidal column positions) + 6-layer
  transformer decoder (d 384, 8 heads) emitting OLiMPiC's LMX tokens; 26M parameters.
  Height 256, greedy decoding. Augmentation: random vertical margins, rotation ±1°,
  horizontal scale 0.85-1.15, stroke weight, binarization, capture_degradation.
- Data: OLiMPiC synthetic (15k Lieder accompaniment systems, MuseScore renders; Zeus's
  training set), GrandStaff-LMX (41.6k piano excerpts, Verovio renders; images from
  grfia.dlsi.ua.es), and our own PDMX system crops (build_seq_dataset.py: two-staff
  parts cut into 2-6-measure systems with OLiMPiC's split_part_to_systems, rendered alone
  with Verovio under random fonts and engraving options, LMX by OLiMPiC's linearizer).
- Scored on OLiMPiC scanned dev crops (eval/seq_predict.py writes Zeus-layout
  predictions; note F1 by olimpic_benchmark.py --predictions on the 658 crops of songs
  without a PDMX/ASAP copy; SER over all 1,438).

### Smashcima first look (not yet used)
- smashcima 1.1.2 installs, but: its MUSCIMA++ v1.0 download URL (LINDAT) now returns an
  HTML page (the GitHub v1.0 release works); it needs OpenCV 4 contrib only (OpenCV 5
  changed findNonZero's shape; plain + contrib OpenCV together lose cv2.ximgproc).
- Renders a whole page per call (8-18 s on one core, even for one system). Picks a random
  writer from all 50 MUSCIMA++ writers, including our 7 test writers: its writer domain
  must be restricted to training writers.
- On an OLiMPiC system in 5 sharps it drew no key signature, so image and LMX disagree;
  usable as-is only for systems without key signatures. Parked behind the printed
  transformer experiments.

### State when paused (15:26, the user needed the PC)
- PDMX system crops: 67,361 systems from 20,644 training scores (data/seq_pdmx). Three
  scores hung inside Verovio and blocked the pool; the builder was stopped and the list
  written from the finished directories. TODO: a per-score watchdog like build_dataset.py's.
  Forked workers lose Verovio's fonts ("font resources are not available"): spawn.
- Run A (OLiMPiC synthetic x2 + GrandStaff, 80k steps planned): stopped at step 8,500;
  last checkpoint step 5,000, dev SER 46.4% on the first 300 scanned dev crops (Zeus on
  all dev: 15.8%). Resumes from runs/seq_a/last.pt. It ran at 125 samples/s alone and
  60-80 while the crop builder shared the CPU.
- Next: finish run A, score it against Zeus on the 658 clean dev crops (note F1, SER),
  then run B with the PDMX crops (monitored with --dev-samples data/olimpic_dev_clean.txt,
  since PDMX holds copies of other dev songs).

### Resumed (evening): run B first
- The per-score watchdog is in (d4c18f1). Run B started before run A, since it is the
  configuration the pipeline ships (scripts/train_seq.sh → runs/seq): synthetic x2 +
  GrandStaff + PDMX crops, 139,018 training samples, 80k steps, dev = the 658 clean dev
  crops. 123 samples/s, about 4.3 h. Run A (Zeus's training data only) stays the
  ablation, parked at step 5,000.
- Lost ~15 min: training crawled (100 steps in 9+ min) right after a side evaluation of
  run A on the GPU ran out of memory, until restarted from step 5,000. The cause was not
  established: memory spilling to shared system memory was a guess, never measured, and
  training later slowed again (52 s per 100 steps, step ~14,600) with no side job. Resuming
  also failed: the checkpoint's args held a Path, which torch.load's weights_only default
  rejects (fixed, 02ad620). Keep other GPU jobs off this 16 GB card during training.
- Run B step 5,000: dev SER 70.3% on the 658 clean crops (run A, step 5,000: 46.4% on
  the first 300 of all dev crops; not the same crops, so not comparable yet).

### ONNX export of the sequence model (export_seq_onnx.py, 57b632b)
- encoder.onnx + decoder.onnx (next-token logits from the whole prefix, no KV cache),
  contract in metadata (vocabulary, bos/eos, height, width multiple, input encoding).
  The TorchScript exporter froze the encoder's cell count into the attention reshapes;
  the dynamo exporter (onnxscript) keeps it dynamic. Greedy tokens equal PyTorch's on
  real crops (192 and 177 tokens).
- CPU speed without a KV cache: ~6 s per system (while training shared the CPU); a page
  of 6 systems would take ~40 s. A KV-cache decoder is needed before shipping in C++.
- Run B step 10,000: dev SER 28.6% on the 658 clean crops (from 70.3% at 5,000).

### WSL crash, 18:47: a scoring bug, not training
- Run B step 15,000: dev SER 21.0% on the 658 clean crops. Restarted there with a PyTorch
  memory cap (GPU_MEMORY_FRACTION 0.85); it ran at ~104 samples/s to step 18,200. The cap
  is an unproven remedy: any restart also restored speed for thousands of steps.
- Scoring Transcoda's handwritten pages took one Python to 43 GB (kernel log: global OOM,
  anon-rss 43,074,688 kB); WSL shut down at 18:49. Lost: steps 15,000-18,200.
- Cause: align_measures compared costs with == on a border computed as i * gap, which
  rounds differently from (i - 1) * gap + gap from i = 7. With few predicted measures the
  walk back left the table: an endless loop on w05_p011, IndexError on five other pages.
  Fixed (9179997), and those pages now score. The bug could also have mis-paired measures
  silently in earlier benchmarks, wherever 7+ leading ground-truth measures went unmatched.
- Lesson: run new scoring code under ulimit -v and timeout beside long jobs.

### Transcoda against ours (eval/transcoda_predict.py)
- btrkeks/transcoda-59M-zeroshot-v1 at b529f8a, its own venv, CPU, beam 3, no grammar
  constraint (the model card's headline setting): 17-49 s per printed page, ~90 s per
  handwritten page with training beside it. **kern to MusicXML by music21, scored by our
  note F1. Pages keep only what precedes the first break of **kern's spine rules.
- Control, 6 held-out Verovio pages: Transcoda F1 0.968, v5 0.982 (2,019 notes). The
  conversion and scoring work. Small, and Transcoda trained on PDMX and on Verovio renders,
  so this checks the path and ranks nothing.
- Handwritten dev, 20 pages, 1,610 notes: Transcoda **F1 0.031**, pitch aside from timing
  0.104. 7 pages give no scorable notes: all rests, grace-note loops, or invalid **kern.
  It never trained on handwriting; v5's 0.296 is on pages it trained on. Neither number
  says who reads handwriting better on unseen pages.
- Night Album, one run, numbers only (633 notes): v5 F1 0.992 by both scorers. Transcoda
  0.379 with measure alignment, 0.046 by evaluate.py's exact measure index. One piece, and
  its errors stay unread, so how much of the gap is the model and how much is joining
  its four pages into one score is unknown.
- Run B step 20,000: dev SER 18.0% on the 658 clean crops (21.0% at 15,000).
- Run B step 25,000: dev SER 12.7% on the 658 clean crops (18.0% at 20,000). Zeus's 15.8%
  is over all 1,438 dev crops, so not yet comparable.
- Run B step 30,000: dev SER 11.9% on the 658 clean crops (12.7% at 25,000).

### Scorecard (eval/scorecard.py): one row per kind of input, ranges by piece
- Benchmarks write results.json (per-item tallies with their piece); the scorecard gives
  F1 with a 95% range from resampling pieces, and with a baseline the change on the same
  resampled pieces. Held-out PDMX now has a dev (first 100, the pages developed against)
  and a test split (next 100 sharing no piece with them, not yet run).
- v5 on dev: rendered Verovio 0.938 [0.914, 0.958] (100 pieces); real scans, crops 0.537
  [0.464, 0.605] (48 songs); real scans, pages 0.569 [0.494, 0.642] (48 songs);
  handwriting 0.296 [0.214, 0.386] (20 pieces, trained on, so optimistic). Night Album 0.992
  is one piece and has no range. MuseScore 4 is not installed here: that row was not run.
- Crops read 0.537 where 0.532 was logged earlier: not explained yet.
- Zeus re-run on dev, scored the same way: crops F1 0.767 [0.699, 0.828], +0.230
  [+0.155, +0.318] over v5, reproducing the earlier 0.767. Zeus's SER on the 658 clean
  crops: 14.9% (15.8% on all dev), the like-for-like figure for run B's 11.9% at step
  30,000. Caveats: run B's best.pt is picked on these crops, and its SER drops gold tokens
  outside the vocabulary. Note F1 is the deciding number and comes when training ends.

### Mutopia as a source of non-Lieder print: prototype on 5 piano pieces
- Mutopia: at least 515 piano pieces (LilyPond, CC or public domain) with PDF and MIDI. 314
  single-file ones pass omr.pieces, but that filter is too loose for a test set: it
  passed Chopin's Prelude 14 and Beethoven Op. 49 No. 2 on title wording. A test set needs a
  stricter check, by composer and catalogue number.
- Truth from the MIDI (notes, durations, time signatures) plus \partial from the source,
  compared with v5 reading the PDF: bars equal on 4 of 5, off by one on the other; notes
  within 6; pitch in the right measure 0.955-1.000.
- F1 0.993 Chopin, 0.961 Beethoven, 0.879 Kumar, 0.661 Burgmuller, 0.236 Schumann. In the two
  worst, traced by hand, the errors are v5's: unmarked triplets read as eighths
  (Schumann, Kinderscenen 1), and 50 invented 1/6 durations in a piece with no tuplets
  (Burgmuller, Op. 100 No. 18). Not imply_tuplets: with that call disabled Burgmuller stays
  0.661, while Chopin's Prelude 14, all unmarked triplets, falls from 0.993 to 0.005, so the
  rule earns its place. Likely a fingering 3 read as a tuplet numeral: the source has one
  on the first note of such groups (r16 g-3 ( fis e)), 10 in all, against 12 measures with
  invented triplets. Consistent, not proven; no fix tried.
- MIDI repeats were not unrolled in these 5; other sources use \unfoldRepeats (see below).
- Run B step 35,000: dev SER 10.6% on the 658 clean crops (11.9% at 30,000; Zeus 14.9% on the same crops).
- Run B step 40,000: dev SER 10.8% on the 658 clean crops (10.6% at 35,000): first step without improvement.
- Run B step 45,000: dev SER 10.2% on the 658 clean crops (10.8% at 40,000).

### Mutopia benchmark (eval/mutopia_benchmark.py, "print, varied repertoire" row)
- Selection (select_mutopia.py, run once, list committed): composers absent from ASAP and
  GrandStaff, then a melody check against all 20,644 training scores (top-note interval
  8-grams; 10% shared with one score makes a copy). It flagged 15 of 43 candidates that
  title matching had passed, up to exact copies, including Burgmuller's Op. 100 No. 18.
- Two earlier scores (0.623, 0.624) were wrong and are void: the truth failed on unfolded
  repeats, cadenzas, "\partial8" without a space, mid-piece pickups, grace notes (they
  sound as notes and shift their neighbours) and bar-line-free scores. Sources with these
  are now rejected, from the source and MIDI only, plus any piece with onsets off a written
  grid. So the set tests no grace notes, free time or played-out repeats.
- Composers whose results were read stay in dev; test is only composers never looked at.
  Result: 10 dev pieces, 7 test pieces from 6 composers.
- v5 on dev: F1 0.646 [0.585, 0.774], 8,176 notes; pitch in the right measure 0.948. Bars
  agree within 4 on every piece. Timing is the gap: sampled by hand, Sousa's errors are v5's
  (eighth rests between 6/8 chords dropped, so later onsets shift). Rendered print at 0.938
  did not show this.

### Melody check of the OLiMPiC clean dev songs
- Staff by staff against all training scores. One real copy: Haydn's The Mermaid's Song
  (6472842), retitled in PDMX, 60% of its fragments, 32 crops. Now excluded: 626 crops, 47
  songs. Lower shares are mostly chance on repeated accompaniment figures (Brahms's
  Anklange "matched" a Minecraft parody), so 10% does not transfer from Mutopia here.
- v5 crops 0.536 [0.463, 0.607], pages 0.570 [0.493, 0.645]; Zeus crops 0.767 [0.693, 0.831];
  Zeus SER 15.15% on the 626. Run B's logged SER still covers the 658, Haydn included.
- The test split has not had this check.
- Run B step 50,000: dev SER 10.1% on the 658 crops (10.2% at 45,000).
- Run B step 55,000: dev SER 9.0% on the 658 crops (10.1% at 50,000).
- Run B step 60,000: dev SER 8.2% on the 658 crops (9.0% at 55,000).
- Run B step 65,000: dev SER 8.0% on the 658 crops (8.2% at 60,000).
- H3, stemless heads read as quarters: a whole note has no stem, and a LilyPond whole read as
  filled became a quarter. Any stemless head is now a whole. Mutopia dev 0.791 -> 0.799
  (Little Toy Lost 0.653 -> 0.881), no piece worse. Scan regression check pending.
- Real scans: crops are bimodal (80 above 0.9, 99 below 0.2). Songs with 30%+ tuplets, 3
  songs, 3,815 notes: F1 0.195, tuplet share 0.74 in truth, 0.07 in output. Rule misses them:
  a bass note plus five eighths under one beam is not a group of 3 or 6, and the long note
  breaks the timeline. Needs two voices under one beam: left alone, as the transformer
  would replace this code. Kumar's vase (atonal, 208 semitone errors) left alone too.
- Run B step 70,000: dev SER 8.2% on the 658 crops (8.0% at 65,000): levelling off.
- Run B step 75,000: dev SER 8.2% on the 658 crops: flat since 65,000.
- Run B done (80k steps; best.pt step 65,000, dev SER 8.0%, last 8.4%; SER 8.55% over all 1,438
  dev crops, Zeus 15.8%). **Note F1 on the 626 clean crops: 0.878 [0.822, 0.924]**: Zeus 0.767,
  v5 0.536; +0.111 [+0.074, +0.156] over Zeus, +0.343 [+0.275, +0.416] over v5.
- Lead holds on the 34 songs outside the melody check's printed top 14 (2 more at 10%+ were
  not printed): run B 0.880, Zeus 0.764, v5 0.585; +[0.070, 0.171]. Not explained by copies.
- H3 passes the full check: real scans crops +0.007, rendered print +0.003, handwriting -0.006
  (all in noise). H4, beams or flags outrank a head read as hollow (scan song 6499366: sixteenths
  read as halves): crops 0.544, +0.009 [0.000, +0.020]; Mutopia dev 0.803, +0.158 [+0.032, +0.312]
  over v5; rendered 0.941; handwriting 0.290.

### Sequence model on whole pages (eval/seq_pages.py)
- Layout from the recognizer finds systems; last two staves cropped, cut at the emptiest row
  towards each neighbour; transcribed; measures joined. A first 0.545 was void: layout
  coordinates are input pixels, debug pages are normalized, so crops were misplaced.
- Run B on Mutopia dev, no tuning for pages: F1 0.750 [0.549, 0.942], right pitch 0.920; 8 of 10
  pieces at 0.85+, Handel 1.000. Kumar's two pieces (5/4, 8/4, 12/4; a third of the notes):
  0.37, 0.42. +0.059 [-0.024, +0.163] over Transcoda; v5 with its fixes is 0.803, tuned here.
- H5, a model's backup falls short: on Kumar's 5/4 and 12/4 the left hand came after the right.
  99.55% of gold backups return to the measure start (7,708 of 7,743), so delinearize now
  forces that. Run B crops 0.878 -> 0.916 [0.871, 0.953], +0.038 [+0.023, +0.057], no retraining.
  The same rewind lifts Zeus 0.767 -> 0.803; run B's lead stands: +0.113 [+0.080, +0.155].
- Mistake found: build_seq_dataset read render_scores.txt whole, and that list keeps held-out
  scores. 3,325 of 67,392 crops (4.9%, 862 scores) were held out, so run B saw rendered-print
  benchmark pieces: its rendered row cannot be trusted. OLiMPiC and Mutopia unaffected (both
  screened against the full list). Builder fixed; a clean run needs training from scratch.
- Remaining run B error: median crop 0.982, 413 of 626 at 0.95+; four songs hold most of it,
  unmarked tuplets written as plain notes. H6: renders always print the number, so the model
  never learned tuplets without one. Testing: tuplet systems drawn with numbers hidden.
- Run B on OLiMPiC whole pages (layouts from v5's page run, rewind fix): **F1 0.867 [0.821,
  0.909]**, right pitch 0.945; +0.297 [+0.245, +0.345] over v5's 0.570. Crops 0.916, so the layout
  step costs about 0.05.
- Run B on Mutopia dev with the rewind: 0.843 [0.731, 0.946], Kumar 0.64, 0.66; +0.152 [+0.062,
  +0.242] over Transcoda's 0.691; +0.039 [-0.014, +0.083] over tuned v5. The rewind came from
  these pieces, so the Mutopia test split decides.

### Unmarked tuplets (H6, H7)

- Crop builder stalled for two hours: CairoError cannot be unpickled, so one reaching the pool
  killed its result thread. seq_tuplets: 10,491 crops of systems with tuplets, numbers hidden
  (first kept half the time). seq_pdmx lost its 3,325 held-out crops.
- H6 (renders always print the number, so train on crops without): run C, 25k steps from run
  B, tuplets at weight 2, dev SER 7.69%. Mostly refuted: crops 0.916, +0.001 [-0.007, +0.008];
  tuplet-token recall 0.743 to 0.760, precision 0.898 to 0.924. `6in4` stays 0 of 521 although
  the training data holds over 12,000. Crops flip all or nothing between runs (6474359/p8-s1
  went 1.000 to 0.000). Pages +0.024 [-0.001, +0.055], Mutopia +0.010 [+0.001, +0.016] may
  be extra training rather than tuplets: control run (same steps, no seq_tuplets) pending.
- The crops show why: pitches and beams are read perfectly, only the ratio is dropped; no
  number is printed, and 0 of 24 crops of 6801790 show a time signature. Only the bar's
  arithmetic tells.
- H7 (eval/lmx_tuplets.py, restore tuplets where a voice overfills and 3/6-note groups fill
  it exactly): first version F1-neutral, gains cancelled by one song (6982743: rest + three
  16ths, read as a triplet). Added: a tuplet starts on a multiple of its span; the bar is at
  least the longest voice without candidates. On 4,000 OLiMPiC training crops 4 correct ones
  change; 823 of 1,924 measures with stripped tuplets return. Measures where all voices are
  unmarked stay out of reach of a lone crop.
  Run C + H7 vs run C: crops 0.924, +0.008 [-0.000, +0.025]; pages 0.896, +0.005 [-0.008,
  +0.018]; Mutopia 0.851, -0.001 [-0.003, +0.000]. Tuplet recall 0.827, precision 0.925. The
  rules were tuned on dev crops; Mutopia, not tuned on, shows no gain. A narrow fix for one
  engraving habit, not a general one. Page rows rescored from saved LMX.

### Control, crop framing and reading selection (H8, H9)

- Control for H6: 25k steps from run B without seq_tuplets, dev SER 7.57%. Run C (with) beats
  it by +0.002 crops, +0.006 pages, +0.001 Mutopia, all inside noise. H6 refuted outright:
  run C's gains over run B came from more training. Only the tuplet repair (H7) is real.
- H8: page crops were tighter than OLiMPiC's, 1.53 against 2.06 times the system height at
  the median of 643 crops, so staves reached the model about 40% larger. White padding, run
  C + H7 on pages: 1.8 gives 0.909, 2.06 gives 0.915, 2.3 gives 0.914 (from 0.896); none
  clear of noise. Mutopia falls: -0.009, -0.008, -0.038. Padding is not uniformly good: 33
  songs rise and 12 fall, Traviata_08 loses 87 notes, 6011095 loses 248, while Kumar gains 48.
  Staff size at the input does not explain the split (Mutopia 10.7 px, OLiMPiC pages 11.0).
- H9: read each system padded and unpadded, keep the reading whose voices fill their bars
  (lmx_tuplets.bar_fill, no ground truth needed; padded wins ties). Failing reads break bars:
  6011095 falls from 1.00 to 0.38 on several systems when padded.
  vs unpadded: pages 0.925, +0.030 [+0.015, +0.051]; Mutopia 0.860, +0.009 [+0.001, +0.018].
  Four framings: 0.931 and 0.861 at twice the cost; not taken. Reproduced end to end.
  vs run B: pages +0.059 [+0.025, +0.099], Mutopia +0.018 [+0.001, +0.031]; crops +0.009
  [-0.004, +0.026]. Selection doubles inference. Pages now match the crops (0.924).

### OMR-NED on Transcoda's Polish benchmark (eval/omr_ned.py)

- Transcoda's own metric, on its own real-scan benchmark: btrkeks/polish-scores at 5542822,
  112 pages, 105 with two spines, evaluation only. Treated like Night Album: never trained or
  tuned on, numbers only. Their omr_ned.py runs unchanged, versions from their uv.lock.
- Its published gold cannot be scored as it stands: 34 of 112 pages score 100 against
  themselves (mean 30.36). The kern has no header or terminator, _ensure_kern_header sizes the
  terminator from the first line, these pages end with another spine count, and the strict
  gold parse then returns an empty score. Written out correctly, gold against itself is 0.00.
- Transcoda at b529f8a, beam 3, CPU, all 112 pages, no page failed to score:
  gold as published 65.50 (published: 63.97); terminated gold **51.30**. The 78 unaffected
  pages score 51.75 either way. So the published figure very likely carries the bug, and the
  model is about 14 points better than reported. 51.30 is the bar. The 1.53 left over is
  unexplained; the paper speaks of 102 scans, the file holds 112.
- Published gold MusicXML has no beams (357 of 419 differences on a page), so it differs from
  the kern by 9.44 and is not a fair target. Our MusicXML is compared directly with the gold
  kern: the beamed conversion of the gold scores 0.54 that way (median page 0).
- A first scoring of Transcoda gave 74.05 and 62.59: 31 pages had no prediction, after my
  MusicXML export crashed two shards behind an exit code of 0. Void.

- H10 (train on crops cut near the system at empty rows, so framing stops mattering): run D, as
  the control but for that. Dev SER 7.81% (control 7.57%). One read: crops 0.926, pages 0.896,
  Mutopia 0.861, each within noise of the control's. Two reads: pages 0.924, Mutopia 0.860,
  -0.002 [-0.010, +0.007] and -0.001 [-0.007, +0.005]. Two reads still give pages +0.028, so
  the training change does not replace them, and run C, run D and the control tie. Dropped.

- Synthetic plumbing test, 20 two-spine pages of verovio-synth-omr (not a result: its sources
  overlap our training): 8 pages came out empty. estimate_interline's global threshold loses
  pale staff lines, so the scale lands far off (0.26 to 1.0 where 1.9 is right) and the
  segmenter finds no staves. A threshold-free estimate from row autocorrelation did well on
  OLiMPiC's scans (2 of 171 pages off by over 5%) but not on these pale pages. Instead
  main.cpp retries pages with under two staves at fixed interlines, then sets the scale from
  the staves found. Plumbing 45.64 to 13.45, median about 2.5; one page still fails.

- **Run C + H7 + H9 on Polish, one run, numbers only: OMR-NED 37.24** (median 34.88), all 112
  pages output, none failed. Transcoda on the same gold: 51.30 (median 50.80). Paired, ours
  minus Transcoda: -14.06 [-18.51, -9.49], better on 78 of 112 pages. Against the gold as
  published, with its 34 broken pages at 100: 57.29 against 65.50.
  Three-spine pages (7), which we read only two staves of: 62.99 against 57.54.
- Transcoda's kern path gets a wrong terminator on its predictions too, and syntax fixes count
  as errors (102 of 112 pages), while our MusicXML has neither. Correct terminators: 51.28.
  Syntax penalty removed as well, kinder than its own metric: 48.72, still -11.48 [-15.89,
  -6.99], better on 75.
- Not settled: 120M variant unscored (60.7 published on the flawed gold; weights not on
  Hugging Face under the author's account). No check yet that Polish pieces are absent from
  GrandStaff or PDMX, which both systems trained on. 112 pages from one archive.
- Overlap of Polish with our training data: select_mutopia's melody check (8 intervals of the top
  notes, crops pooled by piece) against PDMX/ASAP render list, GrandStaff and OLiMPiC, 92,471
  files, 2,257 unparsed. Best share per page: median 0.03, max 0.20; none at 0.26, where copies
  began. 7 pages reach the 0.10 threshold; on the other 105, ours 37.91, Transcoda 52.02,
  -14.11 [-18.62, -9.28]. Overlap does not explain the lead. Musetrainer and OpenScore
  Quartets, which only Transcoda trained on, were not checked.
- SOTA checks: the 120M variant's weights are not public (no GitHub release, only the 59M
  checkpoint on Hugging Face), so it cannot be rescored. Legato is public but reports 86.73,
  far behind. Legato 2 appears in a January 2026 article; a search found no weights, and no
  OMR-NED figures. "M2-OMR" could not be found. PRAIG/SMB (Sheet Music Benchmark: 685 real
  scans, 469 pianoform, CC BY-NC) would be a far larger test, but is gated: manual approval
  under a person's own account. Its KernScores sources overlap GrandStaff, so it would need
  the melody check first.

### Toward a credible claim

- PDMX flags scores whose public license disagrees with the one in the file, and its authors
  recommend leaving them out. 2,896 of our 20,456 PDMX scores carry the flag, 7,278 of 64,067
  crops (11.4%). The builder now skips them, and the README overstated this. The clean
  retrain restarted on 56,789 PDMX crops. Run C and the U-Net model still contain them.
- Melody check on OLiMPiC test: 100 songs, best share max 0.195, 4 at 0.10, none at 0.26. The
  same script on dev finds the known copy at 0.81, so it can find copies. It also finds
  6654137 at 0.48, which had passed the metadata filter into the clean dev list and scores
  0.975 against 0.924: now excluded, leaving 46 songs. Dev numbers above include it.
- docs/EVALUATION_PROTOCOL.md: the final run's rules, written before it. The final model is
  last.pt, not best.pt: best.pt is selected on real scans, Transcoda claims no such selection.
- The gap to Transcoda's published Polish numbers is a constant: greedy 67.42 against 65.76
  (+1.66), beam 65.50 against 63.97 (+1.53), and beam gains 1.92 here, 1.79 in the paper. So the
  method reproduces, with something fixed differing, probably the page set (102 in the paper,
  112 in the file) or later gold curation. Corrected gold: greedy 54.09, beam 51.30. Beam stays
  the baseline, its best. One greedy shard hung in music21's conversion of a malformed
  prediction, which OMR-NED does not need: --kern-only.

### homr and Audiveris on Polish; copisteria found

Polish is a held-out benchmark: numbers only. Corrected gold, the same scorer and pages as ours.
Paired against run C (37.24), resampling pages:

| System | OMR-NED | Failed | Ours minus it | Ours better on |
|---|---|---|---|---|
| homr 0.7.0, defaults | 43.86 | 0 | -6.62 [-11.34, -2.07] | 70/112 |
| Transcoda 59M, beam 3 | 51.30 | 0 | -14.06 | 78/112 |
| Audiveris 5.11.0 | 63.60 | 4 | -26.35 [-32.10, -20.77] | 94/112 |

- Audiveris rejected the 1050-wide pages as staffless, so it reads them enlarged 2x. It split
  22 pages into movements; keeping only the first gave 64.65, joining them 63.60.
- homr's benchmark passes --no-title, which 0.7.0 does not list.
- homr's run slowed training from 280 to 50 steps a minute, even at nice 19 on separate cores:
  CPU baselines wait for training to end.
- Copisteria (github.com/kobimusic/copisteria at c685f28, copista-28m, defaults), found through
  homr's Benchmark.md, scored the same way: **26.74**, 0 failed, median 20.35. Ours minus it:
  +10.51 [+6.48, +14.60], ours better on 32/112. It beats run C, and the published 26.4 and 31.5
  bracket it. A SOTA claim on Polish is off: the clean model would need to gain over 10 points.
  It trains on rendered PDMX pages, like us, with no real scans or Polish listed.

### Copisteria on dev: is the Polish gap the metric or the data?

Dev, so errors may be read; eval/copisteria_dev.py, copista-28m, defaults, scored by our scorers.
Change is ours minus copisteria, resampling pieces.

| Dev set | Metric | Clean model | Run C | Copisteria | Clean's change |
|---|---|---|---|---|---|
| OLiMPiC crops, 46 songs | note F1 | 0.916 | 0.924 | 0.845 | +0.071 [+0.039, +0.104] |
| OLiMPiC crops, 46 songs | OMR-NED | 9.89 | not run | 25.10 | -15.21 [-20.14, -9.98] |
| Mutopia, 10 pieces | note F1 | 0.857 | 0.860 | 0.783 | +0.074 [-0.005, +0.146] |

- Same metric, same crops, and we lead, so OMR-NED alone does not explain Polish. The gap comes
  with the data or the page pipeline, which Polish's errors would show and may not be read.
- This does not offset Polish. The comparison favours us: we train on OLiMPiC's train split
  and its genre, tuned H5, H7 and H9 on these sets, and our MusicXML shares its gold's
  normalization. Copisteria reads a crop as a one-system page, without the neighbours its
  evidence model uses. Whole OLiMPiC pages were not run: its MusicXML does not locate the piano
  staves. Its right pitch is 0.924 on Mutopia, 0.917 on crops: its losses are largely timing.

### Polish dev half: where the gap is

Dev half only (eval/polish_split.txt; docs/EVALUATION_PROTOCOL.md). 56 pages, run C 36.86,
copisteria 25.21, gap 11.65; note F1 0.747 against 0.866, with 3,214 notes missed against 921.

- Crops were misplaced. seq_pages.page_scales infers a page's scale from staff heights; the
  recognizer's real factor differs (page 012: 2.22, inferred 2.07), and the error grows down
  the page, so lower systems lost their bottom staff. Scratch rerun with the true factor
  (debug page width over input width), no repo change yet:

| Pages | Before | Run C, true scale | Clean, true scale | Copisteria |
|---|---|---|---|---|
| Two staves, 49 | 33.13 | 25.67 | 26.99 | 25.65 |
| Three staves, 7 | 62.99 | 90.76 | 91.07 | 22.20 |
| All 56 | 36.86 | 33.80 | 35.00 | 25.21 |

- Two-staff pages tie copisteria, run C better on 26 of 49. Medians over all 56: 22.98, 19.26.
- Three-staff pages get worse: the crops now find the last two staves, as designed, where the
  drift had landed nearer the top two; the gold's order then favoured that. We read no third
  staff, and these 7 are the rest of the gap. All 7 fell in dev, so the sealed half has none.
- Page 026: one 6-staff system where the page has three, so measures are lost whichever crop.
  Not yet counted across pages.
- The 37.24 on all 112 pages carries this bug, as does anything else read through this path.

### Crop scale fixed in the pipeline

The recognizer now writes each system's true scale to layout.json and seq_pages reads it. A
layout without it fails loudly. Full rerun, replacing the scratch numbers above (the two differ
by up to 0.15 on Polish):

| Dev set | Before | Run C | Clean | Copisteria |
|---|---|---|---|---|
| Polish, two staves, 49 pages, OMR-NED | 33.13 (C) | 25.82 | 27.09 | 25.65 |
| Polish, three staves, 7 pages | 62.99 (C) | 90.76 | 91.07 | 22.20 |
| Polish, all 56 | 36.86 (C) | 33.93 | 35.09 | 25.21 |
| Mutopia, note F1 | 0.860 / 0.857 (C / clean) | 0.867 | 0.861 | 0.783 |
| Rendered, note F1 | 0.964 (clean) | 0.968 | 0.965 | not run |

- Clean against its old self: Mutopia +0.004 [+0.000, +0.015], rendered +0.001 [-0.001, +0.004].
  OLiMPiC pages crop at scale 1 and do not use this path.
- Clean against copisteria on Mutopia: +0.078 [+0.003, +0.148].
- Merged systems are rare: one 6-staff system in 56 pages (026), one 1-staff system (077).
  No special case added. All 26 three-staff systems are on the 7 three-staff pages.
- Sealed half untouched: no reading of those pages since the first look.

### Polish dev, two-staff pages after the crop fix: what remains

Clean model against copisteria, 49 pages. Note F1 over all notes 0.837 against 0.864.

- Semitone errors are the clearest difference: 744 against 251. Missed notes (807, 880), timing
  (about 1,017, 1,032) are level; extra notes 419 against 247.
- Few come from the first key: wrong on 6 of 49 pages, 117 of the 744. On some pages our systems
  disagree on the key (-4 and -3 on 051 and 087, 0 and 5 on 108 and 076), as each is read alone;
  how many semitone errors that explains is not measured. Hypothesis, untested: H11, one key
  per page unless a double bar changes it.
- The tie hides large swings both ways: 304 points of page gaps against us, 233 for us. Pages
  051 and 093 lose over 40 each; on 088, 003 and 037 copisteria loses over 40.

- H11 refuted, scratch only, nothing adopted. Each system's first key set to the page's majority
  (24 of 265 systems changed), clean model, 49 two-staff pages: OMR-NED 27.09 to 27.03, change
  -0.06 [-0.16, +0.02], but semitone errors rose from 744 to 907 and note F1 fell from 0.837 to
  0.827. Why they rose is not known; real key changes between systems would do it.

- Semitone errors with matching onset and duration, clean against copisteria, 49 two-staff
  pages: 519 against 225. No single cause: invented accidental 194 against 116, missed accidental
  162 against 67, both notes in the key (an E/F or B/C neighbour, so the notehead's line) 163
  against 42. Carry within a bar is small: 56 against 34 where the same pitch was right earlier
  in the bar, tie carry 21 against 8.
- We read sharp more often than flat, 336 against 183, most on flat keys: per 1,000 notes, up
  25.5 and down 11.7 on 26 flat-key pages; copisteria 8.2 and 5.4. So we tend to lose flats.
- So the delinearizer's carry rules are not the problem; it is the model's reading of small
  marks and line positions. Polish pages have about 9 pixels between staff lines; whether that
  low resolution is why is untested.

- Resolution, first check: no support, but a weak test. Staff spacing on the 49 pages runs only
  8.6 to 12.0 pixels, median 9.4. Rank correlation with the clean model's semitone rate 0.10
  [-0.21, +0.38]. By thirds, per 1,000 notes: 55.4, 28.7, 53.9, not a trend; copisteria 13.6, 7.7,
  24.4. All these pages are low resolution, so this cannot show that low resolution does not
  matter. Direct test, not run: blur OLiMPiC dev crops down to 9 pixels and compare.
- Direct resolution test: refuted. OLiMPiC dev crops, clean model, shrunk to Polish's scale (median
  height 836 to 310) and enlarged back: note F1 0.916 to 0.925, semitone errors 734 to 710 on 34,544
  notes. Blur alone does not make our accidentals fail. Polish's rate is about twice OLiMPiC's
  (47 against 21 per 1,000), so the cause is something else about those scans or engravings,
  which we did not train on. That the blurred crops scored higher is unexplained and untested.
- The first versions of these Polish F1s counted only outright misses in the denominator; the
  numbers above are corrected. Error counts and OMR-NED were not affected.

### Root cause of the semitone errors: tests so far (Polish dev, two-staff pages, clean model)

No retraining; all scratch. Decided with the user: the claim is two-staff piano, no new training
data until the cause is shown, sealed half and the authors' email wait.

Ruled out:
- Crowding: per 1,000 notes, 31 to 35 across chord sizes, flat across bar density, 37 and 30 by staff.
- Contrast: Polish ink is pale (1st percentile 69 against 0). Stretching it: semitone 744 to 737,
  OMR-NED -0.05 [-1.52, +1.65].
- Spacing: systems are narrower at model input (776 against 964 pixels). Widening 1.24x: 758,
  -0.24 [-1.77, +1.05]. Both together: 721, -0.96 [-2.61, +0.48], note F1 0.837 to 0.827.
- Rare keys: 5 flats or sharps are 7.2% of the mix, and OLiMPiC dev reads every key at 100%,
  including 55 crops at 5 and 35 at 6.
- Crop size and context, for key reading: 23 pages with 3 or more accidentals, 112 systems,
  correct keys nearly unchanged from ratio 1.6 to 2.6, tight, or the first 1 to 2.5 crop-heights only.

Found:
- 46% of matched semitone errors (239 of 519) come in runs of one pitch and direction within four
  bars; only 58 are shared with copisteria. They point at system-wide causes.
- Our key is wrong in 168 of 1,001 measures, copisteria's in 70. Those measures hold 152 of 495
  errors: 66 per 1,000 notes against 28 where the key is right. Key accuracy by accidentals:
  1: 0.89, 2: 0.97, 3: 0.85, 4: 0.92, 5: 0.33; copisteria 0.94, 1.00, 1.00, 1.00, 0.61. Gold checked
  by eye on pages 108 and 110: right. The 5-accidental figures rest on 7 pages.
- With the key right we still have 27.8 per 1,000 against copisteria's 12.6. Unexplained.

By elimination, what is left for keys is how these engravings look. That is not shown directly.
Proposed direct test: render fixed music in each font and read the key, which needs no Polish.

### OMR-NED by edit type, and why key signatures fail (Polish dev, 49 two-staff pages, clean model)

Edit cost summed over pages, before the margin below. Total 33,312 against copisteria's 32,042.
Against us: whole bars unmatched (delbar + insbar) 9,536 against 7,649; printed accidentals to
remove 557 against 124; notes inserted and deleted 4,155 against 3,689; other added marks 1,145
against 770. For us: beams 1,236 against 2,610; extra part 0 against 1,101; articulations 725
against 1,229. Ten pages hold 6,747 of our bar cost; on 051, 065, 026 and 093 copisteria pays
almost none. Why those bars fail to match is not known.

A missed key costs more than one symbol on OMR-NED after all: the model keeps a note's pitch and
writes a printed accidental on it instead. Pages 108 and 076 hold 200 of the 557.

Key signatures:
- Width refuted: squeezing crops to 0.7 leaves 5-accidental reads unchanged; binarizing too.
- The model does read the signature: blanking it gives 0 on 99 of 112 systems, so "0" means it
  saw nothing it recognized. Blanking the first 0.35 crop-heights kills Polish keys and leaves
  OLiMPiC's (75 of 80), so Polish signatures sit nearer the crop's left edge.
- Cause for 1 to 4 accidentals: crops trimmed too tightly at the left. White margin of 0.1
  crop-heights: 149 to 163 of 169 correct, 3 and 4 accidentals 75 of 75. More margin adds nothing.
- 5 accidentals unchanged, 12 of 37: a separate cause, unknown. Read as 0 or 6, stable under
  every transform tried.

End to end, scratch, not in the pipeline: OMR-NED 27.09 to 24.80, change -2.29 [-4.77, +0.30],
better on 26 pages, worse on 23; extra notes 419 to 285, missed 807 to 733, semitone 744 to 758,
note F1 0.837 to 0.848. Against copisteria's 25.65: -0.84 [-5.96, +4.14], medians 21.68 and 20.15.
Not yet checked on Mutopia or rendered pages.

### OMR-NED's bar locking

Why bars go unmatched: on page 042 the scorer reports 2,234 while editing each bar in place costs
644, so it is not finding the cheapest edit. Its bar pairs are not the cause (bar 2: edit 17,
delete and insert 87), and tuplets are not (unmatched at 5.8% of tuplet bars, 6.3% of others).
musicdiff first locks identical bars together with a Myers longest common subsequence, then aligns
only what lies between. Identical bars can lock to the wrong repeat, which forces everything
between to be deleted and inserted, so reading more bars exactly can raise the score.

Rescored with that step off, everything else unchanged, 49 two-staff pages (Audiveris 47):

| System | OMR-NED as published | Without locking | Median |
|---|---|---|---|
| Clean + left margin | 24.80 | 23.26 | 21.53 |
| Clean | 27.09 | 24.64 | 21.55 |
| Copisteria | 25.65 | 24.91 | 20.15 |
| homr | 44.38 | 44.24 | 41.08 |
| Audiveris | 69.14 | 68.62 | 74.88 |

- Margin's effect without locking: -1.38 [-2.67, -0.31], better on 28 of 49. Resolved, where the
  published scorer's noise left -2.29 [-4.77, +0.30].
- Against copisteria without locking: -1.65 [-6.54, +3.07], better on 25 of 49. Still a tie.
- Transcoda not rescored: its predictions are **kern, not yet run through this path.
- Locking is musicdiff's design, not a Transcoda change. The headline stays as published.

### Left margin in the pipeline

seq_pages adds 0.1 crop-heights of white on the left. Clean model, dev:

| Set | Before | After | Change |
|---|---|---|---|
| Mutopia, note F1 | 0.861 | 0.883 | +0.022 [+0.002, +0.047] |
| Rendered, note F1 | 0.965 | 0.970 | +0.005 [+0.000, +0.011] |
| OLiMPiC pages, note F1 | 0.925 | 0.924 | -0.001 [-0.011, +0.007] |
| Polish, two staves, OMR-NED | 27.09 | 24.99 | |

The first OLiMPiC run ended in a traceback that was not kept; a rerun passed. Cause unknown.
Scratch's 24.80 and the pipeline's 24.99 differ by the rounding of margins and a fresh layout pass.

Full edit cost, locking off, clean + margin against copisteria, 49 two-staff pages. Rows sum to
the scorer's totals, 29,002 and 31,178. Earlier note costs in this log are void: a note edit keeps
its cost in the fourth field, then its index in the chord, and I read the index.

| Category | Clean | Copisteria | Difference |
|---|---|---|---|
| Notes and rests missing or extra | 17,227 (59%) | 15,676 (50%) | +1,551 |
| Whole bars | 5,096 (18%) | 6,384 (20%) | -1,288 |
| Other marks | 1,796 | 2,138 | -342 |
| Beams | 1,647 | 2,793 | -1,146 |
| Articulations | 1,204 | 1,237 | -33 |
| Tuplets | 540 | 546 | -6 |
| Accidentals | 454 | 237 | +217 |
| Grace notes | 408 | 492 | -84 |
| Part names | 245 | 258 | -13 |
| Ties | 213 | 125 | +88 |
| Pitch, heads, dots | 111 | 133 | -22 |
| Whole parts | 0 | 1,107 | -1,107 |
| Expressions | 61 | 52 | +9 |

Copisteria collapses on 037, 003, 071, 088: 5,697 against our 1,177. On the other 45 pages it leads,
25,481 against 27,825, and on notes 11,273 against 16,594. Those note edits, grace notes aside:

| Kind, 45 pages | Clean | Copisteria |
|---|---|---|
| Gold note with no counterpart | 5,385 | 5,153 |
| Our note with no counterpart | 3,138 | 2,520 |
| Right pitch, moved onset | 3,676 | 1,689 |
| Wrong pitch, right onset | 3,496 | 1,368 |

- Wrong pitch: 369 of 533 of our cases are one staff step off, against 53 of 228: noteheads a line
  or space away, roughly 2,400 of cost. The largest single difference found.
- Moved onset: mostly a quarter to three-quarters of a beat, 287 shifts against 90. In bars with an
  onset error, later onsets are wrong 44% of the time against 32%: a modest cascade.
- Tilt: median 0.4 degrees against OLiMPiC's 0.2; 64% of crops at 0.3 or more against 34%.
- Why noteheads are a step off is unknown. Encoder grid: 8 rows, 32 pixels each, about 8 pixels
  between staff lines, so a staff fits in about one row.

### Notehead errors: what causes them (Polish dev, clean + margin)

Examples first: left-hand chords on ledger lines far above the bass staff; an identical chord in the
same bar reads right, then a step off. 57 of 68 multi-note events shift together.
- Tilt: deskewing crops, one-step errors 369 to 349, OMR-NED 24.99 to 24.28. Not the main cause.
  Training already rotates by up to 1 degree.
- Ledger lines: step errors per 1,000 notes rise from 14 to 20 in the staff to 40 to 150 outside it;
  copisteria stays near 4 to 27. On OLiMPiC dev too: bass, three ledger lines down, 107 against 12.
  So it is general, not Polish.
- Rarity: refuted, ledger notes are common in every training set.
- Longer training: 12,000 more steps at the same settings, OMR-NED 25.01, step errors 382. No change.
- Tight crops: 391. Weak test, since the model never trained on them and the staves hardly grow.
- Pure rhythm errors are rare: only 51 bar-staves have right pitches at wrong onsets.

### Notehead errors: input pixels are the cause (Polish dev, 49 two-staff pages)

All fine-tuned from clean, 288,000 samples each, except that h640 follows h512.

| Run | Input height, rows | OLiMPiC crops | Mutopia | OMR-NED | One-step | Wrong pitch | Moved |
|---|---|---|---|---|---|---|---|
| ctrl | 256, 8 | 0.923 | 0.886 | 25.01 | 382 | 3,871 | 4,314 |
| r16 | 256, 16 | 0.920 | 0.875 | 25.35 | 352 | 3,668 | 4,048 |
| h384 | 384, 12 | 0.922 | 0.885 | 23.21 | 285 | 3,260 | 3,458 |
| h512 | 512, 16 | 0.932 | 0.882 | 22.87 | 201 | 2,799 | 3,618 |

- More rows on the same pixels do little; more pixels do. Dose response on one-step errors.
- Clean renders read at 256 show no ledger effect: 1.8 per 1,000 outside the staff, 2.2 inside, on
  224 OLiMPiC dev systems; scans of those pieces 32 and 9.8, on all dev systems. The limit is
  resolution on old engravings, not resolution alone.
- Refuted: short ledger lines. Verovio's shortest and thinnest, 4.8 against 2.6 per 1,000 (120 systems).
- Errors concentrate in pieces: 6011095 alone has 160 of them, dense chord stacks on old plates.
- h512 against ctrl: -2.15 [-4.76, -0.07]; against copisteria -2.78 [-7.99, +2.12]; against h384
  -0.35 [-1.96, +0.99]. Without bar locking: 21.93, 21.62 (h384), 24.39 (ctrl), 24.91 (copisteria).
- Note edits, 45 pages, h512 (clean, copisteria): gold unmatched 5,267 (5,385, 5,153); ours unmatched
  2,795 (3,138, 2,520); moved 3,618 (3,676, 1,689); wrong pitch 2,799 (3,496, 1,368).

### Right pitch, wrong time: beam thickness (Polish dev, h512)

93% of this cost sits in bars that do not add up to the page's usual bar, and five pages hold over
half. Page 051 is hand-copied: single beams as thick as a printed double, read as 16ths. Causal test,
60 beam-heavy OLiMPiC dev systems drawn by Verovio with beam polygons 2.2 times thicker: eighths read
as 16ths 0 to 1,317 of 2,016; SER 2.7% to 25.6%. The second-choice duration is no rescue: label
smoothing saturates probabilities, and only about 10% of durations have a contender.

### Tuplet marks that run on, and gold the parser damages (Polish dev, b512)

- `imply_tuplets` is not the cause of the triplet errors: without it, OMR-NED 23.21 against 22.96.
- The model marks plain notes before a triplet passage as triplets, so the voice falls short. Clearing
  marks from a voice's first or last notes where that fills the bar exactly and leaves whole triplets:
  33 voices, 9 pages all better, 22.96 to 22.44 on saved reads.
- 7% of voices still miss the bar afterwards.
- Published gold: 8 merges on 6 open pages join voices of different staves. music21 then loses notes:
  15,534 of 16,149 parsed; 16,045 after moving the merges. Against repaired gold: ours 20.22,
  copisteria 23.49, -3.26 [-8.60, +1.68].

### Thick beams and round heads in training (Polish dev, from h512)

| Run | SER | Crops | Mutopia | OMR-NED | One-step | Wrong pitch | Moved |
|---|---|---|---|---|---|---|---|
| h512 | 0.0778 | 0.932 | 0.882 | 22.87 | 201 | 2,799 | 3,618 |
| b512, thick beams | 0.0744 | 0.932 | 0.887 | 22.96 | 200 | 2,928 | 3,456 |
| b512 with tuplet repair | same | 0.932 | 0.887 | 22.40 | 210 | 2,946 | 2,485 |
| c512, thick beams and round heads, repair | 0.0741 | 0.937 | 0.885 | 22.49 | 222 | 2,836 | 2,950 |

- b512 reads the 2.2-times beams at 2.6% SER, and normal beams at 2.82% against 2.71%.
- Round heads: SER on round-head renders about 6.0% to 2.95% (40 and 60 systems, so a rough figure).
- c512 against b512t: +0.09 [-1.23, +1.30], no overall change. It gains on 093, 051 and 091, and loses
  on 010, 096, 083 and 047. Bar locking on those pages is unchecked, and the rise in moved cost is
  unexplained.
- 32nds rose from 360 to 382 against gold 320, on pages 091, 055 and 057: thick double beams nearly
  touch. A cap on stacked beams is untested.

### What wrong pitch is made of (c512, 29 bar-aligned pages, 9,218 heads; copisteria in brackets)

Exact 7,166 (7,386); onset absent 711 (730); accidental 250 (200); one step 194 extra or lost and 86
moved (199, 89); two steps 95 and 67 (87, 63); octave 152 and 100 (142, 80); beyond an octave 69 and
166 (52, 141). Earlier counts that said most of it was not one-step paired the wrong heads in chords.

- Refuted, musical prior: in chords, ours is more consonant 36 times, gold 37, equal 83.
- Octaves come in runs: 123 of 138 heads sit in 27 bars. On page 023 `emptiest_row` cuts off the `8-----`
  line, and when a crop keeps it the model still ignores it: the dotted style is unlike Verovio's, and
  only 168 of 4,000 OLiMPiC crops have any ottava.

### Open: key signatures are not one symbol

The model writes one `key:fifths` token per key signature, for both staves, with no sense of the single
accidentals. Evidence that it matches a remembered shape: moving one sharp of five (A sharp to the top
line of the bass staff, pages 076 and 108) makes it read three at 0.87, with all five still there.

Cancelling naturals break the idea of one shape per key. What is printed at a key change depends on the
old key as well as the new one, so there are about 15 x 15 blocks, not 15, and styles differ:
- Naturals, then the new key in full: the new key can be read off and the naturals ignored.
- All naturals: the new key is C.
- Going down within sharps or flats (4 sharps to 2), some editions print only the naturals for what is
  dropped. The new key is then the old key minus the naturals, and a crop of that system alone cannot tell
  what it is. It needs the key in force, so it needs state across systems, which a system-by-system
  reader does not have.
- The block can sit at the end of a system, as a courtesy, with the next system printing only the new key.

Unknown: how often each occurs in our pages, whether the real changes we read correctly (012, 017, 022, 041,
065) printed naturals, and whether Verovio draws naturals at key changes in our training crops.

Other variants to check: doubled accidentals (a plain count fails), other octave placements, signature only
on the first line, C clefs. Not representable in LMX: a different key per staff, non-standard signatures.
Out of scope for now, and a limit on any claim of general piano coverage.

Possible directions: read accidentals one by one with the key decoded from them and the key in force, or
pass the key in force from system to system. A per-staff check from the detector could flag disagreement.

### Ottavas, segnos and old key layouts (Polish dev, from k512)

Whole bars an octave off had three causes. A segno read as an `8`: erasing it alone returns pages 049 and 091 to gold. A short `8...` line held to the end of the system (087). A printed sign ignored (023).
OLiMPiC's LMX drops the sign and keeps the sounding pitch, so the model had to add an octave silently and hold it. Labels now give the printed pitch, with a token on each shifted note (seq.ottava).

Bass-clef 5-sharp signatures on 076 and 108 put A sharp on the top line. Each staff alone: treble reads 5 at about 0.9, bass reads 3 at about 0.87, and together a low-confidence 6 or 3. Tight spacing was refuted (041).

o512, 8,000 steps from k512 with the token, marks and old-style sharps: those failures are gone, wrong pitch 2,551 to 2,125. Overall not distinguishable from k512 without page 026: locked +0.74 [-0.84, +2.61], unlocked +97 [-1,520, +1,679].
New failure: token recall is poor after a short fine-tune (291 tokens for 510 shifted notes on OLiMPiC dev crops with signs; none on 023 or 110), and a missed token now means an octave low.

### Vertical positioning, tested without training (k512)

- 16-pixel rows refuted: r512 against k512, one-step 199 / 194, OMR-NED 23.07 / 22.09, and 2.5 times slower.
- Staff geometry as a correction: refuted with today's detector. In 114 one-step bars it is nearer gold 33 times, nearer our wrong reading 59; it misplaces 489 heads in bars we read correctly.
- Straightening staves: 23.28, one-step 193. Warp is not the cause. Five-way voting: 22.06, one-step 190, at 5 times the cost.

### Where OMR-NED's cost comes from (k512, repaired gold, unlocked, 21,373)

OMR-NED compares step, octave and printed accidental: a wrong key is one small edit, and the notes it makes sound wrong are free.
- Notes on the other staff: 1,974 of 6,090 unmatched. A detector check of those heads sides with us 131 to 8. Gold's spines often record hands; published kern and MusicXML agree with each other, not with the print.
- Bars, 2,449: merged systems 377 (fixed, page 026 45.99 to 7.81, piano_staff_pairs); staff blank in print about 620; gold bars not on the page about 230 (038); gold parse damage 260 (108); ottava 182; about 780 unexplained.
- Beams: gold gives 16ths one beam level where print has two. Whether this explains all 1,684 is unproven.

### Polish gold: what the review found (dev, k512 unless stated)

- The scorer reads kern with converter21, registered by the authors' metric, not music21's own
  reader. The two give different notes, beams and ottavas for one file. Checks of gold must load
  the metric first (eval/check_gold.py). Published gold keeps 40,084 of 40,202 notes under it.
- Silent staff swaps: the staff holding two voices changes at a barline with no spine change.
  Six pages: Transcoda 59.02 to 47.47, Copisteria 38.44 to 16.94, k512 37.69 to 16.16.
- Beam groups left open: L with no J, 145 on dev, and the parser drops the group's beams. Closed
  mechanically, 49 pages: k512 19.45 to 18.05, Copisteria 23.01 to 21.92, Transcoda 49.99 to
  49.43. Beam edits 1,577 to 402; note and bar cost fell too, 108 by 21 points, not yet explained.
- Notes filed by hand, drawn on the other staff: Print standard only. Four pages: k512 33.98 to
  24.37, Copisteria 32.38 to 22.70, Transcoda 59.95 to 53.41.
- Ottavas: gold has none. converter21 reads *8va, so inserted lines are enough. On a bar of 076:
  right sign 0, missed sign 2, sounding pitch with no sign 62.

### Retrain seq512 (192,000 steps, ottava tokens, marks, P4-P7 output), 2026-11-07

Dev SER 0.0749 at the last step (best). Polish dev, 49 two-staff pages, all systems on the same gold;
k512 and o512 with P4-P7, Copisteria with P5/P6; paired ranges are seq512 minus the other.

| System | Crops F1 | Mutopia F1 | Corrected | Print standard |
|---|---|---|---|---|
| seq512 | 0.936 | 0.878 | 15.32 | 12.04 |
| o512 | | | 16.17 (-0.85 [-3.00, +1.03]) | 12.26 (-0.21 [-1.38, +1.03]) |
| k512 | 0.933 (+0.003 [-0.010, +0.014]) | 0.887 (-0.009 [-0.048, +0.016]) | 16.35 (-1.03 [-3.06, +0.68]) | 13.71 (-1.67 [-3.71, +0.05]) |
| Copisteria | | | 21.25 (-5.93 [-10.62, -1.83]) | 18.62 (-6.58 [-11.20, -2.39]) |
| Transcoda | | | 49.39 (-34.07) | 49.34 (-37.30) |

- No measurable change against k512 or o512 on any row; most of the gain on k512 is page 026 (-35),
  which o512 already fixed. Locked scores; unlocked not yet run.
- As published, fixed: the cross-format path parsed **kern without the header line the authors add
  (`_ensure_kern_header`); published gold and Transcoda's output have none, and the parser returned an
  empty score that scored 100. Now parsed as theirs: seq512 43.52, o512 44.31, k512 44.45, Copisteria
  45.48, Transcoda 65.63 (kern to kern, unchanged); 14 pages score 100 for every system.
  The same bug made `--ambiguous-marks` score Transcoda 100 everywhere; with the fix, 49.34 with or
  without the flag. Corrected unchanged (15.32): its gold has headers.
- First real `<octave-shift>` output: shifts on 083, 076, 087 (gold has ottavas there) and 049
  (gold has none: to check against the image). None on 023.

### Bars on ottava pages, seq512 (unlocked, Corrected gold)

seq512 against k512 unlocked: 16,946 against 17,262. Bars cost rose (delbar 559 against 346, insbar
1,589 against 1,545), all on 110, 083, 076: the pages with ottavas. Three causes, each tested:
- Scoring convention: Corrected gold folds ottavas into pitch, and a MusicXML `<octave-shift>` is read
  by the scorer as moving its notes, so a correctly drawn sign costs the whole passage (083: 20.9 with
  the sign, 12.3 with the same output's signs removed). Removing all signs: Corrected 15.32 to 15.10,
  Print 12.04 to 12.34. Per page, the better of the two, as Print standard already allows: Corrected
  15.04, Print 12.01. 087 goes the other way under Corrected (22.0 signed, 25.0 folded): its gold
  keeps printed pitch at some signs.
- Missed signs: 110 has `8` with a dotted line, over the lower staff in treble clef as well as the
  upper. Training crops draw only Verovio's `8va` with dashed lines, 8va on the upper staff and 8vb
  under the lower. No tokens on 110 or 023; k512, trained on sounding labels, got 110 right.
- False sign: 049 bar 3 of the last system, from a long plain line between the staves (no sign in
  the print).
Tuplets on 096 (instuplet 34 against 4): the page has no time signature and no printed 3s; gold has
triplets throughout, seq512 writes fewer than k512 (53 groups against 61, gold about 86). Ambiguous
from the print; not pursued.

### Ottava sign styles in training crops (q512: 8,000 steps from seq512)

`build_seq_dataset.py --marks` now also draws `8` alone (Verovio's octaveAlternativeSymbols), dotted
lines (round caps), varied line thickness, and 8va above the lower staff. 29,069 crops in
data/seq3/marks replace data/seq2/marks in the mix; batch 6, lr 1e-4, as the earlier fine-tunes.
- 110: 0 tokens to 25, on the right bars of both staves. Folded and scored on Corrected, 110 is
  16.88 against seq512's 22.75 (k512 about 18). The style was the cause.
- 023: still no tokens. 049: the false sign stays (5 tokens); its score improves (10.2 to 6.9) for
  other reasons.
- Overall not better: dev SER 0.0776 against 0.0749; Polish Corrected 16.37, +1.05 [-0.41, +2.81];
  Print 12.43, +0.39 [-0.78, +1.67]; Mutopia 0.881 against 0.878. 065 (handwritten) +32.9.
  A short fine-tune at a small batch costs more than it buys; the styles belong in the next full run.
- 110's Print gold has no `*8va` yet, so a correct sign there is charged as on Corrected.

### Beams lost by Print standard's staff moves (gold bug)

Print standard ranks beams third (editbeam 690 against 431 on Corrected), all on the pages with
staff moves: 038 0 to 75, 062 13 to 80, 047 5 to 52, 067 6 to 49, 057 0 to 28. `divided` dropped
every moved note's beam marks, meant for beams the move splits across the staves; most moves take
whole beam groups. Now a group keeps its beams when all its fields go the same way, whole
(`beams_kept`). Print standard, 49 pages: seq512 12.04 to 11.81, k512 13.71 to 13.51, Copisteria
18.62 to 18.44, Transcoda 49.34 to 49.23; every system gains on every move page (038: seq512 16.5 to
11.7). check_gold: 0 failed.

### Printed rests that the print does not have (Print standard's staff moves)

After the beam fix, bar insertions led on the move pages (038 insbar 139). A move filled both gaps
with plain rests: the vacated staff and the new voice. The print draws neither (checked on 038, 062,
047, 067; 012 and 058 are recorded as "staff blank"), so the rests are now `ryy`, not drawn, which the
scorer ignores (`hidden_rest_like`). The seven move pages, seq512 12.92 to 7.43 (038 11.7 to 1.8), k512
17.49 to 12.49, Copisteria 16.13 to 11.00. Print standard, 49 pages, with both fixes:
seq512 11.03, o512 11.31 (-0.28 [-1.49, +0.98]), k512 12.80 (-1.77 [-3.80, +0.03]), Copisteria 17.71
(-6.68 [-11.49, -2.57]), Transcoda 48.95. No sealed page has a move. This is P8 for moves only; the
published gold's own padding rests (096) are still unreviewed.

### Published gold's padding rests (P8), first page: 096

New override `hide_rests {"last_line"}` (Print standard): rests in a range become `ryy`. On 096 the
print draws no rest in bars 6-13 (checked on the image); bars 1-5 and 14-16 have printed rests and
stay. 096: seq512 33.45 to 31.27, k512 19.10 to 16.48, Copisteria 16.61 to 13.90, Transcoda 78.57 to
77.78. Other pages not reviewed: each range needs the image. Separately, seq512 is 15 points behind
k512 on 096 (tuplets and ties, see the unlocked ranking); not investigated.

### seq512 against k512 on 096 (31 against 16)

The page continues a piece in 3/4 with triplet eighths throughout, and prints neither a time
signature nor any 3. Read as plain eighths, many bars fill 4/4 exactly (bar 1: rest, three eighths and
a half; quarter and six eighths), so `likely_bar` votes 4 and no tuplet can be implied. Tested: with
the bar forced to 3, no measure of either model's reading fills in every voice, because gold's
triplet groups often start with a rest or are beamed in twos, which `tuplet_candidates` (beam groups
of 3 or 6) does not see. k512 is ahead because it writes 3in2 itself more often (61 groups against
53, gold about 86). Not fixable at the page: the meter is on the previous page. Ideas, untested:
unmarked-tuplet training crops with rests in the groups (seq512's crops have no --unmarked-tuplets
set); a page-level meter carried from the previous page, which the benchmark does not provide.
- 030 bar 8 (print: treble staff blank, all on the bass staff): move_down added. seq512 10.68 to 9.95,
  k512 13.61 to 12.83, Copisteria 17.52 to 17.50. Bar 7 is the same but its upper staff is two
  columns, which move_down cannot take yet.
- 030 bar 7: new override `staff_down {"last_line", "lower_columns"}` moves every upper column to
  new lower voices (the lower staff split once per column, merged after) and leaves hidden rests
  above. 030: seq512 9.95 to 8.25, k512 12.83 to 11.13, Copisteria 17.50 to 17.32. check_gold: 0
  failed. A mid-spine `*staff2` does not do this: converter21 keeps the notes on their spine's staff.

### Crop boundaries between systems (seq_pages.py), from the 023 missed ottava

023's `8.....` line sits about 7 interlines above its staff. `crop_system` cut each system at the
emptiest row nearest the middle of its 7-interline reach, so the sign was cut off from every crop at
both heights: the model never saw it. Now, between two systems, the cut aims at the middle of the
whole gap (falls back to the reach's middle at a page edge). The 023 crop now holds the sign.
seq512, 49 dev pages: Corrected 15.32 to 14.62 (-0.70 [-2.27, +1.00]; 042 +27.8, the page whose
locked score swings), Print 10.98 to 9.33 (-1.65 [-2.87, -0.58]; 32 pages better, 13 worse). Gains:
093 -18, 037 -12, 081 -11. Losses: 017 +7.6 (34 ties written against gold's 3), 110 +4.3 (its sign
now seen and drawn: gold Print has no `*8va` there yet). 023 still gets no ottava token with the sign
in view; it scores 3.11 on Print, so its pitches already sound. q512 with the new crops: 15.05 and
10.49, still behind seq512.

### Ties that join no same pitch (page_musicxml.mend_ties, P9)

017's new false ties were the model tying a grace note to the different main note its slur leads
to (D5 grace to C5, with the slur written as well). Elsewhere it leaves out a tie's stop with the
same pitch in the next chord (093). Rule: each tie joins the same pitch in the voice's next event;
a half-written tie whose partner pitch is there is completed, one with no such note is removed.
seq512 with the new crops, saved output re-finished: 789 tie elements to 584; Corrected 14.62 to
14.57 (-0.05 [-0.08, -0.03]), Print 9.33 to 9.27 (-0.06 [-0.09, -0.03]); 25 pages better, 3 worse
by under 0.09. Small: the scorer charges a tie as one edit.

### One slur per chord (Print standard)

Unlocked, slurs are the largest cost after notes (extra ins 410, del 398, duration 114). One part
is gold's encoding: a slur on every note of a chord (`4E( 4G( 4e(`), which converter21 reads as
three slurs for one printed arc; 931 such extra marks on the 49 pages. Print standard now keeps each
chord's slur marks on its first note (`one_slur_per_chord`). Print, 49 pages: seq512 with new crops
and P9 9.27 to 9.06; seq512 10.98 to 10.80; o512 11.05; k512 12.49; Copisteria 17.71 to 17.53;
Transcoda 48.95 to 48.74. check_gold: 0 failed. The rest of the slur cost is two-sided: gold leaves out
printed slurs (017: 15 in gold, the grace slurs and long arcs printed), and the model misses some
(030, 069).

### Beam groups left open by a short J (beams_closed, both standards)

023's Trio: the print groups (8th, 16th, 16th) (8th, 8th) (8th, 8th); gold ends the 16ths with
`16J` for `16JJ`, so the primary beam stays open and every later group in the bar nests in it
(the model was right, 55 beam edits). `beams_closed` now also closes the open beams when a note
would carry more than its length allows (`beam_count`: 1 for an eighth or triplet eighth, 2 for a
16th). 24 pages change, sealed included; check_gold 0 failed. 49 pages, Corrected / Print:
seq512 (new crops, P9) 14.57 / 9.06 to 14.46 / 8.95; k512 16.35 / 12.49 to 16.25 / 12.39; Copisteria
21.25 / 17.53 to 21.15 / 17.44; Transcoda 49.39 / 48.74 to 49.32 / 48.67.

### Accidentals the print shows and gold does not (looked at, not fixed)

accidentdel 144 on Print: our output shows an accidental where gold shows none. On 060 (key of six
flats) bars 25-26 come straight after a passage in sharps, and the print restates the flats
(checked on the image: gg-, ee-, dd- and the chords). Kern needs `X` to show an accidental the key
already gives (`ee-X`); gold has none, so converter21 hides them and our correct reading is charged.
No rule can tell a printed courtesy accidental from an unprinted one, so it is an override per
note: `show_accidental {"column", "note"}` adds the `X`. 060 bars 25-26, four notes whose flat is
clear on the image (the chords' flats left out: which notes carry them is not clear at this scan):
seq512 7.30 to 7.21, k512 10.64 to 10.54, Copisteria 12.62 to 12.52. Other pages unreviewed.
- Image review, restated accidentals (`show_accidental`), each checked on the image:
  110 (8 notes: bars 6, 8, 18, 20, 21): seq512 25.42 to 25.08, k512 17.19 to 16.87, Copisteria 40.71
  to 40.61. 058 (bars 4, 6, 7: the arpeggiated left-hand chords print an accidental on every
  note): seq512 4.54 to 2.16, k512 8.83 to 6.43, Copisteria 8.87 to 6.49. 066 (6 notes, bars 6, 7,
  14; bar 11 left out, not clear): seq512 8.63 to 8.51, k512 8.29 to 8.17, Copisteria 7.41 to 7.28.
  Tested and refuted: that the parser hides accidentals on arpeggiated chords (`:`); alone it shows
  them, so 058's hidden ones come from the bars around. 017 (5 notes: the flat restated on b in each fourth
  bar after naturals): seq512 14.97 to 14.79, k512 9.29 to 9.11, Copisteria 14.59 to 14.47. 021 bars
  21-23 (the 058 chord again, all three accidentals printed): seq512 0.61 to 0.48, k512 0.93 to
  0.81, Copisteria 4.47 to 6.03 (it does not print them). A first zoom had looked at bars 17-19,
  which print naturals, and suggested a gold pitch error; reading the staff against the clef on
  058 bar 1 (gold F, C natural, A) and finding the bars by system settled it: gold is right.

### Plain-line negatives and system-wide ottava lines (r4: 8,000 steps from seq512)

`--marks` now also draws a solid line with no sign between the staves (a quarter of scores,
`add_plain_line`), and some ottava passages run from the system's first note or to its last with
the end hook taken off, as a sign carried over a system break (023). data/seq4/marks, 29,081 crops.
- 049's false sign: 5 tokens to 0. 110 keeps its 25. 023: still 0, so the system-wide shape was
  not what kept it unread. Tested on 023's own crops, without training, with seq512 and r4: the
  sign's gap to the notes closed (removed 26 rows), and its wavy line redrawn as dots, as dashes,
  and with `va` added. 0 tokens in every case. Not crop, style, distance or line: still open.
- Overall worse, as q512 was: dev SER 0.0781; Polish (newest gold, --either-ottava) Corrected 14.90
  against seq512's 14.22, Print 9.96 against 8.89. Short small-batch fine-tunes keep costing more
  than they buy; the styles are for the next full run.

### Note cost split by kind (seq512 with new crops and P9, newest Print gold, 49 pages, unlocked)

7,549 of note edits: same pitch at a moved onset 2,860 (shifts mostly a 16th or an eighth); gold
note unmatched 1,727; wrong pitch at the same onset 1,174 (most a step of 1); our note unmatched
1,049; only 12 differ in duration, beam or tuplet alone. Moved onsets lead on 096 (506, unprinted
triplets), 087 (272), 042 (264), 056, 093. On 087, bar by bar: a quintuplet read as 16ths (bar
4), 16ths read as 32nds (12-13, one beam too many), a triplet group misplaced (5). Reading errors of
several kinds, each moving the rest of its voice; no common gold or output cause found. Model-side.

### One beam too many (lmx_tuplets.extra_beams_dropped)

Removed 2026-11-30 (MARKS.md log): wrong by the print on 15 of its 25 dev-set firings.

From the note-cost split: on 087 and 057 the model writes 16ths as 32nds, and the voice falls
short of its bar. Where exactly one plain beam group (no dots, no tuplets) fills the bar once its
notes have one beam fewer, the duration and one beam token change; applied after imply_tuplets in
seq_predict.delinearize. Polish dev, seq512 with new crops and P9, newest gold, --either-ottava:
4 groups on 2 pages; Corrected 14.22 to 14.08, Print 8.89 to 8.75 (051 26.14 to 22.86, 057 9.97 to
6.48). 057 checked on the image: the group has two beams. OLiMPiC crops: 0.936, +0.000 [+0.000,
+0.001].

### Quintuplets restored from the bar (lmx_tuplets.TUPLET_OF_GROUP)

087 bar 4: an unmarked group of five 16ths read as plain 16ths overfills the voice. Groups of 5
now become `5in4` when that fills the bar exactly, with the same checks as 3 and 6; the
cleared-triplet rule keeps to the 2/3 ratios. Polish dev: only 087 changes (Corrected 20.29 to 18.59,
Print 17.52 to 15.00); all 49 pages Corrected 14.08 to 14.05, Print 8.75 to 8.70. OLiMPiC crops:
0.936, +0.000 [+0.000, +0.000].
- Tried and dropped: the beam rule on runs of like notes within a beam group, and on all such
  runs together (for 042, whose triplet 32nds share a beam with an eighth). Print 8.70 to 8.67, but
  057 6.48 to 7.88 and 069 worse, 042 unchanged. Reverted to the committed one-group rule.

### Ties read as slurs (page_musicxml.ties_from_slurs, P10)

Started from 069 (gold 21 same-pitch ties, ours 5). Over the 46 dev pages whose bar counts agree,
gold has 396 ties that join the same pitch in the voice's next event; seq512 writes 215 of them.
Misses are spread evenly: inside a bar, across a barline, across a system break, single notes and
chords all about half. Of the 181 missed, 142 sit on a note where the output starts a slur instead,
23 on a note with neither, 16 on no such note. Control: in gold 14% of tied notes also start a slur,
in our output 36%, and away from gold's ties we write as many slurs as gold (1,618 vs 1,594). So the
model reads about two in five ties as slurs: in print both are one arc (088 bars 16-18: long flat
ties between half notes). The delinearizer and finish_score keep chord ties (checked on a made-up
chord); P9 is not the cause (counts as low before it).
- Fix: a slur from one event to the voice's next becomes a tie when both events have exactly the
  same pitches, neither has a grace note (017) or articulation (portato). Run after pair_slurs.
- Shared-pitch version (tie whatever the chords share) first: 138 slurs, but 049 false tie (a
  chord moving under a slur, F4 common). Exact-pitch version: 100 slurs; Corrected 14.02 to 13.89,
  Print 8.67 to 8.54, 20-21 pages better, 2 worse (at most +0.12). Kept that one. Ties found
  after: 310 of 396. Gold freshly built from the current overrides; --either-ottava.
- Lesson: the scratch gold copies (table/g_print3, 15:50) predate the later overrides and lack
  one_slur_per_chord; they put both systems about 0.1 to 0.4 worse. Rebuild gold before scoring.
- Left: 23 missed ties with no slur (model saw no arc), and gold's 55 tie starts with no same-pitch
  partner in the same voice. Listed: most are ties into another voice (096 bars 5-10, the bass's
  triplet Ab3 held into the other voice's chord) or onto a rest where voices renumber; not gold
  errors. A few (069 bar 10, E5 to G5) may be; the scan is too coarse there to tell.

### Whole bars inserted or deleted (P10 output, Print, unlocked)

811 of 10,894: 30 gold bars unmatched (521) and 17 of ours (290). 110 holds 389: its last system's
8va passage, which gold has at sounding pitch in triplets and we read at written pitch with no
sign and no triplet mark. That is the missed-ottava cause the seq513 crops address (q512 and r4
fixed 110). 065 (handwriting) holds 234. The other ten pages share about 190. Nothing new to fix
before seq513 is scored.

### Slurs (P10 output, fresh Print gold, unlocked)

Slur edits: 325 of ours with no gold slur, 165 gold slurs we miss, 109 spans differing; repeats
128 (seq513 adds repeat tokens). 017 has 43 of our extras: from system 2 on, every bar opens with
a grace pair slurred to the main C and has a long arc over the bar (image checked, all five
systems). Gold opens neither: no "(" on the grace pair, and the bar's closing ")" has no opening.
New override op `slur` (gold_overrides.py) adds "(" / ")" / ")(" to a note; converter21 pairs them
as drawn whatever their order in the token. 36 entries on 017 (system 1's grace pair at line 14
left alone: too coarse to see). check_gold passes.
- Result: 017 slur edits 45 to 11, but its score 14.2 to 33.0. The authors' bar alignment now
  matches some repeated bars exactly and pairs the copies wrongly: bars 12-17 go from substituted
  to deleted and inserted (whole-bar edits 82 to 673). Both have 29 bars and the same notes. A
  metric artifact on a page of near-identical bars; the gold change is right. Print mean about
  8.54 to 8.92. Left in place (uncommitted); flagged for the user.

### Clef changes before the barline (page_musicxml.clefs_before_barlines, P11)

Clef edits (Print): 55 gold clefs unmatched, 42 of ours, mostly in pairs per page. 108 and 095:
gold puts a clef change at the end of the bar (beat 3 of bar 6), as the print draws it before the
barline; our output opens the next bar with it. Rule: a clef that opens a bar (not the first) moves
to the end of the bar before. 37 clefs moved; 108, 095 and 066 then match gold's positions exactly.
Fresh gold, P10 output, 017 left out (its gold changed meanwhile): Corrected 13.75 to 13.69 (13
better, 0 worse), Print 8.43 to 8.41 (12 better, 066 +1.95). 066's clef now matches gold exactly;
its cost moved to whole bars and notes: the authors' bar alignment again (as 017).
- Other extras: double and final barlines (69) need tokens, next run (TODO.md).

### Whole-page bar alignment (omr_ned.py --whole-page-alignment)

Why 017 scored worse with correct gold: musicdiff (5.0.2, under the authors' metric) first pins
the longest run of identical bars (Myers' diff) and aligns by edit cost only between the pins.
That maximises identical bars, not the lowest cost; on repeated bars it pins a bar to the wrong
copy and the bars between become whole-bar deletes and inserts. The new flag replaces the pinning
with one block, so the authors' own dynamic programme aligns all bars by cost. It is a minimum
under the same costs, so never above the authors' number (checked: no page higher, on any system).
017 (P10+P11 output): authors' 452 to 1,063 with the corrected slurs; whole-page 376 to 352.

49 dev pages, fresh gold, --ambiguous-marks --either-ottava; authors' / whole-page:

| System | Corrected | Print |
|---|---|---|
| seq512 + P10, P11 | 13.84 / 12.44 | 8.91 / 7.85 |
| k512 | 16.25 / 15.09 | 12.31 / 11.26 |
| Copisteria | 21.07 / 20.39 | 17.39 / 16.24 |
| Transcoda | 49.32 / 49.21 | 48.68 / 48.64 |

No page failed or timed out. Biggest drops for us: 042 (-30.3 Corrected, the anomaly noted
earlier), 017 (-22.1 Print), 030, 093, 097, 066. Ranking and gaps unchanged.
- 096's slur extras (28): mostly the same slurs at shifted onsets (gold 1.33-1.67, ours 1.5-2.0)
  because its unprinted triplets are read as plain eighths. Downstream of the 096 triplet cause,
  not a slur problem.

### Tuplet edits (page_musicxml.state_tuplet_brackets, P5 fixed)

139 tuplet edits (Print, P10+P11 output). By kind: 46 ours bracketed ("3B") where gold has "3";
53 ours mid-group where gold starts or stops one (mostly 096, notes shifted by its misread
triplets: downstream); 22 ours with no number (restored unprinted triplets) where gold shows 3.
- Brackets: P5 bracketed a tuplet whose first note has no beam, and a triplet that opens with a
  rest never does (003: rest + two beamed eighths, printed with neither bracket nor number). Now
  any beam in the group counts. Brackets 62 to 18. Corrected 13.84 to 13.81, Print 8.91 to 8.89;
  4 pages better (003 -0.61, 037, 088), none worse.
- Hidden numbers: converter21 reads Humdrum's `*Xtuplet`, so Print gold could hide 3s the print
  does not show. At most 22 edits; needs each page's image. Not done.

### Beam edits (Print, current output)

334 first-level beam edits; 240 are ours beamed where gold has a flag (musicdiff writes an unbeamed
eighth as "partial"). 062 (64) and 067 (37): our move_up overrides split cross-staff beam groups,
and `beams_kept` then drops the group's beams on both staves, since no kern spine holds a beam
that crosses. The print beams them. 065 (63) is handwriting; 076, 026, 069 the rest.
- Possible: beam each staff's part of a split group on its own (L..J per spine, beam levels
  recounted, hidden padding rests skipped). Truer to the print than flags, but many special cases
  in gold_overrides for about 100 edits on two pages. Not built; asked the user.
- Tried after: also tie chords sharing two or more pitches under a slur (069 bar 10). 5 more
  slurs; Corrected 13.81 unchanged, Print 8.89 to 8.88, 3 pages better, 062 worse. Noise; kept
  the exact-pitch rule. Remaining missed ties (no arc read at all, 23) are the model's.

### Articulation edits (Print, current output)

112 marks gold has that we miss (76 staccato, 29 accent, 4 tenuto), 61 ours gold lacks (44
staccato, 13 accent), only 8 edits of one mark to another. 065 (handwriting) holds 26 of the
misses; the rest spread a few per page. Reading misses and false dots, not placement: no output
rule. Model-side, for the next look at seq513's output.

### 076 hand-filed inner voice, Print standard (2026-11-08)

Bars 15-17: the inner voice under the trilled F# is drawn on the upper staff, gold filed it in the
left spine. Two `move_up` overrides, decided from the image. Polish dev Print, 49 pages, fresh gold,
`--ambiguous-marks --either-ottava`, authors' / whole-page (before → after):

| System | Authors' | Whole-page |
|---|---|---|
| Ours (P10, P11, P5 fix) | 8.89 → 8.76 | → 7.69 |
| k512 | 12.31 → 12.19 | 11.26 → 11.14 |
| Copisteria | 17.39 → 17.26 | 16.24 → 16.11 |
| Transcoda | 48.68 → 48.67 | 48.64 → 48.63 |

Every system gains about the same, as it should for a gold fix. Ours on 076: 602 to 432 edits (whole-page).

### Tuplets the bar rejects, and triplets under a second beam (lmx_tuplets, 2026-11-08)

Two causes from bars whose staff ends off the barline (52 staff-bars on dev, half on handwritten
pages):
- The model writes four plain 16ths as a 5in4 quintuplet (018 bar 6, 026 bar 10). The staff ends a
  fifth of a beat short and every later note of the other staff is offset: 49 and 40 edits for one
  mark. `runaway_tuplets` cleared only 2/3 marks; it now clears any XinY mark when that fills the
  bar exactly and leaves whole tuplets, and takes the mark's `tuplet:start/stop` with it (before,
  a cleared triplet left its bracket behind; 064's output had a bracket round plain 16ths).
- Unmarked triplets under a group's second beam: an eighth, then three 16ths (055 bars 17, 19).
  `tuplet_candidates` now also offers a beam group's inner groups when the group itself is not
  one.

Measured without the GPU: seq512's LMX for every crop height of the 49 pages, re-read on CPU
(fp32, so some readings differ from the GPU's bf16 run; rebuilding 003 from them reproduces the
scored output exactly). Old rules and new on the same readings, `--ambiguous-marks --either-ottava`,
paired over pages:

| Gold | Authors' | Whole-page |
|---|---|---|
| Corrected | 13.94 to 13.71, -0.23 [-0.43, -0.05] | 12.53 to 12.30, -0.23 [-0.43, -0.06] |
| Print | 8.87 to 8.65, -0.22 [-0.42, -0.05] | 7.80 to 7.57, -0.22 [-0.42, -0.06] |

Six pages better (026 -2.66, 055 -2.19, 095 -2.14, 018 -1.86, 081 -1.48, 108 -1.42; Print, authors'), two worse: 076 +0.61 and 091 +0.1 to
+0.2. Neither is a wrong tuplet: with correct triplets restored, another crop height's reading of
one system fills every bar and wins `best_readings`, and that reading is worse elsewhere (076 bar
29 loses a second voice). Still to check: OLiMPiC crops F1 (needs the GPU), as for earlier tuplet rules.
Cached readings for later pipeline tests: scratchpad `readings512/`, built by `dump_readings_cpu.py`.

### Stray beam ends in gold (gold_overrides.beams_closed, 2026-11-08)

042 bar 19: gold `24g(L 24a 24bJ 8cc)J` closes a beam nothing opened, and the scorer's parser
then drops every beam in the bar, so correct beams cost 15 edits. 15 such J on 7 dev pages. Where
the column's note just before ended a group (026 x2, 042 x4: two 16ths and an eighth under one
beam, gold closing after the 16ths too) that J goes, so the group runs on; otherwise the stray J
goes (065, 076, 096, and 067's, made by a staff move). Mechanical, both standards, all 112 pages; none left.
Dev, 49 pages, authors' alignment (whole-page moves the same way), ours on the CPU readings with the new tuplet rules:

| System | Corrected | Print |
|---|---|---|
| Ours | 13.71 to 13.66 | 8.65 to 8.58 |
| k512 | 16.25 to 16.17 | 12.19 to 12.01 |
| Copisteria | 21.07 to 21.01 | 17.26 to 17.19 |
| Transcoda | 49.32 to 49.28 | 48.67 to 48.64 |

Every changed page is better for every system; none worse. Protocol updated (Corrected standard).

### Triplets that open with a rest, and choosing among candidates (lmx_tuplets, 2026-11-08)

056 bars 15-16: gold has triplets that open with an eighth rest, read as a rest and two plain
eighths beside a plain group of three. `tuplet_candidates` now also offers a beamed pair after an
unbeamed rest of their length, and `insertions_for` uses all candidates if they fill the bar,
otherwise the one subset that does (none if several do; at most 10 candidates). CPU readings, gold
with stray beam ends mended and 091's slurs, paired over 49 pages:

| Gold | Authors' | Whole-page |
|---|---|---|
| Corrected | 13.66 to 13.57, -0.09 [-0.28, +0.02] | 12.26 to 12.16, -0.09 [-0.27, +0.02] |
| Print | 8.56 to 8.47, -0.10 [-0.28, +0.02] | 7.49 to 7.39, -0.09 [-0.27, +0.02] |

Three pages change: 056 -3.6, 096 -1.3 to -1.4 (rest-led triplets, the pattern noted for 096
earlier), 093 +0.4 (handwritten; a group the model invented is fitted into the bar as a
triplet). The range includes zero, so by the protocol this does not count on its own.

### One beam too many under a second beam (lmx_tuplets.overbeamed_group, 2026-11-08)

042 bars 3, 11, 19, 27: a triplet read as 32nds where the print has 16ths, beamed with an
eighth, leaves the voice a quarter beat short. `overbeamed_group` looked only at whole beam
groups of plain notes; it now also looks at the notes under a group's second beam, and allows a
tuplet when every note carries the same mark (no dots, as before). Still one fitting group or
none. Unlike the run-based rule tried and dropped earlier, 057 does not change. CPU readings,
gold as above, paired over 49 pages:

| Gold | Authors' | Whole-page |
|---|---|---|
| Corrected | 13.57 to 13.53, -0.04 [-0.10, -0.00] | 12.16 to 12.04, -0.12 [-0.32, -0.01] |
| Print | 8.47 to 8.30, -0.17 [-0.46, -0.01] | 7.39 to 7.27, -0.12 [-0.32, -0.01] |

Four pages change, all better: 042 -6.31 Print (-4.02 whole-page; Corrected authors' only -0.10, the bar pinning
again), 093 -0.98, 017 -0.56, 069 -0.43.

### Dots from the bar's arithmetic (lmx_tuplets.dots_mended, 2026-11-08)

030 bar 21 (3/8): a quarter read as dotted, so the voice overfills by half a beat. Gold has 52
dots we lack and we have 19 it lacks, most on handwritten pages. New rule after the tuplet and
beam rules: in a measure where some voice already fills the bar, a voice off by exactly half of
one event's undotted length takes that event's dot away (over) or adds one (short), chord notes
with it; only if exactly one event fits, never tuplets or double dots. CPU readings, gold as above,
against the step before (one beam too many), paired over 49 pages:

| Variant | Print authors' | Pages better / worse |
|---|---|---|
| Any voice off by half a dot | 8.30 to 8.09, -0.21 [-0.43, -0.01] | 10 / 8 (096 +2.0, 069 +0.9) |
| Only where another voice fills the bar (kept) | 8.30 to 8.09, -0.21 [-0.41, -0.02] | 10 / 6 (096 +2.0) |
| Also only with a written meter, never the guessed bar | 8.30 to 8.16, -0.13 [-0.28, -0.02] | 5 / 1 |

Corrected and whole-page move the same way (kept: Corrected 13.53 to 13.31, -0.22 [-0.42, -0.03]).
069 bar 12 is a short bar before a repeat, short in every voice: the filled-voice guard stops it.
096 prints no meter and its guessed bar is wrong (triplets read plain make bars look like 4/4),
so dots fill a wrong bar; the written-meter variant avoids that but loses 076 -2.3, 103 -2.0,
087 -1.4, which also print no meter and whose guesses are right. Kept the filled-voice variant:
the same bar source as the tuplet and beam rules. Better: 051 -2.3, 076 -2.3, 103 -2.0, 093 -2.0,
087 -1.4, 065 -1.0, 066 -0.9, 030 -0.5, 022 -0.3, 088 -0.1.

### OLiMPiC crops check for tonight's lmx_tuplets rules (2026-11-08, no GPU)

seq512's saved crop LMX (runs/seq512/benchmark/olimpic-systems, 1,438 crops) re-delinearized
with main's rules and with the new ones; note F1 by olimpic_benchmark.py on the 615 clean
systems, paired over 46 songs (F1 from summed tallies):

| Build | Benchmark F1 | Change by song | Songs better / worse |
|---|---|---|---|
| main (old rules) | 0.936 | | |
| All new rules | 0.937 | +0.0004 [-0.0011, +0.0025] | 9 / 13 |
| Without candidate subsets | 0.937 | +0.0006 [-0.0009, +0.0027] | 9 / 12 |
| Without subsets or dots | 0.937 | +0.0008 [-0.0006, +0.0030] | 4 / 3 |

No change is significant. The subset search causes the largest single loss (6259566 p3-s3, 24
to 12 correct: plain 16th arpeggios in beamed threes, some fitted as triplets to an overfull
voice). The dot rule makes most of the small per-song losses. Wrong tuplet marks cleared,
triplets under a second beam, and one beam too many under a second beam do no harm here.

### Final pipeline rules of the night, against main (2026-11-08)

Kept in eval/lmx_tuplets.py: (a) any wrong tuplet mark cleared with its bracket, (b) triplets
under a second beam, (d) one beam too many under a second beam, and dots taken away (not added)
where the voice overfills and another voice fills the bar. Dropped: (c) rest-led triplets with
candidate subsets (not significant on Polish, the worst OLiMPiC loss; saved as
rest-led-triplets.patch), and adding dots to short voices (a short second voice is often
legitimate; OLiMPiC worse). Same CPU readings, newest gold (stray beam ends, 076 moves, 091
slurs) on both sides, paired over 49 pages:

| Gold | Authors' | Whole-page |
|---|---|---|
| Corrected | 13.89 to 13.50, -0.39 [-0.61, -0.18] | 12.48 to 12.01, -0.47 [-0.74, -0.23] |
| Print | 8.79 to 8.28, -0.51 [-0.86, -0.23] | 7.71 to 7.25, -0.47 [-0.73, -0.23] |

16 pages better, 3 worse (076 +0.61 and 091 +0.2, reading-choice flips; 022 +0.56 from a dot
removal). OLiMPiC crops (seq512's saved LMX re-delinearized, 46 songs): -0.0001 [-0.0005,
+0.0003], 3 songs better, 4 worse: no change.

## Ties read as slurs: accents and carried accidentals (2026-11-08, CPU readings of seq512)

Missed ties were 133 of 9,522 Print cost on the final pipeline build (asm_v9). On 039/079 the
model slurred an accented A4+C5+A5 chord to the same chord in the next bar. Two causes:
`plain()` rejected any articulation (meant for portato), and the second chord's C came out C#
because the bar's natural lapsed at the barline, which a tie would carry. Fixes in
page_musicxml: only portato marks block the rule; across a barline, same staff places with no
written accidental on the second event become a tie that carries the first's alterations.
Per page, Print: 064 -0.10, 069 -0.04 -0.04, 077 -0.11, 030 -0.05, 037 -0.12, 039 -0.38, 071
-0.18, 079 -0.43; Corrected the same within 0.02. No page worse. All 10 carried-accidental
places checked against gold: ties with the first chord's pitch.

## Accidental on a shared head (2026-11-08, CPU readings of seq512)

accidentins was 74 on Print, 24 of them on 037: F5 natural in voices 1 and 2 at the same onset,
gold showing the natural in both, the model in voice 1 only. 57 such mixed unisons on dev, 19
shown in both, 292 in neither. `shared_heads_shown_alike` copies the accidental to every voice of
the unison. Print -0.025 [-0.057, -0.001] (Corrected the same); 037 -0.60, 088 -0.29, 003 -0.22;
worse: 055 +0.13, 096 +0.09, 110 +0.05 (two are gold inconsistencies, filed).

## Key-restating accidentals (2026-11-08): refuted

Dropping the shown accidental on notes that restate the key with no change at that step in this
or the previous bar (125 notes on 30 pages): Print 8.22 to 8.48, +0.26 [-0.02, +0.68]. 030
+8.1, 058 +3.2, 021 +2.3 (locked-alignment swings); 17 pages slightly better. No rule.

## Hidden tuplet numbers (2026-11-08)

Edits where we and gold disagree on whether a tuplet's number shows: 49 on 055/077/110/076/088/081.
The scorer charges `edittuplet` when the shown numbers differ ('' vs '3'). The Print gold shows
every number. On 077 the print shows none (checked by eye; 095's printed 3s stay visible at
700 px). Test: `*Xtuplet` on all spines at the top of a copy of 077's gold changes 077's
tuplet edits from 11 to 56. Our 49 model-marked triplets show the 3, and only bar 4, which the
model left unmarked, matches. Cause: crop labels keep `tuplet:start`/`stop` when
`hide_tuplet_numbers` hides the number, so the model's tokens don't say whether a 3 is printed.
Proposed fix: labels drop start/stop for hidden numbers and keep `3in2`. Not built: it changes
OLiMPiC comparability and waits for the user.

Follow-up: implied tuplets closed. The 33 grouping edits ("continue" where gold has "stop" or
"start") come from triplets the model wrote with no marks: music21 reads them as one group
running on. `tuplets_closed` in page_musicxml closes each group as it fills its ratio, within a
bar, with no number shown, and skips notes inside a group the model opened (without that skip
it nested groups on 087 bar 5: 087 +0.12, 110 +0.07). Final: −0.036 [−0.061, −0.016] on Print,
Corrected and both whole-page variants; 12 pages better, 0 worse (096 −0.38, 077 −0.25,
055 −0.24, 095 −0.24, 088 −0.18).

## Ties into a chord (2026-11-08)

Slurs (Print, current build): 270 extradel, 169 extrains, 92 extradurationedit, the largest
cost outside notes. 096's left hand has short arcs from a note into the next chord holding that
pitch; gold ties them (into another voice), but the tie rule wanted equal pitch sets. There
were 20 such slurs in the readings. Gold has a tie in the same bar at 19 of them; at the exact
onset, only 7, but our 16ths and triplets sit at shifted offsets, and by eye 096 bar 8 and 055
bar 6 are ties in gold. 060 bar 3 is a slur in gold (16th into a chord). Rule: tie only the shared
pitches when every note of the first event is in the second. −0.016 [−0.030, −0.003] on all four
scorings, 9 better, 1 worse (060).

## Slur starts with no stop (2026-11-08): refuted

84 of 1,565 slur starts in our page output have no stop (cross-staff on 062, 067, 037). Closing an
orphan stop against the other staff's open slur: +0.038 [+0.007, +0.086], worse on 11 pages
(062 +0.97). Dropping the open starts: identical scores (music21 ignores them). The remaining
extra slurs (057, 022) are small slurs on a faint scan; this needs gold review at a finer scan.

## Time signature symbols (2026-11-08)

Time signatures we write that gold lacks: 6 pages, mostly one-off model reads (005, 023, 097
3/4). 079: gold had `*met(c|)` without `*M2/2`, fixed by override. Then 079 cost more (+0.084),
because our plain 2/2 took an info edit against gold's cut symbol. The LMX has no symbol token.
Rule `time_symbols_drawn`: 4/4 → common, 2/2 → cut. −0.009 [−0.024, +0.000]: 079 −0.25,
077 −0.21, no page worse.

## Ties over a system break (2026-11-08)

After the earlier tie rules, Print still had 94 tie insertions (gold ties we lack) and 22 tie
deletions. 22 of the 76 missed ties on the 9 worst pages sit at a system end. A tie over a
break is printed as two half arcs, and the model, reading one system at a time, writes each
half as a slur end with no partner: a slur stop on the next system's first note (070 bar 5,
108 bar 18, 056 bar 12), a slur start on the last note (070 bar 9), or a pair that
pair_slurs joins across the break but a tie stop on the same note blocked (088 bar 17). A stray
stop also closed an unrelated slur still open on its staff (070: B1's stop closed F♯3's slur).
- Rule `ties_across_system_breaks`, run before pair_slurs: `seq_pages.joined_musicxml` now marks
  each system's first bar with `<print new-system="yes"/>`; across that bar line, a voice's last
  event and its next with the same notes (tie_partners) are tied when either shows a half arc
  (slur start before, slur stop after, or a tie end), and the half slurs go.
- First version grouped a voice per staff: 062, 067, 093 worse (+0.03 to +0.06), where a staff-1
  voice puts one note a beat on staff 2 and slurs to it; those notes were taken as neighbours.
  Grouping by voice number alone: Print −0.008 [−0.018, −0.002], 7 better (088 −0.18,
  105 −0.08, 071, 108, 037, 056), 0 worse; Corrected the same; whole-page −0.008, 0 worse.
  Tie insertions 94 → 87, deletions unchanged, distance 9365 → 9355. 7 new tests (78).
- Not covered: the model writing a slur stop where the tie starts (108 bar 5), half arcs it
  left out (076 bar 24), and voices numbered differently in the two systems.

## Naturals read as sharps and flats (2026-11-08): model-side, no rule

Accidental edits on Print (31): 28 are ours sharp or flat where gold has a natural (18 sharp,
8 flat, one each double), on 055, 022, 087, 081, 095. The pipeline keeps the model's signs (055,
022, 087: 90 natural, 55 flat, 19 sharp tokens in the readings, the same in the output). On
OLiMPiC dev scans the model shows no such bias (natural→sharp 10, sharp→natural 6, out of about
3,100 naturals), so it is this engraving at this scan: 055's naturals (bass bars 4-5, the ♮E and
♮D) are small and look like sharps at 1050 px.
- Rule considered: a sharp on a step the key flats (or a flat on one it sharps) is a natural. Our
  output has 34 such sharps: about 20 are misread naturals (022, 055, 081, 087, 093, 095), but 16
  are on 060, which spells a passage in sharps without a key change, and gold has them too. Net
  gain about 8 edits with a known page it would break: not done.
- Fix belongs in training: naturals drawn small or thin in the crops, or the page at a higher
  scale. For the next run, with the other seq514 items.

## Missed ottavas on 023 and 110 (2026-11-08, after seq513)

seq513 reads its own synthetic ottavas perfectly (60 training crops with signs: every one read,
960 tokens against 913), so the model learned the sign; the real pages differ. Two causes.
- 023: the sign's style. A bold upright `8` over a chain of short slanted dashes, about 4-5
  interlines up. No checkpoint reads a token on its crops, and white paper, binarizing, padding,
  darker ink or rescaling change nothing. Pasting 110's italic `8` alone: 0; redrawing the line as
  dots alone: 0; both together: 17 tokens (about the notes under the sign in that system). Fix in
  training (seq514.patch): an upright bold `8` (DejaVu Serif Bold) in 30% of marks-style signs and
  a chain-of-dashes line in 30%, checked by eye against 023.
- 110: the model does read it, but only just. seq513 best.pt: 38 tokens on the last system at one
  crop height, 0 at the other; the two fill their bars equally, and the earlier height wins
  (best_readings is blind to ottavas, which change pitch, not rhythm). last.pt: 10 against 36, the
  10 filling better. 30 px of white above the crop makes both heights read it (36, 38) with no
  false sign on 049. As a pipeline rule (crop-margin.patch, 1.5 interlines above and below every
  crop) it moves 110 the other way too (best.pt 20 tokens at one height and now chosen; last.pt
  about 11): not kept until tested on all dev pages. seq512 reads no token on 110 at either height.
- Tested on all 49 dev pages from saved per-height readings (seq513 best.pt, whole-page OMR-NED,
  rescoring only changed pages). Crop margin (1.5 interlines above and below): worse, Print 7.11 to
  7.39, Corrected 11.69 to 11.77, changes 37 pages: rejected. Selection, equal fill broken by more
  ottava tokens: Print 7.02, Corrected 11.65, from three pages only (110 -8.1, 087 +3.5, 076 +0.2 / +3.2).
  Carrying the other height's ottava marks onto shared notes: Print 7.04, Corrected 11.57 (110 -5.7,
  076 +1.6 / -0.5) and false signs on 064, 065, 093, which have none. Neither kept: each is 110's gain
  less losses elsewhere, too few pages to tell a rule from tuning to one page.
- Real scans, OLiMPiC scanned dev (56 crops with signs, 510 shifted notes; 400 without):
  seq513 reads a token on 41 crops, 460 tokens, false on 2 of 400; seq512 29 crops, 363 tokens, 1 of 400.
  seq513's ottava training works on real scans in general; 023's type and 110's weak read are the
  exceptions. This is the check to run on seq514 (scratchpad olimpic_ottavas.py).

## seq514 (2026-11-09)

Trained 192k steps on seq513's data plus MuseScore crops (53,854), relabelled GrandStaff
(barlines, time symbols) and the seq514 styles; averaged weights (decay 0.9995). Paused once at
140k for the user's GPU use and resumed from last.pt. Scored: `runs/seq514/average_192000.pt`,
the final step's averaged weights (written from last.pt: snapshots were kept only at multiples
of 10,000; fixed in train_seq.py).

- OLiMPiC scanned dev: SER 7.37% (seq513 best 8.79%); note F1 of best.pt 0.943 against 0.934.
  Token edits 27,849 against 33,221; tuplets missed 4,022 against 6,113, durations 4,844 against
  6,118, pitch 3,331 against 3,744. Ottavas read in 43 of 56 crops (seq513 last 39, seq512 29), no
  false sign in 400, but 546 tokens against 510 gold. Old-style quarter rests and 16th-for-32nd
  fixed; quarter-for-half up (152 against 110).
- Polish dev (49 pages, whole-page / authors'), against seq513 last.pt, same page code:
  Print (now with D) 7.73 / 8.39 against 7.68 / 8.58; Corrected 12.00 / 12.58 against
  11.92 / 12.38. No difference significant. Gains: 023 (-14 Corrected, ottava read), 110, 083,
  091, 059, 064. Losses: 012 and 105 (octave misread, below), 096 (dense voices), 017.
- Page output crashed on 065 (a grace eighth read into a 16th's beam); fixed in lmx_tuplets.
  The fix changes seq513's 077 and 079 (+0.009 Print): comparisons use pages rebuilt with it.
- D, Print gold for unprinted tuplet numbers, by page image: no number anywhere on 003, 037, 056,
  077, 088; mixed on 096 (bars 1-13 and 16 hidden), 110 (6-7, 23-27), 060 (31), 095 (1, 3, 13-15);
  printed on 010, 017, 042, 065, 076, 081, 087, 108. On 065 seq514 wrongly hid 5.
- Cause of the octave misreads: MuseScore crops with a sign that runs on into the next system
  (TODO, "MuseScore crops drew no ottava sign"). seq514 at both crop heights reads 012's low
  treble notes an octave up, the F#4 in the bottom space as F#5 on the top line: the octave is
  not read from the staff position.

- Rest-led triplets with candidate subsets (rule c, 2026-11-08): deleted 2026-11-09 with the
  user. Never significant on Polish (Print -0.10 [-0.28, +0.02]), the worst rule on OLiMPiC, and
  the one most likely to rewrite a bar around a single misread note (a subset that happens to
  fill an overfull bar). The rules kept in lmx_tuplets are re-measured on each new model, with
  the bars each makes worse counted, not only the net (TODO).

### Page-output rules re-measured on seq514 (2026-11-09)

Each kept rule in eval/lmx_tuplets switched off in turn on the same readings (49 dev pages,
whole-page OMR-NED), paired against all rules on; "helps / hurts" counts pages:

| Rule | Print: change with the rule off | helps / hurts | Corrected: change |
|---|---|---|---|
| Implied tuplets (incl. triplets under a second beam) | +0.62 [+0.15, +1.22] | 10 / 3 | +0.60 [+0.14, +1.21] |
| Wrong tuplet marks cleared | +0.46 [+0.03, +0.94] | 13 / 2 | +0.46 [+0.04, +0.93] |
| One beam too many dropped | +0.13 [+0.01, +0.29] | 5 / 0 | +0.13 [+0.01, +0.29] |
| A dot too many taken away | +0.04 [+0.01, +0.09] | 6 / 0 | +0.04 [+0.01, +0.09] |

All four still pay on seq514, each range clear of zero; the two tuplet rules make 5 pages worse
between them. Same check for seq515 is in the scratchpad's after515.sh.

## Note errors on Polish dev, seq514 against seq513 (2026-11-10)

OMR-NED gives a page's cost; `eval/note_errors.py` says what kind of reading went wrong. For each
gold note (Print gold, 49 dev pages, sounding pitch, graces left out): right, wrong duration, an
octave off, another wrong pitch, wrong onset, missing; plus the prediction's extra notes. Bars are
paired by an order-keeping alignment on onset and pitch class (difflib paired repeated passages
far apart; exact pitch left bars read an octave off unpaired).

| Fate of gold notes | seq514 | seq513 last.pt |
|---|---|---|
| Right | 14,404 (91.9%) | 14,380 (91.8%) |
| Wrong duration | 147 | 154 |
| An octave off | 95 | 129 |
| Another wrong pitch | 357 | 322 |
| Wrong onset | 186 | 149 |
| Missing | 486 | 541 |
| Extra (in the prediction) | 453 | 463 |

The two models make about as many note errors (1,724 against 1,758), in different places: seq514
fixes 023 and 110's ottavas and loses 012 (octave, the MuseScore ottava bug) and 096.

Conclusions:
- The errors are concentrated: six pages hold half of them (096, 051, 093, 065, 087, 056), twelve
  pages two thirds. A page-level fix, not a general one, is what each of these needs.
- **Handwriting is the largest single cause.** 051 and 093 are manuscripts, second and third worst
  (359 errors, 21% of all). The sequence model has no handwritten training data (TODO: MUSCIMA++
  as LMX; Smashcima's problems). Handwriting is in scope at 5-10% of training (memory).
- **Unmarked triplets missed** are the next: 096's worst bars (8-10, both staves) are triplet bars
  where seq514 drops the 3in2 marks, so every later onset in the voice shifts (onset 51, missing
  and extra 111 on that page). OLiMPiC scans say the same: missed tuplet tokens are seq514's
  largest error kind there (4,022). The over-hidden-number label bug fixed for seq515 may be part
  of it; seq515 will tell.
- Octave errors: 012 (fixed in seq515's data); 087 (17) and 083 (24 at scorer level) are ottava
  pages, not yet looked at.
- Not the cause: durations alone (147, 1%) and barline styles (seq514 writes 19 double and 42 final
  barlines where gold has 19 and 44).

Next, by size: handwritten training data for the sequence model; then whatever of the triplet
misses seq515 leaves; then 087 and 083's ottava extents.

## Smashcima fork: handwritten crops for the sequence model (2026-11-10)

Smashcima (OMR-Research, Apache-2.0) draws MusicXML with MUSCIMA++ writers' symbols. Forked to
`ErikGoldman/Smashcima`, branch `noteworthy`, cloned at `../Smashcima` (pushed). Our builder:
`train/build_smashcima_crops.py`, run in `.venv-smashcima` (project requirements plus the fork,
OpenCV 5; the fork's asset install needs OpenCV 4 contrib, done once into `data/raw/smashcima`).

Speed. A system took about 4 s, 76% of it a pure-Python Dijkstra seam in the paper quilter.
Replaced by the equivalent dynamic-programming seam (same least cost, checked against the old
code on random errors). The seam error was also computed on uint8 arrays (it wrapped around) and
patches came from the unseeded global numpy generator. With a page sized to the system: 0.55 s a
system, about 4 systems/s on 4 workers.

What it drew before, and now. Upstream draws noteheads, stems, beams, flags, rests, accidentals,
dots, clefs and plain barlines only: no key or time signature (so a label's key disagreed with
every image), no tie, slur, tuplet number, articulation, final, double or repeat barline, clef
change or brace. All of these are now drawn, from MUSCIMA++ samples where it has them (ties,
slurs, triplet 3s, accents, tenutos, heavy barlines, repeat dots, 0s and 1s, newly extracted);
9s are half-turned 6s, cut-C a C with a stroke, small clefs scaled clefs. Ties and slurs are the
sample nearest the target's shape, stretched and sheared between the notes, the pen width put
back; ones open at a system edge run to the edge (as a print's half arc). Barlines are scaled to
one staff (MUSCIMA++ heavy barlines can span the system). Loader fixes: a second `<attributes>`
at one onset replaced the first; double sharps and flats crashed it.

Labels. The builder strips what Smashcima still does not draw and the music can go without
(grace notes, fermatas, arpeggios, ornaments, strong accents, ottava signs, non-triplet tuplet
numbers, hidden then in the label) and leaves out a system with a token it cannot draw (32nd and
shorter, breves, double flats, stemless notes), a hidden pitched note, or a measure drawing
nothing. Hidden rests are drawn as nothing, as in a print (the fork reads them as `<forward>`).

Failures, on 600 PDMX scores through the builder (946 systems): 44 failed to draw (4.6%), not the
1% first measured on hand-cut systems. 40 were the page-edge check: the crop's random margin ran
past a 3 mm side padding, and some writers' braces reach 8.3 mm left of the staves (the left edge
was not checked, so braces were cut). Now 12 mm for the brace plus the widest margin, every edge
checked. The other 4 were fork bugs, fixed: a whole-measure rest without a time signature took 4
beats, not its own `<duration>`; a unison of up- and down-stem voices next to a second lost the
side for one stem; a measure of only `<forward>` had no event for its signatures. After, on a
fresh sample (700 scores, 1,111 systems, after the units fix below): 11 failed to draw (1.0%),
all left out rightly: 5 reach past the padding (chords on 6+ ledger lines, a few very dense
systems), 4 give a key for staff 1 only (the label has one key for both), 1 has display-octave
39, 1 a beam open at the system's end.

Crops cut short (found by eye, 2026-11-10). Upstream Smashcima put 24.4 mm in an inch
(`geometry/units.py`), so it rendered 4.1% more pixels per millimetre than the builder assumed:
every crop lost up to 4% of its width at the right (12 mm of a 300 mm system), the last notes
and barline of labels that still held them. Every Smashcima crop before this fix is wrong;
none was used in training. Fixed in the fork (25.4; glyph assets re-extracted as version 3, as
they store millimetres), the builder converts with Smashcima's own units, and the page layout
constants are the old layout in true millimetres. The stem model was trained in true
millimetres, so its stems were 4% long before; now as measured.

Crops that depended on the worker (found 2026-11-10, rebuilding a sample from a fresh setup:
21 of 106 images differed, labels all equal). Smashcima's service container kept its types in a
set, which orders them by memory address, and the Styler picks each style domain (writer,
paper) from the shared rng in that order: the same seed drew a different writer and paper with
another worker count, or even another run. Fixed in the fork (67e6563, registration order);
now 60 scores build byte-identical at 1, 3 and 6 workers and under any PYTHONHASHSEED. Crops
built before are not reproducible (none was used in training).

Curves. A few slurs were drawn as thick blocks: a tiny sample (17 x 5 px) enlarged 6 times, its
stroke with it. Now the sample is picked by size as well as shape, enlarging interpolates, and a
stroke grown thick is thinned back to the sample's pen width. What is left out, on 5,867 systems of 600 scores: 13% held an undrawn token
(7.3% hidden rests, now drawn; 4.5% 32nd notes or shorter, which MUSCIMA++ has no flags or rests
for; breves 1.2%, double flats 0.9%), but only 6 of 467 scores had no drawable system. Accepted:
fast passages are under-represented within scores, not scores themselves. Every build writes
`outcomes.json` (what became of each system) and `manifest.json` (both commits, uncommitted
changes, the score list's hash, options); a restart with other code stops.

Held-out writers. Glyphs from MUSCIMA++ v2's two test sets (our handwritten dev and test pages,
40 pages) are not extracted: 43 writers remain (asset version 2).

Stem positions, after Shatri, Mayer and Hajič, "Data-Driven Glyph Positioning for Handwritten
Music Synthesis" (arXiv 2610.28899; no code or model released, none on Hugging Face). Their GNN
takes every glyph's position as input, the stem's own too, so it cannot run before the stem is
drawn; their synthesizer used hand-derived means instead. Their "stem length 3.8 mm" is a
bbox-centre offset, about half a stem: as a length it would halve stems. Here
(`train/stem_positions.py`) each chord is a node with only what Smashcima knows before drawing
stems (notehead staff positions, stem direction, beams or flags, beam group, place on the staff),
edges to its neighbours and its beam group; a 4-layer relational GraphSAGE (128 wide) predicts
the length from the notehead nearest the tip to the tip. 14,832 stems from the training pages,
5 folds by writer:

| Stem tip error on unseen writers (RMSE, mm) | All | Single | Beamed |
|---|---|---|---|
| Smashcima, constant 5 mm | 2.93 | 2.26 | 3.30 |
| Global mean | 2.19 | 1.86 | 2.38 |
| Means per direction, beamed, beam count (the paper's kind) | 1.97 | 1.51 | 2.22 |
| GNN | 1.46 | 1.34 | 1.54 |

Real stems are 6.2-7.6 mm by this measure, longer than Smashcima's 5 mm. The fork runs the network
in numpy (matches torch to 2e-6; the feature scale is exported with the weights) and adds noise
in the parts the held-out errors (1.37 mm) split into: a writer's habit, 0.66 mm, drawn once per
system; then a lone stem's own, 1.09 mm, or for beamed stems a beam group's, 0.89 mm, and each
stem's within it, 0.91 mm (one-way random effects). Independent noise per stem had tilted beams
at random and, since the beam is placed so as only to lengthen stems, made beamed stems too
long. Beamed stems are then refitted to the beam line as before. Not yet modelled: beam slope, flag
and dot offsets (the paper finds no gain on dots and accidentals), spacing between notes.

Not yet done: a training run with these crops; their share is meant to be 5-10% (about 19,000
crops at one per score against seq514's 269,000). Crop checks (docs/TRAINING_DATA_CHECKS.md)
done on a 671-crop sample for tuplets, accents, repeats and double barlines.

## MusiCorpus in training, and what zero-shot means (2026-11-10)

The protocol said "all synthetic, no labelled real scans". Amended (user's decision, before any
test run): zero-shot means nothing of a benchmark is trained on, its pages, pieces or editions;
training data is otherwise chosen for what helps. seq516 adds 53 real piano grand staves from
MusiCorpus 1.0's OmniOMR training split (39 handwritten, 14 engraved;
`train/build_musicorpus_crops.py`, checked by eye: docs/TRAINING_DATA_CHECKS.md).

Overlap with the benchmarks, by the protocol's melodic check (`eval/benchmark_overlap.py`: the
largest share of a benchmark item's 8-interval fragments found in one training piece; 0.10 marks
a copy):

| Benchmark | Items | At or over 0.10 | Largest share |
|---|---|---|---|
| Polish | 112 pages | 0 | 0.061 |
| OLiMPiC scanned (dev and test) | 200 songs | 0 | 0.077 |
| Mutopia (dev and test) | 17 pieces | 0 | 0.001 |

No benchmark item shares a piece with them. The check, a scratch script before, is now in the
repo, for every new training source.



## Ties and slurs across system breaks, and spacing (2026-11-11)

On OLiMPiC dev, seq515's ties and slurs open at a system's edge (a print draws a half arc there)
are 5% of the gold's marks but 26% of its tie and slur count errors (error rate 137% against 22%
inside the system): our crops, each system engraved alone, never drew the arc. From seq516:

- Verovio crops of such systems are engraved between the measure before and the one after, each
  on its own line, and only the system's line is kept: Verovio splits the arcs as on a page.
  The neighbours bring only notes (no courtesy signatures, no ottavas reaching in).
- Every Verovio crop gets random room after the clef, key and time signatures and before the
  closing barline (Verovio's margins, up to their maximum), and 60% are justified over a page
  1.05-1.35 times their natural width. Prints leave 1.5-2.5 staff spaces before the first note
  and 2-4 before the barline (12 OLiMPiC dev examples); the arcs fill that room. Applied to every
  crop, so room alone does not signal a tie.
- MuseScore crops leave such systems out (it stretches a page's non-last lines to its width).

Measure after seq516: the same edge count on OLiMPiC dev.

## The meter as context: A/B fine-tunes (2026-11-11)

Does giving the decoder the system's time signature (`meter beats:N beat-type:M` after `<bos>`,
out of the loss, dropped on 15% of training labels) help it read rhythm? Two fine-tunes of
seq515's final averaged weights, 15,000 steps each on seq515's data, seed 0, identical but for
`--meter-context` (B).

| | A (control) | B (meter) |
|---|---|---|
| OLiMPiC dev SER in training (averaged, 5k / 10k / 15k) | 6.94 / 6.79 / 6.67 | 6.72 / 6.83 / 6.67 |
| OLiMPiC dev, seq_predict (B given each label's meter) | 7.28 | 6.95 |
| Wrong bars of 5,340 | 956 | 889 |
| A voice does not fill the meter | 588 | 533 |
| Fills the meter, still wrong | 368 | 356 |

The seq_predict row hands B the true meter, an upper bound. On Polish dev (56 pages, v5
segmenter, B reading each page twice to find its meter), A - B with 95% intervals:

| Gold, alignment | A - B |
|---|---|
| Corrected, authors | -0.02 [-0.74, +0.91] |
| Corrected, whole page | -0.29 [-0.79, +0.17] |
| Print, authors | +0.41 [-0.35, +1.36] |
| Print, whole page | -0.09 [-0.57, +0.36] |

No measurable difference on real pages, so seq516 trains without it. The code stays (the
prefix is opt-in), for a larger test if rhythm errors lead again.

## A label sweep, and GrandStaff-LMX's clefs, keys and meters (2026-11-11)

seq515 read GrandStaff's training crops in a seeded random order; the crops it reads worst are
the likeliest bad labels. Of the first 773, none of the 474 whose source has no spine split read
above 0.2 SER (mean 0.003); all 23 above it split. Some of those are only hard (cross-staff
sixteenths); the worst, Joplin's Bethena, had a treble clef on a bass staff and bass notes moved
between measures. Following that up over all of GrandStaff-LMX against its **kern sources:

- No label has a clef change; 13,459 systems' sources change clef with notes after the change
  (25%), and their images draw it. In other sets, 13-22% of labels carry one.
- 3,512 systems label a staff treble where its spine splits before its clef: the bass staff of
  Bethena and of every system like it.
- 416 systems' notes differ from the source measure by measure (grace notes aside); two looked
  at move notes between measures.

Sweeping again on clef-mended labels found the same loss for keys and meters: a staff whose spine
splits before its signatures is labelled C major with no meter (sonata 5-1 in five flats and 3/4
labelled `key:fifths:0`, a flat written on every note), 10% of seq516's GrandStaff crops.

The cause is music21's Humdrum parser and MusicXML export in OLiMPiC's build: a change is put at
offset 0 beside the opening signature or outside any measure, and a signature after a split is
stored in the voices; the export writes none of them. OLiMPiC's build, rerun as it is (music21
9.9.1, MuseScore 3.6.2), gives back the release byte for byte, so `train/rebuild_grandstaff_lmx.py`
runs it with one change: after the parse, music21's signatures are replaced by the source's, at
their offsets. 20,757 systems are mended (39%): 13,477 get their clef changes, 4,825 their key,
5,674 their meter; 107,206 accidental tokens no image draws are gone. The rest come out byte for
byte the release's, but for 499 left out as unlike their source (243 whose notes differ, two of
which, looked at, move notes between measures). `build_grandstaff_written.py` takes the mended
labels: 32,156 training systems (34,912 before). Left out, in the order checked: 373 unlike their
source; 50 whose source merges the two staves into one spine with notes after it (68 in all
splits, found by the sweep resumed on the mended labels: Verovio drew no notes after the merger,
only empty measures, and OLiMPiC's build cut the label there on purpose, so the image has bars the
label lacks; `sonata07-3/maj2_down_m-35-40`, one measure of notes, three empty bars, seq515 wrote
notes into them); 2,984 with a grace note in the source (GrandStaff's images draw each as a
stemless notehead, often under a stray dash, drawn in all 8 checked by eye, and 1,652 of the
2,498 left after the tuplet check have none in their label; OLiMPiC synthetic, drawn by MuseScore,
has real ones); 2 with unmatched signs (112 before, the meters now matching); 6,027 with tuplets;
6 with a blank image (29 of GrandStaff's images, mostly distorted ones, are one grey or nearly
black, found by the same sweep). The Polish gold, read by the same parser for OMR-NED, keeps its clef
changes (on each dev page music21 has at least as many clefs as the source's 95 clef lines after
notes; the extra are copies in each voice of a split), so the benchmark should not be touched;
matching them one by one is still to do. For the dataset's other users: `errata/grandstaff-lmx/`
(what is wrong, why, a patch, every system's status).

The sweep after the mend: 11,184 of GrandStaff's mended training crops (mean 0.029 against 0.018
on the release's labels, seq515 having learned no clef changes) and 1,000 of OLiMPiC synthetic's
(mean 0.029, 19 above 0.3). Every crop looked at among the worst of either agrees with its image
but the merger systems above: seq515's misreads (16ths in threes read as triplets, whole notes as
breves, a lost staff in seven flats) and voice order (arpeggiated chords, an empty staff's
invisible rest). No new kind of label error; OLiMPiC synthetic's labels, built by MuseScore from
MusicXML rather than from **kern, need no further sweep.

seq516 trains on `data/seq516f_data`: seq516_data's sets but GrandStaff, rebuilt as above (the
same as a fresh `build_seq_data.sh`, the other builders being unchanged; its rebuild is
seq516d_data's, the merger and grace-note checks needing only the source).

## seq516 against seq515, stopped on Polish dev (2026-11-12)

seq516 (`runs/seq516`, `data/seq516f_data`) is seq515's recipe with four changes to its data: the
cleaned GrandStaff set above, and three sets seq515 did not have: Smashcima's handwritten crops
(`seq2/smashcima`, weight 2), MusiCorpus's 53 real grand staves (`musicorpus`, weight 30) and the
unmarked-tuplet set (`seq2/unmarked`). As an experiment it was stopped once Polish dev flattened (docs/EVALUATION_PROTOCOL.md):
each averaged snapshot from 130,000 steps scored on the 56 dev pages with the current segmenter,
seq515's final weights scored the same way. OMR-NED, two-staff pages (49), authors' alignment:

| | Print | Corrected |
|---|---|---|
| seq515, 192,000 | 8.69 | 12.96 |
| seq516, 130,000 | 6.87 | 10.81 |
| seq516, 140,000 | 6.81 | 10.93 |
| seq516, 150,000 | 6.97 | 10.84 |

seq516 at 130,000 against seq515 at 192,000, paired by page: Print -1.82 [-2.91, -0.79], better
on 37 of 49 pages; Corrected -2.16 [-3.12, -1.25]. Three snapshots within 0.16 of each other: the
run was stopped at 154,100 steps, with the learning rate at 2.8e-05 of 3e-4. OLiMPiC scanned dev
(train_seq.sh's check) was flat from 100,000 too (0.063-0.065; seq515 0.065-0.075). The four data
changes together are worth about 2 points of OMR-NED on real two-staff pages; the run does not
tell them apart, and the analysis below suggests the new sets, not the GrandStaff cleaning, did
most of it.
Scored by a scratch script (each snapshot in its own folder: benchmark_pages.sh reuses pages
already read in its output folder).

### What changed from seq515 to seq516, and what is left (Print gold, 49 two-staff dev pages)

seq515 at 192,000 against seq516 at 150,000. Gains on the pages that improved sum to 113 points,
losses on the pages that got worse to 28. Edits (one-block alignment) 10,220 to 8,121: notes
7,496 to 5,783, tuplets 232 to 101, bars 637 to 533, marks 889 to 816, accidentals 214 to 176.
Gold notes (`eval/note_errors.py`): another wrong pitch 360 to 236 (a semitone off 169 to 110, a
whole tone 96 to 45), an octave off 105 to 80, wrong onset 165 to 134, missing 545 to 430, extra
426 to 349, wrong duration 150 to 128.

- **Where it gained:** 096 (-12.1, the unmarked-triplet page), 091 (-12.1, 31 grace notes), 064,
  093 (-11.2, a manuscript), 055, 065. Each known cause from the seq514 note analysis shrank:
  handwriting (093, 051), unmarked triplets (096), octaves. Not clefs: both runs get every clef
  change of 18 of the 22 pages with clef changes, and pages with clef changes gained no more than
  pages without (-1.65 against -1.78 on average); nor pages in keys of three or more accidentals
  (-1.80 against -1.65). So the gain fits the new sets (handwriting, unmarked tuplets, real
  staves) better than the GrandStaff cleaning, which this run cannot separate out.
- **Where it got worse:** 042 (+5.9) and 017 (+4.2) only under the authors' alignment (bars pinned
  to the wrong copy; whole-page +0.2 and -0.3). Real: 047 (+4.3: a doubled note and an inner voice
  dropped in two bars, eighths read as triplets in one), 083 (+2.8: a quarter-note chord and an
  eighth rest read three times as a half-note chord, every later onset of the bar a beat late),
  069, 005, 103, 076 (+1.6 to +1.9). Reading slips, no common cause found.
- **What is left:** notes are 71% of the cost (5,783 of 8,121 edits), then marks (816) and bars
  (533). Ten pages hold 53%: 096 (950 edits, 12%: 72 notes missing, 62 extra; its bars not yet looked at again), 110 (833, 10%: 449 bar
  edits, the ottava page), 056, 065, 076, 051 (manuscript), 093 (manuscript, 38 octave errors),
  087 (ottava). Handwriting, unmarked triplets and ottavas remain the leading causes.

To value the GrandStaff cleaning alone: seq516's data with the release's GrandStaff labels
(`data/seq516_data`), stopped at the same step.

### Does reading need context from earlier systems? (seq516, Polish dev)

Before building attention across systems: the 6-8 bars with the most note errors on six of the
ten costliest printed pages (096, 110, 056, 087, 076, 065), each checked on the page image for
whether what it needs lies outside its own system. None does. These engravings restate at each
system's start what is in force: clef, key, and an ottava crossing the break (087 prints its 8
again); triplet numbers sit in the same system as the unmarked groups that follow them (096's
last bar); a trill line running on (076) is a mark, not notes. What the bad bars hold instead:
dense tied chords (096 bars 11-13), printed triplets among rests (110 bars 4-5 and 22, 087 bar 5),
hand crossing with notes beamed across the staves (056 bar 18), an ottava's extent and a
"loco" run with grace notes (087, 076 bar 20), a faint, noisy scan (087), a first and second
ending (065 bar 9). The manuscripts 051 and 093 were not checked: handwriting is in the crop
too. Context from earlier systems would not fix these bars; reading within the system would.

## StaffSeq2Seq, a reader that takes a system as its staves, and back to Seq2Seq (2026-11-12 to 11-16)

From here the log follows `StaffSeq2Seq` (each staff its own image, attention across staves;
`train/seq/model.py`, branch `staff-encoder`), raced against `Seq2Seq` and retired at "(l)" below:
with training matched its lead was a head start. Everything after (l) is Seq2Seq, on branch
`rhythm`. This part of the log was `EXPERIMENTS_STAFF_MODEL.md` until 2026-11-16; its sections
follow unchanged, so "the staff model" in them is StaffSeq2Seq and "the main log" is this file.

## Why (2026-11-12)

Today's reader, `Seq2Seq`, takes a whole system crop at 512 px: a ResNet over the crop, two
transformer encoder layers over its 16-row feature grid, a 6-layer decoder writing LMX. Two
problems with that:

- **Three or more staves have to be squeezed.** At 512 px a two-staff system gets about 8 grid
  rows a staff; three staves would get 5 and lose a third of every staff space. Polish dev's seven
  three-staff pages (songs) score about 90 because the pipeline reads only the piano pair.
- **Context across systems.** The idea was to reduce each staff to vectors, attend across staves
  for the system, then across systems for the piece. Checked first (EXPERIMENTS.md, "Does reading
  need context from earlier systems?"): none of the worst bars of six costly Polish pages needs
  anything outside its own system; engravings restate clef, key and ottava at each system. So
  the piece level waits for evidence; the staff level is justified now.

The plan, in stages: (A) per-staff encoding with attention across staves, no piece level; (B) a
piece level only once a benchmark shows errors that need it. Before any training run, small checks
in order: (1) shapes and masks, (2) splitting crops into staves, (3) overfitting 64 systems with a
blank-input control, (4) blanking a staff and the attention across staves on the overfit model,
(5) speed and memory, (6) a 10,000-step race against `Seq2Seq` on identical GPUs.

## The model

Each staff is read as its own image at 256 px (the same pixels per interline as a system at 512),
through `Seq2Seq`'s CNN. Its feature grid (8 rows, width / 16 columns) gets row, column and staff
embeddings. One block is two layers: attention within each staff over all its rows and columns,
then attention across the staves at each column (the same moment in the music). The decoder is
`Seq2Seq`'s and cross-attends to every staff's grid. Blank padding staves are masked, so a batch
can mix staff counts. Input: `StaffImages(pixels (B, S, 1, 256, W), counts (B,))` and widths.
One block has as many encoder layers as `Seq2Seq`: 26.0M parameters, differing by 3,072 (embeddings).

## Step 1: shapes and masks (passed)

- The decoder and generation moved to a base class both models share. `Seq2Seq` is unchanged: its
  seeded initial weights are tensor for tensor and in key order what they were; seq516's
  checkpoint loads strictly; greedy readings of 12 OLiMPiC dev crops match the old code exactly,
  also with start tokens of two lengths. `generate` encodes once.
- `train/test_staff_model.py`, 9 tests: shapes for 2- and 3-staff systems in one batch; padding
  marks blank staves and columns past the width; a blank staff changes nothing, batched or not,
  whatever its pixels; staves do not see each other before the across-staves layer and do after;
  a later token never changes earlier logits; `generate` with start tokens; parameter count. Each
  mask broken on purpose (5 mutations): each time its test fails.
- Real size, batch 10, 1,600 px wide, 600 tokens, bf16, RTX 5080:

| Model | ms a step | Peak memory |
|---|---|---|
| Seq2Seq, 512 px system | 127 | 3.63 GB |
| StaffSeq2Seq, 2 staves | 118 | 3.63 GB |
| StaffSeq2Seq, 3 staves | 164 | 4.70 GB |
| StaffSeq2Seq, 4 staves | 211 | 5.78 GB |

Commit 707d32d.

## Step 2: splitting system crops into staves

Training data are system crops with no staff positions. On real pages the segmenter's layout
gives them (`cpp/src/layout_json.cpp`: each staff's top and bottom line), so only training crops
need them found. `train/seq/staves.py` finds them from pixels; each staff's crop is 15 interlines,
centred on it, so neighbouring staves' crops overlap in the gap between them.

How it got there, on 300 crops a training set (two staves found, of 300):

| Method | OLiMPiC | GrandStaff | PDMX | Smashcima | MusiCorpus (of 53) |
|---|---|---|---|---|---|
| Five evenly spaced ink rows, Otsu threshold, per strip | 300 | 126 | 294 | 110 | 36 |
| Five-line comb on row darkness (sum of teeth) | 292 | 221 | 300 | 300 | 20 |
| Comb scored by its weakest teeth; crop's middle pair kept | 300 | 265 | 298 | 296 | 50 |
| Same, less the darkness between teeth | 300 | 264 | 300 | 293 | 51 |
| Two weakest teeth together (committed) | 300 | 246 | 300 | 293 | 49 |

What each change was for, from looking at failures:
- GrandStaff's crops are small JPEGs (about 260 px, interline 4-7 px) whose blurred lines a
  threshold drops; Smashcima draws some lines faint or broken. The comb on row darkness copes.
- A comb two or two and a half times too wide catches lines of both staves; scoring it by its
  weakest teeth leaves those in the gaps.
- A comb narrower than a blurred line puts every tooth on that line; subtracting the darkness
  between teeth stops it.
- A unit test showed that forgiving one weak tooth let a comb one line off score as the true one
  (a staff crop centred a line off, invisible in the rates above); the two weakest teeth together
  fix it. The staff distances (median 11.6 interlines on OLiMPiC) match the strict method's.
- OLiMPiC and MusiCorpus crops often hold part of a song's voice staff: the adjacent pair whose
  middle is nearest the crop's middle is the system (crops are cut centred on it).
- Most remaining GrandStaff misses are its camera-distorted copies (28 of 35 in one sample).

Its role is a check and a fallback. For training, staff positions will come from the renderer
for the crops we render (PDMX, MuseScore, Smashcima) and from the segmenter, which inference uses,
for OLiMPiC, GrandStaff and MusiCorpus, so training and inference cut staves alike. 6 tests in
`train/test_staves.py`. Commit 2cbceb1. The by-eye check of split crops is deferred to the real
staff positions.

## The segmenter's layout on Polish dev (2026-11-12)

Is the system finding sound? The current segmenter's layouts of the 56 dev pages (from the seq516
scoring): 268 systems; 266 have the page's staff count, and every page's bars come out within one
of gold's but 106. Both exceptions are one bug: a staff found twice, about 10 px apart, in the
page's last system. On 097 the duplicate is a 1-staff system the reader skips (no harm); on 106
the song's voice staff is found twice and the two copies form a 2-staff "system" read as piano (5
bars of nonsense; a three-staff page, outside the two-staff claim). Fix in the C++ layout (merge
staves overlapping by more than half), with the real staff crops.

## Step 3: overfitting 64 systems

Scratch script (`overfit_staff.py`): 16 systems each from OLiMPiC, GrandStaff, PDMX and Smashcima,
split cleanly, labels under 1,000 tokens; no augmentation, no label smoothing; batch 8, AdamW 3e-4;
all 64 decoded greedily at each evaluation. "Exact": the whole reading equals the label; "tokens
right": share of label tokens equal at the same position (harsh: one dropped token shifts the
rest).

Round 1 (constant learning rate, each crop its own width), at 4,000 steps: the staff model 34 of 64
exact, 85% of tokens; a blank-image control **46 of 64**. The control was not blank to the model:
each system's width (its padding mask) still told the 64 apart, enough to memorise them. Not a leak
in real training (width is real information at inference, and 300,000 systems cannot be told apart
by it), but it voids the test: a model with a broken image path could pass by widths.

Round 2: every arm pads all 64 blank to one width (3,712 px for staff crops, 3,904 for whole
systems); cosine decay over 8,000 steps; the blank control's inputs asserted bitwise identical.

| Step | StaffSeq2Seq exact / tokens | Seq2Seq reference exact / tokens |
|---|---|---|
| 1,000 | 3 / 21% | 0 / 17% |
| 2,000 | 26 / 75% | 31 / 84% |
| 3,000 | 36 / 81% | 36 / 78% |
| 4,000 | 46 / 89% | 52 / 91% |
| 5,000 | 59 / 99.9% | 53 / 96% |
| 6,000 | 53 / 90% | 54 / 93% |
| 7,000 | **64 / 100%** | 60 / 99% |
| 8,000 | (stopped at 64) | 56 / 93% |

**Passed.** The staff model reproduces all 64 from their staff images at 7,000 steps; Seq2Seq,
on the same 64 whole crops, peaks at 60 and ends at 56 (the dips are greedy decoding: one early
wrong token derails a system). The blank control, with inputs asserted bitwise identical, must
write one sequence for all 64 however long it trains: after 1,000 steps, 0 of 64 exact and 1
distinct reading. Nothing but the image reaches the model.

## Step 4: blanking a staff, and the attention across staves (inconclusive on an overfit model)

The overfit staff model (rerun to save its weights: 64 of 64 again at 7,000 steps) read the 64
again four ways (`staff_ablations.py`); per staff, the share of gold notes read back (measure,
pitch and duration equal; the parser checked on all 64 labels):

| Reading | Exact | Staff 1 (upper) | Staff 2 (lower) |
|---|---|---|---|
| Intact | 64 | 100% of 1,674 | 100% of 1,458 |
| Upper staff blanked | 10 | 20.4% | 26.5% |
| Lower staff blanked | 46 | 83.2% | 74.3% |
| No attention across staves (each staff's rows attend to their own) | 64 | 100% | 100% |

The prediction (a blanked staff loses its notes, the other keeps its own) holds for a model that
reads, not for one that has memorised 64 labels: any part of the image that tells the systems
apart lets it write a whole label. With the lower staff blanked it still writes 46 systems
exactly, notes it cannot see included; with the upper staff blanked both collapse, the lower staff
it can see too (each bar's upper-staff tokens come first, and greedy decoding derails after
them). Memorising does not need the attention across staves either: the decoder reads both staves'
grids itself. What it shows: the readings depend on both staves' pixels, and the decoder works
without the across-staves layer. The test moves to a model that generalises: the step-6 race model,
on crops it was not trained on, with cross-staff passages compared to the rest.

## Building for the race (2026-11-12)

**Where training's staff positions come from.** The plan was the renderer's positions for our own
crops and the segmenter's for the rest. The segmenter, run through the recognizer on system
crops, takes about 14 CPU-seconds a crop (full recognition, scale retries): some 34 hours for the
training set on 32 cores. On 100 GrandStaff and PDMX crops it finds the system's two staves in 93,
the line finder in 90; where both do (85), their centres agree to a median 0.05 interlines, 83
within half of one. The two disagreements cut both ways: a camera-warped GrandStaff crop whose
staves the segmenter broke into pieces (its lower centre between the staves), and a PDMX crop
whose bass staff the line finder put a line high. So the line finder, about 230 times faster,
gives the positions for every crop, once (`train/find_staff_positions.py`, now in
`scripts/build_seq_data.sh`, 16 minutes); a crop it cannot split is left out. Inference keeps the
layout's positions. Split, of each set's training samples:

| Set | Split | | Set | Split |
|---|---|---|---|---|
| OLiMPiC synthetic | 14,883 of 14,907 | | MuseScore | 52,201 of 52,243 |
| GrandStaff | 25,779 of 32,156 | | unmarked tuplets | 3,981 of 3,990 |
| PDMX | 56,551 of 56,780 | | Smashcima | 13,867 of 14,189 |
| beams | 29,147 of 29,267 | | MusiCorpus | 49 of 53 |
| round | 29,134 of 29,267 | | OLiMPiC scanned dev | 1,429 of 1,438 |
| marks | 28,937 of 29,075 | | | |

GrandStaff loses a fifth, mostly its camera-distorted copies: for a fair race, `Seq2Seq` trains on
the same samples (`train_seq.py --staff-samples-only`): 313,097 in train_seq.sh's mix.

**Augmentation.** `seq.data.augment` splits into `reframe` (margins, rotation, width; it also
returns where each row went: a row moves with the top margin and scales with the height, since
the crop is scaled back to it) and `degrade` (stroke weight, binarizing, capture), drawing in the
same order: 20 seeded outputs bit for bit as before, so `Seq2Seq` training is unchanged. For
staves (`seq.staff_data`): the system scaled to a staff crop's interline, reframed, its centres
moved, degraded (both staves share paper, blur and tilt), then each staff cut 256 px around its
centre. A test cuts 20 augmented samples of a drawn system and finds each staff within an
interline of its crop's middle; with the centres left unmoved it fails. By eye, augmented OLiMPiC
staff crops: centred, the neighbour's nearest lines at the edge, lyrics kept.

**Training and inference.** `train_seq.py --staves DIR` trains `StaffSeq2Seq` on staff crops,
dev check included; samples without positions are left out and counted. A 300-step smoke run on
the full mix trained, checked and saved (21-39 samples/s with a dev check in it; `Seq2Seq` 31).
`seq_pages.py` cuts each system's staves at the layout's positions, mapped into its crop as
training cuts them, and `seq_predict.load_model` builds a staff run's model; a smoke checkpoint
read page 097 end to end. `seq_predict.py`'s own OLiMPiC crop benchmark does not read staff
models yet and says so.

**Duplicate staves.** Not fixed in the C++ layout: one tilted staff read as two chains side by
side, a little apart in height, neither inside the other's extent (its duplicate test) and too far
apart to link (half an interline). Mending the linking changes every page's staves and needs every
page benchmark again. Instead `seq_pages.without_duplicate_staves`: staves overlapping by more than
half their height cannot both be real, so the one in the system with more staves stays. On Polish
dev it changes 097 (a stray 1-staff copy goes; harmless before) and 106 (the voice staff's two
copies no longer form a system read as piano) and nothing else.

All 128 train tests and the eval tests touched pass.

## The crops the line finder could not split (2026-11-12)

**Were the left-out crops the hard ones?** 7,407 training crops (2.8%) had no staff positions,
6,377 of them GrandStaff. By eye (sheets of each set) mostly not: in 7,370 the finder found one
staff of two, the other plain to see: clean Scarlatti, crisp Smashcima, ordinary PDMX and scanned
OLiMPiC. Blurred GrandStaff copies were the hardest, and still readable. The cause: a staff was
kept only if its comb matched at half the strongest staff's, and a staff whose lines beams and
chords cover, or blur fades, matched at a median 0.27 (GrandStaff), 0.44 (PDMX), 0.46 (Smashcima)
of the other. The interline range was not the problem.

**The fix, in three parts, scored against the segmenter.** The reference: the segmenter's staves
on 300 crops, 100 the old finder missed, 100 whose positions moved by more than an interline when
the cutoff was lowered, 100 others (GrandStaff, Smashcima, PDMX, beams, round, marks). Right means
each of the system's staves within half an interline of the segmenter's. Right / wrong / none:

| Finder | Old misses | Moved | Others |
|---|---|---|---|
| Old | 0 / 0 / 100 | 34 / 66 / 0 | 93 / 7 / 0 |
| Cutoff of the system's weakest staff (half the count-th strongest, not the strongest) | 57 / 41 / 2 | 44 / 56 / 0 | 93 / 7 / 0 |
| + rows scored by long ink only (runs a third of the strip wide) | 75 / 23 / 2 | 83 / 17 / 0 | 96 / 4 / 0 |
| + ink no thicker than a staff line (thickness from vertical runs) | 74 / 24 / 2 | 89 / 11 / 0 | 97 / 3 / 0 |
| + the comb penalised for a line a line beyond the staff (tried; within noise, not kept) | 74 / 24 / 2 | 90 / 10 / 0 | 97 / 3 / 0 |

Lowering the cutoff alone brought back the staves and, as many, stacks of ledger lines and chord
clumps taken for staves: averaged darkness cannot tell a row of short thick ink from a long thin
line. Audiveris keeps only thin, long ink for its staff lines; the third and fourth rows borrow that.
The finder kept is the fourth row's.

The segmenter is not always right. Of the 37 disagreements left (with the penalty; 38 without), 17 have the two interlines about
twofold apart; by eye the finder is right in 15 (the segmenter split a warped GrandStaff staff in
two), so the true counts are about 88 / 91 / 97. Of the rest, about a dozen are warped staves a
little over half an interline apart, and about a dozen real errors (a staff a line or two off
beside chords and beams; a 40-line column of tempo marks over two empty bars, PDMX 016467/s2).

The old positions were also about 7% wrong on the crops the old finder split (the "others").

**Found on the way: augmentation erases staff lines.** `degrade`'s stroke thinning (seq.data,
since the first Seq2Seq) dilates the white by `interline * 2 * 0.06` px each way: a 5x5 ellipse at
staff scale, wider than a 2 px staff line. Where its random field leans thin, lines, stems and
ledger lines go. On 60 PDMX crops x 10 seeds, the thinning keeps under 30% of the staff lines'
contrast in 18.5% of crops (applied to half: about 9% of training crops); blur and the rest of
capture's degradation, 1.2%. test_staff_data's augmented-crop test now fails on seed 5 for this
reason (a crop with no staff left, for which the finder rightly finds none). Not yet changed.

## A small end-to-end test on PDMX, staff positions as drawn (2026-11-12)

**Why.** The question is whether reading staff by staff beats reading the system, not how good a
line finder can be. On our own renders the staff positions need not be found: the renderer drew
them. So a first, small test on rendered PDMX only, before any race.

**Positions as drawn.** `build_seq_dataset.py` now rasterizes each system's staff lines alone (the
staff groups' own paths, with the SVG's style and defs) and writes `<sample>.staves.json`
(`[centre, ..., interline]`, in the crop's rows); `find_staff_positions.py` uses that file where it
exists. On 40 scores 155 of 156 crops came out byte-identical to the old build.

**A bug found on the way: crops of several systems.** The one crop dropped, PDMX 000001/s0, was a
system Verovio broke over several lines: a 6870 x 4742 crop of many staves, labelled as one
two-staff system. The builder now drops a crop whose drawn staves outnumber its label's. In
every earlier PDMX set such crops went to training (for Seq2Seq too) with a label for only part of
the image; not yet counted how many.

**The data.** `data/staff_exact/pdmx`, rebuilt from scratch (11 minutes): 56,727 crops, all with
drawn positions, all two-staff. Dev: 1,135 crops of 293 scores (the first 2% of scores after
shuffling with seed 0); race: the other 55,592; 59,596 training samples a pass, with
rhythm-heavy crops repeated.

**How much a staff crop misses.** Each staff crop is 15 interlines tall, about 5.5 interlines of
room beyond the staff's outer lines. On 3,000 crops, with drawn positions, ink lies beyond the
outer staff crops in 18.9% (beyond 1 interline 12.7%, 2: 7.5%, 4: 2.4%), and in the gap between
staves no crop covers in 2.2%. By eye, mostly not music the label holds (tempo-mark columns, chord
symbols, lyrics, fingering); 2 of 16 flagged crops had notes cut, so about 1-2% of crops lose
notes. A handicap for StaffSeq2Seq, small; taller staff crops would remove it.

**A bug found on the way: augmentation's margins.** `reframe` draws margins down to -8% of the
height: it may crop into the system, cutting notes the label keeps (Seq2Seq too, since the
first). For StaffSeq2Seq it can put a staff's centre beyond the crop, and `staff_crops` then cut a
short crop (235 rows): the first run crashed at step ~1,000. `staff_crops` now pads white enough
for any centre; a test with a centre beyond the image fails on the old code. Cutting notes is
not yet changed (nor the stroke thinning above): both arms see it alike.

**The runs.** Both on the local GPU, one after the other, same samples, seed and schedule: batch
10, lr 3e-4, warmup 800, 8,000 steps (about 1.3 passes), dev SER on 500 dev crops every 2,000
(averaged weights). `StaffSeq2Seq` with `--staves`, `Seq2Seq` with `--staff-samples-only` at
height 512 (`runs/staff_e2e2_staff`, `runs/staff_e2e2_system`).

| Step | StaffSeq2Seq loss | dev SER | Seq2Seq loss | dev SER |
|---|---|---|---|---|
| 2,000 | 2.71 | 1.000 | 2.70 | 4.578 |
| 4,000 | 2.29 | 3.521 | 2.31 | 4.514 |
| 6,000 | 2.19 | 1.967 | 2.24 | 2.975 |
| 8,000 | 1.82 | 1.186 | 1.93 | 1.698 |

Neither reads yet: an SER above 1 is output longer than the label, mostly runaway repetition. So
did Seq2Seq trained from scratch before (seq512-516: 3.65-3.93 at 5,000 steps, 0.6-1.8 at 10,000,
0.3-0.4 at 15,000, with other data and batches): 8,000 steps ends before it ever read well. The
averaged weights also lag (EMA decay 0.9995, about 2,000 steps; at 2,000 they still hold a third of
the initial weights). Training losses alike throughout; StaffSeq2Seq's dev SER lower at every check.
Not scored on Polish dev: models this far from reading would say nothing there.

**Is the staff model broken?** Its 8,000-step predictions on 64 dev crops (SER 1.39 there), by eye
beside their labels: the header right (clefs, mostly the key; the meter often wrong), the
two-staff structure and voices right, some right notes and chords, then a measure repeated
until the token limit (12 of 64 ran to 1,023 tokens) or rests where notes are: what an untrained
Seq2Seq does. The staff crops as the model receives them, dev and augmented train: centred on
their staves, at the right scale, the staves in order, the neighbour staff's nearer half
visible as intended. Nothing points to a fault in the staff path; one dev crop (000129/s0) loses
chords high above its upper staff (the margin above). So: train longer, below.

Throughput: the samples/s printed is the average since the start, dev checks included, and a
check of a model that repeats itself decodes 500 crops to the token limit (about 10 minutes):
the apparent halving after the first check is that, not a slowdown.

**Longer: 25,000 steps an arm.** As above but `--steps 25000 --eval-every 5000`
(`runs/staff_e2e3_staff`, `runs/staff_e2e3_system`); the schedule's cosine is stretched to the
new length, so the 8,000-step runs are not a prefix of these.

| Step | StaffSeq2Seq loss | dev SER | Seq2Seq loss | dev SER |
|---|---|---|---|---|
| 5,000 | 1.81 | 2.260 | 1.94 | 3.225 |
| 10,000 | 1.06 | 0.391 | 1.25 | 0.845 |
| 15,000 | 1.00 | 0.137 | 1.10 | 0.263 |
| 20,000 | 1.01 | 0.094 | 1.03 | 0.132 |
| 25,000 | 0.93 | 0.080 | 0.97 | 0.118 |

**On Polish dev.** Both 25,000-step snapshots (averaged weights), read through the segmenter
as `benchmark_pages.sh` does (`seq_pages.py`; StaffSeq2Seq cuts staves at the layout's positions,
not drawn ones). OMR-NED, lower is better, the 49 two-staff pages:

| Gold, alignment | StaffSeq2Seq | Seq2Seq | seq516 (full mix, 150k steps) |
|---|---|---|---|
| corrected, authors' | **31.71** | 45.16 | 10.84 |
| corrected, whole page | **30.73** | 43.76 | |
| print, authors' | **28.84** | 42.95 | 6.97 |
| print, whole page | **27.92** | 41.86 | |
| published, authors' | **53.91** | 63.32 | |

The staff model's lead holds on real prints, and grows: 30-33% lower than Seq2Seq's, against
32% fewer errors on PDMX dev. Trained on drawn positions, it reads at the segmenter's. Three-staff
pages: 90.9 against 91.2 (neither has seen three staves; seq516 90.3). Both are far from seq516,
which trained on the whole mix for six times as long: this says which reader learns faster from
the same PDMX renders, not what either would reach. One seed each.

**The line finder against drawn positions.** On all 56,727 PDMX crops of
`data/staff_exact/pdmx`, the finder (`seq.staves.system_staves`) beside the positions drawn:
56,688 right (99.93%: each staff within half an interline), 14 wrong (11 by more than an
interline, 5 by more than five), 25 not found. Against the segmenter it had looked 97% right
on ordinary crops: most of that gap was the segmenter's. PDMX is the easiest set (clean
renders); GrandStaff's camera-warped copies and the scans are where it is still unmeasured.

**Drawn positions from MuseScore and Smashcima too.** `build_musescore_crops.py` takes each
staff's middle line from the SVG's StaffLines (whose units are the PNG's pixels) and
`build_smashcima_crops.py` from each StaffVisual's coordinate system, its height averaged along
the staff (a hand's lines slope); both follow the crop through its cut, resize and margins
(`build_seq_dataset.row_resized`: cv2.resize scales pixel centres) and write
`<sample>.staves.json` as the Verovio builder does (`write_sample`). `Staves` and `staff_count`
moved to `seq.staff_positions`, free of torch, which Smashcima's environment lacks. On 40
scores each (136 MuseScore crops, 35 Smashcima): every crop byte-identical to
`data/seq516f_data/seq2`'s, and the finder within 0.06 interlines of every drawn staff
(mean offset under 0.01 interlines, interlines within 4%). A test puts 2-px staff lines on a
page and finds each recorded centre on its middle line after the crop (atol 0.6 px); dropping
the half-pixel of `row_resized`, or a 3-row shift, fails it.

## Augmentation fixed: it no longer erases staff lines or cuts notes (2026-11-13)

Both bugs found above, in `seq.data` and so in both arms and in every Seq2Seq since the first.
Every measurement here is on crops at staff scale (an interline of 17 px, as Seq2Seq at 512).

**Stroke thinning.** At this scale PDMX's staff lines are 1-3 px (of 60 crops, 11 at 1 px, 43
at 2, 6 at 3), and the thinning kernel's radius is 2 px: it can only erase them. On 60 PDMX
crops x 10 seeds, `stroke_weight` alone left under 30% of the lines' contrast in 18.5% of
crops. Capping the thinning at half strength fixed that (0%), but through all of `degrade` it
still left gray lines for the binarization to whiten (test_staff_data's seed 5: every line
gone). A kernel limited to the crop's line thickness thins almost nothing, measuring the same
as no thinning at all. So seq crops are now thickened, never thinned (`stroke_weight(thin=False)`;
the segmenter's augmentation is unchanged). Through all of `degrade`, crops left with under 30%
of their line contrast: 12.3% before, 7.7% now. The rest is capture's ink tone, paper and blur,
which fade a 1-px line on its own as a soft scan does (blur alone: 1.2% of crops under 15%),
not erasure.

**Margins.** `reframe` draws each margin from -8% to +12% of the height; a negative one now cuts
only blank rows (`blank_margins`: rows with nothing darker than mid-grey). Draws that cut ink
before, over 300 training crops x 10 draws a set: PDMX 6.2% (by over an interline 0.9%),
MuseScore 5.4% (0.8%), Smashcima 6.0% (1.1%), GrandStaff 5.8% (1.1%), and OLiMPiC 36.3% (11.9%),
whose crops are cut tight to the ink. Random draws are unchanged; only the depth of a cut is
limited.

Tests (`test_seq_data.py`): a crop cut tight to its outer staff lines keeps them through 200
draws, and unthinned stroke weight never lightens a pixel; both fail on the old code.
test_staff_data's seed 5 passes again.

## Staff positions where none are drawn: GrandStaff and MusiCorpus (2026-11-13)

**A check that needs no truth.** In each of 8 vertical strips, the comb (seq.staves) at each
staff's centre, best within half an interline, against the best a line up or down; a staff is
off where the shifted comb wins in most strips. On 400 PDMX crops it flags none of the drawn
positions and all 400 of the same shifted by an interline. But it shares the finder's notion of a
line: on GrandStaff it passed a finder staff placed on a stack of ledger lines. Used to sample
by, not as truth; the verdicts below are by eye.

**MusiCorpus (53 training crops, handwritten scans).** 1 flagged, by eye a bass staff a line low;
the other 52 sit on their lines. Its staff boxes (`subdivisions.image.json`) include the notes
around a staff, so they give no exact positions either. Finder kept.

**GrandStaff (32,156 training crops: 16,130 clean renders, 16,026 distorted).** A first pass
said the finder was wrong on about 5% of clean crops and 20% of distorted, but it read
`seq516f_data/staff_positions_v2`, written on 2026-11-12 by an earlier finder. Today's finder
(4e1f73e) put every strip of the examples looked at on the right lines; rerun on the whole set,
the check flags 0.25% of clean crops and 11.6% of distorted. The segmenter (`runs/finetune`, the
recognizer's layout) ran on 600 crops, 150 each of clean/distorted x flagged/not by the stale
positions; on the 516 where it found exactly two staves, the finder agreed on 435 (a staff within half an
interline, interlines within 10%); on the clean crops the old positions had flagged, 116 of 141,
from 2.

**What the finder still got wrong: merged ledger lines.** By eye on flagged distorted crops, a
staff a line high, its top tooth on the ledger lines of a beamed group. Blur merges neighbouring
notes' ledger lines into runs over a third of a strip, long enough to pass as staff-line ink, and
where the staff's own bottom line is faint (blur, beams over it) the comb shifted up matches
better. Two other suspects measured and found minor: the profile's neighbourhood mean (beams and
chords inside a staff raise it, so its lines nearby fade; without it, 446 agreeing, no change in
flags) and the line thickness estimate on blurred copies (7-9 px; capped at 3, no better).

**Three changes to seq.staves**, each measured on 1,500 clean and 1,500 distorted GrandStaff
crops, the segmenter's 516, and 3,171 crops with drawn positions (3,000 PDMX, the Smashcima and
MuseScore test builds), then on every set the finder serves:

1. Staff-line ink must run across the whole strip, not a third: segmenter agreement 435 -> 459;
   90% of the strip did as well (457), 60% less so (453). Drawn crops all right throughout.
2. But on OLiMPiC's scans, thousands of pixels wide, a strip is 340-640 px and a slight skew
   moves its lines more than the row of tilt allowed: 24 of 1,438 dev scans no longer found.
   Allowing tilt in proportion to the strip's width broke drawn PDMX crops (9 of 3,171 not
   found); looking at crops taller than 320 px shrunk to 320 lost none of the scans, and kept
   every drawn crop (at 256, 5 thin-lined PDMX crops were not found).
3. Shrinking doubled the interline's error on drawn PDMX (median 1.8% -> 2.4%, p99 4.1% -> 6.3%),
   which showed a bias there all along: lines a few rows thick make the comb's best match flat
   over a range of spacings (9.5-10.5 for a true 10), and argmax took the narrowest. Now the
   middle of the spacings matching within 3% of the best: median 0.6%, p99 2.7%; agreement 463.
   Centres, found to a row of the shrunk crop, are 0.05 interlines off at the median (p99 0.14),
   from 0.02: nothing at a staff crop 15 interlines tall.

By eye, where old and new disagree: 8 of 8 GrandStaff crops right with the new (5 of them, both
clean ones among them, the old on a ledger stack); OLiMPiC written, the 2 crops the new finds no
staves in had wrong old positions, the moved ones look right; the scans that moved mostly sit
better. Against the same finder with third-of-strip ink: GrandStaff 1,207 crops moved, OLiMPiC written 1, scans 9,
MusiCorpus 0, none lost. The check still flags 6.9% of distorted GrandStaff crops (103 of 1,500,
with the new finder's own profile; each finder's check favours it, so flags only compared like
for like): by eye mostly tilted or curved copies, which one straight centre per staff cannot fit
in every strip, the positions right in the middle; a staff crop of 15 interlines holds them.
Positions for the rebuilt sets: `seq516g_data/staff_positions_v2` (the build's own
`staff_positions` ran during these edits, with change 1 alone: 24 scans missing).

The segmenter's slowness here (600 crops in about 20 minutes beside the rebuild) is the shipped
CPU pipeline: a full-resolution network pass per crop (1.2-1.4 s on 2 threads), up to 8 more at
other scales when fewer than two staves are found at the first, and parallel workers limited by
memory bandwidth.

## The race, staff arm: 50,000 steps, and what it gets wrong (2026-11-13)

`runs/race_staff`: StaffSeq2Seq on the full `train_seq.sh` mix of `data/seq516g_data`, positions
from `staff_positions_v2`, batch 10, lr 3e-4, warmup 4,800, 50,000 steps, seed 0, local GPU
(about 4.5 h). The Seq2Seq arm (`runs/race_system`, `--staff-samples-only`, `--height 512`, same
samples and schedule) followed it on the same GPU.

| Step | 5k | 10k | 15k | 20k | 25k | 30k | 35k | 40k | 45k | 50k |
|---|---|---|---|---|---|---|---|---|---|---|
| OLiMPiC scanned dev SER | 3.914 | 1.203 | 0.261 | 0.185 | 0.145 | 0.127 | 0.117 | 0.100 | 0.100 | 0.098 |

**Polish dev** (50,000-step averaged weights, through the segmenter as before; OMR-NED, the 49
two-staff pages): print gold 11.58 (whole-page 10.82), corrected 15.47 (15.09), published 43.71.
The 25,000-step PDMX-only snapshot was at 28.84 print, seq516 (150,000 steps) at 6.97. The staff model is
ahead of its 25k self on all 49 pages, ahead of seq516 on 3 and behind it on 42; 25 pages are under 10,
none over 60; the worst 10 pages hold 48% of the summed OMR-NED. Three-staff pages 91.2 (never trained on).

**Polish: what it misses.**
- *Note fates* (`eval/note_errors.py`, print gold, 49 pages): 13,695 right; missing 902, extra 780,
  other pitch 472, duration 246, onset 244, octave 116. seq516: 14,667 right; 430, 349, 236, 128,
  134, 80. The staff model makes about twice seq516's errors of every kind. OMR-NED charges
  most for inserted and deleted notes (75% of its cost, as for seq516).
- *Unprinted tuplets are the largest single cause.* A run of triplets or sextuplets shows its
  number for the first group or two only; after that the staff model writes plain eighths
  (page 003: measure 1 read as triplets, measure 2 as eighths), and every onset after them
  shifts, so each note counts as missing and extra at once. Of 1,373 notes in tuplets in the gold
  it reads 1,040 as tuplets, seq516 1,272. Seven pages where it loses them (003, 056, 081, 087,
  088, 096, 110) hold 41% of its gap to seq516; page 003 alone is 29.5 against 1.4. Without
  those pages: 9.2 against 6.0.
- OMR-NED's tuplet edits agree: tuplets edited 182 times, inserted 140 (seq516: 45, 42). Beam,
  accidental and tie edits are near seq516's (beam 265 vs 255, accidental deleted 120 vs 116).

**OLiMPiC dev: what it misses** (615 crops, read as the dev check reads them, SER 0.0982;
token edits by Levenshtein alignment, `scratchpad dev_patterns.py`):
- By kind of token, share of all edits (and per gold token of that kind): durations 18% (6.7%),
  tuplet tokens 17% (43%), pitches 12% (5.3%), slurs 7% (27%), arpeggios 5% (33%), ties 4% (26%),
  staff tokens 4% (8.5%), rests 3.6% (14%). Most are missed tokens, not substituted ones.
  Notes and rhythm alone (pitches, durations, rests, chords, dots, accidentals, staff, measure,
  backup/forward): SER 6.5%.
- Ties and slurs are confused both ways (tied->slur 173, slur->tied 150), and one tuplet ratio
  is written as another that means the same thing (3in2 -> 6in4, 209). Durations go wrong one
  value at a time (quarter->half 142, quarter->eighth 66).
- Pitch substitutions: an octave 133, more than an octave 98, a step 90, two steps 85.
- *Notes far from the staff* (`scratchpad edge_checks.py`; a note's staff carried from the last
  `staff:N`, as LMX writes it only on a change). Pitch tokens on the staff are wrong 3.4% of the
  time. Between the staves it stays about 3% at any distance (engravers move such notes to the
  nearer staff, so none is more than three ledger lines out). Outside the system (above the
  treble, below the bass) it climbs: 4% one step out, 6-10% at three to six, 15% and more past
  eight, with no step where the crop ends (eleven steps). Much of the climb is ottavas:
  OLiMPiC's labels are at sounding pitch, and in the 24 crops with an octave shift, notes three
  or more ledger lines outside are wrong 63% of the time (12% elsewhere). By eye (5989993
  p2-s3): the *8va bassa* below the bass staff is cut off by its staff crop's lower edge, only
  the top of the 8 left, and the lowest notehead clipped; the system crop shows both. Without
  the octave-shift crops the climb is milder (4% near, 6-10% at three to seven steps).
- *Error along the crop is mostly a mix of crops.* By tenth of the crop, header tokens left
  out: long crops (350+ tokens) 7% in the first tenth, then 10-12%; medium 5.2% rising to 8.2%;
  short flat at 5-7%. At the same number of tokens decoded (100-150), long crops are at 12%,
  medium 6.6%, short 5.4%: long crops are denser music, not later in a drifting decode. The
  earlier 5.7%-to-12.5% rise mixed the easy header into the first tenth and long crops into the
  rest. Staff drift across the finder's strips does not predict late errors (rank correlation
  -0.01; 0-0.25 interlines of drift: 7.5% in the last 30%, over 1 interline: 7.6%).
- Bass staff slightly worse than treble (10.7% vs 9.2% edits per gold token; this split takes a
  token's staff from the next `staff:N`, so it is approximate). Measures are dropped in 17 crops and added in 3, of 615.
- Error is concentrated by song: three of 46 songs hold 35% of all edits; without them SER is
  7.7%. By eye: 6801790, sextuplets of 32nds numbered once, read without the tuplet (895 tuplet
  tokens missed); 6581327, two-note half-note tremolos read as beamed 32nds; 6011095, ten-note
  arpeggiated chords several ledger lines below the bass staff, notes dropped from them.
- Things it rarely gets: hidden objects (`print-object:no`, 94% wrong: nothing to see), strong
  accents (65%), measured tremolos (62%), `forward` (71%, invisible rests).

Next, when the Seq2Seq arm finishes: the same analysis of it, so that what belongs to staff
crops and what to this mix and length can be told apart (seq516 had 150,000 steps; the
tuplet loss may simply be training length). If unprinted tuplets stay the staff model's own
weakness, one hypothesis is that a staff crop leaves out the number printed on the other staff
or far above it; that is a guess until the arms are compared.

## Ties and slurs: the labels, the system's edges, and what the staff model misses (2026-11-13)

**Why.** Tie against slur looks like a simple rule (adjacent notes of the same pitches: tie;
otherwise slur), yet ties and slurs were 11% of the staff arm's OLiMPiC dev edits. Three
questions: do the labels follow the rule, how many arcs are open at a system's edge (a half arc
the crop shows only in part), and what the model gets wrong.

**How.** `scratchpad arcs.py`: each start paired with its stop in the same voice, then leftovers
across voices (a tie into another voice, a slur from hand to hand; ties by pitch, slurs in
order); what is still unpaired is open at an edge. A slur is *tie-like* if its two events are
adjacent in the voice and have the same pitches; a tie is *odd* if its events are not adjacent.

**The labels follow the rule.**

| Set | Crops | Tie-like slurs (of slurs) | Odd ties (of ties) | Arcs open at an edge |
|---|---|---|---|---|
| PDMX (Verovio) | 56,727 | 3.9% | 0.5% | 10.2% |
| MuseScore | 52,243 | 3.9% | 0.4% | 0.0% |
| Smashcima | 14,189 | 3.9% | 0.4% | 10.8% |
| OLiMPiC synthetic, train | 14,907 | 2.1% | 0.9% | 10.9% |
| GrandStaff | 32,156 | (no slurs) | 0.1% | 0.0% |
| MusiCorpus | 53 | 0.7% | 4.8% | 10.2% |
| OLiMPiC dev (written labels) | 1,422 | 2.9% | 3.6% | 9.6% |

Relabelling slurs as ties would change little; label noise is not why the model errs.

**Open arcs, set by set.**
- *PDMX (Verovio):* labels keep them, and the images draw the half arcs (the builder draws
  them from the neighbouring measures, `with_neighbours`). Checked by eye on two crops
  (000086/s2, 000087/s2).
- *MuseScore:* the builder leaves out systems with an open arc (`open_at_an_edge`), since
  MuseScore engraving one system alone draws none.
- *GrandStaff: open ties are drawn but not labelled.* Its labels keep only ties that close in
  the crop: on 3,000 crops, 3,642 tie starts in the kern sources against 3,252 in the labels
  (and stops equal to starts), so about 11% of its ties are missing. Its images draw their half
  arcs: by eye, beethoven sonata12-1 maj3_down_m-212-216 has ties running off the right edge in
  both hands and no tie token. 32,156 training crops teach that a half arc at the edge means
  nothing, against PDMX's, which label them. GrandStaff has no slurs in kern, labels or images
  (consistent; it teaches nothing about slurs).
- *Smashcima:* labels keep them (10.8%); not checked by eye whether the fork draws them.
- `TODO.md`'s note (2026-11-09) that neither engraver draws a half arc is out of date for
  Verovio and MuseScore.

**What the staff arm gets wrong** (OLiMPiC scanned dev, 615 crops, 50,000-step snapshot).
Gold arc tokens read wrong (substituted or missed): ties 18.4% of 2,454, slurs 16.6% of 3,786,
tie-like slurs 18.9% of 106; arcs open at an edge 30.4% of 369. Edge arcs are about 6% of arc
tokens and about a tenth of arc errors. Mid-system, most errors are arcs not written at all:

| Gold | Right | Not written | Read as the other | Other |
|---|---|---|---|---|
| Tie (2,454 tokens) | 81.6% | 9.9% | 6.7% | 1.8% |
| Slur (3,892 tokens) | 83.3% | 11.4% | 3.7% | 1.6% |

So the confusion between ties and slurs is the smaller part. Per arc (both ends in the
system), the missing tokens are more often one end than both:

| Gold | Read whole | Both ends missed | Start only missed | Stop only missed |
|---|---|---|---|---|
| Tie (1,280 arcs) | 85.9% | 5.5% | 5.2% | 3.4% |
| Slur (1,893 arcs) | 80.5% | 3.4% | 6.2% | 9.9% |

A slur is rarely overlooked altogether (3.4%); far more often one end is put on another note
(a stop missed here, one written elsewhere: 381 extra slur tokens). Where a slur starts and ends
is the slur problem, not whether it is there.

What the wholly missed arcs are. The six crops with the most (one per song) show stacks of ties
between chords (6816059 p2-s4, 6652787 p8-s3, the latter across a double barline and a change
of meter), long slurs over several bars in the bass (6505088 p4-s4) and slurs weaving between
two voices of sixteenths (6982743 p2-s1). But per arc, chords and barlines are not where it
fails: ties in a chord are wholly missed 4.7% of the time, on a single note 8.1%; ties across a
barline 2.9%, within a bar 6.9%; slurs over three bars or more 11.8% (of 17), otherwise 3-4%.
Crops with many chords simply have many arcs to miss. No single kind of arc explains it.

**Fixes made (2026-11-13).**
- *GrandStaff's open ties.* They are lost in OLiMPiC's build itself: music21 reads the kern's
  `[` and writes `<tie type="start">`, and MuseScore 3.6.2's normalisation drops a tie with no
  note to end on. Rather than put tokens back into the LMX by matching kern notes to it,
  `build_grandstaff_written.py` now leaves such systems out, as `build_musescore_crops.py`
  leaves out its own (`open_at_an_edge`). `seq.kern` counts `ties_at_edges` (ties paired by
  pitch within a staff, `_` both ending one and starting the next; five tests in
  `test_rebuild_grandstaff_lmx.py`). Of GrandStaff-LMX's 41,598 training systems, 3,477 have
  one; after the other filters 3,213 are left out and 29,500 kept (was 32,156). On 3,000 kept
  crops, tie starts in kern and labels now agree (2,818 against 2,811, from 3,642 against
  3,252). Built into `data/seq516g_data/grandstaff_written_v2`, positions in
  `staff_positions_v2/grandstaff_written_v2.json`; for the next runs, not the race's.
- *Smashcima's open arcs,* by eye on six crops (three ties into the next system, three slurs
  from the last): each draws an arc to or from the edge (000777/s0's reads more like a whole
  slur from the first note). Labels and images agree.


## The race, Seq2Seq arm, and the two arms' errors side by side (2026-11-14)

`runs/race_system`: Seq2Seq at height 512 on the samples with staff positions
(`--staff-samples-only`), the staff arm's data, seed and schedule, 50,000 steps, local GPU (about
5.5 h). Checkpoints verified (`verify_ckpt.py`: both arms' averaged, best and resumable last).

| Step | 5k | 10k | 15k | 20k | 25k | 30k | 35k | 40k | 45k | 50k |
|---|---|---|---|---|---|---|---|---|---|---|
| Staff arm, OLiMPiC dev SER | 3.914 | 1.203 | 0.261 | 0.185 | 0.145 | 0.127 | 0.117 | 0.100 | 0.100 | **0.098** |
| Seq2Seq arm | | | 0.314 | 0.188 | 0.143 | | | 0.111 | 0.111 | 0.110 |

**Polish dev**, 49 two-staff pages, OMR-NED: print gold 12.28 (whole-page 10.90) against the staff
arm's 11.58 (10.82); corrected 17.08 against 15.47; published 44.51 against 43.71; seq516 6.97
(print). Page by page the staff arm is better on 17 pages, worse on 20 (by more than 1). On Polish
the two designs are level; on OLiMPiC dev the staff arm leads by about 10%.

**Note fates on Polish** (`eval/note_errors.py`, print gold):

| | Right | Missing | Extra | Other pitch | Duration | Onset | Octave |
|---|---|---|---|---|---|---|---|
| Staff arm | 13,695 | 902 | 780 | 472 | 246 | 244 | 116 |
| Seq2Seq arm | 13,763 | 837 | 779 | 515 | 251 | 196 | 113 |
| seq516 (150,000 steps) | 14,667 | 430 | 349 | 236 | 128 | 134 | 80 |

**The same errors, mostly.**
- *Unprinted tuplets are not the staff design's.* Of Polish dev's 1,373 notes in tuplets the
  staff arm reads 1,040 as tuplets, Seq2Seq 1,080, seq516 1,272. On OLiMPiC dev tuplet tokens are
  wrong 43% of the time for the staff arm, 41% for Seq2Seq. Both arms lose them alike at 50,000
  steps: training length or data, not reading staff by staff.
- *Notes beyond the system: the crop is a part, not the cause.* Seq2Seq's crop reaches 7
  interlines beyond the staves (the staff crop 5.5), yet far-outside notes (three ledger lines or
  more) are wrong 30% of the time against 33%. Under ottava signs 51% against 63%: seeing the sign
  helps, but half are still wrong. Elsewhere far notes are worse for Seq2Seq (16% against 12%).
  E1 should help ottava passages somewhat; it will not fix them.
- *Ties and slurs alike:* tie tokens wrong 18.9% against 18.4%, slurs 15.4% against 16.6%, arcs at
  an edge 27.1% against 30.4%; the same tie/slur swaps.
- *The same worst songs:* 6581327 (measured tremolos; Seq2Seq worse, 48.7% against 28.5%),
  6011095 (big arpeggiated chords, 17.0% against 16.7%), 6801790 (sextuplets numbered once, 20.5%
  against 20.8%), 6499366 (49.8% against 40.2%).
- *Polish OMR-NED edits* (`allops6`, print gold): inserted and deleted notes 10,841 against the
  staff arm's 10,354 cost units; beams 282 against 265; tuplets inserted 142 against 140.

**Where they differ.**
- *Pitch by a step:* Seq2Seq reads a pitch a step off 286 times on OLiMPiC dev, the staff arm 90;
  pitch tokens on the staff wrong 5.0% against 3.4%. A staff crop gives each staff its own 256 px:
  the same pixels per interline as a system at 512, but the CNN and attention see one staff at a
  time. On Polish the gap is smaller (other pitch 515 against 472).
- *The bass staff:* Seq2Seq 12.8% of gold tokens against 9.6% on the treble; the staff arm 10.7%
  against 9.2%.
- *Hidden objects:* Seq2Seq writes 326 `print-object:no` (hidden rests) where the label has none;
  the staff arm 23.
- *Late in long crops:* Seq2Seq's error in the last tenth of a crop is 18.3% (the staff arm's 12.5%);
  by tokens decoded in long crops, 16.4% against 14.1% after 350 tokens.
- *Tuplet ratios:* the staff arm writes `6in4` for `3in2` 209 times, Seq2Seq 59 (the same rhythm;
  Polish's tuplet edits 182 against 71). Seq2Seq has more `2in1` read as 32nds (67 against 31,
  measured tremolos).

**What it means.** At 50,000 steps on this mix, reading staff by staff is about as good as reading
the system: a little better on OLiMPiC (pitches, the bass staff, long crops), level on Polish. The
large gap to seq516, about twice its errors of every kind for both arms, belongs to training
length (T7 tests it) or data, not to the design. Unprinted tuplets are the clearest case.

## Why the staff arm leads on OLiMPiC: two hypotheses tested (2026-11-14)

The staff arm's lead over Seq2Seq at 50,000 steps is on OLiMPiC dev (SER 0.098 against 0.110),
not on Polish dev (11.58 against 12.28 print, 17 pages better, 20 worse). It comes from pitches a
step off (90 against 286), the bass staff (10.7% against 12.8% of gold tokens), hidden rests
written where none are (23 against 326) and the end of long crops (12.5% against 18.3% in the
last tenth).

**Hypothesis 1: a fixed frame for pitch.** A staff crop is centred on its staff, so each feature
row always stands at the same height relative to the staff's lines, and the row embedding can
carry the line position; in a system crop the staves sit at heights that vary with margins and
the gap between them (3 to 11 interlines), so Seq2Seq must find the lines first. The bass staff,
whose height depends on the gap above it, varies most. *Test* (`runs/overnight_2026-11-14/
frame_test.py`): on the 615 OLiMPiC dev crops, each staff's centre as a share of the crop's
height (line finder positions), in fifths per staff, against the share of that staff's pitch
tokens read a step off.

| Bass staff, by its height in the crop (fifths) | 1st (highest) | 2nd | 3rd | 4th | 5th |
|---|---|---|---|---|---|
| Seq2Seq: a step off | 2.4% | 1.4% | 0.8% | 0.7% | 1.0% |
| Seq2Seq: wrong at all | 9.9% | 8.3% | 6.2% | 5.6% | 5.7% |
| Staff arm: a step off | 0.3% | 0.4% | 0.1% | 0.1% | 0.4% |
| Staff arm: wrong at all | 8.3% | 5.6% | 3.9% | 4.7% | 4.9% |

Seq2Seq's step errors on the bass staff move with its height, the staff arm's do not: as the
hypothesis predicts. *Weak*: OLiMPiC's crops are cut alike, so the fifths span little (centres at
0.32 and 0.67 of the height, the outer fifths holding the few that differ), and crops whose staves
sit unusually may differ in other ways (denser music); both arms' "wrong at all" also rise in the
first fifth. The treble staff shows little (Seq2Seq 0.5%, 0.1%, 0.4%, 0.4%, 1.0%).

**Hypothesis 2: on Polish the staff arm is held back by the segmenter's staff positions** (a crop
centred a line off loses the frame; Seq2Seq does not care). *Test* (`positions_test.py`): the 239
system crops the staff arm read on the 49 two-staff pages, rebuilt from the layouts tonight's
scoring saved, the segmenter's staff centres against the line finder's on the same crops.
**Refuted**: the largest disagreement on any page is 0.34 interlines (median page 0.14); no crop
is off by half an interline; the finder finds every system. Two independent methods agree, so the
positions are right, and the lead's absence on Polish needs another cause. A guess, untested: the
staff arm's advantage is partly one on familiar layouts (OLiMPiC dev is the same source as
OLiMPiC's synthetic training crops, at weight 2 in the mix); Polish's older prints are not.

**Ways to give a system model the staff model's properties without cutting staves** (ideas, not
run; all keep the whole system crop, so nothing beyond the staves is lost):
1. *Relative vertical positions:* in Seq2Seq's encoder, replace the absolute row embedding with a
   learned attention bias by vertical distance, so heights are read relative to the lines
   wherever the staff sits. Needs nothing at inference; the cheapest and most direct test of
   hypothesis 1.
2. *Staff-relative position embedding:* each feature row embeds its height relative to the
   nearest staff's centre, in interlines, and which staff (needs staff positions).
3. *Straightened crops:* stretch the system crop vertically so each staff's centre lands on a
   fixed row at a fixed interline (piecewise linear; varying along the width would also take out
   a slight warp). Preprocessing only; needs staff positions.
4. *Staff lines as an auxiliary task:* a training-only head predicts the staff lines' positions
   from the encoder's features (labels free from the drawn positions), pushing the encoder to
   localise lines.
5. *Staff lines as input:* a second input channel with the line finder's staff-line ink.
6. *The staff model's attention pattern:* factorise Seq2Seq's encoder attention into within a
   band of rows about a staff tall, then across bands at each column.
Order proposed: 1, then 3 if 1 does not help; the night's T2, T3 and T5 bear on 6.

## The outer-notes set: the staff model writes no ottava at all (2026-11-14)

Phase A's A1 and A2: both race arms (50,000 steps) on `eval/outer_notes.py` (OLiMPiC dev's 1,422
systems, synthetic and scanned, labels with pitches as printed and ottava tokens) and
`eval/tuplet_bars.py`. The baselines for T1 and the tuplet runs.

| | Staff arm | Seq2Seq arm |
|---|---|---|
| SER, all 2,844 crops | 0.089 | 0.097 |
| Notes under a sign, wrong (948) | **100.0%** | 40.2% |
| Notes far outside the system, wrong (3,606) | 10.6% | 13.0% |
| All other notes, wrong (158,426) | 3.0% | 3.6% |
| Ottava tokens written where no sign is | 0 | 298 |
| Ottava tokens written at all | **0** | 1,115 (labels: 948) |
| Bars with tuplets, numbers shown, right rhythm (1,180) | 35.2% | 28.2% |
| Bars with a hidden number, right rhythm (340) | 59.7% | 52.4% |
| Bars without tuplets, right rhythm (9,308) | 74.9% | 75.0% |
| Tuplet-ratio tokens read (23,420) | 52.6% | 47.6% |

**The staff arm writes no ottava token in any of the 2,844 crops.** Not a pipeline fault: the
vocabulary has them, training labels have them (1,264 of the first 3,000 `marks` crops), and
Seq2Seq, trained on the same samples, writes them. Fed the labels (teacher forcing), on 12 `marks`
training crops with 195 `ottava:8va` tokens the staff arm gives the token a median probability of
0.90 where it belongs and ranks it first 91% of the time (Seq2Seq 0.90, 95%): it reads signs it can
see. By eye on OLiMPiC dev (6412767 p8-s4): MuseScore sets the `8` above the highest notes, at the
system crop's top edge; the top staff's crop cuts it off (a speck left), while `marks` draws its
signs near the staff, inside the crop. On OLiMPiC's engraving the staff arm never sees the sign,
and has learned to write no token it cannot see (likely, not checked: OLiMPiC's synthetic
training crops, at weight 2, label ottavas whose signs their staff crops cut off, the same
engraving). So the staff arm reads ottava passages an
octave off on every OLiMPiC-style page; Seq2Seq, whose crop reaches 7 interlines beyond the
staves, reads 60% of their notes right. T1 (the outer staves' crops slid out by an interline)
is judged first on this row.

**Tuplets.** Bars with a hidden tuplet number are read right more often than bars with every
number shown, by both arms: the hidden-number bars are mostly simple triplet runs, the shown ones
include sextuplets, mixed tuplets and the like. Both read about three bars in four without
tuplets right; with tuplets, the staff arm is ahead (35.2% against 28.2% shown, 59.7% against
52.4% hidden).

## The attention across staves switched off at inference (A3, 2026-11-14)

The staff arm's 50,000-step snapshot read with each block's `across_staves` layer skipped (the
grid passes through unchanged; `runs/overnight_2026-11-14/without_across.py`), against itself
intact. Step 4 again, on a model that reads (on the overfit model it was inconclusive).

| | Intact | Without attention across staves |
|---|---|---|
| OLiMPiC scanned dev SER (615) | 0.098 | 0.560 |
| Edits per gold token, upper / lower staff | 9.2% / 10.7% | 41.8% / 75.2% |
| Crops read exactly | 90 | 5 |
| Crops with the measure count right | 595 | 332 (216 with more) |
| Invisible-rest `forward` tokens written where none are | 44 | 8,061 |
| Outer-notes set SER (2,844) | 0.089 | 0.527 |
| Bars without tuplets, right rhythm | 74.9% | 25.6% |
| Bars with tuplets (numbers shown / hidden), right rhythm | 35.2% / 59.7% | 2.2% / 3.5% |

The trained model leans hard on the layer, the lower staff most (a guess, not tested: the
label gives each bar's upper-staff tokens first, so where the reading of the lower staff is in
the bar may come from the upper staff's columns). This says the
layer is used, not that it is needed: a model trained without it may learn the same from the
decoder's view of both grids. T5 (trained with `--across-columns 0`) answers that.

## The overnight runs at 20,000 steps: too short to test what they were for (2026-11-14)

Eleven 20,000-step runs on RTX 5090 pods (`docs/history/EXPERIMENTS_STAFF_MODEL_PLAN.md`; the race's data with
`grandstaff_written_v2`; warmup 4,800, cosine to 20,000; results in R2 and
`runs/overnight_2026-11-14/r2/runs`). Dev SER is OLiMPiC scanned dev (615); the rest is the
outer-notes set (2,844 crops) and its tuplet bars (`tuplet_bars.py`).

| Run | Dev SER | Outer SER | Under a sign | Far outside | Other notes | Tuplet bars, shown / hidden | Bars without tuplets |
|---|---|---|---|---|---|---|---|
| T0 baseline, seed 0 | 0.271 | 0.241 | 100% | 29.0% | 10.7% | 0.0% / 0.6% | 44.9% |
| T0b baseline, seed 1 | 0.287 | 0.262 | 100% | 32.1% | 12.4% | 0.0% / 0.0% | 40.5% |
| T0c baseline, seed 2 | 0.250 | 0.222 | 100% | 28.0% | 10.3% | 0.0% / 0.6% | 44.9% |
| T1 outer crops slid out | 0.278 | 0.251 | 100% | 28.1% | 11.1% | 0.0% / 0.9% | 45.0% |
| T2 two blocks | 0.259 | 0.235 | 100% | 26.9% | 9.8% | 0.0% / 0.3% | 46.2% |
| T3 groups of 5 columns | 0.272 | 0.244 | 100% | 28.5% | 10.6% | 0.0% / 0.0% | 44.9% |
| T5 no attention across staves | 0.285 | 0.271 | 100% | 35.9% | 12.8% | 0.0% / 0.0% | 40.8% |
| T6 `unmarked` at weight 3 | 0.282 | 0.260 | 100% | 32.9% | 12.5% | 0.2% / 0.3% | 40.9% |
| T9 batch 20, lr 4.2e-4 | **0.123** | 0.124 | 100% | 11.6% | 4.5% | 17.6% / 45.9% | 69.1% |
| T4 Seq2Seq baseline | 0.296 | 0.279 | 100% | 46.9% | 16.2% | 0.0% / 0.0% | 38.2% |
| T10 Seq2Seq, relative rows | 0.276 | 0.252 | 100% | 36.8% | 13.3% | 0.2% / 0.3% | 43.2% |

T7 (100,000 steps) stopped at step 75,800 when the account's balance ran out (below); dev SER
0.074 at 75,000, against the race's 0.098 at 50,000. It is being finished from its last.pt
(step 75,000) on the local GPU.

**Conclusions.**
1. *20,000 steps of this schedule is too short.* Every 20,000-step run is at dev SER 0.25-0.30,
   worse than the 50,000-step run's own snapshot at step 20,000 (0.185): with warmup taking 4,800
   steps and the rate decaying to nothing by 20,000, a short schedule learns less per step than the
   first 20,000 of a long one (the plan expected 0.14-0.17; that was wrong). None reads tuplet bars
   (0-1%), and none writes a single ottava token, Seq2Seq included. So T1 (ottavas), T6 (tuplets)
   and T8's question cannot be read off these runs; the 50,000-step race models can (tuplet bars
   35-60%, Seq2Seq reading 60% of notes under signs).
2. *Seeds differ more than the variants do.* The three baselines span 0.250-0.287; T1, T2, T3, T5,
   T6 and T10 all fall inside that span or at its edge. T5 (no attention across staves) and T4
   (Seq2Seq) are at the worse end and T2 (two blocks) at the better, hints at most.
3. *Training amount is the lever.* T9 (twice the samples a step) is at 0.123 against about 0.27
   and is the only 20,000-step run reading tuplets; T7 at 75,000 steps is at 0.074. But T9 took
   about twice as long a step (20 samples a step at about the same samples a second), so per hour
   of GPU it is no faster: what counts is samples seen. Per sample it is about where the race was
   at 40,000 steps (400,000 samples, dev SER 0.100 mid-schedule).
4. *Experiments must run to about 50,000 steps* for tuplets and ottavas to be measurable, with two
   baseline seeds, since the noise at that length is not yet known.

**Operations.** Pods are now removed by their own scripts once their results are verified in R2
(`runs/overnight_2026-11-14/pod_side.sh`); the first night they waited for the session, which ran
on the PC; the PC restarted at about 06:05 UTC, eleven finished pods idled until the balance ran
out at about 09:00, $40.14 spent against about $15 needed, and T7 stopped. Details and the other
lessons (two bad Community hosts, a hung SSH launch, Vast.ai's prices) in `TODO.md`.

## Where the decoder looks when it decides a tie, a slur or a tuplet (2026-11-14)

The question: do ties, slurs and tuplets go wrong because the decoder does not look at what decides
them (an arc's end note; the rest of the bar, the time signature)? `runs/overnight_2026-11-14/
attention_probe.py`: both race arms (50,000 steps), the labels fed (teacher forcing), on 300 of
OLiMPiC dev's written crops (150 synthetic, 150 scanned); the decoder's cross-attention averaged
over heads and summed into image columns; a note's column is where the decoder looks when it
writes that note's pitch. "Read right": the label's token is the decoder's first choice there.
Only arcs whose ends are three or more columns apart.

When writing `tied:start` / `slur:start`, attention within one column of the arc's end note:

| | Arcs | Averaged over layers | Best layer | On the start note | Even spread | Writing the end note's own pitch |
|---|---|---|---|---|---|---|
| Staff arm, ties read right | 201 | 5.6% | 15.7% | 4.0% | 2.2% | 14.6% |
| Staff arm, ties read wrong | 55 | 6.4% | 18.6% | 3.5% | 2.3% | 13.8% |
| Staff arm, slurs read right | 963 | 7.7% | 28.7% | 3.6% | 2.2% | 13.1% |
| Staff arm, slurs read wrong | 35 | 5.5% | 14.9% | 4.1% | 2.3% | 13.2% |
| Seq2Seq, ties read right | 205 | 5.8% | 17.4% | 6.5% | 2.3% | 13.9% |
| Seq2Seq, ties read wrong | 49 | 6.7% | 19.0% | 7.7% | 2.5% | 13.6% |
| Seq2Seq, slurs read right | 902 | 6.9% | 21.8% | 7.5% | 2.3% | 12.6% |
| Seq2Seq, slurs read wrong | 27 | 4.9% | 14.4% | 7.5% | 2.3% | 13.6% |

- *Both models look ahead to the end note when deciding the arc:* about three times an even
  spread on average, and one layer puts as much there as it does writing that note's own pitch
  (15-29%). The model is not blind to the far end.
- *Slurs read wrong are slurs it looked at less* (best layer 14.9% against 28.7% for the staff arm,
  14.4% against 21.8% for Seq2Seq): a slur goes wrong when the decoder does not find its end.
- *Ties read wrong are not:* their end gets as much attention as ties read right, or more. A tie's
  error is a judgement made while looking (a tie taken for a slur, or none), not a failure to look.
- Tuplets: writing a group's first ratio token, about 90% of the attention lies farther than two
  columns from the note itself, for right and wrong alike (staff arm 94.0% / 88.5%, Seq2Seq 90.6% /
  85.8%, 189 and 9, 191 and 7 groups): the decoder looks across the bar. None of the 198 groups was
  in a crop whose label has a time signature, so whether it looks at one is not answered here.

Caveats: attention is not causation, and teacher forcing is not free reading; 300 crops; wrong
cases few (27-55 arcs, 7-9 tuplet groups).

## Key signatures: read well on prints, misread on two handwritten pages (2026-11-14)

The question: as with tuplets and the meter, does a weak reading of the key signature cost
pitches? In LMX a pitch token gives line or space only (`F4`); its sharp or flat comes from the
key token (`key:fifths:N`) and printed accidentals, so a misread key is one token in SER but a
semitone on every note of the affected steps once the reading is a score, each charged by OMR-NED.

**OLiMPiC dev** (outer-notes set, 2,844 crops, written labels): the first key signature is wrong in
3 crops for the staff arm (0.1%), 7 for Seq2Seq (0.2%); key tokens differ anywhere in 22 and 27.
Printed accidentals: 5.3% wrong (staff arm) and 5.6% (Seq2Seq) of 14,184, with 308 and 350
written where none are.

**Polish dev** (`runs/overnight_2026-11-14/polish_keys.py`, print gold, 49 two-staff pages; the key in
force per staff and bar, bars paired in order; notes found at their place, by onset, letter and
octave, whose sharp or flat differs):

| | Staff-bars, key wrong | Pages | Semitone off, key right | Semitone off, key wrong |
|---|---|---|---|---|
| Staff arm (50,000) | 72 of 2,150 (3.3%) | 4 | 155 of 13,420 (1.2%) | 41 of 237 |
| Seq2Seq arm (50,000) | 64 (3.0%) | 4 | 155 of 13,774 (1.1%) | 26 of 206 |
| seq516 (150,000) | 26 (1.2%) | 2 | 79 of 14,712 (0.5%) | 27 of 160 |

- *Key signatures are not a large cost.* About 3% of bars, nearly all on two pages: 051 (32 of 46
  bars, staff arm) and 065 (30 of 82), both handwritten. By eye on 051: four flats, the
  copyist's loosely spaced and crowding the first notes, read as two (system 2) and three
  (system 3) on both staves; each system restates its key, so one misread signature takes its
  system. 093 and 012 have 8 and 2 such bars.
- *Accidentals cost more than keys:* about 155 notes a semitone off in bars whose key is right,
  against 26-41 in bars whose key is wrong. seq516 has half as many (79), as with every other
  error kind.
- *Both are small beside the notes missed and added* (about 1,700 for the staff arm on Polish).
- Handwriting is about 10% of training samples (Smashcima at weight 2, 53 MusiCorpus grand
  staves at weight 30); whether more of it would fix keys like 051's is open.

## T7: the staff model at 100,000 steps, and the ottava conclusion revised (2026-11-14)

T7 (`runs/t7_100k_final`): StaffSeq2Seq, the race's mix with `grandstaff_written_v2`, a
100,000-step schedule; 75,000 steps on a pod, the rest from its last.pt on the local RTX 5080.
OLiMPiC scanned dev SER (averaged weights), against the race's staff arm (50,000-step schedule):

| Step | 20k | 30k | 40k | 50k | 60k | 70k | 75k | 80k | 90k | 100k |
|---|---|---|---|---|---|---|---|---|---|---|
| T7 | 0.154 | 0.102 | 0.088 | 0.080 | 0.075 | 0.077 | 0.074 | 0.071 | 0.074 | **0.0715** |
| Race staff arm | 0.185 | 0.127 | 0.100 | 0.098 (end) | | | | | | |

Most of T7's gain came before 50,000 steps; 50,000 to 100,000 took it from 0.080 to 0.0715. That
T7 at 50,000 steps (its rate still high) is ahead of the race at the end of its schedule points to
the data (GrandStaff without open ties), the pod's hardware, or a longer schedule's higher rate; the
50,000-step baselines on the same data will tell which.

Outer-notes set and tuplet bars, against the race's staff arm at 50,000 steps:

| | Race staff arm (50,000) | T7 (100,000) |
|---|---|---|
| SER, 2,844 crops | 0.089 | 0.065 |
| Notes under a sign, wrong | 100.0% | **31.3%** |
| Notes far outside the system, wrong | 10.6% | 6.4% |
| All other notes, wrong | 3.0% | 2.2% |
| Ottava tokens where no sign is | 0 | 527 |
| Tuplet bars, numbers shown, right rhythm | 35.2% | **57.5%** |
| Tuplet bars, a number hidden, right rhythm | 59.7% | **69.1%** |
| Bars without tuplets, right rhythm | 74.9% | 82.4% |
| Tuplet-ratio tokens read | 52.6% | 71.9% |

**Polish dev** (OMR-NED, 49 two-staff pages; T7 through the segmenter as before):

| | Print, authors' | Print, whole page | Corrected, authors' | Published, authors' |
|---|---|---|---|---|
| Staff arm, 50,000 (race) | 11.58 | 10.82 | 15.47 | 43.71 |
| **T7, 100,000** | **7.16** | **6.72** | **11.48** | **41.36** |
| seq516, 50,000 (of its 192,000 schedule) | 9.68 | | 13.63 | |
| seq516, 100,000 (of its 192,000 schedule) | 6.97 | | 10.92 | |
| seq516, 150,000 | 6.97 | | 10.84 | |

Training length closes nearly all of the gap to seq516: T7 at 100,000 steps is within 0.2 of
seq516 on print gold and 0.6 on corrected. seq516's own curve: 9.68 at 50,000 steps (mid-schedule),
6.97 at 100,000 and still 6.97 at 150,000: on Polish both designs stop gaining at about 100,000.
Three-staff pages stay at about 91 for every model (none trained on three staves).

**The ottava conclusion revised.** "The staff arm writes no ottava token: on OLiMPiC's engraving it
never sees the sign" (above) was too strong. At 100,000 steps the staff model writes them and reads
69% of the notes under signs right, more than Seq2Seq at 50,000 (60%) with its taller crop; likely
from what of the sign its crop keeps (the top of the 8, the dashed line running into the crop),
learned late, and with more false signs (527). E1 (the crops slid outward) still tests how much a
fuller view adds; it is not the only way to the sign. **Tuplets, too, come with training**: bars
with a hidden number from 59.7% to 69.1%, all numbers shown from 35.2% to 57.5%.

## Layout probe: Seq2Seq reads by where the staves sit and how large they are (2026-11-14)

Does a model read relative to the staff lines, or by where things sit in its crop?
`runs/overnight_2026-11-14/layout_probe.py`: OLiMPiC scanned dev's 615 crops read as they are and
with white margin added, 25% of the crop's height above, below or both (staff positions moved to
match, so the staff model cuts the same staves). A system crop scaled to a fixed height then shows
its staves smaller (80% for one margin, 67% for both) and moved (down for a margin above). SER:

| | As is | +25% above | +25% below | +25% both |
|---|---|---|---|---|
| Seq2Seq, race (absolute rows, 50,000) | 0.110 | 0.119 | 0.110 | **0.153** |
| Staff arm, race (50,000) | 0.098 | 0.099 | 0.097 | 0.101 |
| Staff baseline, seed 0 (50,000) | 0.092 | 0.087 | 0.087 | 0.087 |

- *The staff models do not move,* as they should (their staff crops are the same); their spread,
  about 0.005, is the noise of reading on a GPU (not bit for bit repeatable, and greedy decoding
  carries a small difference on).
- *Seq2Seq depends on where the staves sit:* a margin above and a margin below shrink the staves
  alike, but only the one above (the staves pushed down from where they usually are) costs, 9%.
- *And on how large they are:* both margins (staves at two thirds of their size, as in a
  three-staff system at a fixed height) cost 39%.
- T4 and T10 (50,000 steps, today's data) through the same probe:

| | As is | +25% above | +25% below | +25% both |
|---|---|---|---|---|
| T4, Seq2Seq (absolute rows) | 0.109 | 0.118 (+9%) | 0.122 (+12%) | 0.160 (+47%) |
| T10, Seq2Seq (relative rows) | 0.098 | 0.126 (+29%) | 0.115 (+18%) | 0.164 (+68%) |

- *The weakness is the staves' size, not where they sit.* T4 loses about as much to a margin below
  as above (the race's Seq2Seq less so); every variant shrinks the staves, and relative rows,
  which take only where the staves sit out of the reading, do not help: T10 is more sensitive,
  not less. A CNN's features depend on the size of what it sees; the staff models, which scale
  each staff to a fixed interline, do not move.
- So interline scaling (the system at a fixed interline, `--interline-scale`) is the fix this
  probe points to, for robustness to layout as for systems of more staves; relative rows come with
  it only because rows have no fixed meaning in crops of varying height.

## The 50,000-step batch: Seq2Seq baseline (T4) and relative rows (T10) (2026-11-14)

Both on the race's mix with `grandstaff_written_v2`, `--staff-samples-only`, height 512, 50,000
steps, RTX 5090 (Secure). Against the staff baselines of the same batch (seeds 0 and 1).

| | T4 Seq2Seq | T10 relative rows | Staff, seed 0 | Staff, seed 1 |
|---|---|---|---|---|
| OLiMPiC dev SER | 0.109 | **0.098** | 0.092 | 0.100 |
| Outer-notes SER | 0.100 | 0.097 | 0.084 | 0.091 |
| Pitch wrong, upper / lower staff | 3.25% / 4.73% | 2.98% / 4.09% | 2.41% / 3.58% | 2.75% / 4.19% |
| Pitch a step off, upper / lower | 0.36% / 0.55% | 0.36% / 0.75% | 0.20% / 0.24% | 0.16% / 0.26% |
| Notes under a sign, wrong | 45.3% | 40.4% | 100% | 52.1% |
| Far outside the system, wrong | 10.4% | 11.6% | 12.8% | 11.3% |
| Tuplet bars right, numbers shown / hidden | 25.2% / 57.4% | 25.3% / 56.2% | 38.6% / 55.6% | 34.6% / 56.2% |
| Bars without tuplets, right | 73.8% | 75.1% | 74.9% | 74.4% |

- *At matched data, schedule and hardware the staff model leads Seq2Seq on OLiMPiC:* dev SER by
  about 15%, pitches a step off by about 2x, tuplet bars with numbers shown by 10-13 points.
- *Relative rows close most of the overall gap* (dev SER 0.109 to 0.098, within the staff seeds'
  range) and lower wrong pitches, *but not pitches a step off* (unchanged above, worse below):
  the fixed-frame account of the staff model's pitch advantage (above) is not borne out; the
  advantage lies elsewhere (a constant scale, staff-anchored rows, or attention within a staff),
  untested. Not resolution as such: a 256 px staff crop has the pixels per interline of a typical
  two-staff system at 512 (seq/staff_data.py), so the two models read at the same scale on average;
  the staff model's scale is constant, Seq2Seq's moves with each system's margins and spacing.
- Tuplet bars do not move with relative rows. Polish dev for both is in the local queue.

## The 50,000-step batch on Polish dev (2026-11-14)

All nine runs of the batch (`docs/history/EXPERIMENTS_STAFF_MODEL_PLAN.md`, 50,000 steps, the race's mix with
`grandstaff_written_v2`, RTX 5090 pods), read through the segmenter as before. OMR-NED, 49
two-staff pages:

| Run | Print, authors' | Print, whole page | Corrected | Published |
|---|---|---|---|---|
| Staff baseline, seed 0 | 11.03 | 9.79 | 14.98 | 42.99 |
| Staff baseline, seed 1 | 11.71 | 10.33 | 15.39 | 43.90 |
| E1, outer crops slid out | 10.99 | 10.38 | 15.33 | 43.25 |
| T8, meter given | 10.75 | 10.06 | 15.03 | 43.63 |
| T2, two encoder blocks | 10.68 | 10.11 | 14.48 | 43.44 |
| T6, `unmarked` at weight 3 | 12.86 | 11.57 | 16.00 | 44.64 |
| T5, no attention across staves | 12.45 | 11.42 | 16.24 | 44.07 |
| T4, Seq2Seq | 12.63 | 11.45 | 16.95 | 44.92 |
| T10, Seq2Seq with relative rows | 12.51 | 11.10 | 16.48 | 44.37 |

Paired by page (print, authors'; the two staff seeds averaged per page; 95% range of 5,000
resamples of pages):
- *Staff model against Seq2Seq:* 1.26 lower than T4 (range -3.13 to +0.43; better on 20 pages,
  worse on 16 by more than 1), 1.14 lower than T10 (-2.35 to -0.05). About 10%, as on OLiMPiC
  (15%); against one Seq2Seq seed, at the edge of what pages can show.
- *Against the staff baselines:* T2 -0.69 (-2.46 to +0.88), T8 -0.62 (-1.95 to +0.66), E1 -0.38
  (-1.59 to +0.82): none clear. T5 +1.08 (+0.23 to +1.96): **the attention across staves helps on
  Polish too**. T6 +1.49 (-0.32 to +3.80): **more crops with hidden tuplet numbers make Polish
  worse**, though they help OLiMPiC's bars whose number is hidden (61.8% against about 56%);
  perhaps they teach tuplets where none are; not looked into.

**For the next runs.** Keep the attention across staves; leave the `unmarked` weight at 1 until
T6's cost on Polish is understood; the meter (T8) points the right way on both benchmarks without
being clear on either; E1 helps notes far outside the system (6.3% against 11-13% wrong) without
moving Polish. Whether the staff model's lead over Seq2Seq is its constant scale is pure (c)'s
question (Seq2Seq with `--interline-scale`, today's attention, running).

## Did T2, T8 and E1 help? Errors by kind of token (2026-11-14)

`runs/overnight_2026-11-14/category_errors.py` (output in `category_errors_50k.txt`) charges each
edit of a run's outer-notes readings (OLiMPiC dev, 1,422 systems, synthetic and scanned) to the
kind of token it concerns, per 100 label tokens of that kind. Each variant against the mean of
the two staff baselines (seeds 0 and 1); 95% range from resampling systems. The last column is
the baselines' own gap (seed 1 minus seed 0): **the resampling range shows how much the systems
read vary, not how much training runs do, and the seeds differ by more than most effects below.**

| Kind (label tokens) | Baselines, seed 0 / 1 | E1, outer crops | T8, meter | T2, two blocks | Seed gap |
|---|---|---|---|---|---|
| Pitch (162,980) | 3.66 / 4.32 | +0.01 | -0.07 | -0.31 | +0.66 |
| Accidental (14,184) | 6.94 / 7.71 | +0.56 | -0.08 | -0.65 | +0.78 |
| Duration (214,790) | 5.21 / 5.79 | -0.16 | -0.55 | -0.19 | +0.59 |
| Tuplet ratio and marks (33,852) | 50.6 / 54.1 | **-5.11** | **-5.44** | -0.41 | +3.49 |
| Tie (13,532) | 19.2 / 18.3 | +1.39 | +0.29 | +0.43 | -0.90 |
| Slur (19,246) | 17.8 / 19.6 | +0.70 | -0.07 | -0.37 | +1.81 |
| Beam (51,526) | 2.73 / 3.44 | +0.23 | -0.07 | -0.30 | +0.72 |
| Voices, chords, backups (113,030) | 5.89 / 6.12 | -0.30 | **-0.77** | -0.30 | +0.23 |
| Rest (17,864) | 12.1 / 12.6 | -0.55 | +0.85 | -0.17 | +0.55 |
| Key, clef, time (10,558) | 1.43 / 1.69 | -0.07 | -0.05 | -0.28 | +0.26 |
| Ottava (948) | 100 / 111 | **-17.3** | -5.5 | -1.5 | +11.0 |
| Articulation (18,826) | 22.3 / 24.1 | +0.18 | +0.74 | -0.54 | +1.72 |

Read against the seed gap, not the resampling range:
- **T8 (meter given): helps rhythm.** Tuplet tokens -5.4 (seed gap 3.5), voices and chords -0.8
  (gap 0.2), durations -0.6 (gap 0.6); tuplet bars with numbers shown 44.5% right against
  34.6-38.6%. Everything it should touch moves its way, and nothing else moves. The one variant
  of the three whose effect is clear on OLiMPiC.
- **E1 (outer crops slid out): helps what sits outside the system, costs a little on ties.**
  Notes far outside 6.3% wrong against 11-13%, ottava tokens -17 (gap 11); tuplet tokens -5.1;
  ties +1.4 (gap 0.9), accidentals +0.6 (gap 0.8): the outer staves' crops lose some of the
  space between the staves to gain what lies beyond them. A small, targeted gain.
- **T2 (two encoder blocks): nothing beyond seed noise.** Slightly lower on most kinds (pitch
  -0.3, accidentals -0.65, key -0.3), each within the seeds' gap; ties and slurs, the reason it
  was run, do not move (+0.4, -0.4). Polish -0.69 is within page noise too. As at 20,000 steps.
- **On Polish none of the three is resolved by one seed.** The two baselines differ by 4.4 OMR-NED
  per page (standard deviation); each variant's page-by-page differences have the same spread, so
  the means (-0.38 to -0.69) are below what 49 pages and one seed can show. The largest moves are
  a few rhythm-heavy pages (003, 017, 030: 25-28 for both baselines, 6-17 for T8 and T2) with the
  same notes and bars written and only their reading different.
- Ottava, grace notes and rests swing between seeds by 10-25 points: no single-seed conclusion
  on them.

So: **keep T8's meter (clear on rhythm), keep E1's outward slide if notes outside the system
matter (small, targeted), drop T2's second block (costs a second encoder for nothing measured).**
A second seed of T8 would turn its effect from likely to established.

## (c): Seq2Seq at a constant interline, attention unchanged (2026-11-14)

The first step of walking Seq2Seq toward the staff model (docs/history/EXPERIMENTS_STAFF_MODEL_PLAN.md, "Why is
the staff model better?"): whole systems scaled so that every staff's interline is a staff crop's
(256/15, about 17 px; `at_interline`, height up to 1,024), absolute row embeddings and attention as
T4's. `--staff-samples-only ... --interline-scale`, 50,000 steps, seed 0, Community RTX PRO 6000
(about 3 h 15 min). Run `runs/c_interline_pure_50k`.

| run | dev SER (scanned, 615) | outer notes SER, both renderings | false ottava tokens | Polish dev, print, authors, two staves |
|---|---|---|---|---|
| staff, seed 0 | 0.0916 | 0.0839 | 0 | 11.03 |
| staff, seed 1 | 0.0999 | 0.0909 | 249 | 11.71 |
| T4 (Seq2Seq, 512 px) | 0.1087 | 0.0996 | 338 | 12.63 |
| T10 (relative rows) | 0.0976 | 0.0966 | 360 | 12.51 |
| **(c) constant interline** | **0.1139** | **0.1052** | **41** | **13.35** |

Tuplet-ratio tokens read: 39.3% (staff seed 1: 50.6%). Layout probe (as is / +25% above / +25%
below / +25% both): (c) 0.114 / 0.117 / 0.117 / 0.123, against T4's 0.109 / 0.118 / 0.122 / 0.160.

- A constant scale alone does not close the gap: (c) is slightly worse than T4 on every measure
  but false ottavas, by less than the two staff seeds differ. One seed.
- It does what it should on the layout probe: added margin no longer shrinks the staves, so the
  model's errors barely move (+0.010 with both margins, T4 +0.052). The size sensitivity Seq2Seq
  showed is gone, and the gap to the staff model stays: size was not what the staff model wins by.
- False ottava tokens fall from 338 to 41, nearer the staff models' (0 and 249); why is not yet
  looked at.
- The staff positions it scales by were checked: after scaling every source's interline is
  17.05-17.07 px; a five-line fit to the ink agrees with the stored positions (median within 0.05
  interline and 1% spacing on prints), and the crops the fit flagged (handwritten, blurred
  GrandStaff, tilted scans) were looked at by eye: lines on their staves. A tilted scan's lines
  drift a fraction of an interline toward one end, for both models alike.
- So what the staff model has beyond scale: the fixed frame (f) and the attention within and across
  staves (g), below.

## (f) and (g): the staff model's fixed frame and its attention, on whole systems (2026-11-14)

Both on (c)'s constant interline, 50,000 steps, seed 0, Secure GPUs (about 5 h each).
- (f) `--staff-anchored`: absolute row embeddings replaced by the staff model's frame. Each row is
  given its offset from the nearest staff's centre (in interlines, sine waves) plus that staff's
  embedding. Run `runs/f_staff_anchored_50k`.
- (g) `--staff-anchored --staff-bands`: also the staff model's two-stage attention. First each
  staff's rows attend among themselves, then each column attends across staves.
  Run `runs/g_staff_bands_50k`.

| run | dev SER (scanned, 615) | outer notes SER, both | false ottava tokens | tuplet-ratio tokens read | Polish dev, print, authors, two staves |
|---|---|---|---|---|---|
| staff, seed 0 / 1 | 0.0916 / 0.0999 | 0.0839 / 0.0909 | 0 / 249 | - / 50.6% | 11.03 / 11.71 |
| T4 (Seq2Seq, 512 px) | 0.1087 | 0.0996 | 338 | - | 12.63 |
| T4b (T4, seed 1) | 0.1135 | 0.1046 | 198 | 43.9% | 12.68 |
| (c) constant interline | 0.1139 | 0.1052 | 41 | 39.3% | 13.35 |
| (f) + fixed frame | 0.1202 | 0.1101 | 295 | 30.1% | 15.94 |
| (g) + frame + staff attention | 0.1051 | 0.1040 | 304 | 44.0% | 13.11 |

- No step of the walk reaches the staff model, and none beats T4 on Polish.
- The fixed frame alone hurts: (f) is worst everywhere, 3.3 behind T4 on Polish, more than the
  two staff seeds differ.
- The staff model's attention recovers what the frame lost and a little more. (g) is (f) plus
  attention, and it is better by 0.015 dev SER, 14 points of tuplets and 2.8 on Polish. It is
  level with T4 at best: ahead on scanned dev by 0.004, behind on Polish by 0.5, both within seed
  noise.
- So the frame is useful only with the attention that keeps each staff to itself. Even both
  together, on a whole system, do not give what cutting the system into staves gives. The likeliest
  remaining difference (not tested) is what (g) still shares with Seq2Seq: the gap between staves is seen once, in one image, and the
  encoder's convolutions see across it. The staff model crops each staff separately (the gap twice,
  and nothing of the next staff).
- One seed each; T4's second seed (running) gives the noise on the Seq2Seq side.

## (h) and (i): what of cutting into staves matters? (2026-11-14)

After (c), (f) and (g) the difference left is the crop itself. Pixels per staff are not it: at
staff scale every source's interline is 17.07 px for both models, no system is shrunk (2 of about
2,100 past 1,024 px) and widths are squeezed alike (0-7%). A staff crop is 15 interlines tall and
staves sit 9-11 apart, so neighbouring crops share 4-6 interlines of ink, each placed by its own
staff, and the convolutions see each staff alone. Two runs pull those apart, 50,000 steps, seed 0,
Community RTX 5090s:
- (h) `--staff-samples-only P --interline-scale --staff-anchored --staff-windows`: (g) with the
  nearest-staff bands replaced by overlapping windows, each the 8 feature rows a staff crop would
  hold, each row embedded by its offset from the window's own staff. StaffSeq2Seq's encoder on the
  whole system's features: the convolutions see across staves. If it reaches the staff model, a
  whole-system model can have its accuracy.
- (i) `--staves P --staff-cut-between`: the staff model with each crop white past the midpoints to
  its neighbours (no shared ink). If it holds, the overlap does not matter; if it falls to (g),
  the overlap is what (h) restores.

Results (staff seeds 11.03 / 11.71 and T4 12.63 on Polish, above):

| run | dev SER (scanned, 615) | outer notes SER, both | false ottava tokens | tuplet-ratio tokens read | Polish dev, print, authors, two staves |
|---|---|---|---|---|---|
| (g) + frame + staff attention | 0.1051 | 0.1040 | 304 | 44.0% | 13.11 |
| (h) + windows | 0.1055 | 0.0975 | 80 | 43.2% | 14.51 |
| (i) staff model, crops cut at midpoints | 0.1059 | 0.0965 | 280 | 48.9% | 12.58 |

Runs `runs/h_staff_windows_50k` and `runs/i_staff_cut_between_50k`.

- (h) is level with (g) on scanned dev and tuplets. It is better on outer notes by 0.007, now
  ahead of T4 (0.0996) though still behind both staff seeds (0.0839 / 0.0909), and it has a quarter
  of (g)'s false ottavas.
- (i) falls below both staff seeds on dev (by 0.014 / 0.006) and outer notes (0.013 / 0.006), to
  where (h) is. The tuplets hold (48.9% against seed 1's 50.6%). Seed 1 is within noise of it, so
  this is a lean, not a result: the neighbours' ink helps the staff model a little.
- Polish agrees about (i): 12.58, behind both staff seeds by 0.9 / 1.6 and level with T4. Without
  the neighbours' ink the staff model is no better than Seq2Seq.
- Polish disagrees about (h): 14.51, behind (g) by 1.4 and T4 by 1.9, despite its better outer
  notes and ottavas. The windows give the system model the staff model's overlap, but not its
  accuracy; what still separates them (untested) is the convolutions seeing each staff alone.
- Layout probe (OLiMPiC scanned dev SER, as is / +25% above / below / both): (h) 0.105 / 0.103 /
  0.107 / 0.103, (i) 0.106 / 0.102 / 0.106 / 0.102, against T4's 0.109 / 0.118 / 0.122 / 0.160.
  Anchored to the staves, (h) is as indifferent to the margins as the staff model, so its Polish
  loss is not the crop's size.
- Open: training time. T7 (staff, 100,000 steps) reached 7.16 on Polish and seq516 (Seq2Seq, other
  mix and schedule) 6.97 at 100,000: the 1-1.6 lead at 50,000 may be the staff model learning the
  layout sooner, not reading better. A Seq2Seq run matched to T7 (data, 100,000-step schedule),
  scored on Polish at 60k, 80k and 100k, tells.

## (j): the staff model with its frame loosened (2026-11-15)

Hypothesis 2 from the staff side: `--staves P --staff-jitter 1.5`, each training crop centred up
to 1.5 interlines off its staff, so the staff no longer sits at the same rows of every crop
(inference unjittered). 50,000 steps, seed 0, local RTX 5080. Run `runs/j_staff_jitter_50k`.

| run | dev SER (scanned, 615) | outer notes SER, both | false ottava tokens | tuplet-ratio tokens read | Polish dev, print, authors, two staves |
|---|---|---|---|---|---|
| staff, seed 0 / 1 | 0.0916 / 0.0999 | 0.0839 / 0.0909 | 0 / 249 | - / 50.6% | 11.03 / 11.71 |
| T4 / T4b (Seq2Seq, seeds 0 / 1) | 0.1087 / 0.1135 | 0.0996 / 0.1046 | 338 / 198 | - / 43.9% | 12.63 / 12.68 |
| (j) staff, jittered 1.5 | 0.1096 | 0.0982 | 0 | 41.0% | 12.85 |

- Loosening the frame costs the staff model its whole dev lead: 0.018 / 0.010 behind the two
  staff seeds, level with T4, and its tuplets fall to Seq2Seq's (41.0% against 50.6%).
- It keeps the staff model's ottava habit (0 false ottava tokens), so that comes from the crops,
  not the frame.
- Polish agrees: 12.85, behind both staff seeds by 1.8 / 1.1 and level with T4 / T4b (12.63 /
  12.68).
- With (f), where the frame alone hurt Seq2Seq, this says the frame is necessary to the staff
  model but not sufficient for a whole-system one. Seq2Seq's two seeds differ by 0.05 on Polish,
  the staff model's by 0.7.

## How each model divides a system between its staves (2026-11-15)

`runs/overnight_2026-11-14/staff_attention.py`, on the 615 OLiMPiC scanned dev crops, labels fed
(teacher forcing), 50,000-step snapshots. (1) The decoder's cross-attention when it writes a pitch,
summed over memory rows by where each row sits: within 2.5 interlines of the pitch's own staff,
the rest of that staff's side of the midpoint, or the other staff's side; against an even spread.
(2) The same crops with the other staff's side whited out: how much the memory on the own staff's
rows changes (relative L2; the staff model's own crop only), and the share of the own staff's
pitches that are the decoder's first choice, intact and blanked. 20,251 treble and 14,662 bass
pitches.

| model | attention on own staff / its side / other side (even 13-16 / 33-37 / 49-52) | memory change, treble / bass | treble pitches right, intact -> blanked | bass pitches right |
|---|---|---|---|---|
| staff, seed 0 | 14 / 47 / 38; 14 / 44 / 42 | 21% / 25% | 97.6 -> 96.0 | 96.5 -> 93.4 |
| staff, seed 1 | 15 / 44 / 41; 16 / 48 / 37 | 21% / 24% | 97.6 -> 95.6 | 96.5 -> 92.8 |
| T4 (Seq2Seq, 512 px) | 19 / 44 / 37; 19 / 40 / 42 | 19% / 32% | 97.2 -> 93.7 | 96.2 -> 85.6 |
| (c) constant interline | 18 / 34 / 48; 18 / 46 / 36 | 20% / 29% | 97.0 -> 92.5 | 95.4 -> 89.8 |
| (g) + frame + staff attention | 16 / 32 / 52; 17 / 50 / 33 | 15% / 24% | 97.2 -> 95.6 | 94.9 -> 91.5 |

- The decoder's attention says little: every model puts only a little more than an even spread on
  the pitch's own staff and its side. Its memory rows have each seen the whole system (or, for the
  staff model, the other staff through the attention across staves), so where a row sits is not
  what it holds.
- Blanking says more. Seq2Seq reads a staff's pitches with more help from the other staff than the
  staff model does: without the treble, T4 loses 10.6 points of bass pitches and (c) 5.6, the staff
  model 3.1 and 3.7. T4's loss also has the layout in it (half its crop now blank, and it reads by
  where things sit); (c)'s does not.
- (g) is as independent as the staff model (1.6 and 3.4), but 1.4-2 behind it on Polish. So the
  staves' independence is not what gives the staff model its lead either.
- Caveats: blanked crops are outside every model's training; teacher forcing; one seed each but
  the staff model's two (the noise: under 0.6 points).

## (k): one staff at a time (2026-11-15, planned)

The staff model leads Seq2Seq by 0.9-1.6 on Polish dev (11.03 / 11.71 against T4's 12.63) and
0.009-0.022 dev SER, and no step of (c)-(i) gave a whole system its accuracy. On one staff the two
models nearly coincide: at staff scale both see 17.07 px per interline, and what differs is the
staff model's fixed 15-interline frame against the crop's own height. If the lead vanishes on one
staff, it is about reading several staves together; if it stays, it is the crop itself.

**The data: every two-staff system taken apart** (`seq.one_staff`, `train/build_one_staff.py`,
`scripts/build_onestaff_data.sh`), into `data/seq516g_onestaff`, laid out as `seq516g_data`.
- Labels: each bar's runs of notes between backups are a voice on one staff. A staff's label keeps
  the bar's key and meter, its own clef and runs, the backups between them recounted over the
  runs left out, and no staff tokens (OLiMPiC's linearizer on a one-staff part; a test checks
  this). LMX does not write a whole-bar rest's length: it is taken as the backup after it where
  that equals the bar's longest written voice (1,922 of 1,961 sampled) or every voice rests.
- Images: between the staves (half an interline clear of their lines) each piece of ink goes to
  the staff it touches, both if it runs right through (barlines, brace), and a piece touching
  neither (slur, dynamic, dot, tuplet number) to the side of the middle its centre lies on. Each
  crop ends at its own last ink in the gap; the other staff's ink there is painted out (with a
  0.1-interline halo, else blur and anti-aliasing leave outlines) in the paper's median tone.
- Left out, the system whole: a voice on both staves (cross-staff beams and chords, voices
  moving between hands), an ottava sign between the staves (8vb under the upper, 8va over the
  lower: alone in the gap nothing says whose; PDMX's sit as near the other staff, by eye), a
  clef change among the other staff's notes, notes and backups that do not add up, a whole-bar
  rest backed up by other than the bar's length.

| set | systems | split | voice on both | ottava between | other |
|---|---|---|---|---|---|
| OLiMPiC written | 14,907 | 12,493 | 2,404 | 2 | 8 |
| GrandStaff v2 | 29,500 | 27,113 | 2,320 | 0 | 67 (66 clef changes) |
| pdmx | 56,727 | 55,892 | 667 | 145 | 23 |
| beams | 29,267 | 28,858 | 333 | 67 | 9 |
| round | 29,266 | 28,857 | 333 | 67 | 9 |
| marks | 29,068 | 24,742 | 317 | 3,997 | 12 |
| musescore | 52,243 | 51,633 | 466 | 135 | 9 |
| unmarked | 3,987 | 3,717 | 217 | 34 | 19 |
| smashcima | 14,189 | 14,062 | 126 | 0 | 1 |
| MusiCorpus | 53 | 47 | 6 | 0 | 0 |
| **training, all** | **259,207** | **247,414 (95.5%)** | 7,189 | 4,447 | 157 |
| OLiMPiC scanned dev, clean 615 | 615 | 514 | 101 | 0 | 0 |
| outer-notes set (synthetic / scanned) | 1,422 | 1,225 | 197 | 0 | 0 |

Each split system gives two crops: 494,828 training crops, 1,028 dev crops. `marks` loses 14%:
its added 8va passages over the lower staff. OLiMPiC loses 16% and the dev 101 of 615 to voices
crossing between the hands, so the one-staff dev is easier than the two-staff dev in exactly what
it leaves out: one-staff numbers compare only with each other.

Checked by eye (contact sheets of systems and their two crops; rare tokens in their crops): notes
far below the upper staff and far above the lower kept whole with their stems and beams on their
own staff, beamed groups reaching past the middle kept, barlines in both, ties and slurs with
their notes, tuplet numbers below an upper staff kept with it, the 8vb sign that made us drop
ottavas between the staves. Seen and left: words in the gap (dynamics, `dim. sempre`, `a tempo`)
split letter by letter between the crops (noise either way); painted patches lighter than a
GrandStaff copy's uneven grey paper; a cross-staff slur drawn as a half arc on each staff with an
open slur in each label, as at a system's edge; on Smashcima's odd layouts a floating beamed pair
in the gap can land in both crops. Also found, not ours: some PDMX crops label `ottava:8vb`
where the source crop draws no sign (`samples/006690/s2`, lower staff, second bar).

**The runs**, 50,000 steps, seed 0, the race's mix and schedule (`staff_experiment.sh`):

```
R=/home/erikg/projects/noteworthy; O=$R/data/seq516g_onestaff
export NW_SEQ_DATA=$O NW_EXPERIMENT_STEPS=50000 NW_EXPERIMENT_DEV=$O/olimpic-1.0-scanned \
  NW_EXPERIMENT_DEV_SAMPLES=$O/olimpic-1.0-scanned/samples.dev.txt NW_EXPERIMENT_OUTER_DEV=$O/olimpic_written_dev
scripts/staff_experiment.sh k_staff_onestaff_50k --staves $O/staff_positions
scripts/staff_experiment.sh k_system_onestaff_50k --staff-samples-only $O/staff_positions --interline-scale
```

Seq2Seq at constant interline, (c)'s arm, not T4's `--height 512`: on one staff 512 px would give
twice the staff model's pixels per interline, a second difference besides the crop. On two staves
T4 led (c) by 0.005 dev SER and 0.7 on Polish, less than the two staff seeds differ. Smoke tests
(150 steps, batch 2, local GPU) train both arms and score the outer-notes set.

A step is 10 staves, not 10 systems: 50,000 steps see half the music the two-staff runs saw, for
both arms alike.

**What each outcome would mean** (dev SER on the 1,028 one-staff crops, outer notes on 2,450):
- Staff arm ahead by about the two-staff lead (0.01-0.02): the crop itself (the fixed frame, each
  staff alone in the convolutions) is what wins, with nothing of several staves.
- Level within seed noise (0.008 between staff seeds on two staves): the lead is about reading
  several staves: what the whole-system model does with the other staff, or the staff model's
  attention across staves.
- Seq2Seq ahead: the fixed frame costs on one staff what it gains on two.
- One seed each; a second seed for whichever way it falls before a conclusion.

Polish is not scored: its pages are two-staff systems. It would take cutting each segmented system
with `seq.one_staff.staff_images`, reading the staves apart and joining the two readings bar by
bar into one LMX (the inverse of `staff_labels`), with cross-staff passages unreadable by
construction and every bar-count mismatch between the two readings an error of the join, not
of either model.

## (l): Seq2Seq matched to T7, 100,000 and 150,000 steps (2026-11-15)

Training time, the hypothesis left after (c) to (j): the staff model may learn the layout sooner
rather than read better. Seq2Seq on T7's data and schedule (`--staff-samples-only P --height 512`,
the race's mix with `grandstaff_written_v2`, T4's settings otherwise), seed 0, Community RTX 5090s:
`runs/l_system_100k` (100,000-step schedule, against T7), `runs/l_system_150k` and the staff model
`runs/l_staff_150k` (150,000-step schedules, both still training).

OLiMPiC scanned dev SER (averaged weights):

| Step | 20k | 30k | 40k | 50k | 60k | 70k | 75k | 80k | 90k | 100k |
|---|---|---|---|---|---|---|---|---|---|---|
| T7 (staff) | 0.154 | 0.102 | 0.088 | 0.080 | 0.075 | 0.077 | 0.074 | 0.071 | 0.074 | **0.0715** |
| (l) Seq2Seq, 100k | 0.172 | 0.116 | 0.100 | 0.085 | 0.075 | 0.077 | 0.082 | 0.078 | 0.073 | **0.0717** |

Outer-notes set (2,844 crops) and tuplet bars, both sets, at 100,000 steps:

| | T7 (staff) | (l) Seq2Seq |
|---|---|---|
| SER | 0.065 | 0.065 |
| Notes under a sign, wrong | 31.3% | **14.0%** |
| Notes far outside the system, wrong | 6.4% | 6.0% |
| All other notes, wrong | 2.2% | 2.2% |
| Ottava tokens where no sign is | 527 | 362 |
| Tuplet bars, numbers shown, right rhythm | 57.5% | 51.5% |
| Tuplet bars, a number hidden, right rhythm | 69.1% | 68.5% |
| Bars without tuplets, right rhythm | 82.4% | 82.5% |
| Tuplet-ratio tokens read | 71.9% | 68.2% |

- The staff model's dev lead is a head start: 0.018 at 20,000 steps, 0.005 at 50,000, none from
  60,000 on, and the two end level (0.0715 / 0.0717).
- At 100,000 Seq2Seq reads notes under an ottava sign twice as well (its crop holds the sign) with
  fewer false signs; the staff model keeps a small lead on tuplets with their numbers shown.
150,000-step schedules, OLiMPiC scanned dev SER:

| Step | 20k | 50k | 60k | 80k | 100k | 120k | 130k | 140k | 150k |
|---|---|---|---|---|---|---|---|---|---|
| (l) staff, 150k | 0.161 | 0.086 | 0.075 | 0.068 | 0.065 | 0.063 | 0.060 | 0.062 | **0.0614** |
| (l) Seq2Seq, 150k | 0.182 | 0.091 | 0.078 | 0.073 | 0.070 | 0.067 | 0.067 | 0.068 | **0.0660** |

The staff model at 150,000, outer-notes set (both): SER 0.057, notes under a sign 25.6% wrong,
far outside 4.8%, elsewhere 2.1%, 582 false ottava tokens; tuplet bars right 63.2% (numbers
shown), 70.6% (a number hidden), 85.2% (none); tuplet-ratio tokens read 77.8%.

Seq2Seq at 150,000, the same sets: SER 0.060, notes under a sign 13.6% wrong, far outside 5.6%,
elsewhere 2.1%, 233 false ottava tokens; tuplet bars right 60.1% / 68.5% / 84.2%; tuplet-ratio
tokens read 74.4%.

- On the longer schedule the staff model's lead does not close: 0.005 at 60,000, 0.005 at 80,000,
  0.004 at 100,000, 0.004 at 120,000, 0.007 at 130,000. Steady, but smaller than the staff
  seeds' spread at 50,000 (0.008), and the 100,000-step pair ended level: one seed each, so a lean.

Errors by kind of token at 150,000 (`category_errors.py`, outer-notes readings, per 100 label
tokens of the kind; edits = rate x tokens), Seq2Seq's ranked by edits:

| Kind (label tokens) | staff | Seq2Seq | Seq2Seq's edits |
|---|---|---|---|
| Tuplet ratio and marks (33,852) | 26.3 | **31.2** | 10,600 |
| Duration (214,790) | 3.45 | 3.71 | 8,000 |
| Voices, chords, backups (113,030) | 4.23 | 4.31 | 4,900 |
| Pitch (162,980) | 2.77 | 2.81 | 4,600 |
| Slur (19,246) | 16.3 | 15.8 | 3,000 |
| Articulation (18,826) | 14.1 | 15.2 | 2,900 |
| Tie (13,532) | 18.0 | 16.7 | 2,300 |
| Rest (17,864) | 9.7 | 10.9 | 2,000 |
| Ottava (948) | 106 | **52** | 500 |

- Seq2Seq's weakness is rhythm: tuplets most of all (the one kind it trails by more than the
  seeds' gap at 50,000, 3.5), then durations and rests. It is level on pitch, voices and beams and
  ahead on ottavas, ties and slurs.

Polish dev (print gold, authors' alignment, 49 two-staff pages):

| Step | 50k | 60k | 80k | 100k |
|---|---|---|---|---|
| T7 (staff) | 8.76 | 8.02 | 7.75 | **7.16** |
| (l) Seq2Seq, 100k | 9.79 | 9.13 | 8.22 | **7.44** |

150,000-step schedules:

| Step | 100k | 120k | 150k |
|---|---|---|---|
| (l) staff, 150k | 7.39 | 7.17 | 7.35 |
| (l) Seq2Seq, 150k | 6.82 | **6.73** | 7.29 |

- The staff model flattens on Polish from 100,000 (7.39 / 7.17 / 7.35) while its dev SER still
  falls (0.065 to 0.061): as seq516 did (6.97 at 100,000 and 150,000), and level with T7 (7.16).
- Seq2Seq on the same schedule is ahead on Polish at every snapshot: 6.82 / 6.73 / 7.29, by 0.57 /
  0.44 / 0.06. Its best (6.73 at 120,000) is the best Polish dev score so far, the staff model's
  dev SER lead (0.004-0.005) notwithstanding. Both slip a little by 150,000 (by one seed each,
  within page noise); the published model is not chosen on Polish dev, so its schedule length is a
  question for OLiMPiC or PDMX dev.
- **Decision: Seq2Seq.** With training matched, the staff model's lead was a head start: level by
  100,000 steps on dev, behind on Polish. Seq2Seq also reads ottavas twice as well, takes any number
  of staves, and is the simpler model.

- On Polish the gap narrows with training: 1.03 at 50,000, 1.11 at 60,000, 0.47 at 80,000, 0.28
  at 100,000. At 100,000 it is less than the staff seeds differ at 50,000 (0.7), more than
  Seq2Seq's do (0.05). Seq2Seq was still gaining 0.8 per 20,000 steps at the end, T7 0.6; the
  150,000-step runs tell whether it passes the staff model or both flatten.

## Does the decoder count the bar? (2026-11-15)

Seq2Seq's weakness at 150,000 steps is rhythm, tuplets most of all (above). Three questions: does
the decoder keep count of the bar, does it know at a bar's first note how long the bar will be (a
left-to-right decoder commits the first note before it writes the rest), and does it see tuplets
whose number is not printed? `runs/overnight_2026-11-14/counting_probe.py` (output in
`counting_probe.log`): both 150,000-step runs, OLiMPiC scanned dev (615 crops, 38,406 notes),
labels fed (teacher forcing). Linear probes (ridge) from the decoder's state where it chooses each
note's duration, trained on two thirds of the crops and read on the rest; self-attention by head.
Which groups hide their number comes from each crop's MusicXML (OLiMPiC's LMX has no
`tuplet:hidden`; our training labels do).

| | Seq2Seq | staff |
|---|---|---|
| Onset in the bar, R2 (best layer; embedding alone 0.23) | 0.85 | 0.86 |
| Bar's length at a voice's first note, R2 (embedding -0.01) | 0.83 | 0.85 |
| The same, bars whose length differs from the bar before (54 held out) | 0.49 | 0.63 |
| "Same as the bar before" at first notes, exact | 95.1% | 95.1% |
| Counting head (layer 2): attention on the voice's durations so far in the bar (even 5.2%) | 70.4% | 82.8% |
| The same head, durations read wrong | 37.3% | 70.1% |
| Ratio token read right, numbers shown / hidden | 98.7% / 99.7% | 98.5% / 99.6% |
| The same at a group's first note | 95.9% / 98.6% | 95.4% / 98.2% |
| "A tuplet" read out before the duration, a hidden group's first note (best layer) | 89.8% | 86.2% |
| Durations read right (labels fed) | 99.6% | 99.6% |

- **The decoder counts.** Its state knows where a note falls in the bar, and one head (layer 2,
  head 7 in Seq2Seq) looks almost only at the voice's durations so far. Where that head looks
  away, the duration goes wrong more often (37% against 70%; about 150 wrong durations).
- **It knows the bar ahead mostly from the bar before.** At a voice's first note the bar's length
  reads out well, but "the same as the bar before" is right 95% of the time. Where the length
  changes (about 5% of bars) the readout falls to R2 0.49: there the first note is written without
  knowing where the bar ends. Real but rare.
- **It sees hidden tuplets.** With the labels fed it writes a hidden group's ratio right 99.7% of
  the time, 98.6% at the group's first note, and its state says "a tuplet" before it writes that
  note's duration for 90% of them (by layers 4-6): it reads the unprinted triplet in the image.
  OLiMPiC dev hides more groups (566) than it shows (366).
- **So the rhythm errors are mostly compounding.** Fed the right history, durations are 99.6%
  right; reading on its own, Seq2Seq errs on 3.7 per 100 duration tokens. Some of that gap is notes
  missed or added, which teacher forcing cannot show, but most of the rhythm weakness looks like
  errors after an earlier error, not a failure to count or to see.
- What this changes: an embedding of the time used in the bar would tell the decoder what it
  already knows; drop it. Worth trying instead: reranking whole bars by whether their durations add
  up (no training; it can undo an early error), and training on the model's own readings
  (scheduled sampling) so it learns to recover. Next check, cheap: errors within a bar before and
  after its first error, reading freely.
- Caveats: teacher forcing is not free reading; linear readouts are a floor on what the state
  holds; within hidden groups the fed labels lack the `tuplet:hidden` the model would have written
  (no effect at a group's first note, where the ratio precedes `tuplet:start`).

## When real scores hide a tuplet's number (2026-11-15)

Our synthetic data hides tuplet numbers by a blind rule (`build_seq_dataset.py`): one system in
five with tuplets has every number hidden, half the time keeping the first; the `unmarked` set
hides all. `runs/overnight_2026-11-14/tuplet_hiding.py` (output `tuplet_hiding.log`) reads every
tuplet group (`show-number="none"` or `print-object="no"` on its start) in 40,000 PDMX piano scores
(one track, program 0, best path; 2,646 with tuplets), ASAP's piano scores (158 with tuplets) and
OLiMPiC's training systems (349 scores; a system's file rarely carries the time signature). All
three are MuseScore engravings. A run is back-to-back groups of one ratio and value in one voice,
nothing else between.

**Hiding is first a score's choice.** Scores hiding none / some / all: PDMX 2,583 / 52 / 11, ASAP
50 / 87 / 21, OLiMPiC 275 / 67 / 7. Within the scores that hide some, the share hidden by:

| | PDMX (52 scores) | ASAP (87) | OLiMPiC (67) |
|---|---|---|---|
| All groups | 71% | 74% | 74% |
| Run place 1st / 2nd / 3rd / 4th / 5th+ | 49 / 64 / 68 / 76 / 85% | 51 / 64 / 73 / 77 / 89% | 53 / 66 / 77 / 82 / 88% |
| First tuplet of the voice in a system / later | 55 / 76% | 64 / 77% | 56 / 77% |
| Alone in its bar / with other tuplets | 43 / 77% | 57 / 77% | 40 / 77% |
| 3:2 / 6:4 / 5:4 | 69 / 85% / - | 73 / 86 / 46% | 75 / 49% / - |
| 4/4 / 3/4 / 2/4 | 77 / 56 / 88% | 83 / 78 / 72% | - |
| Beamed / not | 73 / 68% | 75 / 72% | 75 / 72% |
| On the bar's first note / later | 71 / 72% | 78 / 72% | 72 / 75% |

Across every score in PDMX: 3:2 13%, 6:4 41%, 5:4 5%, 9:8 4%, 7:8 and 4:3 none of 288 and 225.

- **The rule engravers follow is the run:** the longer a passage of like groups has gone on, the
  likelier the number is gone, 50% at the first group to 85-89% from the fifth, the same in all
  three sources. In ASAP, 4/4 and 3/4 runs past their fourth group are 99% hidden.
- **They print it again where the reader needs it:** at the voice's first tuplet in a system
  (55-64% hidden against 76-77% later) and for a lone tuplet in a bar (40-57% against 77%).
- **Sextuplets are hidden more than triplets, odd groupings less**: 5:4 5% in PDMX (7:8 and 4:3
  never), but 30% in ASAP (46% within its scores that hide some): classical engravers hide
  quintuplets in running passages too.
- **3/4 is not hidden more than 4/4.** Within scores it is hidden less (PDMX 56% against 77%, ASAP
  78% against 83%); 2/4 is the most hidden in PDMX. Across all PDMX scores, more 3/4 scores hide
  some (by score 2.8% against 1.4%), which may be the impression: more waltz-like pieces with
  running triplets, not a rule of the meter.
- Beaming and where in the bar the group starts make no difference.
- Even the first group of a run is hidden half the time in these scores: a run here ends at any
  ordinary note, while an engraver thinks in passages (a triplet passage with a quarter between
  groups is still settled). Whether a number, once gone, ever comes back mid-run was not measured.
- Against our rule: we hide by system, all or nothing, in 20% of systems with tuplets, odd
  groupings and lone tuplets alike, and never produce the commonest real pattern (printed at the
  start of a passage or system, then dropped). A rule from this table, per score: show all (about
  three in four), hide all (a few), or hide by run place (1st about half, rising to 90%), printed
  at a system's first tuplet and for lone tuplets more often, 5s and 7s shown more often.
- MuseScore users, mostly amateurs in PDMX; ASAP is curated. Real printed editions may differ.

## How much of the rhythm error is compounding? (2026-11-15)

`runs/overnight_2026-11-14/compounding.py` (output `compounding.log`): `l_system_100k` at
100,000 steps on OLiMPiC scanned dev (615 crops), each label bar read twice. Fed the labels, a bar
is right if the model makes no rhythm decision differently in it (a duration, dot or ratio; a
rest, chord, backup or forward where the label has another of those or a barline; the order of
slur and tie marks, where our labels and OLiMPiC's differ, is not counted). On its own (greedy, as
the dev check and pages read), a bar is right if its rhythm matches the bar it aligns to
(tuplet_bars.py), after imply_tuplets. For a wrong bar paired with one reading bar: whether its
voices still add up (seq.lmx_tuplets: grace notes and a chord's later notes take no time, forwards
do, a whole-bar rest fills it), against the reading's own bar (its time signature, else the length
most of its bars have) and against the label's.

| | Bars | Right fed | Right on its own | Wrong bars right fed (the history's doing) | Wrong bars that do not add up, by its own bar / the label's |
|---|---|---|---|---|---|
| Plain bars | 2,006 | 91.7% | 80.1% | 252 of 399 (63%) | 52% / 53% |
| Bars with tuplets | 308 | 70.8% | 53.9% | 65 of 142 (46%) | 52% / 59% |

- **Most rhythm errors are compounding.** Fed the right history, 92% of plain bars are read right;
  on its own, 80%. Nearly two thirds of the bars it gets wrong it would have got right given the
  right tokens before them. For tuplet bars, about half.
- Tuplets are also hard on their own: 29% of tuplet bars go wrong even fed (8% of plain bars).
- **About half the wrong bars do not add up**, by the reading's own bar length, so a check that
  needs no gold could find them; the other half are wrong and still add up (a quarter read as two
  eighths, a dot moved). This is the most a bar check could fix, if a better reading is on offer.
- What follows: worth trying both a decoding-side fix (beam search, reranked by bar fill, and a
  reverse model) and the training-side one ((n), scheduled sampling, on a pod now).

**Beam search** (`generate(beam=K)`, the readings ranked by mean log-probability per token; 39e6ac6),
the same 615 crops, beam 4 (37 minutes against greedy's 29):

| Bars read right | Greedy | Beam 4's best | Beam 4, the one filling most bars | Any of beam 4 (oracle) | Fed |
|---|---|---|---|---|---|
| Plain bars (2,006) | 80.1% | 80.1% | 80.9% | 84.4% | 91.7% |
| Bars with tuplets (308) | 53.9% | 55.5% | 56.8% | 59.4% | 70.8% |

- **Beam 4 alone does nothing for plain bars** and adds 1.6 points on tuplet bars.
- **Reranking its readings by bar fill adds a little** (0.8 and 1.3 points), a fifth to a quarter of
  what a perfect pick among them would (the oracle: 4.3 and 5.5 points).
- **What the alternatives change** (beam 4's 2,036 alternatives against its best, over the 615
  crops; a crop can have more than four when several readings end at one step): durations 19% of
  the differing tokens, tuplet tokens 19%, pitches 13%, voices and chords 12%, slurs, articulations
  and ties 18%. 38% differ by one token and 75% in one bar; 43% change some bar's rhythm; 54 are
  the same once our own tokens are dropped. So they are the best reading with one uncertain
  decision changed: they can mend a single wrong decision, not a run of them, which is what
  compounding leaves. Of the bars the best reading gets wrong, another reading has right about a
  quarter of the plain ones and a tenth to a fifth of the tuplet ones (beam 4 / 8).
- **The ceiling is low because the readings are alike**: even the best of four is 84%, far from the
  92% the model reads fed the right history. A reverse model reranking the same readings is bound
  by the same oracle. So with this beam, most of the compounding is out of a reranker's reach; it
  has to be fixed in training ((n)), or the beam made wider or more varied (beam 8 checked next).
- **Beam 8 against beam 4** (the first 300 crops, so higher rates; 17 minutes each):

  | Bars read right | Beam 4's best | Beam 8's best | Filling most bars, 4 / 8 | Any, 4 / 8 | Fed |
  |---|---|---|---|---|---|
  | Plain bars (944) | 85.1% | 84.9% | 84.7% / 84.4% | 88.1% / 89.3% | 93.9% |
  | Bars with tuplets (154) | 62.3% | 63.0% | 62.3% / 64.3% | 66.2% / 69.5% | 77.9% |

  A wider beam raises the ceiling slowly (1.2 and 3.3 points) and its best reading not at all; bar
  fill picks no better than the beam's own order on plain bars (about half of wrong bars still add
  up, and an alternative that fills is often wrong too). A better judge of the same readings, a
  reverse model, has 4-6 points of room at beam 8; worth training only if (n) leaves a gap.
- **Longer training, greedy**: `l_system_150k` at 120,000 steps (Polish 6.73, the best so far)
  against `l_system_100k` at 100,000 (7.44): plain bars right fed 92.6% / 91.7%, on its own
  83.3% / 80.1%; tuplet bars fed 78.6% / 70.8%, on its own 58.4% / 53.9%. Of its wrong bars 60%
  (plain) and 52% (tuplets) are still the history's doing. Training longer lifts both readings
  about alike; the compounding share stays.
- On Polish dev (two-staff pages, authors' alignment), beam 4 against greedy: print gold 7.41
  against 7.44, corrected 11.55 against 11.89. Within page noise on print; a third of a point on
  corrected. Not worth its cost on its own.

## What goes wrong in a wrong bar (2026-11-15)

Beam 4's best readings of the 615 crops (`compounding_beam4_readings.jsonl`; as greedy, 80.1% of
plain bars and 55.5% of tuplet bars right), each wrong bar against the label bar it pairs with, by
its timed events (notes and rests, a chord's later notes not counted):

| Wrong bars | Plain (388) | Tuplets (135) |
|---|---|---|
| Timed notes or rests missing | 56% | 36% |
| Timed notes or rests added | 9% | 7% |
| The same events; a chord note missing or added | 6% | 6% |
| The same events; lengths, order or voices wrong | 29% | 51% |
| ... of which the same notes, staves and order, only lengths wrong | 11% | 27% |

- **The commonest error is a missing event, not a wrong length.** Of 552 events missing in those
  bars, 243 are notes, 77 rests, and 232 rests the print does not show (`print-object:no`: the
  labels have 290, the readings 80). Counting a hidden rest as a forward, and a voice's trailing
  forwards as nothing, lifts bars right only from 80.1% to 81.4% (plain) and 55.5% to 58.8%
  (tuplets): mostly the reading writes no forward either, so the voice's next note starts early.
  A real timing error, though the missing event is invisible; the charge for hidden rests as such
  is 1-3 points.
- **It is polyphony.** By the number of voices in the label bar (staves count as voices):

  | Voices in the bar | Bars | Right | Events missing | A whole voice gone |
  |---|---|---|---|---|
  | 2 (one per staff) | 1,029 | 87.3% | 4.2% | 1 of 43 |
  | 3 | 984 | 73.3% | 14.3% | 27 of 141 |
  | 4 | 71 | 42.3% | 31.0% | 12 of 22 |
  | 5 or more | 230 | 56.1% | 26.1% | 34 of 60 |

  With one voice per staff the model reads 87% of bars right; a second voice on a staff costs
  14 points, and the missing events come with it: an inner voice's entry after a rest it leaves
  out, or the voice left out whole.
- **For a duration predictor solved per bar** (lengths chosen jointly so each voice fills the
  bar): its ceiling is the bars with the right events and only lengths wrong, 11% of the wrong
  plain bars and 27% of the wrong tuplet bars. Worth it for tuplets at most; the larger target is
  voices: the events a second voice on a staff holds, and when it enters.

## What the best model gets wrong, by root cause (2026-11-15)

`l_system_150k` at 120,000 steps (Polish dev 6.73, the best), greedy, on OLiMPiC scanned dev (615
crops, 2,314 bars). `runs/overnight_2026-11-14/bar_causes.py` (output `bar_causes_best_120k.txt`)
sorts each bar that differs from its label into the first cause that fits, voice by voice; a
hidden rest counts as the forward it is, and a bar with the label's tokens in another order
(chord marks) as right. 973 bars differ (38% of plain bars, 71% of bars with tuplets, marks
counted). Examples checked by eye (`bar_image.py` cuts a bar out of its crop).

| Root cause | Bars | Share of wrong bars | What it looks like |
|---|---|---|---|
| **Arcs: a tie read as a slur, or back** | 129 | 13% | the arc is found, its kind is wrong; often a tie between chords or between voices |
| **Arcs: a slur's ends, or an arc missing or added** | 177 | 18% | a long slur split in two, or ended a note early |
| **Second voices on a staff** | 225 | 23% | an inner voice's entry placed an eighth early (it must line up under the other voice's notes); a voice left out (dev crop 27); notes moved from one voice to another |
| ... the same notes at the same times, voices split otherwise | 50 | 5% | not visible on the page: a cross-staff arpeggio's voice, or an invisible whole-bar rest put on the other staff (dev 88, 97) |
| **Articulations** | 104 | 11% | marks tight against the notehead missed (tenuto dashes on chords, dev 17), accents added |
| **Pitch** | 101 | 10% | a step off (ledger lines; a note beamed across from the other staff, dev 91), an accidental missed or added, an octave |
| **Notes or rests added or missing, one voice** | 101 | 10% | an extra rest in a sparse bar of rests (dev 87: four rests read as five); fast runs cut short |
| **Tuplets** | 30 | 3% | ratio missing or wrong (8 more only spell the same lengths otherwise: 3in2 groups as 6in4, numbers unprinted, dev 94) |
| **Other lengths** | 46 | 5% | a dot missing or added, a value off; a cadenza's small notes (dev 84) |
| **Chord notes, grace notes** | 41 | 4% | a chord note missing or added |
| Other marks, bar count | 70 | 7% | |

On Polish dev (49 two-staff pages, print gold, `note_errors.py`, `note_errors_best_120k.txt`), of
about 16,000 gold notes: missing 421, extra 335, pitch (not an octave) 252, onset 149, duration
139, octave 57.

- **Most errors are real**: what the page cannot decide (voices split otherwise, tuplets spelled
  otherwise, hidden rests) is about 6% of the wrong bars.
- **Three large causes**: arcs (31%, of which a third are ties read as slurs or back), second
  voices on a staff (23%), and small marks (articulations, 11%). Pitch and lengths are 10% and 8%.
- **Checkable by arithmetic or geometry**: a tie joins two notes of the same pitch (a slur rarely
  does); a voice fills its bar, and an inner voice's entry lines up with the other voice's
  onsets; a bar of rests adds up. Durations alone are a smaller target (Lengths and tuplets 8%).
- Not yet ranked by what OMR-NED charges each cause (Polish's own breakdown is by note kind).

## What OMR-NED charges the best model for, by root cause (2026-11-15)

`l_system_150k` at 120,000 steps on Polish dev's 49 two-staff pages, against print gold, as
`polish_at.sh` scores them (authors' alignment, the ambiguous marks' refund; the ottava folding
left out, which moves a few pages). `runs/overnight_2026-11-14/ned_costs.py` records every edit
musicdiff makes, its cost and where it falls (`ned_costs_best_120k.jsonl`; its total, 8,939, is
the pages' distance exactly); `ned_causes.py` sorts them. musicdiff edits the reading into the
gold: a `noteins` is a gold note the reading lacks, a `notedel` a note it added. In each staff's
bar, a deletion and an insertion are read as one note misread: the same note at another onset or
in another voice, the pitch wrong, the length wrong. Of the gold's 2,156 staff-bars, 28% hold two
or more voices, with 38% of the notes.

| Root cause | Share of OMR-NED's cost | Of which in staff-bars with 2+ voices |
|---|---|---|
| **Notes missing** | 21.7% | 15.3% |
| **The right note at the wrong time** | 18.1% | 6.6% |
| **Bars read so badly musicdiff replaces them whole** (58, on few pages: 110, 042, 093 hold 57%) | 16.4% | - |
| **Extra notes** | 11.9% | 7.8% |
| **Pitch wrong** (with or without the length) | 11.6% | 5.6% |
| Slurs and other spanning marks (musicdiff's extras) | 6.6% | |
| Beams | 4.2% | |
| Lengths: notehead, dots, tuplets | 3.1% | |
| Accidentals | 2.1% | |
| Articulations and expressions | 2.0% | |
| Ties, grace notes | 1.7% | |

- **What moves notes in time is mostly a note before them left out**: in the staff-bars where
  notes are charged for the wrong onset, the same bar also lacks a note (26% of that cost) or a
  rest (24%), has a length or dot wrong (20%), or nothing else wrong on that staff (25%: the shift
  comes from elsewhere).
- **So leaving notes out is the largest cause**, about 30% of the cost with the shifts it brings,
  and most of it on staves with two voices: there notes go missing at four times the rate of
  single-voice staves (15.3% of the cost on 38% of the notes, against 6.4% on 62%). Per note,
  two-voice staff-bars cost about twice as much in all.
- Pitch is 12%; lengths as such, with the shifts they bring, about 7%; arcs, beams and marks
  together 16%.
- **Whole bars replaced** are bars read far from the gold (bar counts match the gold on each of
  those pages); not yet looked into page by page.
- On OLiMPiC dev the same model's wrong bars were mostly arcs and marks (above), but OMR-NED charges
  a missing note by all its parts, a slur by one: by cost, notes left out come first.

## Two voices on a staff: what goes wrong (2026-11-15)

The best model (`l_system_150k` at 120,000) on Polish dev's two-staff pages (print gold; musicdiff
skips what is marked invisible, and pairs voices in whichever order costs least, so voice order
and hidden rests are not charged) and OLiMPiC scanned dev; music21 for the Polish bars.

**Findings**
- **Voices are mostly counted right.** OLiMPiC dev: a staff-bar with two voices is read with two
  95% of the time (one: 3.9%); with three, the count is right 44%. The voices dropped are short
  (one or two notes; 24 of 59 open after a silence). On Polish, three voices are rare (0.7% of
  staff-bars; two voices 27%).
- **What goes missing is mostly the second voice's notes and rests, after the bar's start.** Of
  the notes and rests left out on two-voice staves (after pairing misreads): 61% in the second
  voice, 46% rests, 70% after the first beat. Extra notes there are 93% notes, 86% after the first
  beat; not doublings (28 of 452 repeat a note the gold has once), and the notes two voices share
  (one head, two stems: 320 in the gold) are read twice as they should be (285).
- **A second voice's printed rests are left out.** Of the gold's visible rests in two-voice
  staff-bars, the reading has a visible rest at the same onset for 65% (single-voice staves 89%);
  for 27% it has only the other voice's note there, the rest not written; 7% an invisible rest.
- **And its entries are misplaced.** Page 096 bar 4: the gold's lower voice is a half rest, then
  D-flat 4 on beat 3; the reading writes a hidden rest of one beat, so D-flat 4 comes on beat 2.
  Every later note of that voice is then charged as at the wrong onset.
- **Unprinted triplets in one voice read as plain values** (page 096 bars 4 and 14, 056 bar 6:
  triplet eighths or 16ths written as eighths or 16ths), moving every later onset.
- **Training sources disagree on how a second voice's gaps are drawn.** In the later voices of
  two-voice staff-bars (3,000 systems a source), gaps are visible rests in 79-85% of cases in the
  Verovio renders (pdmx, musescore, beams, marks, smashcima) and GrandStaff, 64% in `unmarked`, but
  43% in OLiMPiC (MuseScore users hide them; the images agree), which is weighted 2 in the mix and
  has the most polyphony (25% of staff-bars against 14-16% elsewhere).

**Hypotheses, with a test each**
1. *The second voice is written far from where it was seen.* LMX writes one voice through the bar,
   then backs up for the next, so the decoder must return to the bar's start and re-find what it
   skipped. Test: cross-attention while writing a second voice: does it go back to the bar's
   start, and is it weaker on bars where the voice is dropped or misplaced? (No training.)
2. *Placing a second voice's entry needs the other voice's time grid.* A forward's length is read
   from where the entry lines up under the first voice; the counting head counts only the current
   voice. Test: error rate of forward lengths against whether the entry lines up with a first-voice
   onset; probe whether the decoder state at a forward knows the first voice's onsets.
3. *A second voice's rests are optional to the model* because OLiMPiC, its largest polyphonic
   source, mostly hides them. Test: the same rest check on OLiMPiC synthetic dev against a PDMX
   (Verovio) dev set: if rests are kept on Verovio renders and dropped elsewhere, it is learned
   per source and leans on OLiMPiC's convention.
4. *Real engraving lays two voices out differently from Verovio* (rests displaced up or down,
   stems crossing, voices sharing heads), and most of the polyphony in training is Verovio's.
   Test: two-voice bar accuracy on OLiMPiC scanned (MuseScore engraving) against its synthetic
   twin (same music, MuseScore render) and against Verovio renders of the same scores.
5. *Unprinted triplets in polyphony* are the tuplet problem in another place: the beat is defined
   by the other voice. Test: hidden-tuplet accuracy in two-voice against one-voice bars.
6. *More polyphony on Polish than in training* (27% of staff-bars against 14-25%). Cheapest lever
   whatever the cause: weight two-voice systems up in the mix; test against (m) at 100,000.

**Hypotheses 1, 3 and 5 tested** (the best model; scripts in `runs/overnight_2026-11-14/`:
`voice_events.py` gives each event its staff, voice on that staff, onset and kind):

- **1, the second voice written far from where it was seen: not supported.** `voice_attention.py`
  (`voice_attention_120k.txt`), OLiMPiC scanned dev, labels fed. Averaged over layers the
  cross-attention is close to even, but layer 2's peak follows the notes: for first-voice events
  on two-voice staves it lands within 0.15 of the bar of the event's onset 92% of the time
  (correlation 0.91). At a later voice's first event it goes back just as well: 91% in bars the
  greedy reading gets right, 92% in bars it gets wrong (layer 3: 91% / 80%). Fed the backup, the
  decoder looks back to where the voice begins. What this does not test: whether it decides to
  write the backup at all.
- **3, the model treats a second voice's rests as optional: not supported.** `rest_keep.py`: of a
  later voice's printed rests, the reading keeps a rest on that staff at that onset for 94% on
  Verovio renders (300 polyphonic pdmx training systems), 99% on MuseScore renders (300
  olimpic_written training systems), 93% on OLiMPiC scanned dev; single-voice staves 91%, 97%, 93%.
  The rests drop only on Polish (65% against 89%). Everywhere it also draws a rest in about a fifth
  of the gaps a later voice leaves unprinted (19-23%).
- **5, unprinted tuplets harder in polyphony: not supported on OLiMPiC dev.** `tuplet_voices.py`:
  tuplet bars read right, numbers printed 56% (one voice, 64 bars) / 48% (two or more, 69); a
  number hidden 72% (88) / 78% (27). Too few hidden-and-polyphonic bars to rule it out, and Polish's
  gold does not say which numbers are printed.
- **What the Polish drop is, by eye** (`polish_bar.py` cuts a bar of a page; the page reader's
  layout gives the systems): both kinds. Some gold rests are not printed at all, though the gold
  calls them visible (kern marks an unprinted rest `yy`): page 096 bar 4's lower-voice half rest,
  page 095 bar 1's bass second voice. Others are printed, but where real engraving puts a lower
  voice's rests, displaced below the staff (page 055 bar 1, the bass); Verovio and MuseScore
  renders draw them otherwise. The reading's timing errors stand either way (096 bar 4: the lower
  voice's D-flat on beat 2 for beat 3).

So the multi-voice loss on Polish is not a decoder that fails to look back or a convention learned
from OLiMPiC; it is in part the gold (unprinted rests marked visible, charged by musicdiff), in part
real engraving's layout of two voices (hypothesis 4), and in part second-voice entries timed wrong.
Next: count the gold's unprinted-but-visible rests on two-voice staves (a correction for
polish_overrides, from the image); then test 4 against real-engraving training data.

**The gold's rests on split staves, checked against the print (2026-11-15).** `rest_audit.py` lists
every rest Polish dev gold draws (no `yy`) on a staff split into two or more voices, from the gold
alone (no reading chooses which are looked at): 439 rests on 34 pages, lines already rewritten by
an override left out. Five agents each checked a batch against the page images (`audit_view.py`
boxes the bar on its system; the barline finder is sometimes a bar off, and the agents placed
those bars by the gold's notes). Verdicts (`rest_audit_verdicts_*.jsonl`): 242 printed, 181 not
printed, 16 unsure; of the unsure, 11 are two silent voices under one drawn rest (one of the two
gold rests is not printed) and 5 cross-staff passages on page 056 (left as they are). Three of the
"not printed" checked again by eye (037 bar 18, 055 bar 4, 060 bar 8): all three right.
- 192 `hide_rest` overrides (a new override: the rest of one field, at a line and column, becomes
  a rest not drawn; `hide_rests` hides a whole range) on 28 pages, print standard. Page 108 pads the
  most (21 of its 31). Where earlier overrides insert spine changes (030, 056, 064, 069, 077), the
  list's staff labels can be wrong and a few rests on split staves may have been missed; the
  overrides point at line and column and are not affected.
- Best model (`l_system_150k` at 120,000), print gold, authors' alignment, two-staff pages: **6.73
  to 6.47** (whole-page 5.85). OMR-NED's cost 8,939 to 8,593: missing notes on two-voice staves
  1,368 to 969, extra notes there 698 to 741 (the reading draws a rest in some unprinted gaps,
  which the gold no longer matches). Two-voice missing notes are still 11.3% of the cost.
- Every run we compare, rescored on the corrected gold (`rescore_polish.sh gold_rests`: the same
  readings, print gold, authors' alignment, two-staff pages; T7's pages read again, its readings
  not kept): Seq2Seq 150k schedule at 100k / 120k / 150k 6.82 / 6.73 / 7.29 to 6.56 / **6.47** /
  7.03; staff 150k schedule 7.39 / 7.17 / 7.35 to 7.21 / 6.99 / 7.11; `l_system_100k` at 100k 7.44
  to 7.18; T7 at 100k 7.16 to 6.91. Seq2Seq gains a little more (0.26 against 0.18-0.25); the
  order and the decision stand. Scores from here on are against this gold.
- Not looked at: rests on staves with one voice, and the 7 three-staff pages.

**What "whole bars replaced" is (2026-11-15).** The largest single cause on the corrected gold
(17.1%, 58 bars), on few pages: 110, 042, 093 hold 57% of it. `ned_costs.py` now places a bar's
edit too. Pages 042 and 093: mostly small errors in passages that repeat. 042's bars 7-8 repeat
5-6; the reading drops two grace notes in bars 5 and 7 and misreads bar 6's rhythm (triplet 16ths
as a dotted 16th and 32nds), and has bar 8 right. 093's lower staff repeats bars 9 and 11; the
reading has one wrong pitch in each of bars 9 and 10. The authors' alignment first pairs bars that
match exactly: in a repeat it pairs the reading's right bar with the gold's earlier twin, and what
is left is deleted and inserted whole, at 20-54 a bar for an error or two. Page 110 is its dotted
`8` ottava passage (bars 23-27), which `ned_costs.py` scores without the ottava folding the
scorer allows (26.10 there against the score's 19.04; every other page agrees to 0.05).

With the page's bars compared as one block (`--whole-page`, as omr_ned.py's whole-page
alignment), the cost falls from 8,593 to 7,801 and the whole-bar cost from 1,470 to 569 (32 bars,
part of it page 110's ottava), while every note-level cause stays within a few percent. So about
900 of it was the alignment magnifying small errors. By cause, whole-page alignment:

| Cause | Share | 2+ voices / 1 voice |
|---|---|---|
| Notes at another onset | 20.7% | 7.5% / 13.2% |
| Notes missing | 20.4% | 13.1% / 7.3% |
| Extra notes | 15.0% | 9.6% / 5.4% |
| Pitch wrong (with or without length) | 13.4% | 6.3% / 7.1% |
| Whole bars replaced | 7.3% | |
| Slurs and other extras, beams | 9.7% | |

- **Polyphony is again the largest family**: the note-level causes on two-voice staves are 36.5%
  of the cost on 38% of the notes (one-voice staves 33% on 62%; per note 1.8 times).
- **Second: timing on one-voice staves** (13.2%), the compounding of a missing note or wrong
  length.
- The headline metric keeps the authors' alignment, so a small error in a repeated passage costs
  a whole bar or two there: fixing small errors in repeats is worth more than it looks.

**The four largest note-level kinds, regrouped by root cause (2026-11-15).** `ned_costs.py` now
records each edited note's context (grace, rest, chord size, clef, how far its outer pitches lie
from the middle line, an ottava over it, a tuplet); `note_causes.py` (`note_causes_best_120k.txt`,
whole-page alignment, corrected gold) pairs a bar's deletions and insertions as before and gives
every note-level edit a root cause: for a missing or extra note the first of ottava, other clef,
grace, a staff's later voice, rest, tuplet, chord tone, off the staff; for a misread pitch the
first of ottava or clef, octave, accidental, a step off the staff, a step on it; for a note moved
in time, the root cause of the earliest note missing or added before it on that staff in that bar.
Each is split by whether the staff holds two or more voices in the bar (kern's voice order is
arbitrary, so a dropped voice is as often the gold's first as its second). Note-level edits are
70% of the cost.

| Root cause | Share of the cost | Of which on staves with 2+ voices |
|---|---|---|
| Tuplets (a hidden triplet read as plain values, and what it moves) | 10.7% | 6.5% |
| A staff's later voice dropped, added or misplaced | 10.5% | 10.5% |
| Chord tones left out or added | 9.7% | 3.1% |
| Off the staff (ledger lines): left out, added, a step or two off | 7.1% | 2.4% |
| Notes moved by an error on another staff or in another bar | 6.0% | 1.2% |
| Pitch on the staff (a step, an accidental, an octave) | 5.8% | 2.7% |
| A plain note left out or added | 4.7% | 2.3% |
| A length or dot | 4.7% | 2.1% |
| Clef change or ottava | 4.4% | 2.5% |
| Rests | 3.5% | 1.5% |
| Grace notes | 3.0% | 1.7% |
| All note-level | 69.9% | 36.5% |

Seen by eye:
- *A low second voice below the staff, dropped whole* (page 012 bars 20-21: the bass's B1 half and
  whole notes two ledger lines down, stems down, a half rest drawn below; the reading has the
  upper chords right and no second voice).
- *Oom-pah bass, the voices merged* (022 bars 12-14: a held low note stems down under after-beat
  chords stems up, sharing its head with the first chord; the reading writes one voice and drops a
  chord).
- *Hidden triplets read as plain eighths* (096 bar 15, in the lower staff in treble clef; 042 bar
  6), every later onset moved.
- *Dotted rhythms misread* (051 bar 15, octave pairs: quarter and two 16ths read as a dotted
  quarter and two 32nds).
- *Chord tones left out*, on few pages: of 79 on one-voice staves, 30 on 051 (octave doublings)
  and 16 on 093.

So polyphony runs through it: half the tuplet cost and all the later-voice cost are on two-voice
staves, and every cause is a little worse there. The other large single causes are chord tones
(mostly one-voice, page-bound) and ledger lines.
- Also noticed (not fixed): page 097 bar 3, the gold's `8BBJ` may be printed an octave higher.


## Polyphony: three experiments toward a root cause (2026-11-15)

The best model (`l_system_150k` at 120,000), no training. Scripts in `runs/overnight_2026-11-14/`.

**1. Does it decide to start the second voice?** `backup_probe.py` (`backup_probe_120k.txt`),
OLiMPiC scanned dev, labels fed: at each `backup` that opens a staff's later voice (993), the
decoder's probability for `backup`, split by whether the greedy reading drops that voice (8.5%).
- Fed the right history, it chooses `backup` there for 86% of the voices it drops reading on its
  own (median probability 0.90), 98% of those it keeps. **It notices the voice**; the drop happens
  in free reading.
- What predicts a drop: entering after a silence (20% dropped against 5%), no notes at all (50% of
  16), one note (12%) against four or more (2%). The first voice's length: no effect.
- What becomes of a dropped voice (`voice_metrics.py`, chord notes counted): 36% merged (all its
  notes written in the other voice at their onsets), 22% partly, 42% lost.

**2. Is it the engraving?** `render_dev_verovio.py` draws OLiMPiC dev's 615 systems with Verovio as
our synthetic crops are drawn (`render_system`, random engraving options), with OLiMPiC's labels:
the same music and labels in three engravings. `voice_metrics.py`, bars read right:

| Same 615 systems | Bars with a two-voice staff | Bars without | Voices dropped |
|---|---|---|---|
| MuseScore, printed and scanned | 65.3% | 88.6% | 5.4% |
| Verovio | 66.0% | 94.3% | 5.7% |

(The MuseScore synthetic twin stopped at 130 systems on an unreadable image.) On Verovio's
engraving, the one our training draws most, one-voice bars get easier and two-voice bars do not:
**polyphony is as hard on clean renders as on scans**. The wrong two-voice bars go wrong alike in
both: a forward's length (an entry placed wrong) 20% / 18%, notes added to a voice 20% / 17%, a
voice missing 17% / 17%, added 13% / 6%, notes missing 12% / 12%; voice structure, not notes.
Second-voice rests are kept alike (94% / 93%). Real engraving (Polish) is other music and not
compared here; it may add to this, but it is not the main cause.

**3. Are Polish's textures rare in training?** `textures.py` (`textures.txt`): two-voice
staff-bars flagged held (a note held through two or more of the other voice's onsets: oom-pah
basses, pedal notes), late (a voice entering after a silence), together (shared onsets), else
independent; and whether a voice lies mostly off the staff.

| | Two-voice staff-bars | Held | Late | Together | Independent | A voice off the staff |
|---|---|---|---|---|---|---|
| Polish dev gold | 27.9% | 53% | 18% | 4% | 24% | 49% |
| olimpic_written | 26.0% | 45% | 18% | 11% | 27% | 59% |
| unmarked | 20.0% | 54% | 24% | 6% | 17% | 58% |
| pdmx | 16.6% | 38% | 27% | 16% | 18% | 53% |
| musescore / smashcima | 15.0 / 14.9% | 40 / 39% | 27 / 28% | 17 / 14% | 16 / 19% | 53 / 52% |
| grandstaff_written_v2 | 13.7% | 41% | 17% | 9% | 32% | 54% |
| musicorpus | 9.9% | 28% | 16% | 30% | 25% | 33% |

The textures are not rare: training's two-voice writing has Polish's mix. Only the amount differs
(Polish 28% of staff-bars, most sources 14-20%).

**4. Is the entry gap itself hard?** `entry_probe.py` (`entry_probe_120k.txt`), the same dev, labels
fed, bars with a two-voice staff: the decoder's first choice at each duration token. Right for
99.2% of note and rest durations (7,628), 92.2% of forwards inside a voice (141), 89.0% of the
forward that opens a later voice (109). Fed the right history, a gap is about ten times as likely
to be wrong as a note's length: not only compounding. Of the 12 wrong entry gaps, 10 would bring
the voice in under another of the staff's notes (the right kind of place, the wrong note), 2 at no
onset there. Few cases, a lean; it supports writing a voice's entry, and gaps in general, as a
position in the bar (an onset the decoder already knows, since it lines entries up with the other
voice's notes) rather than a length it must work out.

**So far:** the model sees the second voice; on any engraving it then loses or merges it in free
reading, or times its entry wrong (a forward's length), most of all when the voice enters after a
silence. Not perception, not a texture missing from training. What is left: how a second voice is
written (a whole voice after a backup, its entry as a forward's length, decided far from where
the voice's notes are), compounding in free reading ((n) tests that), and the amount of two-voice
training data. Experiments it points to: (n)'s two-voice bars against (m)'s; two-voice systems
weighted up; a voice's entry written as its position in the bar rather than a forward's length.

## (m) and (n): the meter, and training on its own readings (2026-11-15)

Against (l)'s `l_system_100k` (Seq2Seq, T7's data and 100,000-step schedule, no meter: dev 0.0717,
Polish 7.44), seed 0, Community RTX 5090s, `rhythm` branch at cd6a297, where every model reads
the meter in force (seq.meter; `--meter-context` retired):
- (m) `m_system_meter_100k`: (l) with the meter. Against (l): what the meter does for Seq2Seq
  (on the staff model, T8: tuplet tokens -5.4 per 100, durations -0.6, nothing else moved).
- (n) `n_system_meter_own_100k`: (m) with `--own-readings 0.25`: a share of the decoder's input
  tokens, rising to a quarter by mid-schedule, replaced by tokens sampled from its own reading of
  the batch (scheduled sampling, two passes). Against (m): whether training on its own mistakes
  cuts the compounding the counting probe points to.

Read by dev SER, tuplet bars, errors by kind of token (`category_errors.py`) and Polish dev at
60k, 80k and 100k.

**(m) at 100,000** (pod gone, exit 0), against (l) at 100,000 (no meter): dev SER 0.0676 against
0.0717 (50k / 60k / 80k: 0.0827 / 0.0764 / 0.0670); outer notes, both sets, 0.0635 against 0.0652;
tuplet-ratio tokens read 80.1% against 68.2%; tuplet bars right, numbers shown 62.9% against 51.5%,
a number hidden 69.7% against 68.5%; bars without tuplets 82.3% against 82.5%; false ottava tokens
189 against 362. The meter helps printed tuplets most and hidden ones hardly; nothing else
moves.

Polish dev, corrected gold (print, authors' alignment, two-staff pages), against (l):

| Step | 60k | 80k | 100k |
|---|---|---|---|
| (l) no meter | 8.90 | **7.97** | **7.18** |
| (m) meter | 8.91 | 8.54 | 7.63 |

Level at 60k, behind by 0.57 and 0.45 after: the meter does not help on pages. Where the page prints
a time signature (23 pages) both read it right (22) and (m) is still worse (7.45 against 6.79), so
not a wrong meter; second-voice rests explain little (kept 87% against 89%). Dev hands a meter model
the label's meter (even where none is printed), which pages never get; its dev gain is in part that.
The meter is off by default again (32a8995).

**(n)'s first start was broken** (12:23 PM to 1:50 PM, about 11,000 steps). Its training loss ran
1.4-1.9 above (m)'s and (l)'s from the first thousand steps, when under 1% of its inputs were
replaced. Cause: before torch 2.11, autocast keeps each weight's bf16 cast for the rest of the
step, and a cast first made under no_grad carries no gradient. The pods run torch 2.8 (the local
GPU 2.11, where the same code trained normally), so the second pass reused the sampling pass's
casts and the decoder's weights got no gradient. Fixed at 9acd037 (the sampling pass under its
own uncached autocast; a test that fails on torch 2.8 before the fix and passes after), and (n)
restarted from scratch on the same pod at about 2:00 PM; the broken run is kept as
`runs/n_broken_autocast`. (m) is unaffected: it has no pass under no_grad. Expected end about
11:30 PM.

**(n) at 100,000** (pod gone, exit 0), against (m) at 100,000: dev SER 0.0717 against 0.0676; outer
notes 0.0618 against 0.0635; tuplet-ratio tokens read 80.9% against 80.1%. Polish dev, corrected
gold, two-staff pages (authors' alignment as above; whole-page in brackets):

| Step | 60k | 80k | 100k |
|---|---|---|---|
| (l) no meter | 8.90 (8.06) | **7.97** (7.35) | **7.18** (6.61) |
| (m) meter | 8.91 (7.76) | 8.54 (7.29) | 7.63 (7.03) |
| (n) meter, own readings | 9.19 (8.38) | 8.15 (7.18) | 8.00 (7.11) |

Training on a quarter of its own readings does not help: against (m) it is ahead at 80k and behind
at 60k and 100k, and behind (l) at every step. Not promoted (`--own-readings` stays off by default).

Two voices, OLiMPiC scanned dev's 615 systems holding a two-voice staff, each run at 100,000
(`read_samples.py --polyphonic`, `voice_metrics.py`, `voice_metrics_lmn_100k.txt`):

| Run | Two-voice staff-bars dropped | Of those merged / partly / lost | Bars right, two-voice staff | Bars right, none |
|---|---|---|---|---|
| (l) | 8.6% | 29% / 29% / 42% | **60.7%** | **86.5%** |
| (m) | 8.4% | 30% / 32% / 39% | 59.3% | 85.5% |
| (n) | 9.7% | 34% / 31% / 36% | 58.3% | 85.4% |

Its own readings in training do not keep the second voice: (n) drops more of them, not fewer.
Compounding in free reading is not cured by scheduled sampling at this share. (m)'s better dev SER
does not show in bars read right either (with the label's meter handed to it).

## (o) and (p): how a second voice is written (2026-11-15)

From "Polyphony: three experiments toward a root cause": the model notices a staff's second voice
but drops, merges or mistimes it reading on its own, and an entry gap's length is ten times as
hard as a note's. Two label forms (`seq.label_form`, applied as labels load, taken out of
readings; round trip over 32,040 training labels from every source with no visible note changed),
each against `l_system_100k` (Seq2Seq, T7's data and 100,000-step schedule, no meter: dev 0.0717,
Polish 7.18 on the corrected gold), seed 0, Community RTX 5090s, `rhythm` at 32a8995:
- (o) `o_system_voice_counts_100k`, `--voice-counts`: after each `measure`, a `voices:N` per staff
  (how many voices it holds in the bar), so the decoder commits to them before writing any.
- (p) `p_system_canonical_gaps_100k`, `--canonical-gaps`: a return to the bar's start as one
  token, `backup:bar` (98% of backups; their length spelled in note values, often two tokens, is
  arithmetic the model need not do), and every run of gaps (forwards, rests not drawn) spelled one
  way, as forwards adding up to it.

The meter is off in both (and by default again): on Polish (m) reads worse than (l), 7.63
against 7.18 at 100,000, 7.45 against 6.79 on the 23 pages that print a time signature, where
both read it right (22 of 23); so not a wrong meter but the meter run itself, or one seed's
noise. On OLiMPiC dev a meter model is handed the label's meter, even on systems that print none,
which pages never get: its dev gain is in part that.

**(p) at 100,000** (pod gone, exit 0), against (l) at 100,000: dev SER 0.0692 against 0.0717. Polish
dev, corrected gold, two-staff pages (authors' alignment; whole-page in brackets):

| Step | 60k | 80k | 100k |
|---|---|---|---|
| (l) plain | 8.90 (8.06) | 7.97 (7.35) | 7.18 (6.61) |
| (p) canonical gaps | **7.64** (7.12) | **6.98** (6.31) | **6.85** (6.39) |

Ahead at every step, by 1.26, 0.99 and 0.33. Two voices on OLiMPiC scanned dev (as above, 615
systems, `voice_metrics_p_system_canonical_gaps_100k.txt`): two-voice staff-bars dropped 7.1%
against (l)'s 8.6%, and of those dropped, lost outright 26% against 42% (merged 40%, partly 34%);
bars right with a two-voice staff 60.0% against 60.7%, without 86.1% against 86.5%. Fewer voices
dropped, and those dropped mostly kept as notes in the other voice, which costs less on pages.
(`read_samples.py` now takes readings out of the model's label form; (l), (m), (n) are plain, so
their readings are unchanged.)

**(o) at 100,000** (pod gone, exit 0): dev SER 0.0742 against (l)'s 0.0717. Polish dev as above:

| Step | 60k | 80k | 100k |
|---|---|---|---|
| (l) plain | 8.90 (8.06) | 7.97 (7.35) | 7.18 (6.61) |
| (o) voice counts | 8.89 (7.76) | 7.60 (6.84) | 7.32 (6.48) |
| (p) canonical gaps | **7.64** (7.12) | **6.98** (6.31) | **6.85** (6.39) |

Mixed against (l) (level, ahead 0.37, behind 0.14 by the authors' alignment; ahead at every step
whole-page) and behind (p) at every step. Two voices on OLiMPiC scanned dev: dropped 8.3% (l 8.6%,
p 7.1%), lost outright 45% of those (l 42%, p 26%); bars right with a two-voice staff 61.3%, the
best of the five, without 84.7%, the worst. Counting a staff's voices first barely changes how many
it drops. Writing where a voice enters in one form (p) is what helps: (p) is the label form to
build on.

**(p) against (l): what changes.** Polish dev, OMR-NED cost by cause (`ned_costs.py --whole-page`,
`ned_causes.py`, corrected gold, 49 two-staff pages, at 100,000; `ned_causes_l_vs_p.txt`): 8,851
to 8,403.

| Cause | (l) | (p) | Change |
|---|---|---|---|
| Missing note, 2+ voices | 1,360 | 1,037 | -323 |
| Extra note, 2+ voices | 1,096 | 797 | -299 |
| Pitch and length wrong, 2+ voices | 335 | 215 | -120 |
| Missing note, 1 voice | 651 | 533 | -118 |
| Whole bar replaced | 856 | 806 | -50 |
| Same note, other onset, 2+ voices | 561 | 832 | +271 |
| Same note, other onset, 1 voice | 717 | 853 | +136 |
| Tuplet edits (edittuplet) | 86 | 152 | +66 |

(p) keeps notes on two-voice staves that (l) drops or replaces (-742), and gives back 407 by writing
some of them at the wrong onset, on one-voice staves too, and more tuplet marks wrong.

OLiMPiC scanned dev, the 615 systems holding a two-voice staff, bar by bar (`compare_bars.py`,
`compare_bars_l_p.txt`). Labels and readings are compared with their gaps spelled one way and gaps
that end a voice left out, as both draw nothing: the label's hidden rests are forwards in (p)'s
readings, and (p) leaves out the padding to the bar's end, which a token comparison counts against
it (`voice_metrics.py`'s bars right for (p) above are low for that reason). Of 2,352 bars, both read
1,614 right and 499 wrong; only (l) 106, only (p) 133 (bars right 73.1% against 74.3%).
- Where only (p) is right, (l)'s error: notes at other onsets 63%, lengths, rests or marks 16%, a
  voice dropped 9%.
- Where only (l) is right, (p)'s error: notes at other onsets 56%, lengths, rests or marks 26%
  (tuplet ratios: 3in2 left out or added, 3in2 written 6in4), a voice added 9%, a voice dropped 5%.
  These bars hold a tuplet more often (24% against 15% where (p) wins).

**(p) against (l): wrong onsets, tuplets, and the two-voice bars it newly reads right**
(`p_patterns.py`, `p_patterns_l_p.txt`; OLiMPiC scanned dev as above, compared as `compare_bars.py`;
Polish from the `ned_costs` edits).
- Where a voice's notes go out of place (dev, wrong bars, the first event out of place in a voice
  read with the right voice count): at the voice's entry, (l) 303 voices, (p) 101; after the event
  before it read another value, 159 against 187; after a tuplet's ratio missed or added, 56 against
  73. (p) places voices where they enter; it reads a few more values wrong.
- Two-voice bars only (p) reads right, against those both read right: the label's backup is spelled
  awkwardly (two tokens, dotted, or under a quarter) in 64% against 43% (46% where only (l) is
  right); a voice ends before the bar on 36% of their two-voice staves against 12%; the voices share
  every onset on 24% against 12%. (l)'s error there: notes at other onsets, from the voice's entry
  (later voice 41, first voice 24 of 66). What (p) gains is the backup's arithmetic.
- Polish, measures where only (p) writes notes at the wrong onset (44): there (p) costs 1,297, (l)
  500, so these are real losses, not notes (l) dropped. 39 of the 44 hold no tuplet in the edited
  notes; the worst are values misread (sixteenths as 32nds, a sixteenth rest as an eighth), the rest
  of the voice shifted after them, plus a few triplets left out or added. Whether a lost checksum
  explains it: no; (p)'s wrong dev bars still have every voice fill the bar as often as (l)'s (49.0%
  against 49.1%).
- Tuplets: tuplet bars read right 52.6% against 54.4% of 270 (5 bars); a ratio added in 33 wrong
  bars against 22; Polish tuplet edits +66 cost (0.8% of the total). No pattern beyond noise: by
  printed or hidden numbers and one or two voices, every cell is within 4 bars.

**OMR-NED cost by root cause for (p)** (`note_causes.py` on the whole-page edits, corrected gold,
49 two-staff Polish dev pages, both at 100,000; `note_causes_p_system_canonical_gaps_100k_100000.txt`,
`note_causes_l_system_100k_100000.txt`; the other edits grouped from `ned_causes_l_vs_p.txt`):

| Root cause | (p) | Share | Against (l) |
|---|---|---|---|
| Tuplets, notes (missing 478, extra 172, misread 242, moved 172) | 1,064 | 12.7% | +115 |
| A staff's later voice | 924 | 11.0% | -474 |
| A chord's note | 828 | 9.9% | -8 |
| Whole bar replaced | 806 | 9.6% | -50 |
| Text, dynamics and other marks (extras) | 619 | 7.4% | -31 |
| Off the staff | 459 | 5.5% | -53 |
| Moved, nothing wrong on that staff in the bar | 431 | 5.1% | +140 |
| Clef or ottava | 408 | 4.9% | +83 |
| Pitch on the staff | 388 | 4.6% | -31 |
| Beams | 385 | 4.6% | -8 |
| A rest | 356 | 4.2% | +49 |
| A plain note | 293 | 3.5% | -134 |
| A length or dot | 286 | 3.4% | +29 |
| Tuplet marks (brackets, numbers) | 226 | 2.7% | +72 |
| Noteheads, dots, grace marks | 225 | 2.7% | +37 |
| Articulations and expressions | 218 | 2.6% | +36 |
| Accidentals | 202 | 2.4% | -4 |
| A grace note | 181 | 2.2% | -203 |
| Ties | 104 | 1.2% | -13 |
| Total | 8,403 | | -448 |

Tuplets, notes and marks together, 1,290 (15.4%), are now the largest cause, ahead of a staff's
later voice; next chord notes, then whole bars replaced.

**Tuplet cost by whether the print shows the number.** Polish: the gold's kern marks hidden numbers
(`*Xtuplet`, `*tuplet`; converter21 sets tupletActualShow on a group's first note only), now in
`ned_costs.py`'s rows (`tuplet_numbers`) and split by `note_causes.py`; checked against the page
images on 003 and 037 (hidden, no numbers drawn), 065 (printed) and 096 (mixed, its hidden part).
Tuplet notes and marks, whole-page alignment, corrected gold, at 100,000
(`note_causes_*_tuplets.txt`):

| Polish bars whose tuplets | Bars | (l) | (p) | (p) per bar |
|---|---|---|---|---|
| hide the number | 147 | 583 (6.6%) | 658 (7.8%) | 4.5 |
| print it | 63 | 376 (4.2%) | 374 (4.5%) | 5.9 |
| no tuplet in the gold's bar | | 144 (1.6%) | 258 (3.1%) | |

OLiMPiC dev, all 615 clean systems, scanned (`tuplet_split.py`, the crop's MusicXML
show-number; token edits per bar as compare_bars.py compares them; `tuplet_split_l_p.txt`):

| OLiMPiC scanned bars whose tuplets | Bars | (l) right | (p) right | (l) edits | (p) edits |
|---|---|---|---|---|---|
| hide every number | 104 | 72.1% | **77.9%** | 900 (8.2%) | **614 (5.9%)** |
| print every number | 133 | 52.6% | 50.4% | 1,556 (14.1%) | 1,525 (14.7%) |
| some of each | 11 | 63.6% | 63.6% | 215 | 97 |
| no tuplet | 2,066 | 80.4% | 80.8% | 8,347 | 8,118 |

The synthetic twin stopped at 128 systems on an unreadable image (as before); on those, hidden 10
bars, printed 42: too few to read. Per bar, printed tuplets cost more than hidden ones on both sets
(Polish 5.9 against 4.5; OLiMPiC 0.114 against 0.043 edits per label token for (p)). Polish holds
more hidden-number bars than printed (147 against 63), OLiMPiC fewer (104 against 133), so Polish's
tuplet cost is mostly hidden by count. (p) reads hidden tuplets better than (l) on OLiMPiC and a
little worse on Polish; printed ones are level on both.

**How tuplets are misread** (`tuplet_kinds.py`; Polish from `ned_costs.py` rows that now record each
tuplet edit's group types and what is drawn, `tuplet_kinds_polish.txt`; OLiMPiC scanned dev, all 615
clean systems reread keeping tuplet:hidden, `tuplet_kinds_olimpic.txt`). In OLiMPiC, 21 systems
(60 bars, 242 notes) carry tuplets with no `<tuplet>` element at all: nothing drawn, so hidden.

Polish, cost of tuplet notes' edits and tuplet marks, with the reading's notes written in place of
a tuplet counted as well (wider than note_causes.py's root cause, which charges those to plain
notes):

| Kind | (l) | (p) | (p) hidden / printed / no gold tuplet |
|---|---|---|---|
| Rhythm: the notes read without the tuplet | 688 | 371 | 190 / 181 / 0 |
| Tuplet notes left out | 446 | 416 | 311 / 105 / 0 |
| Tuplet notes added | 281 | 292 | 43 / 17 / 232 |
| Length at the same onset | 322 | 242 | 157 / 43 / 42 |
| Moved | 140 | 171 | 22 / 149 / 0 |
| Number or bracket drawn otherwise | 80 | 146 | 116 / 30 / 0 |
| Pitch | 70 | 145 | 61 / 84 / 0 |
| Grouping | 74 | 80 | 36 / 30 / 14 |
| Another tuplet rhythm | 9 | 9 | 0 / 9 / 0 |
| Total | 2,110 | 1,872 | |

OLiMPiC scanned, label bars with a tuplet read wrong, (l) / (p): numbers hidden or not drawn at
all, 66 / 46 of 164 (ratio left out 37 / 33); printed, 63 / 66 of 133 (ratio left out 34 / 30,
another ratio 6 / 7, other pitches 6 / 8, notes missing or added 3 / 7, other onsets 7 / 6). Every
label group, its number as the print draws it: of 566 hidden, shown 44.0% / 55.1%, as printed
38.7% / 34.5%, group not read 17.3% / 10.4%; of about 360 printed, as printed 70.5% / 70.8%, hidden
4.5% / 6.6%, not read 25.1% / 22.7%.

The commonest misread is the tuplet not read at all, its notes written as plain values. Next, a
hidden number drawn: the models show a hidden group's number about half the time, and rarely hide a
printed one. Pitches are a small share. (p) reads hidden tuplets' rhythm better than (l) (Polish
504 to 190, OLiMPiC 66 to 46 bars wrong) but draws their numbers more often; printed tuplets are
no better. Counted this way, (p)'s tuplet cost is 238 lower than (l)'s, not higher.

**What a tuplet's notes are read as** (`tuplet_values.py`, `tuplet_values_l_p.txt`; OLiMPiC scanned
dev, all 615 clean systems; each label note under a ratio matched to the reading's note in the same
voice by pitch sequence). (l) / (p), of 2,880 / 2,911 notes: kept 77.6% / 87.0%; the same note value
without the ratio 16.5% / 7.8%; the same value under another ratio 4.1% / 2.9%; another value 1.7% /
2.4%. So a tuplet read as plain values is the same note shape written without its ratio (`16th 3in2`
to `16th` 153 / 120 times, `32nd 6in4` to `32nd` 264 / 16, `eighth 3in2` to `eighth` 24 / 46), not a
value chosen to fit the beat. "Another ratio" is mostly `16th 3in2` written `16th 6in4` (119 / 81):
the same lengths grouped as a sextuplet, a grouping and number error, not a rhythm one. `half 2in1`
read as `32nd` or `64th` (30 / 48) is probably two-note tremolos, unchecked.

## Is (p)'s tuplet gain one song? (2026-11-16, TODO step 1a)

Yes, on both sets, so "(p) reads hidden tuplets better" (above) is dropped until step 2's seeds
say otherwise. Saved readings of (l) and (p) at 100,000 steps, corrected gold, whole-page alignment.

- **OLiMPiC** (`tuplet_values.py`, now split by song; `tuplet_values_l_p_by_song.txt`): `32nd 6in4`
  read as plain 32nds, 264 / 16, is one song, 6801790, which (p) reads at 512 of 604 tuplet notes
  kept against (l)'s 248 of 612. Without it, tuplet notes kept are 87.7% / 87.6% (1,988 of 2,268 /
  2,020 of 2,307): no difference. The other common misreadings sit in two to four songs each
  (`16th 3in2` to `16th`: 6801790 and 6581327; to `16th 6in4`: 6259566).
- **Polish** (`tuplet_kinds.py polish`, now split by page; `tuplet_kinds_polish_by_page.txt`):
  (p)'s tuplet cost is 238 lower in all, and page 003 alone is 411 lower (431 to 20; then 088, 153
  lower). Without 003, (p) is 173 higher than (l): 096 +90, 110 +89, 087 +82, 077 +66, 069 +42.
  "Read without a tuplet", 688 to 371, is 003 216 to under 22 and 088 66 to under 18; 081 rose (47
  to 69).

Both of (p)'s large tuplet gains are a single score whose hidden groups it happened to read.
Whether that is the label form or seed luck is what step 2's seeds (running) decide.

## Why `unmarked` at weight 3 hurt Polish (2026-11-16, TODO step 1c)

T6 and the two staff baselines at 50,000 read again on Polish dev (their readings had not been
kept; `reread_1c.sh`, each report identical to the one saved), then `ned_costs.py --whole-page`
against corrected gold and `tuplet_kinds.py polish` (`tuplet_kinds_polish_t6.txt`).

- **One page holds most of it.** Edit cost T6 14,406 against the baselines' 12,100 / 12,948 (mean
  12,524): +1,882. Page 071 alone is +1,102 (72 to 1,174). Without it T6 is +780, inside the two
  baselines' own gap (+848); 18 pages worse and 14 better by more than 20. Next largest: 096 +514
  (more hidden tuplets read as plain notes: 423 against 150 / 118).
- **071 is a misread meter, made into tuplets by a page rule.** It is in 9/8. All three models
  misread the time signature: the baselines as 3/8, T6 as 6/8. T6's raw reading (page re-read
  with `seq_pages.py`, which now keeps `<page>.lmx.json`) has no tuplet ratio at all; its 119 of
  281 notes in tuplets are `imply_tuplets`: nine eighths in a bar taken as 6/8 fit as triplets,
  so the rule writes them over the whole page. In a bar taken as 3/8 nothing fits, and the
  baselines' pages are left alone. Tuplet notes added where the gold has none: T6 642 (071: 490)
  against 112 / 177.

So the `unmarked` crops did not teach the model to write tuplets where none are: T6 wrote no
ratio on 071, and without 071 its loss is seed-sized. What it shows is a weakness of the page rule.
One misread time signature makes `imply_tuplets` rewrite a whole page, and nothing checks whether
the meter the bars imply agrees with the one read. That belongs with 1b (the rules, each switched
off on saved readings). For step 3c: raising hidden numbers is not ruled out by T6. The 096 cost is
the open part.

## (p)'s invented tuplets: the model or the page rules? (2026-11-16, TODO step 1b)

(l) and (p) at 100,000 read again on Polish dev (`reread_1b.sh`, reports identical to the saved
ones), now keeping each system's reading before the page rules (`seq_pages.py` writes
`<page>.lmx.json`). `rule_ablation.py` rebuilds the pages with each rule off in turn (with every
rule on it matches `seq_pages.py`'s MusicXML byte for byte), `ned_costs.py --whole-page` scores
them against corrected gold, and `rule_ablation_report.py` compares them
(`rule_ablation_l_p.txt`). "Added" is the cost of tuplet notes where the gold's bar has none.

| Rule switched off | (l): cost change, pages helped / hurt, added | (p): the same |
|---|---|---|
| None (all on) | 8,851, added 224 | 8,403, added 232 |
| Implied tuplets | +2,277, 15 / 2, 110 | +1,133, 12 / 3, 80 |
| Wrong tuplet marks cleared | +122, 7 / 2, 273 | +514, 9 / 1, 318 |
| One beam too many dropped | +286, 6 / 1, 224 | +118, 3 / 1, 232 |
| A dot too many taken away | +113, 2 / 1, 224 | +138, 8 / 2, 232 |

- **Mostly the rule.** Of (p)'s 232, implied tuplets write 152; the model's own ratios leave 80,
  fewer than (l)'s 110. The rule writes more on (p) than on (l) (152 against 114), on pages it left
  alone before: 051 +30, 069 +27, 087 +20, 049 +12 (093 and 065 on both). That fits the TODO's
  guess that the rule's test (does a voice fill its bar?) misreads (p)'s voices, which leave out
  the padding to the bar's end. Not yet checked bar by bar.
- **Every rule still pays on both**, each by more than it costs: implied tuplets by far the most,
  but half as much on (p) (+1,133 against +2,277), which writes more ratios itself.
- With 1c (071: a misread 9/8 taken as 6/8, the page filled with triplets), the rule's two
  weaknesses are what it trusts: a voice's length in (p)'s form, and a meter read once.

Next: the rule taught (p)'s form (a voice that stops early is not short), and a meter the bars
contradict not used for implying. Both are fixes to the rule, with no training; measured as here.

## Implied tuplets only where another voice fills the bar (2026-11-16, kept)

From 1b and 1c: `imply_tuplets` made tuplets in bars where every voice overflows, which is a
barline missed (Polish 051 bar 22: a dot dropped and the next bar run on, the bass then made
triplets) or a meter misread (071, 9/8 read as 6/8), not a tuplet. Where a tuplet was read as
plain notes, another voice usually fills the bar (087 bar 4: the bass fills 3/4, the upper
staff's quintuplet read as plain 16ths). Now tuplets are implied only in measures where some voice
fills the bar (`filled`, as `dots_mended` already asks). Tried once, against a rule fixed before
(kept if the cost falls on (l) and (p), 003 worsens by no more than 5, and no correct OLiMPiC label
is newly changed). Saved raw readings at 100,000, corrected gold, whole-page alignment:

| | (l) | (p) |
|---|---|---|
| Edit cost | 8,851 to 8,753 (-98) | 8,403 to 8,270 (-133) |
| Pages better / worse by more than 5 | 2 / 0 | 3 / 0 |
| 003 | unchanged | unchanged |
| Tuplet notes added where the gold has none | 224 to 159 | 232 to 167 |
| Largest | 093 -78, 110 -20 | 051 -59, 093 -46, 110 -28 |

OLiMPiC dev's page gold through every rule: mean 0.454 to 0.021, pages changed 5 to 3 (the three
left are the beam rule's, 1.34 at most), none newly. 6259566's two pages are mended only because
their bars hold one voice: the meter bug (TODO 2a) stands. The cost: a bar whose every voice is an
unmarked tuplet (both hands in triplets, no number) is no longer repaired; none such moved on
Polish dev. It is a page rule chosen on Polish dev (the TODO's leakage note), small (about 1.5% of
the cost), and decided by a criterion fixed beforehand. Polish numbers from here on are on it.

## Printed tuplets whose ratio is left out, by eye (2026-11-16, TODO step 1e)

OLiMPiC scanned dev, label bars of kind "printed" read without their ratio: 31 for (p), 34 for
(l), 42 different (a subagent's look at every system, `scratchpad/look_1e/results.tsv`; six bars
taken as repeats of a figure already seen; `bar_image.py` fails on a system's last bar and often
misplaces barlines, so whole crops were used). For (p):

| What the print shows | Bars |
|---|---|
| No number at all: song 6801790 (16th groups, a rest then two notes, no 3 or 6 anywhere; 14 bars over both models) | 9 |
| Number far from its notes or in a slur (6011095's "4" at a long slur's top; 6629763's small "3" under stem-up chords; 6499366's tiny "3", read as grace notes) | 8 |
| Quarter-plus-eighth triplets, unbeamed, the "3" in a small arc (6656152, 6652787); the beamed group beside them read right; no sextuplets | 5 |
| Number printed once for a run (6259566; 6249298 p1-s4, treble only) | 3 |
| Tremolo (6249298 p1-s4 bar 3) | 1 |
| Other: a clear "3" after a beamed grace figure (6011095 p3-s3, 3 bars), a label error, one chord tone | 5 |

**Label errors.** 6801790's tuplets print no number, yet its MusicXML carries 20 `<tuplet>`
elements none marked `show-number="none"` and the as-printed labels no `tuplet:hidden` (checked by
eye here on p3-s4). By the print they are hidden-number bars counted as printed. So the song that
held all of (p)'s OLiMPiC tuplet gain (1a) is a hidden-number song: (p) wrote the ratio of
unnumbered 32nd groups there (512 of 604 notes kept, (l) 248 of 612). Also 6249298 p1-s4 bar 3
(`6in4` on a tremolo chord, nothing printed) and, less sure on a low-resolution scan, 6499366
p1-s1 bar 1 (bass: rest, A1, B1 labelled triplet eighths; the print looks like an eighth rest, a
grace note and an eighth).

Most of the rest is how the number is set (far up a slur, a small arc over unbeamed groups, once
for a run): training data with numbers set so (TODO 3c) rather than a page rule. Whether OLiMPiC's
*training* labels mark unnumbered groups as printed the same way is 1d(i)'s question.

## The whole bars musicdiff replaces, by eye (2026-11-16, TODO step 1g)

(p) at 100,000, corrected gold, whole-page alignment: 54 whole-bar edits costing 806 of 8,403
(9.6%). (The TODO's "58 bars, 110, 042 and 093 holding 57%" was the older best_120k model under
the authors' alignment; for (p) 042 and 093 have none whole-page. Authors' alignment for (p): 74
bars, 1,390, the extra pages being the repeat-pairing artifact already described.) A subagent's
look at every one (`scratchpad/look_1g/results.tsv`):

| What happened | Cost | Bars | Pages |
|---|---|---|---|
| Cross-staff notes: the reading puts them on the staff they are printed on, the gold on the hand's spine | 376 | 18 | 110 (322), 051, 047, 067 |
| A clef change missed (treble right after the key signature on the lower staff; every note a 10th low) | 153 | 6 | 081 bars 13-15 |
| Read badly (083 a repeated bar under 8va written once; 065 a grace merged; 064 a bar read as a whole rest) | 143 | 8 | 083, 065, 064 |
| A barline missed | 58 | 2 | 051 (handwritten) |
| Empty staff: the reading's `rest:measure` without its `rest` head (about 22 on dev), which converts to a pitchless zero-length note | 46 | 19 | 038, 047, 057, 062, 076 |
| Gold error | 30 | 1 | 076 |
| Segmenter | 0 | 0 | |

110: arpeggio triplets beamed across the staves (bars 23-27); the reading's tokens are right
(`staff:2` on each triplet's first note), the gold keeps the group in the upper spine. Suspected
gold errors, not yet checked here: 110 bar 25 (upper `12eeee-`, `12gggg-`, `12eeee-` printed on
the lower staff outside the 8va: an octave high), 076 bars 14 and 17 (chords in the wrong spine
for where they are printed), 065 bars 39-40 (printed two-note chords encoded as single notes),
083 bar 15 (low confidence: GG# may be F#2).

## Do tuplet-number labels match the training images? (2026-11-16, TODO step 1d(i))

A subagent's look at 20 crops a source, 10 with a `tuplet:hidden` group and 10 without
(`scratchpad/look_1d/results.tsv`, every group judged, none unclear):

| Source | Groups (labelled hidden / printed) | Hidden, number drawn | Printed, no number drawn |
|---|---|---|---|
| olimpic_written | 225 (116 / 109) | 0 | **73** (in 6 of the 10 crops without hidden groups) |
| pdmx, beams, round, marks, unmarked, smashcima | 672 | 0 | 0 |
| musescore | 123 (all printed, as built) | 0 | 1 (a group with no ratio token) |
| musicorpus (all 5 crops) | 54 | 0 | 0 |
| grandstaff_written_v2 | no tuplet in 29,500 labels | | |

Checked here by eye: `olimpic_written` `6012375/p2-s3` draws its right hand's 20 triplet groups
with no number; the label says all 20 are printed. OLiMPiC's training labels call 74% of their
20,901 groups printed; if the sample holds, a large share of those draw none, which teaches that
an unnumbered triplet group has a printed number: a likely cause of the model drawing hidden
numbers about half the time. Likely origin, to confirm: OpenScore's MusicXML exports do not
record a hidden number, while the renders (from the scores' own MuseScore files) and the scans
follow the edition. Song 6801790 in dev is the same (1e). Other oddities: tuplet groups with no
ratio token (`musescore 000018/s3`, `pdmx 012769/s0`, `smashcima 000443/s0`); Smashcima's
handwritten quarter rests that look like a 3.

## Two fixes to how readings become pages (2026-11-16)

- **The meter in force, per bar.** `lmx_tuplets.written_bar` gave a system's first time signature
  and every rule took it for the whole system; the meter carried into the next system was the
  first, not the last (OLiMPiC 6259566 alternates 6/8 and 2/4). Now `bars_in_force` gives each
  measure the signature written in it or before it (else carried, else `likely_bar`), and
  `bar_at_end` carries the last on (`seq_pages`). The three rules and `bar_fill` (which picks a
  crop's height) judge each measure by its own bar. `meters_in_force` keeps a system's own first
  signature, as `seq.meter` gives it in training, and carries the last. Tests: a change inside a
  system, a carried meter, and triplets after 6/8 to 2/4 (none by the old code, six by the new).
  Correct OLiMPiC labels through every rule: unchanged elsewhere (mean 0.021, the beam rule's three
  pages). Training: only `--meter-context` runs read the meter ((m), T8, (n)), and it is unchanged.
- **Hidden whole-bar rests in canonical gaps.** `with_canonical_gaps` took a hidden whole-bar rest
  (`print-object:no rest voice:N rest:measure`) for a gap and left `rest:measure voice:N` without its
  head; (p) learned that and writes it (20 times on Polish dev), and without a head it converts to
  a note with neither pitch nor length (1g's "empty staff", 46 of (p)'s cost). Reading now writes it
  back whole (`with_hidden_bar_rests_restored`; a drawn whole-bar rest keeps its `rest`, so a
  headless one is always hidden): an exact inverse, tested on both kinds. Every reading of a
  canonical-gaps model from here on is affected, OLiMPiC dev SER included.

## OLiMPiC's tuplet labels against the scores' own MuseScore files (2026-11-17, TODO 1h item 1)

Every OLiMPiC tuplet group (train and dev) paired with its group in the OpenScore Lieder `.mscx`
(commit 38c5db51; by measure number as MuseScore 3 exports it, then by order in the measure over
both staves; a subagent's measurement, `scratchpad/tuplet_size/`: script, `groups.tsv`, `unpaired.tsv`).

| Split | Groups | Paired | Labelled printed, score hides | Labelled printed, score shows | Labelled hidden, score hides | Labelled hidden, score shows |
|---|---|---|---|---|---|---|
| train | 21,089 | 20,912 | 9,771 | 5,908 | 5,233 | 0 |
| dev (synthetic = scanned labels) | 2,219 | 2,219 | 850 | 569 | 800 | 0 |

**The cause, confirmed:** the MusicXML export (which the labels come from) records a hidden number
only when MuseScore's `numberType` is 2 (on the tuplet or as the score's style default); a tuplet
made invisible (`<visible>0</visible>`, which hides number and bracket) exports as printed, often with
`bracket="yes"` (2,304 train groups). No exception in the paired groups. So 46% of all groups
(10,622 of 23,308) and about 60% of those labelled printed are wrong, in 152 of 351 train songs with
tuplets (5911190 alone 732) and 15 of 39 dev songs (4985990, 348 of 350). Unpaired, listed: 177
train groups pair by place with another ratio (nested or odd tuplets, 7 songs); one score group
with no OLiMPiC counterpart (6766045, edited since). The repo is newer than OLiMPiC: 37 songs
moved directory, 4 are MuseScore 4 files only (one with tuplets).

This is the label fault 1d(i) sampled (73 of 109), now sized: the model was taught, on its one
real-scan source, that most unnumbered groups have a printed number.

### The relabel, and the songs it leaves out (2026-11-17, decided with the user)

Built: `train/olimpic_tuplet_display.py` (pairing as above, the score deciding every paired group:
hidden means `show-number="none"` and `bracket="no"`, as `hide_tuplet_numbers` writes them), called
by `build_olimpic_written.py`, which now takes the Lieder repository (pinned in
`scripts/fetch_training_data.sh`, `$RAW/olimpic/lieder`, commit 38c5db51, the one OLiMPiC was made
from). New sets, the old ones kept: `seq516g_data/olimpic_written_v2` (train) and
`olimpic_written_dev_v2/{synthetic,scanned}`. Training keeps `olimpic_written` by default;
`NW_EXPERIMENT_OLIMPIC` points `staff_experiment.sh` at v2 for step 3c (i), so the baseline and the
relabel run differ by this one change.

Result: train 9,658 groups relabelled, 14,758 systems kept (14,907 before); dev 850 relabelled,
none left out, all 1,422 kept. Dev's labels differ from the old ones only by the 850 added
`tuplet:hidden` tokens (checked token by token).

**Why some songs are left out, not handled.** Asked how much work it was to handle every case
(the user wanted as much hidden-tuplet data as possible, since we read hidden tuplets badly):
the renamed directories and section-break numbering every song needs anyway, and they are built
in; the rest, a parser for MuseScore 4 files (one song with tuplets, 202 groups) and checking
nested or odd tuplets whose ratios differ by eye, was 2-3 hours for about 380 groups, under 2% of
the gain (hidden-number groups in train go from 5,233 to about 15,000 with the relabel itself).
So a song with any group that does not pair is left out whole, never relabelled in part, and named
with its reason in `left_out.<split>.tsv` and the build's output. Left out of train: 9 songs, 153
systems (1%):

| Song | Why |
|---|---|
| 5016466 | MuseScore 4 file only (Der Lindenbaum) |
| 5001945, 5052823, 5639135 | ratios differ (nested or odd tuplets: 35in16 against 5in4, 16in8 against 8in8, 9in4 against 3in2) |
| 5988112, 5989459, 6199572, 6451773, 6587611 | a group of n in n (4in4, 2in2, 3in3): it changes no durations, so its notes carry no time-modification and the label's ratio reads as none |

The last five could be kept by one rule (a label group without a ratio matches a score group of
n in n); not done, as it was not part of what was decided. Worth it only if the songs are missed.

By eye (docs/TRAINING_DATA_CHECKS.md; a subagent, seed 20261117, `scratchpad/look_relabel/results.tsv`):
30 crops, 318 groups, every one as the image draws it, none unclear: 20 train crops that gained
`tuplet:hidden` (20 songs, 261 groups, 13 of them still drawn), 5 train crops whose groups all
claim a drawn number (11), 5 scanned dev crops that gained tokens (46). Crops that mix the two put
the drawn number exactly where the new label does (6573780 p7-s1: the first triplet of each bar;
dev 6259566 p2-s2: the first three of twelve). Staff positions for v2 are those of the old set,
sample for sample. Ready for step 3c (i).

## Step 2: (l) and (p) over three seeds, on two sets (2026-11-17)

Every reading on the code of 2026-11-16 (meter in force per bar, implied tuplets only where another
voice fills the bar, hidden whole-bar rests restored): Polish dev read again overnight
(`runs/overnight_2026-11-14/overnight_fixed.sh`, 26 readings), scored on the Print standard as
corrected on 2026-11-17 (gold commit of that day: 110's cross-staff triplets and an octave in bar 25,
051, 047 bar 15, 076 bars 14 and 17, 065 bars 39-40, 083 bar 15; `rescore_polish.sh
gold_2026-11-17`); OLiMPiC's scanned dev pages (spec 2, first readings, `olimpic_at.sh`,
`--either-display` until dev is relabelled). Every Polish number before 2026-11-16 is on the old
code; 1a, 1b and 1c's pages hold no change of meter, so they stand.

Two-staff mean OMR-NED, whole-page alignment (authors' in brackets for OLiMPiC):

| | seed 0 | seed 1 | seed 2 | mean |
|---|---|---|---|---|
| (l) Polish, 100k | 6.48 | 7.12 | 6.33 | 6.64 |
| (p) Polish, 100k | 6.05 | 6.94 | 6.55 | 6.51 |
| (l) OLiMPiC pages, 100k | 5.51 (6.22) | 5.16 (5.70) | 4.67 (5.36) | 5.11 |
| (p) OLiMPiC pages, 100k | 5.11 (5.65) | 5.57 (6.62) | 5.27 (5.58) | 5.32 |

(p) − (l), seeds averaged per page, 95% range by resampling (Polish by page, OLiMPiC by song):
Polish -0.13 [-0.62, +0.36] at 100k, -0.28 [-0.83, +0.30] at 80k, +0.24 [-0.33, +0.78] at 60k;
OLiMPiC +0.20 [-0.08, +0.51] at 100k, +0.02 [-0.27, +0.30] at 80k, -0.17 [-0.72, +0.28] at 60k
(seed means: (l) 6.52, 5.37, 5.11 at 60k, 80k, 100k; (p) 6.35, 5.39, 5.32). On the 150,000-step schedule (seed 0) (p) is 5.87 at 120k against
(l)'s 5.75, and 6.05 against 6.28 at 150k.

**Verdict: (p) does not stand.** The rule (TODO step 2) asked for (p) below (l) at 100k with the
range clear of zero on both sets; it is inside the noise on both, and the other way on OLiMPiC.
Step 3 builds on (l). (p)'s single-seed leads of last week (1.26, 0.99, 0.33) were seed 0's: with
seeds 1 and 2 it is behind at 60k (+0.93 [+0.36, +1.53]). The tuplet gain was already one song and
one page (1a). OLiMPiC SER (crops) favoured (p) on every seed; page OMR-NED does not.

**The noise (spec 1, `eval/seed_noise.py`).** One seed's mean scatters, on Polish (49 pages, 100k),
by 0.42 (0.61 at 80k, 0.68 at 60k), more than page-by-page variation explains (variance ratio 1.85
pooled, chance 0.12; at 60k 3.25, 0.01: some runs are better on every page early on); on OLiMPiC
(158 pages) by 0.34, about what page-by-page variation explains (ratio 1.23; 0.26 at 80k, ratio
0.71; 0.65 at 60k, ratio 3.26, chance 0.01, nearly all of it (p)'s seeds, 5.59 to 7.26). A single-seed A/B
must clear about 0.6 on Polish (two seeds' difference) and 0.5 on OLiMPiC to mean anything at
100k, more earlier; three seeds a side bring a mean's noise to 0.24 and 0.20. Polish's noise sits
in 003 (36% of (l)'s), 110, 088, 093, 056; OLiMPiC's in 6801790 (whose tuplet labels are wrong)
and 6581327. Seed 0 ran on an older commit and on Runpod: at 60k and 80k (p)'s seed 0 is 1.6
better than its seeds 1 and 2, which agree with each other.

**Spec 2's checks** (OLiMPiC scanned dev pages: 158 pages of the 46 clean songs, five left out for
systems with no as-printed label): gold against itself 0; gold through the page rules 0.021 (the
beam rule's three pages); 20 pages by eye (a subagent, 15 songs, seed 20261117), each page's piano
systems exactly, in order; page OMR-NED against crop SER over songs, Spearman 0.87 ((l)) and 0.82
((p)). The songs out of rank are page effects, not gold: 6218737 p2-s2 read from the page at 20%
SER against about 3% for the song's crops; 6010916 p97, 5% SER on every system, costs 12.7. A
reading takes 9 minutes on the local GPU, not 50: only the clean songs need layouts.

## Baselines for step 3c (i), and the cost shares on the Print standard (2026-11-17, 1h item 4)

**OLiMPiC pages against the relabelled gold.** `eval/olimpic_pages_gold.py` now builds from
`olimpic_written_dev_v2` (tuplet numbers drawn or hidden as each song's score draws them);
`runs/overnight_2026-11-14/olimpic_pages_gold_v2`, scored with no `--either-display`
(`olimpic_rescore_v2.sh`, `olimpic_steps/RUN_100000/scores_v2`). Only 12 of the 158 pages change,
6 of them 6801790's: the clean songs hold few hidden groups (the relabel's dev groups sit mostly in
songs with a copy in a training source). Whole-page, 100k: (l) 5.55, 5.22, 4.73 (mean 5.17, was
5.11); (p) 5.16, 5.61, 5.32 (5.36, was 5.32). So OLiMPiC's pages barely measure a hidden number;
the relabel run is judged on it by headline, and on hidden numbers by Polish and by OLiMPiC's crops
(`tuplet_kinds.py`'s hidden column).

**OMR-NED cost by root cause, (l), three seeds pooled** (`ned_costs.py --whole-page`,
`note_causes.py`, `ned_causes.py`, `tuplet_kinds.py`; readings on the code of step 2a, Print gold
as corrected 2026-11-17, 49 two-staff pages a seed; `runs/overnight_2026-11-14/cost_shares_print/`).
Total 26,158 over 147 page readings (8,633, 9,216, 8,309 a seed).

| Root cause | Cost | Share |
|---|---|---|
| Tuplets, the wider count (`tuplet_kinds.py`) | 5,576 | 21.3% |
| Notes at another onset ("same note, other onset", 1 voice 2,933, 2+ voices 2,065) | 4,998 | 19.1% |
| A staff's later voice (`note_causes.py`) | 3,418 | 13.1% |
| A chord's note | 2,511 | 9.6% |
| Whole bar replaced | 1,712 | 6.5% |
| Off the staff | 1,593 | 6.1% |

(The rows overlap: a tuplet note at another onset counts in both.) Tuplets: hidden numbers carry
2,966 of the 5,576 (read without a tuplet 942, left out 925, length 599); 096, 003, 056 and 087
hold most of it. Whole bars replaced fell from 856 to 761 on seed 0 (corrected to Print gold), less
than expected: page 110 still costs about 350 a seed in whole bars, bars 22-27, the cross-staff
triplets the gold now places as printed. The readings do not, so it is now the model's cost, not the
gold's. **Step 3's order holds:** tuplets lead (3c, the relabel running), then notes at another
onset (3a, positions in the bar), then a staff's later voice (3b).

## Step 3a's checks with no GPU: positions in the bar (2026-11-17)

`seq.label_form.with_positions` / `with_gaps_from_positions` (tests in `train/test_label_form.py`):
every run of backups and gaps (forwards, rests not drawn, dotted or not) becomes one `at:P`, the
position in quarters where the next event starts; read back, a backup when P is behind and the next
event names another voice, a forward when ahead. A run is left as written where it cannot be read
back for sure: the bar's time unknown (after a whole-bar rest) or before its start, a backup
carrying more than its length, a voice backing up into itself (some GrandStaff labels, e.g.
Beethoven op. 27/2 ii bars 20-24), no way to spell the move. A position that cannot be placed in a
reading is read as no gap and returned (`UnplacedPosition`: bar, voice, position, where the voice
stood) for the caller to log and count. Over every training label of the mix (259,058, (l)'s form;
`runs/overnight_2026-11-14/positions_check.py`, `positions_check3/report.txt`):

- **Round trip:** every drawn event (bar, onset, voice, staff, tokens) the same in 259,057 labels;
  the one other is a PDMX hidden whole-bar rest (011186/s2), not looked into further. No position
  in a label goes unplaced.
- **Length:** 4.2% fewer tokens (59.1M to 56.6M); labels over 1,023 tokens 8 before, 6 after.
- **Vocabulary: 389 distinct positions, above the 200 agreed (so the user decides).** `at:0` is
  1,262,000 of the 1,299,000 (backups to the bar's start). Of the 37,000 others, on a grid of
  sixteenths and twelfths of a quarter under 16 quarters, 125 positions take 97%; the 256
  positions off it (1,008 occurrences) are PDMX's rounded durations (`at:2051/768`), and would stay
  written as backups and forwards. Eighths and twelfths: 94 positions, 96.4%.
- 127,000 backup and forward tokens stay as written.

## How OMR-NED charges errors, and what we steer by (2026-11-17, decided with the user)

**What the metric does.** OMR-NED, as the Sheet Music Benchmark paper defines it and as Transcoda's
code runs it (musicdiff 5.0.2, default detail, our installed version), pools each bar's notes and
pairs a reading's note with a gold note only at the same pitch and the same onset ("MusicDiff only
directly compares notes/rests that have the same pitch and are on the same exact offset within the
measure"). A note at another onset is deleted and inserted at full size. So one early rhythm error
is charged again for every later note it shifts. Built bars, through the authors' code
(`scratchpad` tests, 2026-11-17): a missing quarter rest before six eighths costs 38; the first
eighth read as a quarter 31; an isolated wrong pitch at the end 6. With musicdiff's Voicing detail
(each voice compared as a sequence) the same cost 2, 1 and 1. One quirk the other way: a bar whose
notes match one for one except in onset compares as equal before onsets are looked at, so a voice
entering a beat early, nothing else wrong, costs 0.

**Decision: the cost of an early error's aftermath is not treated as a model problem.** Edit
distance should mean "repair this one note and everything falls into place: cost 1". Notes that are
only shifted by an earlier misread say nothing about the model beyond that first misread, which is
bad luck of where in the bar it fell. So "notes at another onset" (19% of (l)'s cost) is not a
target in itself, and step 3a's positions form, chosen to stop that spread, is set aside: its
small form would mostly be (p)'s `backup:bar` again (`at:0` is 97% of its positions) and would not
touch shifts inside a running voice anyway. The code stays in `seq.label_form` (`with_positions`)
with its checks above. (Separate from the metric: `compounding.py` found the model also makes more
first errors after its own earlier ones, 92% of plain bars right fed against 80% reading on its own;
that is model behaviour, and is not what this decision sets aside.)

**The headline stays OMR-NED** (default detail, Print standard, whole-page and authors' alignment),
to stay comparable with published numbers. Paired page differences are read knowing that where in
a bar errors fall moves it. Diagnostics count first errors: `ned_causes.py`'s pairing, and a
Voicing column.

**Voices: a note in the wrong voice is an error, even where it renders the same** (the user; the
print decides what is drawn, such as hidden tuplet numbers, not how notes are grouped into voices).
OMR-NED charges none of it: a note swapped between voices 0, two voices in one rhythm read as
chords 0 (Voicing: 2 and 6). `eval/omr_ned.py --voicing` scores with musicdiff's Voicing detail
(not OMR-NED; the print-standard options checked to work with it). (l) at 100k, 49 two-staff Polish
pages, whole-page: 4.19, 4.31, 3.98 against OMR-NED 6.48, 7.12, 6.33
(`polish_steps/RUN_100k_fixed_100000/scores_voicing`).

**Not yet decisive: what "the right voice" is.** Bars where reading and gold hold exactly the same
notes but group them otherwise (`runs/overnight_2026-11-14/voice_disagreements.py`,
`voice_disagreements.tsv`): 98 of 4,650 staff-bars over the three seeds, many in all three. Ten
looked at (`voice_audit/`): the Polish gold groups by musical line (110 bar 8 splits E-flat 2 and 3
on one stem into two voices; 026 bar 7 puts up-stemmed D2-G2 with the down-stemmed D3 of the bass
line; a notehead two voices share is written in both), the readings by stem and layout; 003 and 067
are reading errors (a voice written twice). Until the definition is settled the Voicing column
is shown, not used to decide runs.

**How much voice writing the print leaves open, by page and by source**
(`runs/overnight_2026-11-14/voice_ambiguity.py`; `voice_ambiguity_polish.tsv`/`.txt`,
`voice_ambiguity_training.tsv`, training sources sampled 3,000 labels each). Of the notes in
staff-bars with 2+ voices: an "optional split" is a note sharing onset and length with a note of
another voice (drawable as one chord: 110 bar 8's kind); "doubled", one pitch at one onset in two
voices. Polish gold: optional 12.3%, doubled 6.1% (kern records no stems, so whether the print
draws one stem or two is not known from the gold). Most open pages: 051 (4 bars), 067, 083 (45-67%),
108, 060, 087, 110, 076, 022, 062, 096 (19-29%); none on 13 pages with multi-voice bars (105, 095,
070, 066, 005, 010, 064...), and 7 have no multi-voice bars. Training: optional 16-20% in every
source (OLiMPiC 20.0, GrandStaff 17.8, MuseScore 17.8, PDMX 16.7, Smashcima 15.5), 10-13% with both
notes' stems the same way; doubled 0.9-3.1%. So every source splits chordable notes across voices
about as often as the Polish gold; what the Polish gold does more is write a shared note in both
voices (2-6 times as often). Not measured: grouping by line where rhythms differ (026 bar 7), which
needs stems against the image.

**Decision (with the user): four Polish measures reported, voices revisited later.** Each Polish
reading is scored, Print standard, both alignments, by
`runs/overnight_2026-11-14/rescore_polish.sh` into `scores_GOLD/ours.MEASURE.ALIGNMENT.json`
(report `report_GOLD_measures.txt`):

| Measure | What it is |
|---|---|
| `print` | OMR-NED as published (the headline) |
| `print_voicing` | voice by voice (`--voicing`): wrong voices charged, an early error once; not OMR-NED |
| `print_either-voices` | OMR-NED with the voice choices the print leaves open allowed (`--either-voices`) |
| `print_voicing_either-voices` | voice by voice, open choices allowed: what the print decides about voices, charged |

`--either-voices`: wherever either page splits notes of one onset and length across voices, both
pages move all their notes there into one pooled voice, a chord with each pitch once. Neither the
split (110 bar 8) nor a shared note in both voices (060) is then charged, nor which voice such a
chord continues; voices elsewhere are. Tests: `eval/test_omr_ned.py` (110's bar and 060's cost 0;
a note filed in the wrong one of two voices of different rhythms still costs 4; a dropped voice 3).
Known undercharge: two voices the print draws with opposite stems in one rhythm (the kern gold has
no stems). Short-term these are reported, not steered by; the headline and `voice_metrics.py` still
decide runs. To revisit: which convention a voice follows (print or line), the training sources'
disagreement on writing shared notes, and an unpenalised statistic of agreement on open splits.

## What (l) and (p) get wrong, on the voice-aware measure (2026-11-17)

`runs/overnight_2026-11-14/causes_voicing/` (`ned_costs.py --whole-page --voicing --either-voices`,
then `categorize.py`; `categories.txt`): the 49 two-staff Polish dev pages, Print gold of 2026-11-17,
both forms' three seeds at 100k pooled, every edit by family. Totals 13,077 (l) and 13,011 (p): the
measure in `print_voicing_either-voices`, so an early error is charged once and the voice choices
the print leaves open are not charged.

| Family | (l) | Share | (p) | (p) − (l) |
|---|---|---|---|---|
| Notes missing (grace 457, in a tuplet 368, 2+ voices 332, rests 327, off the staff 228) | 1,935 | 14.8% | 2,030 | +95 |
| Markings (slurs 1,391; clefs, ottavas, key and time signatures, barlines) | 1,780 | 13.6% | 1,807 | +27 |
| Beams | 1,228 | 9.4% | 1,184 | −44 |
| A whole voice missing | 1,035 | 7.9% | 948 | −87 |
| Notes extra (rests 310, 2+ voices 293) | 909 | 7.0% | 1,017 | +108 |
| Tuplet missing on notes read otherwise right (hidden-number bars 522 of 756), or extra | 836 | 6.4% | 796 | −40 |
| Pitch wrong | 754 | 5.8% | 764 | +10 |
| Accidentals (402 written where the gold has none) | 718 | 5.5% | 724 | +6 |
| A whole voice extra | 692 | 5.3% | 590 | −102 |
| Chord tones missing or extra | 649 | 5.0% | 672 | +23 |
| Articulations and ornaments | 642 | 4.9% | 656 | +14 |
| Tuplet drawn otherwise (number shown against hidden 305) | 363 | 2.8% | 331 | −32 |
| Grace note kind (graceedit, slash) | 344 | 2.6% | 285 | −59 |
| Note value (head or dot) | 341 | 2.6% | 328 | −13 |
| Ties | 310 | 2.4% | 317 | +7 |
| Voice timing (the gap before a note) | 306 | 2.3% | 300 | −6 |
| Whole bar replaced | 235 | 1.8% | 262 | +27 |

- Charged once, rhythm proper is small: note values 2.6%, voice timing 2.3%. Most of what OMR-NED
  calls "notes at another onset" was aftermath.
- The largest model problems are notes left out (graces, tuplet notes, notes on two-voice staves,
  rests), voices left out or invented whole (13.2% together; 077, 056, 030, 051, 096, 069 most),
  and tuplets (9.2% with the drawn ones; the missing ones mostly where the number is hidden,
  096 and 003 most: the relabel run's target).
- Not notes: slurs alone 10.6%, beams 9.4%, accidentals the gold lacks 3.1%.
- Grace notes together (missing, extra, kind, pitch) about 7%.
- (p) against (l): fewer whole voices dropped or invented (−189), more single notes missing or extra
  (+203); the totals are the same.
- Caveat: rests are compared without visibility (Style is off), so a hidden rest against a drawn
  one, or a hidden rest the reading writes as a gap, may be charged as a rest missing or extra; not
  checked.

**The same on OLiMPiC's scanned dev pages** (158 pages, gold `olimpic_pages_gold_v2`;
`runs/overnight_2026-11-14/causes_voicing_olimpic/categories.txt`; totals (l) 19,450, (p) 20,862).
Agree with Polish (share of (l)'s cost, Polish then OLiMPiC): notes missing 14.8/13.4%, markings
13.6/11.2% (slurs most of both), a whole voice missing 7.9/8.2%, notes extra 7.0/8.4%, chord tones
5.0/6.1%, tuplets drawn otherwise 2.8/3.4%, note values 2.6/3.3%, voice timing 2.3/2.3%. Disagree:
tuplets missing or extra 6.4/11.7% (the lieder hide many triplets), articulations 4.9/9.0%, beams
9.4/3.9%, accidentals 5.5/2.7%, whole bars replaced 1.8/5.6%, grace note kind 2.6/1.2%. (p) against
(l): fewer whole voices dropped on both (−87, −191), but on OLiMPiC more of nearly everything else
(notes missing +517, tuplets +226, beams +201, pitch +145, note values +130), 7% more in all.
Polish's larger beam and accidental shares may be its gold's conventions (kern beams, accidentals
the print shows that the gold omits); not checked.

**Polish's beam and accidental edits, by eye** (`runs/overnight_2026-11-14/beam_acc_audit/`, (l)
seed 0; `show.py` prints a bar's notes with displayed accidentals and beams, gold and reading). Both
are spread thin (135 bars with beam edits, 156 with accidental edits), and both mix gold and model:
- Beams. 065 bar 0: the print beams the first three chords (two beams); the gold has no beam on them,
  and the same edit recurs in bars 4, 10, 11, 18: gold. 076 bar 19: one beam runs over the whole
  32nd run; the gold beams its first half only: gold. 093 bar 4 (a manuscript page): the reading
  writes 32nds where the print has 16ths: model, and a rhythm error, since musicdiff tells a
  beamed note's value by its beams, not its head. So "note value (head or dot)" undercounts misread
  values: for beamed notes they are charged as beams.
- Accidentals. 012 bar 0 (sharps printed on F#, C# and A# in a key that has F# and C#) and 003 bar 10
  (a natural printed on B2): the gold leaves out accidentals the print shows: gold. 060 bar 24 (no
  accidentals printed on the bass chords) and 087 bar 10 (a natural read as a sharp): model.
Not yet counted; a sample of each by eye would size the gold's share.

**Sized: 50 bars by eye** (a subagent; `beam_acc_audit/sample/verdicts.tsv`, 25 bars with beam
edits and 25 with accidental edits drawn at random, seed 20261117, from (l) seed 0; two verdicts
checked by eye here, 069 bar 23 and 105 bar 13, both right). Gold wrong (reading right) 13 of 25 in
each family; model wrong 8 of 25 in each; both wrong 2 and 3; no real difference 2 and 1.
- Beams, gold: mostly beams across the staves left out (062 bars 1, 4, 5, 11, 12; 110 bars 23, 26):
  kern holds no beam across spines, and the move_up/move_down corrections drop such beams on
  purpose. Also groups the print breaks run together under one primary beam (062/5, 069/23,
  064/5), and runs left unbeamed (065/4, 076/19). Beams, model: mostly a different note value
  (017/24, 017/25, 065/7, 110/7, 081/13, 042/5), one real grouping error (093/4), one group dropped.
- Accidentals, gold: 9 of 13 are courtesy accidentals the print shows and the gold leaves hidden
  (062/11, 110/20, 25, 26, 103/3, 105/13, 039/22, 049/5, 037/17); others on the wrong note or chord
  (022/8, 030/20), one printed natural missing (066/4), one sign on a grace note with none (103/7).
  Accidentals, model: mostly naturals read as sharps (022 three times, 042/3, 055/18, 093/4).
- So about half of Polish's beam and accidental cost (1,946 of (l)'s 13,077 over three seeds) is
  the gold's: about 7% of the voice-aware total. This is why Polish carries twice OLiMPiC's share.
- Tooling: `polish_bar.py` cut the wrong bar for 6 of the 50 (062 bars 11, 12; 081/7; 039/22;
  055/18; 022/22); the subagent found them on the full page. The voice audit used the same tool.

## Polish dev gold reviewed whole, for beams and accidentals (2026-11-17)

The 50-bar sample (above) put about half of Polish's beam and accidental cost on the gold. Every
earlier correction started from a bar where a reading disagreed, so gold errors a reading shares
were never looked at. This pass reviewed every bar of the 56 dev pages against the print, for those
two families only (eight subagents, about 155 bars each; brief, tools, every finding and proposal in
`runs/overnight_2026-11-14/gold_review_2026-11-17/`; three fixes checked by eye here: 064 bar 5,
083 bar 5, 095 bar 9, all right).

Tooling:
- `eval/gold_listing.py`: a page bar by bar, with the kern lines as `polish_overrides.jsonl` numbers
  them, then what the scorer reads (accidentals drawn or hidden, beams per level).
- `gold_overrides.py`:
  - New `beams` op: sets one field's beam marks.
  - `show_accidental` on a note written without an accidental now writes kern's `n`. `X` alone is
    ignored by the scorer's parser, which before this silently did nothing. No existing override
    hit that case: the print gold is byte-identical.
  - No op can hide an accidental. The parser ignores kern's `y` and draws whatever the key and bar
    call for. music21 also reads `k` and `K` both as a right-pointing hook. Both are recorded in
    findings, not fixed.
- `polish_bar.py` now cuts the whole system rather than finding barlines from dark columns, which
  failed on faded or skewed scans. It warns when the reading's bar count differs from the gold's.

Corrections added: 185 for beams and accidentals, plus 12 from a pass over the other errors found:
- **Accidentals:** 94 `show_accidental`, mostly courtesy accidentals printed and left hidden.
- **Beams:** 90 `beams`. Groups run together (25 bar-staffs) and runs left unbeamed (9).
- **054:** one `end_after`. Gold's last bar opens the next page.
- **Wrong pitches, fixed with `replace`:** 038/10, 065/1, 065/25, 083/10, 088/5, 108/11 and 076/2,
  all on the corrected standard.
- **Rhythm:** 095/9, as in bar 5.
- **Grace notes:** 070/16 added; 071/6 as a grace, not a 16th (print standard).

Left alone: 098/14, where the claimed dotted rhythm isn't on the print, and pitch claims too
blurred to read (066/15, 069/24, 093/1, 108/5, 110/19).

Not fixable in kern: 38 beam groups that join notes on both staves, on 11 pages (062: 11, 110: 7,
067: 6). See below.

Two-staff mean, whole-page alignment, (l) and (p) over three seeds at 100k (`compare_golds.py`).
The gold tags are 2026-11-17 (before), b (beams and accidentals) and c (plus the pitch fixes):

| gold | model | OMR-NED | voice by voice | either voices | voice by voice, either voices |
|---|---|---|---|---|---|
| before | (l) | 6.64 | 4.16 | 6.46 | 3.94 |
| before | (p) | 6.51 | 4.11 | 6.37 | 3.94 |
| c | (l) | 6.50 | 3.99 | 6.32 | 3.77 |
| c | (p) | 6.37 | 3.94 | 6.22 | 3.77 |

Every measure falls by 0.14 to 0.17 for both models, and (l) against (p) does not move. On the
voice-aware measure that is 4% of the total, short of the 7% the sample suggested.

Recall: the whole-page pass caught only about 7 of the sample's 13 accidental gold errors. It missed
110 bars 20, 25 and 26 (courtesy flats on bass chords under an 8va), 030/20 and 066/4. So a second
pass looks only at staff-bars where a seed of (l) disagrees with the gold on beams or accidentals and
the first pass recorded nothing: 194 staff-bars (`runs/overnight_2026-11-14/second_pass/`).

**Beams across staves need more than kern.** music21 keeps such a beam as per-note beam types on
each staff (lower: start, continue; upper: continue, stop), so a gold would need exactly those. Kern
can't write them: a lone J without its L makes the parser drop the bar's beams. A MusicXML stage
(kern, then music21, then MusicXML with the beams set) fails on its first test. Writing the
corrected gold to MusicXML and scoring it against the kern costs 0.07 on average, nonzero on 19
of 56 pages. music21's writer adds key, time and clef signs (51 of 96 cost units) and changes some
slurs, beams and arpeggios. So the stage would shift scores on pages with no cross-staff beam. The
other way is a scorer flag that patches beams into the parsed gold. Set aside for the user to
decide (TODO).

**Second pass, and the gold as it now stands (2026-11-17d).** Four subagents checked the 194
staff-bars (`second_pass/bars.tsv`, `gold_review_2026-11-17/pass2/`). The gold was right in 179;
the reading there was wrong.

Fixed:
- 12 courtesy accidentals.
- 3 beam runs (two grace pairs, among them 081/7; one unbeamed).
- 3 pitches: 066/13, where the sharp under the turn is the turn's own, so the note is B-flat by
  the key; 083/21; 103/7.
- Here, by eye: 110 bars 25-26, the 8va bass chords' G-flats and A-flat, which pass one had logged
  only for their cross-staff beams.

Left as recorded:
- 030/20: which note the sharp belongs to.
- 022/8, second chord.
- Beam levels and hook directions music21 sets from note lengths: 030/19, 087/13, 065/7, 065/12,
  065/13. A `beams` op cannot remove a hook a 16th's length implies.
- 096/14: a beam across the barline.

polish_overrides.jsonl now holds 3,459 lines. Two-staff whole-page means on 2026-11-17d:

| Run | OMR-NED | Voice by voice | Either voices | Voice by voice, either voices |
|---|---|---|---|---|
| (l), seeds 6.32 / 6.97 / 6.17 | 6.49 | 3.97 | 6.31 | 3.75 |
| (p), seeds 5.88 / 6.77 / 6.40 | 6.35 | 3.92 | 6.21 | 3.76 |

## Step 3c (i): OLiMPiC's tuplets relabelled from the scores (2026-11-17)

`l_system_relabel_100k`: (l), seed 0, 100k on Vast, with OLiMPiC train labelled v2, so tuplet
numbers are drawn or hidden as each song's score draws them. Judged against (l)'s three seeds. The
seeds were read again on `olimpic_written_dev_v2` (`tuplet_baseline_v2.sh`, `runs/l_system*_100k/dev_v2/`),
so both sides use the same labels.

**Headline, inside the seeds' noise.**

| Measure | Relabel | (l) mean | (l) seeds |
|---|---|---|---|
| Polish, gold d, OMR-NED | 6.71 | 6.49 | 6.17-6.97 |
| Polish, gold d, voice by voice | 3.95 | 3.97 | 3.79-4.12 |
| OLiMPiC pages against v2 gold, whole-page | 5.34 | 5.17 | 4.73-5.55 |

**Tuplets, scanned OLiMPiC dev crops** (`tuplet_bars.py`):

| Bars, read with the right rhythm | Relabel | (l) seeds |
|---|---|---|
| A number hidden | 44.5% | 53.0, 51.1, 52.0 |
| Numbers shown | 43.8% | 45.9, 43.8, 45.0 |
| No tuplets | 77.7% | 79.9, 78.1, 78.7 |
| Tuplet-ratio tokens read | 59.6% | 65.3, 65.9, 65.7 |

On the synthetic crops, hidden-number bars are 53.4% against 57.3, 53.9 and 48.2. The run marks
hidden numbers far better: `tuplet:hidden` is written for 1,176 of 1,650 hidden groups, against
503 for seed 0. But it writes fewer tuplets at all: 8,104 ratio tokens against 8,828, out of
11,710.

On Polish (`tuplets_polish_d/`, `tuplet_kinds.py`), tuplet cost is 2,215, against 2,077, 1,997 and
1,526. The hidden-number share is 1,243, against 1,451, 993 and 929. The "drawn" cost for hidden
numbers falls to 0, against 36, 107 and 33. Printed groups read without a tuplet rise to 365,
against 184, 213 and 162.

**Verdict: the relabel does not stand.** It teaches the display and loses the tuplets: on the
real-scan set it reads 7 to 9 points fewer hidden-number bars right, outside the seeds' 2-point
spread. One seed only, so the drop could be smaller, but it is not a gain. v2 stays out of the
default.

A guess at why, not tested: v1's labels called many unnumbered groups printed, which told the
model a tuplet is there whatever the image shows. With v2 an unnumbered group looks like plain
notes plus a hidden marker, and the model writes no tuplet more often. So 3c (ii), hiding numbers
in the synthetic sets as engravers do, risks the same, and should be measured on this
tuplets-written rate, not on display.

## Print fixes: what the print draws and kern cannot say (2026-11-17, decided with the user)

Kern cannot hold beams across the staves, and music21's kern reader ignores `y`, so the gold cannot
leave off a sign the print leaves off. A MusicXML stage would change scores elsewhere (above), so
the user chose a scorer flag, `omr_ned.py --gold-print-fixes FILE`. It sets corrections on the
parsed gold before comparing. The corrections are in `eval/polish_print_fixes.jsonl`, each naming
its notes by bar, staff, onset, pitch and, where needed, length.

There are two kinds:
- `beams`: each note's beam types per level.
- `hide_accidental`: the sign set to not drawn.

A note the file names that is not found, or found twice, fails the page. `ned_costs.py` and
`gold_listing.py` apply the same function. In `rescore_polish.sh`, each gold tag keeps the copy of
the file it was built with, so scores on older tags (17d and before) do not move.

Tested (`test_omr_ned.py`):
- A reading with a beam across the staves costs 0 against beamless gold with its fix applied.
- A reading that leaves off a sign the gold would draw costs 0 once the sign is hidden. musicdiff
  charges a sign only where its display is "drawn", and music21 reads a MusicXML note with no
  `<accidental>` as not drawn.

What the file holds:
- 71 beam groups on 12 pages (062: 26, 067: 14, 110: 15, and others), transcribed by two subagents
  from the print (`gold_review_2026-11-17/print_fixes_work/`).
- 12 hidden signs that the reviewers had already checked by eye.
- 12 kern staff moves that put the beamed notes on their printed staff (051, 060, 076, 081, 083,
  093, 110).

Not yet expressible:
- 030 bars 29 and 37, and 056 bar 17: `moved_down` cannot move notes out of an upper staff already
  split in two voices.
- 076 bar 18: one notehead with two stems.

Two-staff whole-page means, gold 2026-11-17e (17d plus the print fixes and moves):

| | OMR-NED | voice by voice | either voices | both |
|---|---|---|---|---|
| (l), seeds 6.02 / 6.70 / 5.91 | 6.21 | 3.70 | 6.04 | 3.51 |
| (p), seeds 5.64 / 6.50 / 6.15 | 6.10 | 3.72 | 5.96 | 3.57 |
| relabel run (3c i) | 6.49 | 3.74 | 6.36 | 3.66 |

Every measure falls by about 0.27, more than my estimate of under 2%. The models already read
these beams: (l) seed 0's 062 goes from 6.66 to 2.81. Every changed page falls except (p)'s 093
(+0.37). Neither (l) against (p) nor the relabel verdict moves. From here, runs are judged on 17e.

**`move_down` out of a two-voice upper staff (2026-11-17, with the user).** `gold_overrides.moved_down`
assumed the upper staff was one column, the last. It split the column left of that and took notes
from the last. With the upper staff split in two voices, the new voice opened inside the upper
staff and nothing moved. It now:
- finds each column's staff from the header through every split and merge (`staves_of_columns`);
- opens the new voice after the lower staff's last column;
- takes the notes from a column the override names (`"column"`), the last by default.

Interpretation lines in the range now leave an upper-staff clef on the upper staff. Before, the
new column took it; no existing override hit that, and the print gold is byte-identical. It fails
loudly on a voice split inside the range, and on a note held across the split, which makes the
scorer's parser read no parts at all (a merge across a held note it reads: 051).

Tests (`test_gold_overrides.py`) cover:
- staff tracking through splits and merges;
- a named and a default source column;
- a lower staff already in two voices;
- clef and barline lines in the range;
- both failures;
- an end-to-end parse with the moved notes on the lower staff.

With it, 030 bars 29 and 37 get their staff move and their six-note beam across the staves:
(l) seed 0's page 030 goes 7.91 to 6.75. 056 bar 17 is left: its gold files bass notes in an
upper-staff voice and treble notes in a lower one, and doubles notes across voices, so it wants a
fresh transcription, not moves. Gold for later runs: tag `gold_2026-11-17f` (17e plus 030).

## Bars read right (spec 3): it fails its check on Polish and is dropped (2026-11-18)

`eval/bars_right.py`, on (l) and (p)'s three seeds at 60k, 80k and 100k and on `l_system_150k`,
against Print gold 2026-11-17e with its print fixes (`runs/overnight_2026-11-14/bars_right2/`:
`table.txt`, `results.json`, `signal_noise.txt`). A gold staff-bar is right when the whole-page
alignment charges it nothing. An edit naming only the reading's bar charges the gold bar it is
aligned to; the alignment is walked from the whole-bar edits and checked against every edit that
names both sides (0 disagreements). OMR-NED comes from the same cost files, so both measures rest
on one scoring.

What had to be fixed first:
- **musicdiff leaves out bars with nothing it compares** (a staff of hidden rests: 051's upper
  staff has two). Its bar indices and music21's then drift apart, and the first walk disagreed 26
  times. `ned_costs.py` now records musicdiff's own bar index ("bar") on each edit and each page's
  compared gold bars ("gold_bars"). Its totals do not move.
- **Edits that name no bar** (the spec's 7.4%) are now all placed: `ned_costs.py` already placed
  extras at their element's bar.

**The check: signal against noise.** Signal is each seed's change from 60k to 100k, a real
difference, averaged over six runs. Noise is the spread of a form's three seeds at 100k, pooled.

| Measure | Signal | Noise | Ratio |
|---|---|---|---|
| Bars right | +1.83 points | 1.65 (per form 2.29, 0.45) | 1.11 |
| OMR-NED | −1.19 | 0.41 (per form 0.40, 0.42) | **2.89** |

The seed spread rests on two degrees of freedom a form, but both measures share it, so the
comparison holds. Bars right follows training: (l) seed 0 goes 60.1 → 61.5 → 61.8%, and
`l_system_150k` reaches 63.8-64.4%. Its noise, though, is about four times its share of the
signal: (l) seed 1 reads 58.4% against 61.8 and 62.7. Most bars hold a cost somewhere, and about
40% are charged, so one misread note flips a whole bar.

**Verdict, as the spec required: not used to decide A/Bs on Polish.** OMR-NED stays the decider.
The per-class table still shows where bars go wrong (100k means: hidden tuplet bars 24-41% right,
printed 11-21%, two voices 37-47%, plain 68-73%), so `bars_right.py` stays as a diagnostic.

Not done: OLiMPiC's half. It needs the seeds' readings at 60k on OLiMPiC dev, about 2.5 GPU hours.

## Step 3b's first run trained without its change (2026-11-18)

`l_system_two_voice_100k` finished with 318,975 training samples, exactly (l)'s. `--two-voice-repeat 4`
never reached the mix: with staff positions (every system run), `train_seq.py` rebuilt the items
with `dataset_items(spec)` and no repeat. The unit test covered `dataset_items` alone, not the path
the runs take. Now one function, `training_items`, builds the mix for every path. Its tests
(`train/test_two_voice_repeat.py`) cover the plain path, the staff-position path and a set weight
on top; the training suite passes (251 tests). The runs that set weights in the `--data` specs
(unmarked, Smashcima and MusiCorpus left out) were not affected: the old path read the spec's
weight.

Rerun as `l_system_two_voice_100k_r2`. The first run is kept as what it is: (l), seed 0, the same
code and data on another Vast host, one more look at run-to-run noise at a fixed seed.

**The repeat of (l) seed 0, scored (2026-11-18).** `l_system_two_voice_100k` is (l) seed 0 again,
on another Vast host (above). Whole-page, two staves, on the 17d gold:

| | Polish OMR-NED | OLiMPiC pages, v2 gold |
|---|---|---|
| Original seed 0 | 6.32 | 5.55 |
| Repeat | 6.34 | 5.34 |

At a fixed seed Polish barely moves. The run-to-run spread between seeds (0.5-0.6) is the seed's:
its initial weights, batches and augmentation. OLiMPiC pages move by 0.2 even here, so they are the
noisier set.

## Correction: step 3c (i)'s verdict was noise, not the relabel (2026-11-18)

The repeat of (l) seed 0 (`l_system_two_voice_100k`, the same code, data and seed as the original,
on another host, without the relabel) was read on `olimpic_written_dev_v2` as the seeds were
(`runs/l_system_two_voice_100k/dev_v2/`). Scanned crops:

| Run | Hidden-number bars right | Shown-number bars | Tuplet ratios read | `tuplet:hidden` written |
|---|---|---|---|---|
| (l) seeds 0 / 1 / 2 (trained 11-15/16) | 53.0 / 51.1 / 52.0% | 45.9 / 43.8 / 45.0% | 65.3 / 65.9 / 65.7% | 503 (seed 0) |
| (l) seed 0 repeated (trained 11-18) | **43.9%** | 44.7% | **59.4%** | 464 |
| Relabel (3c i) | 44.5% | 43.8% | 59.6% | **1,176** |

The repeat loses what I blamed on the relabel. The mix is identical to the seeds' (sample counts
match line by line), but the losses differ from the first logged step: training is not
reproducible across hosts at a fixed seed. The three seeds' tight spread (51-53%) understated
this measure's run-to-run noise; at least 9 points separate two runs of one configuration. On
Polish the repeat landed close to its original (6.34 against 6.32), which was luck.

**3c (i), revised: undecided on rhythm, and better on display.** Against the repeat, the
relabel reads tuplets alike: 44.5% against 43.9% hidden-number bars, 59.6% against 59.4% ratios.
It writes `tuplet:hidden` for 1,176 of 1,650 hidden groups, against 464. Its Polish "drawn" cost
for hidden numbers is 0. The earlier verdict ("does not stand") is withdrawn. Hidden-tuplet rhythm
on OLiMPiC crops needs several runs a side before any single-run claim.

The guess about why v2 makes the model write fewer tuplets is withdrawn with it.

**Also: 3d, `unmarked` left out** (`l_system_no_unmarked_100k`, 311,001 samples, no unmarked):

| Measure | 3d | (l) seeds | Repeat |
|---|---|---|---|
| Polish, 17f, OMR-NED | 6.16 | 6.00 / 6.68 / 5.89 (mean 6.19) | 6.00 |
| Polish, voice by voice | 3.59 | 3.68 mean | 3.49 |
| OLiMPiC pages (v2 gold) | 5.19 | 5.17 mean | 5.34 |
| Polish tuplet cost (17d) | 2,349 | 2,077 / 1,997 / 1,526 | - |

No headline effect. Polish's tuplet cost is above every seed, mostly hidden tuplets read without
one (685, against 504 / 168 / 272), which fits what `unmarked` teaches. Given the noise above,
this is not a verdict. Its v2 crop reading is queued.
3d on `olimpic_written_dev_v2` (scanned crops; `runs/l_system_no_unmarked_100k/dev_v2/`): hidden-number
bars 51.8%, shown 42.2%, ratios read 63.0%. Inside the seeds' range and above the repeat. Leaving
`unmarked` out shows no measurable effect on any measure here. Its Polish tuplet cost is the only
sign, and it sits inside the noise this section measured. **Verdict: no effect seen.**
`unmarked` costs 2.5% of the mix and stays until a cheaper test can see it, or the user drops it.

## Leave-outs of Smashcima and MusiCorpus, and the tuplet drop since 11-17 (2026-11-18)

`l_system_no_smashcima_100k` (289,217 samples, no Smashcima) and `l_system_no_musicorpus_100k`
(317,085, no MusiCorpus): (l), seed 0, 100k, Vast. Polish whole-page, two staves, gold 2026-11-17f:

| Run | OMR-NED | Voice by voice | Either voices | Both | OLiMPiC pages | Manuscripts 051 / 093 (17d) |
|---|---|---|---|---|---|---|
| (l) seeds 0/1/2 | 6.00 / 6.68 / 5.89 | 3.71 / 3.83 / 3.49 | | | 5.55 / 5.22 / 4.73 | 13.7, 13.5 / 18.8, 19.4 / 13.2, 15.3 |
| Smashcima left out | 6.17 | 3.85 | 5.99 | 3.66 | 5.11 | 20.5, 18.3 |
| MusiCorpus left out | 6.00 | 3.61 | 5.84 | 3.42 | 4.74 | 19.3, 15.3 |

**Neither moves the headline.** Without Smashcima, the two handwritten pages read worse than
two of the three seeds. Seed 1 is as bad, so this is a hint at most. Under the noise below it is
no verdict.

**Hidden-number tuplet bars right, scanned OLiMPiC crops, v2 labels, every (l)-form run at 100k:**

| Run | Trained | Hidden-number bars | Ratios read |
|---|---|---|---|
| (l) seeds 0 / 1 / 2 | 11-15, 11-16 | 53.0 / 51.1 / 52.0% | 65.3 / 65.9 / 65.7% |
| relabel | 11-17 | 44.5% | 59.6% |
| seed 0 repeated | 11-18 | 43.9% | 59.4% |
| Smashcima left out | 11-18 | 43.6% | 58.1% |
| MusiCorpus left out | 11-18 | 38.2% | 58.2% |
| `unmarked` left out | 11-18 | 51.8% | 63.0% |

Four of the five runs trained since 11-17 sit 7-14 points below all three seeds. That looks less
like chance than the correction above assumed. Nothing in the training path differs for (l)
(`git diff 4513248`: label_form's changes touch only canonical gaps and the unwired positions;
`lmx_tuplets` is not on (l)'s training path). The training data on disk is unchanged since 11-13.
The pods pin their packages and take torch from the image, and seed 2 ran on the same offer as
the seed-0 repeat. Either hidden-tuplet rhythm on these crops swings this much by chance (440
bars, most from a few songs), or the pod environment changed between 11-16 and 11-17.

**Test, launched 2026-11-18:** `l_system_seed1_100k_repeat`, seed 1 run again exactly. Near 51%,
the low runs were chance. Near 44%, something changed, and every run since 11-17 is compared
against a fresh baseline, not the old seeds. Until then, no tuplet verdict on 3c (i), 3d or the
leave-outs.

## Spec 4 on OLiMPiC: two voices and chords, per song (2026-11-18)

`runs/overnight_2026-11-14/cause_bars.py` scores label bars read right, by class, per song, mean
over songs, on the 46 clean scanned songs. A bar is right by compare_bars.py's test. Songs with
fewer than 5 bars of a class are left out; a class needs 20 songs. Readings are on
`olimpic_written_dev_v2`.

**The check (spec 4): signal against noise**, as spec 3 measured it. Signal is each seed's change
from 60k to 100k; noise is the three seeds' spread at 100k.

| Class (songs) | 60k, three seeds | 100k | Signal | Noise | Ratio |
|---|---|---|---|---|---|
| Two voices on a staff (38) | 59.0 / 55.4 / 55.6% | 62.4 / 59.9 / 60.1% | +4.1 | 1.4 | **2.97** |
| Chord of 3+ (39) | 77.5 / 76.5 / 74.0% | 79.6 / 78.6 / 78.3% | +2.9 | 0.7 | **4.16** |
| None of these (28) | | 88.6 / 86.5 / 87.7% | +0.2 | 1.1 | 0.21 |
| Tuplet, shown / hidden | | | | | too few (5 songs each) |

Both cause classes are at least as reliable as Polish OMR-NED (2.89) and aim at one cause. They
are used for changes aimed at voices or chords. Plain bars barely move with training, so they
cannot judge anything. Tuplets need spec 5.

The step-3 runs on these classes, all read on v2 at 100k:

| Run | Two voices | Chords |
|---|---|---|
| seeds | 62.4 / 59.9 / 60.1% | 79.6 / 78.6 / 78.3% |
| seed 0 repeated | 61.7% | 78.0% |
| relabel | 61.6% | 79.8% |
| no `unmarked` | 63.4% | 80.3% |
| no Smashcima | 61.8% | 80.1% |
| no MusiCorpus | 62.3% | 78.7% |

No run stands out. 3b's 90k reading on these classes is still to do.

**Step 3b at 90k, by class** (`l_system_two_voice_100k_r3`, read on v2 at 90k; its pod stopped at 95k).
Two voices 63.6%, chords 80.7%. On two voices that is +2.8 over the seeds' mean (62.4 / 59.9 /
60.1), about two seed standard deviations, and the highest of nine runs. But `unmarked` left out,
which changes nothing about voices, reads 63.4%, and the per-page two-voice rows earlier showed no
gap. **A hint, not a verdict:** two more seeds of 3b would decide it.

## Spec 5's first 50 gold pages through the scorer (2026-11-18)

The 50 pages with checked gold (pairs 00–23 and the two pilots; the two Op. 30 drafts from pairs 25
and 26 left out), in `runs/spec5/score_check_2026-11-18/`. No print fixes yet; `--either-ottava`.

- **Gold against itself: 0.00 on every page.** All parse as the scorer reads kern.
- **The "meter change one bar late" flags were the checker's, not the scorer's.** music21's own
  kern reader drops every clef, key and meter change after an unnumbered barline (`=`; `=9` keeps
  them). converter21, which OMR-NED uses, keeps them all in the right bar. `runs/spec5/tools/check_gold.py`
  now checks bar lengths with the scorer's parse (`bar_lengths.py`, musicdiff venv).
- **The best model (`l_system_150k` at 120k): 9.13 authors' alignment, 8.16 whole page**; Polish dev
  print is 6.73. Median page about 3. Missed and extra notes are 74% of the cost, beams 6%, tuplets 7%.
- **The four worst pages are model errors; gold held up on every bar checked against the print:**
  Czerny 038 (67; cadenza runs of 11–23, and bars running over system breaks without a barline,
  where the model ends a bar), Czerny 046 (55; three voices on one staff in sextuplet 16ths),
  Op. 53 p. 017 (39; hands alternating 16ths under cross-staff beams, read as a chord on every 16th),
  Op. 53 p. 007 (31; hidden-number triplets read as plain eighths, shifting every onset).
  Op. 53 p. 017's 346 beam edits are mostly the cross-staff beams the print-fixes step will set.

## The seed-1 repeat: the drop since 11-17 was chance (2026-11-18)

`l_system_seed1_100k_repeat2` (seed 1 run again exactly, on Vast; stopped near 90k by the credit)
against the original seed 1, both at 90k on `olimpic_written_dev_v2`'s scanned crops
(`dev_v2_90k/tuplet_bars.txt`):

| Run at 90k | Hidden-number bars right | Shown-number bars | Tuplet ratios read |
|---|---|---|---|
| seed 1 (trained 11-15/16) | 52.0% | 44.4% | 65.9% |
| seed 1 repeated (11-18) | **56.4%** | 41.2% | 67.8% |

Near 51% or above, so the low runs since 11-17 (43.9%, 44.5%) were chance, not a changed
environment: (l)'s three seeds stay the baseline. But one configuration has now read 43.9% to
56.4% on hidden-number bars: **this measure moves about 12 points between identical runs**, so
no single run decides a tuplet question; two or three seeds a side at least. The repeat and 3b's
seed 0 are finished locally from their last checkpoints (torch 2.11 for their last 15k and 5k
steps, the pods' 2.8 before), and 3b's seeds 1 and 2 run on Vast.

**Both finished at 100k, read on `olimpic_written_dev_v2`'s scanned crops (`dev_v2/tuplet_bars.txt`):**

| Run at 100k | Tuplet ratios read | Shown-number bars | Hidden-number bars | No-tuplet bars |
|---|---|---|---|---|
| (l) seed 0 | 65.3% | 45.9% | 53.0% | 79.9% |
| (l) seed 1 | 65.9% | 43.8% | 51.1% | 78.1% |
| (l) seed 2 | 65.7% | 45.0% | 52.0% | 78.7% |
| (l) seed 1 repeated | 68.1% | 41.2% | 57.0% | 78.1% |
| 3b seed 0 (`l_system_two_voice_100k_r3`) | **71.0%** | 45.0% | **62.7%** | 79.4% |

The repeat again lands above its original on hidden-number bars (+5.9) and below on shown ones:
the same noise as at 90k. 3b's seed 0 is ahead on hidden-number bars by about 10 points over
(l)'s mean, within reach of the 12-point spread seen between identical runs; seeds 1 and 2 decide.

## The user's spot check of the Polish gold corrections (2026-11-19)

Twenty of the 2026-11-17 review's corrections, checked by the user against the print
(`runs/overnight_2026-11-14/gold_spot_check_2026-11-18/`). **19 right, 1 wrong.** The wrong one
was mine, not the transcriber's: page 071's left-hand D4 (Print, the measure after the first
line's end) is a real 16th ending a slur from the line before, as the original gold had it; my
override had made it a grace note. Its three overrides are removed. Cases 1, 4, 5 and 8 were first
marked unsure or wrong over my descriptions (a missing 32nd chord, which gold had right; bar
numbers), and are right on the gold.

The case notes' bar numbers were one behind the print for 11 of the 20: the override reasons in
`eval/polish_overrides.jsonl` count bars from 0 in some places and from 1 in others. The overrides
themselves are tied to kern lines, so gold is unaffected; the page now gives places as measures
counted in each crop.

## Step 3b on three seeds: no tuplet effect; seed 0's lead was noise (2026-11-19)

`--two-voice-repeat 4`, seeds 1 and 2 (Vast) beside seed 0, at 100k on `olimpic_written_dev_v2`'s
scanned crops:

| Run at 100k | Tuplet ratios read | Shown-number bars | Hidden-number bars | No-tuplet bars |
|---|---|---|---|---|
| (l) seeds 0 / 1 / 2 | 65.3 / 65.9 / 65.7% | 45.9 / 43.8 / 45.0% | 53.0 / 51.1 / 52.0% | 79.9 / 78.1 / 78.7% |
| 3b seeds 0 / 1 / 2 | 71.0 / 60.4 / 61.7% | 45.0 / 45.3 / 43.4% | 62.7 / 47.5 / 46.8% | 79.4 / 79.6 / 79.7% |
| mean, (l) against 3b | 65.6 / 64.4% | 44.9 / 44.6% | 52.0 / 52.3% | 78.9 / 79.6% |

Seed 0's +10 on hidden-number bars is gone in seeds 1 and 2 (both below every (l) seed): no tuplet
effect. Its spread (47 to 63) is the widest yet for one recipe, against (l)'s 51 to 53: the
measure, not the change, is what step "where the run-to-run noise comes from" (TODO) looks at
first. Voices and Polish whole-page for 3b's verdict: the night queue (2026-11-19).

## SMB: access granted, and nine pages in ten are trained on (2026-11-19)

PRAIG/SMB (revision `1b75cc8`, `data/raw/smb`; parquet md5 `efe7b4d2…`): 685 pages, all test,
469 of them pianoform. Melody check of its gold against every training score (`runs/smb/overlap.py`:
the render list's PDMX and ASAP, and GrandStaff with each crop's fragments pooled by piece;
controls: a page against its own GrandStaff movement 0.82, against another 0.00):

| Texture | Pages | At or over 0.10 (8 intervals) |
|---|---|---|
| Pianoform | 468 (1 unparsed) | **409** (GrandStaff 304, PDMX 82, ASAP 23) |
| Monophonic | 115 | 58 |
| Quartet | 78 (1 unparsed) | 7 |
| Piano and voice | 12 | 4 |
| Other | 10 | 1 |

Of the 409 pianoform copies, 225 share 0.90 or more. 59 pianoform pages are clean (median share
0.021). By name alone, 382 of the 570 two-level pages are GrandStaff training pieces. With 16
intervals GrandStaff shares are understated (its crops are 4-5 bars), so 8 is the figure.

**Pooling caught a bug worth checking elsewhere:** crops number their bars from 0, so pooling a
piece's crops' events before `melody_grams` stacks them on each other and shares nothing (the
control read 0.00 until fragments were pooled per crop). The Polish check of 2026-11-05 also
pooled GrandStaff "crops by piece"; its script was not kept, so Polish and OLiMPiC test are to be
checked again with `overlap.py`.

**Decided (user): only the unseen pieces are scored, the rest tossed.** `eval/smb_benchmark.py`
holds a piece if any page reaches 0.10 or it is a GrandStaff training piece by name; 24 of the 59
pages under 0.10 were other pages of held pieces, and four pieces (Chopin Mazurka 67/1, Hummel
Preludes 67/14 and 67/20, Joplin's Gladiolus) are GrandStaff training pieces that melody missed,
their crops covering other bars. **`eval/smb_pages.txt`: 30 pages of 12 pieces** (Haydn 4, Mozart 4,
Grieg 2, Chopin's Etude 10/9, Liszt). One PDMX score unparsed. Small: an SMB figure carries a wide range.

## Where the run-to-run noise comes from; 3b and 3d on Polish (2026-11-19)

`runs/overnight_2026-11-14/noise_split.py`: (l)'s five runs at 100k (three seeds, two repeats) and
3b's three seeds, the test units (songs, pages) bootstrapped to split the variance between two
runs of one recipe into the test set's part and training's.

| Measure | (l) runs | 3b seeds | sd between two runs | test set's part | smallest effect, 3 seeds a side |
|---|---|---|---|---|---|
| Hidden-number tuplet bars, OLiMPiC dev v2 (21 songs) | 52.95 / 51.14 / 52.05 / 43.86 / 57.05 | 62.73 / 47.50 / 46.82 | 9.19 | 59% | 10.6 (7.9 on a set 4x larger) |
| Polish OMR-NED, print gold 2026-11-19, whole-page, two staves (49 pages) | 5.99 / 6.67 / 5.88 / 5.99 / 6.47 | 5.81 / 6.18 / 5.93 | 0.43 | 87% | 0.50 (0.29 at 4x) |

Most of the noise on both is which pages and songs the test set holds, not training: more seeds
help less than more test units. Hidden-number bars are too few to rank recipes at all.

3b: Polish 5.97 against (l)'s 6.20, under the 0.50 it would need. No effect on tuplets (above) or
Polish: not adopted. 3d (GrandStaff on the release's labels, one seed): Polish 5.84 at 100k (6.50
at 60k, 6.12 at 80k), under the 0.86 one seed needs; its OLiMPiC dev v2 reading is still to do.
The seed-0 repeat read 5.99, the same as seed 0.

## The augmentation's lighting field blows up on wide crops (2026-11-19)

Draws of `train/seq/data.augment`, step by step, on 150-200 crops of each training source (scratch,
not kept). About 1-2% of print draws come out unreadable, the whole crop black or white; MusiCorpus
and Smashcima about 3-5%. The cause is `capture_degradation`'s lighting variation,
`omr.augment._smooth_field`: it scales its low-resolution noise by the std without taking the mean
off. With sigma at a third of the crop's width the grid is about 3 by 8, the blur leaves it nearly
flat, and dividing by its tiny std turns the mean into an offset of hundreds of grey levels. Meant
as about ±25 at most (`uniform(0, 25)`); over crops as trained, the field passes ±100 in 8.5% of
draws and ±255 in 0.8%. Also in the same function's other users (`stroke_weight`'s pressure field,
`elastic`, `fade_staff_lines`), less visibly. The label keeps every note, so these draws teach
guessing.

Not the cause: binarization (a fixed threshold of 100-200 erases ink or blackens grey paper in
under 2% of binarize draws, on Smashcima and MusiCorpus only). Smashcima's apparently missing
noteheads (12 crops by eye) are small filled dabs, one writer style, present; its paper texture
shows tile seams.

**Fixed 2026-11-19 (user):** `_smooth_field` takes the mean off before scaling
(`train/test_augment.py`: both tests fail on the old code). Runs trained from here on draw
different images from (l)'s seeds and every run before: the fix rides with the next run that
changes something, and is named in its entry; no baseline is rerun for it alone. A fresh
sample of crops after the fix (150 a source): no print draw loses half its ink (was 0.7-2.7% a
source), no crop is blanked. Left: binarization at a fixed 100-200 blackens grey-paper crops
when the threshold passes the paper's tone (Smashcima's paper is about 182-197, MusiCorpus's
173-215): 5 of 150 Smashcima draws and 4 of 150 MusiCorpus draws in this sample, by eye
and replayed step by step.

**Binarization fixed too, 2026-11-19 (user):** `seq.data.binarize` thresholds between the crop's own
ink and paper tones (1st percentile and median), at the same fraction of the range as before, so
white-paper print draws as it did (`test_augment.BinarizeTest`; the fixed threshold fails it on 89
of 300 draws). A second fresh sample (150 a source, both fixes): no Smashcima draw and 1 of 109
MusiCorpus draws flagged, and every flagged draw (5 GrandStaff, 1 PDMX, 1 MusiCorpus) readable by
eye, heavy strokes the measure mistakes for lost ink. 254 training tests pass.

## Benchmark overlap rechecked: no GrandStaff copies (2026-11-19)

`eval/benchmark_overlap.py` rewritten: training is every unit as trained on
(`held_out_copies`' render list less its held-out scores, GrandStaff's 362 movements at one crop a
bar range, OLiMPiC's 1,095 songs, MusiCorpus's 14 manuscripts), fragments taken per file and
pooled per unit, the SMB check's fix; `--training LIST` still checks a source before it is trained
on. Shares in `eval/benchmark_overlap.tsv`.

| Benchmark | Items | At or over 0.10 | Largest | Largest against GrandStaff alone |
|---|---|---|---|---|
| Polish | 112 pages | 7 (6 dev, 1 test: 007) | 0.202 (097, PDMX) | 0.105 (091, already flagged) |
| OLiMPiC test | 100 songs | 4 | 0.195 (PDMX) | 0.098 |
| OLiMPiC dev (control) | 100 songs | 16 | 0.810 (6472842, the known copy) | 0.115 |

The counts match the protocol's of 2026-11-05 (7 and 4, none at 0.26), and GrandStaff holds no
copy of any: its largest shares are the generic level unrelated pieces reach (Beethoven
sonatas against Polish pages and Lieder). Polish names no pieces and OLiMPiC is Lieder, so no
check by name applies. `smb_benchmark.py` keeps its own copy of the engine for now: it runs in
.venv-musicdiff (converter21 for **kern), which lacks yaml and torch that `held_out_copies`
brings.

## Spec 4's printed-tuplet set: built; the hidden class cannot be (2026-11-19)

Of the 935 unseen held-out PDMX scores (`held_out_copies.is_unseen`), 785 have a readable piano part
and 136 hold tuplets; **6 hide any tuplet number** (422 of 3,904 groups), 130 show every one. Spec 4
wanted 40 scores a class, so the hidden class is not built from authored settings (PDMX hides in
about 2% of its scores with tuplets, not the quarter ASAP and OLiMPiC suggested), and waits for spec
5's real scans. The user chose the printed class alone.

`eval/build_cause_sets.py`: each unseen score cut into systems as the MuseScore training crops are
(same seed, same style variant), and the first 5 systems whose label holds a tuplet, engraved by
MuseScore 3.6.2 (every number drawn and labelled shown), clean and through `capture_degradation`.
**278 systems from 101 scores, 496 bars with tuplets; 39 scores hold 5 or more** (the per-piece
measure's floor; spec 4's 40 is missed by one, its 20-piece floor met). Lost: 150 scores without a
two-staff part, 37 unreadable by the training parser (31 AssertionError, 6 AttributeError), and
systems MuseScore drew otherwise than labelled (29 barlines differing between staves, 4 barline
counts, 1 broken onto two pages). Staves found for all 278.

Read one system at a time (`outer_notes.py --data DIR --sources clean degraded`), not as pages with
`seq_pages.py rendered` as the spec said: the label is exact for a crop, and the page's segmentation
would add noise the set is not about. Scored by `eval/cause_bars.py`, spec 4's per-piece measure
(see "Spec 4's rendered sets", below: the set was rebuilt there beside two voices and chords).

By eye, the 20 crops spec 4 asks for (every 14th sample; 15 clean, 5 degraded): **all 20 agree**,
bar by bar: every tuplet group in the label is drawn with its number, and none drawn is missing from
the label (2-note groups such as a quarter and eighth, 6:4 sextuplets, groups in both staves of a bar,
groups under an ottava). Degradation leaves every number legible. One (samples/013237/s1) shows
unnumbered brackets under the lower staff in its last three bars, which the label has no tuplets
for: the score's pedal lines (`<pedal line="yes">`, 122 of them), drawn by MuseScore without text,
and not tuplets. A second (samples/015344/s0, "simile") has the same. MuseScore draws a textless
pedal line as an open bracket under the staff, much like a tuplet bracket without its number: a
reading that turns it into a hidden-number tuplet is charged here, as it should be.


## Tuplet hiding, tuplet looks and synthetic bars: built (2026-11-19)

Three training changes for TODO step 3, each one run against (l)'s seeds, each behind its own
builder option so the baseline's sets rebuild unchanged (checked: today's builders reproduce the
2026-11-13 sets file for file, 420 Verovio files of 60 scores, 216 of the marks set, 146 MuseScore
files of 20 scores; with the options off, byte for byte the last commit's output).

**Engravers' hiding** (`--engraver-hiding`, `seq.tuplet_display`), from the rates of 2026-11-15
("When real scores hide a tuplet's number"): per score, show every number (65%), hide by run (28%),
hide all (7%); hiding by run leaves a group's number out 50 / 65 / 72 / 78 / 87% at its 1st to 5th
and later place in a run of like groups, at most 58% at a voice's first tuplet in a system, 47%
alone in its bar, 10% for 5s and 7s. Replaces the blind rule (one system in five, all hidden) in
the Verovio and MuseScore sets; `unmarked` stays as it was.

**Varied looks** (`--varied-tuplet-looks`): each score draws one look: number above or below (else
the engraver's choice), bracket forced on or off, 3:2 in 5% of scores, and shares of numbers set
1.5-4 interlines away from their notes (as over a slur), drawn at 55-80% size, or bracketed with an
arc (1e's "far up a slur, small arc, small number"). Labels do not change. Verovio takes side,
bracket and ratio from MusicXML and the rest from edits of its SVG (`seq.tuplet_svg`).

**MuseScore through its own file.** MuseScore 3.6.2 ignores MusicXML's show-number, bracket,
placement and 3:2 on import (tested: every number drawn, bracket by beaming); it honours its .mscx
(numberType, bracketType, direction, a number offset). With either option each system goes
MusicXML, .mscx, tuplets drawn there (`train/mscx_tuplets.py`), page. Groups pair by staff, bar and
order, checked by ratio and every note's value and pitch class (under an ottava the MusicXML has
printed pitches, the .mscx sounding ones). On 40 scores with tuplets, 5 of 147 systems did not pair
and were left out, counted in their outcome: groups MuseScore does not keep as tuplets (two eighths
marked 3:2). No arcs or small numbers in MuseScore.

**Synthetic pieces** (`train/synthetic_bars.py`, the user's idea). A first design drew every beat
of every voice alone, 40% of them tuplets, and 40% of a voice's bars one tuplet beat repeated: built
(`bars`, 15,158 Verovio crops, 20 checked by eye against their labels, all right), but 96% of its
bars held a tuplet, as four beats and about three voices a bar compound a beat's chance. Not used.
Redesigned with the user: a piece at a time, each with one feature or none, the feature set in
otherwise plausible music, features not overlapping. Eight bars over a diatonic progression (I to V
or I every four bars), a right-hand melody mostly stepwise and on chord tones at the beat, plain
rhythms and a long value closing each phrase; the left hand in one pattern a piece (block chords,
broken chords, bass and chord, held octaves). Then plain (20%), or tuplets (30%: one kind a piece,
3:2 eighths most, as passages over some beats in 70% of bars, or the left hand's broken chords in
triplets), two voices on a staff (25%: an inner line of longer values with rests under the melody,
or a bass voice under the chords), or dense chords (25%: three- and four-note chords in both hands).
Passing chromatic notes in the melody only. Tests: every voice fills its bar, beams and tuplets
close, a feature's mark appears in its pieces and no other (tuplets, a second voice, right-hand
chords of three or more), the systems linearize, a piece depends on its index alone. 40 pieces drawn
by Verovio and looked at by feature: each reads as its feature in ordinary surroundings.

By eye so far, 30 Verovio and 10 MuseScore crops with the options, counted against their labels:
every crop's printed and hidden groups agree with its `tuplet:start` and `tuplet:hidden` tokens;
arcs, 3:2, small and far numbers drawn as meant. A far number can land between the staves, and
MuseScore can draw two voices' numbers on one spot: as real prints do, and the labels hold. The
formal 20 crops a set wait for the full builds (`scripts/build_tuplet_experiments.sh`, started
19:44 ET; log `data/tuplet_experiments_build.log`).

## Spec 4's rendered sets: printed tuplets, two voices, chords (2026-11-19)

`eval/build_cause_sets.py` now builds three sets from the 935 unseen held-out PDMX scores, each the
first 5 systems a score holding a bar of its class, chosen by the label alone with the classes it is
scored by; MuseScore-engraved, clean and degraded (`data/cause_sets/held_out_2026-11-19c`, record
`eval/cause_sets.txt`; the two-voice set rebuilt twice the same evening as its class was fixed, below):

| Set | Systems | Scores | Class bars | Scores with 5+ (spec 4's pieces) |
|---|---|---|---|---|
| printed_tuplets | 279 | 101 | 497 | 40 |
| two_voices | 1,437 | 472 | 3,146 | 261 |
| chords | 2,455 | 626 | 6,046 | 541 |

Read with `outer_notes.py CHECKPOINT --data .../<set> --sources clean degraded`, scored by
`eval/cause_bars.py`. By eye, 20 crops a set: chords and two voices all agree with their labels
(the tuplet set's 20 were checked before, above; the rebuild left it unchanged); one two-voice crop
is a lower-staff voice's cross-staff note on the upper staff, two voices there as printed.

**The scorer is now tracked.** Spec 4's classes and bar test moved from the scratch scripts
(runs/overnight_2026-11-14: cause_bars.py, compare_bars.py, voice_events.py, compounding.py) to
`eval/bar_classes.py` and `eval/cause_bars.py`, with tests; before the fix below it reproduced the
scratch scorer's 2026-11-18 numbers exactly. Two findings on the way:

- **The test is rhythm, not equality.** A label bar is right when the alignment pairs it with a
  reading bar of the same rhythm (`tuplet_bars.rhythm`: durations, dots, ratios, rests, chords,
  backups and forwards). Pitches, accidentals, staves, stems, beams and ties are not compared. The
  2026-11-18 entry called it equality; its numbers were rhythm's. Fair for tuplets and voices,
  lenient for chords (a chord of the right size with a wrong tone passes).
- **A bug in the two-voice class, fixed.** A voice's staff was read from the first `staff:` token
  after its first timed note; a voice opening with a grace note carries its token after the grace
  note, so the next voice's staff was taken, and an upper-staff melody counted as a second voice on
  the lower staff. Found by eye in 2 of 20 crops of the first two-voice set (rebuilt). On OLiMPiC's
  clean scanned songs, (l) at 100k: two voices 62.4% (38 songs) to 62.9% (36), seed 2 60.1% both,
  seed 1's repeat 60.5%; chords unchanged; none of these 88.6 to 88.3%. The two-voice signal/noise of
  2.97 rests on the old classes and is to be measured again.

## One parser for a bar's voices, checked against the MusicXML (2026-11-19)

Three rules counted a staff's voices, each on its own token scan, none tested against the others or
on real labels: `seq.label_form.voices_per_staff` (the voice-count label form and training's
two-voice repeat), spec 4's class (`eval/bar_classes`, from the scratch scorer) and the generator's
test. They disagreed on 0.7% of 66,427 bars. Two bugs: the training rule took a bar-opening clef's
`staff:2` (`clef:F4 staff:2`) as the first voice's staff, so a bar with one voice a staff counted two
on the lower (402 bars); the eval rule took the next voice's staff for a voice opening with a grace
note.

Now `seq.lmx_tuplets.parse_measure`, the parser `imply_tuplets` already used, also records each
head's onset, kind and staff and voice as the tokens resolve them (a clef's staff token is the
clef's), and `seq.bar_voices` answers both questions from it: **voices written** (stretches holding a
note or rest, on the staff of their first; the voice-count form) and **voices with notes** (the
user's definition, 2026-11-19: a staff holds two voices when it has notes from two; rests, hidden
notes and forwards do not count; a voice crossing staves counts on each staff it has notes on).
The parser change is additive: `imply_tuplets` gives byte-identical output on all 301,665 training
labels and saved dev readings.

**Checked against the MusicXML** (`eval/check_bar_voices.py`): every training score cut into
systems as the builders cut them, and 1,000 synthetic pieces, linearized; each bar's counts from the
tokens against those from the MusicXML's own `<staff>`, `<voice>` and print-object. **567,437 bars,
no disagreement** (stretches of forwards alone, which MuseScore writes to carry a clef change, are
not written voices; first found as 4 disagreements, decided so). Kinds of bar covered: clefs opening
and inside bars, whole-bar rests, hidden notes and rests, voices opening with grace notes or
forwards, cross-staff notes, tuplets in two voices. Six real bars of each, with their MusicXML
counts, are `train/test_bar_voices_cases.jsonl`, run by `train/test_bar_voices.py` beside a
hand-made bar for each rule.

What moved: the voice-count form's counts in 0.9% of bars (only (p) used it); training's
two-voice bars 1.3% fewer (only 3b's repeat used them). Spec 4 on OLiMPiC's clean scanned songs,
(l) seed 0 / seed 2 / seed 1's repeat at 100k:

| Class | 2026-11-18 (scratch rule) | Now |
|---|---|---|
| Two voices on a staff | 62.4 / 60.1 / - (38 songs) | 63.2 / 61.0 / 59.5 (36) |
| Chord of 3+ | 79.6 / 78.3 / - (39) | 79.6 / 78.3 / 77.9 (39) |
| None of these | 88.6 / 87.7 / - (28) | 90.9 / 90.3 / 91.3 (27) |

"None of these" rose because cross-staff bars where the other staff has another voice's notes now
count as two voices, and they are hard bars. The two-voice signal/noise (2.97) is to be measured
again on the new classes.

## The new training sets by eye; far tuplet numbers fell off the page (2026-11-19)

20 crops a set against their labels (half with a hidden group where the set has them), per bar:
printed and hidden groups, and for the synthetic pieces voices with notes and the largest chord.

- **Engraver hiding, all five sets (pdmx, beams, round, marks, musescore): 100 of 100 agree.** Every
  hidden group draws neither number nor bracket; runs print their first number or two and drop the
  rest. MuseScore: 108 of about 53,000 systems did not pair with its own file and were left out
  (0.2%). Things that look like tuplet marks and are not: pedal lines drawn as open brackets, an eighth
  rest at small size.
- **Varied looks, first build: a real fault.** In the round set a group labelled printed showed no
  number (samples/011305/s1). A number set far from its notes (1.5 to 4 interlines) can leave
  Verovio's page, which holds the music within a 500-unit margin, and nothing off the page is drawn.
  Fixed (`seq.tuplet_svg.page_grown_to_hold`: the page grows to hold each moved number, before it is
  sized; tested), and the same risk closed for MuseScore (`mscx_tuplets.ROOMY_PAGE`, a page with 2
  inches above and below on the looks route). Default builds unchanged (checked byte for byte). The
  first build (`<set>_tuplet_looks`) is left unused; `<set>_tuplet_looks_v2` rebuilt. Before the fault
  the four Verovio sets' other 79 crops agreed, with every look drawn as meant (3:2, far, small, arcs,
  side brackets).
- **Synthetic pieces, Verovio (`features`): 20 of 20 agree**, five of each feature. Of the tuplet
  pieces' systems 89% hold a tuplet (the rest are cadence bars and bars without a passage), two-voice
  pieces' 99%, dense-chord pieces' 100%.
- In passing, not new: some crops draw an empty box where a score's text uses a music symbol the
  text font lacks ("poco più ☐"); the default builder draws the same, so the baseline's crops have it.

## Spec 5: Gemini's pages, a first look against the print (2026-11-19)

37 of the 40 pages of pairs 24-43 are in `runs/spec5/gold_agy/` (Gemini through the agy CLI,
`TRANSCRIBE_AGY.md`), each "passes: 2 full". `check_gold.py`: 31 pass, 6 list bar-length flags, the
worst Op. 67 p. 010's 11, all bars split around a double barline (right in print).

Bar by bar against the PDF at 4-8x, before any system reads them (the spec's order):
- **Op. 67 p. 010, system 1 (bars 0-4): four errors.** The chord closing the system is a dotted
  quarter (filled heads, a dot) written as a dotted half on all four notes: it fills the bar, so the
  bar-length check cannot see it (the next bar is the 1.5-beat pickup). In bars 0-2 the third 16th of
  the upper figure is A#4 (level with the first), written B4 each time. System 2's first two bars agree.
- **Heller Op. 47 p. 020, system 1 (bars 0-5): none found**, with less certainty on the left hand's
  octaves at this scan's resolution.
So Gemini's pages are not uniform: one carries a repeated misreading and a duration error that
the bar-length check passes. They need the full review the first 50 had, not a skim.

**Option 2, readers first (the user, 2026-11-19 night).** Gemini's 37 pages read by our model
(`l_system_150k/best.pt`) and Transcoda, each scored against Gemini's gold edit by edit
(`runs/spec5/agy_check_2026-11-19/`: `run.sh`, `agreement.py`, `disagreements.notes.tsv`):

| Pages | Our model disagrees, notes only | All edits | Mean OMR-NED |
|---|---|---|---|
| Gemini's (34 scored by both readers) | 45.3% of 2,213 staff-bars | 53.6% | 18.20 |
| The first 50, Claude's gold checked against the print | 29.5% of 2,468 | 37.8% | 8.16 |

- **Transcoda says little here**: it disagrees on 90-100% of most pages' bars because it stops at its
  2,048-token limit partway down a dense page (22% of its cost is bars it never wrote); 3 pages failed
  to score. Its agreement counts only on the part of a page it read.
- **Our model flags the errors found by hand.** On Op. 67 p. 010 it disagrees with Gemini exactly at
  bars 0-2's third 16th (it reads A, Gemini wrote B; the print is A#) and at bar 4, the dotted quarter
  written as a dotted half; and at bar 3's inner voice (F against G), a new candidate.
- **Hard textures flag nearly every bar without the gold being wrong.** Op. 38 pp. 005-006 (94%, OMR-NED
  61-76): hidden-number triplet 16ths crossing between the staves; the print bears Gemini out (six
  unnumbered 16ths a beat over quarter chords), our model misreads the texture.
- So our model's disagreement is a good finder of Gemini's errors on ordinary pages and a poor one on
  hard ones; the gap to the checked pages (45% against 30%) is part music, part gold. Next: settle a
  sample of the flagged bars from the print to split the two.


**Transcoda on the first 50 (checked gold), for scale** (`runs/spec5/claude50_check_2026-11-19/`, same
`run.sh` and scorer): pooled OMR-NED **67.8** on the 38 pages it scored, ours **8.9** pooled on all 50
(page mean 7.75 on the same 38). 12 of its 50 kern outputs never became MusicXML (music21 cannot parse
them; `*clefTAB5` and similar), so they are left unscored, counted here, not dropped. Notes only, it
disagrees on 86% of the staff-bars of its 38 pages, ours on 31%. So on spec-5 scans Transcoda is not a
second opinion worth weighing: its disagreement says little about the gold on either set of pages.

**Settling flagged bars from the print, first sample.** Op. 30 p. 005 (ours OMR-NED 3.2, 16% of bars
flagged): in bars 36-39 every left-hand eighth is an octave whose lower note sits on the second or
third ledger line; Gemini wrote both notes, our reading drops the lower one. Bar 46's high
bass-staff chords also bear Gemini out. So far, the flags settled from the print are model
errors except on Op. 67 p. 010, which has Gemini's own errors. The sample is too small to split the 45%;
it continues with the user.

## Spec 4's rendered sets: (l)'s baselines and seed spread (2026-11-20)

The three held-out sets (`data/cause_sets/held_out_2026-11-19c`) read by (l)'s three seeds at 100k
(`runs/spec4_baselines_2026-11-20/`: `run.sh`, `cause_bars.txt`). Bars right by class, per piece
(spec 4's measure; pieces in brackets), on each set's own class, clean source:

| Set (its class) | seed 0 | seed 1 | seed 2 | mean | spread |
|---|---|---|---|---|---|
| printed tuplets (tuplet, number shown; 40) | 85.0 | 81.4 | 83.7 | 83.4 | 3.6 |
| two voices (two voices on a staff; 261) | 81.0 | 80.5 | 81.4 | 81.0 | 0.9 |
| chords (chord of 3+; 541) | 96.1 | 95.9 | 96.2 | 96.1 | 0.3 |

- Degraded scans move each by under 1 point (printed tuplets on seed 1, 81.4 → 83.2, is the largest,
  in the other direction): the sets measure the music, not the scan.
- **Printed tuplets is the noisy one**: 40 pieces, and the seeds span 3.6 points, so a run must
  clear the seeds by more than that before it means anything there. Two voices (0.9) and chords
  (0.3) can show changes of a point or two.
- Chords are near the ceiling (96%), so the dense-chords part of the synthetic pieces can barely show
  here; two voices at 81% has room. OLiMPiC's two-voice bars are much harder for the same seeds
  (59.5-63.2, 36 songs), so these rendered bars are the easier test of the same class.
- Next: the three new runs (synthetic pieces, engraver hiding, varied looks) read on these sets at
  100k against these numbers, beside Polish dev and OLiMPiC v2.

## Synthetic pieces at 100k: no gain where aimed, worse on OLiMPiC pages (2026-11-20)

`l_system_features_100k`: (l), seed 0, with `features` and `features_musescore` added to training
(the system-by-system synthetic pieces above). Against (l)'s seeds 0 / 1 / 2 at 100k:

| | synthetic pieces | (l) seeds | |
|---|---|---|---|
| spec 4 printed tuplets, bars right | 84.1 | 85.0 / 81.4 / 83.7 | noise |
| spec 4 two voices, bars right | 81.7 | 81.0 / 80.5 / 81.4 | noise (0.3 over the best seed) |
| Polish dev, print 17d, whole-page, two staves | 6.76 | 6.32 / 6.97 / 6.17 | noise |
| OLiMPiC pages, v2 gold, whole-page | **6.90** | 5.55 / 5.22 / 4.73 | worse |
| OLiMPiC pages, v2 gold, authors | **7.51** | 6.34 / 5.80 / 5.42 | worse |

The OLiMPiC loss is a few pages, not every page:
- **6264558-p7 fails to score** (`float division by zero` in the parse; 11 measures read of 12), so it
  counts 100 against seed 0's 4.4: 0.60 of the 1.35 gap by itself. Not yet looked into.
- **6474359 pp. 54-59, every number hidden** (p. 54: 266 of 286 notes in 52 triplet groups, all
  `show-number="none"`): seed 0 reads them all as triplets; synthetic pieces reads bars 1-4 as plain
  eighths, 36 to a bar that holds 12 (123 of 266 read as tuplets). About 0.7 of the gap.
- Without those, the rest is within the seeds' spread; single pages swing both ways by 15-46 points.

**A likely cause, not tested**: the synthetic pieces' tuplets mostly print their numbers (Verovio
set 19.6% hidden, MuseScore set 0%, against PDMX's 39.5%), and they add about ten times PDMX's
tuplet groups per crop, so the model learns that a triplet has a printed number. A run with the
synthetic tuplets drawn by the engraver-hiding rule (or the features run with its tuplet pieces
left out) would test it.

## Spec 5: Gemini's gold measured against the print, a third of staff-bars wrong (2026-11-20)

A stratified random sample of Gemini's 2,213 staff-bars (37 pages), drawn by our reading's verdict
(notes only, whole-page alignment): bars it is charged on ("disagree", 1,002) and bars it is not
("agree", 1,211). Each bar judged blind to its stratum, against the PDF rendered at 600 dpi with a
pitch ruler set on the staff's drawn lines (`runs/spec5/agy_check_2026-11-19/audit/`, verdicts with a
note each). Wrong = any note, rest or duration of the bar differs from the print.

| Stratum | Judged | Gemini wrong | |
|---|---|---|---|
| disagree | 39 (+1 unclear) | 24 | 62% ± 15% |
| agree | 22 | 2 | 9% ± 12% |
| **weighted, all staff-bars** | 61 | | **33% ± 10%** |

- **The errors are pitch, mostly a step off**: a melody a third or second low through a bar (Op. 67
  p. 010, Op. 102 p. 001, p. 005, Op. 85 pp. 001-002), a chord tone a step off, a bass a line off; one
  bar an octave low with no clef or 8va to explain it (Op. 38 p. 006 bar 16); extra chord tones
  (MacDowell). Rhythm errors are rare. Several bars are right except one note.
- **Both "agree" errors are notes our model read right**: the whole-page alignment charged the
  difference to a neighbouring bar, so the stratum is "agree by the scorer's bar", not "both readers
  agree". The 9% is an upper bound on errors both readers share.
- **The earlier reading, "flags are mostly model errors", was wrong**: it rested on Op. 30 p. 005
  and Op. 38 pp. 005-006, judged at 150 dpi; at 600 dpi with the ruler the disagreement bars are
  mostly Gemini's errors. The first pass at 150 dpi (bars 0-24) was redone at 600 dpi: 10 of the 22
  it called right were wrong, so 150-dpi checks of pitch on these scans are not to be trusted.
- So Gemini's pages are not gold, nor near it: about one staff-bar in three needs a fix. Cleaning
  them means every bar against the print, as Claude's 50 had, not the flagged ones alone.

**Claude's 50 checked pages, the same audit** (`claude_sample.tsv`, `claude_v.tsv` in the same folder):
of the 2,468 staff-bars, 728 disagree and 1,740 agree with our model. 60 disagree bars and 8 agree
bars judged, the same way: **1 wrong** (Czerny p. 052 bar 11, the first two left-hand chords written
Eb/G/Bb and E/G/Bb where the print has Db/F/Bb and D/F/Bb; our model reads them right). So the
checked gold is wrong in about 1.4% of disagree bars (95% upper bound about 8%) and in none of the
few agree bars judged: under 2% of all staff-bars, against Gemini's 33%. Our model's 29.5%
disagreement on these pages is its own errors almost entirely. The agree stratum is thin here (8
bars); the disagree stratum, where the gold's errors would show, carries the estimate.

## Hidden tuplets: what goes wrong, and the first fine-tunes (2026-11-20)

**A test set for hidden numbers** (`data/cause_sets/held_out_2026-11-20/hidden_tuplets`,
`build_cause_sets.py --sets hidden_tuplets`): spec 4's 271 printed-tuplet systems again, every tuplet
number hidden (MuseScore through its own file), so the same music with and without numbers. 20 of 20
crops by eye agree with their labels. Hidden-number bars right, per piece, clean (39 pieces):
(l) seeds 67.5 / 71.1 / 66.9, against 83.4 mean on the same bars printed. **Hiding the number costs
about 15 points.**

**Step 1, the bars hiding breaks** (`runs/hidden_debug_2026-11-20/pair_failures.py`, the printed and
hidden readings of one checkpoint bar by bar): of tuplet bars read right with the number printed,
26% / 20% / 25% (seeds 0 / 1 / 2) are wrong hidden. Sorted by what the hidden reading did:
- **75-83%: the tuplet dropped (or partly found) and the bar overfull**: the same notes read as
  plain values, so the bar runs past its meter (24 plain 16ths in 4/4; quarter + three plain eighths).
- The rest: tuplets partly found in a bar that fits, too many, another ratio.
- **The meter shown or not makes no difference**: failure 35% on systems whose crop draws the time
  signature, 23% on those that do not. The model has the arithmetic in view and does not use it.
- **`imply_tuplets`, the repair after decoding, mends none of the 103 failures** (seed 0), even given
  the score's meter: 43 have no beam group of exactly 3/5/6 equal notes (quarter-and-eighth groups,
  unbeamed quarter triplets, other beaming), 28 have every voice overfull (both hands in triplets), so
  no voice confirms the bar; 7 others.

**Fine-tunes from (l) seed 0 at 100k, 10k steps, lr 1e-4** (control vs the `*_hidden_often` sets,
`--tuplet-hiding often`: a quarter of scores show all, a quarter hide all, half hide by run, about 60%
of groups hidden, a third of tuplet systems mixed; weight 2 beside the base mix, about 28% of samples).
Hidden-number bars right, the test set above:

| | hidden-tuplet test |
|---|---|
| control, seed 0 / seed 1 | 67.3 / 65.2 |
| often-hidden data | **71.2** |

+3.9 and +6.0 over the two controls: at the edge of the noise (controls 2.1 apart, (l)'s seeds 4.2),
and the same as (l)'s best seed. **On real scans it does not carry over**: OLiMPiC dev v2, scanned,
hidden-number bars 49.1% against the controls' 45.7% / 49.3%; numbers shown 45.6% against 48.1% /
48.8%; no-tuplet bars 78.9% against 79.2% / 79.4%. Fine-tuning alone moves nothing (control 67.3 against its start's
67.5). **Hidden-only fine-tune** (`ft_l_hidden_only_3k`, local: the often sets' crops with a tuplet and
every number hidden, 11,647 samples alone, 3k steps from (l) seed 0, lr 1e-4; `hidden_only_sets.py`):

| | rendered hidden test | OLiMPiC v2 scanned: hidden | shown | no tuplets | false tuplets in no-tuplet bars |
|---|---|---|---|---|---|
| control fine-tune(s) | 67.3 / 65.2 | 45.7 / 49.3 | 48.1 / 48.8 | 79.2 / 79.4 | 0.6% |
| hidden-only | **75.2** | **69.8** | 44.7 | **72.6** | 2.6% |

The model can learn to read unnumbered tuplets: +20 points on real scans. But it learns to guess
them, not to count: probe 1 is unchanged (an overfull bar closed as readily as one that adds up,
difference 0.002), and it writes tuplets into plain bars four times as often; with three thousand
steps of narrow data it also forgets (no-tuplet bars -6.6, half of it the false tuplets).

Next, from step 1: a check at decoding that a bar's notes add up to the meter (the beam's candidates,
or a repair that takes any grouping that fits); and `--meter-context` (labels start with the meter in
force), since the model ignores the meter it can see.

**Probes: the model does not count beats** (`runs/hidden_debug_2026-11-20/probe_bars.py`, `probe_report.py`;
the label fed in, the next token's probability read). On the hidden-tuplet test set, 1,141 bars:
- **Probe 1, closing a bar.** P(the bar ends) at its end: 0.90 median as labelled, **0.90 with its
  tuplets made plain** (the same notes, 1-2 quarters overfull: difference 0.000, quartiles
  -0.003..0.003), 0.000 with its last note cut. 0.90 is the ceiling under label smoothing 0.1. A bar
  that does not add up is closed as readily as one that does; a cut bar is not closed because the
  next note is still in view. The model ends a bar where it sees the barline. The same for (l) on the
  printed set, the control fine-tune, and the often-hidden fine-tune: more data does not teach it.
- **Probe 3, a hidden group's ratio at its first note.** Nearly every hidden group read plain would
  overflow its bar (912 of 922), so a counting model would be sure. Control: 14% of groups below
  0.05 (sure it is plain), 9% between 0.05 and 0.5, 77% above. Often-hidden fine-tune: 8% / 7% / 84%:
  the data halves the confident misses, without counting.

**A repair that counts instead: `RUNS_OF_THREE`** (`seq.lmx_tuplets.runs_as_tuplets`, a page rule on
trial, not in ALL_RULES). In each voice that overflows the bar in force, runs of three equal notes
that would start on their own division (earlier runs counted as triplets) are marked 3in2 (6in4 for
a whole beamed six), first ones or last ones, until the voice fills the bar exactly; nothing changes
otherwise. Unlike imply_tuplets it needs no beam group and no voice that already fills the bar.
On (l)'s existing readings, the same readings scored before and after (so no seed noise):
- Rendered hidden-tuplet test, seed 0: 67.5 -> 73.1; no loss on printed tuplets (85.0 -> 85.1),
  two voices (81.0 -> 80.7) or chords (96.1 -> 95.9).
- OLiMPiC dev v2 crops, the bar carried from earlier systems, seeds 0 / 1 / 2: hidden-number bars,
  scanned 53.0 -> 55.2, 51.1 -> 53.2, 52.0 -> 54.8; numbers-shown bars 45.9 -> 50.0, 43.8 -> 45.9,
  45.0 -> 48.1; no-tuplet bars -0.1 at most.
- On OLiMPiC the hidden failures are more varied than on the rendered set: 41-45% dropped tuplets in
  an overfull bar, the rest partly found, another ratio, or another rhythm; one song, 4985990, holds
  a third. A first version missed most of OLiMPiC's overfull bars (its division check counted time
  as plain; sextuplets written 6in4).
- Pages, OMR-NED, rebuilt from the saved readings with today's default rules and with the rule
  added (`rebuild_pages.py`; the default rebuild reproduces the recorded scores exactly):

  | (l) seed | OLiMPiC pages, v2 gold, whole-page | Polish dev, print 17d, whole-page, two staves |
  |---|---|---|
  | 0 | 5.55 -> **4.16** | 6.32 -> 6.02 |
  | 1 | 5.22 -> 4.94 | 6.97 -> 6.95 |
  | 2 | 4.73 -> 4.55 | 6.17 -> 6.23 |

  Better on OLiMPiC for every seed (seed 0's 6474359 pages, all hidden triplets, account for much of
  its 1.4), about level on Polish. A measure of what counting is worth, not the fix: the user wants
  rhythm in the model, not a rule after it (2026-11-20). The rule stays off by default.

## Clock tokens: the model made to count (2026-11-20)

The user: rhythm into the model, not rules after it. `--clock` (`seq.label_form`, clock): after each note,
rest or gap that carries a voice past a whole quarter of its bar, `clock:N`, the quarter reached
(`clock:1`..`clock:16` added to the vocabulary; readings have them taken out first). Labels grow 11%
at the median; 3 of 6,000 sampled cross 1,024 tokens. Three plain eighths in place of a triplet
reach the beat a note early: written out, that is an error the loss sees.

Fine-tuned from (l) seed 0 at 100k, 10k steps, lr 1e-4, as the controls: `ft_l_clock_10k` (seed 0),
`ft_l_clock_seed1_10k` (seed 1). Dev SER 0.0727 / 0.0817 (controls 0.0731 / 0.0727).

Seed 0:
- **Probe 1: it begins to count.** Overfull bars (tuplets made plain) it declines to close
  (P < 0.5): 49 of 479 (10%), against the control's 12 (2.5%); bars as labelled declined 17
  against 16. Mean difference 0.053 against -0.002. A start, not yet counting as a rule.
- Rendered hidden-tuplet test: 69.8 (controls 67.3 / 65.2).
- **OLiMPiC dev v2, scanned: hidden-number bars 55.0%** (controls 45.7 / 49.3), numbers shown 44.7%
  (48.1 / 48.8), no-tuplet bars 79.4% (79.2 / 79.4); **false tuplets in plain bars 0.5%** (0.6%).
  The gain the hidden-only data bought with four times the false tuplets, without them.

Seed 1 (`ft_l_clock_seed1_10k`, dev SER 0.0817 against its control's 0.0727): probe 1, overfull bars
declined 40 of 479 against its control's 13 (bars as labelled declined 26 against 19); the rendered
hidden-tuplet test 65.7 against 65.2. **The clock reliably starts the model counting (both seeds,
3-4 times the control's refusals of an overfull bar), but at 10k steps not enough to move many
readings**; seed 0's +2.5 on the test set is within the noise. OLiMPiC dev v2, scanned, seed 1:
hidden-number bars 48.0% (its control 49.3%), numbers shown 40.0% (48.8%), no tuplets 79.0% (79.4%):
seed 0's real-scan gain (55.0%) does not repeat, so it too is most likely noise.

**Hiding the note while its length is written (the user's idea), tested before any training**
(`seq.note_mask`, `runs/hidden_debug_2026-11-20/hidden_accuracy.py`; the label fed in, first choices scored):
- The decoder looks at a note while writing its pitch, not its length, and only in layers 1-2 (their
  peak column moves along the system note by note; layers 3-5 rest on the clef at the left edge).
  Located there, the note can be hidden.
- Hiding the note's columns in the image features does little (lengths 99.7 -> 88 at ±4 columns):
  the encoder mixes columns, so the note is spread across the memory. Erasing its pixels (paper is 0,
  ink 1) before the encoder is the way to hide it.
- (l) with a note's pixels erased: lengths still 90% right (±1 to ±6 columns, 48-208 px): the
  other staff, the lengths already written and repeated patterns give them away; a bar's last
  length 100%. But **hidden-number tuplet ratios fall from 78% to 57% (±3) and 29% (±6)**, though
  the bar's arithmetic still decides them: the model does not count to fill the gap. So hiding a
  group, not a note, puts the training signal where counting is the only way to lower the loss.

Page reads of the four 10k fine-tunes (Polish dev, 17d print gold, two staves, whole-page; OLiMPiC
pages, v2 gold): control seeds 6.98 / 6.84 and 5.13 / 5.83; clock seeds 6.83 / 6.91 and **6.08 / 6.48**.
Every fine-tune is worse on Polish than (l) itself (6.3): the tuplet-heavy mix costs plain pages.
The clock is worse than its control on OLiMPiC pages in both seeds (+0.95, +0.65), though seed spread
there is 0.7.

**The masking idea trained, 1,500 steps locally** (`runs/hidden_debug_2026-11-20/masked_ft.py`; from (l)
seed 0, tuplet crops from the often-hidden sets plus as many plain PDMX crops, half of each batch with a
note's pixels erased ±4 columns and the loss there kept on lengths and ratios; the control is the
same run with nothing erased):

| | erase | control |
|---|---|---|
| erased hidden-number ratios right, ±3 / ±6 | 87.1 / 85.6 | 68.1 / 45.9 |
| hidden-number ratios right, nothing erased | 89.2 | 88.4 |
| probe 1, P(close) as labelled minus tuplets made plain | -0.002 | 0.000 |
| rendered hidden-tuplet test (clean) | 73.8 | 71.8 |
| false ratio after an erased plain note, ±3 / ±6 (`shortcut_check.py`) | 8.3 / 10.9 | 1.6 / 1.9 |

The erased note was a ratio's whenever the crop had one, so half the gaps in training sat on a
tuplet and a gap alone came to mean one: false ratios on erased plain notes rose five-fold. That
explains part of the gain on erased ratios, not all of it (a guess from the gap alone would give
far more false ratios). Nothing moved where nothing is erased: no counting in probe 1, the test set
within seed noise. Rerun with the note chosen uniformly among the crop's lengths (`masked_ft_uniform`).

`masked_ft_uniform` (the note erased chosen uniformly among the crop's lengths), against the two above:

| | uniform | ratio-first erase | control |
|---|---|---|---|
| false ratio after an erased plain note, ±6 | 6.2 | 10.9 | 1.9 |
| hidden-number ratio at a group's first note, erased ±6 / nothing erased (`first_ratio.py`) | 79.9 / 88.4 | 86.9 / 87.9 | 46.9 / 88.1 |
| probe 1, P(close) as labelled minus made plain | -0.003 | -0.002 | 0.000 |
| rendered hidden-tuplet test (clean) | 72.8 | 73.8 | 71.8 |

Every note of a tuplet carries its ratio, so from a group's second note on the ratio is copied from
the label fed in (99.8% in every model, erased or not); only the first note's is a reading, and
`first_ratio.py` scores those alone. **Trained to fill an erased gap, the model does fill it: a
group's opening ratio 80% right with the note gone, against 47% untrained, and not by the gap alone
(false ratios at 6%).** But it reads the gap from what is next to it (the group's other notes, the
beam), not from the bar's sum: probe 1 is unmoved. And the skill does not carry over to reading
with nothing erased (88% in all three) or to the test set (within seed noise). Masking as tried here
does not make the model count. Not taken further at this size.

`masked_ft_runs` (`masked_ft.py --runs`): a whole run of notes erased instead, a tuplet group or three
plain onsets in a row within one voice and bar, half each, so the group's neighbours are gone too and
only the lengths fed in and the bar's sum say whether the run is a tuplet. Probe 1, P(close) as
labelled minus made plain: +0.002 (no counting). Rendered hidden-tuplet test 72.4 (control 71.8).
Single-note erasure at a group's first note: 85.4 at ±6. **Erasing whole groups did not make the model
count either. The masking line is closed at this size**; the clock variants (30k steps, clock weight
3, meter context, often-hidden data) are the counting path now, on Vast.

**Is the clock counted or read off the page?** (2026-11-20 evening, `runs/hidden_debug_2026-11-20/`)

Free reading (`clock_check.py`, the hidden-tuplet set, greedy): each bar's clock as written against
the clock its own notes give. Seeds 0 / 1:

| bars, by the model's reading | n | clock honest | clock as the label's | other |
|---|---|---|---|---|
| adds up | 863 / 852 | 95.6 / 95.2 | 0.6 / 0.8 | 3.8 / 4.0 |
| overfull, by less than a quarter's crossing (an honest clock can't show it) | 142 / 138 | 78.2 / 83.3 | 1.4 / 2.2 | 20.4 / 14.5 |
| overfull, the honest clock would show it | 86 / 103 | **8.1 / 7.8** | 23.3 / 25.2 | 68.6 / 67.0 |

Where the overflow would show, the clock almost never does: it stalls or repeats (`clock:4 ... clock:4`)
and still ends on the bar's last quarter. Seen by teacher forcing (`clock_corrupt.py`, stage 0 of
clock-consistency training): the label corrupted one way per bar, the clock its corrupted notes give
fed in with them; where that honest clock and the label's (the image's) differ, the model's first choice:

| corruption | places (first after it) | honest | looks (the label's) | other |
|---|---|---|---|---|
| a tuplet group's ratio removed | 447 | 64.4 / 63.5 | 32.2 / 28.4 | 3.4 / 8.1 |
| a note's length doubled | 1018 | 24.1 / 29.1 | 69.4 / 65.5 | 6.5 / 5.4 |
| a dot removed | 491 | 5.9 / 6.5 | 89.2 / 88.8 | 4.9 / 4.7 |

**The clock is mostly read off the page, not counted from the notes written.** It follows the notes
only where a tuplet's ratio is dropped (64%), and hardly where a dot is (6%). This is the baseline
for clock-consistency training (stage 1): corrupted inputs with honest clock targets, against a
control, judged on a held-out corruption kind.

**Clock-consistency training, stage 1** (`clock_consistency_ft.py`, 1,500 steps locally from
`ft_l_clock_10k`; in half the crops one bar corrupted, a tuplet group's ratio removed or a note's
length doubled, its clock recomputed from the corrupted notes and the corrupted notes left out of the
loss; the control the same crops uncorrupted). Read by `clock_corrupt.py` (first choice where the
honest clock and the image's differ; "dot removed" never trained, the held-out test of adding):

| honest first choice | baseline (`ft_l_clock_10k`) | control | corrupted |
|---|---|---|---|
| ratio removed, first place | 64.4 | 56.6 | 74.0 |
| length doubled, first place | 24.1 | 22.1 | 70.4 |
| **dot removed, first place** | 5.9 | 8.8 | **9.2** |
| dot removed, all places | 11.0 | 15.8 | 27.9 |

**It learned the two corruptions it was shown, not to add**: on the held-out kind, the first place
where the clock should move is level with the control. What does carry over: with an honest clock
already in the sequence, it keeps counting from it (28% against 16% at later places): it trusts a
clock written and adds to it, but does not write one that disagrees with the page. Not taken to 10k.

## Three diagnostics without training: backtracking, the barline check, a lookahead probe (2026-11-20 night)

All with (l) seed 0 at 100k on spec 4's hidden-tuplet set (271 systems, every tuplet number hidden),
scripts in `runs/hidden_debug_2026-11-20/`.

**Backtracking** (`backtrack.py`, TODO priority 1 item 1): read greedily; the first bar a voice
overfills (its sum from the notes written, against the bar in force as at inference) decoded again
from its `measure` by a beam of 8 that ends at the next `measure`; the most probable candidate that
fills the bar replaces it (later bars kept as first read). Of 223 overfull bars, 123 had a candidate
that fills. Hidden-number bars right (pieces' share): greedy 67.5%, **backtracked 69.0%**. With the
beam spent on rhythm only (`--rhythm-only`: branching only where a length, dot, ratio, chord, grace,
backup, forward or the bar's end is among the top 8, the first choice elsewhere): 125 fit, and
**61.1%**, worse than greedy: given rhythm alternatives that fill the bar, the model's most probable
is more often wrong than right. As the beam study found (2026-11-15), the right reading is mostly not
what the model prefers among its own; a decoding fix is not the way. The two-voices harm check was
not run (no gain to adopt).

**The barline check** (`barline_check.py`, item 2): barlines found in the pixels
(`barlines_found.py`: a column inked across 98% of the span from the top staff line to the bottom one;
the system's opening line plus one per bar found in 239 of 271 systems, checked by eye), each one
between two bars erased in turn (staff lines kept), the label fed in; at the place the next `measure`
is due, the model's first choice:

| | bar closed where due | `measure` chosen where not due |
|---|---|---|
| as printed | 97.9% | 42 |
| barline erased | **17.8%** | 17 |
| decoy (the same width erased mid-bar) | 97.9% | 45 |

**The model ends a bar because it sees the barline, and nearly never because the notes add up**:
with every note before it fed right, the bar's end is found 18% of the time without the line. The gap
the line leaves is no cue (the decoy erasure changes nothing, and the erased barline's gap does not
close the bar). Hiding barlines in training (item 4) has its full force: the line is the cue.

**Lookahead probe** (`lookahead_probe.py`, item 2b): linear probes, held out by piece (5 folds, 1,141
bars, 97 pieces), reading whether a bar holds a hidden tuplet and how many onsets it has:

| features | hidden tuplet | onsets exact | onsets ±1 |
|---|---|---|---|
| (the commoner answer) | 58.0 | 13.1 | 26.6 |
| encoder at the bar's first note | 63.0 | 13.0 | 32.4 |
| encoder over the bar (mean and max) | 71.6 | 18.8 | 44.1 |
| decoder as it reads the bar's `measure` | **57.9** | 11.7 | 28.3 |

Before writing a bar, the decoder holds nothing linear about whether it holds a tuplet (chance) or
how many notes it has; the encoder at the bar's first note little more. Even the whole bar's encoder
features give the tuplet only weakly and the count barely (pooling loses counts: a caveat on that
column). The bar is not planned ahead: rhythm is decided note by note, from the look of each.

## Joined bars: barlines that never get drawn (2026-11-20 night)

The barline check says the line is the model's only cue for a bar's end. Erasing barlines in the
pixels was dropped (the user: too many edge cases: ties and slurs cut where they cross, paper texture
on scans, and the engraver's extra space: Verovio pads each bar, so a boundary drawn with an invisible
barline is still 26% wider than the space between two notes). Instead `build_seq_dataset.py
--joined-bars` (seq.joined_bars) joins some boundaries of each system in the MusicXML before Verovio
draws it; Verovio does not count beats and spaces an 8-beat bar under 4/4 evenly (690 units between
every pair of quarters). The label keeps every bar. Engraved (Verovio) sets only.

Three builds to get it right, each caught by looking at crops:
- Whole-bar rests, made plain rests in a joined bar, are often written without a note type: Verovio
  drew one rest for four bars. Boundaries beside a whole-bar rest are not joined.
- Appending one bar's voices after another's (voice 1, backup, voice 2, voice 1 again, ...) is valid
  MusicXML, but Verovio's import drew a voice after a mid-bar backup a bar late: by its timemap
  against the plain drawing's, notes moved in **598 of 615** joined systems. Two first checks of this
  passed falsely (a pitch pattern matching no notes compared empty lists; an alignment check compared
  only notes Verovio itself thought simultaneous); a check must fail on a known bad case before its
  pass means anything. The joined bar is now written voice by voice (each voice's notes in one run,
  a `forward` where it is silent, one `backup` between voices), and bars with a clef change after
  their first note or an ottava sign are not joined (written voice by voice, they acted on other
  notes: octaves moved). `runs/hidden_debug_2026-11-20/joined_onsets_check.py`: over 120 tuplet
  scores, 2,243 systems with every boundary joined, every note at its plain drawing's onset and
  pitch, but for notes after grace notes, whose playback time Verovio sets differently (within 0.18
  of a quarter; drawn the same).
- Sets: `build_tuplet_experiments.sh joined_bars` builds `<set>_joined3_hidden_often` (hidden_often's
  Verovio sets and synthetic pieces, the same scores and hiding); the earlier builds' sets are not
  used. A held-out test, `data/cause_sets/held_out_2026-11-21/joined_test4` (`build_joined_test.py`):
  146 systems of unseen scores with tuplets, every number hidden, drawn joined and printed, labels
  identical, for probe 1 on each.

## The night's runs, local (2026-11-21)

**Onsets** (`ft_l_onsets_10k`, `--onsets`: each onset's place in the bar before it, `beat:N sub:P/Q`;
10k steps from (l) seed 0, as the controls): hidden-tuplet test 66.2 (controls 67.3 / 65.2); OLiMPiC
dev v2 scanned, hidden-number bars **58.4%** (controls 45.7 / 49.3), numbers shown 41.2 (48.1 / 48.8),
no tuplets 77.4 (79.2 / 79.4); probe 1, P(close) as labelled minus made plain -0.003 (no counting);
dev SER 0.0836. A gain on real scans' hidden-number bars beyond both controls, a loss where numbers
are shown, nothing on the rendered test: seed 1 is queued (the clock's seed-0 real-scan gain did not
repeat).

**Stage 2 on gold symbols** (`runs/stage2_gold_2026-11-21/`, TODO item 7's first test): `extract.py`
draws each system of the tuplet training scores (3,155 of 3,171; a Verovio crash stalled the last
few) and the 935 unseen scores with Verovio and takes, per bar, one event per note, chord or rest
with what a stage 1 could read (x in the bar, staff, pitches, value, dots, rest, grace, chord size,
stem, beam group; never a ratio or number) and its onset and ratio from the MEI; 288,569 training
bars, 30,190 test bars (1,516 with a tuplet). `train_stage2.py`: a 4-layer bidirectional transformer
(dim 128) predicting each event's onset (beat, sub) and ratio. A bar is right when every event is.

| after 8 epochs | events right | plain bars right | tuplet bars right |
|---|---|---|---|
| no context (each event alone) | 82.7 | 63.2 | 0.0 |
| the whole bar, bidirectional | 95.4 | 93.7 | 39.8 (still rising) |

Seeing the whole bar is what makes it work at all; with it, even on gold symbols, tuplet bars are far
from solved at 8 epochs (tuplet bars are 5% of training). With them oversampled (5 times, 24 epochs,
`run_layers4_tw5_e24`): **events 97.7, plain bars 96.4, tuplet bars 82.6** (still rising slowly). On
gold symbols a bar's rhythm, numbers unseen, is mostly recoverable by a small bidirectional model;
the end-to-end models are at about 66-71 on tuplet bars with the number hidden (spec 4 test).
Ablations (same settings): with x blanked (no positions, only order) it ends at 41.3% of events,
9.6% of plain bars and 0.9% of tuplet bars at epoch 24: the onsets come from where things stand,
not from adding values in order. Correction (2026-11-21): the model has no position embedding, so
without x it has neither the events' order nor which of them stand together, only a bag of symbols;
this ablation says nothing about adding values in order.
At 24 epochs, tuplet ×5:

| inputs | events right | plain bars right | tuplet bars right |
|---|---|---|---|
| all | 97.7 | 96.4 | 82.6 |
| beams blanked | 97.2 | 95.2 | 76.3 |
| values and dots blanked (spacing alone) | 92.5 | 81.2 | 60.0 |
| x blanked | 41.3 | 9.6 | 0.9 |
| x and beams blanked | 29.4 | 8.2 | 0.4 |

Position is the one input it cannot do without; spacing alone gets 60% of tuplet bars, and the
written values add 23 points on top. Beams add 6 points on tuplet bars.

**Joined bars, baseline:** probe 1 on the held-out joined test (146 systems, every number hidden),
(l): P(close a bar) as labelled 0.582 joined / 0.878 printed (without the line it often does not
close); with tuplets made plain 0.596 / 0.872: it closes overfull bars as readily either way.

**Joined bars, trained** (`ft_l_joined_10k`: (l) + 10k steps on the five `*_joined3_hidden_often`
sets, half the joinable boundaries joined; control `ft_l_hidden_often_10k`, same sets unjoined):

| | joined | control |
|---|---|---|
| spec 4 hidden test, tuplet bars right | 69.7 | 71.2 |
| dev v2 scanned, a number hidden | 55.9 | 49.1 |
| dev v2 scanned, numbers shown | 47.2 | 45.6 |
| dev v2 scanned, no tuplets | 79.0 | 78.9 |
| dev SER | 0.0755 | |
| probe 1 on the joined test: P(close) as labelled / made plain | 0.858 / 0.850 | 0.564 / 0.577 |
| same, printed versions | 0.883 / 0.876 | 0.879 / 0.872 |
| last note cut (joined) | 0.006 | 0.003 |

It learned to close bars no line marks (0.56 → 0.86), and it closes one note early almost never,
yet it closes a bar whose tuplets were made plain (overfull by the tuplets' difference) as readily as
the right one. That fits counting notes or reading the spacing, not adding values: a cut bar has
one note fewer, a made-plain bar the same notes in the same places. The counting-vs-spacing test
(TODO item 4) is what separates those two. Dev hidden +6.8 is one seed; test -1.5.

**Deeper encoder** (`ft_l_encoder4_10k`: (l) with two more encoder layers added as identity, 10k
steps on the same sets as the onsets run): spec 4 hidden test 66.1 (controls 67.3 / 65.2); dev v2
scanned, a number hidden 41.1 (45.7 / 49.3), shown 47.8, no tuplets 78.9; dev SER 0.0747; probe 1
labelled minus made plain -0.001. No gain at 10k steps; a seed-1 run is queued.

**DPO on made-plain hidden groups** (`dpo_ft.py`, from (l), 1,500 steps on masked_ft's crops that
hold a hidden-number group; the control is the cross-entropy alone on the same crops):

| | DPO | control |
|---|---|---|
| spec 4 hidden test | 75.7 | 74.4 |
| dev v2 scanned, a number hidden | 68.0 | 71.6 |
| dev v2 scanned, numbers shown | 35.3 | 48.8 |
| dev v2 scanned, no tuplets | 51.2 | 73.6 |
| probe 1, labelled minus made plain (mean) | 0.013 | 0.001 |

The preference margin on its own pairs reached 5.4, yet probe 1 barely moved: it learned to prefer
the ratio, not to refuse closing an overfull bar, and it now puts ratios where there are none (plain
bars -22). Not adopted. The control itself is the stronger finding: 1,500 steps on hidden-group crops
alone lift hidden bars (dev 71.6) at a cost on plain bars (73.6 vs 78.9 for the 10k fine-tunes); a mix is the obvious next
step.


**Onsets, seed 1** (`ft_l_onsets_10k_seed1`): spec 4 hidden test 64.8 (seed 0 66.2; controls 67.3 /
65.2); dev v2 scanned, a number hidden 42.0 (seed 0 58.4; controls 45.7 / 49.3), shown 37.5, no
tuplets 77.4; dev SER 0.0855. Seed 0's dev gain was noise: onset tokens do not help. Not adopted.

**Stage 2 on columns, not positions** (`run_columns_alone25`: `--columns --staff-alone 0.25`, 24
epochs, tuplets ×5). Each event gets its column, its onset's rank among the bar's onsets across all
staves (what stands in line, never how far apart); x and the bar's width are blanked; a grace note
takes the column of the note it precedes. A quarter of the two-staff training bars also appear as
one staff alone. The counting check: 1,094 test staves that are one line of notes with a tuplet,
and the same lines made plain (ratio gone, onsets the sums of the written values, the meter
stretched to their total; values, beams, pitches unchanged): a model that adds up calls them plain.

| epoch 24 | bars right | called a tuplet |
|---|---|---|
| full bars with a tuplet | 89.0 | 100.0 |
| full bars without | 97.4 | 0.9 |
| staves alone with a tuplet | 73.3 | 97.2 |
| lines with a tuplet, as written | 88.9 | 98.9 |
| the same lines made plain | 29.7 | 54.9 |

Columns beat exact positions (89.0 / 97.4 vs 82.6 / 96.4): on gold symbols, what stands in line
plus the written values is enough. But it does not count: made plain, it still calls a tuplet 55%
of the time (about 52-64% from epoch 2 on, never trending down). 910 of the 1,094 stretched meters
are common in training (9/8, 5/4, 3/2, 7/8...), so odd meters do not explain it; it knows tuplets
by their look (values, beams). In real scores look and count always agree, so nothing asks it to
prefer the count. Next: synthetic bars where the look predicts nothing, and masked values.

**Deeper encoder, seed 1** (`ft_l_encoder4_10k_seed1`): spec 4 hidden test 65.9 (seed 0 66.1;
controls 67.3 / 65.2); dev v2 scanned, a number hidden 44.8 (seed 0 41.1; controls 45.7 / 49.3),
shown 47.8, no tuplets 79.5; dev SER 0.0745. Two seeds, no gain: not adopted at 10k steps.

**Is the made-plain check testing the weak half?** (`diag_counting.py` on `run_columns_alone25`.) The
worry: made plain, a tuplet reading leaves the bar short, and short bars might be common in training.
They are not: of the training staves alone, 540,473 fill their bar, 6,758 end short (1.2%), 882 run over,
12,728 are whole-bar rests. The reverse check, 3,777 real plain one-line staves with a beamed group of 3
or 6 equal notes, that group made a tuplet (3in2, 6in4) and the meter shrunk to fit, so a plain reading
overfills: as written, 95.6% right and 2.1% called a tuplet; made a tuplet, 10.9% right and 67.9% called
a tuplet. Of the made-plain lines, the model's own reading ends short of the meter in 557 of 1,094 (full
in 526). So it does not count in either direction: an overfull reading moves it more (68% vs 2%) than a
short one (55% vs 99% the other way round), but neither decides it.

**Synthetic bars + masks** (`run_columns_synth_mask2`: as `run_columns_alone25` plus 300,000 bars from
`stage2_synthetic.py`, where a beamed group of 3 or 6 equal notes is plain or a tuplet 50/50 and looks
the same, and `--mask 0.3`; saved every epoch; the reverse check in every epoch's report). Masks
alone (`run_columns_mask`) do not help: made plain, called a tuplet 53-65% from epoch 3 to 12.
Epoch 2 of the synthetic run: made plain called a tuplet 40.5%; reverse check called a tuplet 79.0%
(the column run 67.9% after 24 epochs) but only 19.4% right. Where it goes wrong (`diag_reverse.py`,
epoch 2, 3,777 lines): ratios and onsets all right 734; the group's ratio right but onsets wrong 592;
the group plus other notes called tuplets 802; no tuplet at all 794; part of the group 587. Its onsets
are not the sum of its own readings: with the triplet right in a 7/8 line, the notes after it are put
half a beat late, where they stood before the group was made a tuplet. It places onsets by pattern,
not by a running sum.

Synthetic run, epochs 3-4: made plain called a tuplet 54.4%, 64.4% (rising again); reverse check 23.0%,
18.2% right. Not counting by itself; the run continues (16 epochs) for its checkpoints.

**Counting by arithmetic** (`decode_counting.py`, no training). The network gives each event's ratio
probabilities only; for a choice of ratios each event's length is exact, each column starts where the
earliest still-sounding event ends, and a choice is consistent when every event ends on a column or the
barline and the bar fills. The most probable consistent choice is searched (a beam group shares a ratio).
The model's own reading is kept where it says "other" anywhere, where there is a whole-bar rest, and
where the counted reading is less probable than its own by more than a margin. The count cannot express
20% of real tuplet bars (145 rarer ratios, 61 whole-bar rests, 59 with a voice falling silent, 31 whose
consistent onsets differ from the truth); for plain bars 265 of 28,572 are not expressible.

| bars right | model alone | margin 3 | margin 10 | no margin |
|---|---|---|---|---|
| column model (`run_columns_alone25`): full bars with a tuplet | 89.0 | 88.7 | 88.7 | 83.8 |
| full bars without | 97.4 | 99.1 | 99.2 | 99.1 |
| made-plain lines | 29.7 | 50.7 | 58.9 | 99.2 |
| reverse check (group made a tuplet) | 10.9 | 37.3 | 51.7 | 68.8 |
| synthetic run epoch 4: full bars with a tuplet | 66.6 | 73.3 | 74.7 | 71.2 |
| full bars without | 93.3 | 98.1 | 98.6 | 98.7 |
| made-plain lines | 22.6 | 49.4 | 68.9 | 99.5 |
| reverse check | 18.2 | 48.2 | 66.1 | 83.6 |

With no margin the counterfactuals are nearly solved (the count decides), and the synthetic run's
probabilities rank the right reading higher than the column model's (reverse check 83.6 vs 68.8) even
though its first choice does not count. The cost is on real tuplet bars the count cannot express: with
no margin the search forces them into a wrong consistent reading (89.0 → 83.8). Next: make the count
express voices falling silent and the rarer ratios, so no margin is needed.

**Clock variants, quick reads** (the night queue's last step, done 14:40): spec 4 hidden test / dev v2
scanned a number hidden / shown / no tuplets: `ft_l_clock_w3_10k` 69.3 / 55.5 / 42.8 / 78.4;
`ft_l_clock_often_10k` 71.5 / 57.3 / 45.9 / 79.3; `ft_l_clock_30k` 69.3 / 51.8 / 46.6 / 80.7 (control
`ft_l_hidden_often_10k` 71.2 / 49.1 / 45.6 / 78.9). Dev hidden moves by up to 16 points between seeds of
one recipe (onsets: 58.4 and 42.0), so none of these differ from the control beyond noise.

Gold onsets snapped (`train_stage2.snapped`, at load): sources that keep tuplet notes' lengths in whole
ticks drift (481/480 for 1, 341/1024 for 1/3), 8% of test tuplet bars; each onset within 1/100 of a
quarter of a fraction with denominator <= 48 is that fraction (2,075 test, 19,321 training onsets).

Synthetic run, epoch 16 (`run_columns_synth_mask2`): model alone, tuplet bars 81.1, plain 97.6; made
plain called a tuplet 53.0%. Counted, no margin: tuplet bars 81.0, made plain 99.3, reverse check 73.2
(epoch 4: 83.6). Its ranking got worse as it trained on; it does not beat the column model on real bars.

**The rule against the count** (`rule_baseline.py`: imply_tuplets' rule on the same gold bars, per staff
that is one line; ratios read as plain, beamed groups of exactly 3/5/6 equal notes made tuplets where the
staff overfills and that fills it exactly):

| bars right | rule, unguarded | rule, guarded (needs a voice that fills) | count, column model |
|---|---|---|---|
| made-plain lines | 100.0 | 100.0 | 99.2 |
| plain lines with a group | 99.4 | 99.4 | 99.4 |
| reverse check | 64.2 | 0.0 | 68.8 (75.0 after the fixes below) |
| real lines with a tuplet | 61.7 | 0.0 | 88.8 |
| real full bars with a tuplet | 35.5 | 29.9 | 84.7 (83.6 strict after the fixes) |

On the constructed checks the rule matches the count: clean input makes the arithmetic easy, and the
count's 99% there is mostly the input. On real tuplets the count wins by 25-50 points: the rule cannot
see quarter-and-eighth triplets, other beamings, or a staff with more than one line, and its guard
stops it on any staff alone. (On full bars the rule is understated: stage 2 has no voices, so 542 tuplet
bars have a staff it cannot split; imply_tuplets gets voices from the end-to-end output.)

**What the count still gets wrong** (`decode_failures.py`, column model, no margin). First version, real
tuplet bars: 73.2% right; not expressible: rarer ratios 9.2%, a beam group mixing a tuplet with plain
notes 8.8% (the search gave a beam one ratio), whole-bar rests 4.0%, a voice falling silent 3.8%; a
consistent wrong reading only 0.5%. Fixed: a beam group splits where the model's own first choice turns
between tuplet and none; a whole-bar rest lasts the bar; ratios of equal length (two 3in2, one 6in4)
score as the same rhythm. After: **83.6%** right; left: rarer ratios 10.2% (the wide-ratio run trains
for them), a voice falling silent 4.2%, too many events 0.7%, a consistent wrong reading 1.1%. Reverse
check 74.9%; 22.5% put the tuplet on another group that fits as well (often two identical groups: the
check's truth is the first, arbitrarily).

**The count on noisy symbols** (`decode_noisy.py`; every test tuplet bar and 5,000 plain ones).
A. Unsure values: one note's written value (or one beamed group's) hidden; the masks-only run's value
output proposes values (its 4 likeliest) and the search reads value and ratio together.

| bars right | model alone | margin 3 | no margin |
|---|---|---|---|
| one note hidden, tuplet bars | 75.3 | 82.3 | 83.3 |
| one note hidden, plain bars | 90.5 | 96.3 | 96.8 |
| a group hidden, tuplet bars | 79.4 | 86.9 | 87.7 |
| a group hidden, plain bars | 94.0 | 98.0 | 98.6 |

The count resolves an unsure value well: +5 to +8 points.
B. Misread values: in 4,758 plain bars one note's value doubled or halved, shown as certain (column
model). With no margin the count makes a tuplet to fit in 14.3% (margin 3: 2.9%; margin 10: 5.5%); the
model alone calls a tuplet in 9.2% (about 1% on clean bars). 24% of misread bars still pass the count
without a tuplet: a voice may end short of the barline where it ends on a column (silent voices), so a
halved last note goes unnoticed. A confident misread is the count's danger: with no margin it turns
one wrong value into a wrong tuplet one bar in seven.

**The count on the end-to-end model's readings** (`count_readings.py`; spec 4's hidden-tuplet test,
`ft_l_hidden_often_10k`'s readings; stage 2 = the column model). Each bar of a reading taken apart into
stage-2 events, columns from the reading's own onsets; the meter from the label (80% of the crops show
none; guessed from the reading, a wrong length let the count make whole bars triplets). First version:
every bar searched; it broke more than it mended (28 right bars made wrong, 12 wrong made right): 3in2
written as 6in4 (same rhythm, but scored literally: now kept as read), and readings that already added
up replaced by another that fits as well (five unbeamed quarters, any three a triplet: stage 2 does not
see the reading's brackets). Now a bar is searched only where the reading does not add up.

| bars right (clean crops) | reading (imply_tuplets as scored) | counted, no margin | margin 10 | margin 3 |
|---|---|---|---|---|
| tuplet, number hidden (39 pieces) | 71.2 | 72.3 | 72.2 | 71.0 |
| chord of 3+ (51) | 79.0 | 77.1 | 78.2 | 79.0 |
| two voices on a staff (23) | 53.9 | 54.3 | 53.9 | 53.9 |

Of 2,282 bars, 1,801 add up as read, 319 cannot be made to (a value misread, a note missed: the count
has nothing to choose), 162 are changed. Within noise of the reading with imply_tuplets. What remains
breaking right bars is the guard's case: a reading with extra notes in both hands, made to fit by
making both hands triplets. The count pays on clean symbols and on unsure ones; on the end-to-end
model's output its errors are mostly not "a tuplet read plain where one fits".

Why bars of the readings found no consistent reading (`unfixable_bars.py`, against the label's bar of
the same index): first, two faults of the conversion, fixed: a whole-bar rest has no length token, so
the parser's clock stayed put and the voice after it started a bar early; hidden notes and rests
(print-object:no) were counted as drawn (stage 2's gold leaves them out). Then, of 149 unfixable bars:
the reading's values right but its columns not the label's 58% (a triplet read plain puts the hands out
of step, and the columns come from the reading's onsets), the label's own bar fails the count 17%, a
note missed or extra 15%, a voice missing or extra 8%, a value or dot 1%. So where the whole bar finds
no reading, each staff is now counted alone (within a staff the order holds). No consistent reading:
301 → 138 bars; spec 4 hidden test, clean, `ft_l_hidden_often_10k`: tuplet with a hidden number 71.2 →
**74.8** (no margin; 72.4 at margin 10), two voices 53.9 → 54.9, chord of 3+ 79.0 → 78.0. Over more
models and OLiMPiC dev v2 next (`eval_count.sh`).

**The count over four models' readings** (`eval_count.sh`, column model as stage 2, staff-by-staff
fallback). Spec 4 hidden test, clean crops, tuplet with a hidden number (cause_bars applies imply_tuplets
to every reading; "count" is count then imply_tuplets):

| readings | as scored | count, margin 10 | count, no margin |
|---|---|---|---|
| ft_l_hidden_often_10k | 71.2 | 72.4 | 74.8 |
| ft_l_joined_10k | 69.7 | 72.5 | 74.7 |
| ft_l_control_10k | 67.3 | 68.7 | 66.9 |
| l_system_100k | 67.5 | 69.3 | 69.4 |

OLiMPiC dev v2, scanned (tuplet_bars.py applies no rule; bars right: number hidden 440 / numbers shown
320 / no tuplets 4,654):

| readings | raw | imply_tuplets | count then imply_tuplets |
|---|---|---|---|
| ft_l_hidden_often_10k | 49.1 / 45.6 / 78.9 | 50.7 / 47.5 / 79.2 | 51.8 / 46.9 / 78.9 |
| ft_l_joined_10k | 55.9 / 47.2 / 79.0 | 57.7 / 50.3 / 79.2 | 59.1 / 49.4 / 78.9 |
| ft_l_control_10k | 45.7 / 48.1 / 79.2 | 46.6 / 51.6 / 79.3 | 48.4 / 50.6 / 78.9 |
| l_system_100k | 53.0 / 45.9 / 79.9 | 54.3 / 49.4 / 80.0 | 57.0 / 48.8 / 79.6 |

Over imply_tuplets alone, the count adds +1.1 to +2.7 on hidden-number bars (about 8 bars a model) and
loses 0.6-1.0 on shown-number bars and 0.3-0.4 on plain bars (about 16 bars a model: a plain bar that
does not add up for another reason is made to fit with a tuplet). Net about even on dev v2; not adopted
as a repair after the end-to-end model. Where it pays is symbols with honest uncertainty (above: +5 to
+8 points), so it belongs behind a stage 1 that gives value probabilities, not behind committed readings.

**Every common ratio a class** (`run_columns_synth_wide`: columns, staves alone 0.25, 300,000 synthetic
bars, snapped onsets, no masks, 16 epochs; ratio classes from the training bars, each in 100 or more:
2in3 3in2 4in3 5in3 5in4 6in4 7in4 7in6 7in8 8in6 9in6 9in8, and other). Model alone: tuplet bars 83.0,
plain 97.9. Counted (`decode_counting.py`):

| bars right | model alone | margin 3 | no margin |
|---|---|---|---|
| full bars with a tuplet | 83.0 | 87.3 | 87.6 |
| full bars without | 97.9 | 99.3 | 99.3 |
| lines with a tuplet | 88.6 | 95.8 | 96.6 |
| made-plain lines | 44.1 | 67.4 | 87.9 |
| reverse check | 24.7 | 48.7 | 68.0 |

Real tuplet bars counted: 86.7% right (`decode_failures.py`), the best yet on gold symbols; ratios outside
the classes 10.2% → 1.5%. What is left: a voice falling silent or a short bar 6.3%, a consistent wrong
reading 3.6%, no reading found 1.3%, too many events 0.7%. More classes also make more wrong readings
fit: made-plain lines counted 99.2 → 87.9 (another ratio fits the stretched meter as well).

**The end-to-end model's own value probabilities as stage 1** (`read_with_probs.py`: the readings as
saved, identical, plus each duration token's probabilities over the written values from one more pass of
the decoder over its own reading; `count_readings.py --unsure P`: a note below P is unsure and its value
searched too). The model is sure of nearly everything: of 22,298 durations on spec 4's clean crops 0.46%
have their top value below 0.9 and 1.7% below 0.99; of 101,046 on dev v2's scans 1.2% and 3.3%. Spec 4,
clean, `ft_l_hidden_often_10k`, wide-ratio stage 2: the search changes a value in 4 bars (P 0.9) or 14
(P 0.99), and the scores do not move (hidden number 71.9 either way, against 71.2 as scored). Its errors
are not where it is unsure: the softmax does not carry the uncertainty the count needs. (Also: on these
readings the wide-ratio stage 2 does worse than the column model: hidden number 71.9 vs 74.8, two voices
50.1 vs 54.9.)
Dev v2 scans, `ft_l_hidden_often_10k` (count then imply_tuplets; bars right, number hidden / shown / no
tuplets; imply_tuplets alone 50.7 / 47.5 / 79.2): column stage 2, ratios only 51.8 / 46.9 / 78.9, values
searched below 0.99 (a value changed in 93 bars) 51.8 / 47.2 / 79.1; wide-ratio stage 2 51.4 / 47.5 /
78.5 and 51.4 / 47.8 / 78.7. The value search wins back a little of what the count cost on plain and
shown bars; net, about even with imply_tuplets alone. The end-to-end model as stage 1 does not give the
count what it needs: its value probabilities are sure where it is wrong.

**Wide ratios without the synthetic bars** (`run_columns_wide`, as `run_columns_synth_wide` less the
300,000 synthetic bars). Model alone: tuplet bars 87.2 (with synthetic 83.0), plain 96.7 (97.9). Counted,
margin 3 / no margin: tuplet bars 89.4 / 89.4 (87.3 / 87.6), plain 99.2 / 99.2 (99.3 / 99.3); made-plain
lines 51.1 / 73.4 (67.4 / 87.9); reverse check 38.8 / 65.9 (48.7 / 68.0). Real tuplet bars counted
88.3% right (86.7%): the best on real bars. The synthetic bars help only the constructed checks, where a
group's look is made to mislead; on real bars they cost 1.5-4 points. Not kept.

**Is the end-to-end model's confidence honest?** (`confidence_check.py`: each duration token of a reading
right or wrong by the token alignment to the label, against its probability renormalized over the
durations.) Correcting the line above ("sure where it is wrong"), which was inferred, not measured:

| | durations wrong | AUC | below 0.9: wrong flagged / right flagged | below 0.99 |
|---|---|---|---|---|
| spec 4, clean | 1.50% | 0.780 | 12.6% / 0.28% | 24.3% / 1.38% |
| dev v2, scans | 2.86% | 0.830 | 22.6% / 0.53% | 39.2% / 2.20% |

Partly honest: a wrong duration is much likelier to be unsure than a right one, and on scans a cut at
0.99 flags 39% of the wrong ones at a third precision. But most wrong durations (60-75%) are as sure as
the right ones, and "wrong" here is mostly structural (a note inserted or missed shifts the alignment),
which no value probability can mend. The value search found little because the flagged notes sit mostly
in bars that already add up (left as read) or that a missed note keeps from adding up.

**Do seeds disagree where a reading is wrong?** (`seed_disagreement.py`, (l)'s three seeds on dev v2's
scans; each label bar's paired bar per reading, by the scorer's alignment; judged: seed 0.)

| label bars | all three agree: seed 0 wrong | any differs: seed 0 wrong | seed 0's wrong bars flagged |
|---|---|---|---|
| no tuplets (4,654) | 6.7% of 3,636 | 62.5% of 1,018 | 72.2% |
| tuplet, number hidden (440) | 28.6% of 252 | 66.5% of 188 | 63.5% |
| tuplet, numbers shown (320) | 16.7% of 138 | 71.4% of 182 | 85.0% |

Disagreement between seeds is a far more honest flag than the softmax: it catches two thirds to five
sixths of the wrong bars, structural errors included, and a flagged bar is wrong two times in three.
Where all three agree on a hidden-number tuplet bar and are wrong (28.6%), they share the mistake.

**The count as a referee between seeds** (`count_vote.py`: (l)'s three seeds' readings; wherever their
bars differ, same bar count, by index, no label, seed 0's bar replaced by: "majority" the rhythm two
share; "count" the first that adds up, seed 0 first; "both" majority, else count). imply_tuplets applied
to every reading as scored.

| bars right | seed 0 | majority | count | count, meter from the readings |
|---|---|---|---|---|
| dev v2 scans: tuplet, number hidden (440) | 54.3 | 56.6 | **65.5** | 63.0 |
| numbers shown (320) | 49.4 | 50.0 | **51.9** | 51.9 |
| no tuplets (4,654) | 80.0 | 81.5 | **82.0** | 81.9 |
| spec 4 clean: tuplet, number hidden (39 pieces) | 67.5 | 69.7 | **71.0** | 70.8 |
| chord of 3+ (51) | 75.0 | 76.1 | **79.8** | 79.8 |
| two voices on a staff (23) | 55.0 | 55.6 | **57.7** | 58.2 |

(spec 4 degraded: 67.4 / 68.7 / 71.8 hidden; 74.3 / 74.3 / 79.9 chords.) On dev v2's scans 1,410 bars
differ between the seeds; the count takes another seed's bar in 314. Unlike the repair of one reading,
the referee gains on every class, plain bars too: it chooses among whole readings, so a misread note or
voice in one seed is mended by another's, and the count says which. With the meter from the readings
alone (no label) most of the gain stays (hidden 63.0). The best result on real scans of the day: hidden-
number tuplet bars 54.3 → 63-65.5, plain 80.0 → 82.0, at three readings' cost.

**The referee on one model's beam** (`read_beams.py`: (l) seed 0's three best readings by beam search,
width 3; `count_vote.py` on them as on the seeds; dev v2 scans, imply_tuplets applied; bars right,
number hidden / shown / no tuplets): beam's best 51.8 / 51.9 / 80.3 (greedy 54.3 / 49.4 / 80.0);
majority 54.3 / 51.2 / 79.8; **count 58.0 / 54.1 / 81.1**; the seeds' referee 65.5 / 51.9 / 82.0.
1,211 bars differ between the beam's readings; the count takes another in 147. One model's beam gives
about half the seeds' gain on hidden-number bars and most of it on plain ones; the seeds' readings
differ in more useful ways. (Close to the backtracking of 2026-11-20, a beam on overfull bars: +1.5 on
spec 4.)

**Does the decoder already know where notes stand?** (`attention_columns.py`: (l) seed 0, the label fed
in, each decoder layer's cross-attention as it writes a note's duration, summed over rows and heads;
pairs of notes in one bar on different staves; spec 4 hidden-tuplet set, 150 clean crops; 2,363 pairs
that start together, 18,752 that do not, 1,149 of them a 16th or less apart.) Weighted centre: best
layer 2, median gap 3.3 vs 10.7 encoder columns, AUC 0.80. Peak column: layer 2, median 1 vs 16, AUC
0.948; layers 3-6 put their peak on one fixed place (no position). Grouping by layer 2's peak within 1
column: 84.4% of same-onset pairs together, 1.2% of different-onset pairs together, but 5.6% of the
nearest ones (a 16th or less apart). Layer 2 locates notes, roughly; too roughly for exact columns (a bar
has many pairs, so most bars would hold a misgrouping). Columns from the page need a trained position
output; the attention says the decoder has the information to learn it.
Six readings as candidates (the three seeds, then ft_l_joined_10k, ft_l_hidden_often_10k, ft_l_control_10k;
`count_vote.py` now takes any number): dev v2 scans, count 65.5 / 52.8 / 82.2 (three seeds: 65.5 / 51.9 /
82.0); majority 56.1 / 50.9 / 81.0. More candidates add little past three: the count saturates.

**The referee on Polish dev pages** (`polish_referee.sh`: (l)'s three seeds read the 56 dev pages as
benchmark_pages.sh reads them; `referee_pages.py` referees each system (count rule, the bar in force from
the first reading's systems before it; no label); scored as benchmark_pages.sh scores ours; polish_report
with the referee as "ours" against seed 0 alone, paired over pages, 95% range from 5,000 resamples).
433 bars differ between the seeds; the count takes another seed's bar in 109.

| OMR-NED (lower is better) | two staves (49) | all (56) | referee - seed 0, all |
|---|---|---|---|
| corrected, whole-page: seed 0 / referee | 11.32 / **10.58** | 21.27 / **20.62** | -0.65 [-1.46, -0.10] |
| corrected, authors' alignment | 11.80 / 11.03 | 21.68 / 21.01 | -0.68 [-1.50, -0.13] |
| print, whole-page | 5.99 / 5.16 | 16.63 / 15.89 | -0.73 [-1.51, -0.19] |
| published, whole-page | 41.10 / 40.91 | 47.50 / 47.33 | -0.17 [-0.42, +0.03] |

The referee improves the headline (corrected, whole page) by 0.65 points, outside chance; on two-staff
pages 11.32 → 10.58 (7% fewer edits). Three-staff pages (90.9, unread) do not move. Cost: three readings
of every page. Not yet weighed against the published model or the run behind the current benchmark
numbers; nothing adopted.
Two readings (seeds 0 and 1, `polish_referee_two.sh`, the same page readings): corrected whole-page
21.27 → 20.75 (-0.52 [-1.31, -0.02]; two staves 11.32 → 10.74), print 16.63 → 16.14 (-0.49 [-1.24,
-0.01]). Two readings keep about 80% of three's gain (-0.65); with two, a bar that differs has no
majority, and the count alone decides (70 bars taken from seed 1).
Within one model (`heights_referee.py`, `polish_heights.sh`): seq_pages reads each system at two crop
heights and keeps the reading that fills its bars best; refereeing the bars between those two readings
instead (no model or reading more; the base reading reproduces the earlier run's 56 pages exactly):
291 bars differ, the count takes the other height's bar in 33; corrected whole-page 21.27 → 21.26
(-0.01 [-0.05, +0.03]), print unchanged. Two crops of one model are too alike, and best_readings already
takes the fuller one: the referee's gain needs separately trained models.

**Fine-tunes as the other readings** (`polish_referee_ft.sh`; Polish dev, corrected whole-page, against
seed 0 alone 21.27): seed 0 + ft_l_control_10k (10k steps on the base mix) 21.16 (-0.11 [-0.24, -0.01]):
too like seed 0, 29 bars taken. Seed 0 + ft_l_hidden_often_10k (10k steps with hidden tuplets often)
20.67 (-0.60 [-1.38, -0.11]), 51 bars taken; that fine-tune alone 21.09 (-0.18 [-1.04, +0.53]): the pair's
gain is the referee's, not a better model's. All three 20.65 (-0.62); three seeds 20.62, two seeds 20.75.
A fine-tune on a different mix, a few hours from seed 0, is as good a second reading as a second seed
(days of training): what matters is that the two read differently.
Another mix (`polish_referee_joined.sh`): ft_l_joined_10k alone 22.03 (+0.76 [-0.10, +1.94]: worse than
seed 0); seed 0 + it 21.08 (-0.18 [-0.44, +0.02]), 38 bars taken. Not any fine-tune on a different mix:
the hidden-tuplet one pairs well (-0.60), the joined-bars one barely (-0.18), the base-mix one barely
(-0.11). A second reading has to be about as good as the first and wrong in other places; which fine-tune
does that is found by measuring, not assumed. Seeds are the safe choice (-0.52 for two).
The cheapest hidden-tuplet model (`polish_referee_dpo.sh`: dpo_control, (l) + 1,500 steps of cross-entropy
on hidden-group crops only, about 25 minutes of training): alone 21.23 (-0.04 [-0.97, +0.74]: as good as
seed 0); seed 0 + it **20.68 (-0.59 [-1.37, -0.11])**, 92 bars taken: as good a second reading as the 10k
hidden-tuplet fine-tune (-0.60) and better than a second seed (-0.52). What pairs: a model as good as the
first, trained to lean on hidden tuplets, so it reads those bars differently. The referee's practical form:
the release model plus a 25-minute fine-tune of it, two readings of every page.
Checked on the crop sets (meter from the readings; imply_tuplets applied). Dev v2 scans, hidden / shown /
plain: seed 0 54.3 / 49.4 / 80.0; dpo_control alone 73.6 / 50.0 / 75.9; seed 0 first + dpo_control
65.0 / 52.8 / 80.4; dpo_control first + seed 0 74.8 / 52.5 / 79.0. Spec 4 clean, hidden / chord of 3+ /
two voices: seed 0 67.5 / 75.0 / 55.0; dpo_control alone 74.4 / 80.2 / 56.6; seed 0 first + it 73.0 / 81.1
/ 58.1. Polish dev with dpo_control first: 20.97 (-0.30 [-1.18, +0.38]) against seed 0 first's 20.68
(-0.59). The order matters: the first reading is kept wherever it adds up, so it should be the one best
on plain bars (seed 0); the hidden-tuplet model is the second reading, not the first.
The recipe again with seed 1 (`second_reading_seed1.sh`; dpo_ft.py --no-dpo --seed 1, other batches and
dropout): alone 21.19 (-0.08); seed 0 + it **20.66 (-0.61 [-1.38, -0.12])**, 91 bars taken (seed 0's run:
20.68, -0.59, 92). A recipe, not a lucky checkpoint: (l) + 1,500 steps of cross-entropy on hidden-group
crops as the second reading, refereed after the first, gives Polish dev -0.6 OMR-NED, twice.
Mutopia dev (`mutopia_referee.py`: 10 pieces, note F1 as seq_pages.py mutopia scores; seed 0 first, the
25-minute model second): 110 bars differ, the count takes the second's in 11; F1 0.873 → 0.870 (correct
notes 7,226 → 7,203; extra 360 → 373, missed 158 → 172). Slightly worse on these engraved pieces (few hidden
tuplets; where the first does not add up, the second's bar that does is not always better note by note).
Small (11 bars, 10 pieces), but not free: adopting the referee should be weighed on every benchmark set.
OLiMPiC dev pages (`olimpic_referee.sh`: layouts as benchmark_pages.sh finds them; 46 songs, note F1 as
seq_pages.py olimpic scores; seed 0 first, the 25-minute model second): 351 bars differ, the second's taken
in 49; F1 0.931 → **0.937** (correct notes 32,035 → 32,233; onset+duration errors 840 → 680). Over the
three page sets: Polish -0.6 OMR-NED (better), OLiMPiC +0.006 F1 (better), Mutopia -0.003 F1 (slightly
worse, 11 bars changed).

**One model, two readings.** Dropout left on at reading time (`dropout_reading.py`, `polish_dropout.sh`;
seed 0 read again with dropout on, refereed after its plain reading): the dropout reading alone 23.20
(+1.93 [+0.95, +3.10]: dropout makes it read worse); refereed 21.04 (-0.23 [-0.67, +0.13]), 58 bars taken
of 369 that differ. Random noise gives a weaker second reading, and a weaker one helps less: not a
substitute for a model trained to read differently. The mode token (`mode_ft.py`) runs next.
The mode token (`mode_ft.py`: (l) + 3,000 steps on masked_ft's mix, 7,395 of 22,352 crops marked with
tuplet:hidden as a start token; `mode_reading.py`, `polish_mode.sh`): read with and without the token, the
pages differ in 96 bars only (two models: 369-433); the plain reading alone 21.52 (+0.26 [-0.71, +1.10]),
refereed 21.43 (+0.16 [-0.79, +0.98]). The token barely moves the reading: the model learned it as a weak
hint, not a second way of reading. A one-model referee needs more than a start token (an adapter, or a
second set of weights); the 25-minute second model stays the recipe.

**Why printed-number tuplets fail** ((l) on OLiMPiC dev scans; `tuplet_kinds.py`'s 63 printed-number bars
read wrong, of which 34 have the ratio left out; those 34 listed and looked at, 2026-11-21 night). They
come from few pieces: 14 from 6801790, 5 from 6011095, 5 from 6656152, the rest one to three each.
- **6801790 (14 of 34): the number is not printed.** Sixteenth-note triplets opening with a rest (a
  sixteenth rest and two sixteenths); the print draws no 3 and no bracket, but the MusicXML does not say
  show-number="none", so the label (and tuplet_bars.py's "numbers shown" class, and tuplet_kinds' printed
  class) count them as printed. They are hidden tuplets: the model reads what is drawn.
- **6011095 (5): a 4 far above the staff, over a slur**, on quarter-note quadruplets (4in3, a ratio in
  357 training bars): the far, unusual placement tuplet_looks_v2 was built for, and a rare ratio.
- The rest: duplets in compound time (2in3), a sextuplet ratio on a tremolo half note (6in4), others.
So "numbers shown" on OLiMPiC overstates the printed failures: four in ten of the ratio-left-out bars
hide their number in the print. What is left is unusual placements and rare ratios, not the common
printed triplet. The class should follow the print, not the MusicXML's show-number (a gold check by eye,
as for Polish, would fix it).
**Correction (same night):** the analysis above used tuplet_kinds_olimpic.txt, which is (l)'s reading of
OLiMPiC dev v1 (labels from OpenScore's MusicXML). This fault was found and fixed on 2026-11-16/17
(TODO 1d-1h): OLiMPiC train and dev were relabelled from the scores' own MuseScore files
(`olimpic_written_v2`, `olimpic_written_dev_v2`). On dev v2 the residue is small. By eye tonight, one system
a song for the 39 songs whose MusicXML calls numbers shown (`eval/olimpic_tuplet_print.json`: 8 hide them in
print, 5 mix, 26 show), and `tuplet_bars.py --print-check` sorting bars by the print: of dev v2's 320
scanned "numbers shown" bars, 42 hide their number in print and 21 are in songs that mix; 278 stay. Re-scored
(imply_tuplets applied; shown / hidden / mixed / plain): (l) seed 0 50.0 / 54.4 / 33.3 / 80.0; the referee
with the 25-minute second reader 53.6 / 64.9 / 33.3 / 80.4; the three seeds' referee 52.9 / 65.1 / 33.3 /
82.0. The printed class is about half right either way; its failures are the unusual settings above (a
number far up a slur, rare ratios), the 2026-11-16 finding (TODO 1e). No training-label change is needed:
v2's training labels come from the same relabel (30 crops checked then).

**The second reader sharing (l)'s encoder** (`shared_encoder.sh`: dpo_ft.py --no-dpo --freeze-encoder, the
1,500-step recipe with only the decoder learning; checked: 0 of 151 encoder tensors differ from (l)'s, all
113 decoder tensors do). Polish dev, corrected whole page: alone 20.95 (-0.32 [-1.22, +0.43]); refereed after
seed 0 **20.70 (-0.57 [-1.34, -0.10])**, 87 bars taken of 243 that differ (the full fine-tune: 20.68 and
20.66, two seeds). The encoder need not change: one encoder pass a system, two decodings, the second decoder
a 1,500-step fine-tune. A LoRA adapter on that decoder would only shrink what is stored (the decoder is
about half the checkpoint); not built.

**Polish dev costs after the referee** (`cost_after_referee2.sh`; seed 0 against the referee with the
25-minute second reader, the 43 pages both scored whole, corrected gold; note_causes, ned_causes). Total edit
cost 6489 -> 5589 (-14%). By root cause, seed 0 -> refereed:
- a staff's later voice 1158 -> **593** (missing notes there 606 -> 323): nearly halved, the referee's
  main gain; tuplets 703 -> 531 (hidden-number bars 550 -> 378, printed 138 -> 138).
- unchanged: a chord's note 443 -> 428, off the staff 379 -> 391, pitch on the staff 311 -> 312, clef or
  ottava 272 -> 275, grace notes 259 -> 250, rests 252 -> 254, lengths and dots 249 -> 239.
- not note-level: 34% of the refereed cost; "whole bar replaced" 557 (30 bars) untouched, now 10.0%.
After the referee the ranking flattens: later voice 10.6%, whole bars replaced 10.0%, tuplets 9.5%, chord
notes 7.7%, off the staff 7.0%, pitch on the staff 5.6%. No single cause holds more than about a tenth.
(tuplet_kinds.py did not run: the main venv lacks Levenshtein.)

**Tuplet looks and engraver hiding, scored** (after_games.sh step 3; (l)'s recipe at 100k with the
2026-11-19 sets). Spec 4's rendered hidden-tuplet test (clean, 39 pieces; seed 0 67.5):
tuplet_looks_v2 67.4, engraver_hiding 71.0. Two voices 57.2 / 57.9 (seed 0 55.0); chords of 3+ 76.8 / 81.1
(75.0). Polish dev, corrected whole page: tuplet_looks 21.68 (+0.41 [-0.71, +1.53]), no gain.
Engraver hiding on Polish dev, corrected whole page: **20.79 (-0.47 [-1.37, +0.27])**, the best single model
so far (seed 0 21.27; the refereed pair 20.66-20.70). One seed; refereed after it: `engraver_pairs.sh`.
Refereed with engraver hiding first (`engraver_pairs.sh`, pages already read; corrected whole page):
after it the 25-minute second reader **20.32 (-0.94 [-1.83, -0.25])**, 93 bars taken of 384 that differ;
after it seed 0 20.42 (-0.85 [-1.71, -0.19]); after it both 20.38 (-0.89 [-1.77, -0.21]). The best Polish dev
number so far, and the gains add: the engraver run's own gain (-0.47) plus about what the referee gave seed 0
(-0.57 to -0.61). Next (`engraver_second.sh`, queued): a second reader made from the engraver run itself
(dpo_ft.py --no-dpo --start), the shared-encoder recipe made possible. A second seed of the engraver run is
what would make this a finding rather than one run.

**The position head, end to end** (`runs/position_2026-11-21/`; x_ft.py: (l) + 6,000 steps, x weight 10, on
pdmx_x built --note-x and as many pdmx crops). Held-out pdmx_x crops (x_check.py): median x error 0.0092 of
the crop's width, 90th percentile 0.0256; across staves, notes that start together lie a median 0.0078
apart, others 0.0625 (AUC 0.952), but at gap <= 0.004 only 37% of same-onset pairs fall together (1.9% of
others), at <= 0.01 65% (4.1%).
- **Columns from x do not work at this precision.** The count with --page-columns (after a fix, below):
  dev v2, bars that add up as read 4326 (onsets' columns) -> 458 (x, tolerance 0.004) / 1033 (0.008);
  hidden-number bars right 30.2 (onsets) -> 21.4 / 21.4; spec 4's hidden test 48.6 -> 40.8 / 43.6. A column
  split wrongly fails every bar it is in; the x must be several times sharper, or used only where it is sure.
- **The fine-tune cost the reading**: the x model's own readings on dev v2 (imply applied) 36.6 / 25.2 / 76.0
  (shown / hidden / none), (l) 49.4 / 54.3 / 80.0; spec 4's hidden test 51.4 against 67.5. Same reading code
  as outer_notes.py. Whether the position loss or the narrow mix (pdmx only, 6,000 steps) does it:
  `no_x_control.sh` (--x-weight 0), queued.
- **Fixed in passing: count_readings.py took the token before a duration as its note** (`head_at`): a voice
  token can stand between ("D4 voice:1 half"), so the first note of each voice got no x, and its pitch and
  rest features were the voice token's (not pitched, not a rest). Earlier counts on readings had that fault;
  re-run, spec 4's hidden test through the count moves 48.2 -> 48.6, dev v2 hidden 30.0 -> 30.2: negligible.

**Interleaved labels, the 10k fine-tune** (ft_l_interleaved_10k: (l) seed 0 + 10k steps at 1e-4, --canonical-gaps
--interleaved; Vast). Polish dev, corrected whole page: **24.23 (+2.97 [+1.99, +4.03])**, clearly worse.
Quick evals (dev v2 scanned, quick_evals' classes): printed 40.3% of 590, hidden 54.7% of 170, none 72.4%.
No conversion faults found in the read log; page 003's first bar reads the same notes as seed 0 (nine eighths
in 3/4, likely hidden triplets), the backup now the voice's read length (canonical gaps) where seed 0 writes
the bar's. Whether the cost is the interleaving or canonical gaps alone (which (l) never trained with) waits
on the control ft_l_canonical_10k (relaunched twice: two hosts gave no SSH in 30 minutes; third host
running from 01:58). The 100k from-scratch run (step 30,800 at 01:59) is the fairer test.

**Plain-tuplets first reader** (after_games.sh step 4: mode_ft.py --drop-marked, 3,000 steps on unmarked
crops only). Polish dev corrected whole page: alone 22.04 (+0.77 [+0.30, +1.35]); refereed with dpo_control
21.08 (-0.19 [-1.05, +0.41]), worse than seed 0 first (20.68). Not adopted.

**Mutopia's 11 refereed bars, and a guard** (mutopia_referee2/work/*/readings.json, the release first and
dpo_control second; F1 0.873 alone, 0.870 refereed). The changed bars by eye:
- vase (4): every voice fills the bar (12 beats of 12; 8 of 8), but a backup amount is misread (14 beats
  back in a 12-beat bar, 6 in an 8-beat one), which puts the left hand's onsets out of step, so the count
  fails the bar. The second reading "adds up" by making every note a hidden triplet (6in4, 3in2): wrong.
- jeanne (1): the second reading read another time signature (3/4 for 2/4) and its bar was taken.
- Traviata (6): tremolo bars (2in1 halves) and repeated-chord figures where the first's voices overfill.
**Guard (count_vote.voices_fill, refereed(..., keep_filled=True), referee_pages.py --keep-filled):** the
first's bar counts as adding up where each of its voices with notes fills the bar. A hidden triplet read
plain overfills its voice, so the referee's real cases are untouched. Mutopia (`mutopia_rereferee.py`,
offline from the kept readings): **0.870 -> 0.874** (first alone 0.873), 20 bars kept, 7 still taken.
Polish dev (`keep_filled_polish.sh`): seed 0 + dpo_control 20.68 -> 20.68; engraver + dpo_control 20.32 ->
20.32 (-0.95 [-1.84, -0.25]); 13 bars kept in each. Free on Polish, fixes Mutopia: adopt with the referee.
Misread backups with filling voices are rare on Polish (17 of 1,231 seed-0 bars fill but fail the count),
so repairing the backup itself is not worth building yet.

**A second reader made from the engraver run** (`engraver_second.sh`: dpo_ft.py --no-dpo --start
l_system_engraver_hiding_100k, 1,500 steps). Refereed after the engraver run: **20.58 (-0.69 [-1.58, -0.00])**,
262 bars differ, 67 taken; with dpo_control as a third reader 20.33 (-0.94). The (l)-made second reader
does better after the engraver run (20.32; 384 bars differ, 93 taken): readers from different trainings
disagree more, and the referee has more to choose from. The best recipe tonight is the engraver run first,
dpo_control second, with keep_filled (20.32); it needs two encoders (the two come from different runs).

**What the position fine-tune cost, split** (`no_x_control.sh`: x_ft.py --x-weight 0, the same 6,000 steps and
mix; quick_evals.sh for both). Dev v2 scanned, shown / hidden / none (no imply), and spec 4's hidden test:
| | dev v2 shown | dev v2 hidden | dev v2 none | spec 4 hidden |
|---|---|---|---|---|
| (l) seed 0 | 45.9 | 53.0 | 79.9 | 67.5 |
| same fine-tune, no x loss | 41.6 | 34.8 | 77.4 | 65.2 |
| with the x loss (weight 10) | 30.3 | 22.5 | 76.0 | 51.4 |
Both halves cost: the narrow mix (pdmx only, rendered) loses the scans' hidden tuplets (53.0 -> 34.8), and
the x loss on top loses more everywhere tuplets are (spec 4 65.2 -> 51.4). A position head would need (l)'s
full mix and a much smaller weight, or a head on a frozen decoder (reading untouched); and columns from x
need several times its present precision (above). Parked.

**Interleaved against its control, quick evals** (ft_l_canonical_10k: the same 10k fine-tune with canonical
gaps only). Dev v2 scanned shown / hidden / none: canonical 52.2 / 44.8 / 80.4, interleaved 35.0 / 49.8 /
72.4 (seed 0 45.9 / 53.0 / 79.9). Spec 4 hidden test: canonical 55.5, interleaved 36.8 (two voices 53.2 vs
32.1). The interleaving itself costs most of it, not canonical gaps; Polish for the control is being read.
Polish dev for the control: ft_l_canonical_10k **21.95 (+0.68 [-0.17, +1.74])**, interleaved 24.23 (+2.97).
Canonical gaps alone cost a little in a 10k fine-tune (or the fine-tune does); interleaving costs about 2.3
more. As a fine-tune of (l), interleaving is a clear loss; the from-scratch 100k run decides whether a model
that never learned the other order does better.

**keep_filled on OLiMPiC dev pages, and the engraver run first** (`olimpic_keep_filled.sh`; note F1, 46 songs).
Seed 0 first: alone 0.931, refereed 0.937, with keep_filled 0.937 (P 0.940 -> 0.941; 17 bars kept, 42 taken
instead of 49). Engraver run first: alone 0.930, refereed **0.940**, with keep_filled 0.940 (P 0.942 -> 0.943;
27 kept, 78 taken). The guard is neutral to slightly positive on OLiMPiC, free on Polish, fixes Mutopia.
Mutopia (`mutopia_referee.py` + `mutopia_rereferee.py`, engraver run first, dpo_control second): alone 0.872,
refereed 0.868 (9 bars taken), with keep_filled **0.872** (13 kept, 5 taken). Same picture as seed 0 first:
the guard removes the referee's Mutopia loss; Mutopia neither gains nor loses from the referee then.

**Interleaved labels from scratch** (l_interleaved_100k: (l)'s settings, 100k steps, --canonical-gaps
--interleaved; Vast). Polish dev corrected whole page **22.12 (+0.85 [-0.21, +1.85])**. Dev v2 scanned shown /
hidden / none 50.6 / 51.6 / 77.8 (seed 0 45.9 / 53.0 / 79.9); spec 4's hidden test 51.4 (seed 0 67.5), two
voices 50.7 (55.0). Better than the fine-tune (24.23) but not better than (l): printed tuplets a little up,
hidden ones and two-voice bars down. Time order does not help the model count; not adopted. One seed.

## Why what works works, and why the rest failed (2026-11-22)

Scripts in `runs/analysis_2026-11-22/`: `edits.sh` (ned_costs.py --whole-page on corrected gold for 19 page
readings; all 49 two- and three-staff pages scored, none timed out, so totals are above the 43-page figures of
"Polish dev costs after the referee", which used print gold); `ledger.py` (the referee bar by bar against the
gold); `sweep.sh` (the ledger for 13 reader pairs); `causes/` (note_causes for each run, `table*.txt`).
`count_vote.decisions` (new) returns the referee's per-bar choices; `refereed` is built on it (pages
reproduced byte for byte).

**The referee, bar by bar** (seed 0 first, dpo_control second, keep_filled; 46 pages whose bars line up with
the gold's). 238 bars differ; the rule takes 52: the second better in 33, worse in 3, even in 16. Gain 812
cost units (6.3% of seed 0's cost); the refereed pages' own cost falls by 856, so the ledger is sound. A
perfect chooser between the two readings would gain 1,622: the rule gets half.
- **What it fixes is hidden tuplets, including those inside a staff's later voice.** In 22 of the 33 helpful
  swaps the second's bar has more tuplet ratios; they hold 704 of the 856 gained. In no helpful swap does
  the second read a voice the first dropped. The "later voice" cost the referee halved last night is
  mostly accompaniment triplets in an inner voice read plain: the scorer charges them as notes at other
  onsets in a 2+ voice staff, and note_causes files them under the voice.
- **What it leaves:** kept bars where the second was better hold 810 units: 353 where neither adds up, 329
  where both do, 84 where only the first does. Taking the second where both add up and it has more ratios
  would add 136 (19 bars; 50 lost the other way); where neither adds up the same choice loses 234. A
  candidate rule, to be checked off Polish before trusting.
- **Specialization, not disagreement.** The sweep over 13 pairs (seed 0 first): second readers fine-tuned on
  hidden-group crops (dpo_control and its seed 1, the frozen-encoder one, hidden_often) gain 812-907 with
  1-5 harmful swaps; whole independent models (seeds 1, 2) disagree on more bars (302-322 against 190-238)
  but gain 747-750 with 8-14 harmful; fine-tunes without hidden crops gain little (control 121, joined 244,
  dropout 354, its swaps 45% harmful). The engraver run's own second reader gains 243: it adds little the
  engraver run does not already read. The good second readers over-propose tuplets (dpo_control writes 1,967
  ratio tokens and 539 hidden groups on Polish, seed 0 1,084 and 246); the count filters them.
- seed 0 first, the engraver run second (largest ledger gain, 919): Polish 20.61 (-0.65 [-1.45, -0.12]),
  between seed 0 + dpo_control (20.68) and the engraver run + dpo_control (20.32).

**The engraver run's gain against seed noise.** Polish dev alone, corrected whole page: seed 0 21.27, seed 1
21.19, seed 2 **21.09** (newly scored; -0.18 [-0.84, +0.40]); the engraver run 20.79. Total edit cost: seeds
14,170 / 14,344 / 13,737, the engraver run 13,693. By cause, seed 0 is the worst seed on a staff's later voice
(2,904 against 2,642 and 2,492); the engraver run's 2,405 is just below the seeds; its tuplets 764 against 880-1,046;
grace notes 198 (seeds 203-369). Clef or ottava, rests, lengths are within the seeds' range. The engraver run
is 0.30 below the best seed: likely real, small, and one run. The comparison against seed 0 alone (-0.47)
overstates it because seed 0 is the worst of the three seeds.

**Interleaving loses on pitch, not counting.** (l_interleaved_100k against the seeds, cost by cause): pitch on
the staff 1,011 (seeds 504-641), off the staff 1,022 (612-781), chord notes 1,706 (1,412-1,605), lengths 455
(259-313); tuplets 1,310 (880-1,046). Later voice 2,598 is within the seeds. The pitch errors are not clef
confusions (a 12-step shift: 13 against 8-16) but one-step misreads: 191 against 88-142. Time order puts
another voice's note between a voice's consecutive notes, so the decoder loses its strongest pitch cue,
the step to the previous note of the same line. A guess that fits; not tested further.

**The position head's error is the encoder's grain** (`x_errors.py` on 119 held-out crops). The drawn x is a
perfect target: notes that start together on different staves are within 0.002 of the width in 95.5% of
pairs, others in 0.0%. The head is biased right by about +0.005 for every kind (grace notes +0.012), which
cancels between two notes; what is left is noise of the size of one encoder column: memory is 16 rows by
width/16 columns, so a column is 16 px, 0.0092 of a 1,742 px crop, against the head's median error 0.0087 and
the same-onset median gap 0.0078. The decoder state can say which column a note is in, not where in it.
Columns from x need a finer signal: an x interpolated from the decoder's attention over columns, or a
higher-resolution CNN map. (`x_check.py` keyed heads on the token before the duration, as count_readings
did: it dropped each voice's first note from the pair statistics, no wrong pairs; x_errors.py does it right.)

**Tuplet looks: the test has too few of its cases to say.** The far-number-over-a-slur song 6011095 on dev v2
scans: tuplet bars right, seeds 10 / 15 / 8 of 30, looks 14. Its false tuplets on Polish (279 cost) are above
the seeds (27-185) but the seeds alone span 7 times. A real test needs a set built of the looks it was made
for; the null result says nothing either way.

**The plain-tuplets first reader stopped marking groups hidden.** On Polish it writes 2 hidden groups (seed 0
246) and 653 ratio tokens (1,084): trained on unmarked crops only, it learned that a tuplet's number shows,
and it reads fewer tuplets at all. Tuplets cost 1,202 (seeds 880-1,046), later voice 3,272 (2,492-2,904). As a
first reader it leaves every hidden group to the referee, which takes only bars that add up.

**What follows.** The referee is a hidden-tuplet filter: a reader that proposes tuplets freely plus the count
to reject the ones that do not add up. Its headroom is in choosing (half of a perfect chooser's gain is
left), more than in more readers. The position head needs sub-column resolution before columns from the
page can work. The engraver run needs its second seed. Interleaving's pitch loss argues against time order
unless the decoder can see each voice's previous note.

## Interleaving and the position head, tested (2026-11-22, day)

**Correction to "The position head's error is the encoder's grain" (above): it is not.** A pointer head on the
frozen reader (`runs/position_2026-11-21/pointer_x.py`: the decoder state as a query over the memory picks a
16 px column, an MLP gives the offset within it; 4,000 steps, only the head learns) reads x from the memory
alone as well as with the CNN stem's 4 px map added. Held-out pdmx_x crops:
| | linear head on the decoder (x_ft) | pointer, memory | pointer, memory + 4 px map |
|---|---|---|---|
| median x error (share of the width) | 0.0087 | 0.0007 | 0.0003 |
| column right | | 71.9% | 71.3% |
| same-onset pairs across staves within 0.002 / 0.004 | 16.6% / 35.1% | 82.8% / 85.3% | 82.6% / 84.0% |
| other pairs within 0.002 | 0.7% | 4.0% | 4.4% |
The memory knows where a note stands within its column; the decoder's state did not pass it on (a linear
readout of one vector, trained with the reading). Where the pointer picks the right column it is near exact;
the remaining failures are wrong columns (28%; the column loss was still falling at 4,000 steps), which also
put 4% of other-onset pairs together. The reader is untouched, so the reading cost of x_ft is gone.
Next (`pointer_count.sh`): the count with these columns on (l)'s own readings, and a 12,000-step run.

**Interleaving: the pitch hypothesis does not hold.** (`runs/analysis_2026-11-22/interleave_context.py`: each
note of OLiMPiC dev v2's label bars placed in the interleaved order, read by each run.) On scans, notes with one
other lane's element before them: read right 86.4% (seed 0), 85.7% (seed 1), **88.8% (l_interleaved_100k)**,
88.4% (canonical fine-tune); one step off 0.64 / 0.94 / 0.54 / 0.49%. Every run finds notes far from their
lane's last element harder (dense inner voices), interleaved or not; no extra cost from being pulled apart. By
crop length, interleaved reads notes better than seed 0 in every bucket (over 400 tokens 85.2% against 80.6%).
On spec 4's hidden test counted by bar (not by piece as cause_bars.py does): right 44.9% seed 0, 51.6% seed 1,
43.2% canonical fine-tune, 41.1% l_interleaved_100k, 29.9% the interleaved fine-tune: from scratch interleaving
is within the seeds on hidden tuplets; its failures are, like the canonical control's, tuplets left out with
notes at other onsets. OLiMPiC dev pages (note F1, `olimpic_referee.py`): l_interleaved_100k alone 0.928 (seed 0
0.931, the engraver run 0.930), refereed after it 0.940. So the page reader is not at fault and interleaving is
at par off Polish. **What is left is Polish only**: 22.12 against the seeds' 21.09-21.27, with one-step pitch
misreads (191 against 88-142; spread over pages, 27 of them in runs of 3+ in one voice against 0-3 for the
seeds), on plain notes (not spelling). One seed; the seeds themselves vary 1.6x in these misreads.
**Correction: the "one-step pitch misreads" on Polish are partly timing.** The measure (a deletion and an insertion at
the same onset with the same notehead, one diatonic step apart) also catches a stepwise melody displaced in time:
each note then pairs with its neighbour. Page 057, bar 5: both models read the same treble pitches (F4 A4 G4 B4 A4
C5 B4) and differ only in a backup (2.75 beats against 3); the interleaved model is charged four "one-step" notes
there. Of the interleaved model's 191 such errors, 47 fall in bars where it reads exactly seed 0's pitches (seed 0:
29 of 93). The excess concentrates in single treble notes on one-voice staves (63 against 17-23 for the seeds).
"Interleaving loses on pitch" (above) is not established; part of its Polish loss is timing that the scorer
pairs as pitch. Its Polish deficit stays unexplained; a second interleaved seed would say whether it is real.
**Interleaving: dropped (the user, 2026-11-22).** Nothing measured is attributable to the time order itself. Its
better note reading on OLiMPiC crops (88.8% against seed 0's 86.4%) the canonical-gaps fine-tune matches without
interleaving (88.4%): the gain is canonical gaps'. Hidden tuplets by bar 41.1% against its control's 43.2% and the
seeds' 44.9-51.6%; OLiMPiC pages at par; Polish worse, one seed. Aligning the hands, its other purpose, is now the
pointer head's to do. No second seed. (Corrected the same day: canonical gaps alone from scratch was already tested,
run (p) over three seeds, "Step 2: (l) and (p) over three seeds", 2026-11-17: not adopted, Polish -0.13 [-0.62, +0.36],
OLiMPiC pages +0.20; its better crop reading then, as now, did not carry to pages. Nothing open there.)
**The count with the pointer's columns** (`pointer_count.sh`; pointer_x_memory on (l)'s own greedy readings, the
reader frozen, so the readings are seed 0's; columns from x at tolerance 0.002 / 0.004 against the readings' own
onsets). Dev v2 scans: bars that add up as read 4,653 (onsets) -> 2,091 / 2,305; hidden-number bars right (imply
applied) 55.5 -> 39.1 / 39.1, printed 49.7 -> 38.1 / 39.4, plain 79.7 -> 79.6 / 79.7. Spec 4's hidden test (clean,
rendered like the pointer's training): 68.6 -> 63.1 / 64.7, bars adding up 847 -> 504 / 521. Still worse: with a
column wrong for 28% of notes, nearly every bar of 20 events holds one, and one wrong column fails the bar.
Imposing columns needs near-perfect columns; the usable form is x as evidence (the reading's own columns, a bar
flagged only where the page strongly disagrees). The 12,000-step pointer run is next.
**Pointer at 12,000 steps** (pointer_x_memory_12k): column right 78.3% (72%); x error median 0.0006, 90th percentile
**0.0030** (0.0192: most wrong columns are now the neighbour, the offset nearly making up for it); same-onset pairs
within 0.004 88.6%, other pairs 2.0% (85.3%, 4.1%); AUC 0.968.
**The page as evidence, not columns** (`page_evidence.py`, the 4,000-step pointer's readings): each bar's
cross-staff pairs the reading puts at one onset but the page draws more than 0.01 apart, or at different onsets
but within 0.002. Any such pair flags 44% of the bars that add up (wrong among them 11.5% spec 4, 18.1% dev v2,
against 4.0% / 10.0% unflagged). The share of disputed pairs as a score for "wrong though it adds up": AUC 0.68
(spec 4), 0.60 (dev v2); the top 10% are wrong at 2.6x / 1.9x the base rate. Weak with these positions; the same
with the 12k pointer is running (`pointer12k_count.sh`).
**With the 12k pointer** (`pointer12k_count.sh`): columns imposed from x at 0.004: spec 4's hidden test 67.9 (onsets
68.6; the 4k pointer 64.7), at par on rendered crops like its training; dev v2 scans, hidden-number bars 44.8 (onsets
55.5; 4k 39.1), printed 41.2 (49.7), plain 79.7 (79.7): still a loss on scans. The pointer has seen only rendered
pdmx crops (no scans carry note x), which likely explains the gap. As evidence (`page_evidence.py`): a flag on any
disputed pair marks 24% of bars that add up on spec 4 (wrong 14.2% against 5.1% unflagged), 32% on dev v2 (20.8%
against 10.7%); the share of disputed pairs as a score AUC 0.63 / 0.61. Weak; not a usable check yet.

**Continuous x or columns, and was x fed badly?** (`x_encoding_runs.sh`; stage 2 on gold symbols, 12 epochs,
--staff-alone 0.25, tuplets x5; new train_stage2.py options --x-fourier, --x-noise, --columns-from-x.) Full bars
at epoch 12, tuplet / plain right:
| x as | tuplet bars | plain bars |
|---|---|---|
| columns from the gold onsets (run_columns_alone25, exact by construction) | 85.7 | 96.1 |
| one raw scalar (run_layers4_tw5_e24, no staff-alone) | 75.0 | 94.2 |
| clean x with sines and cosines at 1-128 cycles a bar | 83.0 | 95.5 |
| x with the 12k pointer's held-out errors drawn on, sines and cosines | 60.0 | 84.6 |
| columns from that noisy x (0.016 of a bar), x blanked | 54.3 | 81.4 |
- Fed as sines and cosines, x nearly matches exact columns: "columns beat positions" was mostly the
  encoding (one scalar through a small MLP makes "equal x" hard to see), and partly that the columns were exact.
- Under the same realistic noise, continuous x beats columns made from it (+5.7 / +3.2): let the model weigh the
  page's x rather than round it into columns.
- The noise costs far more than either choice: plain bars 96 -> 85 on gold symbols. The noise is the pointer's
  errors (a share of a system's crop) times 4, an assumption of four bars a system; if anything, it should be
  checked against real bar widths before trusting the size of the drop. Precision is the bottleneck.

**The ceiling for page positions in the count** (`runs/position_2026-11-21/oracle_x.py`, `oracle_count.sh`): (l)'s
readings with each head's x taken from the label (matched in bar and staff by pitch sequence; 98.9% / 98.1% of
heads matched on spec 4 / dev v2; a bar with an unmatched head falls back to the reading's onsets: 61 and 498
bars), so the count gets perfect columns. Against the same readings' own onsets:
| | own onsets | perfect columns |
|---|---|---|
| spec 4 hidden test (clean, by piece): hidden / two voices / chords | 68.6 / 55.7 / 74.9 | 70.8 / 56.0 / 76.7 |
| dev v2 scans: shown / hidden / no tuplets (imply applied) | 49.7 / 55.5 / 79.7 | 50.0 / 55.2 / 79.7 |
Bars adding up as read: spec 4 847 -> 858, dev v2 4,653 -> 4,766. **Perfect positions add about 2 points on rendered
crops and nothing on scans.** The count is limited by the reading (notes and values read wrong), not by the
alignment of the hands; the earlier "58% of unfixable bars are misaligned" bars carry other faults as well. With
this stage 2 and this reading, sharper page positions are not worth pursuing for the count.
(Fixed in passing: train_stage2.tensors read each event's x even when blanked, which broke count_readings on
events without x; earlier counts were unaffected, every event there having one.)

## The 2026-11-22 list (afternoon)

**Engraver hiding, seed 1** launched on Vast (`l_system_engraver_hiding_seed1_100k`, $0.49/h, ~7 h; log
`runs/overnight_2026-11-14/launch_engraver_seed1_2026-11-22.log`).

**Referee arbitration rules** (count_vote.choose: count_ratios takes the adding-up reading with the most ratios,
count_fill the reading whose voices miss the bar by least where none adds up, count_ratios_fill both; all with
keep_filled, which a kept bar overrides). Polish dev corrected whole page, against seed 0 (21.27):
| rule | seed 0 + dpo_control | engraver + dpo_control |
|---|---|---|
| count | -0.59 (20.68) | -0.95 (20.32) |
| count_ratios | -0.66 | -0.94 |
| count_fill | -0.54 | -1.05 (20.22) |
| count_ratios_fill | -0.62 | -1.04 |
Mutopia (note F1; first alone 0.873 / 0.872): count 0.874 / 0.872, count_ratios 0.873 / 0.872, count_fill 0.876 /
0.873, count_ratios_fill 0.875 / 0.873. Differences of 0.1 point on Polish, inconsistent in sign between the
pairs, inside the intervals. The ledger's "more ratios" candidate (+136 units on Polish) does not survive as a
page score. OLiMPiC pending.

**Whole bars replaced, audited** (the 77 insbar/delbar edits, cost 2,069, on engraver + dpo_control's pages):
30% are pages where the gold files notes under the other hand's spine than the staff they are printed on (012,
038, 047, 058 by eye: an accompaniment printed on the treble staff stems down with the bass staff empty, filed
in the bass spine; chords printed on the bass staff with the treble staff empty, filed in the treble spine); 19%
the three-staff page 110; 9% page 023's 8va bars, an artifact of ned_costs.py, which lacks omr_ned's
--either-ottava (the headline does not charge them); 42% other pages, not yet looked at.
**Missing notes by place** (`runs/analysis_2026-11-22/ledger_audit.py`, gold notes placed by their spine's clef):
two-plus ledger lines above the staff 25.5% missing in chords and 16.8% alone, against 4.1-4.4% on the staff; below
the staff 2.6-9.3%. But page 062 (most of them) is the same convention: notes printed on the treble staff, filed in
the bass spine, so they count as high ledger notes of the bass and as missing from that part. By pitch alone
(a bass-spine note at E4 or above, a treble-spine note at A3 or below), 1,690 of 16,011 gold notes (10.6%) are
likely filed under the other staff than the one they are printed on; 16 of 49 pages exceed 15%, and they hold
5,837 of the 12,916 edit cost. A crude flag (a high left-hand note can stand on ledger lines), confirmed by eye on
4 pages. If it holds, a large part of the Polish dev cost is staff assignment that the print contradicts, which
by "the target is the print" is a gold question, not a reading one.
**Correction (same afternoon): the staff-filing "finding" is the known Corrected/Print difference.** Kern carries no
hand: each spine is a staff (no *staff or hand markers on these pages). Corrected gold keeps the source's filing,
which on these editions follows the hand or the editor rather than the print; Print gold (docs/EVALUATION_PROTOCOL.md:
"a note belongs to the staff it is drawn on") already moves such notes, e.g. page 038's accompaniment into the treble
spine as a second voice with the bass padded by invisible rests (8ryy). Our readings write the staff a note is
drawn on, Print gold's rule. The analysis scripts of 2026-11-22 (edits.sh, ledger.py, the cause tables,
ledger_audit.py, the whole-bar audit) used Corrected gold, so their staff-related costs (whole bars on 012, 038,
047, 058; "missing notes two ledger lines above the staff"; the 10.6% flag) mostly measure this known difference,
not reading errors. Cause breakdowns should use Print gold (as cost_after_referee did); the referee's headline
scores (Corrected, both sides alike) stand.

**The 2026-11-22 analyses again on Print gold** (`edits_print.sh`: ned_costs --whole-page --gold-print-fixes; the
19 readings, 49 pages, none failed). Total cost seed 0 8,080 (Corrected 14,170). By cause (`causes_print/table.txt`):
| Print gold | seed 0 | seed 1 | seed 2 | engraver | seed 0 + dpo | engraver + dpo |
|---|---|---|---|---|---|---|
| total | 8,080 | 8,694 | 7,785 | 7,552 | 7,178 | 6,756 |
| hidden-number tuplets | 550 | 506 | 512 | **288** | 378 | 261 |
| printed tuplets | 275 | 487 | 314 | 346 | 275 | 276 |
| a staff's later voice | 1,282 | 1,023 | 849 | 887 | 717 | 816 |
| a chord's note | 667 | 721 | 846 | 507 | 652 | 473 |
| pitch on / off the staff | 380 / 484 | 560 / 648 | 335 / 408 | 458 / 565 | 381 / 496 | 460 / 535 |
- **The engraver run nearly halves the hidden-tuplet cost** (288 against the seeds' 506-550), outside the seeds'
  range; the rest of its gain is within it. Its seed 1 (running) decides.
- Interleaved 100k: pitch on the staff 901 against the seeds' 335-560 on Print too (the staff filing does not
  explain its pitch loss; timing paired as pitch may still).
- Referee ledger on Print (`sweep_print.txt`): the same picture as on Corrected. Seed 0 + dpo_control: 238 bars
  differ, 52 taken (34 better, 2 worse), gain 852 of a perfect chooser's 1,685; 739 of the 896 helped are bars where
  the second has more ratios. Hidden-crop specialists 852-951 (0-5 harmful), seeds 711-841 (11-17 harmful),
  other fine-tunes 107-322.
- Audits on Print: whole-bar edits on engraver + dpo_control's pages 27 (cost 542, of which page 110's 8va passage
  382, ned_costs lacking --either-ottava), against 77 (2,069) on Corrected: "whole bars replaced" is not a reading
  cause. Missing notes two-plus ledger lines above the staff: in chords 5.3% (Corrected 25.5%), alone 12.0-13.1%
  against 4.2-5.6% on the staff: a real but small excess (61 notes on the best pages).
**Arbitration rules on OLiMPiC dev pages** (`olimpic_referee.py`, now scoring every count rule from one read and
keeping the readings in OUT/work/<song>/readings.json; note F1). Seed 0 first / the engraver run first, dpo_control
second: alone 0.931 / 0.930; count 0.937 / 0.940; count_ratios 0.937 / 0.940; **count_fill 0.939 / 0.942**;
count_ratios_fill 0.939 / 0.942. Over the three sets, count_fill (where no reading adds up, the one whose voices
miss the bar by least) improves five of six pairs (OLiMPiC +0.002 both, Mutopia +0.002 / +0.001, Polish engraver
-0.10) and costs one (Polish seed 0 +0.05): small and mostly consistent. count_ratios does nothing. Candidate
recipe: engraver run first, dpo_control second, keep_filled, count_fill: Polish 20.22, OLiMPiC 0.942, Mutopia 0.873.

## Spec 5's retranscribed pages audited against the print (2026-11-22)

`runs/spec5/gold_retx/`: the 40 pages Gemini transcribed (a third of staff-bars wrong), transcribed again from the
600-dpi scans with a pitch ruler (`runs/spec5/TRANSCRIBE_RETX.md`); 37 finished (Op. 30 pp. 003 and 006 left as
drafts in retx_work, MacDowell p. 045 a draft). Audited as Gemini's and Claude's 50 were
(`runs/spec5/retx_audit_2026-11-22/`: our model's readings of the same pages scored against it, whole-page
alignment; a stratified sample of staff-bars, seed 20261120; each judged in shuffled order at 600 dpi with the
ruler, blind to its stratum; `verdicts.tsv`, a note each).
| stratum | staff-bars | judged | wrong |
|---|---|---|---|
| disagree (our reading charged) | 705 | 40 | 1 (2.5%) |
| agree | 1,508 | 25 | 0 |
| **weighted** | 2,213 | 65 | **about 0.8%** (95% upper bound about 13%, the sample being small) |
- The one error: IMSLP53950-PMLP02678-Mendelssohn_-_6_Songs_Without_Words,_Op.102__003 bar 31, lower staff, the first chord C4/E4 (its lower head on the C4 ledger above the bass staff)
  written `4C 4e` (C3); our model reads C4. Its second chord, written B3/E4, our model reads B3/D4; the upper
  head sits between the two positions, unsettled.
- Against Gemini's 33% and Claude's 50 checked pages (1 of 68 judged): the retranscription is gold-quality.
- Our model disagrees with this gold on 705 of 2,213 staff-bars (32%), with Gemini's on 1,002 (45%). Not an
  independent measure: the transcriber's last step was settling every bar our model disagreed with from the print
  (TRANSCRIBE_RETX.md, "the independent check"), so where the model is right the gold was checked against it.
  The audit measures the gold against the print, which that does not bias.
- Audit tooling faults met: page 014 (IMSLP853965) shows the facing page through the paper and the layout counts
  those staves as systems, so its sheet crops point at other bars (judged from `window.py` on the real systems);
  page 011 of Op. 67 (IMSLP53948) crops run one bar behind (`shifted.py +1`). Verdicts on those pages note it.
**Spec 5's last three pages finished, and the 90-page set** (2026-11-22). The one wrong note the audit found (Op. 102
p. 003 bar 31, C3 for C4) corrected in gold_retx (noted in the page's notes file; the old file in the session scratch).
Op. 30 pp. 003, 006 and MacDowell p. 045 had a full pass but no independent check (the model had not read them): read
now with l_system_150k (`runs/spec5/retx_extra_2026-11-22/`, and retx_check.py --readings) and checked by three agents
following TRANSCRIBE_RETX.md. MacDowell 045: 14 of 62 staff-bars listed (23%), all kern right, no change. Op. 30 p. 006:
10 of 114 (9%), 3 fixed (bars 16 and 18 lower, written A2 C#3 F#3, printed B2 C#3 E3 G3, checked by eye here; bar 48
lower, a drawn flat on E4 missed). Op. 30 p. 003: 34 of 114 (30%), fixed: arpeggio signs on 20 chords (lower bars 1-4,
9, 10, 36-39) and two bars (46-47 upper) where a down-stemmed note needs its own voice; 23 listed after, all model
errors. The validation set: `runs/spec5/val_2026-11-22/` links the 50 checked pages (less the two old Op. 30 drafts)
and the 40 retranscribed, 90 pages; `read.sh` reads them with the three (l) seeds, the engraver run and dpo_control;
`score.sh` scores them and the referee pairs against seed 0.
**A two-voice specialist reader** (`two_voice_specialist.sh`; specialist_ft.py --kind two_voices: (l) + 1,500 steps on
20,000 PDMX crops with a two-voice staff). Polish dev corrected whole page: alone 22.08 (+0.81 [+0.39, +1.31]);
seed 0 + it: 173 bars differ, 15 taken, -0.00 [-0.04, +0.04]; as a third reader after seed 0 + dpo_control -0.59 and
after the engraver run + dpo_control -0.95 (the two-reader scores unchanged). The count does not find the bars it
reads better: a dropped inner-voice note often leaves a bar that still adds up, or both readings fail it alike. The
specialist pattern works for hidden tuplets because their error breaks the count; not adopted for two voices.

**The beat clock, built** (the user, 2026-11-22; `train/seq/beat_clock.py`, tests `train/test_beat_clock.py`). Code computes,
after every token of the decoder's input, where the voice being written stands in its bar and how much of the bar is
left (BarClock's rules: chords and grace notes take no time, dots and tuplet ratios count as soon as written, backups
go back, `backup:bar` returns to 0; the bar's length from the meter prefix or a written time signature), and the
decoder adds a projection of 8 features (meter known, lengths known, time reached, time left clipped to 4 quarters,
overfull, exactly at the end, beat phase as sin and cos) to each token's embedding (`Seq2Seq.enable_beat_clock`,
`train_seq.py --beat-clock`, loaded by `seq_predict.load_model`). The projection starts at zero: from (l) the model
reads exactly as (l) (checked: logits identical, the projection's gradient non-zero). Training, greedy and beam
decoding all go through `decode`, so all see the clock; during generation it is recomputed over the prefix each
step (quadratic in length, cheap next to the decoder). All 341 train tests pass.
Runs (`launch_beat_clock_2026-11-22.sh`, Vast): (l) + 10k steps at 1e-4 with `--meter-context --own-readings 0.15`,
`ft_l_beat_clock_10k` with the clock and `ft_l_meter_own_10k` without (the control). Own readings put wrong tokens
in a share of the inputs, so the clock is seen overfull in training. Evaluated by `clock_evals.sh` when home and the
GPU is free: spec 4's hidden test, dev v2, probes, Polish dev against seed 0.

## Pitch errors broken down, Polish and OLiMPiC (2026-11-22)

`runs/analysis_2026-11-22/pitch_breakdown.py` (`pitch_polish.txt`, `pitch_olimpic.txt`). Note: note_causes' "off the
staff" and "clef or ottava" include notes missing or added there, not only wrong pitches; wrong pitches proper are
note_causes' "a wrong pitch" kind (976 of 6,756 for the engraver run + dpo_control on Polish Print gold).

**Polish dev, Print gold, notes read at a wrong pitch** (deletion and insertion paired as note_causes pairs them),
seed 0 / 1 / 2 / engraver + dpo_control: 108 / 173 / 106 / 131 notes (of about 16,000), cost 756 / 1,206 / 719 / 937.
- How far: one step 59-66%, two steps 9-16%, an octave 1-6%, other 16-24%.
- Which way: read too low 57-67% (a consistent lean on every run).
- Where: on the staff 66-69%; 1 ledger line out 15-22%; 2+ ledgers 10-18%.
- Context: usual clef, no ottava 84-91%; under an ottava 2-7%; staff in its other clef 3-14%.
- Paired by onset, so a stepwise melody displaced in time can pass for one-step misreads (about a quarter of
  them on the interleaved check, "Correction ... partly timing", above); the counts are an upper bound.

**OLiMPiC dev v2 scans, every label note matched to the reading at its staff and onset** (chord members included;
pairing a chord's first-written note alone first made a 3% "wrong pitch" rate that was chord order), seeds 0 / 1 / 2 /
engraver: about 80,000 notes; right 90.7 / 89.6 / 90.5 / 89.9%, not read at its onset 7.3-8.0%, wrong pitch 2.0-2.4%.
Of the wrong pitches one step 23-30%, two steps 16-19%, an octave 13-20%, other 38-42% (the last mostly a note
missing and another added at the same onset, paired by the matching: not misreads). Read too low 54-56%.
By where the note stands (seed 0; the others alike):
| where | notes | wrong pitch | not read at its onset |
|---|---|---|---|
| on the staff | 58,098 | 1.75% | 6.9% |
| below, 1 ledger | 7,340 | 1.98% | 6.4% |
| below, 2+ ledgers | 5,643 | 2.32% | 10.1% |
| above, 1 ledger | 4,616 | 2.92% | 7.8% |
| above, 2+ ledgers | 4,002 | 5.00% | 10.4% |
**What it says.** Misread pitches proper are few on both sets (about 1% of notes, most one step off, leaning low). The
larger pitch-area cost is notes not read at all, and both rates rise away from the staff: two-plus ledger lines
above, wrong pitch about 3x and not read about 1.5x the on-staff rate on OLiMPiC; on Polish (ledger_audit, Print gold)
single notes 2+ ledgers above are missed 12-13% against about 5% on the staff. Ottava and clef changes are a small
share of wrong pitches on both. The fix the numbers point at is high ledger-line notes (seen, counted, placed), not
on-staff pitch reading; the by-eye sample on Spec 5 tonight should test that.
**Split by staff and position** (OLiMPiC dev v2 scans: `edge_split.py` in the session scratch, seed 0 / seed 2 / the engraver run;
Polish: missing notes by clef and place, Print gold, seed 0 / seed 2 / engraver + dpo_control).
- **The gap between the staves, from the lower staff, is the one region bad on both sets**: lower-staff notes 2+ ledger
  lines above it are missing 11.0 / 12.9 / 11.0% on Polish (its own staff 3.8-4.6%), and on OLiMPiC missing 12.4-14.3%
  (its staff 10.2-11.0%) with one- or two-step misreads 2.0-2.7% (its staff 1.1-1.2%). Read on the other staff instead:
  1.1-1.2% of them (OLiMPiC), so staff swaps are not most of it.
- **Above the upper staff (the crop's top edge) is not a problem**: OLiMPiC missing 2.0-3.6%, misread 0.2-0.6% (best of all
  regions); Polish 7.3-9.0% against 4.6-5.8% on its staff (a mild excess). So crop cut-off and counting ledger lines as such
  are not the cause.
- The upper staff's notes below it (also the gap): OLiMPiC 2+ ledgers missing 7.0-11.0% against 4.7-5.2% on its staff.
- OLiMPiC's lower staff misses about twice the upper's everywhere (10% against 5%, on its own lines too), Polish's does not
  (3.8-4.6% against 4.6-5.8%): set-specific, and this measure counts a note at another onset as missing, so likely
  rhythm in OLiMPiC's accompaniment rather than sight.
- Shared on and off the staff: one-step misreads lean low (54-70% of them in most regions, every run): a vertical
  readout bias, small in cost (misreads about 1% of notes).
**The gap region checked three ways (same day): mostly a measurement effect.**
1. *By eye and by token.* OLiMPiC: of 403 lower-staff gap notes seed 0 misses at their onset, 85% have their pitch read
   elsewhere in the same bar on that staff (moved, not lost); shifts mostly 1/2 or 1 quarter, some by thirds or sixths;
   they cluster in few songs (97 crops; 6581327, 6259566, 6499366 hold a third). The worst crop (6581327 p3-s4) is
   hidden-number sextuplet 16ths in one voice that crosses from the lower staff onto the upper (`E4 16th 3in2 stem:up
   staff:1`): the reading drops every ratio, so onsets drift, and voice_events places a voice's notes on its first
   staff, so its upper-staff notes count as "lower staff, 2+ ledgers above". Missed gap notes sit in two-voice bars 55%
   of the time against 41% for gap notes read right. Polish (Print gold): of the lower staff's 2+-ledger notes missing,
   39 of 46 are lost outright (9.3% of 419, against 2.5% on that staff), but 27 of the 39 are on pages 077 and 056; on
   077 bar 17 they are the upper staff's melody (A5 G5 F5, the gold's second spine of three), which the per-edit
   context labels part 1 with the bass clef: on pages whose staves split into several spines, the staff and clef of an
   edit are not reliable. On 056 bar 18 the lost chord (F4 B4 D5) is the bass staff's own, high above it.
2. *Training frequency* (`runs/analysis_2026-11-22/gap_frequency.py`, 3,000 labels a set): lower-staff notes 2+ ledgers
   above are 10.25% of the lower staff's notes in (l)'s weighted mix (9.0-14.7% by set), against 8.8% on OLiMPiC dev v2
   and 7.4% on Polish: not rare in training.
3. *Attention* (which staff's rows the decoder looks at for a gap note): not run. Its premise was a staff confusion,
   and notes read onto the other staff are about 1% of gap notes (OLiMPiC); what remains is timing and attribution.
**So**: the off-staff excess is mostly rhythm (hidden tuplets in cross-staff figures, two-voice bars) and how the
measures attribute notes to staves, not sight; what is left that is visual is small (Polish's high bass notes, a few
dozen; one-step misreads leaning low everywhere, about 1% of notes). The "pitch area" (21% of cost by note_causes'
grouping) is mostly notes missing or moved, not pitch: its costs belong with voices and rhythm.
**The pitch area split by root cause** (`runs/analysis_2026-11-22/pitch_rootcause.py`, `pitch_rootcause.txt`; Polish,
Print gold; note_causes' pairing and its three pitch-area causes, each edit then given the first that fits its staff's
bar: a one- or two-step pitch pair in a bar with no tuplet and one voice = misread; the pitch read elsewhere in the bar =
timing; the gold bar holds a tuplet = tuplets; 2+ voices = two voices; ottava or other clef; else outright).
Share of the pitch area (and of all cost), seed 0 / 1 / 2 / engraver + dpo_control; the area is 13.8 / 18.7 / 13.1 / 18.5%
of all:
| attributed to | seed 0 | seed 1 | seed 2 | engraver + dpo |
|---|---|---|---|---|
| misread (sight) | 27.9% (3.8%) | 26.4% (4.9%) | 29.7% (3.9%) | 27.1% (5.0%) |
| two voices | 26.1% (3.6%) | 35.6% (6.7%) | 34.0% (4.4%) | 30.6% (5.7%) |
| tuplets | 21.5% (3.0%) | 19.0% (3.6%) | 18.0% (2.4%) | 17.9% (3.3%) |
| timing | 8.6% (1.2%) | 8.5% (1.6%) | 9.6% (1.3%) | 5.9% (1.1%) |
| clef or ottava | 6.7% (0.9%) | 3.9% (0.7%) | 4.8% (0.6%) | 12.0% (2.2%) |
| outright | 9.1% (1.2%) | 6.7% (1.3%) | 3.9% (0.5%) | 6.4% (1.2%) |
Of the misreads, about two thirds are off the staff (a step or two from a ledger-line note). Misread pairs can include
a stepwise melody displaced in time, so misread is an upper bound. Almost every page splits a staff into spines
somewhere, so the attribution caveat (page 077) cannot be bounded this way.
So of the 21% "pitch" cluster, about a quarter (4-5% of all cost) is sight; half (two voices + tuplets, 6-10%) belongs
with rhythm and voices; the rest is timing, clef/ottava and outright losses, about 1% each.
**Is it line-finding or the row grid? Neither, by these tests** (OLiMPiC dev v2 scans, seeds 0-2 pooled, about 240,000
notes; "misread" = read one or two steps off at its onset).
- *By staff position* (session scratch `by_position.py`): misreads are roughly flat across the staff (upper staff 0.54-1.03%
  on its lines and spaces, the middle line 0.74%: no hump far from the outer lines) and do not climb with ledger lines
  (the upper staff's third ledger above 0.16% and below 0.24%, the lowest of all). Lines and spaces alike. So not
  "which line is this" by counting from an edge. The lower staff is about twice the upper at almost every position
  (1.0-1.6% against 0.5-1.0%): a whole-staff effect. Hot spots: just above the upper staff's top line 1.38% (read low
  37 to 8), the lower staff's space above its second ledger 2.98%, its space below the first ledger below 2.10%.
- *By where the head falls within the encoder's 32 px rows* (`runs/analysis_2026-11-22/row_phase.py`, `row_phase.txt`;
  a row spans 3.9 staff steps, median): misread 0.88-1.13% in every 4 px bin, not read 8.0-9.6%, no rise at the row's
  edges. The row grid is not the cause either.
Pitch misreads proper are about 1% of notes, near flat in every way measured here; with the timing pairs counted in, a
good share may not be sight at all. Not worth a fix of their own now.

## Errors against density: busy music, not crowded pixels (2026-11-22)

Before any adaptive patching (finer tokens or a warp where the page is dense): `runs/analysis_2026-11-22/density.py`
(`density.txt`), OLiMPiC dev v2 scans, seeds 0 and 2, each crop's visual density (label notes per 100 px of the 512-high
input) and musical density (notes per quarter), notes matched at their staff and onset. No crop is squeezed by the width
cap (seq.data MAX_WIDTH). By quintile, visual density rises gently (right 93.0% -> 88.3% from the sparsest fifth to the
densest, seed 0); musical density is flat for four fifths (92.7-94.2%) and drops at the busiest fifth, 7+ notes per quarter
(84.0%, not read at its onset 14.6% against 5-7%). Crossed (seed 0 / seed 2, right): ordinary music sparse 93.6 / 91.9%,
dense 92.9 / 93.1%; busiest fifth sparse 84.2 / 90.6% (51 crops), dense 84.0 / 84.5%. Visual crowding alone costs
nothing; busy music costs 8-9 points, mostly notes at another onset or missing (misreads 0.7% -> 1.4%). Adaptive patching
targets the wrong thing on this evidence; the loss in busy passages is rhythm. Not built.
**Why busy bars read worse: tuplets, and one length error per note** (`runs/analysis_2026-11-22/cascade.py`,
`cascade.txt`; each label voice aligned with the reading's same voice by pitch sequence, every aligned note then right,
its own length wrong (why from its own tokens), or its length right but its onset moved). Busy here = 7+ voice notes
(chord heads) a quarter, 3,485 notes, 51% of them in tuplets against 12% elsewhere. Seed 0 / seed 2:
busy right 60.0 / 75.7%, own length wrong 26.0 / 16.0%, shifted 9.7 / 3.7%, not aligned 4.3 / 4.6%; the rest right
88.1 / 86.8%, own length wrong 3.0 / 3.5%, shifted 5.3 / 5.7%. Of busy bars' length errors 93-95% are a tuplet ratio
left out (elsewhere 62-67%, plus ratios added 11-16%, the length itself 14-16%, dots 5-6%). Pitch is read in busy
bars (not aligned 4.3% against 3.6%). So a busy bar is worse because it is usually a run of tuplets (sextuplet or
triplet 16ths) whose ratio the reader leaves out, and in such a run every note is charged its own length error (a
cascade from one error, "shifted", is the smaller part there: 0.2-0.4 per length error, against 1.6-1.8 elsewhere).
Seeds disagree by 10 points on busy bars: the hidden-tuplet coin flip the referee already arbitrates.
**All of the cost by root cause, one row per edit** (`runs/analysis_2026-11-22/root_causes.py`, `root_causes.txt`;
Polish dev, Print gold; rows sum to OMR-NED's distance exactly). Bar circumstances first, except that a pair with the
same onset and length and another pitch (or an accidental edit) is pitch wherever it is. Seed 0 / seed 2 /
engraver + dpo_control (the referee's best):
| root cause | seed 0 | seed 2 | engraver + dpo |
|---|---|---|---|
| pitch (sight) | 11.0% | 11.1% | 16.5% |
| tuplets (one-voice bars) | 7.4% | 7.5% | 5.5% |
| voices (no tuplet) | 18.6% | 21.5% | 18.9% |
| tuplets and voices | 26.8% | 20.4% | 20.6% |
| rhythm, plain bars (length, dot, moved note) | 13.4% | 17.3% | 15.5% |
| notes lost or added, plain bars | 8.1% | 7.1% | 6.1% |
| slurs, ties, marks | 13.0% | 13.8% | 14.7% |
| clef, key, meter, structure | 1.7% | 1.3% | 2.1% |
Correction to pitch_rootcause.py's "misread 4-5%" above: it counted only plain-bar pairs within note_causes' pitch
area, and sent same-onset pitch errors in tuplet and two-voice bars to those causes. Pitch by sight is 11% for seed 0
(1-2 steps 7.7%, of it 3.4% in tuplet or two-voice bars; 3+ steps 1.4%; accidentals 1.3%) and 16.5% for the referee's
best (its 3+ step errors in plain bars 2.2% against seed 0's 0.7%: the second reader's, unexamined). Lower bound 7.6%
(seed 0) if every 1-2 step pair in tuplet or two-voice bars is a run shifted by one note. Tuplets and voices together:
45-53%.
**Symptom by circumstance, no ranking (supersedes the root-cause rows above)** (`root_causes.py` rewritten; the ranked
version is not kept; `root_causes.txt`). Each edit has a symptom (pitch, voice, timing, lost or added, marks, clef/key/
meter) and a circumstance (its staff bar: plain, tuplets, 2+ voices, both). The referee's best (engraver + dpo_control),
% of OMR-NED 6756:
| | plain | tuplets | 2+ voices | both | all |
|---|---|---|---|---|---|
| pitch | 8.7 | 0.7 | 4.8 | 2.3 | 16.5 |
| voice (same note, other voice) | 0.4 | 0 | 0 | 0 | 0.4 |
| timing | 15.1 | 3.4 | 7.6 | 8.5 | 34.7 |
| lost or added | 6.1 | 2.1 | 11.2 | 12.1 | 31.5 |
| slurs, ties, marks | 6.7 | 1.1 | 5.0 | 2.0 | 14.7 |
| clef, key, meter | 1.4 | 0 | 0.6 | 0.1 | 2.1 |
| all | 38.5 | 7.3 | 29.3 | 24.9 | 100 |
Seed 0 for comparison: both 30.3%, 2+ voices 26.4%, plain 34.3%, tuplets 9.0% (of 8080).
- Multi-voice bars hold 54% of the cost; their largest part is notes lost or added (23%). Of notes missing there, most
  come in runs of 2+ in one voice of a bar (12% of cost): voices partly dropped. "Same note, other voice" is almost
  never the error. No note is regrouped at its onset (chord against voices): checked, zero.
- Timing in plain bars (15%) is mostly notes at another onset (11.2%) with their own length right, shifted by
  1/8-1 quarter by something earlier in the bar; whole bars 2.6%; concentrated on pages 087, 093, 051, 065, 083 (9%).
- Pitch matched on notes every reader timed right (`pitch_matched.py`, `pitch_matched.txt`): OLiMPiC 1.69-2.23%
  wrong, the engraver 1.87% as seed 0's 1.84%; Polish, 536 bars every reader got the rhythm of: seeds 0/2 375/364,
  seed 1 602, engraver 561. So pitch varies by seed on Polish (not reclassification, not tuplet training); part of it
  is a missed clef change (page 069, eight notes 12 steps high, engraver and seed 1), part one-step errors on 093.
**Multi-voice bars and plain-bar timing, by eye (2026-11-22; working doc "Multi-voice bars",
https://claude.ai/artifact/GGT3zNjPb63qx3BtYygJb7).** Best reader (engraver + dpo_control, Print gold).
- 30 of 121 multi-voice staff-bars with notes lost or added (cost 3+): tuplets inside a voice 7 bars (cost 127 of 321),
  one voice copied over the other from a shared head 7 (67), gold staff filing of cross-staff octaves 4 (53, page 030),
  rests in the second voice 4 (29), grace notes 3, chord members and pitch 5. Notes lost on one staff and added at the
  same pitch and onset on the other: 3.3% of cost (225), pages 077, 030, 083 (gold filing; the reader follows Print).
- Shared heads (`shared_heads.py`, `shared_heads.txt`, OLiMPiC dev v2 scans, staff bars with exactly two voices):
  with a head both voices share, right 77.1% against 83.0% (seed 0), 67.4% against 83.7% (engraver run, 190 bars);
  the excess is notes shifted in time (12.7% / 23.6% against 7.3% / 6.3%), not lost.
- 30 of 51 plain-bar (one voice, no tuplet) staff-bars with timing cost 3+: a dot missed 7 bars (cost 208), beam
  count misread 4 (140), notehead length misread 6 (102), whole bar replaced 3 (85), rests 6 (43), grace against
  16ths 1 (41), artifacts 3 (22).
- Whether the reading's bar adds up (`timing_fill.py`, `timing_fill.txt`; % of all cost, adds up / does not): plain
  timing 3.3 / 11.8, tuplet timing 0.4 / 3.1, 2+ voices timing 2.1 / 5.5, 2+ voices lost or added 7.6 / 3.6. Plain-bar
  timing is mostly visible to counting; the copied-voice failure fills its bar and is not.
**The multi-voice tests (2026-11-22 evening; doc "Multi-voice bars").**
- Shared heads in training (`shared_head_frequency.py`): 7.0% of two-voice staff bars in (l)'s weighted mix (sets
  4.3-15.2%), OLiMPiC dev 8.5%; renders draw them as print does. Readings write OLiMPiC's 318 shared heads in both
  voices 63-74%, one voice 20-24%, neither 6-13% (engraver run worst).
- Shared heads on Polish (`polish_shared_heads.py`, Print gold via omr_ned's parse): 197 two-voice staff bars with
  one, 415 without; cost per gold note with / without: seed 0 0.85/0.74, seed 2 0.65/0.72, engraver 0.54/0.67, best
  0.50/0.62. Not a consistent cause; synthetic shared-head data dropped.
- Lost rests: 49, 2.1% of the best reader's cost (110: 12, 083: 7, 012: 4). By eye, the gold has visible rests the
  print does not draw on 012 b10, b12 and 056 b6; 110 b20 mixed. Gold fixes (unprinted rests; staff filing on 030,
  077, 083 and four single bars) proposed, not made: they need the user's approval.
- The clock's control ft_l_meter_own_10k never trained (instance 62033250 no SSH, destroyed); clock_evals.sh,
  beam_evals.sh and the stretch test waited on it with the GPU idle from about 19:11 to 20:28 ET. Relaunched on offer
  59605821 (relaunch_meter_own_2026-11-22.sh); beat_clock_2026-11-22/chain_2026-11-22.sh runs the rest.
**Print gold fixes, approved by the user (2026-11-22 evening), all in eval/polish_overrides.jsonl (published pages
untouched), each checked against the page image:**
- Staff filing: 030 bars 17, 18, 25, 26 (`move_down`, column 1: octaves' and chords' lower notes drawn on the bass
  staff, one stem across); 077 bars 18-20 (`move_up` with the new `column`: a spine split from the lower staff carries
  the treble's melody) and one unprinted rest there. Left as found: 083 bars 29-30, 093 bar 13 and 110 bar 23 (the
  reader misfiled; the gold matches the print); 056 bars 18-19 (a hand crossing whose ties run through four spines:
  needs a re-transcription, not a move).
- Rests: of the best reader's 49 lone lost rests, 31 are padding the print does not draw (`hide_rest`: 012, 051,
  056, 064, 069, 077, 083, 087, 110); 12 are printed (reader errors); 4 are gold note errors, an F octave
  transcribed as a rest (060 bars 29-30, 110 bars 4-5, the same piece; not edited, for the user); 077 b19's is fixed
  by the move; 056 b15 has no published rest to match.
- gold_overrides.py: `move_up` takes a `column` (as `move_down` does); a chord split between the staves keeps its
  one slur with the notes that stay (`without_slurs_staying_has`), which also fixes 067 bars 5-6 (two slur starts,
  one end). Tests: 45 pass. Rebuilt gold: runs/stage2_gold_2026-11-21/polish_referee/gold_2026-11-22/print (the
  old gold/ left as it was); rescored with runs/analysis_2026-11-22/rescore_gold_2026-11-22.sh.
Rescored against gold_2026-11-22 (`edits_print_2026-11-22/`, `root_causes_gold_2026-11-22.txt`): cost falls 2.1-2.8%
for every reader (seed 0 8080 -> 7884, mean page OMR-NED 6.13 -> 5.99; best reader 6756 -> 6568, 5.15 -> 5.03).
Best reader's multi-voice lost or added 23.3% -> 20.8% of its cost; the order of targets is unchanged.

## Plain-bar rhythm misreads (2026-11-22 evening; doc "Plain-bar rhythm misreads",
https://claude.ai/artifact/VBkMutdZ1MmgBaUd1yYVhW)

Best reader on the fixed Print gold: plain-bar timing 15.6% of cost, 12.2 points of it in bars that do not add up.
- Polish roots (`plain_timing_roots.py`): 61 staff bars; shift only 6.7% of cost, dots 4.1%, whole bar 2.6%, note value
  2.1%; few pages (087, 093, 065, 051, 083). By eye, missed dots are faint or not drawn (051 b22; 064 b1, the bass's
  dotted figures print no dots where the treble's do).
- OLiMPiC own-length misreads in plain bars (`length_confusions.py`): 0.89% of notes for seed 0, 1.06% engraver run,
  4.37% dpo_control; mostly tuplet ratios added (0.57% / 0.39% / 4.00% of notes); quarter read as half 0.11% / 0.27%
  / 0.11%; dots lost 0.67% of dotted notes for each.
- Another reading has the staff bar's timing right for 42% of this cost; 33% where that reading adds up and the best's
  does not (`plain_timing_cover.py`). Referee over five readings (engraver, dpo_control, seeds 0, 2, 1; keep_filled,
  count_fill; `more_readers.sh`): total 6568 -> 6331 (mean page 5.03 -> 4.82), but plain-bar timing 1023 -> 1002: it
  fixed 209 and broke 188 (065, 087), taking bars that add up but are wrong. Seeds before dpo_control: 6588.
- Widening busy OLiMPiC crops (stretch/report.txt): right 84.2% at 1.0x, 81.2% at 1.25x, 75.7% at 1.5x. More pixels
  across do not help (the model never trained on stretched notation). Adaptive patching stays dropped.
- The clock's control finished on Vast (exit 0, dev SER 0.0771); its evaluations and the beam evals run in
  beat_clock_2026-11-22/chain_2026-11-22.sh.

## Spec 5 becomes a second dev set (2026-11-22, the user)

Per page Polish and Spec 5 are equally noisy (paired 95% intervals 20-29% of the error level), but Spec 5's pages
carry twice the errors (seed 0 11.29 against 5.99), so it separates real gains better (best recipe minus seed 0:
Spec 5 -3.12 [-4.72, -1.70], Polish -0.96 [-1.88, -0.20]); the seeds' order flips between sets. Rule from now: report
each set and pooled; adopt when the pooled interval excludes zero and neither set gets clearly worse.
- Five-reading referee (engraver, dpo_control, seeds 0, 2, 1; keep_filled, count_fill) on Spec 5
  (`runs/spec5/val_2026-11-22/five.sh`): 7.61 against the two-reading best's 8.17, -0.57 [-1.10, -0.10]; against
  seed 0 -3.68. Confirms Polish (6568 -> 6331).
- Error types by set (`runs/analysis_2026-11-22/error_types.py`, `error_types_by_set.txt`), five-reading referee,
  Polish / Spec 5: tuplet-only bars 6.2 / 30.7%, multi-voice lost or added 21.1 / 26.0%, multi-voice timing 14.5 /
  18.5%, marks 16.1 / 13.1%, pitch 18.3 / 4.8%, plain-bar timing 15.8 / 3.2%, plain lost or added 5.7 / 2.5%.
  Spec 5's cost is tuplets and voices; Polish's plain-bar timing and pitch are mostly Polish's own.

## Slurs, ties and marks (2026-11-22 night; doc "Slurs, ties and marks", https://claude.ai/artifact/UeKrc9CcMNEAbU4RjmGrtH)

Five-reading referee: marks 16.1% of Polish's cost, 13.1% of Spec 5's (`marks_breakdown.py`, edits from
`marks_edits.sh`; ned_costs.py now records each note's articulations, beams and expressions). Polish: slurs 7.4%
(skipped 2.5, invented 3.2, span 1.7), beams 2.6%, ties 1.9% (mostly skipped), staccato 1.4%, grace 1.1%. Spec 5:
beams 7.8% (6.8% misattached), slurs 2.7%. By eye, the largest are gold limits: Spec 5 Op. 53 p017's gold has 28 beam
marks on 735 sixteenths (388 cost); Op. 85 p001's sixteenth triplets run across spines, which kern cannot beam (gold
"partial" against the reader's groups is about two thirds of Spec 5's beam edits; cause traced on these two pages);
Polish 017 omits the grace-note slurs the print draws (9 bars). Ties read as slurs explain about a sixth of invented
slurs; a quarter of slur errors share a bar with lost or added notes.
Also (the user's question): the clock's beam search branches on every token, not only durations; a rhythm-only beam
(branch at duration, dot and ratio tokens, greedy elsewhere) would spend all four slots on timing. To try after the
full-beam results.
**Marks gold pass (2026-11-22 night, approved).** Grace slurs: 100 of 202 grace groups in the Print gold had none; by
eye nine editions slur graces to their note (022, 042, 047, 055, 070, 081, 087, 095, 103), three do not (018, 091,
105). 46 `slur` overrides added (6 groups left: in moved passages or ending on a rest); converter21 reads a note that
ends one slur and starts another in either mark order (tested). Gold: gold_2026-11-22b/print; edits
edits_print_2026-11-22b/. Score unchanged (five-reading referee 6331 -> 6336; on the nine pages invented slurs 62 -> 40,
skipped 35 -> 56): the readers draw grace slurs about half the time. Skipped ties, 12-case sample: no gold errors;
5 follow a wrong note, 2 read as slurs, 3 true skips, 1 the 056 b18 passage.
Spec 5 beams across spines: no kern change needed; a Spec 5 print-fixes file (the `beams` kind of
omr_ned --gold-print-fixes) can carry the print's beams. Proposal pending.
**Ties that change voice over a system break (2026-11-22 night).** Polish 030 b26-27: G3 ends a system in the staff's
one voice, slurred (the half arc), and the next system opens two voices with G3 in voice 2 carrying the tie's stop;
the gold has the same voice change. ties_across_system_breaks and mend_ties paired by voice and missed it (mend_ties
also deleted correct cross-voice ties the model wrote, e.g. Spec 5 Op. 85 p010 b7-8, where the model renumbered the
lower staff's voice 2 as 5 across the break). New in eval/page_musicxml.py: voice_switches_over_breaks (a voice's last
note before a break and a same-pitch note opening another voice of its staff at onset 0; ambiguous pairs left out),
used by ties_switching_voice (a slur start answered by a tie stop becomes a tie; the slur goes only when its whole
chord ties on and no slur on that staff carries on into the next system) and by mend_ties (keeps such ties). 27 new
tests (69 in test_page_musicxml). Measured on the five-reading referee re-joined (`ties_switching.sh`): Polish
6336 -> 6334, Spec 5 29731 -> 29730; skipped ties -2 on each set; the one page that rose (Op. 85 p010, +1) is a
correct tie the scorer charges for the reader's voice choice. A withdrawn first attempt (an LMX-level rule that
duplicated the existing one) is in the session scratchpad, not the repo.
**Spec 5 beam print fixes (2026-11-22 night, approved).** The marks spec's "gold limit" (5.1% of Spec 5's cost): beams
the print draws across the staves join notes kern keeps in separate spines, so the gold has them unbeamed. New:
eval/spec5_print_fixes.jsonl (omr_ned's existing `beams` print-fix kind; no kern change), written by
runs/analysis_2026-11-22/spec5_beam_fixes.py: per page, from its image, the beat the print beams by and the figure's
value; the gold's unbeamed notes of that value in measures where the scorer charged such a beam are grouped by the
beat across both staves and given start/continue/stop by onset; each fix is applied through omr_ned before it is kept.
Six pages (Op. 53 p017, Op. 85 p001-002, Op. 38 p008, Op. 19b p005-006), 128 groups. On them (five-reading
referee) cost 3556 -> 2745, only beam edits changed (811 of the 1507 gold-limit cost); what is left there is the
reader splitting groups (checked on Op. 53 bars 21-30). Left by eye: Czerny 049/059 (both hands beam across at once),
071 (three beam levels), Heller 038, 138300 009 (about 190 cost). Spec 5's score.sh, five.sh and causes.sh now pass
the fixes; every reader rescored into runs/spec5/val_2026-11-22/scores_fixes/ (rescore_fixes.sh), scores/ left as it
was.
Rescored with the beam fixes (scores_fixes/): every reader's Spec 5 mean page OMR-NED falls 0.18-0.22 (seed 0 11.29 ->
11.07, two-reading best 8.17 -> 7.95, five-reading referee 7.61 -> 7.40); the differences against seed 0 are
unchanged (five-reading -3.67 [-5.27, -2.20]).
**Mark fixes (2026-11-22 night, approved).**
1. Spec 5 strong accents: Heller Op. 47 (023, 024, 036-038) and Trente etudes Op. 46 (011, 016, 017) print both > and
   the vertical wedge; the gold writes kern's `^` for both. The reader tells them apart (every note it read as strong
   accent that was checked shows the wedge; those it left plain show >). New omr_ned print-fix kind `strong_accent`
   (3 tests in test_omr_ned); 117 fixes from runs/analysis_2026-11-22/spec5_print_fixes.py (renamed from
   spec5_beam_fixes.py; it now writes both kinds; notes resolved in the parsed gold with full pitch and length, as
   the scorer records only drawn accidentals). On the 8 pages 3747 -> 3630, only articulation edits changed.
   Spec 5 rescored with beams + accents: scores_fixes2/ (rescore_fixes.sh now takes its output folder).
2. page_musicxml.slurs_from_ties_between_chords: where every note of a chord is tied and the voice's next chord shares
   no step and octave with it, the ties were one slur (Polish 057 b10: one arc above, one below). Single notes left to
   mend_ties. 14 tests (83 in test_page_musicxml). Five-reading referee re-joined (chord_ties.sh): Polish 6334 ->
   6331, Spec 5 28802 -> 28800 (with the fixes), skipped slurs -3 and -2.
3. Grace slurs, page 105 bars 8, 16, 18, 20 and 097 bar 5 (the 105 edition does slur them; judged from bar 12
   before). gold_2026-11-22c/print.
4. Voice-and-tuplet-bar slur errors (by eye: 037 b15, 060 b14, 060 b27, 077 b15): in two-voice staves the slur
   belongs to one voice and the reader puts it on the other or moves its ends, often over long phrase slurs that cross
   other arcs. No gold problem; they ride with the voice errors.
Spec 5 with beams + strong accents (scores_fixes2/), mean page OMR-NED none / beams / beams + accents: see
runs/spec5/val_2026-11-22/rescore_fixes2.log (these readings predate the chord-tie page rule).

## Beam search fixed (2026-11-23, 00:00 ET)

The beam-4 evals of 2026-11-22 (beat_clock_2026-11-22/report.txt: clock no better than seed 0) are void. Debugging
(session scratch beamdebug/): beam 4 changed 374 of 1422 OLiMPiC dev crops against greedy, mostly by deleting tuplet
ratios (3in2 deleted 307 times, inserted 55). On the 20 crops where it lost ratios its readings had the higher total
log-prob 19 of 19 but a worse mean per token than greedy in 7: seq.model.beam_readings stopped when `width` readings
had ended and ranked by mean, so readings without ratios (shorter) ended first and cut off longer, better ones.
Ratio tokens on those crops: label 661, greedy 818, beam stopping at 4 ended 353, at 8 566, at 16 568. Fix: stop at
twice `width` ended (test_beam: a longer reading ending later is not cut off). Rerun queued:
runs/overnight_2026-11-14/overnight_2026-11-23.sh (engraver seed 1's evals first, then beat_clock_2026-11-22/beam_fixed).
**Gold fixes, 2026-11-23 (approved).**
- Polish 056 bars 18-19 transcribed afresh by drawn staff (`replace`; the hands cross; the published page merged a bass
  subspine with a treble one, invalid kern). Parsed and checked against the image.
- Polish 060 bars 29-30 / 110 bars 4-5: not a missing F octave, as thought on 2026-11-22: the treble's beat 2 is the
  bass triplet's middle octave drawn on the treble (an existing move_up); the treble's quarter rest is not drawn
  (`hide_rest`).
- gold_overrides.py bug: an in-place edit (hide_rest, beams, slur...) on a line a move also starts on ran after the move
  when later in the file, landed on the move's spine line and did nothing: 012 bar 10, 060, 083 (three of the
  2026-11-22 rests) and 110 were silently not applied. In-place edits now run before moves on their line; hide_rest
  stops on a field with no rest. 2 tests (47). Gold: gold_2026-11-23b/print.
- Spec 5 beams by hand-checked rule on Czerny Op. 821 049, 059 (only the right hand's groups are unbeamed in the gold),
  071 (sixteenth-chord pairs by the eighth) and Heller Op. 47 038 (triplet eighths by the beat): 545->519, 118->89,
  372->324, 334->297 for the five-reading referee, only beam (and 038's accent) edits changed.
- Rescoring queued after the overnight run: runs/overnight_2026-11-14/after_overnight_2026-11-23.sh (Spec 5 into
  scores_fixes3; Polish against gold_2026-11-23b into edits_print_2026-11-23b).
**Beat clock against its control, greedy (2026-11-23 00:18).** ft_l_meter_own_10k (the same 10k fine-tune of (l):
--meter-context --own-readings 0.15, no clock) against ft_l_beat_clock_10k: Polish dev (corrected, two-staff whole
page) 11.91 against 11.97 (both against seed 0's 11.32: +0.51 [+0.01, +1.13] and +0.57); OLiMPiC dev v2 scans,
shown / hidden / none: control 43.2 / 65.3 / 78.9, clock 41.0 / 66.5 / 79.0, seed 0 46.1 / 63.5 / 79.9. Greedy, the
clock adds nothing; the fine-tune itself (meter context, own readings) costs about half a point on Polish.
**Engraver hiding, second seed (2026-11-23 01:33).** l_system_engraver_hiding_seed1_100k: Polish dev (corrected,
two-staff whole page) 11.21 against seed 0's 11.32 (-0.10 [-1.00, +0.62]); Spec 5 (print fixes as of 2026-11-23)
9.16 against 11.04 (-1.88 [-3.28, -0.63]; the first engraver seed 10.36); OLiMPiC dev v2 scans shown / hidden / none
50.7 / 67.6 / 78.9 (first seed 44.2 / 63.5 / 78.9), ratio tokens read 72.0% (63.1%). The two engraver seeds differ by
1.2 on Spec 5 and 6 points on shown-number bars: seed noise on these measures is as large as the recipes' differences.
The fixed beam reruns did not start at 01:33 (the copied script's path to common.sh was one level short); started
at 01:35 by hand.
**Single readers and referees on both dev sets, latest gold (2026-11-23 01:45).** Mean page OMR-NED, Polish dev
(Print gold_2026-11-23b, edits_print_2026-11-23b) / Spec 5 (scores_fixes3) / sets alike:
| reader | Polish | Spec 5 | pooled |
|---|---|---|---|
| (l) seed 0 | 5.90 | 11.01 | 8.46 |
| (l) seed 1 | 6.46 | 9.72 | 8.09 |
| (l) seed 2 | 5.69 | 10.32 | 8.01 |
| engraver hiding seed 0 | 5.52 | 10.33 | 7.93 |
| engraver hiding seed 1 | 5.74 | 9.16 | 7.45 |
| dpo_control ((l) seed 0 + fine-tune) | 5.73 | 8.82 | 7.28 |
| referee engraver + dpo_control | 4.93 | 7.89 | 6.41 |
| referee, five readings | 4.69 | 7.34 | 6.02 |
The fine-tune is the best single recipe pooled, but one seed each; engraver seed 1 is close.
**Release candidates on both dev sets (2026-11-23 03:30).** The fine-tune (dpo_ft.py --no-dpo, 1,500 steps on
hidden-number crops) from three starts, mean page OMR-NED Polish (gold_2026-11-23b) / Spec 5 (scores_fixes3) / pooled:
| reader | Polish | Spec 5 | pooled |
|---|---|---|---|
| dpo_control ((l) seed 0 + fine-tune, seed 0) | 5.73 | 8.82 | 7.28 |
| dpo_control_seed1 ((l) seed 0 + fine-tune, seed 1) | 5.69 | 8.27 | 6.98 |
| engraver_second (engraver seed 0 + fine-tune) | 5.86 | 8.87 | 7.37 |
Paired: dpo_control_seed1 - dpo_control Polish -0.04 [-0.32, +0.28], Spec 5 -0.55 [-1.12, -0.03];
engraver_second - dpo_control Polish +0.13 [-0.61, +0.91], Spec 5 +0.05 [-0.92, +1.02]; engraver_second - engraver
seed 0 Polish +0.33 [-0.27, +0.92], Spec 5 -1.46 [-2.47, -0.55]. The fine-tune helps either start on Spec 5 and does
nothing clear on Polish; from the engraver start it is no better than from (l). (l) + fine-tune holds up twice.
**Engraver seed 1 + fine-tune (engraver_seed1_ft, 2026-11-23).** Polish dev 6.19 (- dpo_control +0.46 [-0.47, +1.52];
- engraver seed 1 alone +0.45 [-0.25, +1.24]). The fine-tune does not help either engraver seed on Polish. Its Spec 5
read stalled 03:47-08:10: release_candidate_read.sh waited on `kill -0 ${WAIT:-0}`, and `kill -0 0` signals the
process group, so it never ends; now a loop over WAIT's PIDs. Spec 5 rerun at 08:10.
**Beam 4 with the fixed stopping rule (beam_fixed/report.txt, 2026-11-23 07:50).** OLiMPiC dev v2 scans, bars read
with the right rhythm, shown / hidden / no tuplets, greedy -> beam 4:
| | shown (320) | hidden (440) | none (4,654) |
|---|---|---|---|
| (l) seed 0 | 45.9 -> 49.4 | 53.0 -> 57.3 | 79.9 -> 80.3 |
| control (ft_l_meter_own_10k) | 43.4 -> 47.2 | 51.1 -> 54.5 | 78.9 -> 79.9 |
| clock (ft_l_beat_clock_10k) | 41.6 -> 46.2 | 50.5 -> 56.8 | 78.9 -> 79.4 |
Spec 4 hidden-tuplet test (39 bars): seed 0 67.5 -> 68.2, control 66.9 -> 66.0, clock 66.7 -> 67.0. Beam 4 helps
every model on tuplet bars (+3.4 to +6.3) and costs nothing on plain bars. The clock under the beam: hidden +2.3
over its control, shown -1.0, none -0.5; still below seed 0 with the same beam everywhere. The clock is not worth
keeping; the beam is worth trying on pages: dpo_control_beam4_2026-11-23.sh (Polish and Spec 5, queued 08:15).
**Reading checks in the beam (seq.bar_checks, 2026-11-23).** The beam charges a branch WEIGHT (log-probability)
for each voice of a finished bar that starts before the bar or runs past it (tuplets restored first, as the page
rules restore them), and for each tied:stop on a pitch with no open tie (a crop's first bar exempt). `--check-weight`
on seq_pages.py and outer_notes.py. A bar that no voice fills is not charged: pickups and short bars before repeats
look the same (129 of 5,414 OLiMPiC dev v2 label bars). On the labels the checks fail 36 of 5,414 bars (crops whose
meter is guessed wrong, no time signature in the label) and 10 of 3,383 tie stops; on seed 0's beam-4 readings 602
bars and 257 tie stops. A first try charging every voice short of the bar failed 188 label bars: voices enter late
after a short backup, and a whole-bar rest has no length (the backup after it goes back a whole bar). Smoke test,
40 crops: plain bars 96.7% -> 97.2%, +10% time. Full runs: runs/bar_checks_2026-11-23/evals.sh (queued 09:36).
**dpo_control at beam 4 on pages (2026-11-23).** Polish dev (gold_2026-11-23b): 5.22 against greedy 5.73, -0.50
[-1.16, +0.03]; 24 pages better, 11 worse. Spec 5 reading (dpo_control_beam4_2026-11-23.sh).
Spec 5: 7.80 against greedy 8.82, **-1.02 [-1.70, -0.37]**. Pooled 6.51 against 7.28 (-0.77). Beam 4 is free
reading quality on both sets, as good as the two-model referee alone (6.41 pooled) with one model: the release
reads at beam 4. With the referee on top, and with the reading checks, next (bar_checks_2026-11-23/evals.sh).
The first checked runs (runs/bar_checks_2026-11-23, stopped 12:15) were void: charged only when a bar ended, a
branch dodged the charge by never ending it, writing hidden rests to the token limit (spec 4: 27 of its readings, none without the checks). A voice is
now charged as soon as it is written past 3/2 of its bar (no restored triplet brings it back), the rest at the
bar's end. Rerun: runs/bar_checks_2026-11-23b/evals.sh (12:25), counting readings at the token limit.
The second run (bar_checks_2026-11-23b) was void too: 22 spec 4 readings at the token limit, now staying in one
bar and starting voice after voice (`backup whole`), each a little over. Now each stretch is settled when it is
finished (the backup after it, or its bar's end), the one being written pays once past 3/2 of the bar and again
for each further bar, and a later stretch's start counts the earlier ones at their restored length (a backup
after a hidden triplet read plain goes back by the bar). Third run: runs/bar_checks_2026-11-23c (12:50).
Spec 4 hidden-tuplet test (clean), seed 0 at beam 4, without -> with the checks (weight 5): two voices 55.4% ->
57.5%, chords of 3+ 74.8% -> 80.9%, tuplet with a hidden number **68.2% -> 74.7%** (greedy 67.5%); no reading at
the token limit. OLiMPiC dev v2 and the pages to follow.
OLiMPiC dev v2 scans, seed 0, bars with the right rhythm, greedy / beam 4 / beam 4 + checks (weight 5): numbers
shown 45.9 / 49.4 / 50.9, a number hidden 53.0 / 57.3 / **72.5**, no tuplets 79.9 / 80.3 / **82.4**; none of 1,422
readings at the token limit. The checks are worth 15 points on hidden-number bars and 2 on plain bars.
**The checks on pages (dpo_control, beam 4, weight 5): neutral.** Polish dev 5.27 against beam 4's 5.22, +0.04
[-0.30, +0.38] (065 gains 4.9, 047 loses 4.4); Spec 5 7.70 against 7.80, -0.11 [-0.59, +0.34]; pooled 6.49
against 6.51. No page reading at the token limit. What the checks fix on crops (hidden tuplets, voices over the
bar) is a small part of what OMR-NED charges on these pages, and a bar made to add up can still be wrong.
Not the release default; kept as `--check-weight` for multi-voice and tuplet-heavy music. Weight 2 on crops next.

## Five checks from saved readings, before the night's queue (2026-11-23 evening)

CPU only, from saved readings (`runs/analysis_2026-11-23/`), to decide which of the TODO's "Next, from 2026-11-23" items
earn GPU time.
**The bar checks on pages** (`checks_on_pages/`). dpo_control's page readings fail the checks less often than seed 0's
crops (bars: greedy 6.3% Polish / 8.8% Spec 5, beam 4 5.6% / 7.9%, beam 4 + checks w5 3.0% / 3.5%, against 11.4% on
crops; tie stops 15.7% / 16.4% at beam 4, 4.8% / 3.4% with the checks). So the checks act on pages, removing about half
the failing bars. Polish, bar by bar against Print gold, beam 4 against beam 4 + checks (47 pages with equal bar
counts, 143 bars differ): bars that failed the checks, 34 changed, 14 better, 6 worse, **-251 units**; bars that passed,
109 changed, 32 better, 39 worse, +85 (the beam's ranking shifted); two pages where the checks changed the bar count
(030 two fewer, 051 one more), +155. Spec 5, page level: pages where 3+ failing bars were removed -0.98 mean (17), pages
with none removed +0.23 (56). The targeted gain is real; churn and changed bar counts cancel it. The loss is in how the
checks steer the beam, not in which reader: seed 0's page run with checks is not needed. Next form: charge only bars the
checks flag, and never let them change a system's bar count.
**The referee over beam 4** (`referee_vs_beam/`). Of the greedy referee's helped bars on Polish (gold_2026-11-23b),
dpo_control at beam 4 alone already reads right 90-94% of the gain (count_fill: seed 0 + dpo 946 of 1,037, engraver +
dpo 1,037 of 1,142). The greedy readers rescue little of what beam 4 loses (122 units count, 21 count_fill). Yet
referees with beam-4 dpo_control first still gain (keep_filled, count_fill; mean page OMR-NED, Polish / Spec 5 /
pooled): beam 4 alone 5.22 / 7.80 / 6.51; + greedy engraver 4.86 (-0.36 [-0.74, -0.04]) / 6.96 (-0.84 [-1.42, -0.36]) /
5.91; **+ four greedy readers (engraver, seeds 0, 2, 1) 4.67 (-0.55 [-0.99, -0.16]) / 6.77 (-1.03 [-1.80, -0.40]) /
5.72**, the best so far (greedy five-reading referee 4.69 / 7.34 / 6.02; Spec 5 -0.56 [-1.03, -0.13]). count is slightly
worse than count_fill on both. Beam-4 second readers are untested; the beam removes tuplet disagreements the count
needs, so greedy seconds may be better.
**Spec 5 by cause on the release reader** (`spec5_causes/`; error_types.py, Spec 5 edits recomputed with today's print
fixes). dpo_control greedy -> beam 4, cost units Polish / Spec 5: multi-voice lost or added 1,780 -> 1,179 / 9,253 ->
7,189; tuplet-only 377 -> 628 (page 110 alone +210) / 9,330 -> 7,788; multi-voice timing 1,453 -> 1,235 / 7,818 -> 7,085.
The beam's largest gain is in multi-voice bars. Spec 5's tuplet-only cost at beam 4 (25.7%) sits on few pages: 10 pages
hold 89%, Czerny Op. 821 43%, its p038 23% alone. By eye, p038 is cadenza runs (20, 23 and 11 thirty-seconds under 8va,
with trills and graces), not hidden triplets; 138300 p009 and Heller Op. 47 pp. 036-037 look alike from their edits, not
checked by eye. A rare, edition-bound class: left for now.
**Multi-voice bars: covered by any reading?** (`multivoice_cover/`, after plain_timing_cover.py; staff-bars with 2+
voices where dpo_control at beam 4 loses or adds notes, cost 3+). Polish 121 bars (cost 1,129), Spec 5 377 (7,111). Some
other of eight readings has the notes right: 45% of bars / 37% of cost, Spec 5 30% / 17%; right and adding up where the
best does not (count-selectable): 9% / 7% of cost. The best's bar does not add up for 53% / 82% of the cost, so the
count sees these bars but has nothing right to pick. The (l) and engraver seeds cover 30-54 bars each, the dpo_control
family 6-25: the hidden-tuplet fine-tune trades away some multi-voice reading. Uncovered Spec 5 cost: five pages hold
61% (Czerny p046, Op. 38 pp. 006-007, Op. 53 pp. 007, 017). By eye (7 bars): rests and sixteenths interleaved in two
voices, a one-beat inner voice entering mid-bar, arpeggios held (gold a voice, readers ties), cross-staff sixteenths on
the upper staff (Op. 38; a gold filing question, not checked), mixed tuplet and grace bars. Eight greedy readings are a
lower bound on reach; on this evidence multi-voice loss is mostly a knowledge gap, not a selection problem.
**Where beam 4 first leaves greedy** (`beam_divergence/`; OLiMPiC dev v2, seed 0, greedy from
stage2_gold_2026-11-21/vote/dev_v2.seed0.jsonl). Bars the beam wins: first divergence at a duration, dot or ratio 52% (of
77), at those plus rests, hidden rests, backup, forward, voice and `measure` 86%; losses 23% and 83% (of 30). Many
crops that differ with no net change first diverge at slurs, ties, marks and `chord`. A rhythm-only beam would lose half
the wins; a rhythm-and-timing beam (branch at duration, dot, ratio, `tuplet:*`, rest, `print-object:no`, backup,
forward, `voice:*`, `measure`; greedy elsewhere) keeps them and stops spending slots on marks.
**Bar checks at weight 2 on crops** (bar_checks_2026-11-23c, seed 0, beam 4; weight 5 in brackets). Spec 4 hidden test:
two voices 57.3% (57.5), chords 79.5% (80.9), hidden number 72.1% (74.7). OLiMPiC dev v2 scans: shown 51.2 (50.9),
hidden 72.5 (72.5), none 82.4 (82.4). No reading at the token limit. Weight 2 does as well as 5 on scans, slightly less
on spec 4's clean crops: the weight is not what limits the checks on pages.
**The best recipe's cost by kind** (`runs/analysis_2026-11-23/best_breakdown/`: error_types.py and concentration.py on the
referee with dpo_control at beam 4 first and four greedy readers, count_fill; Polish on gold_2026-11-23b, Spec 5 with
today's print fixes). Cost Polish 6,049, Spec 5 26,501. Share of cost Polish / Spec 5, and pages holding half of it:
multi-voice lost or added 21.3 / 25.4% (6 / 5 pages); tuplet-only bars 7.8 / 28.2% (2 / 4: Polish 110, 087; Spec 5
Czerny p038 alone 1,746, the cadenza runs); multi-voice timing 12.8 / 21.6% (4 / 4: Spec 5 Op. 38 pp. 006-007 1,900);
slurs, ties, marks 15.6 / 10.9% (11 / 17, spread); pitch 18.0 / 5.6% (8 / 11); plain-bar lost or added 9.6 / 3.9%; plain-
bar timing 12.1 / 3.1%; clef, key, meter 2.2 / 1.1%. Multi-voice bars together 34 / 47%. Everything but marks and pitch
sits on few pages: half of each group on 2-6 pages.
**Timing-only branches, built** (`train/seq/decoding.py`, `seq_pages.py` and `outer_notes.py --branch timing`). A branch
takes its likeliest token or a timing token (lengths, dot, ratios, tuplet:*, rests, print-object:no, backup, forward,
voice:*, measure, end), never another; the mask is cut to the model's own vocabulary (the vocabulary file grew after
(l) was trained: 240 against 309). The eval scripts take one `Decoding` (beam, check weight, branch) in place of
separate arguments. Tests: test_beam (3 new), test_decoding (5). Smoke, 32 OLiMPiC crops: 2 differ from the full beam.
Crop runs at widths 4 and 8: runs/night_2026-11-23/timing_beam_crops.sh.
**The bar checks as a second reader** (`runs/night_2026-11-23/checks_as_second.sh`, no new code): the referee with
dpo_control at beam 4 first and the same at beam 4 with checks (w5) second takes a checked bar only where the plain one
fails, and leaves systems with differing bar counts alone, which is the second form TODO item 3 asked for.
count_fill: Polish 5.04 against 5.22 (-0.19 [-0.43, -0.03]), Spec 5 7.48 against 7.80 (-0.32 [-0.71, -0.01]); count
-0.16 [-0.39, -0.02] / -0.22 [-0.56, +0.03]. The checks' gain is recovered without the churn. Added to the best recipe
as its second reader (six readings: beam 4, beam 4 + checks, engraver, seeds 0, 2, 1; count_fill): Polish 4.62 against
4.67 (-0.05 [-0.16, +0.02]), Spec 5 6.59 against 6.77 (-0.18 [-0.55, +0.16]), pooled 5.61 against 5.72. Not
significant, and it costs a checked read (about 1.7 times the beam's time). For a single model it is the cheapest
gain: one model, two decodings.
**Multi-voice bars: what predicts their cost** (`runs/analysis_2026-11-23/multivoice_features/`; the best recipe; 2,500
staff-bars with 2+ voices, 622 Polish, 1,878 Spec 5; cost = lost or added + timing, 13,761 units; ratios of cost per
gold head with the feature against without, 95% by resampling pages; "together" a Poisson fit over all features).
- **A tuplet inside a voice**: 25% / 24% of bars, **66% of the cost**; 4.1 [2.1, 7.7] alone, 4.4 [2.4, 8.5] together.
  Holds on each set (Polish 2.3, Spec 5 4.5), without Czerny Op. 821 (4.7), without the ten costliest pages (2.9, still
  49% of cost). By eye (Op. 38 p006, Czerny p046, Op. 53 p007): inner-voice triplets, mostly numbers not drawn or drawn
  only at first, interleaved with rests, under a melody. In (l)'s training mix 4.5% of multi-voice bars (hidden
  number 1.5%), against 24% in dev: about five times rarer.
- 3+ voices 3.4 [1.7, 6.8] together, but 2% of bars and 6% of cost, and 5% of training's: a model question, small.
- Notes per quarter (per doubling) 1.8 [1.0, 3.1]; **visual density (heads per interline of width) 0.51 [0.27, 0.95]**:
  holding the rest fixed a denser bar costs less per head. Visual crowding is not the cause; busy music is.
- No effect distinguishable from none: a voice entering late, rests in an inner voice, shared heads, ties and held
  notes, chords in the inner voice, grace notes; far pitches (a cross-staff proxy) 1.4 [0.9, 2.2].
So most of the multi-voice cost is the hidden-tuplet problem again, inside a voice of a two-voice staff, a texture
training rarely shows. The coverage check's "knowledge gap" fits a data gap. Hidden and printed numbers were not told
apart from the parsed gold.
**Multi-voice bars, the teacher-forced probe** (`runs/analysis_2026-11-23/multivoice_probe/probe.py`, seed 0, OLiMPiC dev
v2 scans, 1,403 crops, 19 left out for differing bar counts; 1,794 bars with a staff of 2+ voices, 479 losing notes read
greedily, 1,122 notes lost of 31,492). Fed the label up to each note it lost on its own, the model's first choice is that
note **80.9%** of the time and it is in the top 4 **94.0%**. Where fed it still misses, it mostly writes another pitch
(164 of 214); it leaves the voice (rest, hidden rest, backup, forward) for 34 notes, 3% of the lost. So about four in
five lost notes are lost to what the model wrote earlier in the bar, not unknown to it. Bars that lose notes are harder
fed too (a note's first choice wrong 6.7% against 1.7% in bars that keep theirs). Caveat: a lost note is matched to the
bar's first note of its pitch, an approximation. With the feature analysis: the earlier error is likely the inner
voice's tuplet (a ratio left out shifts the voice, and its later notes are then dropped or moved); not yet shown, the
first fed error in those bars would show it.
**The probe's first fed error** (`multivoice_probe/seed0_first_error.txt`): in the 479 OLiMPiC dev v2 multi-voice bars
that lose notes read greedily, the first token where the fed first choice differs from the label is: a pitch for
another pitch 90; a non-note token (mostly a hidden rest or a clef) for a backup, forward or voice 42, for a pitch 36,
for a rest 18; a duration for another 32; marks and chords about 90; none 11. Only 69 of the 479 bars hold a tuplet ratio.
**Correction to "the earlier error is likely the inner voice's tuplet" (above): not on OLiMPiC.** There the note-losing
multi-voice bars are mostly tuplet-free, and their first errors are spread over pitch, voice structure, lengths and
marks. The feature analysis's tuplet finding is about Polish and Spec 5's cost, where tuplet bars carry 66% of the
multi-voice cost; the two sets differ in texture. The fed-first-error is also not the free reading's first error. The
81% "fed right" holds for OLiMPiC's losses as a whole, not shown for tuplet bars apart.
**Multi-voice cost outside tuplet bars, by page and by eye** (TODO item 8; multivoice_features/polish.jsonl and
spec5.jsonl, staff-bars with 2+ voices and no tuplet in a voice: 1,888 bars, 6,768 units of the best recipe's cost).
Concentrated: Spec 5 Op. 53 p017 21%, Czerny Op. 821 p046 9% and p049 5%; half on 8 pages. By eye, the two leading
pages are one texture, **interlocking voices**: a sixteenth figure whose notes alternate between two voices, each of
them full of hidden rests in the gold. Op. 53 p017: the accompaniment's sixteenths alternate between the hands, the
bass staff's D# and the treble's chords on alternate sixteenths, beamed together (gold: 16r and chords against 16ryy
in each spine). Czerny p046: under a held chord, an inner figure whose stem-up F#s alternate with stem-down E#, G, E
(three voices on the staff). The best recipe's reading of p046's first bar keeps the held chords and the stem-down
voice and drops the stem-up F#s entirely. Not yet measured how common the texture is in training; Verovio would draw
it from a two-voice bar with alternating rests.

## The learned chooser's first checks (2026-11-23 night; TODO item 5; runs/analysis_2026-11-23/chooser/)

**5a, headroom** (`headroom.py`, ledger.py's method for N readings; the best five: dpo_control at beam 4, engraver,
seeds 0, 2, 1). Mean page OMR-NED gained over dpo_control at beam 4 alone, Polish (47 of 49 pages counted) / Spec 5
(85 of 90): count_fill -0.53 / -0.91 (the measured -0.55 / -1.03: the ledger is sound); a perfect chooser per bar
-1.96 / -2.48; per staff-bar -2.08 / -2.58. About 1.4-1.6 left beyond count_fill on each set, far above the 0.3 stop.
Where it is left (units): Polish none adds up 367 (32 bars), one adds up 311 (47), 2+ add up 1,182 (403); Spec 5 2,166
(96), 994 (135), 3,626 (776). Most is in bars where 2+ readings add up, where the count has nothing to say. Choosing
each hand apart adds about 0.1: not worth it.
**5b, rules with no training** (`vote_rules.sh`; count_vote's majority and both, and the new count_fill_agree:
count_fill with agreement breaking ties among readings that add up). Polish, against count_fill (4.67): majority
5.09 (+0.42 [+0.05, +0.83]), both 4.93 (+0.26), count_fill_agree 4.66 (-0.01 [-0.12, +0.12]); Spec 5 (6.77): +1.16
[+0.42, +1.99], +0.99, -0.11 [-0.30, +0.05]. Agreement between readers is no chooser: the readers share their
mistakes (four of five are (l) or fine-tunes of it), so the majority is often wrong together.
**5c, a likelihood signal** (`cross_score.py`: every reader's reading of each system fed to each of the five models,
one forward pass, per-bar log-probabilities; `bar_signal.py`: AUC of ranking the cheaper of two readings of a bar
higher, over pairs whose costs differ). Polish, 482 differing bars: log-probability summed over the five models AUC
0.648 overall, **0.660 where 2+ readings add up**, 0.619 where none does; mean per token 0.651 / 0.668; the worst
token 0.629; the reading's own model 0.566 (other models' 0.652: a model rates its own reading too well); agreement
0.556; adds up 0.583; fewer tokens 0.491 (not a length effect). As a rule (among readings that add up, else all, the
highest summed log-probability): +391 units over count_fill, 21% of the oracle's gap on these bars.
Spec 5 (1,007 differing bars): summed log-probability AUC 0.645, **0.671 where 2+ add up**; per token 0.654 / 0.673;
yet as a rule the summed log-probability loses 2,258 units against count_fill (per token +345). On pages (`likely_pages.py`,
count_fill with the likelihood choosing among readings that add up; `--none fill` keeps count_fill where none adds up):
| tie-break | Polish | Spec 5 |
|---|---|---|
| count_fill (the best recipe) | 4.67 | 6.77 |
| summed log-probability | 4.36 (-0.31 [-0.57, -0.09]) | 7.22 (+0.44 [-0.22, +1.27]) |
| summed, also where none adds up | 4.34 (-0.34 [-0.59, -0.10]) | 7.34 (+0.57 [-0.22, +1.49]) |
| per token | 4.50 (-0.17 [-0.41, +0.07]) | 6.77 (+0.00 [-0.34, +0.39]) |
The summed log-probability favours the shorter bar, and on Spec 5 the shorter bar is often one that left out its tuplet
ratios: the two sets pull opposite ways on length.
**5d, a learned chooser** (`fit_chooser.py`: pairwise logistic regression on the bar-relative features above, pairs
weighted by their cost difference, held out by group: each Spec 5 edition, Polish in five random groups; 25 groups,
1,489 bars). Held-out units over count_fill, Polish / Spec 5: L2 0.001 +36 / -390; 0.01 +29 / -33; 0.1 +96 / +651;
1.0 -177 / +938; choosing among readings that add up, 0.1 +74 / +391, 1.0 +7 / +1,024 (0-15% of the oracle's gap).
Weights (L2 1.0): adds up +0.23, log tokens +0.14, other models per token +0.10, per token +0.09, agreement +0.07, sum
+0.07. **Verdict: the likelihood signal is real (AUC 0.65-0.67 in the bars the count cannot decide) but weak, and no
rule or linear chooser improves both sets; not adopted.** The oracle's gap (1.4-1.6 a set) stays, but these features
do not reach it. Untried: features of what a bar holds (tuplet ratios, voices, rests against the meter), a chooser
per error kind, more readers that differ in kind rather than in seed.
**Interlocking voices in training** (`runs/analysis_2026-11-23/interlocking/frequency.py`: a stretch between backups
that turns between notes and hidden rests 3+ times, on (l)'s mix as gap_frequency samples it): 0.05% of bars, 0.1% of
crops (OLiMPiC 0.28% of bars, unmarked 0.29%, the PDMX renders 0.02-0.04%, GrandStaff and MusiCorpus none). In dev
it fills whole pages (Op. 53 p017, Czerny p046, p049: 35% of the non-tuplet multi-voice cost). Training all but never
shows it. A data gap like the inner-voice tuplets, narrower: a set of it would have to be made (MusicXML with two
voices alternating notes and hidden rests, within a staff and across the staves, drawn by Verovio).

## Why tuplets inside multi-voice bars fail (2026-11-23 night; TODO item 6a-b; runs/analysis_2026-11-23/tuplet_voice_failures/)

612 dev staff-bars with a tuplet in a voice of a 2+ voice staff; failing = lost or added + timing cost 3+, the best
recipe. **6a** (`classify.py`, from the edits), bars / share of their cost, Polish | Spec 5: only the ratio missing 8 /
5% | 78 / 7%; ratio and notes wrong 12 / 44% | 84 / **75%**; notes wrong, tuplet right 15 / 31% | 52 / 13%; other 5 /
20% | 26 / 4%. In Spec 5's "ratio and notes" bars a voice is dropped in 53 of 84, and the group holds a hidden rest
(in the gold: a note the print draws on the other staff) in 57. Failure rate by the tuplet's voice: Spec 5 first voice
54%, later 51%; Polish 30% / 11%: the backup into a later voice is not the culprit. Where only the ratio is missing the
reading made its bar add up some other way (69 of 78), so imply_tuplets never fires; mostly groups of six or more.
The page rule RUNS_OF_THREE (off since 2026-11-20, the user's call) would change 22 of the 84 "ratio and notes" bars
holding 34% of their cost; whether rightly, not scored.
**6b** (by eye, 15 bars closely and about 20 more alike: Op. 38 pp. 005-007, Trente études Op. 46 p017, Op. 53 p007,
138300 p009, Op. 85 p002, Polish 087): 14 of 15 print no 3 on the bar; only Polish 087 prints its 3s (mixed values).
Kinds: triplet groups split across the staves 7 (Op. 38, Op. 85), groups opening with a printed rest 7 (Trente, Op. 53,
138300). What the reader writes: on Op. 38 it marks the first half of a six-note group as a triplet and writes the
other half (the note on the other staff and two more) plain; elsewhere it drops a beat of notes so the bar adds up as
plain sixteenths; on 138300 it misreads the beam count.
**The link that breaks:** hidden-number triplets split across the staves or opening with a rest, which are not one
beam group of 3, 5 or 6 equal notes, so neither the model nor imply_tuplets sees a group. A data gap, not voice
serialization. Note for item 3: its crops were picked as a tuplet inside one staff's voice; cross-staff split groups
may be few among them.
**Do the training sets show these groups?** (`cross_staff_pool.py`; token scan for tuplet groups whose notes stand on
both staves.) In every training set together, 318,463 crops: 432 hold a tuplet group split across the staves, 288 with
its number hidden (0.09%; many are one piece in several render styles). The inner-tuplet specialist's crops (item 3)
hold such groups in 3.6% of crops (1.3% of their groups); rest-opening groups are common there (12.5% of groups, 29% of
crops). So item 3 trains on the rest-opening kind and hardly at all on the split kind, which carries most of Op. 38's
and Op. 85's cost. Item 3 left as defined (a change now would confound it); the split kind needs a set made for it.

## Tuplets inside a voice, teacher-forced, printed against hidden (2026-11-23 night; TODO item 6c-d)

`runs/analysis_2026-11-23/tuplet_voice_probe/probe.py`: the same held-out rendered systems with numbers drawn
(printed_tuplets_2026-11-19, 278) and hidden as engravers hide them (held_out_2026-11-20/hidden_tuplets, 271); each bar
with a tuplet put in a kind by its label (the tuplet's staff holds one voice, or 2+); read greedily on its own, and fed
the label. Seed 0:
| | printed: bars, right on its own | hidden: bars, right on its own |
|---|---|---|
| one-voice tuplet | 366, 92.3% | 358, 50.3% |
| tuplet inside a voice | 130, **44.6%** | 121, **28.1%** |
Fed the label, the ratio token is the first choice 98.0-99.6% with numbers drawn and 93.5-96.1% hidden (first voice
96.1%, later voice 93.5%; mean probability 0.84-0.90). Bars with no fed error at all: one-voice printed 324 of 366,
hidden 204 of 358 (the first fed error then mostly a ratio the model would skip: ratio -> stem/beam 94); inside a voice
printed 59 of 130, hidden 38 of 121, the first fed errors spread over pitch, lengths, voice structure (backup, forward,
voice) and the ratio.
- **With the numbers drawn, a tuplet inside a voice is read right less than half as often as a one-voice tuplet**
  (44.6% against 92.3%): the polyphony costs more than hiding the number does (one-voice 92.3 -> 50.3). Hiding
  costs the multi-voice bars a further 16.5 points.
- Fed the label, the model mostly knows the ratio, even hidden. In multi-voice tuplet bars it makes some error in
  more than half the bars even when fed, of every kind, not mainly the ratio.
- Not yet measured: multi-voice bars without tuplets on the same systems, which says whether the 44.6% is tuplets
  in polyphony or polyphony alone.

## The timing-only beam on crops (2026-11-23 night; TODO item 2; runs/night_2026-11-23/timing_beam_crops.sh)

seq.decoding `--branch timing` (a branch takes its likeliest token or a timing token), seed 0, against the full beam
4 on the same crops. Width 4: spec 4 hidden test, hidden number 68.8% (full beam 68.2%), two voices 55.5 (55.4), chords
75.0 (74.8); OLiMPiC dev v2 scans, bars with the right rhythm, shown 50.3 (49.4), hidden 54.3 (57.3), none 80.0 (80.3).
At width 4 it is no better than the full beam (hidden-number bars 3 points lower, 440 bars). Its one remaining use is a
wider beam at the same cost: width 8 is running; dpo_control's pages at width 4 are not worth reading.

## The best recipe's harmful swaps (2026-11-23 night; runs/analysis_2026-11-23/harmful_swaps/)

Referee with dpo_control at beam 4 first and four greedy readers (count_fill, keep_filled). Swaps taken, Polish / Spec 5:
116 / 265; helpful 55 bars 1,220 units / 119 bars 4,206; harmful 31 bars 572 / 58 bars 1,121; net +648 / +3,085.
Nearly every kind of swap is net helpful: dropping the first's tuplet ratios is harmful in 17 / 22 bars (225 / 506 units)
but net +132 / +1,651; where none adds up net +61 / +154. Only "more notes" (+38 / -43) and "seed 0's bar" (+45 / -46)
come out about even. The costliest harmful ones (from token sequences against costs, not by eye): a first bar exactly
right, often with hidden triplets the count cannot confirm, replaced by a plain one (17 harmful swaps replaced a bar of
cost 0); a cross-staff triplet group half un-tupleted (Op. 38 p007); an octave error in the taken bar (Polish 069). Every
guard estimated from the per-bar costs loses on one set; the one the pattern suggests (count_fill_keep_hidden: where none
adds up and the first holds hidden ratios, keep it), built as pages: Polish 4.73 (+0.06 [-0.19, +0.38]), Spec 5 6.91
(+0.14 [-0.01, +0.38]) against count_fill. Not adopted: the harmful swaps are the price of the helpful ones, and nothing
in a bar's ratios, notes, rests, voices or reader separates them.

## Two voices without a tuplet: what the wrong bars hold (2026-11-23 night)

The per-bar probe (`tuplet_voice_probe/bars.py`, seed 0, the held-out rendered systems with numbers drawn): bars read
right on their own, one voice no tuplet 96.3% [94.0, 98.3] (511), **two voices no tuplet 70.9% [61.9, 80.6]** (158),
one-voice tuplet 92.3% (366), tuplet inside a voice 44.6% [35.0, 55.1] (130). Polyphony costs 25 points by itself; a
tuplet in it costs 26 more, against 4 in one voice: they compound. By what the other voice does (tuplet bars): also
tuplets 12.5% (16 bars), short notes 29.2% (24), long notes 54.4% (90): the busier the other voice, the worse, rather
than two time grids as such. Failing bars read right when fed the label: 6.9% (tuplet inside a voice), 6.5% (two voices
without one): the errors are made in the bar, not carried in from earlier ones. (A "notes moved to another voice"
count came out 3 to 1 against lost or added, but it compares voices by their rank in the bar and so counts a voice
order change as every note moved: not trusted.)
On OLiMPiC dev v2 scans (seed 0's greedy readings, label and reading bars paired by index): two-voice bars without a
tuplet 1,764, right 63.8%. Of the 639 wrong: pitches differ 243 (38%); the same pitches, with drawn note onsets, note
lengths and drawn rests all the same 66 (10%: the bar written another way, hidden rests, forwards, voice order:
likely no error in the music); same onsets and drawn rests but other lengths 112 (18%); onsets differ 180 (28%); a
voice merged into chords 22 (3%), the reading with fewer voices 126 (20%).
**Do the "written another way" two-voice bars cost anything?** (`runs/analysis_2026-11-23/two_voice_encoding/`.) Each
OLiMPiC bar of the two kinds above made a one-bar score from its label and from the reading (delinearize) and scored
with omr_ned (MusicXML both sides): same music 66 bars, 32 at 0, mean 2.0; same onsets, other lengths 112, 56 at 0,
mean 1.3. The charged ones, by eye: a hidden rest in the label against a forward in the reading (4.4 on one bar), the
two voices of a staff in the other order (7.5), and in "other lengths" real misreads (a quarter for an eighth, a half for
a quarter). So the rhythm check overstates two-voice failure by about half of these 178 bars. On the dev sets the
gap convention costs nothing: the best recipe's pages with every forward rewritten as a hidden rest
(`forwards_as_rests.py`, 248 forwards) score Polish 4.67 against 4.67 (+0.00 [+0.00, +0.01]), Spec 5 -0.00: kern
gold has no forwards and the scorer sees both as nothing drawn. Two-voice cost on the dev sets is misreading, not
convention.
**dpo_control on the same probe** (`tuplet_voice_probe/dpo_control.txt`), bars read right on their own, seed 0 ->
dpo_control: printed one-voice 92.3 -> 92.3, printed inside a voice 44.6 -> 44.6; hidden one-voice 50.3 -> **76.0**,
hidden inside a voice 28.1 -> 38.0. The hidden-number fine-tune closes most of the hiding penalty where the tuplet
stands alone and leaves the polyphony penalty exactly where it was: with the numbers drawn, tuplets inside a voice stay
at 44.6% for both. What is left in multi-voice tuplet bars is the polyphony, not the hidden number.
**The per-bar probe on the hidden set** (seed 0, `hypotheses.py`): one voice no tuplet 95.3%, two voices no tuplet
72.7% [63.3, 81.4] (the printed set's 70.9 again: the polyphony penalty does not depend on the systems' tuplets), one-
voice tuplet 50.3%, tuplet inside a voice 28.1%. By the other voice: also tuplets 9.1% (11 bars), short notes **5.0%**
(20), long notes 35.6% (90); printed 12.5 / 29.2 / 54.4. A tuplet beside a busy voice is read right almost never once
its number is hidden. Failing bars read right when fed: 8.0% (4.8% for two voices without a tuplet). The reading's first
departure from the label in failing bars: a tuplet ratio 40 of 87 (the hidden ratio left out, in the first written
voice 20, a later one 17, 3 more), a pitch 22.

## The engraver run at beam 4 as second reader (2026-11-24 00:01; TODO item 1; runs/night_2026-11-23/engraver_beam4.sh)

Referee (keep_filled, count_fill), dpo_control at beam 4 first: with the engraver run read at beam 4 second, against
the same with its greedy reading second: Polish 5.03 against 4.86 (+0.17 [-0.11, +0.56]), Spec 5 6.82 against 6.96
(-0.14 [-0.44, +0.13]); pooled 5.93 against 5.91. No gain: a second reader read at beam 4 is no better than read
greedily, so the seeds are not read at beam 4. The best recipe keeps its greedy second readers.

## The inner-voice tuplet specialist (2026-11-24 01:27; TODO item 3; runs/night_2026-11-23/inner_tuplets.sh)

(l) seed 0 + 1,500 steps on 7,472 crops: those with a hidden-number tuplet inside a voice of a 2+ voice staff from the
number-hiding rendered sets, and as many two-voice PDMX crops. Read greedily.
| | Polish | Spec 5 |
|---|---|---|
| alone, against dpo_control greedy (5.73 / 8.82) | 5.21 (-0.52 [-1.17, +0.07]) | -0.26 [-0.87, +0.30] |
| second after dpo_control at beam 4 (5.22 / 7.80) | 4.93 (-0.29 [-0.60, -0.06]) | -0.50 [-0.91, -0.17] |
| sixth in the best five (4.67 / 6.77) | 4.68 (+0.00) | +0.04 [-0.04, +0.18] |
A real second reader, but weaker than the greedy engraver run in that place (-0.36 / -0.84), and nothing on top of the
five. Alone, its share of Spec 5's cost in multi-voice bars with notes lost or added rises (26.6% -> 32.4%).
**By kind of tuplet bar** (`runs/analysis_2026-11-23/specialist_by_kind/by_kind.py`; staff bars with a tuplet in a
2+ voice staff, lost or added + timing, specialist alone against dpo_control greedy; "split" = a group holds a hidden
rest, in the gold a note drawn on the other staff): Polish rest-opening 279 -> 155, single-staff 347 -> 455, split 726 ->
512; Spec 5 rest-opening 2,107 -> 2,734, single-staff 2,163 -> 2,184, split 7,159 -> 7,113. No kind improves on both
sets. Read with the probe (dpo_control leaves printed tuplets inside a voice at 44.6%), more hidden-tuplet data
does not reach these bars: the TODO's third case, so no second seed and no scale-up.
Width 8 (02:19): spec 4 hidden number 69.7% (full beam 4: 68.2), two voices 56.1 (55.4), chords 76.2 (74.8); OLiMPiC dev
v2 scans shown 50.3 (49.4), hidden 54.5 (57.3), none 80.2 (80.3). No better than the full beam at width 4 on the
scans, slightly better on spec 4's 39 hidden bars. **Not adopted**: a branch set restricted to timing tokens reaches no
reading the full beam misses. (Its code stays: `--branch` in seq.decoding, tested.)
**Two-voice failures by kind, a first look** (`runs/analysis_2026-11-23/two_voice_eye/`; 40 OLiMPiC dev v2 bars seed 0
misreads, stratified: 15 pitches differ, 15 onsets differ, 10 lengths differ; judged from the label-reading token diff,
only 6 checked against the image, so a weak tally): an inner or extra voice dropped 9 (short stem-down figures of 1-3
notes entering mid-bar under chords or a melody; one cross-staff); a late voice placed at the wrong onset 6; a note
length misread 5; one voice's notes written as chord members of the other 4; voices restructured in dense layered
figuration 4; convention only 4; dot missed 2; pitch, clef, rest, staff 1 each; a false tuplet 1; a label artifact 1.
The leading kind, short inner voices dropped, reads like a data gap (clear print); it sits against the feature
analysis, where a late-entering voice did not predict cost on the dev sets (1.0 [0.6, 1.9]): to check before building
anything for it.
**The same 40 bars judged against the images** (`two_voice_eye/bars_seen.py`, barlines found for 36 of 40;
`tally_seen.txt`): the print matches the label only in 25, the reading only in 7, both in 7 (convention), neither in 1.
17 of 40 changed kind once seen. Kinds: inner voice dropped 7 (stem-down notes under a melody; voices on stems shared
across the staves); **label wrong 6** (a dot the print does not draw, a wrong pitch, an undrawn duplicate note);
convention only 6; voice entry at the wrong onset 5; chord against voice where the print shows a chord 3 (the reading
right); length, restructured, shared notehead, rest 2 each; clef, cross-staff note, duplicated note, merged chord, dot 1
each. So of OLiMPiC's two-voice "failures" about 25 in 40 are reading errors; 7 in 40 are OLiMPiC label errors and 7
convention. The real ones lead with dropped short inner voices and late voices at the wrong onset. OLiMPiC dev v2's
labels disagree with the print often enough to bias crop-level measures (and its training labels likely alike).

## Split-triplet specialist (2026-11-24, night run, TODO item 4b)

(l) seed 0 + 1,500 steps on `*_split_triplets_v3` (6,976 crops: hidden-number triplets whose group runs across the
staves, a note drawn on the other staff and a hidden rest in its place) and as many two-voice PDMX crops
(`specialist_ft.py --kind sets`; `runs/night_2026-11-23/specialist_sets.sh`, RUN=split_triplets_specialist). Page
OMR-NED, B - A with 95% intervals by page; pooled = mean of the two sets, resampled within each
(`runs/analysis_2026-11-23/pooled/pooled.py`, ned_costs edit files):

| recipe | against | Polish | Spec 5 | pooled |
|---|---|---|---|---|
| alone (greedy) | dpo_control greedy | -0.13 [-0.95, +0.68] | -0.33 [-0.90, +0.22] | -0.23 [-0.73, +0.26] |
| second after dpo_control beam 4 | dpo_control beam 4 | -0.21 [-0.52, +0.04] | -0.92 [-1.52, -0.45] | -0.57 [-0.89, -0.29] |
| sixth in the best five | best five | +0.01 [-0.04, +0.07] | -0.25 [-0.63, -0.02] | -0.12 [-0.30, +0.00] |

As second reader it matches the greedy engraver in that place (-0.36 / -0.84) and beats the inner-tuplet specialist
(-0.29 / -0.50). Sixth in the best five: Spec 5 cost 26,501 -> 25,411 (-4.1%), Polish flat (6,049 -> 6,052); the
pooled interval touches 0, so by the dev rule not yet adopted.
**By kind** (`specialist_by_kind/by_kind.py`, alone against dpo_control greedy, lost or added + timing): split bars
improve on **both** sets, Polish 726 -> 478 (better 9, worse 4), Spec 5 7,159 -> 5,852 (better 67, worse 51); rest-
opening Polish 279 -> 174, Spec 5 2,107 -> 2,465; single-staff worse on both (347 -> 454; 2,163 -> 2,528). The first
specialist whose target kind improves on both dev sets: the data gap reading holds for split triplets (0.09% of
training crops). Costs elsewhere (single-staff tuplet bars) are what the referee must keep out.

## Release candidates on two more sets (2026-11-24, TODO item 7)

`runs/night_2026-11-23/third_set.py` (cut to two candidates for time): dpo_control at beam 4 alone against the five-
reader referee (dpo_control beam 4 first, then greedy engraver, seed 0, seed 2, seed 1; keep_filled, count_fill). Note
F1 over all notes, and F1 by item minus dpo_b4's with a 95% interval by resampling items.

| set | dpo_b4 | five | five - dpo_b4 | best single other reader |
|---|---|---|---|---|
| OLiMPiC dev, first 25 songs | 0.9470 | 0.9533 | +0.0061 [+0.0010, +0.0113] | seed1 0.9443 |
| Mutopia dev, first 10 pieces | 0.8656 | 0.8731 | +0.0043 [+0.0000, +0.0093] | seed0 0.8730 |

The referee is ahead on both sets, as on Polish and Spec 5 (four of four); its gain is small but the interval excludes 0
on OLiMPiC and touches it on Mutopia's 10 pieces. On Mutopia beam 4 is the *weakest* single reader (the greedy readers
0.8685-0.8730), unlike OLiMPiC, where it leads every greedy one: beam 4 alone is not a safe release on scores unlike
the dev sets. The five-reader referee is the release recipe these numbers support (five reads per page: about 5x the
greedy cost).

## Interlocking-voice specialist (2026-11-24, night run, TODO item 4b)

Same recipe as the split-triplet specialist, on `*_interlocking_v3` (15,295 crops) and as many two-voice PDMX crops
(RUN=interlocking_specialist). B - A, pooled as above:

| recipe | Polish | Spec 5 | pooled |
|---|---|---|---|
| alone, against dpo_control greedy | +1.96 [+0.75, +3.45] | +5.08 [+3.32, +6.96] | +3.52 [+2.46, +4.72] |
| second after dpo_control beam 4 | -0.10 [-0.44, +0.18] | -0.22 [-0.70, +0.18] | -0.16 [-0.45, +0.09] |
| sixth in the best five | +0.04 [-0.04, +0.13] | -0.01 [-0.05, +0.03] | +0.01 [-0.03, +0.07] |

Alone it is much worse (Spec 5 cost 34,806 -> 53,761; tuplet-only bars rise to 38% of it): 1,500 steps on a set
with no tuplets in its new voices unlearns hidden tuplets. It does not fix the texture it was built for either: Polish
Op. 53 p017, the largest interlocking page, 258 -> 380. **Not adopted**; the set as built (its new voice stops after
its run, bar fill 0.90) does not teach the texture. Before another attempt: check by eye whether the rendered
interlocking resembles Op. 53 p017 and Czerny p046/p049 at all.
**Seed 1** (2026-11-24 05:32, RUN=split_triplets_specialist_seed1, `specialist_sets.sh` SEED=1): alone Polish +0.08,
Spec 5 -0.26, pooled -0.09 [-0.61, +0.42]; second after beam 4 -0.28 [-0.61, -0.02] / -0.83 [-1.41, -0.35], pooled
-0.56 [-0.88, -0.27]; sixth in the best five -0.01 / -0.14, pooled -0.07 [-0.19, +0.00]. By kind, split bars again
better on both sets (Polish 726 -> 415, better 10 worse 2; Spec 5 7,159 -> 5,587, better 70 worse 39), single-staff
again worse (Polish 347 -> 532), rest-opening mixed (Polish 279 -> 229, Spec 5 2,107 -> 3,127). **Replicates**: the
split set teaches split triplets, and the fine-tune costs other tuplet bars. As a sixth reader both seeds sit just
short of the rule (upper bound +0.00). The way to keep the gain without the cost is the set in the main training mix,
not a specialist.

## Multi-voice work moves to MULTI_VOICE.md (2026-11-24, the user)

From here on every multi-voice result (voices on a staff: dropped, merged or misplaced voices, tuplets inside a voice,
interlocking voices, the voice-entry probe) is logged in `MULTI_VOICE.md`, which also summarizes every earlier
multi-voice result from this log. Other work stays here.

## The metric is OMR-NED with --voicing (2026-11-24, the user)

From now on every score reported or decided on (dev sets, A/B tests, adoption, benchmarks, cost breakdowns) is
`eval/omr_ned.py --voicing`, with the set's usual flags. The authors' default pools a bar's notes and pairs them by pitch
and onset: a note in the wrong voice costs nothing, and one wrong length is charged again for every later note it
shifts. `--voicing` compares each voice as a sequence (voices paired at least cost, their numbers ignored), so wrong
grouping is charged and a shift once. The default stays only as a labelled internal diagnostic; this reverses the
2026-11-17 decision that `--voicing` was a diagnostic. Every number above this section is the default metric: rescore
both sides before comparing against one. `scripts/benchmark_pages.sh` and the cost breakdowns do not pass `--voicing`
yet.

## Marks work moves to MARKS.md (2026-11-24, the user)

From here on every result on marks (slurs, ties, beams, articulations, grace notes, ottavas) is logged in `MARKS.md`,
which also summarizes the earlier mark results from this log. Its first entry: marks under `--voicing` (31% of
Polish's cost, 23% of Spec 5's) and ties and slurs matched arc by arc, with a page-assembly bug found
(`pair_slurs` crosses two voices' slurs on one staff).

## Where the reader's OMR-NED comes from: Problem Reviews (2026-11-29)

Problem Review https://claude.ai/artifact/HK8V1bZVxhpkpFMRadY32G, from the 2026-11-24 Voicing rescore
(`runs/analysis_2026-11-24/voicing_rescore/`, `error_types.py`). Single pass (dpo_control, beam 4): Polish 3.06 mean page
(3,354 units), Spec 5 4.01 (12,661); voting (the five-reader referee) 3.08 / 3.80. Shares, both sets averaged: multi-voice
staves 43%, marks 27%, plain one-voice bars 9%, pitch 8%, bars and signatures 7%, tuplet bars on one-voice staves 6%.
Voting saves 6% on Spec 5 (plain bars -387, multi-voice -262) and costs 1% more on Polish (multi-voice +191). Sub-reviews:
multi-voice https://claude.ai/artifact/T2VxzZS4SzwXMseEThn1sF (+ https://claude.ai/artifact/EwXiD4Af6xwL1DJtR6VNDa), marks
https://claude.ai/artifact/8sXywGveRdHPuETAvQMMgr (+ slur ends https://claude.ai/artifact/C6duRhRPzgw7h517cWzqrz), pitch
https://claude.ai/artifact/UZGKzze6roGo1iDTLpV1Cb (+ https://claude.ai/artifact/GxZCPbQiqZ2jHT6x4azAyP), hidden tuplets in the
base reader https://claude.ai/artifact/DsqnsMJVxKT5t4j83z7hkL.

**Hidden tuplets, base reader** ((l) seed 0 alone, greedy, no repairs): 45.1% of Polish's 153 and 28.8% of Spec 5's 951
hidden-tuplet bars right; those bars cost 21% / 44% of the pages. 55-63% of it is the overfull bar closed with the group read
plain. dpo_control alone: 64% right on Spec 5 at beam 4, but tuplets written into 32-44 plain bars (525-697 units) against seed
0's 9 (207); voting 10. The fine-tune moves the prior toward "tuplet" without counting (the user: a tuplet hallucinator; fix it
another way).

**Found:** `ned_costs.py` records every note's onset as 0 under Voicing (musicdiff fills `note_offset` only outside Voicing),
so `root_causes.pair_kinds` pairs a lost and an added note of one length as a misread (about 130 units filed as pitch). Totals
are unaffected. A scratch copy recording `general_note.offset` is rescoring the four readings. `arcs.py` places a grace note at its
main note (about 60 of MARKS.md's "wrong end" slurs are not errors). Rescored with onsets (scratchpad `rescore_onsets/`, totals identical): pitch
7.7% of cost (was 8.3%), multi-voice 43.6%; about 100 units moved from pitch to notes lost or added. Plain bars and bar
structure: https://claude.ai/artifact/Ks7hmpZi89nLy7G4kbWGyy (largest: tuplets invented in plain bars, 35 / 426 single pass,
15 / 97 voting; Czerny 038's bars split at a system break, 259). Ranked atomic problems are in section 4 of the top review:
hidden tuplets read plain about 3,500 units in all; tuplets invented 762 single pass, 170 voting (-540 of voting's 758 on Spec 5). The committed slur-pairing fix is not in the 2026-11-23
readings (re-joined: Polish -13, Spec 5 -66, none worse).

**Beams the delinearizer mends are now counted and logged (2026-11-30, the user's loud-fallbacks rule).**
OLiMPiC's delinearizer silently mends unbalanced beam tokens: a beam:end with no beam open is taken as closing beams it
pretends were open, and a beam still open at a backup, forward or barline is dropped. `seq_predict.BeamMendingDelinearizer`
(a subclass; OLiMPiC's code untouched, output unchanged, tests in eval/test_seq_predict.py) records each mend;
`delinearize` logs each as a warning, and seq_pages' page lines report "N beams mended". On the saved dpo_control beam-4
readings: Polish 26 mends (13 dropped open, 13 closed unopened; 7 on grace notes), most on 017 (8) and 065 (7); Spec 5 41
(19 / 15; 1 grace), most on Op. 38 p020 (11) and Op. 46 p017 (5). Found by "reader's beam marks wrong, notes right"
(https://claude.ai/artifact/LwrnYCXXvzFkMVo3qhinVa). Later the same day, beam tokens on chord members and rests, which
the delinearizer ignores, were added to the count (Spec 5: 7 of the 41).

**musicdiff voice-pairing bug fixed in the scorer (2026-11-30, the user: "the musicdiff bug is bad. fix that").**
musicdiff's `_voices_coupling_recursive` tested `compare_to[0] != original[0]` where it means the gold voice it pairs
(`c`), so when a bar's first reading voice equalled gold's first voice, pairing it with any gold voice was free (a melody
written twice stood in for a dropped inner voice at no cost). `omr_ned.with_voices_paired_by_cost` restates the search with
the right test, installed in `authors_metric()`; 3 tests in eval/test_omr_ned.py (the copied melody failed at cost 0 before).
Full dev rescore, whole-page, slurs by note, today's print fixes, published pairing vs fixed: Polish unchanged (0 pages);
Spec 5 single pass 12,462 -> 12,652 (+190, page mean 3.945 -> 3.997, 12 pages; Czerny Op. 821 p046 +97), voting 11,723 ->
11,970 (+247, 3.741 -> 3.813). No page lowered. Every number logged before 2026-11-30 01:00 is slightly low on Spec 5. The
"nondeterminism" two agents saw on 138300 p009 and p195 (+8 each) was this fix landing mid-run; three repeat runs agree.
Retrospective: https://claude.ai/artifact/GMrpJETYFZwz7pEGgnMVnW

**Missed bars read again with the checks (2026-11-30, US Eastern; Solution Review "heavy single beam read as two", option
D2 by bar, approved by the user).** `seq_pages.page_readings` now reads a system again at its beam with the reading checks at
weight 5 where one of its bars is missed (a voice with notes not adding up to the bar: the meter in force, else the one
its measures suggest, `train/seq/missed_bars.py`), and takes only the missed bars the second reading fills. On by default
with a beam (`--retry-weight`, default 5.0; 0 turns it off); each page's report line counts bars read again and taken.
Why: BNE p022 writes no time signature and a page's meter is not carried from the page before, so 392 of 795 dev systems
decoded with no bar in force and the checks charged nothing; given 4/4 they read bars 11-13 right. The misread itself is
the mottled grey inside a 0.72-interline beam (filled solid it reads right; a synthetic cloud brings it back).
Rescore on dpo_control's saved beam-4 readings (retry from the repo's code; gold and print fixes snapshot 07:31): cause
48 -> 9 units; Spec 5 3.881 -> 3.771 (-0.110 [-0.217, -0.011]); Polish 56 pages 10.014 -> 10.021 (+0.007 [-0.083,
+0.103]), 49 pages 2.938 -> 2.942; pooled -0.051 [-0.120, +0.018] (49-page: -0.053 [-0.127, +0.021]): adoption rule not
met. 742 bars read again, 198 taken; second readings about 40-60% of a beam-4 read's time. OLiMPiC scanned dev queued.
Retrospective: https://claude.ai/artifact/2KRyDfQsiC7fAs5YCNRCNB

## System crops judged by the crop: crop-edge gold census, and the crop model E' (2026-12-01, US Eastern)

The user (2026-11-30, Solution Review "system crops"): a learned crop model, done properly with good evals; OMR-NED only as a
guardrail. Problem Review https://claude.ai/artifact/4n9fyABcbf1L1vGKFDyLVX. Files: `runs/analysis_2026-12-01/crop_model/`.

**Summary.** The crop-edge gold now covers every crop edge of the dev pages: 1,536 edges (Polish dev 478 on 49 piano
pages, Spec 5 1,058 on 90), from 907 gaps labelled by eye in two passes. Intervals are a bootstrap over pages. E keeps
own ink on 98.5% (Polish) and 97.0% (Spec 5) of edges, against today's 85.1% and 80.5% and A's 96.2% and 95.7%. E and A
take foreign ink on 10 to 31% of edges. E' (E retrained on renders with squeezed neighbours and page furniture) takes
less foreign ink on Spec 5 (clean +2.3 points [+1.1, +3.5]) but cuts own ink on 0.8 points more Polish edges [-1.7,
-0.2], mostly tempo text at the page top. OMR-NED E' - E: pooled -0.013 [-0.058, +0.025]. E' is not a clear win; not
adopted (the user decides).

**The gold** (`eval/crop_edge_labels.py`, `eval/crop_edge_labels.jsonl`, `eval/crop_edges_gold.jsonl`, scorer
`eval/crop_edges.py`, tests `eval/test_crop_edges.py`). Labels are per gap, not per edge, so the two edges of a gap
cannot disagree. Every mark (connected ink at seq_pages.INK) starts with the nearness rule's owner (upper, lower,
furniture, noise, unscored). The 120 edge labels of 2026-11-30 seeded 55 gaps. Six reviewers corrected the sheets
(first pass), then six others reviewed again, each on sheets another reviewer had done. The second pass changed 124
marks and contradicted none of the first pass's corrections. A spot check of 32 random gaps after both passes found no
error at sheet scale; the same check after the first pass alone found errors in about 1 gap in 5 (long slurs left
furniture, tempo text given to the upper system). In all, 2,656 of 52,950 non-noise marks (5%) changed owner on 375 of
907 gaps. The largest groups were upper to furniture (866: plate lines, page numbers) and upper to lower (825: slurs,
fingerings and text over the lower system). Nine marks stay unscored for the user's ruling (Polish 056 "rechte" and
Polish 077's accents, Problem Review section 5), with the first pass's reading noted. `export` rebuilds the gold
byte for byte.

**Metrics, census** (95% interval over pages; clean = no own ink cut and no avoidable foreign ink):

| set | crop | own kept % | takes foreign % | foreign il²/edge | clean % | signed error median / p10 / p90, il |
|---|---|---|---|---|---|---|
| Polish | today | 85.1 (80.6-89.3) | 4.2 (2.5-6.1) | 0.03 | 81.0 (75.2-86.5) | +1.26 / -1.10 / +4.45 |
| Polish | A | 96.2 (94.4-98.1) | 10.5 (6.4-14.7) | 0.23 | 85.8 (80.1-91.0) | +1.41 / 0.00 / +4.50 |
| Polish | E | 98.5 (97.5-99.6) | 11.7 (7.6-15.6) | 0.47 | 86.8 (82.5-91.6) | +1.47 / 0.00 / +4.53 |
| Polish | E' (run 2) | 97.7 (96.5-98.8) | 10.5 (6.4-14.8) | 0.56 | 87.2 (82.8-91.8) | +1.42 / 0.00 / +4.57 |
| Spec 5 | today | 80.5 (76.9-84.3) | 14.8 (11.3-18.8) | 0.19 | 65.7 (60.0-71.6) | +0.54 / -1.17 / +2.73 |
| Spec 5 | A | 95.7 (94.0-97.2) | 31.0 (25.8-35.8) | 1.13 | 64.7 (59.1-70.5) | +0.90 / 0.00 / +3.10 |
| Spec 5 | E | 97.0 (95.6-98.0) | 29.6 (24.3-34.8) | 1.28 | 67.4 (61.8-73.1) | +0.91 / 0.00 / +3.14 |
| Spec 5 | E' (run 2) | 97.5 (96.5-98.5) | 27.9 (22.4-33.4) | 0.99 | 69.7 (63.9-75.4) | +0.82 / 0.00 / +2.87 |

Paired E' - E: Polish own kept -0.8 [-1.7, -0.2], clean +0.4 [-1.3, +2.2]; Spec 5 own kept +0.6 [-0.2, +1.4], takes
foreign -1.7 [-2.9, -0.6], clean +2.3 [+1.1, +3.5]. The sample-based numbers of 2026-11-30 held up: E 99.5 to 98.5 on
Polish and 97.8 to 97.0 on Spec 5. A on Polish is 96.0 then and 96.2 now.

**E'.** It keeps E's architecture (crop_net.CropNet, 4.4M parameters) and its edge search (crop_rule_e: model owner at a
mean probability of 0.5, no reach). It was retrained from scratch for 20k steps (batch 16, local RTX 5080, about 55 min
a run) on the same 11,984 Verovio pages, rendered again locally, with `page_augment.py`:
- squeezed: each neighbour, with probability 0.7, moved toward the trained system, to between 2 interlines and its
  original gap between staff lines, so its ink interleaves.
- with_furniture: numbered margin text (page, piece and plate numbers) at least 3 interlines from any system ink, and
  scan edges (dark bands, border lines), all nobody's.
- with_own_text (run 3 only): tempo and expression words next to the trained system's staves, labelled its own.
- One window in three set against a page side.
Checkpoints were chosen on augmented render validation, not dev. Runs, all on dev (three variants were compared on dev,
so the E' row is mildly tuned to it):
- Run 1 (furniture words included plain words): Polish own kept -2.9. It cut tempo text at the page top (010, 026, 062,
  066).
- Run 2 (numbered furniture only): as in the table.
- Run 3 (+ own text): the same as run 2 within the intervals (Spec 5 clean +1.9). It still cuts "Moderato tristamente"
  (Polish 010) and Czerny p059 system 1 top.
E''s remaining errors (`breakdown.py`, share of edges, Spec 5): neighbour ink taken 14.3% (E 16.2%), furniture or
border 13.6% (E 13.4%), own ink cut between systems 2.4% (E 3.0%). Its largest claims take the upper system's Ped. row
(Mendelssohn Op. 85 p001 system 5 top, Sibley Op. 38 p021).

**OMR-NED guardrail** (Voicing, whole-page alignment, slurs by note, gold print fixes; dpo_control beam 4; 49 + 90 piano
pages). today, A and E are the remote (Vast) reads of 2026-11-30. E' reuses a reading wherever its crop equals today's,
A's or E's crop at both heights (201 systems), and reads its 54 new crops locally (`guardrail.py`).

| comparison | Polish | Spec 5 | pooled |
|---|---|---|---|
| A - today | -0.143 [-0.303, -0.008] | -0.024 [-0.118, +0.091] | -0.066 [-0.150, +0.022] |
| E - today | -0.177 [-0.353, -0.031] | +0.038 [-0.069, +0.155] | -0.038 [-0.131, +0.058] |
| E' - today | -0.177 [-0.360, -0.029] | +0.017 [-0.074, +0.122] | -0.051 [-0.141, +0.037] |
| E' - E | -0.000 [-0.025, +0.030] | -0.021 [-0.087, +0.036] | -0.013 [-0.058, +0.025] |

GPU about 3 h 10 min (three trainings and one read), local, under the shared lock; no Vast.

## The learned crop E adopted, rescored, and where it still falls short (2026-12-01, US Eastern)

**Summary.** E (the learned system crop, as trained; not E') is now `eval/seq_pages.py`'s default crop
(`--crop learned`; `--crop emptiest` keeps the old one). Crop correctness on the 1,536-edge census: own ink kept
Polish 85.1 -> 98.5, Spec 5 80.5 -> 97.0; takes foreign 4.2 -> 11.7 and 14.8 -> 29.6; clean 81.0 -> 86.8 and
65.7 -> 67.4. OMR-NED guardrail: Polish -0.263 [-0.457, -0.097], Spec 5 -0.042 [-0.180, +0.092], pooled -0.120
[-0.230, -0.014], which clears the dev adoption bar. 408 edges are still wrong; six causes, all measured: rows never
move inward 147, least-ink row past interleaved ink 83, neighbour's notes/slurs/text owned 57, page furniture and
borders owned 53, own fingering given away 38, upper system's Ped. row owned 29. Retrospective:
https://claude.ai/artifact/CWhzRDwZtnSXDHgTziZRQS ; Problem Review: https://claude.ai/artifact/8ZF24z9u9GsobAAYh216Kb

**Code.** `train/crop_net.py` (network and window), `train/render_crop_masks.py` (deterministic training pages from
`data/synth` SVGs), `train/train_crop.py`, `scripts/train_crop.sh` (a stage of `train.sh`: 12,000 pages, 20,000 steps,
batch 16; settings `NW_CROP_PAGES`, `NW_CROP_STEPS`, `CROP_MODEL` in `scripts/common.sh`), `eval/crop_rows.py` (the
`Cropping` protocol and the old `EmptiestRows`), `eval/learned_crop.py` (E's inference and row search),
`eval/dev_crop_rows.py` (rows for `crop_edges.py`). `seq_pages.page_readings` and every benchmark take the cropping
explicitly; `recognize.sh` and `benchmark_pages.sh` pass `--crop-model "$CROP_MODEL"`. Tests: `eval/test_learned_crop.py`
(14), `train/test_crop_net.py` (7). Checkpoint `runs/crop_model/best.pt` (the 2026-11-30 Vast run, step 16,000,
SHA-1 5f34b017...), not committed. The repo's E reproduces the archived E rows on all 795 dev systems, GPU and CPU.
No fallback: the outward search always ends with no owned mark cut (each move is strictly outward), so the prototype's
20-move cap was dropped; a missing checkpoint stops the run.

**Guardrail method** (`runs/analysis_2026-12-01/crop_adopt/`: `reread.py`, `score.sh`, `compare.py`, `guardrail.log`):
the 292 systems on 120 piano pages whose rows change were read under both crops (dpo_control average_001500, beam 4,
both heights, better by bar fill; no retry, no meter context, as the stored reads), every other system keeping its
stored reading. Polish print gold rebuilt today (`gold_overrides.py`, 3,642 overrides on 109 pages); Voicing, slurs by
note, whole-page alignment, `--ambiguous-marks --either-ottava`, print fixes; 5,000 page resamples. Polish 3.002 ->
2.738 (26 pages better, 10 worse); Spec 5 3.856 -> 3.814 (41 / 28). Re-reading the old crop reproduced 250 of 292
stored readings exactly, hence both sides re-read. Worst pages: MacDowell p045 +2.90, Heller Op. 45 p019 +1.96.

**Where E falls short** (`pr/`: `mechanism.py` replays E per wrong edge and records the network's mean own-probability
for each census mark; `tally.py` gives each edge one mechanism; `content_labels.jsonl` is each edge's ink read by eye;
`whatif.py` ablations; `recipe/` page edits and render repros). Row-search ablations, network unchanged: starting the
search at the staff side (no floor) gives Spec 5 clean +2.2 [+1.1, +3.3] but Polish own kept -1.9 [-3.1, -1.0];
stopping at the first row past the last needed mark gives Spec 5 clean +5.5 [+3.5, +7.5], takes foreign -6.7, own kept
-1.2 [-1.9, -0.6]. Both trade foreign ink for small own marks E cannot see. Network causes share one rule: a mark goes
to the nearer system. Moving the Op. 85 p001 Ped. row 1 interline up turns 0.53 into 0.02 (clean edge); Ped. rows moved
to the dev distance on renders are taken by the neighbour in 12 of 14 (control 0 of 14); fingering moved to the dev
placement is given away in 15 of 15 (control 0 of 15). Training renders never place Ped. (none under 3 il) or fingering
(0 of 2,305 pieces) nearer the neighbour. E keeps Polish 010's "Moderato tristamente" (that failure was E''s). 8 edges
may be gold errors (listed in the Problem Review), for the user's ruling; nothing changed.

GPU: 69 minutes (68 for the two reads, 1 for rows), local, under the shared lock; everything else on the CPU. No Vast.

## Row search of the learned crop E: Solution Reviews for causes 3.1 and 3.2 (2026-12-02, US Eastern)

**Summary.** One change covers both row-search causes of the Problem Review "the learned crop E still crops 27% of
edges wrong": **give back**. After E's unchanged search, each row moves inward only as far as it must to leave out ink
the network is sure is foreign (mean own-probability p < τ), marks hanging from the neighbour's staff (unless p ≥ 0.5),
and page-edge marks. It never passes any other mark, and wide marks are judged by p, not as borders. At τ = 0.005 it
cleans 52 of E's 408 wrong edges (3.1: 36, 3.2: 16) and loses own ink on none. Paired against E:

| | Clean | Takes foreign | Own kept |
|---|---|---|---|
| Spec 5 | +4.7 [+2.5, +7.6] | −4.7 [−7.6, −2.5] | 0.0 [0.0, 0.0] |
| Polish | +0.4 [0.0, +1.0] | — | 0.0 [0.0, 0.0] |

OMR-NED (96 systems re-read): pooled −0.021 [−0.060, +0.012], Polish −0.011 [−0.028, −0.001]. Nothing is adopted.
The reviews are `pending_docs/crop_sr_3_1.md` and `crop_sr_3_2.md`; the Problem Review links are in
`crop_pr_links_3_1_3_2.md`.

The main finding corrects the Problem Review. The own ink that the row-search ablations cut is not small dots or marks
beside the staff (at most 2 edges). It comes from three sources:
- own marks the network gives away (the 3.5/3.6 mechanism: Ped. rows, tempo text, slurs, notes, p 0.008–0.47);
- own marks past E's 1-interline NEAR chain (staff start);
- long own slurs that E's 40-interline width test calls scan borders: 61 of 63 such own marks have p ≥ 0.5.

So the prerequisite for larger gains is the ownership-by-distance retrain, not small-mark training. A gold oracle
(own marks never given away) lets give-back run at τ = 0.5: 155 edges cleaned (3.1: 76, 3.2: 79), Spec 5 clean
+12.8 [+9.2, +16.6], Polish +4.2 [+1.9, +6.7], no own ink lost. Its reads are flat: pooled +0.019 [−0.077, +0.113].
That also answers the least-ink rule's premise: cutting through a neighbour's ink does not read worse.
Recommended order: give back at τ = 0.005 behind a new flag, then the ownership retrain, then re-tune τ with a
two-fold page check.

**Log** (`runs/analysis_2026-12-02/crop_row_search/`):

Scripts:
- `cache_probs.py` runs E's network once (GPU, 25 s) and caches each E gap mark's and census mark's p.
- `edges.py` is the shared CPU walk.
- `variants.py`: the ablations, and why each own cut happens.
- `give_back.py`, `touch.py` (`ink_<tau>` is the recommended rule), `extra.py` (small τ, short reach, give-back
  oracle), `ink_ownfix.py` (pixel oracle).
- `attribute.py` (per-cause cleaned and broken), `tradeoff.py`, `crossval.py`, `figures.py`.
- `reread_rows.py` + `run_reads.sh` (guardrail; `reads.log`).

E's replayed rows equal `rows_learned.json` on every census system.

Edges cleaned and own-kept edges lost, all 1,536 edges, against E:

| Variant | Cleaned | Own-kept edges lost |
|---|---|---|
| Staff start | 40 | 14 |
| Stop at the mark | 73 | 15 |
| Both | 164 | 79 |
| Short reach 0.5 il | 7 | 4 |
| Give-back τ = 0.002 | 45 | 0 |
| Give-back τ = 0.005 | 52 | 0 |
| Give-back τ = 0.01 | 54 | 1 (Op. 38 p008's own Ped. row, p ≤ 0.008) |
| Give-back τ = 0.02 | 61 | 2 |
| Give-back τ = 0.1 | 106 | 15 |
| Give-back τ = 0.5 | 138 | 38 |

The two-fold page split chose τ = 0.02 on one half, which cut 2 edges on the other half, and τ = 0.005 on the
other, which cut none; so τ is safe only at about 0.005 with today's network.

Marks touching the neighbour's side of a gap: 0 of 15,601 are the system's own after review. Giving them back adds 16
edges. Of the 3.1 edges left at τ = 0.005, 67 hold a foreign mark the network owns (3.3/3.4) and 42 hold marks with
p from 0.005 to 0.5. Of the 3.2 edges left, 65 hold marks with p from 0.005 to 0.5. Note for the ownership agent: no
hanging mark is ever own on the census, and 18 have p ≥ 0.5.

The first version of the oracle tested bounding boxes and over-protected beams. It was replaced by a pixel test
(143 → 155 cleaned). The stopped first guardrail run is in `reads_killed_0702*`.

whatif's at_mark own kept on Polish differs from this run by 0.2–0.3 points: whatif ran on the CPU in float32,
this on GPU bf16. E's own rows are identical either way.

The 8 possible gold issues and 9 unscored marks are untouched and wait for the user.

GPU: about 99 minutes, local, under the shared lock (two 25 s caches, 96 min of reads). No Vast.

## Ownership by distance in the learned crop E: Solution Reviews for causes 3.3 and 3.5 (2026-12-02, US Eastern)

**Summary.** The two causes where E's network gives a gap mark to the nearer system are 3.3 (the neighbour's notes,
slurs and text owned, 57 edges) and 3.5 (own fingering and dots given away, 38). Both need the network retrained;
nothing at inference fixes them. The owner's own pass agrees with the wrong owner on most marks: on 3.3, 156 of 225
offending marks are below 0.5 for their owner too, and the joint-owner rule cleans 7. On 3.5, the neighbour's pass
claims 54 of 60. Paper inserted at the old crop row fixes some ownership but cuts own ink: Spec 5 own kept −1.5 to −4.7.

Pilot: E fine-tuned 6,000 steps per arm on the 11,984 training pages, all scored at step 6,000, with a control
fine-tune with no new augmentation.

| arm | 3.3 ownership fixed / cleaned | 3.5 own kept / cleaned | cut edges (E 39) | Spec 5 own kept − control |
|---|---|---|---|---|
| control | 18 / 9 | 3 / 0 | 45 | — |
| gap squeeze | 35 / 16 | 5 / 2 | 43 | +0.3 [−0.3, +0.9] |
| squeeze + stretch | 31 / 14 | 6 / 2 | 43 | +0.3 [−0.3, +0.9] |
| squeeze + fingering class moves | 35 / 17 | 11 / 5 | 39 | +0.8 [+0.2, +1.4] |

The squeeze's Spec 5 clean against the control is +0.9 [+0.1, +1.7]. The fine-tune itself drifts: the control spoils
13 edges E has clean and cuts own ink on 9 that E keeps, so every arm dips against E on Polish own kept (−0.2 to −0.6).
That is why a full retrain is recommended, not a fine-tune.

The two fixes and the row search need each other. With gold owners, E's search cleans only 25 of the 57 3.3 edges
(the row then lands past the same ink, as in 3.2). With the 3.1/3.2 review's give-back on top, 402 of all 408 edges
come out clean. On the squeezed network, give-back at τ = 0.005 cleans 103 edges in all (E with give-back: 52).

Held-out render reproductions (the crop training's validation pages): no arm passes fingering placed 7.9 interlines
from its own staff and 0.7 from the neighbour (7/7 given away, p 0.000). The Problem Review's example, Czerny p064
system 2, stays at 0.00 too. The tempo reproduction is fixed in every fine-tune, the control included (E 1/7).

Recommendations (nothing adopted):
- **3.3:** the gap squeeze in a full retrain, after give-back.
- **3.5:** fingering class moves plus the squeeze in the same retrain, after one more short pilot on the dev corner
  (fingering 0.3–1 interline from the neighbour, 6–9 from its own staff).
- τ is re-tuned only on the retrained network.
- The Problem Review's grouping note should read "E must stop giving away its own far marks", not "see small dots".

All 8 possible gold issues are 3.5 edges (so 3.5 is 30 to 38 edges); no arm keeps those marks, and nothing was changed.

Reviews: `pending_docs/crop_sr_3_3.md`, `crop_sr_3_5.md`; Problem Review links: `crop_pr_links_3_3_3_5.md`.

**Log** (`runs/analysis_2026-12-02/crop_ownership/`):

Code:
- `train/gap_squeeze.py` (`--squeeze`, `--stretch`), `train/class_moves.py` (`--move-classes`, `--move-chance`,
  `--move-weight`), and `--init` on `train/train_crop.py`; the defaults train exactly as before.
- Tests: `train/test_gap_squeeze.py` (9), `train/test_class_moves.py` (4).
- Fingering masks come from the 3.4/3.6 review's `train/render_class_masks.py --class fing`.

Scripts:
- `cache_own.py`: one network pass per network, E's gap marks with the system's and the neighbour's p; `--paper IL`
  for the paper option.
- `variants_own.py`: E's search, the joint owner, and give-back via the 3.1/3.2 review's `touch.py`.
- `oracle_own.py`: gold owners.
- `tally.py` (per-cause cleaned, spoiled, newly cut), `ownership.py`, `both_views.py`, `kept.py`.
- `repro_heldout.py`: the Problem Review's `repro.py` on held-out pages and any checkpoint. It drops a pre-filter that
  passed almost no page.
- `run_pilot.sh`, `run_stretch.sh`, `run_class.sh`, `figure.py`, `squeeze_figure.py`.
- Scores in `scored/metrics_*.txt`.

The replayed E reproduces `rows_learned.json` on all 768 census systems. Training pages were rendered into the
scratchpad with `render_crop_masks.py` (11,984 pages, the adopted recipe).

GPU: about 70 minutes, local, under the shared lock (four 17-minute fine-tunes; the run_pilot best.pt passes). All
census network passes ran on the CPU. No Vast. The reader guardrail was not run: the fine-tunes are not candidates.

## Page furniture and Ped. rows in the learned crop E: Solution Reviews for causes 3.4 and 3.6 (2026-12-02, US Eastern)

**Summary.** Both causes are the "ownership by distance" mechanism, and both reviews recommend the same thing: add
their augmentation to the one ownership retrain the 3.3/3.5 reviews recommend (gap squeeze + fingering class moves),
as a full run from scratch, and keep the 3.1/3.2 review's give-back after it. Nothing is adopted. Reviews:
`pending_docs/crop_sr_3_4.md`, `crop_sr_3_6.md`; Problem Review links in `crop_pr_links_3_4_3_6.md`.

- **3.4 (footers, page numbers, edge lines; 53 edges).** Footers are owned by distance alone: Verovio pages have no
  foreign ink under a last system (0 of 1,998 sampled), and on Czerny p023 inserting 4 il of paper above the footer
  takes p from 0.98 to 0.09 (whiting out the system's own ink nearby: 0.97). Renders: footers at the dev distance
  owned 19 of 19, at 12 il 1 of 20. New `--furniture` (footers, page numbers, headers, margin lines labelled
  nobody's) cuts owned 3.4 marks from 419 to 151 of 502 and cleans 8 of 53 (control 1), but alone it cuts own ink
  mid-page (Spec 5 own kept −0.9 [−1.7, −0.2] against the control). In one fine-tune with the squeeze and the Ped.
  pull it cleans 14 (18 with give-back) and own kept does not fall (+0.3 [−0.5, +1.1]). A tall-thin-line rule for
  the Heller edge lines matches no own mark on the census (+5 edges with give-back) but is not certainly true, so it
  is not recommended; a position rule is ruled out (own ink reaches 9–12 il past the staff on page-edge sides).
- **3.6 (Ped. row taken by the lower system; 29 edges).** With gold owners E's search cleans only 10 of 29 (28
  with give-back at τ 0.5), so give-back is required. The generic squeeze adds nothing for 3.6 over a plain
  fine-tune (owned-mark edges 17 vs 16). New `--pull-pedal` (Ped. rows moved 1–4 il over the next staff) on top of
  the squeeze: owned-mark edges 10, cleaned 9 (squeeze 4); against the control Spec 5 clean +0.9 [+0.3, +1.8],
  own kept unchanged. Give-back adds 1 edge at any τ ≤ 0.1: the remaining Ped. marks sit at p 0.1–0.5.
- **Combined fine-tune + give-back τ 0.005 against E:** Spec 5 clean +8.7 [+5.8, +12.3], Polish +2.5 [+0.6, +4.6],
  own kept −0.4 [−1.5, +0.6] / −0.4 [−1.1, 0.0]; 111 edges cleaned, 7 spoiled. OMR-NED (180 changed systems re-read): pooled −0.025
  [−0.074, +0.025], Polish −0.012 [−0.056, +0.027], Spec 5 −0.032 [−0.108, +0.042].

**Log** (`runs/analysis_2026-12-02/crop_furniture_pedal/`, scratchpad `sr34/`):

- Code: `train/page_furniture.py`, `train/class_pull.py`, `train/render_class_masks.py` (with tests
  `test_page_furniture.py`, `test_class_pull.py`), flags `--furniture`, `--pull-pedal`, `--pull-chance` on
  `train/train_crop.py` (defaults train as before). Pedal masks: 861 of 11,997 training pages, 721 gaps with a Ped. row
  over a next system (nearest 3.8 il, median 12.6). `class_pull.py` overlaps the 3.3 agent's `class_moves.py`, which
  is a superset; they should be merged (pedal masks fed to class_moves).
- Arms (6,000 steps from E, lr 5e-4, batch 16; compared at last.pt, one seed each, CPU census caches):
  `ft_furniture`, `ft_squeeze_pull`, `ft_combined`; control and squeeze are the 3.3 agent's. best.pt (step 2,000) of
  the furniture arm cleans 13 3.4 edges with less own loss (−0.3 [−1.0, +0.4]) than last.pt; the protocol uses last.pt.
- `edge_line.py` (rule replay and census check), `figures.py`, `run_pilot.sh`, `run_combined.sh`, `cpu_rows.sh`,
  `run_reads.sh`; metrics in `metrics_*.txt`; scored rows in `scored/`.
- Held-out Ped. reproduction (5 cases only, and it slices ink): 4 of 5 taken for E, control, squeeze and
  squeeze + pull at the dev placement.
- Possible gold issues (8, all 3.5 edges) and the 9 unscored marks are untouched and wait for the user.
- `train/render_class_masks.py` was overwritten by the 3.3 agent at about 09:35 and restored by it at 09:41; checked
  against this agent's version (same behaviour; `rf` → `f` in one regex with no backslashes). No run of this agent
  imported it in that window (pedal masks rendered 09:10; the furniture arm started 09:29 and does not use it; the
  pull arm started 10:05).

GPU: about 95 minutes, local, under the shared lock (three 17-minute fine-tunes, two best.pt census passes from the
pilot script, and the reader re-read). Census passes for comparison ran on the CPU. No Vast.

## 2026-12-02 evening: learned crop give-back adopted (crop Solution Reviews 3.1 and 3.2, Retrospective)

Retrospective: https://claude.ai/artifact/LJLFSw6qgJgEqTAqZtBWhd (approved by the user 2026-12-02).

**Summary:** give-back at τ = 0.005 (`learned_crop.GIVE_BACK_TAU`) is now on by default after E's row search
(`seq_pages --crop learned`; `--no-give-back` on `seq_pages.py` and `dev_crop_rows.py` restores E's rows). Each row
moves inward only as far as it must to leave out marks the network scores p < τ, marks hanging from the neighbour's
staff with p < 0.5, and marks at the page's side edge; it never passes another mark, and marks wider than 40 il are
judged by p. Rows match the pilot (`crop_row_search/v4/ink_0.005.json`, and `v1/E.json` without give-back) on all 768
census systems, on the GPU and in a CPU replay from the cached probabilities.

- **Census** (`crop_edges.py --paired`, 1,000 page draws): wrong edges 408 → 356 (Polish 63 → 61, Spec 5 345 → 295);
  3.1 147 → 111, 3.2 83 → 67; 52 cleaned, 0 worse on any count. Clean Polish 86.8 → 87.2 (+0.4 [0.0, +1.0]), Spec 5
  67.4 → 72.1 (+4.7 [+2.5, +7.6]); own kept 0.0 [0.0, 0.0] on both; takes foreign −0.4 [−1.0, 0.0] / −4.7 [−7.6, −2.5];
  foreign il²/edge −0.03 [−0.06, −0.00] / −0.19 [−0.30, −0.09].
- **OMR-NED** (96 changed systems on 50 pages re-read under both, dpo_control, beam 4; headline scorer, 5,000 draws):
  Polish −0.007 [−0.017, +0.000] (5 better, 1 worse), Spec 5 −0.030 [−0.095, +0.027] (12 / 13), pooled −0.022
  [−0.064, +0.015]. Flat, as in the pilot.
- **BSG 7_1NOR p008 (+1.13 again):** caused by the change. Each changed system read alone 3× reproduces its own
  reading from each crop; systems 1, 3, 4 always read differently between the two. The crops are right (8 of 10 edges
  cleaned, on the tight row, no own ink cut); system 3's tighter crop loses a 6-in-4 grouping, a grace and a staccato
  and repeats a bar. Reader sensitivity to a correct crop's edge, not a crop error.
- Verdict: Keep, with follow-up (re-tune τ with the two-fold check after the ownership retrain; ceiling 155 of 230).

**Log** (`runs/analysis_2026-12-02/give_back_adopt/`): code in `eval/learned_crop.py` (`Gap.wide_marks`,
`Gap.page_side_marks`, `Gap.hangs_from_neighbour`, `mark_probabilities`, `owned`, `judged_for_give_back`,
`row_given_back`, `LearnedRows(give_back=True)`), `eval/seq_pages.py` (`add_give_back_argument`), `eval/dev_crop_rows.py`;
11 new tests in `eval/test_learned_crop.py` (25 pass). `rows.sh` (rows both ways), `replay_check.py`,
`census_paired.txt`, `counts.py`/`counts.txt`, `guardrail.sh`/`guardrail.log`, `p008_crops.py`, `p008/` (crops, page
figure, `stability.json`). Crop gold untouched; the 8 possible gold issues still wait for the user. Nothing committed.
GPU: about 28 minutes local under the shared lock (rows 1 min, re-reads 24 min, p008 stability 3 min). No Vast.

## 2026-12-02/03: learned crop ownership retrain (3.3–3.6), adopted

Retrospective: https://claude.ai/artifact/34eg9viySqr8bQtkH1R4Lq (Solution Reviews 3.3–3.6 approved 2026-12-02).
One retrain of E from scratch with the four reviews' augmentations: gap squeeze 0.5, fingering class moves (weight 8)
and Ped. class moves (weight 1) at chance 0.8, page furniture 0.5. Baseline: E with give-back (τ 0.005).

- **Merge:** `train/class_pull.py` folded into `train/class_moves.py` (`ClassMove`, fed the pedal masks); the squeeze is
  a page-augment hook (`GapSqueeze`); `train_crop.py --move-class MASKS WEIGHT` (repeatable), `--move-chance`,
  `--move-corner`, `--seed`. Defaults sample exactly as before (checked on 300 samples per setting). 37 train tests and
  25 learned_crop tests pass. `class_pull.py`/`test_class_pull.py` marked superseded; deleting them was refused here.
- **Corner pilot** (fingering 0.3–1 il from the neighbour and 6–9 il from its own staff, 16 GPU min, against the
  matched class arm): held-out dev-corner reproduction still 7/7 given away; census flat (Polish own kept +0.6
  [0.0, +1.4]). No setting change; retrain with `--move-corner 0`.
- **Runs** (local RTX 5080, 6.4 steps/s, 20k steps, batch 16, seed 0, 52 min each): `runs/crop_model_own/` (best step
  18,000) and the matched recipe rerun of E `runs/crop_model_recipe/` (best step 8,000). `runs/crop_model/` untouched.
- **Census** (`crop_edges.py --paired`, page bootstrap), own + give-back vs E + give-back: wrong edges 356 → 299 (−57
  [−83, −33]; Polish 61 → 49, Spec 5 295 → 250). Per cause: 3.1 111 → 106 (−5 [−11, +2]); 3.2 67 → 56 (−11 [−22, −2]);
  3.3 57 → 36 (−21 [−32, −12]); 3.4 53 → 36 (−17 [−26, −10]); 3.5 38 → 29 (−9 [−15, −4]); 3.6 29 → 18 (−11 [−19, −4]);
  newly wrong 0 → 17. Own kept Polish −0.4 [−1.1, 0.0], Spec 5 +0.8 [−0.1, +1.7]; clean +2.5 [+0.8, +4.5] / +4.3
  [+2.3, +6.7]; takes foreign −2.9 [−4.7, −1.3] / −3.5 [−5.8, −1.5]; foreign il²/edge −0.04 [−0.16, +0.12] / −0.46
  [−0.76, −0.20]. Cut edges 39 → 33. All four causes inside the reviews' expected ranges.
- **Recipe rerun** (no augmentations, same seed): wrong 356 → 362 (+6 [−11, +24]); own kept −1.5 [−2.8, −0.4] / −2.0
  [−3.0, −1.1]. The gain is the augmentations', not the draw.
- **τ:** two-fold check finds no free τ on the new network (half 0 picks 0.002, half 1 none); 0.005 cuts own ink on 2
  edges (Czerny p071 s5, Op. 46 p011 s2), 0.002 on 1 (308 wrong). Default stays 0.005; comment in `learned_crop.py`.
- **OMR-NED** (181 of 795 dev systems change; 172 re-read under both, dpo_control, beam 4, headline scorer): Polish
  +0.043 [−0.051, +0.164], Spec 5 +0.016 [−0.055, +0.087], pooled +0.026 [−0.032, +0.086]. Flat. GPU rows match the CPU
  replay on 766 of 768 census systems (300 wrong instead of 299).
- **Newly worse, by eye:** Polish 026 s0's own "Moderato." cut (3.4 guardrail regression); Polish 060 page number and
  31761040752289 p122 s1/s2 Ped. rows are likely gold issues; 8 first-system top edges newly take foreign ink (untraced).
- **Adopted:** `CROP_MODEL` → `runs/crop_model_own/best.pt` (`scripts/common.sh`, `eval/seq_pages.py`); E reachable
  as `CROP_MODEL_E` / `--crop-model runs/crop_model/best.pt`. `scripts/train_crop.sh` now renders the fing and pedal
  masks and trains this recipe. Verdict: Keep, with follow-up.

**Log** (`runs/analysis_2026-12-02/crop_ownership_retrain/`): `run_corner.sh`, `run_retrain.sh`, `run_guardrail.sh`/
`guardrail.log`, `tau_rows.py`, `tau_twofold.py`/`tau_own.txt`, `per_cause.py`, `repro_*`, `scored/`, `look/`,
`newly_wrong_own.txt`. Crop gold untouched; edge-line rule and the gold issues wait for the user. Nothing committed.
GPU: about 165 minutes local under the shared lock (pilot 16, two retrains 104, dev rows 1, re-reads 43). No Vast.

## 2026-12-03: rest gold changes 3.1 and 3.4 (gold, not a model change); ready to land

Gold fixes ruled 2026-12-03 from the 866-rest Problem Review; details in MULTI_VOICE.md (2026-12-03 05:30). Measured on
dpo_control's stored dev readings (beam 4, crop E), headline scorer, paired page bootstrap 95% CIs.
- **3.4:** 13 listed 069 hide_rest overrides undone; new `show_rest` override op, 7 entries (057, 047, 062). Polish
  units −90 [−242, −4] (expected about −85), OMR-NED −0.057 [−0.137, −0.004].
- **3.1:** new `whole_bar_rest` print-fix kind; 20 Polish + 70 Spec 5 entries, each checked by eye; 45 bars gold hides
  left out. Pooled −37 units against an expected −124: readings that write a measure rest with a duration and no type
  are typed by length (dotted half), adding +100 that the ablation's two-sided fix hid. The user's call.
- **Both:** pooled OMR-NED 3.435 → 3.401 (−0.034 [−0.081, +0.006]); Polish −0.054 [−0.137, +0.013]; Spec 5 −0.023
  [−0.080, +0.026]. l_system_100k (stored pre-learned-crop reads): pooled 4.401 → 4.368 (−0.033 [−0.081, +0.007]).
- **Not landed:** the agent_status.txt gate held (V-accent measuring). Ready in the scratchpad with land.py (dry-run
  checked). Scorer default dirs unchanged. Verdict: ready to land; 3.1 waits on the user's call above.

## 2026-12-03: Problem Review, tuplets on today's reader (diagnosis only)

Doc: https://claude.ai/artifact/V9Kbeh6FZX4rjh778wmeVp (supersedes the 2026-11-24 hidden-tuplet review for today's
reader). Reader: dpo_control beam 4 on stored crop-E readings (runs/crop_model/best.pt rows); headline scorer; gold
snapshot taken 2026-12-03 before rest gold changes 3.1/3.4 (Polish glyph_survey/gold_P_print, Spec 5
runs/spec5/val_2026-11-22/gold, print fixes as of 2026-12-02 12:28).
- **Size:** tuplet marks 2,025 units (Polish 219, Spec 5 1,806); hidden 1,728, shown 297. Knock-on estimate in the
  same bars about 4,000 (co-located, not proven caused).
- **Not the reader, about 450:** gold writes 6:4 where Heller Op. 45 p019-020 and Op. 46 p016-017 print "3 3" or
  break the second beam 3+3 (about 253; gold fix proposed, user's call); hidden 6:4 against two hidden 3:2 of the same
  notes (unbroken beam, Op. 38) and cross-staff bookkeeping are charged though the print is identical (about 180);
  brackets gold cannot record (about 19).
- **dpo_control against l_system_100k, both on crop-E rows (l_system read today, 87 GPU min):** tuplet marks 4,061 →
  2,025. Hidden left out −1,612, hidden drawn as shown −750, invented +350 (156 → 506). 18 pages worse, 55 better;
  the worse pages are invented tuplets (Op. 19b p006/p011/p013 180, Czerny p046 +72, p039 +48). Whole-page cost
  l_system 17,213, dpo_control 15,251. The tuning set is 100% hidden-group crops: the likely mechanism.
- **Real-crop white-outs (teacher-forced p):** Czerny p067 bar 5, fingering on the beam side: p(hidden) 0.15-0.16 →
  0.86-0.87 with the digits whited out; the beam-4 reread then matches gold. Polish 065 bar 1, printed 3 near a slur:
  p(hidden) 0.83 as printed, 0.92 with the 3 removed, 0.62 with the slur removed (the 3 barely registers).
- **Synthetic (8 conditions with controls, 24 seeds, clean and degraded, dpo_control):** no failure reproduced (0
  left out, 0 invented, 0 flips in 1,152 bars), including inner-voice and rest-led hidden triplets, fingering above
  triplets, and 3/8 with the time signature hidden. So no augmentation is proposed yet.
- **By texture:** hidden one-note groups (the rest of the group rests or on the other staff) are left out 44% (Spec 5)
  and 60% (Polish), against 2-4% for groups of 3+ notes.
- **Children recommended:** hidden left plain in rare textures (708 marks); invented from hidden-only tuning (506);
  numbers and fingerings confused (147). Verdict: diagnosis, no change made.

**Log** (scratchpad `tuplet_pr/`): groups.py, pairs.py, classify.py (cls_*), score_reads.sh (reproduces the stored
dump exactly), read_pages.py (reads_lsys_b4), label_counts.py, synth.py + score_synth.py, probe.py + spec.json
(probe.jsonl), eye/. GPU 109 min under the shared lock (l_system read 87, probe and synthetic 22). No Vast. Nothing
committed; no repo file changed except this entry.

## 2026-12-03 13:30: rest gold changes 3.1 and 3.4 landed, with the measure-rest scorer fix

Approved by the user about 12:50 ET. Details in MULTI_VOICE.md (2026-12-03 13:30) and the Retrospective
(https://claude.ai/artifact/USwqZDnECDHYTWwP431UTm).
- **What changed:** Polish overrides (3.4: 13 069 hide_rests out, 7 show_rest in), whole_bar_rest print fixes
  (3.1: 20 Polish, 70 Spec 5), and a scorer fix: a reading's measure rest filling its bar is compared as whole
  (eval/omr_ned.py, default). Polish Print gold: runs/analysis_2026-12-03/rest_gold/gold_polish_print.
- **dpo_control (crop-E stored reads), old → new:** pooled OMR-NED 3.435 → 3.371 (−0.064 [−0.107, −0.029]); Polish
  −0.077 [−0.161, −0.019]; Spec 5 −0.057 [−0.110, −0.017]; units −227 [−415, −93] (3.4 −90, 3.1 −137, as expected).
  l_system_100k pooled −0.064 [−0.107, −0.029].
- **From now on:** dev scores before and after this change are not comparable; score both sides on one gold.
  Verdict: Keep.

## 2026-12-03 15:00: hidden tuplet spellings scored as equal (scorer), Heller "3 3" bars in gold; landed

Approved by the user about 14:00 ET ("great, do it") and 14:05 ("yes for 2: showing 3 3 instead of 6"). Problem Review
https://claude.ai/artifact/V9Kbeh6FZX4rjh778wmeVp section 4; Retrospective https://claude.ai/artifact/1wD61RUiEfdaQz7UDTbNbt.
- **The charge:** musicdiff compares each note's tuplet types; against gold's hidden 6:4 the reader's two hidden 3:2
  differ on notes 3 and 4 (edittuplet, 2 units a group). Shown on Heller Op. 45 p019 (60 of its 77 tuplet units)
  and Op. 38 p006 bar 23 (6).
- **Scorer (eval/hidden_tuplets.py, default in eval/omr_ned.py, md5 e548d5a1b1a4e197e2700a30fcd0db6f, landed 15:00:32
  ET):** the reading's groups take gold's spelling only where runs of groups start and end on the same notes of one
  staff and voice, every note has the same onset, length and pitches, nothing is drawn on either side (no number, no
  bracket); beams compared as before. Groups taken: stderr and "hidden_tuplet_spellings_equal" in the scores JSON.
  --tuplet-spellings-as-written is the old scorer (diagnostic). 8 new tests; the 3 positive ones fail with the rule off.
- **Gold:** Spec 5 Heller Op. 45 p019 bar 1 and Op. 46 p016 bars 1-2 (the only bars printing 3s, by eye) now two shown
  3:2 per group (kern `!LO:TUP:r=8` before each half; notes, lengths, beams unchanged). Unnumbered bars keep hidden 6:4.
- **dpo_control (crop-E stored reads), same gold, old → new scorer:** Spec 5 3.757 → 3.683 (−0.074 [−0.149, −0.017]),
  units −260 [−512, −66]; pooled 3.371 → 3.323 (−0.048 [−0.096, −0.011]); Polish unchanged (no group taken). Gold edit
  on top: −24 units, Spec 5 −0.008 [−0.020, 0.000]; both: pooled 3.371 → 3.318 (−0.053 [−0.106, −0.012]).
  l_system_100k (crop-E reads): rule −224 [−430, −66], pooled −0.042 [−0.084, −0.011]; gold −24. Groups taken
  (dpo_control): Heller p019 30, p020 35, Op. 46 p016 13, p017 22, Op. 38 p006 23, p005 5, p008 1, Czerny p041 1,
  p067 1 (131). No page worse; on every touched page only tuplet marks moved. Heller −200 of the review's 225: the rest
  are misread notes or unprinted 3s, rightly charged. Gold edit −24 of 28: p019 bar 2's 3s are the reader's.
- **From now on:** Spec 5 and pooled scores before 15:00 are not comparable. Verdict: Keep. Code A−.

**Log** (scratchpad `tuplet_rule/`): eval/ (dev copies), probe.py, rescore.sh, run_ab.sh, run_new.sh, verify.py,
units_gold.py, bootstrap.py, land.py, out/, gold_fix/ (eye/ crops, split_shown.py, verify.py). Backups in
backups_2026-12-03/tuplet_rule, tuplet_rule_land, tuplet_gold. CPU only; no GPU, no Vast. Nothing committed.

## 2026-12-03 17:00: 138300 beam print fixes and kern *met(C) read by the scorer; landed

Approved by the user about 16:35 ET ("approve"; "fix the scorer"), from the Edition glyphs Problem Review
https://claude.ai/artifact/3fWkrnNjZapTj7ioFzMCWF. Retrospective https://claude.ai/artifact/LFkNc36kC9PfnaW6XTttgM.
- **Where the met charge came from:** converter21. Its humdrumMensurationSymbolToM21TimeSignatureSymbol maps only
  modern `c`/`c|`; the capital (mensural) `C`/`C|` are left out, so `*M4/4 *met(C)` parses as 4/4 with no symbol, and
  musicdiff's timesig_to_infodict compares symbol=common (reading) against 4/4 numbers (gold): extrainfoedit, 3 units
  a staff. Shown on Heller Op. 45 p039 (6 units) and Op. 47 p036 (18). The other 24 of the review's 48 units are 4
  pages (BSG 7_1NOR p009, Op. 38 p008, Heller Op. 47 p020, Trente Op. 46 p010) whose gold has `*M4/4` and no `*met`:
  still charged under the ruling (only a gold edit could change them).
- **Scorer (eval/omr_ned.py, always on wherever it parses kern):** whole kern tokens `*met(C)`/`*met(C|)` respelled
  `*met(c)`/`*met(c|)` before parsing. C against them is equal; the numbers 4/4 against them are charged; gold with no
  `*met` unchanged. Counted per page on stderr and in the scores JSON ("mensural_meter_signs_read_modern"). 5 new tests
  (test_omr_ned 41 -> 46; scorer suites 103 -> 108, all pass); the 3 `*met(C)` ones fail with the respelling off.
  Code A-.
- **Gold (eval/spec5_print_fixes.jsonl, +17 beams entries, 56 notes):** 138300 p008 bars 14, 22 and p009 bars 5, 6,
  10, 13 (upper), 14 (from 1), each checked by eye: the upper staff's beam on stems running on to the lower staff's
  chords, and triplet 32nds under three beams; gold kern had no L/J. Skipped: p009 13 lower F#3 (stem unclear), p009 16
  and 18 lower (gold right, reading wrong). Builder: scratchpad met_beams/beam_fixes_138300.py.
- **Rescore** (pinned copies of score.sh's gold, taken 16:35, before voicing batch 2, which had not landed by 17:00;
  paired page bootstrap, 5000 resamples). dpo_control: beams Spec 5 3.630 -> 3.602 (-0.028 [-0.073, +0.000]), units
  -75 (p008 -23, p009 -52), pooled 3.278 -> 3.260 (-0.018 [-0.047, +0.000]); met Spec 5 -> 3.594 (-0.007 [-0.021,
  +0.000]), units -24, pooled -0.005 [-0.013, +0.000]; both pooled 3.278 -> 3.255 (-0.023 [-0.053, -0.001]).
  l_system_100k: beams -0.028 [-0.075, +0.000] (-76 units), met -0.007 [-0.021, +0.000] (-24), both pooled 3.670 ->
  3.647 (-0.023 [-0.054, -0.001]). Polish identical; only the 4 touched pages move; none worse.
- **md5:** omr_ned.py 78c9baa7cae324fa3dd720186422928f -> e06ecc76a013eebb78743768b8035cf1; spec5_print_fixes.jsonl
  9956c553... -> da5805df6dd81c00dd3958ad2ead2f8d. Landed 17:00:09 ET. Spec 5 and pooled scores before 17:00 are not
  comparable. Verdict: Keep.

**Log** (scratchpad `met_beams/`): ts_diag.py, barinfo.py, crop.py (+ page crops), beam_fixes_138300.py(.jsonl),
score_pinned.sh, run_variant.sh, units.py, gold_snapshot/, engine_old/, engine_new/, score/{dpo,lsys}_{A,B,C}/,
bootstrap.txt, units_touched.txt. Backups in backups_2026-12-03/met_beams. CPU only; no GPU, no Vast. Nothing committed.

## Crop-edge gold: the user's 10 rulings applied (2026-12-04, US Eastern)

**Summary.** The user accepted all 10 proposals of "Crop-edge gold candidates"
(https://claude.ai/artifact/MwLxub6NNyCgiSYF9Z2Gi2) in chat on 2026-12-04 ("I accept all of them"): page numbers on
Polish 069, 110 and 060 are furniture; Mendelssohn Op. 85 p001's Ped. is system 4's; Heller Op. 47 p038's accents,
Czerny Op. 821 p017's "Vivace", Heller Op. 47 p020's "Adagio" and Czerny p067's fingerings are the lower system's;
31761040752289 p122's slurs and Ped. signs are the upper system's. In every case gold had left one or a few pieces of
the sign (cv2 components split at seq_pages.INK) with the wrong owner; the rest of the sign was already right. Each
mark was checked by eye in `crop_edge_labels.py zoom` before it changed. Nothing skipped.

**Edit.** The corrections are in `eval/crop_edge_labels.jsonl`, the source of the gold, as the census wrote them: the
mark ids added to the gap's owner list, one reason per mark ending "(user ruling 2026-12-04)", the reviewer field
unchanged. 11 gaps, 18 marks: P/069/1/0 furniture 2; P/110/1/0 furniture 3; P/060/1/0 furniture 2; Op. 85 p001 gap 5
upper 54 (the Ped.'s period); EP__038 gap 1 lower 25, gap 2 lower 28; scan__017 gap 3 lower 7 (a serif of the V);
EP__020 gap 4 lower 24 (the i's dot); scan__067 gap 1 lower 19, 21, 22; p122 gap 1 upper 37, 40, 43, gap 2 upper 39,
40, 41 (Ped. pieces; the slurs were already upper). `crop_edge_labels.py export` then rebuilt
`eval/crop_edges_gold.jsonl` (the old labels re-export the old gold byte for byte, checked first). 19 of 1,536 edges
change: the 11 named and the other side of each two-system gap, as the per-gap labels require; no other edge differs.
Overlapping edges: Polish 45 -> 42, Spec 5 342 -> 328. `test_crop_edges` passes (5).

**Rescore** (`crop_edges.py --paired`, stored rows, CPU; old gold -> new; page bootstrap):

| set | crop | own kept % | takes foreign % | clean % |
|---|---|---|---|---|
| Polish | default (own + give-back) | 98.1 -> 98.7 | 8.6 -> 8.6 | 89.5 -> 90.2 |
| Polish | E + give-back | 98.5 -> 99.0 | 11.3 -> 11.5 | 87.2 -> 87.4 |
| Polish | E (no give-back) | 98.5 -> 99.0 | 11.7 -> 11.9 | 86.8 -> 87.0 |
| Spec 5 | default (own + give-back) | 97.7 -> 98.4 | 21.4 -> 21.1 | 76.4 -> 77.3 |
| Spec 5 | E + give-back | 97.0 -> 97.4 | 24.9 -> 24.6 | 72.1 -> 72.9 |
| Spec 5 | E (no give-back) | 97.0 -> 97.4 | 29.6 -> 29.3 | 67.4 -> 68.1 |

E + give-back minus the default, new gold: Polish own kept +0.2 [0.0, +0.6], clean -2.7 [-4.6, -0.9]; Spec 5 own
kept -0.9 [-1.8, -0.2] (old gold -0.8 [-1.7, +0.1]), clean -4.4 [-6.9, -2.4]. On the 19 edges the default crop goes
from 11 cut / 3 foreign / 5 clean to 1 cut / 18 clean. E's edges on P060 system 0 top and p122 systems 1 and 2 top
now take foreign ink (the page number, the upper system's Ped.); on the old gold they were clean. Czerny p017 system 2
bottom still cuts 44 px under every crop: a fingering 5 (mark 9, x 1582) that gold gives system 2; not ruled, not
changed, a possible further candidate.

**Log** (scratchpad `crop_gold_fix/`): marks_in_boxes.py (sheet boxes -> marks and owners), zoom/ (by-eye checks),
apply_rulings.py (writes the corrected labels), export_with.py, crop_edges_gold_new.jsonl, gold_old_reexport.jsonl,
rows/ (copies of `runs/analysis_2026-12-02/crop_ownership_retrain/rows_own_dev.json`,
`give_back_adopt/rows_give_back.json`, `analysis_2026-12-01/crop_adopt/rows_learned.json`), score_old.txt,
score_new.txt, changed_edges.txt. Backups of both jsonl files and EXPERIMENTS.md in backups_2026-12-04/crop_gold.
Logged in "Gold confirmed by you"; tracker row moved to Closed. CPU only; no GPU, no Vast. Nothing committed.

**Spec 5 dev gold into git** (2026-12-04, found by the coordinator). Spec 5's hand-made kern gold was not tracked:
it lived only in `runs/spec5/gold` and `gold_retx` (runs/ is gitignored). `runs/spec5/val_2026-11-22/read.sh` linked
the 90 dev pages into `val_2026-11-22/gold`: 50 from `gold` (less the two Op. 30 drafts) and 40 from `gold_retx`
(per `retx_queue.txt`). So a fresh clone could not score Spec 5. The 90 linked files are now copied byte for byte
(dereferenced, names kept) into the tracked `eval/spec5_dev_gold/` (460 KB), checked with `cmp`. No other file in
`runs/spec5/gold*` was opened or copied. No build step is needed: omr_ned.py takes the folder as a gold dir, and
`crop_adopt/score.sh`, which links gold per page, now defaults Spec 5 to it (switched 02:20 ET when no scorer was
running; old score.sh in backups_2026-12-04/spec5_gold). **Check:** dpo_control's stored crop-E readings
(`crop_adopt/reads/learned/V`), scored as score.sh does against the old dir and the new one: the output JSONs are
byte-identical (md5 47a9195f…, OMR-NED 3.59 over 90 pages). The logs differ only in the order of one line, from
parallel jobs. **From now on Spec 5 gold edits go to `eval/spec5_dev_gold/`** (noted in docs/EVALUATION_PROTOCOL.md);
the `runs/spec5` originals stay in place but are no longer read by score.sh. Scripts that write through the old
symlinks (scratchpad `voicing_gold/land2.sh`, not yet run) must write to the tracked copy instead, or be followed by
a copy of the pages they wrote. Log: scratchpad `spec5_gold_check/` (check.sh, old/new .json and .log). CPU only. Nothing committed.

## 2026-12-03/04: full run l_system_mix1202_100k (the four approved fixes in the mix)

Run doc: https://claude.ai/artifact/GwRES7dijZa7UxSg9ypKnV. Approved by the user 2026-12-02 ("yes do it on vast with
what it adds to the mix"). Commit 80fdf3e.
- **Mix:** l_system_100k's recipe exactly (staff_experiment.sh, seed 0, `--staff-samples-only staff_positions_v2
  --height 512`, cosine 3e-4 / warmup 4,800, batch 10, 100k steps), plus the nine sets train_seq.sh adds at weight 1:
  pdmx/beams_broken_beams (2.2), pdmx/beams_long_accents (2.6), pdmx_v_accents (2.1), and
  pdmx/beams/round/marks_shared_beams_full (Option 7). That is 360,096 training samples, against 318,975.
  - 2.1b was not in: it wasn't in the repo at launch. It has since been approved and ported for the next run.
  - The augmentation fix of 2026-11-19 rides along: all (l) seeds predate it.
- **Host:** Vast instance 63888538 (RTX 5090, Ryzen 7 7800X3D, South Korea), $0.494/h. Rented 08:06 ET, trained
  08:19–14:35, destroyed 14:50 (confirmed). 6 h 44 min, $3.68.
- **OLiMPiC scanned dev SER at 100k:** 0.0795, against l_system_100k's 0.0717 and its seeds' 0.0770 / 0.0767.
- **Dev** (2026-12-04; greedy, give-back, `--crop-model` pinned; headline scorer, omr_ned.py md5 94a1f7a0; Polish
  gold runs/analysis_2026-12-04/voicing_gold2, 49 two-staff pages; Spec 5 eval/spec5_dev_gold, 90 pages; paired
  page bootstrap, pooled = the mean of the two set means):
  - **Ownership crop (adopted):** Polish 3.215 → 2.786 (−0.429 [−0.819, −0.060]), Spec 5 4.773 → 4.267 (−0.506
    [−0.982, −0.063]), pooled **−0.467 [−0.768, −0.178]**.
  - **Crop E:** Polish −0.365 [−0.730, −0.018], Spec 5 −0.407 [−0.890, +0.021], pooled −0.386 [−0.680, −0.115].
  - These reproduce the pre-reboot scoring of the same reads (−0.48 and −0.395).
- **(l) seeds, ownership crop, pooled:** seed 0 3.994, seed 1 3.893, seed 2 3.799, mix 3.527. Mix minus seed 1:
  −0.366 [−0.641, −0.104]. Mix minus seed 2: −0.272 [−0.539, +0.008].
- **Per cause** (ownership crop; crop E in brackets):
  - **Inner breaks:** inner-break units on the four pages 303 → 59 (291 → 57); expected 325 → 30–60.
    - Op. 46 p016 75 → 5 (page OMR-NED 9.35 → 1.85); p017 80 → 0 (13.63 → 3.48).
    - Heller p019 69 → 34; p020 79 → 20.
  - **Long accents:** Spec 5 accent + staccato net −49 (−53), against an expected −38.
    - Accents missing on the listed pages: 20 → 16. Polish 055 6 → 6.
  - **V accents:** strong accents missing on the 15 in-scope pages 26 → 23 (32 → 18). Seeds 1 and 2: 35, 51.
  - **Shared beams:** not shown. The 22-unit class can't be recounted, and Czerny p046 bar 7 went 57 → 58.
- **Where the gain is:** Spec 5's 20 cause pages took 5,002 → 3,379 units; its other 70 pages 10,833 → 10,606.
  Polish 3,717 → 3,177, nearly all off the causes.
  - By kind: notes left out (Spec 5 notedel 1,585 → 880), voices (voiceins 1,489 → 861), missing bars (insbar
    533 → 277), and beam units off the cause pages (349 → 238 and 260 → 161).
- **Worse:**
  - Accents written where gold has none: Spec 5 14 → 28 (seeds 20, 13). This is 2.6's predicted failure; it fails
    its guardrail.
  - Spec 5 hidden tuplets: instuplet 3,446 → 3,628, edittuplet 1,213 → 1,576 (above all seeds).
  - Pages: Op. 53 p006 +3.1 and BSG 008 +4.2 are worse than against every seed.
- **Passed:** strong accents where gold has none (Polish 1 → 3, Spec 5 12 → 10).
- **Seed caveat:** the seeds span 0.20 pooled, and the mix beats all three. The gain is real; its size (0.27–0.47)
  and the two regressions are not settled by one run.
- **Verdict:** better than the base on both sets; the user's call on adoption. A second seed of this exact mix is
  worth it only to adopt it before the 2.1b run. Otherwise the 2.1b run is the second draw.

**Log** (`scratch/2026-12-04_full_run/`): lib.sh, read_all.sh, score.sh, score_all.sh, seeds.sh, analyze.py,
analysis_own.txt, analysis_E.txt, analysis_own_vs_seed{1,2}.txt, provenance.txt, memory.log.
- The first measurement (2026-12-03/04 in the session scratchpad) was lost in the 07:29 reboot. It was redone
  here; analyze.py was rebuilt, and its articulation counts are per paired note (marks on notes inserted or deleted
  whole are not counted), so they differ from the pilots' tools.
- Spec 5 at score.sh's `--jobs 8` was killed at the 6 GB cap; the copy runs `--jobs 4`.
- Peak memory: about 2.2 GB, the largest single process.
- Launch: runs/overnight_2026-11-14/launch_mix1202_2026-12-03.sh; run in runs/l_system_mix1202_100k.
- GPU: 12 dev reads under the shared lock, about 110 minutes of reading (382 minutes wall, including lock waits and the user's 11:27–11:40 hold).

## 2026-12-04 18:20: Problem Review, number drawn on hidden tuplet groups (diagnosis only)

Doc: https://claude.ai/artifact/DEcJ3GUZ1ysC4GLcr9kNKi (child of the tuplets Problem Review's "hidden drawn as
shown"). Scorer eval/omr_ned.py md5 94a1f7a0, whole page, print fixes; gold snapshot 16:14 ET (Polish voicing_gold2
cat md5 54c63ba7, eval/spec5_dev_gold working tree 45f596bf); scored on the 65 dev pages holding a gold hidden group.
All reads crop E (runs/crop_model/best.pt), greedy unless noted.
- **Size:** the mix (plus counting) writes a number on 54 / 1,130 hidden groups (Polish / Spec 5; 13% / 37%);
  unchanged on today's gold. Czerny Op. 821, Heller Op. 45 and 47 hold 76% of Spec 5's.
- **Gold:** 7 pages (360 units) checked by eye: no gold errors. 945 of Spec 5's 1,129 drawn groups sit on crops
  with no printed tuplet number at all.
- **Root cause, OLiMPiC v1 labels (ablation):** l_system_relabel_100k (3c i) against l_system_two_voice_100k (the
  repeat, same code, old labels), read today on the same pages: 0 / 122 against 29 / 822 (-86%); l_system_100k
  65 / 847; dpo_control (beam 4) 0 / 90. The relabel doesn't trade away shown numbers (shown read hidden 13 vs 10).
  Per epoch the mix shows the reader about 39,440 unnumbered groups labelled shown (OLiMPiC v1, weight 2), 25% of
  all its unnumbered groups; other sources 0 by eye (16 crops of the nine new sets checked today).
- **Reproduction:** spec 4's MuseScore hidden-number renders: the mix numbers 40% (clean) / 39% (degraded), the
  relabel and the repeat 0%. Verovio renders of 8 dev passages: no model numbers any; shown control all numbered.
- **Digits in the crop (about 14%, what survives the relabel, on fingered Peters editions):** white-outs on the mix:
  erasing Heller Op. 45 p045's printed 3s turns SSSS x3 to hhhh x3 (the reader can see numbers); Czerny No. 55:
  erase the 2 printed 3s -> 16 of 32 hidden, fingerings -> 27 of 31, both -> 33 of 34; Heller Op. 47 p021 s1:
  fingerings and pedal erased -> 16 of 16 hidden; Polish 003: 3s pasted under bar 1 number all 12 groups. Erasing
  all 5,137 digit-sized marks on 264 systems: numbered starts 1,400 -> 1,284, random patches 1,409.
- **Child reviews:** 0. User's call: olimpic_written_v2 in the next full run's mix.
- Files: scratch/2026-12-04_hidden_digit_pr/ (read.sh, score.sh, context.py, crop_context.py, exposure.py,
  whiteout.py, digit_erase.py, verovio_repro.py, reads/, scored/, fig/). GPU about 75 minutes of reading under
  the shared lock (238 minutes wall with lock waits); peak RSS 2.2 GB (reads), 1.8 GB (scoring).

## 2026-12-04 18:40: counting plus the reader's choice shipped (on by default); invented-tuplets Solution Review
Shipped on the user's call ("ship the counting + reader's choice with retro", about 16:35 ET). Solution Review
https://claude.ai/artifact/WzykZchdP5uANPtNGxKXbr (option 2.1 with 2.2(a)), Retrospective
https://claude.ai/artifact/JMcTKNHbRaQQFvQ18xpyBj, Problem Review "tuplets on today's reader" cause H2.
- **What:** train/seq/hidden_counting.py (new): a voice still overfull after the page rules is filled by reading
  runs of 3 (3:2) or 5 (5:4) unmarked notes of one plain length, each starting on a multiple of its span, as hidden
  tuplets. One filling: written. Several: the one the reader scores highest, teacher-forced on the system's crop
  (seq_pages.ReadersChoice). None, more than 64, or a forward/measure rest: left as read. PageRule.COUNTED_TUPLETS in
  ALL_RULES, applied in seq_pages.ruled_systems after the other rules; --no-counting turns it off. Each page's tally
  is in its report line and <page>.counting.json. The single-filling step is not certain (right in 80 voices, wrong
  in 15 on l_system's readings); the user accepted it at about 16:20 ET as there is no probabilistic alternative.
- **Verified with the repo code** (greedy, stored layouts, 62 GPU minutes): every page is byte for byte the
  scratch measurement's (dpo_control crop E 139/139, the mix crop E 139/139); with counting off, 556 stored pages of
  four reads are unchanged. Gold snapshot as the Solution Review: omr_ned.py md5 94a1f7a0, Polish rest_gold_2 (49
  dev pages), Spec 5 eval/spec5_dev_gold. Mean page OMR-NED, Polish / Spec 5 / pooled, off -> on:
  - dpo_control crop E: 2.870 / 3.902 / 3.538 -> 2.899 / 3.836 / 3.506; pooled -0.032 [-0.082, +0.008], Polish
    +0.030 [-0.005, +0.075], Spec 5 -0.066 [-0.138, -0.008].
  - dpo_control default crop (own): 2.899 / 3.906 / 3.551 -> 2.938 / 3.838 / 3.521; pooled -0.030 [-0.081, +0.013],
    Polish +0.039 [-0.002, +0.091], Spec 5 -0.068 [-0.140, -0.010].
  - l_system_mix1202_100k crop E: 2.794 / 4.304 / 3.772 -> 2.805 / 3.695 / 3.381; pooled -0.390 [-0.663, -0.158],
    Polish +0.011 [-0.034, +0.056], Spec 5 -0.609 [-1.043, -0.251]. Against dpo_control crop E: -0.157
    [-0.414, +0.091] (the default-reader question stays open).
- **Regression on today's default reader:** Polish on dpo_control +0.030 / +0.039 (both crops; CIs touch 0), from
  wrong single fillings (Polish 041 +0.78: a half and three quarters in 4/4 read as a quarter triplet; 051 +0.61).
  Hidden invented rises on every reader (dpo_control crop E 130 / 452 -> 146 / 512; mix 6 / 90 -> 26 / 114).
- **Reading time:** the choice scored 0.2-0.3 s per 49 Polish pages and 1.5-3.7 s per 90 Spec 5 pages (at most
  1.4 s on one page), under 1% of a 7-10 s page read.
- Tests: train/test_hidden_counting.py (7), eval/test_seq_pages.py CountingOnPages (2); 5 of 7 and 1 of 2 fail with
  counting off. Backups: scratch/backups/2026-12-04/ship_counting/. Work: scratch/2026-12-04_ship_counting/ and
  scratch/2026-12-04_invented_tuplets/.

## Default reader: the mix plus counting (2026-12-04, US Eastern, the user's decision)

From 2026-12-04 the default dev reader for experiments is `runs/l_system_mix1202_100k/average_100000.pt` (the 2026-12-03 full run), with counting plus the reader's choice on (shipped the same day, Retrospective https://claude.ai/artifact/JMcTKNHbRaQQFvQ18xpyBj) and the ownership crop. It replaces dpo_control. Measured on crop E, greedy: pooled 3.381 against dpo_control's 3.538, −0.157 [−0.414, +0.091]. That interval crosses 0, so it does not meet the adoption rule; the user chose it anyway, given the mix's −0.47 [−0.77, −0.18] over l_system_100k and its larger gain from counting (−0.39 against −0.03). Beam-4 reads of both, which would settle the comparison, are not run. Recorded in docs/EVALUATION_PROTOCOL.md ("The system").

## 2026-12-05 01:55: next full run prepared (train_seq.sh = the mix + 2.1b + OLiMPiC v2); headline scorer into git

CPU only; nothing launched, no Vast. Run doc: https://claude.ai/artifact/GwRES7dijZa7UxSg9ypKnV ("Next run" section).
- **Recipe:** scripts/train_seq.sh now trains l_system_mix1202_100k's recipe (seed 0, `--staff-samples-only
  staff_positions_v2 --height 512`, batch 10, cosine 3e-4 / warmup 4,800, `grandstaff_written_v2`, the mix's sets in its
  order) with two changes: `pdmx_v_accents_dotted_rows` (2.1b) for `pdmx_v_accents`, and `OLIMPIC_WRITTEN` =
  `olimpic_written_v2` for v1. The v2 default awaits the user's go (pilot or straight in). NW_SEQ_STEPS default
  192,000 -> 100,000.
- **Args diff:** new `train_seq.py --print-args` prints the options as a checkpoint stores them. `train_seq.sh
  --print-args` (NW_SEQ_DATA=data/seq516g_data, NW_TRAIN_WORKERS=12) against average_100000.pt's `args`: only the two
  `--data` entries differ. staff_experiment.sh with the same settings prints identical options. Loader workers decide
  the augmentation streams (seq.data, one generator per worker): the mix had 12; train_seq.sh takes NW_TRAIN_WORKERS
  (default min(nproc, 10)).
- **Fresh clone:** build_seq_data.sh now writes GrandStaff to `grandstaff_written_v2` and positions to
  `staff_positions_v2`, the names train_seq.sh reads (before, train_seq.sh read `olimpic_written`, which the script no
  longer built). Today's builders reproduce `olimpic_written_v2`, `grandstaff_written_v2` (29,500 systems) and the
  positions of GrandStaff v2, MusiCorpus and OLiMPiC scanned dev byte for byte (about 6 min CPU, peak 0.7 GB).
- **Not yet built:** `pdmx_v_accents_dotted_rows` exists nowhere (local or R2). The working tree's vocabulary.txt adds
  `staccatissimo` (strokes pilot, uncommitted); a run launched from this tree trains with it.
- **Scorer:** runs/analysis_2026-12-01/crop_adopt/score.sh is now tracked as scripts/score_dev.sh, defaults unchanged
  except `--jobs 4` (NW_SCORE_JOBS); the runs/ path calls it (old copy: score.sh.before_scripts_2026-12-05). On
  crop_adopt/reads/learned: Polish P.json byte-identical to the old script's (md5 799291d9, OMR-NED 2.61); Spec 5
  V.json identical at 4 and 2 jobs (507f6ebe, 3.57). The old script's Spec 5 at 8 jobs was killed even at an 8 GB cap.
  Swapped at 01:52 ET with no scorer running. Peak 2.2 GB per process; 11 min at 4 jobs.
- Backups: scratch/backups/2026-12-05/run_prep/. Work: scratch/2026-12-05_run_prep/ (mix_args.json, next_args.json,
  rebuild/, score_check/).

## Crop-edge gold: Czerny Op. 821 p017's fingering 5 given to the lower system (2026-12-07, US Eastern)

**Ruling.** The user ruled in chat on 2026-12-07 at about 01:45 ET, from scratch/2026-12-07_decisions/
czerny017_fingering5.png, that the fingering 5 between systems 2 and 3 of Spec 5 Czerny Op. 821 p017 (gap
`V/IMSLP242438-PMLP27118-Czerny,_Carl-160_Kurze_Uebungen_Op_821_Peters_6990-93_scan__017/1/3`) belongs to the lower
system, the Vivace: it sits just above that system's high E. The 2026-12-04 entry above had left it as a possible
further candidate. As with those rulings, gold had split the sign: its top bar (mark 9, rows 1720-1725, x 1582-1593)
was the upper system's by the nearness rule, and its body (mark 10) was already the lower system's. Checked by eye in
`crop_edge_labels.py zoom` before the change.

**Edit.** `eval/crop_edge_labels.jsonl`: mark 9 added to that gap's `lower` list, with the reason "piece of the
fingering 5 over the lower system's high E (user ruling 2026-12-07)"; the reviewer field is unchanged, and no other
line changed. `crop_edge_labels.py export` rebuilt `eval/crop_edges_gold.jsonl`. The old labels re-export the old gold
byte for byte (checked first), and the landed labels re-export the landed gold. Exactly 2 of 1,536 edges change, the
two sides of that gap: system 2 bottom (tight row 1725 -> 1648, no longer overlapping) and system 3 top (tight row 1719
unchanged, no longer overlapping). Spec 5 overlapping edges 328 -> 326. `test_crop_edges` passes (5).

**Rescore** (`crop_edges.py --paired`, the same stored rows as the 2026-12-04 entry, CPU; old gold -> new). Polish is
unchanged. Spec 5:

| crop | own kept % | takes foreign % | clean % |
|---|---|---|---|
| default (own + give-back) | 98.4 -> 98.5 | 21.1 -> 21.1 | 77.3 -> 77.4 |
| E + give-back | 97.4 -> 97.5 | 24.6 -> 24.6 | 72.9 -> 73.0 |
| E (no give-back) | 97.4 -> 97.5 | 29.3 -> 29.3 | 68.1 -> 68.2 |

All three crops cut row 1718 on both edges. On the old gold system 2's bottom edge cut the 5's top bar; on the new
gold both edges are clean. E + give-back minus the default is unchanged: Spec 5 own kept -0.9 [-1.8, -0.2], clean
-4.4 [-6.9, -2.4].

**Files:** scratch/2026-12-07_gold_landing/crop/ (apply_ruling.py, export_with.py, zoom_*.png,
crop_edge_labels_new.jsonl, gold_{old,new}_export.jsonl, gold_landed_reexport.jsonl, score_{old,new}.txt). The
2026-12-04 scripts lived in a wiped scratchpad, so apply_ruling.py and export_with.py were rewritten there. Backups of
both jsonl files and EXPERIMENTS.md: scratch/backups/2026-12-07/gold_landing/. Logged in "Gold confirmed by you"; tracker
row "Crop-edge gold candidates" updated. CPU only; peak memory 0.77 GB (export and scoring). Nothing committed.

## 2026-12-07 19:30: full run l_system_mix1207_100k, local (rests 2.1, slurred graces, lone notes 2.1, grace slashes)
- **Where:** the local RTX 5080, not Vast. The user: "if we finish our experiments before, say, 1am, we can do the
  training locally". Launch: scratch/2026-12-07_full_run/launch.sh (GPU lock, 16 GB cap). Run: runs/l_system_mix1207_100k.
- **Recipe:** scripts/train_seq.sh, which is l_system_mix1202_100k's recipe with the user's calls of 2026-12-04 to 12-07:
  - 2.1b's V set;
  - OLiMPiC written v2;
  - the shared-head set 2.8;
  - Q22's beamed graces at 0.3;
  - the four Verovio sets as *_xs_rests (rests 2.1 in place);
  - pdmx/beams_cross_staff_rests at 1 (0.81%);
  - slurred graces at 0.15 each (1.51%);
  - pdmx_lone_rests at 0.3 (0.78%).
  - Total 378,848 samples, all with staff positions.
- **Slash fix:** every Verovio fix set was rebuilt with grace slashes taken from the drawing (seq.grace_slash; MARKS.md
  2026-12-07 15:00). The rebuilt sets carry the original names. The old sets are in data/old_sets_2026-12-07_pre_slashfix/,
  outside the R2 push.
- **Tests:** train 598 and eval 241 pass (test_gold_overrides, test_hidden_tuplets and test_omr_ned under .venv-musicdiff).
- **Speed:** 30 samples/s (3.0 steps/s at batch 10), so about 9.5 h; done about 05:00-05:30 ET 2026-12-08. Memory 7.6 GB.
- **Then:** dev reads of both sets against the default reader, pooled CI. Also: the rests A case bars, grace 3.2 case bars,
  Polish grace value and slash edits, invented graces, the lone-notes target bars, and Q1's renders. Beam 4 is to be
  decided after this run.

### 2026-12-08 10:15: full run l_system_mix1207_100k done; dev against the default reader (not adoptable yet)
- **Run:** paused for the user's games 21:57-00:32 (stopped after the step-20,000 checkpoint, 900 steps lost, resumed
  from last.pt); ended 09:25 rc=0. About 25 samples/s while the R2 push shared the disk. Dev SER (averaged weights):
  0.166 at 20k, 0.077 at 50k, 0.066 at 90k, 0.067 at 100k. Peak memory reads 16,384 MiB (the cap); that count
  includes the page cache charged to the scope. The trainer's RSS was about 7.6 GB, and nothing was killed.
- **R2:** data/seq516g_data pushed, 168 shards, manifest written 05:31. The first push was OOM-killed at its 6 GB cap
  at 03:02 (shard 129); a rerun under 10 GB skipped the shards already up.
- **Dev** (average_100000.pt, seq_pages defaults, ownership crop, Q4's pinned gold; scratch/2026-12-08_full_run_eval/;
  GPU 19 min; scoring 5.1 GB peak; no page charged 100):
  - Polish 2.832 -> 2.824, -0.008 [-0.263, +0.243]; 23 better, 25 worse.
  - Spec 5 3.657 -> 3.324, -0.333 [-0.701, +0.019]; 52 better, 37 worse.
  - Pooled -0.171 [-0.392, +0.048]. The CI crosses 0, so this misses the adoption bar.
- **Where it moves** (breakdown.py, edit cost by op):
  - Spec 5: tuplet edits 2,081 -> 737 (OLiMPiC v2's hidden-tuplet labels), missed bars 277 -> 59. Against that, voice
    and note deletions rise: voiceins +269, voicedel +207, notedel +305, rest-context edits +102.
  - Polish: grace edits 362 -> 290 (graceedit -40, graceslashedit -17), tuplet -63; voiceins +29, editbeam +24.
  - Worst pages: Mendelssohn Op. 102 p005 +4.89 (a second upper voice, with rests, written in about 6 bars where the
    gold has none: voicedel about 33 per bar), Czerny p039 +3.90, p046 (bar 13 notedel 90).
- **Op. 102 p005** (no voice ruling for it in "Gold confirmed by you"): the new reader writes the cross-staff 16th
  arpeggio twice on the upper staff, as voice 2 and again as voice 5 (bar 16: the same 8 notes in both). A reader
  error, not gold. Exact duplicates across dev (duplicated_voices.py): Polish 3 -> 1 bars, Spec 5 4 -> 7, all 4 new
  ones on this page. So it is local, not what drives Spec 5's +780 voice/note units; those spread over Op. 38
  p005-p008 (which also gain the most on tuplets), Czerny p046/p049 and Op. 53 p017.
- **Case bars** (CPU agent, the pilots' scripts unchanged; scratch/2026-12-08_full_run_eval/cases/results.md; base
  reproduces the earlier numbers: placement, A = 88, the Q4 lone-note scores; peak memory under 100 MiB):
  - Graces: 3.2 case bars 57 -> 19 units (BSG b18 and b22 right; b23 13; Op. 38 b28 6, but no grace read). Invented
    graces Polish 50 -> 36, Spec 5 40 -> 31. Polish graceedit 90 -> 50, graceslashedit 34 -> 17; pages 081/022/017/091
    all down. Czerny p023 44 -> 21. Worse: Spec 5 grace units 354 -> 371 (138300 p014 +54); Heller p038 b13 3 -> 26
    (graces no longer read); beam units Polish 161 -> 208, Spec 5 441 -> 467.
  - Rests: A 88 -> 85 (the pilot's 2.1 got 58; Op. 38 p008 b7-8 17 -> 28, which 2.1 had fixed), B 23 -> 32, C 43 -> 30,
    D 27 -> 24. Rest units Polish 218 -> 202, Spec 5 1,326 -> 1,438. Home-staff guard intact. Printed rests written
    4,569 -> 4,607, hidden 505 -> 476.
  - Lone notes: 3 of the 6 target bars now right (096 b5, Heller p024 b20, MacDowell p015 b22); 096 b3/b4 and Night
    p012 b2 still wrong; page 096 11.23 -> 12.26.
  - Skipped: Q1's renders and the rests synthetic renders (GPU).
- **Beam 4** still waits for the user.
- **DECIDED 2026-12-08 (the user): adopted** as the default dev reader (docs/EVALUATION_PROTOCOL.md). Committed with
  the code and scripts that trained it.

### 2026-12-08 15:00: hidden counting counts every voice from the measure's start (adopted)

Solution Review "hidden tuplets counting leaves out" (https://claude.ai/artifact/YVJVssVBYhJp5dU5c3AUN5), item 2.
- **Cause:** counting searched each voice's fillings from the reader's own backup position (`voice.start`), but the
  page writer takes every backup back to the measure's start (`rewind_to_measure_start`). A reader backup that landed
  mid-measure left a voice with no filling (138300 p009 b8, b24; Heller Op. 47 p024 b27). Counting from the measure's
  start matches what is written, so it is certain. A first version (start where the filled voice ends) was dropped:
  it made Op. 46 p017 b21 worse by 14 units.
- **Change:** `fillings(timed, MEASURE_START, b)` in train/seq/hidden_counting.py; 4 tests
  (`EveryVoiceIsCountedFromTheMeasureStart`), 3 of which fail on the old code.
- **Dev** (counting rerun on the stored new.E readings, CPU; scratch/2026-12-08_sr_hidden_tuplets/out/start0_nc;
  against new.E): Polish +0.006 [+0.000, +0.018] (0 better / 1 worse), Spec 5 -0.042 [-0.078, -0.011] (8 / 2),
  pooled -0.018 [-0.037, -0.001]. 11 bars turn right (tuplet edits 200 -> 64 units); 2 turn wrong (+10: Polish 093 b18,
  138300 p014 b15, voices misread elsewhere, the counting risk accepted 2026-12-04); Op. 38 p007 b5 neutral.
- **DECIDED 2026-12-08 (the user): adopted** although Polish's CI touches 0 from above. Default dev reads with the fix:
  scratch/2026-12-08_sr_hidden_tuplets/out/start0_nc.
- **Item 3, the previous page's meter: DECIDED 2026-12-08 (the user): option (a)**, carry the bar across page breaks
  when a piece's pages are read in order; built with whole-piece reading, not measured on dev (TODO.md). With gold's
  meter standing in on the 12 dev pages whose guess differs: Polish +0.001, Spec 5 -0.026 [-0.067, +0.000], pooled
  -0.012 [-0.033, +0.001]. Czerny p038's hidden 12-note groups print no number (checked by eye); gold is right.
- **Beam 4: DECIDED 2026-12-08 (the user): parked.** "I want to get the base model as strong as possible before
  experiments like that." Greedy stays the default; beam 4's last measure (on mix1202) was pooled -0.148
  [-0.276, -0.025] at 4.7x read time.

### 2026-12-09 15:00: uneven-beam-ink augmentation, pilot (arm vs control fine-tunes)

Problem Review "hidden tuplets counting leaves out", item 4 (Op. 53 FE's two-tone heavy beam read as two beams);
approved by the user 2026-12-08 22:05. Work in scratch/2026-12-08_uneven_beam_aug/ (the machine powered off 02:30 on
2026-12-09 mid-pilot; resumed 11:57 from the finished arm).
- **Augmentation:** `UnevenBeamInk(share)` in train/omr/augment.py, `--uneven-beam-ink SHARE` in train_seq.py
  (default 0). On each beam found in the crop, the top 25-45% keeps its ink and the rest is lightened 20-50% of the
  way to paper with a fine mottle; ink is only lightened; labels untouched; nothing pasted. Applied first in
  `seq/data.degrade`. 6 tests in train/test_augment.py. By eye: 24 crops look like the FE beams, all labels match.
- **Reproduces the failure:** on clean hidden-triplet renders the base reader reads 16ths in 0/8 drawn as is, but
  13/24 (0.75 interline beam) and 21/24 (1.0) with the augmentation applied.
- **Pilot:** 4,000-step fine-tunes of mix1207 at 100k on its own recipe, lr 3e-5: arm `--uneven-beam-ink 0.25`,
  control 0.
  - Augmented renders read with a 16th: control 14/24 and 21/24, arm 0/24 and 4/24.
  - Op. 53 p007 sys 3, 16ths: base 29, control 29, arm 7 (31 eighths). 16ths on p005-p007: 64, 63, 15 (gold has about
    10).
  - **Dev, arm against control:** Polish 2.883 -> 2.851, -0.032 [-0.263, +0.187]; Spec 5 3.321 -> 3.179, -0.142
    [-0.321, +0.033] (47 better / 31 worse); pooled -0.087 [-0.234, +0.051]. Against start0_nc: pooled -0.041
    [-0.153, +0.068]. The CI crosses 0, so not proven on dev.
  - By edition (Spec 5, sum of page deltas, arm - control): Op. 53 FE -5.28 over 4 pages (p005 3.38 -> 1.74, p007
    5.01 -> 3.00), Op. 85 -4.13, Heller Op. 45 BNE -2.38 over 11 (the pale-streak edition), Op. 46 -2.31; worst Op. 102
    +4.94 over 4 (p001, p003, p005: the arm writes 8-39 more notes, no 16ths lost; p005 is the page whose upper voice
    doubles, a decoding choice).
- **Cost:** 124 GPU min (training 26 + 27, peak 10.7 GB; reads and checks the rest); scoring peak 5.0 GB.
- Nothing committed. Fine-tunes are not candidate readers; the question is whether the augmentation goes into the next
  full run (the user's call). The crop-height Solution Review (https://claude.ai/artifact/SMfKHCNLu5WijtyjWvtJUT)
  proposes adding a pale-streak form for Heller Op. 45 BNE to the same augmentation.

### 2026-12-09 15:45: two identical fine-tunes differ on dev by GPU nondeterminism alone
The uneven-beam pilot's control and the A1 pilot's control are the same recipe (mix1207 recipe, `--init`
mix1207 average_100000, 4,000 steps, lr 3e-5, seed 0). Their losses agree to 3 decimals but the weights differ
(different checksums), from GPU nondeterminism.
- Dev (scratch/2026-12-09_control_noise/): Polish 2.883 vs 2.909, +0.026 [+0.002, +0.055]; Spec 5 3.321 vs 3.265,
  -0.057 [-0.124, -0.003]; pooled -0.015 [-0.051, +0.014]. Mean page difference 0.04 (Polish) and 0.10 (Spec 5), up to
  1.5 on one page; 5 of 90 Spec 5 pages move by more than 0.5.
- **So the page-bootstrap CI does not cover training noise:** both per-set CIs exclude 0 between two copies of one
  model. A per-set result of about 0.06 or less, or a "set got worse" of that size, can be noise even when its CI
  excludes 0. The adoption rule (pooled CI excludes 0, neither set worse) should be read with this margin, or with
  a second seed for close calls.
- The crop-height Solution Review found the same instability at read time (1 px of white moves a reading about 40% as
  much as switching crop height).

### 2026-12-09 16:50: crop height follow-ups: white floor at 0.0, pale-streak beams, one read

Follow-ups to the crop-height Solution Review (https://claude.ai/artifact/SMfKHCNLu5WijtyjWvtJUT, section "Follow-ups
run 2026-12-09"). Work in scratch/2026-12-09_crop_followups/. 97 GPU min; peak 6.8 GB training, 4.8 GB scoring.

- **B, white floor (5.5 interlines above and below the staff) on the 0.0 crop, default reader:** 0.0 alone goes from
  +0.248 [+0.068, +0.464] behind the default (two heights) to +0.038 [-0.117, +0.205]. Against plain 0.0: pooled
  -0.210 [-0.427, -0.011], Spec 5 -0.395, Polish within 0.03. Op. 38: +7.47 behind the default becomes -5.86 ahead,
  all four pages better. Still behind: Heller BNE (+8.92) and Op. 53 FE (+5.74), the uneven-beam editions.
- **A, pale-streak form of UnevenBeamInk (--uneven-beam-streak 0.5, share 0.25):** measured on BNE p022 (2-4 px streak
  in a 10 px beam). Reproduces on renders (base reads 469 of 512 triplet eighths as 16ths at 0.0); the arm fixes
  them (0 of 512; two-tone arm 8). Dev, streak vs control pooled +0.016 [-0.096, +0.134]; streak vs two-tone arm
  +0.103 [-0.011, +0.227]. The two-tone form already fixes BNE; the streak form only helps beams thicker than the dev
  editions print. Code uncommitted (augment.py, train_seq.py, 6 tests).
- **C preview:** the two-tone pilot arm read once at 0.0 with the floor, against the default reader's two heights:
  pooled -0.063 [-0.209, +0.098] (Polish -0.051, Spec 5 -0.074) at half the reading time. A pilot fine-tune, so a
  preview only; the test is the next full run.

### 2026-12-09 18:50: seed-to-seed noise in the 4,000-step pilots is about 5 times the GPU noise

The A1 pilot's control (scripts/train_seq.sh from mix1207 average_100000, lr 3e-5, warmup 400, 4,000 steps) trained
with seed 0 and seed 1 (scratch/2026-12-09_seed1_pilots/cmp_a1.txt):
- Control seed 1 vs seed 0: Polish +0.276 [+0.081, +0.495], Spec 5 +0.014 [-0.124, +0.152], pooled +0.145
  [+0.021, +0.274]. The same recipe and seed twice (15:45 entry) differed pooled -0.015.
- The A1 arm, seed 1 vs seed 0: pooled -0.149 [-0.264, -0.038].
- Missed or extra barlines (a page's measure count changes, and whole-page alignment shifts everything after it)
  explain about a third: Polish control 13.5 points in all, 5.0 of them on the 2 pages whose measure count changed
  (Polish 051 alone: 22 measures against 23, +3.05). The rest is spread over many pages (measure_shift_a1.txt).
- So one arm-vs-control pair cannot resolve a pooled effect under about 0.15, even when its CI excludes 0. Earlier
  single-seed pilot verdicts near that size should be read as unresolved. Seeds 1 and 2 of the uneven-beam pilot and
  seed 2 of A1 are running to measure this further (scratch/2026-12-09_seed{1,2}_*).

### 2026-12-09 20:45: uneven-beam pilot, seed 1; seed decides more than GPU noise

Uneven-beam pilot repeated with seed 1 for arm and control (scratch/2026-12-09_seed1_uneven/; 77 GPU min, peak
5.0 GB scoring; comparisons in scratch/2026-12-09_seed1_pilots/cmp_uneven.txt).
- Seed 1, arm vs control: Polish -0.259 [-0.465, -0.057], Spec 5 -0.073 [-0.216, +0.077], pooled -0.166
  [-0.298, -0.040]. Seed 0 was pooled -0.087 [-0.234, +0.051].
- Mean over the two seeds: Polish -0.145 [-0.304, +0.004], Spec 5 -0.108 [-0.226, +0.001], pooled -0.127
  [-0.223, -0.034]. Both seeds lean the same way on both sets.
- The arm is stable across seeds (arm1 vs arm0 pooled +0.011); the control is not (Polish 2.883 -> 3.139).
- The two seed-1 controls (this pilot's and A1's, the same recipe and seed) differ only pooled +0.040
  [+0.008, +0.078], with no measure-count changes; the seed-0 pair differed -0.015. Both seed-1 controls read Polish
  about 0.26-0.30 worse than both seed-0 controls. So the seed (data order and augmentation draws) is the main
  source of pilot noise, not GPU nondeterminism, and seed 1's control is a poor draw on Polish.
- An arm that adds data or augmentation draws its random numbers differently, so arm and control at the same seed
  are effectively different draws; the arm-vs-control CI must allow for seed variance. Seed 2 of both pilots is
  running (scratch/2026-12-09_seed2_*).

### 2026-12-10 03:40: uneven-beam pilot, seed 2: better over three seeds

Seed 2 for arm and control (scratch/2026-12-09_seed2_uneven/; about 80 GPU min; scratch/2026-12-09_seed1_pilots/
uneven_3seeds.txt).
- Seed 2, arm vs control: Polish +0.024 [-0.179, +0.238], Spec 5 -0.179 [-0.330, -0.037], pooled -0.077.
- Three seeds: Polish -0.089 [-0.237, +0.054], Spec 5 -0.132 [-0.235, -0.034], pooled -0.110 [-0.200, -0.023].
  Spec 5 is better in every seed (-0.142, -0.073, -0.179); Polish is mixed (-0.032, -0.259, +0.024).
- Seed 3 and the floor reads across seeds are running (scratch/2026-12-10_floor_seeds/, scratch/2026-12-10_seed3_uneven/).

### 2026-12-10 06:00: one read at 0.0 with the white floor, across six pilot models

The six uneven-beam pilot fine-tunes (arm and control, seeds 0-2) each read dev once per system at the 0.0 height with
the 5.5-interline white floor (crop follow-ups' floor.py), compared with the same model's default two-height reads
(scratch/2026-12-10_floor_seeds/out/compare_3seeds.txt once seed 3 lands; about 45 GPU min, 7 min a model).
- One floored read against two heights, mean over six models: Polish -0.051 [-0.251, +0.164], Spec 5 +0.089
  [-0.036, +0.220], pooled +0.019 [-0.096, +0.149]. Spec 5 is worse for every one of the six models (+0.015 to
  +0.259); Polish swings both ways (-0.359 to +0.182). So reading once costs Spec 5 a little (about 0.09) and halves
  reading time; the single-model preview (-0.063) was a lucky draw.
- The uneven-beam augmentation under the floored single read: arm vs control, three seeds, Polish -0.085, Spec 5
  -0.177 [-0.370, -0.022], pooled -0.131 [-0.236, -0.037]; at two heights -0.110 [-0.200, -0.023]. Its gain holds
  either way.
- The floor against plain 0.0 (option B) was not re-measured here; no plain 0.0 reads exist for these models.

### 2026-12-10 07:00: uneven-beam pilot over four seeds; one floored read over eight models

- Seed 3 (scratch/2026-12-10_seed3_uneven/): arm vs control pooled -0.152 [-0.266, -0.046]. Four seeds
  (uneven_4seeds.txt): Polish -0.098 [-0.226, +0.026], Spec 5 -0.143 [-0.241, -0.051], pooled -0.121 [-0.203,
  -0.043]; Spec 5 better in all four seeds, Polish in three of four.
- One read at 0.0 with the 5.5-interline floor against two heights, all eight models (scratch/2026-12-10_floor_seeds/
  out/compare.txt): Polish -0.045, Spec 5 +0.091 [-0.031, +0.225], pooled +0.023 [-0.095, +0.158]. Spec 5 is worse
  for all eight models (+0.015 to +0.259). The uneven-beam arm vs control under the floored read, four seeds:
  pooled -0.135 [-0.234, -0.047].

### 2026-12-10 13:45: the meter carried from the previous page, measured on dev

TODO.md "the meter carried across pages" (decided 2026-12-08). Whole-piece reading (`seq_pages.py ... score`) already
carries the bar across page breaks: it reads all pages' systems in one pass, so nothing was built. Dev pages are read
alone, so the gain was measured by carrying into each Spec 5 dev page the bar in force at the end of the default
reader's reading of its previous page, where that page is also a dev page (33 pages, chained along runs; Polish dev
pages are named by dataset id, so they have no known predecessor). Work in scratch/2026-12-10_meter_carry/
(carried_bars.py, read_carried.py).
- **GPU, reader's choice live** (the 33 pages read twice, without and with the carried bar; every other page from
  start0_nc; 11 GPU min, peak 5.1 GB scoring): Spec 5 3.281 -> 3.222, -0.059 [-0.123, -0.010]; pooled -0.029
  [-0.064, -0.005]; 4 pages better, none worse: Heller Op. 47 p037 -1.85 and p038 -1.14, Op. 85 p002 -1.41,
  Op. 38 p006 -0.90. The other 29 carried bars matched the page's own guess or a printed time signature.
- **CPU rerun** (counting replayed on the stored readings): -0.051 [-0.105, -0.010], pooled -0.025; two Heller pages
  needed choices the stored pages never made (filled by the replay's fallback, logged), hence the GPU check.
- With gold's meter standing in (2026-12-08) the estimate was -0.012 pooled: the readings' own bars do better than gold's.

### 2026-12-11 01:05: full run l_system_mix1210_100k on dev; the white floor again; what the bars say about the meter

Times US Eastern. Work: scratch/2026-12-11_full_run_eval/. Run: commit aba3443's recipe (the 1207 recipe plus uneven beam ink 0.25 and
one-stem cross-staff chords 0.4), 100k steps, seed 0, Vast RTX 5090, finished about 21:30 on 2026-12-10. Gold as before the
2026-12-10 rulings were landed.

| | default (1207) | new (1210) | change [95% page bootstrap] |
|---|---|---|---|
| Polish, 49 pages | 2.830 | 2.735 | -0.094 [-0.355, +0.168] |
| Spec 5, 90 pages | 3.283 | 3.197 | -0.086 [-0.493, +0.339] |
| pooled | | | -0.090 [-0.331, +0.165] |

- **Not adopted** (the CI spans 0): the default reader stays l_system_mix1207_100k.
- **Heller Op. 45 p047 (Lemoine)** 0.60 -> 12.51, 0.067 pooled: its 3/4 read as 2/2, so counting fills no voice. With the meter
  corrected and recounted: 0.41.
- **Sources** (pooled, default -> new with p047 corrected): voice 0.421 -> 0.322, beam 0.159 -> 0.119, note missed/extra 0.535 -> 0.494,
  pitch 0.269 -> 0.239; the rest within 0.03. 63% of what is left is the same kind of edit in the same bar as the default's, 30%
  another kind in a bar the default also gets wrong, 7% in bars the default has right.
- **White floor (option B) on this model**, 0.0 crops floored to 5.5 interlines inside the two-height read: pooled +0.043
  [-0.062, +0.150]. With the default's -0.029 [-0.138, +0.076]: no gain on either model.
- **The meter from the bars alone** (meter/evidence.py, hand-set likelihoods, dev only): where no time signature is read, pooling every
  bar of the page names the gold's bar length on 61 of 61 pages (both models); today's per-system guess is wrong on some system of 5 (default)
  / 6 (new) pages. Worth about -0.02 pooled on the default; a further -0.04 rests on Polish 096, where the replay took the first
  filling without asking the reader. Whole-piece reading already carries the meter over the same Spec 5 pages.
  Against a signature that was read, the bars disagree on 4 of the new model's 71 one-signature pages: p047 (the bars right), two
  pages whose meter seems to change partway, Czerny p041 (the signature right, narrowly).
- **Bars that do not add up** (meter/ceiling.py): on single-meter pages whose bar count matches the gold, 12% of the default's bars, holding
  1.04 of the 2.62 pooled cost placed there. An upper bound for any repair of such bars.

### 2026-12-11 01:40: the gold rulings of 2026-12-10 landed; both stored readings rescored

Times US Eastern, bars from 0. Landed 01:16. Work: scratch/2026-12-11_gold_landing/ (land.py made the edits; golddiff.txt is every parsed
note, sign and slur that changed). No scorer change, no GPU.

- **Gold.** Polish rebuilt into runs/analysis_2026-12-11/gold_rulings/gold_polish_print (15 pages differ; scripts/score_dev.sh's new
  default); Spec 5 edited on 11 pages of eval/spec5_dev_gold; 20 print fixes added.
  - Review cards: 30 of the 35 ruled "correct". Not landed, back to the user: 6, 11, 30, 32, 35 (the card showed another note or bar than the
    disputed one, and there the print agrees with gold). Cards 8, 9, 14, 20: gold stands.
  - A7, a natural printed once for two voices shown in both: 13 spots. Left: Polish 022 b14 and 083 b10 (one stem printed), 110 b13
    (gold's A-flat beside A natural: a gold candidate).
  - A14/A15, signs not drawn on the main note after a signed grace or on a tie's end: 11 print fixes on 4 pages.
- **Scores** (same readings; page bootstrap):

| | gold before | gold now | change [95%] | pages better / worse |
|---|---|---|---|---|
| default (1207), Polish | 2.830 | 2.783 | -0.047 [-0.073, -0.023] | 16 / 0 |
| default (1207), Spec 5 | 3.283 | 3.270 | -0.013 [-0.024, -0.004] | 12 / 0 |
| new (1210), Polish | 2.735 | 2.689 | -0.047 [-0.075, -0.022] | 16 / 0 |
| new (1210), Spec 5 | 3.197 | 3.184 | -0.013 [-0.024, -0.004] | 12 / 0 |

- **New against default** on the new gold: Polish -0.094 [-0.355, +0.169], Spec 5 -0.086 [-0.493, +0.339], pooled -0.090 [-0.331, +0.166]:
  unchanged, the default reader stays. Each reader gains 0.030 pooled from the gold alone. The cards came from places where a reading
  disagreed with gold, so a drop was to be expected; it is not a reader gain.
- Compare later runs only with scores on this gold. Peak memory 4.8 GB (scoring, 8 GB cap, 4 jobs, about 10 min a reading).

### 2026-12-11: first mistake in bars that do not add up (measurement; no pilot)

Question: would a second read, told that a bar does not add up, have a near tie to tip at the bar's first mistake?
Rule set beforehand: worth a pilot only if, on dev, at least 1/3 of the flagged wrong bars have the right token within 3 nats at the first mistake, AND forcing it makes at least half of those bars right.
Result: **not worth a pilot.** The first half passes (129 of 285, 45% [39, 52]); the second fails (49 of 129, 38% [27, 50]; 65 needed).

Reader l_system_mix1207_100k, its stored dev reads (P + V) after the page rules and counting; gold as of before the 2026-12-11 landing. Flagged = some voice does not fill the bar and no filling exists. 95% intervals from a page bootstrap (OLiMPiC: by piece).

| | dev | OLiMPiC scanned dev |
|---|---|---|
| bars judged | 3480 | 2314 |
| flagged and wrong / flagged and right | 285 / 92 | 215 / 82 |
| of these, another voice fills the bar | 263 / 67 | 158 / 53 |
| right token within 1 / 2 / 3 / 5 nats | 14 / 31 / 45 / 72% | 18 / 37 / 47 / 65% |
| forced within 3 nats: bar right / adds up | 38 / 47% | 52 / 56% |
| flagged wrong bars fixed within 1 / 2 / 3 / 5 nats | 5 / 13 / 17 / 24% | 11 / 21 / 25 / 33% |

- Cost ceiling on dev: flagged wrong bars hold 1.12 of the 3.18 pooled points; the bars fixed within 1 / 2 / 3 / 5 nats hold 0.03 / 0.08 / 0.10 / 0.13.
- First mistakes (dev): duration 25%, pitch 16%, where a voice enters 14%, tuplet 7%, dot 7%, backup 7%, grace 6%, rest 5%, chord note 4%, note missing 4%, note extra 3%, barline 1%. Timing first (duration, dot, tuplet, rest, entry) in 59%.
- Usually confident: median P(written) 0.84, median log-odds 3.35; the right token is second in 72%.
- Why forcing fails: the bar goes wrong again, median 12.5 tokens later, usually at a pitch. 22 of the 80 not repaired do add up.
- A rule that knows only the mismatch (of the 3 closest decisions within 3 nats, the closest whose change makes the bar add up) repairs 30 of 285 and spoils 4 of 92 right bars.
- Limits: 83 dev bars without a known meter left out. By eye, 5 of 34 dev cases and 3 of 9 OLiMPiC cases were gold, voicing or print artifacts; none of the 12 sampled from the 80 not repaired.
- GPU 14 minutes, peak memory 5.1 GB. Files: scratch/2026-12-11_first_mistake/ (analysis.txt has every table).

### 2026-12-11 12:35: why the reader skips bars on long systems: the picture's own place code slips back (diagnosis; no training)

Times US Eastern. Work: scratch/2026-12-11_long_bars_cause/ (PLAN.md has the predictions, tables/ every table). Readers: the arms of
scratch/2026-12-11_sr_skipped_bars: short (control), jitter, long. 96 renders of 12 bars (48 scores, clean and degraded), 100 joined dev scans of 10-14
bars (24 pages). Right text is given; "skip" = at the first word where bars j and j+1 differ, bar j+1's word is the likeliest. Bars 7-9 asked,
whatever the outcome. 95% intervals by score or page.

**Two corrections first.**
- mem_split's "later bars hidden after encoding: 0 of 41 lose a bar" is wrong: the reader still skips the bar and then repeats the last ones, and the
  count pairs the skipped bar with a repeat. Judged bar by bar, 41 of 41 still lose a bar (recheck_mem_split.py).
- joins.py cut labels at the letters "measure", so each whole-bar rest (rest:measure) counted as an extra bar. Recounted on joins of 10-14 bars: default 71 of
  102 lose a bar, short 74, jitter 58, long 49 (was 79, 80, 66, 61 of 105). 25 of the 102 also have labels over 1,023 words, more than the
  decoder can write.

**Cause.** The decoder goes to the place in the picture whose code matches its word number. That code is made in the encoder and is
not fixed: the more staff and barlines follow a bar, the lower its code. By bars 8-10 of a long system the code has slipped by about half a bar, and the next bar
fits the word number better.

| Later bars (j+2 on) | Renders, short | Scans, short | Renders, long | Scans, long |
|---|---|---|---|---|
| as drawn | 41% [34, 48] | 44% [34, 55] | 9% [4, 15] | 22% [12, 33] |
| hidden from the decoder after encoding | 38% [31, 46] | 42% [31, 54] | 8% [4, 14] | 23% [13, 36] |
| whole picture, early bars' encoding not allowed to see them | 22% [16, 28] | 10% [6, 14] | 11% [6, 16] | 5% [3, 9] |
| cut off | 6% [2, 10] | 11% [5, 17] | 1% [0, 4] | 2% [0, 4] |
| bare staff, same length | 32% [24, 41] | 21% [13, 30] | 8% [3, 14] | 6% [3, 9] |
| bare staff, barlines kept | 38% [30, 47] | 34% [23, 46] | 9% [4, 14] | 15% [8, 24] |
| bare staff, twice the length | 64% [55, 72] | 40% [30, 50] | 31% [23, 41] | 17% [9, 28] |
| shuffled (scans: 185 questions, whole 46%) | 40% [33, 48] | 45% [33, 56] | 9% [4, 14] | 27% [15, 40] |

n = 280 (renders) and 243 (scans) bars. Bare staff twice as long as the system, added after 6-bar systems that read right, makes them skip: bars 3-5 of renders 0% ->
24% [16, 32], scans 1% -> 8% [4, 11]; hiding it from the decoder changes nothing (22%, 6%).

- **Where it looks:** one or two neighbouring bars, never a blur over the system. On skips the locating heads give bar j 0.37-0.39 and bar j+1 0.48-0.49; on right reads
  0.58-0.63 and 0.27-0.30; in 6-bar systems bar j gets 0.94. Eight heads in decoder layers 1-2 (chosen on half the sources) carry it: their outputs from the
  right read (numbers one bar lower) cure 92% [84, 100] of skips in the other half (n=38), and the reverse breaks 79% [64, 92]; the other 40 heads cure 21%.
- **Windows (known barlines):** with bars j-1..j+1 in sight it still skips (greedy first error a skip: renders 83% against 81%; scans 61% against 68%).
  With bar j+1 hidden as well, 98% and 97% of systems have every bar in place: the notes are intact, only the place is wrong.
- **Scan look is not it:** the same music drawn clean or drawn and augmented skips as often as the scan (long arm, bars 6+: 23%, 22%, 22%).
- **Arms:** long keeps the same mechanism but starts with more slack (bar 9 of 12: +0.5 bar, short -0.45). jitter doubles the slack in early bars, and
  it is gone by bar 8 all the same. What long still loses on scans goes with words: bars 7-9 skip 4% [0, 10] under word 500, 28% [17, 42] over 600.
  23% of its long crops have over 600 words, 1-2% of the other sets.
- **Polish 060:** the two bars share their first six words, so the place has to be told six words into the bar. Numbers 15 too high are enough for short and long, 20-30 for
  jitter. In jitter only the numbers of the bar already written matter; in the others mainly those of the words being written.

Theories: too many candidates in the decoder is refuted. "Share of the system" holds in a weaker form (length and barlines that follow both count; stretching the whole
picture does matter, so it is not a pure share). An address that fails at high bar numbers whatever follows explains only the 6-11% left after the cut.

GPU 34 minutes, peak memory 2.9 GB.

### 2026-12-11 12:50: skipped bars on long systems: longer training systems and moved word numbers (pilots); neither passes

Times US Eastern. Solution Review: https://claude.ai/artifact/9fAHfEheFNxM3MWTX6cgoc. Work: scratch/2026-12-11_sr_skipped_bars/ (arm_table.py,
joins_by_words.py, compare.py of 2026-12-07_lone_notes_q4). Arms: 3,000 steps from l_system_mix1207_100k on the l_system_mix1210_100k recipe, seed 0,
lr 3e-5, 20% of crops from the set that differs. short: 2-6 bars (control). long: 7-12 bars (2,862 systems). jitter: short's crops; in training only, the
decoder's word number jumps by up to 40 at each barline. Crops wider than the model's 4,096 columns were left out of both sets (40% of the long ones
were squeezed, up to five times). Pass marks were fixed before any arm was read. Joined scans are counted against the barlines drawn.

| Measure | default | short | jitter | long | Pass mark |
|---|---|---|---|---|---|
| A. renders of 10-12 bars that lose a bar, of 288 | 150 | 172 | 135 | **26** | 86 |
| B. joined dev scans of 10-14 bars that lose a bar, of 102 | 71 | 74 | 58 | 49 | 37 |
| C. numbers one bar too high: skips to bar 5, of 54 | 48 | 46 | **2** | 35 | 23 |
| D. Polish 060, right text, numbers 30 too high: loses a bar, of 12 | 12 | 12 | 12 | 12 | 6 |
| F. count wrong: renders of 5-7 bars, of 288; joins of <= 6 bars, of 125 | 0; 0 | 0; 0 | 0; 2 | 0; 0 | 2% |

Dev (gold pinned after the 2026-12-11 landing; page bootstrap):

| | Polish | Spec 5 | pooled |
|---|---|---|---|
| short against default | -0.010 [-0.187, +0.166] | -0.094 [-0.277, +0.090] | -0.052 [-0.175, +0.077] |
| jitter against short | +0.254 [+0.012, +0.529] | +0.146 [-0.091, +0.408] | **+0.200 [+0.031, +0.388]** |
| long against short | +0.072 [-0.097, +0.232] | +0.096 [-0.091, +0.294] | +0.084 [-0.039, +0.208] |
| long against default | +0.062 [-0.126, +0.248] | +0.002 [-0.176, +0.190] | +0.032 [-0.099, +0.165] |

- **Neither passes:** long passes A and F, not B; jitter passes C and F, not A, B or D. jitter is worse on dev: rejected. No combined arm was trained.
- **Before training** (right text, numbers changed): the default reader still gets 91-93% of words right with jumps of 40, 49-52% with numbers restarted at each
  bar, 40-44% with none.
- **The joins are denser than print.** Of 768 dev systems (the default reader's readings), 111 have 7 bars or more; one of those has over 600 words (614),
  and none of 9 bars or more has over 474. Of the 102 joins of 10-14 bars, 8 have 614 words or fewer, and 25 have over 1,023, more than the decoder can
  write. The longest dev system has 875 words (4 bars). Split found after the results were in.
- Listed pages, wrong counts of 84 jittered readings (Polish 051 bars 3-4 left out, 12 of 12 wrong in every arm): default 14, short 19, jitter 33, long 11.
- One seed each; the dev effect of long is not resolved. This cause is worth 0.03-0.05 pooled.
- Open: the rotary-decoder full run (l_system_rotary_100k) on the same measures.

GPU 145 minutes logged, plus about 10 lost to the 02:29 restart. Peak memory 11.8 GB (training, 13 GB cap).

Recommended, the user's call (Solution Review Section 5): a set of 7-12-bar systems at about 5% of the next full run (about 6,500 systems at weight 3, natural
density), left out if the rotary model passes A, B and F.

### 2026-12-11 15:50: Problem Review, notes missed or added: the conditions and their causes (diagnosis; no training)

Times US Eastern. Work: scratch/2026-12-11_pr_notes_missed/. Doc: https://claude.ai/artifact/XSsH8bqz9ZeoEXUraiRo39. Reader l_system_mix1207_100k
(ownership crop, greedy, counting), its stored dev reads (scratch/2026-12-11_gold_landing/out/base_new.E) on the gold landed 2026-12-11 01:16.
notes_table.py re-runs the headline comparison page by page and keeps every note event with what the scorer did with it (all 139 page
scores equal the headline to 0.01); conditions.py and adjusted.py give per-condition rates against the notes read right.

- **Size.** Notes missed or extra (noteins/notedel, no graces or rests) 0.536 pooled (missed 0.331, extra 0.205): 358 of 40,683 gold note
  events missed (0.88%), 235 of 40,516 read events extra (0.58%).
- **60% is the scorer's accounting** (0.321): the note is read with its pitch but in another voice or chord at its onset (0.146), a bar
  split at a system break (0.066, Czerny p038), another onset after an earlier length error (0.062), the neighbouring bar (0.039), other staff
  or length (0.008). Real misses and extras with no same-pitch partner near: 0.215.
- **Conditions** (rate per gold note event, page bootstrap; adjusted odds from one logistic regression with page fixed effects):
  one-voice staff-bar 0.35% missed, two voices 1.47% (adj. odds 4.3 [2.3, 10.6]), 3+ voices 2.6% (11); inner voice 1.94% (real misses 5.3x
  the rest); lower staff adj. odds 2.7; a third of the bar's other notes wrong 13.6% (21x). Not conditions once voices are held: ledger lines,
  between the staves, chord size, 16ths, dense bars, ties/slurs/articulations, the place in the system (bar 8+ 0.63 adjusted).
- **Real causes** (first match): a repeat written once too often or too few 0.080 first-matched (0.142 in all: real extras 0.06% of notes whose pitches appear once in the staff-bar vs 0.31-0.49% when they recur); white-out of the other staff's notes in the bar gives back gold's count in 21 of 62 tested wrong staff-bars (written twice 10/20, collapsed 7/30, real misses 12/43; placebo 1/62; controls broken 3/28), later bars whited 5/17 and 2/22 (placebo 1/20, 0/30); notes between the staves of a crossing figure or chord 0.044 (real miss 0.71% when the own staff
  is silent at that onset vs 0.27%; confirmed on 3 bars on 2026-12-08); a head shared by two voices drops the other voice's notes 0.034
  (Polish 056 b11-b15); pencil ink on Polish 051/093 0.023 (untested); unattributed 0.033.
- **Training labels** (label_counts.py, 600 labels per source): 17-59% of note events in two-voice staff-bars per source (dev 45%), inner
  voice 7-37% (dev 25%): two voices are not rare in training.
- Follow-up: a Solution Review for the other-staff cause; one child Problem Review for two-voice staff-bars (real 0.155; 37 of 62 tested bars flip with no edit).
- No new gold candidates; Polish 060 b28 / 110 b3 F octaves are confirmed gold ("Gold confirmed by you", 2026-11-23).
- GPU 28 min, peak memory 1.8 GB on the GPU probes (CPU scoring 5.7 GB under an 8 GB cap). Files: notes_table.py, table_{P,V}.jsonl, conditions.py
  (conditions.txt), adjusted.py (adjusted_*.txt), real_kinds.py, real_causes.py, tags.py, repeat_rates.py, label_counts.py, probe_rep.py
  (rep_out/), rep_analyse.py (rep_results.txt), figs/examples.png.

### 2026-12-11 16:20: Problem Review, the unexplained notes the reader misses or adds (diagnosis; no training, CPU only)

Times US Eastern. Work: scratch/2026-12-11_pr_unexplained_notes/. Doc: https://claude.ai/artifact/GBpKQuynXkipbiQ7ppC7Bw. Follows the
parent review (notes missed or added, https://claude.ai/artifact/XSsH8bqz9ZeoEXUraiRo39). Default reader l_system_mix1207_100k on today's gold.
- **Scope.** 104 staff-bars, 0.146 pooled: the parent's unattributed real misses/extras (21 bars; its 0.033), the wrong bars no edit flipped
  (37), and the cases with no barlines (59). By eye: all 21 + a seeded 39 of the other 83 (60), cost for 104 estimated (B/C x 83/39).
- **Taxonomy** (bars seen; est. pooled): shared head, the parent's cause in untagged forms 11, 0.034; one-stem cross-staff chord 8, 0.023
  (0.009 of the 0.033); identical run miscounted 7, 0.013; singletons 6, 0.013; between staves 5, 0.010; second voice cut short 5, 0.009;
  three voices 5, 0.008; small forms (pencil, other staff, two-note tremolo, hidden triplets, bass under a cross beam) 8, 0.010; gold
  candidates 2; scorer pairing / not viewed 2; sample gap 0.025.
- **1210 as a check:** the 1210 full run fixes 28 of the 55 wrong sampled bars, so half these errors sit at the edge. Beam-below cross-staff
  chords (P062 b12, b6; 138300 p009 b4) fixed 3/3 (also reproduced by A0 renders: 71/96 dropped): confirmed. Op. 53 FE p017's chords split
  by a beam between the staves: 0/5 fixed, 4 worse: a form the A1 builder does not draw (consistent; no render yet).
- **Identical runs:** dev-wide, runs of 5-6 miscounted 6.79% [1.23, 13.92] vs 0.44% for single events (7+: 1.45%, n=69); in every training
  source runs of 5-6 are 0.10-0.30% of runs vs 0.60% in dev gold; 1210 still wrong on 6 of 7 (consistent).
- **Second voice cut short: not supported.** Tails of later voices hold 39% of their real misses vs about 50% for random positions.
- **Barlines** for all 105 untestable crops (barlines2.py: ink against local paper over the whole span between staves; double barlines merged;
  count = bars + 1); by eye 2 of about 34 sampled boxes a bar off.
- **GPU queued, not run** (GPU_QUEUE.md, about 20 min): renders of identical runs (264 crops, built and checked), teacher-forced margins of
  the run count, the parent's edits on the 105 crops.
- **Gold candidates:** Op. 38 p006 b4 and b6, staff 2: A#2 on beat 3 has its own down stem (a second voice), and gold writes it only in the
  16ths. Not in "Gold confirmed by you"; gold not edited.
- One child review proposed: Op. 53 FE's between-beam cross-staff chords. Peak memory 0.2 GB per CPU step (8 GB cap).

### 2026-12-11 16:30: Problem Review, why the lower staff misses notes ~2.5x the upper (diagnosis; CPU only, no training)

Times US Eastern. Work: scratch/2026-12-11_pr_lower_staff/. Doc: https://claude.ai/artifact/BDX3MTzwaapxKhVPtjazMA. Reader
l_system_mix1207_100k (ownership crop, greedy, counting), stored dev reads on the gold landed 2026-12-11 (the parent review's rows.pkl).
Predictions in PLAN.md before measuring.

- **Stand-in, not a cause.** Lower staff in treble clef: 0 of 1,296 notes missed (59 pages; 7-8 expected at the bass rate of
  the same pages and voices, 1-2 at the upper rate); upper staff in bass clef 4.1% (9/220). With a bass-clef term the
  lower-staff odds ratio falls from 2.75 to 0.28. Content does not explain it: lower vs upper MH 2.2-4.5 within voices x chord
  x length x density x tuplet, page x voices x figure 1.83, shared head x gap beams x voices 3.0; regression with clef-free
  confounds (leaps, range, figures, register, recurring pitches, other staff's load, shared heads) keeps it at 2.4-2.9. Real
  misses alike (MH 2.3-3.6). (stratify*.txt, expected_treble.txt)
- **Ruled out on CPU:** label order (the treble lower staff is also written second; lower run 0 1.04% vs upper run 1 1.13%;
  no rise with the upper staff's notes before it; teacher-forced first mistakes on staff 2 median odds 4.2 vs 3.8, same kinds,
  first_mistake_by_staff.txt), crop edge (no rise toward the bottom: below-staff 1.02-1.40% vs on-staff 1.49%), training
  rarity (per staff, training ~ dev: lower 89% bass, 35% two-voice, train_staff_counts.txt).
- **The print does it.** The render_vs_scan review's clean renders of the same gold, scored the same way (run_clean_table.sh,
  clean_vs_scan_scorer.txt): upper treble 0.53% scan / 0.55% render; lower bass 1.47% / 0.90% (real 0.51 / 0.21); lower treble
  0.00 / 1.09%: the clef glyph does not protect on renders. Lower excess (bar splits out) 0.125 -> 0.054; real 0.046 -> 0.001.
- **Causes** (lower excess over the upper rate by staff-bar tag, scan / render, tags_scan_clean.txt): shared heads on the bass
  staff 0.044 / 0.006 (2.44% vs upper 0.29%); bass figures beamed into the gap 0.030 / 0.011; two-voice bass writing 0.029 /
  0.030 (stays on renders: a model limit, mostly other-voice/onset accounting; belongs with the parent's two-voice child
  review); plain one-voice bass staff 0.022 / 0.008. Extras ~0.016 not split. None confirmed by an edit yet.
- **GPU queued, not run** (GPU_QUEUE.md, ~10-20 min): G1 on scans (clef swap both ways with placebos, staff swap, bottom/top
  padding; 73 case + 73 control systems, edits checked by eye), G2 the same on the renders.
- Follow-up: one child Problem Review (scan bass engraving vs look: shared heads and gap-beamed figures, 0.096). No gold candidates.
- Peak memory 5.0 GB (clean per-note table V, 8 GB cap); CPU analyses under 1 GB. GPU 0 min.

### 2026-12-11 17:40: how much of the default reader's dev error is scan look? Same gold drawn clean and augmented (diagnosis; no training)

Times US Eastern. Work: scratch/2026-12-11_render_vs_scan/ (PLAN.md written before any render was read; tables.md has every table).
Reader: l_system_mix1207_100k average_100000 with the ownership crop, seq_pages defaults. Gold, print fixes and scorer: the pins of
scratch/2026-12-11_sr_skipped_bars (headline: whole-page alignment, Voicing, ambiguous marks, either ottava). 95% page bootstrap, paired.

**Looks.** scan = the stored dev reads (base.E). clean = each page's pinned gold kern (music21 MusicXML) cut into the scan's systems
(bars per system from the stored reading; 6 pages whose reading's bar total is off had the difference spread), each system drawn by
build_seq_dataset's own drawing (engraving options, ties into neighbours) at the scan's interline and justified to the scan system's
width (median drawn/scan width 1.00; 89% within 10%), stacked into a page with a written layout, and read by seq_pages exactly as the
scans were. aug = the same pages, every crop the reader sees passed through training's augment() (mix1207's recipe). short (Spec 5
only, added after clean was seen) = the same gold in systems of at most 4 bars. All 139 pages drawn (4 systems with a tuplet ratio
outside the vocabulary drawn without ties into neighbours; one music21 tie-only trailing measure dropped). 12 pages checked by eye
against the scan: notes, bars and systems match; renders lack fingering, dynamics, pedal and text.

**Renders are not faithful where gold relies on a cross-staff beam print fix** (Polish 13, Spec 5 31 pages): kern cannot beam across
the staves, the fix is set on the gold only at scoring, so the render draws those notes flagged and the reader is charged for beams,
voices and notes the print does not ask of it (Spec 5 beam cost 0.14 scan -> 0.48 clean). The faithful comparison leaves those pages out.

| Pages | Look | Polish | Spec 5 | pooled |
|---|---|---|---|---|
| all (49 + 90) | scan | 2.78 | 3.27 | 3.03 [2.49, 3.61] |
| | clean | 2.03 | 3.06 | 2.54 [2.03, 3.08]; 84% of scan [71, 99] |
| | aug | 2.08 | 3.20 | 2.64 [2.13, 3.17]; 87% [75, 102] |
| no beam fix (36 + 59) | scan | 1.98 | 2.95 | 2.46 [1.83, 3.21] |
| | clean | 1.42 | 1.78 | 1.60 [1.20, 2.05]; **65% of scan [54, 79]** |
| | aug | 1.53 | 2.00 | 1.76 [1.32, 2.27]; 72% [59, 88] |
| no print fix (24 + 34) | scan | 2.28 | 3.62 | 2.95 |
| | clean | 1.44 | 1.89 | 1.67; 57% [45, 71] |

- **aug - clean:** +0.09 [-0.05, +0.24] all pages, +0.17 [-0.01, +0.34] faithful: training's augmentation costs the reader little.
- **short - clean (Spec 5):** -0.03 [-0.13, +0.07] all, +0.04 [-0.05, +0.14] faithful: cutting the same music into training-length
  systems changes nothing.
- **Page agreement:** scan and clean page scores correlate 0.56 (Polish) and 0.72 (Spec 5): the same pages are hard either way.
- **Training distribution** (synthetic benchmark dev scores, held out and unseen, drawn by the pdmx builder, 200 crops of median 4 bars,
  each read alone as training's dev SER reads): SER 2.17% clean, 2.41% augmented; 92.6% / 91.1% of bars exactly right; OMR-NED per crop
  0.55 [0.23, 1.01] clean, 0.68 augmented (whole-page alignment, Voicing, label as gold).

By error kind (faithful pages, pooled; scan -> clean): note missed/extra 0.38 -> 0.33, voice 0.31 -> 0.23, pitch 0.20 -> 0.14, duration
0.09 -> 0.13, hidden tuplets 0.30 -> 0.22, rests and hidden rests 0.13 -> 0.14 stay; slur 0.27 -> 0.12, chord note 0.16 -> 0.04,
articulation 0.12 -> 0.04, grace notes 0.16 -> 0.04, clef/key/time 0.09 -> 0.03, shown-vs-hidden numbers 0.04 -> 0.00 mostly go.

**Reading.** About a third of the scan's error is the scan's look (plate glyphs, clutter, ink), concentrated in slurs, chord notes,
articulations, graces and signatures. Two thirds stay on clean renders of the same music laid out as printed, and do not move with
training's augmentation or with training-length systems; they are notes, voices, pitches, durations, rests and hidden tuplets. On its
own training distribution the reader is far better (0.55 per crop): what remains is this music (dense multi-voice piano writing,
Mendelssohn, Czerny, Heller, Polish plates) read through the page pipeline, not the scan look. The lever for the larger part is the
model on such music (and training music like it), not more realistic scans; scan realism could buy at most the third.

Caveats: renders draw gold through music21 and Verovio (beaming, stems, voices and spacing are Verovio's, not the plate's); the
faithful subset drops pages hard on scans too (scan 2.46 against 3.03); per-crop OMR-NED on the reference is not a page score, and the reference skips the page pipeline (crop model, two crop heights, retry, counting), so the 0.55 -> 1.60 gap is this music plus that pipeline, not told apart here; capacity against training content is not told apart either.
GPU 56 minutes; peak memory 5.3 GB (scoring), reads 2.0 GB, renders 2.5 GB.

### 2026-12-11 18:40: Problem Review, engraving style: how much of the dev error is the printed page, not the music (diagnosis; CPU only, no training)

Times US Eastern. Work: scratch/2026-12-11_pr_engraving/. Doc: https://claude.ai/artifact/P55F1Si9nWgP4mEzR4oHeS. Built on the render_vs_scan
reads of the same day (scratch/2026-12-11_render_vs_scan; reader l_system_mix1207_100k, ownership crop, pinned gold and scorer). 95 faithful
pages (no cross-staff beam print fix); pooled, paired page bootstrap.

- **Split (headline scorer):** scan 2.46, aug 1.76, clean 1.60. Clean keeps 65% [54, 79] (the music and the page pipeline). Training's
  look (aug - clean) +0.17 [-0.01, +0.34]. Beyond training's look (scan - aug) +0.70 [+0.26, +1.19]: plate engraving, scan look beyond
  augmentation, crop input and marks the renders leave out (fingering, pedal, dynamics, text), not yet separable. Holds with the 4 faithful
  pages whose bars were spread left out (68%, +0.53), without Czerny p038/p046 (68%, +0.50), without handwritten Polish 065 (66%).
- **By kind** (ned_costs units, scan - clean; groups.txt): slurs +0.152 [+0.099, +0.208], chord notes +0.120 [+0.054, +0.202], grace notes
  +0.114 [+0.043, +0.200], articulations +0.080 [+0.033, +0.134], clefs/keys/times/ottavas/expressions +0.076 [+0.048, +0.105]: 0.54 of
  0.89. Tuplet number shown vs hidden +0.036 [+0.021, +0.055]. Voices +0.075, pitch +0.057, beams +0.050, notes/bars +0.081 (one page):
  CIs span 0. Hidden tuplets +0.087 but scan = aug (training's look). Durations -0.035 (renders worse).
- **Concentrated by edition** (editions.txt): Czerny Op. 821 (8 pages) 7.25 -> 3.81, Grieg Op. 43 Schirmer (2) 4.92 -> 0.37, Op. 53 FE
  colour (3) 3.99 -> 1.15, Op. 38 (3) 7.93 -> 5.58 hold about 0.45 of 0.86; Polish 1.98 -> 1.42. Four editions read better on scans.
- **Causes, status:** chord heads under the down stem (Grieg p008: 98 units scan, 8 render, clean bitonal scan; fingering/Ped. around;
  consistent, no edit); plate grace style (Polish 042: the same grace pair left out in 4 bars, 48 of 68 units; consistent); bars split over a
  system break (Czerny p038, ~0.14, render unfaithful there); articulations (fingering stacked on marks, long accents: confirmed earlier by
  edits); fingering read as tuplet numbers (confirmed on Czerny p067) and as accidentals (confirmed by the fingering pilot); extra slurs on
  Polish scans (which ink: open); signs/text read as ottavas, times, expressions (not looked at).
- **Crop:** renders are read with the same crop model; what differs is its input (segmenter staff positions and neighbours' ink on scans).
  The lower-staff review's G1/G2 (finished 17:57): 2 il of paper above or below the crop cut the lower staff's misses on scan case systems by
  1.2-1.5 points, not on controls or renders; cases were picked for scan misses. Crop share unmeasured.
- **Next tests (not run):** white-outs of fingering/Ped./text on the leading bars; renders with the left-out marks; renders with plate choices
  one at a time (shared heads, gap beams, grace style, split bars); crop swap; binarised scans. One child review proposed (the 0.70 bundle).
- No gold candidates raised. CPU only, peak memory under 0.1 GB (8 GB cap). Files: kinds.py, groups.py, pages.py, editions.py,
  sensitivity.py (+ .txt outputs), fig_sibley.py, fig_p042.py, look/.

### 2026-12-11 18:45: Problem Review, why the other staff misleads the reader (diagnosis; no training)

Times US Eastern. Work: scratch/2026-12-11_pr_other_staff/ (PLAN.md has the predictions written before the runs). Doc:
https://claude.ai/artifact/KFqykdojt9GinuvwTzDzNQ. Reader l_system_mix1207_100k, greedy, on the parent review's crops (scratch/2026-12-11_pr_notes_missed/
{rep,other}_out: 71 charged staff-bars, 29 controls), dev gold landed 2026-12-11 01:16.

- **Re-read:** 61 staff-bars still wrong; the other-staff white-out gives back gold's count in 26 (0.034 pooled real cost), breaks 1 of 29 controls.
- **The reader does not look at the wrong staff.** At the error step (H = base words up to the target part's first note + the white reading's
  words after; first word the base picture prefers otherwise) cross-attention in decoder layers 1-3 is on its own staff 0.18 (bar's other steps
  0.08) and on the other staff 0.04 (0.06). Hiding the other staff's rows from the decoder wins the right word in 2 of 26; an encoder mask against
  the other staff's rows in 0 of 26 (margin moved 15% and 0% of the white-out's move).
- **Causes** (26 white-fixed bars, 0.034): (1) other-staff ink in the picture, 10 bars 0.0165: the white picture with the base words before the
  step gives the right word in all 10, the far-bar placebo in 0; moving the other staff's notes 3.5 interlines away gives it in 6 of 10 (88% of the
  margin move), another bar's music pasted 91%, one interline 53%, sideways 1.5 interlines 40%. Whiting the other staff changes CNN features of the
  between-staves rows 25% and of this staff's rows 3% (memory 33%, 7.5%; far placebo 0% / 3%). (2) fragile readings, 6 bars 0.0077: the
  far-bar placebo fixes them too (0 of the other 20); not the other staff. (3) other staff as written, 5 bars 0.0058 (+1 both, 0.0015): base
  picture with the white reading's words before the step gives the right word; greedy, target staff written second: base picture + white prefix
  gold's count 4 of 16, white picture + base prefix 9 of 16. Unattributed 4 bars 0.0024 (2 need both routes, 2 voice-number steps).
- **Refuted:** attention leak to the other staff; encoder mixing; same pitch / rhythm as trigger (dev, page fixed effects: same pitch class at the
  onset adj. odds 1.62 [0.92, 2.72], same staff position 0.82 [0.50, 1.38], any note at the onset 1.12 [0.78, 1.82]; shared onsets 0.60 [0.22, 1.12],
  real 0.49 [0.20, 0.93]). Per-column place: weak (sideways 40%; the quarter the step looks at fixes in 6 of 9, chance 4.5).
- **Synthetic renders** (synth.py): 3,200 bars of repeated-note eighths against rests, same rhythm, quarters, 16ths, octave doubling (clean and
  augmented): 3 wrong; 2,880 bars with the target in the gap and the other staff's notes near, far or absent: 1 wrong. Not reproduced: the
  trigger needs real density and voices (other staff 2+ voices in 17 of 26 fixed bars, 8 of 29 controls).
- Follow-up: no child review; a Solution Review on the picture route (training pages with both staves' ink close in multi-voice bars, or features
  one staff's ink cannot change); the written route belongs with the lower-staff review. No gold candidates.
- GPU about 7 min, peak memory 2.0 GB. Files: probe_other.py (out/, tables.txt), probe_fork.py (fork_notes/, fork_notes_tables.txt; fork/ is the
  first splice at the part's backup word, superseded), routes.py (routes_notes.txt), route_costs.py (route_costs.txt), dev_conditions.py,
  dev_adjusted.py (dev_adjusted_{all,real}.txt), order_count.py, voices_of_cases.py, place_of_targets.py, synth.py (synth*_table.txt),
  look.py (look/), figure.py (figs/examples.png).

### 2026-12-11 21:00: full run with a rotary decoder (l_system_rotary_100k) on dev

Times US Eastern. l_system_mix1210_100k's recipe, data, seed and 100k steps (commit aba3443 plus the opt-in `--rotary-decoder`:
seq.model.RotaryDecoderLayer, the decoder's self-attention rotated by token place, no position embedding; packaged as git tree
scratch/2026-12-11_rotary_decoder/pod_tree, not a commit), rented RTX 5090. Rehearsed locally first (5k steps, stop and resume,
4 dev pages read; tests on torch 2.8 and 2.11). Stopped at step ~11,200 when the Vast credit ran out (12:45), resumed from step 10,000
on the same machine at 13:50 (so its data order differs from the control's after step 10,000); finished 19:49.
- OLiMPiC scanned dev SER (averaged weights): rotary below the control at every check, 0.740 vs 0.906 at 10k, 0.078 vs 0.080 at 50k,
  0.0624 vs 0.0692 at 100k.
- Dev OMR-NED (gold of 2026-12-11 01:16, headline scorer; scratch/2026-12-11_rotary_decoder/dev, dev_compare.txt):
  against the control l_system_mix1210_100k: Polish 2.689 -> 2.787 +0.099 [-0.158, +0.349], Spec 5 3.184 -> 2.952 -0.232
  [-0.602, +0.111], pooled -0.067 [-0.304, +0.144]. Heller Op. 45 p047 (the control's 2/2-for-3/4 misread) alone is -11.88 on Spec 5;
  without it, against the control: Spec 5 -0.101, pooled -0.001.
  Against the default l_system_mix1207_100k: Polish +0.004 [-0.246, +0.255], Spec 5 -0.318 [-0.667, +0.008], pooled -0.157
  [-0.367, +0.044] (-0.159 without p047).
- Not adopted (no interval excludes 0). One seed each; seed noise about 0.15 pooled. Long-system measures queued
  (scratch/2026-12-11_rotary_decoder/long_bars).
- **Long systems (21:10; scratch/2026-12-11_rotary_decoder/long_bars, table.py):** the rotary run loses MORE bars than its control.
  Measures read with rotary_fast.py, a cached reader that rotates by place (checked: equals generate on 12 of 12 crops). Renders of
  10-12 bars that lose a bar: control 126 of 288, rotary 236; 8-9 bars 13 vs 33 of 192; 5-7 bars 0 vs 2 of 288. Joined dev scans of 10-14
  bars, counted against drawn barlines: 66 vs 94 of 102. Short systems (scans of 6 bars or fewer) 0 vs 0 of 125. Listed pages: Spec 5
  p195 better (11 vs 1 of 12 lose a bar), Op. 30 p007 adds a bar in 11 of 12 readings (control 0). Why is not tested.

### 2026-12-11 21:20: bookmark pilot results (scratch/2026-12-11_bookmark/; built and trained 12:50-18:45 ET)

The decoder told where in the image it was just reading (a place head after decoder layer 2; its spread, as waves, biases layers
0-2's cross-attention; zero-initialised; training with the model's own bookmarks). Three 3,000-step fine-tunes from the default reader
against the matched control `short` (scratch/2026-12-11_sr_skipped_bars): mark (bookmark + place teaching + word numbers jumped at
barlines), teachonly (place teaching alone), offset (bookmark, numbers moved by one amount per crop). judge.py; dev with the pinned scorer.
| | short | mark | teachonly | offset |
|---|---|---|---|---|
| A renders 10-12 bars losing a bar (pass at 86) | 172/288 | 118 | 164 | 153 |
| B joined scans 10-14 bars, drawn barlines (pass at 37) | 74/102 | 68 | 78 | 75 |
| C renders, numbers one bar high, skip (pass at 23) | 46/54 | 3 | 15 | 0 |
| D Polish 060, numbers +30 (pass at 6) | 12/12 | 12 | 12 | 0 |
| F short systems wrong | 0; 0 | 0; 0 | 0; 1 | 0; 0 |
| dev pooled against short | | -0.022 [-0.144, +0.103] | +0.055 [-0.070, +0.189] | -0.056 [-0.166, +0.045] |
- The bookmark input breaks the word-number route (C, D) but helps long systems only partly (A) and scans hardly (B). No arm passes
  A or B. Dev: none excludes 0. Not adopted.

### 2026-12-11 23:40: finer image bands (row stride 16) as a fine-tune (scratch/2026-12-11_finer_bands/)

The default reader fine-tuned 3,000 steps with --row-stride 16 (32 feature rows instead of 16; weights kept, row embedding stretched),
against the matched control `short`. Step 0: OLiMPiC dev SER 0.0174 -> 0.0571. At step 3,000: OLiMPiC dev SER 0.0189 (control 0.0174)
and training loss 0.906 (control 0.942 over steps 2,100-3,000): adapted by the plan's own test. Reading 1.75x and training 1.85x slower.
- Dev (pinned gold): against short Polish +0.573 [+0.335, +0.831], Spec 5 +0.586 [+0.314, +0.899], pooled +0.579 [+0.399, +0.784];
  against the default pooled +0.527 [+0.349, +0.723]. Clearly worse on real pages although the OLiMPiC monitor barely moved.
- Other-staff bars: 17 of 61 right (short 18), 2 of 29 controls broken (short 0). Lower-staff case systems missed 7.99% (short 6.96%).
- Rejected as a fine-tune. Whether a full run at row stride 16 behaves differently is not known; nothing here argues for trying it.

### 2026-12-12 01:50: model size, S (16.2M) against M (l_system_mix1210_100k, 26.1M) (scratch/2026-12-11_scaling/)

l_system_size_s_100k: the 1210 recipe, seed and 100k steps with --dim 288 --heads 6 (image CNN 5.8M, encoder 2.0M, decoder 8.0M),
rented RTX 5090, 18:03-23:25 ET. OLiMPiC scanned dev SER at 100k 0.0702 (M 0.0692). Dev on the gold of 2026-12-11 01:16, against M:
Polish 2.689 -> 3.000 +0.311 [+0.035, +0.617], Spec 5 3.184 -> 3.321 +0.137 [-0.285, +0.542], pooled +0.224 [-0.034, +0.481].
L (58.0M, lr 2.5e-4) still training.

### 2026-12-12 02:00: sampling branch pilot (scratch/2026-12-11_sampling_branch/; PLAN.md, sampling.py)

The bookmark arm `mark` plus a zero-initialised branch in decoder layers 1-2 reading 4 points per head from the CNN's stride-8 stage
around the bookmark's column (offsets and rows from the decoder state, a "nowhere" choice). 3,000 steps, the mark arm's recipe and
data; control `short`. The branch is used (34 of 90 readings changed against its untrained self; branch/attention size 0.06-0.12).
- Dev (pinned gold): against short pooled -0.010 [-0.149, +0.131]; against mark +0.012 [-0.069, +0.087]; against the default -0.062
  [-0.202, +0.080]. Long systems: renders of 10-12 bars losing a bar 131 of 288 (mark 118, short 172); joined scans 79 of 102 (mark 68).
- Dense bars (the other-staff review's 61 wrong staff-bars): wrong 33 (short 46, mark 32); against short 17 put right, 4 made wrong;
  controls 0 broken. The lower-staff review's 73 case systems: lower staff missed 5.34% (short 6.96%, mark 5.77%), -1.53 points
  [-2.93, -0.20] against short. So the BOOKMARK (mark) already fixes most of the dense bars (18 right, 4 wrong against short); the
  sampling branch adds nothing measurable over it. Not adopted.

### 2026-12-12 03:05: the bookmark trained on long systems (mark_long) passes A and B; dev unchanged

Times US Eastern. Work: scratch/2026-12-11_bookmark_long/ (PLAN.md written before training; judge.py, diagnose_long.py, pics.py). Approved by the user
2026-12-11 ~21:30. One arm, `mark_long`: the bookmark recipe of scratch/2026-12-11_bookmark (offset numbering, chosen before training: on a long
system the number drifts with no jump to see, and offset passed D) on long_fit (7-12-bar renders) instead of short_fit. Same trainer, init
l_system_mix1207_100k, seed 0, 3,000 steps, lr 3e-5, bookmark weights x10. It differs from `long` (scratch/2026-12-11_sr_skipped_bars) only by the
bookmark: the loaders' first 20 batches are the same. Note x: long_fit redrawn with --note-x, all 2,862 crops and labels the same to the byte; 2,604 get
x, 258 do not (all 258 have a tie or slur running over the system's edge, so they are drawn with neighbouring bars); 20 crops checked by eye (look/).

| Measure | default | short | long | offset (short-trained) | **mark_long** | Pass mark |
|---|---|---|---|---|---|---|
| A. renders of 10-12 bars that lose a bar, of 288 | 150 | 172 | 26 | 153 | **3** | 86 |
| B. joined dev scans of 10-14 bars, against drawn barlines, of 102 | 71 | 74 | 49 | 75 | **33** | 37 |
|   (labels that can be written, of 77) | 49 | 53 | 32 | 53 | 14 | |
|   reads more bars than drawn | 4 | 2 | 8 | 0 | 8 | |
| Renders of 13-14 bars that lose a bar, of 192 | 189 | 190 | 127 | 192 | **23** | |
| C. renders, numbers a bar high: skip to bar 5, of 54 | 48 | 46 | 35 | 0 | 0 | 23 |
| D. Polish 060, numbers +30: lose a bar, of 12 | 12 | 12 | 12 | 0 | 0 | 6 |
| E. listed pages, wrong counts, of 96 | 26 | 31 | 23 | 30 | 24 | |
| F. renders 5-7 bars; joins <= 6 bars, wrong | 0; 0 | 0; 0 | 0; 0 | 0; 0 | 0; 0 | 2% |
| Renders read word for word, 5-14 bars, of 960 | 554 | 560 | 703 | 569 | 813 | |

- **Passes A, B, C, D and F**, the first arm to pass B. Endless readings 0 (long: 2 joins).
- **Where the bookmark sits** (diagnose_long.py, 10-14-bar renders, own bookmarks with the right text, share on the notehead or one column off):
  bars 1-6 99.3-99.7%, bars 7-9 98-98.4%, bars 10-12 96-97%, bar 13 93%. The short-trained offset arm: bars 7-9 58-76%, bars 10-13 47-63%.
  Without a bookmark, mark_long's place falls to 86-89% in bars 7-10 and 75% in bar 13: it is used. Words right with the right text: 99.7% (98.8%
  without it). Moved by a bar after bar 3 of 6, it changes no reading (as before: where numbers and picture agree, it is not needed).
- **When it slips:** own readings of 10-12 bars: 260 of 288 word for word (offset 105); of the 28 that go wrong, the bookmark was wrong the word
  before the first wrong word in 2 (offset: 81 of 183). 13-14 bars: 92 of 192 word for word; 24 of 100 wrong ones slipped first, most in bar 13.
  The rest go wrong with the bookmark on the right note: their first errors are inside a bar (pitch, a staccato, a rest's length), not a lost place.
- **Pictures** (pics/mark_long, pics/offset, same 10 crops; the bookmark's column word by word under the crop): the path walks bar by bar to the end of
  13-bar scans. Lost bars left are mostly merged, not skipped: P_021_1+0|xlong writes drawn bars 12 and 13 as one bar with the bookmark on the
  right notes; dose_chordq_b13_s10_degraded (barlines faded out) writes 13 bars as 8, path on the drawn notes throughout. A true skip: Heller Op. 47
  p020_4+3|long, the bookmark slides over a bar of rests. On Heller Op. 45 p019_0+3|xlong the offset arm's path stalls and scatters from bar 7 (9 bars
  written of 10); mark_long's walks every bar (10).
- **Worse:** E's p051b21 (9 of 12 readings lose a bar; long 3); reads a bar too many on 8 of 102 joins (as long). OLiMPiC dev SER 0.0162 (long 0.0155).
- **Dev** (pinned gold and scorer, page bootstrap): against long Polish -0.036 [-0.300, +0.236], Spec 5 -0.055 [-0.251, +0.140], pooled -0.046
  [-0.211, +0.114]; against short pooled +0.038 [-0.123, +0.216]; against the default pooled -0.014 [-0.160, +0.143]; against offset pooled +0.095
  [-0.027, +0.235]. None excludes 0; seed noise about 0.15. Long systems are rare on dev pages (A and B are what this changes).
- One seed. GPU 76 minutes (training 20, measures 19, diagnostics 15, dev reads 20, pictures 2). Peak memory 7.6 GB (training, 13 GB cap).

### 2026-12-12 04:55: why the finer-bands fine-tune failed on dev (diagnosis; no training)

Times US Eastern. Work: scratch/2026-12-11_finer_bands_why/. PLAN.md has the predictions, which were written before any measure,
and every table. Arms: finer = scratch/2026-12-11_finer_bands/runs/finer/average_003000.pt, short = its matched control. Dev
scores: sr_skipped_bars' pinned gold and scorer. Intervals: 95% paired page bootstrap (OLiMPiC: bootstrap over pieces).

**Main cause (confirmed): the averaged weights still hold the knocked-off start.** train_seq.py scores an EMA of the weights
(EMA_DECAY 0.9995, about 2,000 steps) that starts as a copy of the --init weights. After 3,000 steps, 22% of the average is still
step 0. For short, step 0 is the default reader, so its raw step-3000 weights read dev the same as its average (+0.005
[-0.089, +0.101] on 40 pages). For finer, step 0 is the stretched start (OLiMPiC SER 3.3x). Its raw step-3000 weights (last.pt
"model") read all 139 dev pages 0.350 [0.195, 0.521] better than the average that was reported:

| finer arm, all 139 dev pages | Polish | Spec 5 | pooled vs short |
|---|---|---|---|
| averaged (as reported) | +0.573 | +0.586 | +0.579 [+0.405, +0.769] |
| raw step-3000 weights | +0.103 | +0.356 | **+0.230 [+0.060, +0.397]** (vs default +0.177 [+0.013, +0.350]) |

The swap is in the weights, not the BatchNorm buffers. With raw weights and averaged buffers, OLiMPiC 300 SER is 0.0563; with
averaged weights and raw buffers, it is 0.0582. The average's extra pitch, bar and hidden-tuplet errors all come from the start.
The raw arm's pitch-name edits are 489 (short 482). The averaged arm's extra one-step-low pitches, on notes in and below the
lower half of the treble staff and below the bass staff, are back at short's counts.

**What remains (+0.23, real) is voices and notes.** Raw - short by kind (pooled points): voice +0.084, notes missed/extra +0.066,
grace notes +0.030, bar missed/extra +0.020, pitch -0.004, hidden tuplets -0.008.

| Hypothesis | Test | Result | Status |
|---|---|---|---|
| Averaged weights hold the start (new) | raw step-3000 weights, all dev | -0.35 of the 0.58; pitch, bar and tuplet growth gone | confirmed |
| Loading or implementation fault | checkpoint args and shapes; strict load; stored reads re-read | row_stride 16, 32-row embedding; 18/18 pages identical | ruled out |
| A pipeline stage multiplies it | counting off / no reader's choice; single crop height | gap +0.567 / +0.568 vs +0.579; Spec 5 gap the same at either height (+2.31, +2.28, choice +2.28) | ruled out |
| A kind of dev system | gap by staff gap, bars/system, density, interline | finer-short disagreement 1.7-2.2x long-short's in every bin | ruled out |
| Scan look | same 18 pages drawn clean | 12 random: avg +0.55 scan vs +0.46 clean; raw +0.24 vs -0.06; 6 worst +4.8 vs +0.8 | consistent: the remainder is mostly on scans (small sample) |
| Error kind | per-edit costs by kind | averaged: spread over all kinds; raw: voices and notes | see above |
| Too little adaptation | raw vs averaged; OLiMPiC 300 | raw still +0.23 on dev and +0.0024 [0.0000, 0.0051] SER | consistent |

**By eye (9 of the worst pages: scan, short's and finer's readings).**
- Cross-staff 16th figures (Mendelssohn Op.38/5, Op.85/2): finer splits each figure into a separate treble-staff voice padded
  with hidden rests, then counting turns it into triplets.
- Runs of identical bars (Polish 017, BSG 016, Polish 051): finer drops one of them.
- Other pages: a different voice split (Czerny 039); a clef change on the lower staff lost (Polish 108); 32nd-note figures read
  as triplet 16ths (Czerny 046).
- These are the same kinds the cost table shows. Bar drops and pitch errors mostly go away with the raw weights; voice splits
  are what remain.

**The monitor.** train_seq's 60 OLiMPiC samples cover 7 pieces and are easy: short has SER 0.0171 on them but 0.0528 on the
first 300 (23 pieces). The monitor ranked the arms right: finer was 10.5% worse in relative terms on the 60 and 11% worse on
the 300 (+0.0056 [+0.0032, +0.0086]). The plan judged it with an absolute margin (within 0.005), which on an easy set hides a 10%
relative loss. Judge by relative SER on at least 300 samples. For an arm whose step 0 differs from the init, also judge the raw
weights, or an EMA restarted after the knock-off.

**Target measures with raw weights.**
- Other-staff wrong bars right: 25/61 (short 18; raw alone right 12, short alone right 5, sign p 0.14), with 0/29 controls broken.
- Lower-staff missed on case systems: 7.00% (short 6.40%).
- Neither passes the pilot's bar.

**A full run at row stride 16.** The fine-tune's verdict was too harsh: two thirds of the loss was the averaging. A full run
from scratch would not carry this (0.9995^100k is about 0). Still, nothing argues for one yet. The raw arm is still worse on
dev (+0.23, interval above 0), it reads and trains about 1.8x slower, and only the other-staff measure moved the right way
(+7 bars, not significant). The cheaper next test is the same fine-tune with the EMA started after the knock-off has healed (or
the raw weights scored), run longer (6-10k steps, against a control of the same length). It is worth a full run only if voices
and notes close and the other-staff gain holds.

Also affected: any short fine-tune whose step 0 is not the default reader (new parameters, changed strides or embeddings)
reports an average still partly at that start.

GPU 83 min; host memory peak 2.5 GB (GPU steps), 5.0 GB (scoring).
- **L (58.0M; --dim 576 --heads 12 --encoder-layers 3, lr 2.5e-4), 2026-12-12 04:45:** OLiMPiC SER at 100k 0.0724 (M 0.0692, S 0.0702).
  Dev against M: Polish +0.134 [-0.166, +0.469], Spec 5 +0.414 [-0.087, +0.948], pooled +0.274 [-0.033, +0.593]; against S pooled +0.050
  [-0.209, +0.310]. So S 16M +0.22, M 26M 0, L 58M +0.27: no gain from size past M at this recipe, data and 100k steps (one seed each;
  L's learning rate and step count untuned). All rented instances destroyed; Vast credit 30.15.

### 2026-12-12 08:15: Problem Review, the unexplained notes: results of the three queued GPU tests (diagnosis; no training)

Times US Eastern. Work: scratch/2026-12-11_pr_unexplained_notes/. Doc: https://claude.ai/artifact/GBpKQuynXkipbiQ7ppC7Bw (section 5 added).
Tests ran 2026-12-11 16:21-17:36 (10 GPU min, peak 2.0 GB); analysed on CPU 2026-12-12. Reader l_system_mix1207_100k, greedy.

- **Identical runs on renders** (synth_runs.txt): 1 of 792 run bars miscounted (runs of N = 1..16 identical 16ths/8ths, clean and
  degraded); 1210 none; no rise with N. Correction: the run alone does not cause the miscount.
- **Margins** (analyse_margins.py, margins.txt; teacher-forced, the run one longer/shorter): wrong counts in runs of 2+ median 6.1 nats
  [1.9, 8.7] (26 bars), right counts in runs 13.0 [7.3, 15.9] (18 bars), difference -6.9 [-12.8, -1.0]; 6 of 26 wrong-run bars within
  2 nats, 2 are search errors (the gold-ward variant scores higher: Op. 30 p005 b6, Op. 102 p005 b8). Renders: margin falls from 24-34 nats
  at N = 1 to a floor of ~7.6 from N = 4-5. Collapsed-across-voices errors are not edge cases of this kind (median 19.1 nats; 47 single
  events read twice have no such variant).
- **The parent's edits on its untestable cases** (retest_flips.py, retest_flips.txt; re-read base = the parent's on 126/126): other staff
  whited fixes written-twice 9/25, collapsed 6/20, real misses 10/31; later bars cut 3/20, 5/14, 6/21; placebo 1/76. Unique wrong bars:
  other staff 19 of 56 (0.031 pooled), later bars only 6 (0.008), placebo 1 (P110 b3), nothing 30 (0.045). Parent + retest: 40 of 118
  (34%, parent 21/62), 0.058 pooled; placebo 2/118. Controls: other-staff white-out breaks 7 of 20, 6 by emptying a lower-staff bar when the
  upper staff's bar is blank (the parent's run did the same on 15 of 74 lower-staff reads).
- **Barlines by eye** (look_retest_flips.py, look/rt_*.png): all 30 flipped/flagged bars' boxes on the right bar except Czerny p049 b10
  (a bar off: untested).
- **By group** (C bars seen): identical runs 4 of 5 flip (Lemoine p039 b8, Op. 67 p006 b37 other staff; Op. 30 p005 b23, Czerny p038 b2
  later bars); beam-below cross-staff chords 2/3; between staves 2/4; singletons 2/3; second voice 2/4 (later bars); shared head 1/6;
  three voices 1/2; small forms 1/3; gold candidates 0/2. Of the 0.013 with no tested cause, 0.006 now flips under an edit.
- Correction: identical runs miscount on dev when context tips them (a parallel run on the other staff, the later bars); no Solution Review
  on run counting. CPU analyses peak under 0.2 GB (8 GB cap). No gold edits, no new gold candidates.

### 2026-12-12 08:15: Problem Review, lower-staff notes missed: G1/G2 results (diagnosis; no training)

Times US Eastern. Work: scratch/2026-12-11_pr_lower_staff/. Doc: https://claude.ai/artifact/BDX3MTzwaapxKhVPtjazMA (results section added).
G1 (scans) and G2 (renders of the same systems) ran 2026-12-11 16:55-17:57 (35 GPU min, peak 1.8 GB); read against PLAN.md 2026-12-12.
73 case systems (picked for scan lower-staff misses) + 73 controls; change in missed % from base, page bootstrap (g*/tables.txt).

- **Clef glyph refuted.** Lower staff given the treble clef: scan cases lower 7.24% -> 13.6% (+6.34 [+2.38, +11.80]), controls +3.13;
  renders +1.50 [-0.32, +4.13]; placebo +0.08. Upper staff given the bass clef: +10.56 upper on scan cases, +3.04 on renders. A clef that
  disagrees with the music hurts both ways; the bass clef does not cause the excess.
- **Place / label order refuted again.** Staves swapped: the lower staff's music on top +0.87 [-1.66, +3.75] (renders +1.47); the swap
  upsets both staves on controls (+4.0, +6.9).
- **Crop bottom edge refuted.** 2 il paper below: lower -1.45 [-2.44, -0.52]; above: -1.17 [-1.83, -0.60] (upper -0.73); controls and
  renders ~0.
- **Regression to the mean** (churn.py, g*/churn.txt): on scan cases' lower staff, paper below recovers 36% of misses and newly misses
  1.22% of found notes (controls 18%, 0.28%); on renders of the same cases recoveries and new misses cancel; clef placebos recover 2-4%.
  The padding drop is what a perturbation of a set picked for misses gives, not evidence of a crop cause.
- **Scan vs render, same systems:** cases lower 7.24 / 2.35%, upper 3.14 / 1.57%; controls lower 2.06 / 0.89%, upper 1.67 / 1.18%.
- **Correction** (with the engraving review's): the scan-render contrast changes the crop's input as well as the print (both via
  crop_model_own); "the print does it" -> "the scan page does it: print or crop input". G3 (generous crop from known staff positions vs the
  learned crop, with a same-size placebo shift) is not built and now splits them. Causes 1, 2, 4 stay "consistent"; cause 3 unchanged.
- CPU analyses under 0.1 GB. No gold candidates.

### 2026-12-12 09:06: Problem Review, skipping a bar of rests: none on dev; a pair of whole-rest bars late in a long render is a look-alike run

Times US Eastern. Doc: https://claude.ai/artifact/Hob6m7kM8f8TZjb75K9yE9 (child of the look-alike bars review FEJVWaDW9HebGZZoEmWZEa).
Work: scratch/2026-12-12_pr_rest_bars/. Reader l_system_mix1207_100k, dev readings scratch/2026-12-11_gold_landing/out/base_new.E.
- **Dev:** costs.py re-scores the 139 pages as score_dev.sh does (page scores match P.json) and places edits by staff-bar. 104 gold staff-bars
  hold only rests (90 whole-bar, 14 written out): 0 lost, all written as rests, 23 units charged there (mostly clefs and barlines).
  Notes staff-bars: 10 of 6,979 lost (113 units). 2 bars rest on both staves (both read); 151 have one staff resting (no resting staff dropped).
  Scorer: 56 measure rests written with another length re-lengthened free (P 11 / 7 pages, V 45 / 14 pages). No gold candidates.
- **Long joins** (10-14 drawn bars, labels <= 1,023 words, 77): no bar rests on both staves; one-staff-resting bars lost default 3/13, short 3/13,
  long 0/13, mark_long 0/13 (notes 60, 62, 38, 18 of 824; at bars 7-9 default 3/6 vs 44/225).
- **Heller Op. 47 p020 4+3 (the picture that started this):** mark_long loses drawn bar 7, a tied look-alike of bar 5 (parent 3.3); the rest
  bar (drawn 9) is written, and the bookmark stands on it for 18 of 22 words.
- **Renders** (synth_rest.py, paired controls, 32 per cell): a single rest bar (whole-bar or written out, both staves or one) is never lost more than
  notes (0-1 of 32; upper staff resting, late in 10 bars: 4). Two whole-rest bars at bars 8-9 of 10: 19 of 32 lose one (control 1 of 32); at bar 3 of
  10 or in 6 bars: 0. The `long` arm: 0 of 32.
- **Position numbers (tf.py, 11 failing chordq readings, right text):** after the first rest bar, 8 of 11 jump to bar 10; 12 words lower, 11 of 11
  write the second rest bar; +40, 11 of 11 jump. Notes control: 10 of 11 right as written, jumps only at +40. Parent mechanism, confirmed.
- **Labels (train lists, weighted):** 1.0% of 1.35M bars rest on both staves, 3.6% one staff; 0.9% of samples hold a run of >= 2 rest bars; 88
  weighted samples of >= 7 bars hold one. No multi-bar rest token exists.
- **Found:** 67 of 604 join labels in 2026-12-11_long_bars_cause/out/joins_lines/jobs.jsonl still split `rest: measure` (18 of the 102 B joins), adding a
  false bar for judge.py's bar-by-bar faults and pics.py's label line. Measure B (drawn barlines) is not affected. Not fixed.
- Child reviews 0. GPU 13 minutes (one step ran 11.5 minutes, over the 10-minute mark). Peak memory 4.8 GB (Spec 5 cost dump, 8 GB cap).

### 2026-12-12 09:45: why the other staff misleads the reader, one level deeper (diagnosis; no training)

Times US Eastern. Work: scratch/2026-12-11_pr_other_staff/ (PLAN2.md has the predictions, written before the runs; outputs in deeper/).
Doc: https://claude.ai/artifact/KFqykdojt9GinuvwTzDzNQ (section 5, a correction under the title, causes-table status). Approved by the
user 2026-12-12 ~06:20. Cases: the first review's 26 white-fixed, 35 other wrong and 29 control staff-bars. Metric: gold's count of
the target pitches on the target staff in the bar.

**Root cause.** The reader has not learned bars where the two hands' parts are woven together: several voices in both staves, often
with one hand's notes drawn in or beamed into the other staff. Such bars are rare in training. With both staves in 2+ voices and a
crowded gap, they are 0.9% of training staff-bars against 6.9% on dev. On them the reading is close to a tie, and small changes tip it
either way. The other staff's ink is not a cause of its own.
Confirmed: the instability (by content-free edit) and the cross-staff figure (reproduced on renders). Consistent only: that training
rarity causes it. Still unknown: the trigger in dense bars that have no cross-staff figure.

- **Content-free edits (new, decisive).** Moving the whole crop 0.5 / 1 / 1.5 interlines down, with nothing changed, puts right 11 / 8 / 9
  of the 26 white-fixed bars and breaks 0-2 of 29 controls. The first review's octave move (15), transplant (12), sideways move (11) and
  decoder mask (12) do no better. 23 of 26 white-fixed bars (24 of 35 other wrong) flip under at least one of 8 such edits. The white-out's
  26 of 26 is how the bars were picked. The "picture route" (3.1) is not a cause; "fragile" (3.2) merges into it; the written route
  (3.3, prefix swap) is now consistent only.
- **1. Print vs music** (clean renders of the same gold, render_vs_scan). Wrong on clean: white-fixed 8 of 26 (aug 8), other wrong 14 of
  35, controls 1 of 29; faithful subset 3/10, 4/14, 0/21. Dev-wide, scan-wrong bars matched for set and size stay wrong on clean in
  51% [32, 72], so a third persisting is no more than chance after selection. Dev bars with both staves in 2+ voices are wrong more often
  on clean as well: 10-23%, against 5% for single-voice bars.
- **2. Crowding geometry** (refuted). Median staff gap: dev scans 7.1 interlines, clean renders 7.0, training 6.5. Gap ink: 0.10, 0.07,
  0.05.
  - Widening the gap 1-3 interlines on the scans fixes 7-12 of 26, no more than a shift.
  - Renders squeezed to the scan's staff distance fail in 1 of 7 bars that read right; squeezed 1-2 interlines, in 1 of 20.
  - synth2.py (training's renderer; other staff rests / far / near / two voices near / cross-staff; squeeze 0-2 interlines): at a
    1-interline squeeze, near1 2.7-3.3% and near2 1.0-1.2% wrong against 2.3-2.5% for rests. Only 2 interlines, where heads overlap,
    fails (17-21%).
- **3. Training rarity** (5,600 crops sampled from every set of scripts/train_seq.sh, weighted by mix share, against dev gold):
  - Both staves 2+ voices: training 8.4%, dev 13.7%, white-fixed 48%, other wrong 59%, controls 10%.
  - The same with a crowded gap (10th-percentile white run under 2.5 interlines): 0.9%, 6.9%, 32%, 50%, 0%. Dev clean renders: 4.0%.
  - Cross-staff beam bars: training 1.45% (mostly the cross_staff_rests and shared_beams sets), dev 5.5% (195 print-fix bars).
    Case bars: 8 of 26 white-fixed, 11 of 35 other wrong, 0 of 29 controls.
  - Dev bars with a cross-staff beam are wrong 31% on scans against 12.6% for other bars.
  - Synthetic hands alternating across the staves in a cross-staff beam: 50% of bars wrong (in-staff figure) and 98% (gap figure);
    rests 0%, two voices near 0.2%. The synthetic notes fall on the same beats as the target's, so this overstates the dev rate.
- **4. Resolution / place finding** (paired; sign test):
  - finer raw vs short: white-fixed +6/-1 (p 0.12), other wrong +7/-2.
  - mark vs short: +6/-1, +12/-3.
  - mark_long vs long: +4/-3, +7/-0. Raw weights: +10/-1 (p 0.01), +6/-0.
  - Plain fine-tunes vs the default: short +10/-0, long +8/-0. No arm breaks a control.
  - Verdict: any retrained weights put a third of these bars right. Finer rows add nothing specific. The bookmark helps only in raw
    weights, and on both groups alike.
- **Next step:** no Solution Review on a picture route. Run a training arm that raises the share of dense two-hand bars (both staves 2+
  voices, cross-staff beams), judged on the 61 bars and 29 controls with a content-free shift as placebo.
- **Gold:** no candidates. The render-gold mismatch on 3 bars is bar alignment on pages whose bars were spread, not gold.
- **Cost:** GPU 11 min (6 steps, two relaunched after a path error at 0 min). Peak memory 3.0 GB.
- **Files:** t1_print_vs_music.py, t1_baseline.py, t2_geometry.py, t2_report.py, t2_edits.py (deeper/t2e), synth2.py (deeper/synth2),
  t3_cross.py, t3_joint.py, t3_error_by_config.py, t4_table.py, t4_churn.py, fragility.py, look2.py, cases2.py, gpu2.sh.
  Tables: deeper/*.txt.

### 2026-12-12 10:05: Problem Review, merged bars: faint barlines are not a root cause (diagnosis; no training)

Times US Eastern. Work: scratch/2026-12-12_pr_merged_bars/. Doc: https://claude.ai/artifact/25HC1j1uwQ7KaasxCkshJd. Asked by the user after the
bookmark-on-long-systems pictures (2026-12-11_bookmark_long/pics) suggested that bars lost on long systems are merged, not skipped, because of
faint barlines. Reader l_system_mix1207_100k (ownership crop, greedy, counting); dev reads scratch/2026-12-11_gold_landing/out/base_new.E.

- **Naming a lost bar** (bars.py): reading bars lined up with drawn bars by pitches (the barline census's alignment); where one read bar
  covers k drawn bars, each drawn bar's own share of the in-order note match decides: merged (two or more >= 0.5: notes of both kept),
  blended (>= 0.2: some of each written, the rest lost), skipped. A note-count rule was dropped: it called a duplicated bass voice a merge.
- **Size.** Dev: 0 merged and 2 blended of 3,567 gold bars, whole-event cost 0.041 pooled (Polish 060 bars 29-30 0.028, Polish 051 bars
  3-4 0.013; ned_costs.py without --ambiguous-marks/--either-ottava, page totals 0.09/0.16 above the headline). Joins of 10-14 bars (75,
  739 barlines): default merged 2, blended 18, bars skipped 50; long 0/9/34; mark_long 0/1/17. Renders 13-14 bars: merged 4-5 in every
  model, all in one picture (dose_chordq_b13_s10_degraded). The bookmark pictures' "merge" on P_021_1+0 xlong is a blend (shares 0.71 and
  0.35, 17 of 31 notes): a bookmark path over two bars does not show their notes were written.
- **Faint barlines, tested** (fast.py reads, default unless named):
  - Dev systems read right, one interior barline faded (275 each): 100/50/30% of its ink 275 right; 15% (median darkness 0.10) 274 right; 10% (0.07) 12 merged or blended, 3 skip; 5% 175 lost; 2% 256;
    erased: 247 merged, 10 blended, 7 skip, 10 right. Broken through the middle of both staves: 274 right.
  - Long joins, the lost barline redrawn dark (0.2 interline): 15 of 16 still lost. Controls in the same joins: a right barline redrawn,
    0 of 15 lost; erased, 15 of 15 merged or blended.
  - Polish 051 bars 3-4 (barline 0.51) and 060 bars 29-30 (barline 0.39) redrawn 0.2 and 0.4 interline, 12 jitters: unchanged (7 bars
    in 36 of 36; 3 of 12 lose a bar).
  - Synthetic dose with control (144 renders of 5-7 bars, one barline faded, clean and with training's augment, same draws):
    clean 15% 3 lost, 30% 1, 50% 0; augmented 15% 45, 30% 17, 50% 1; erased 144 and 143. By absolute darkness (as the reader sees it):
    lost 333/416 below 0.05, 15/144 at 0.05-0.10, 5/267 at 0.10-0.20, 1/613 at 0.20 and above. Dev barlines found: none below 0.25
    (1st percentile 0.36, median 0.69); join barlines none below 0.30.
  - Within joins (boundaries 7+ of 10+ bars, 4 models, 60 lost, 16 pages): lost barlines' darkness +0.031 [-0.015, +0.075] against
    right ones in the same join; coverage +0.049 [-0.010, +0.111]: not fainter.
  - b13_s10 render: every barline 0.18-0.35 after augment; all 12 redrawn: default 6 to 8 bars of 13, long 7 to 10. Partly faintness,
    rest unexplained (39 other renders with barlines below 0.3 median merge or blend 3 of 294, as clean ones).
  - Training: augmentation never thins (stroke_weight thin=False) but leaves 15% of long renders' barlines below 0.3 darkness.
- **Causes:** place drift on long systems (parent 3.2: blended = a skip caught mid-bar; falls 20 to 9 to 1 with long and mark_long);
  look-alike bars steered by word position (060, parent 3.1); 051 narrow one-chord bars (open); a barline absent from the picture merges
  (confirmed by erasure, 90%), but no dev page lacks one. Slur across the barline: 6/36 lost vs 13/253 raw, within joins +0.05
  [-0.09, +0.30], unresolved. 0 child reviews; no Solution Review on faint barlines.
- GPU 11 minutes (fade 3, draw 1, render 2, fade2 5). Peak memory 5.2 GB (edit-cost dump, 8 GB cap); GPU reads at most 3.4 GB.

### 2026-12-12 11:35: woven two-hand bars, training-data pilot designed and its set built (CPU; no training)

Times US Eastern. Solution Review: https://claude.ai/artifact/TGVdHz7cDSPgMe4j4Pgi7F (Problem Review https://claude.ai/artifact/KFqykdojt9GinuvwTzDzNQ,
section 5, now links it). Approved by the user 2026-12-12 ~10:05 ("yes design the training data pilot"). Work: scratch/2026-12-12_woven_hands/.
No GPU, no repo changes. The pilot waits for the user's go.

- **Chosen design (2.1): real woven systems.** Every system of the training scores (render_scores.txt, is_training_score, base sets' hung
  scores skipped) whose label holds a woven bar: both staves 2+ voices, a cross-staff beam or a cross-staff voice (the Problem Review's own
  counting, t2_geometry.label_bars + t3_cross.cross_bars). Up to 6 cross-staff systems and 2 dense-only systems a score, drawn once as written,
  style by hash (plain 2/5, thick beams, round heads, marks 1/5 each). Control: per woven system, a system of the same score with no woven bar,
  closest in label length, same style. Rejected: more shared-beam/interlocking crops (already 15-18% cross-staff-beam bars, synthetic
  alternating hands still fail), up-weighting the 1,087-crop cross-staff rest sets (repeats), the one-stem chord with the beam between the
  staves (repo change, narrow), a synth2-like generator (teaches the test).
- **Built** (build_woven.py, 16,871 scores, 10 min, 8 workers, 8 GB cap, main process 1.4 GB; deterministic: 3 vs 8 workers give identical
  checksums on 160 scores): 9,565 pairs; after over-wide crops (1,350 pairs) and rhythm-heavy balancing (273), **7,942 pairs** (fit_sets.py:
  data/woven_fit, data/plain_fit, 8,835 mix items each, repeat 10, about a fifth of the mix; staff positions in data/positions).
  Woven crops holding each layout: both staves 2+ voices 7,200, cross-staff voice 1,420, cross-staff beam 930.
- **Layout shares** (shares.py, the review's code on every crop; training weighted by mix share):

| Share of staff-bars | Training | Dev scans | Woven | Plain | Pilot mix woven | Pilot mix plain |
|---|---|---|---|---|---|---|
| Both 2+ voices | 9.0% | 15.4% | 33.2% | 0.0% | 13.8% | 7.2% |
| Both 2+ voices, crowded gap | 0.9% | 6.9% | 5.2% | 0.0% | 1.7% | 0.7% |
| Crowded gap | 16.7% | 39.4% | 10.8% | 18.3% | 15.6% | 17.1% |
| Cross-staff beam (label bars) | 1.45% | 5.47% | 4.67% | 0.00% | 2.09% | 1.16% |

  Verovio spreads the staves to fit inner voices: woven drawings have fewer crowded gaps than training.
- **By eye** (docs/TRAINING_DATA_CHECKS.md, look.py; look/*.png, names in look/*.txt): 40 crops (22 cross-staff beam, 10 dense, 4 cross-staff
  voice, 4 plain), 0 mismatches of staff, beam, chord or voice. Not label errors: pedal brackets drawn unlabelled (as in every set); 006966/s1
  draws the beams of hidden 64th notes (source's hidden tremolo) as floating strokes.
- **Pilot (not run):** ft.sh woven | plain: default reader init, l_system_mix1210_100k recipe, 3,000 steps, lr 3e-5, warmup 400, seed 0,
  batch 10, OLiMPiC monitor 300 samples; averaged and raw weights scored. Pass marks fixed 2026-12-12 ~11:30 (P1, P3 coded in probe_arm.py):
  - P1: of the 61 wrong staff-bars, fixed = right on the crop AND on the 0.5-interline shift (placebo): woven >= plain + 8, sign test p < 0.05;
    29 controls: woven breaks <= plain + 2. (Default: shift alone puts 16 right; 1 right on both.)
  - P2: dev cross-staff-beam staff-bars (376): woven >= 4 points below plain, page bootstrap CI below 0; other bars <= +0.5 point.
  - P3: synth2 cross (doses 0-1, clean + aug): woven >= 10 points below plain (default 74.7%); controls <= +1 point (default 0.6-1.7%).
  - Reported: two-voice real misses (tags.py, default 0.155), lower-staff cases. Guards: full dev pooled CI upper <= +0.10, neither set
    worse by > 0.15 (averaged and raw); OLiMPiC SER <= +5% relative; judge A <= +15 of 288, B <= +8 of 102, F <= 2%.
  - Confirms the root cause: P1 and (P2 or P3) pass, guards hold. Refutes: P1 within +3 bars and P2, P3 within 2 points of plain.
  - GPU estimate about 200 min (3.3 h), wall about 4.5 h.
- **Gold:** no candidates.
- **Files:** layouts.py, survey.py, build_woven.py, fit_sets.py, shares.py (out/shares.txt), look.py, ft.sh, probe_arm.py; data/full (1.6 GB).

### 2026-12-12 12:45: is it the bookmark? Long systems with shifted numbers, a second bookmark seed, raw weights (scratch/2026-12-12_bookmark_settle/)

Arms, all 3,000-step fine-tunes of the default reader on long_fit: long (no bookmark), offset_long (long + the offset word numbering only;
prove.txt: differs from mark_long only by the bookmark options), mark_long (bookmark + offset numbering), mark_long_s1 (seed 1), long_s1
(long, seed 1: mark_long_s1's matched control). Averaged and raw (last.pt) weights; settle.py; 238 GPU minutes (two raw dev reads skipped).
| | long | offset_long | mark_long | long_s1 | mark_long_s1 |
|---|---|---|---|---|---|
| A renders 10-12 bars losing a bar /288 | 26 | 5 | 3 | 24 | 1 |
| B joins 10-14 bars, drawn barlines /102 | 49 | 45 | 33 | 54 | 36 |
| renders 13-14 bars /192 | 127 | 15 | 23 | 113 | 28 |
| renders not read word for word /960 | 257 | 364 | 147 | 265 | 154 |
| other-staff wrong bars still wrong /61 (controls broken /29) | 47 (0) | 43 (0) | 36 (0) | 49 (0) | 38 (0) |
- Decision rule fixed beforehand (B, page-clustered bootstrap wholly below 0 for both seeds against offset_long): NOT SHOWN.
  mark_long -12 [-25, +1]; mark_long_s1 -9 [-19, +2]; raw weights -9 [-19, +1] and -12 [-23, +0]. Against its matched seed-1 control,
  mark_long_s1 vs long_s1: B -18 [-31, -6], 11 of 24 pages better and 1 worse.
- The offset numbering alone gives the render gains (A, 13-14 bars) but reads worse word for word (364 vs 257) and on the listed pages.
  The bookmark is much better word for word (about -110 to -300 renders, p << 0.001) at both seeds.
- Dense other-staff bars (no shift placebo): against long, mark_long 14 put right / 3 made wrong, mark_long_s1 11 / 2 (both intervals
  below 0); offset_long 6 / 2 and long_s1 5 / 7 (noise).
- Dev pooled: every arm level within noise (mark_long vs offset_long +0.000 [-0.143, +0.153]; mark_long_s1 vs long_s1 -0.003
  [-0.135, +0.138]; mark_long vs default -0.014 [-0.160, +0.143]).

### 2026-12-12 15:30: Problem Review, hidden tuplets on the default reader (diagnosis; no training)

Doc: https://claude.ai/artifact/2Z5gTvYS9jQE6vWCwZrCtB. Approved by the user 2026-12-12 about 13:00. Reader l_system_mix1207_100k (ownership crop, greedy, counting), stored dev
reads (start0_nc) on the gold landed 2026-12-11; against l_system_mix1210_100k's. Work: scratch/2026-12-12_pr_hidden_tuplets/.
- **Measure:** hidden-tuplet points 0.283 pooled (Polish 0.165, Spec 5 0.401): missed 0.168, grouping 0.028, extra 0.044, number shown vs
  hidden 0.042. The per-edit dump behind sources.txt (ned_costs.py) leaves out the headline's hidden-tuplet respelling (eval/hidden_tuplets.py),
  so it charged grouping 0.069 where the headline charges 0.028 (Heller Op. 45 BNE p019: dump 3.00, headline 0.87); edits_respelled.py adds it.
- **1210 worse (+0.078 [-0.034, +0.242]) is not the recipe:** Heller Op. 45 BNE p047's 3/4 read as 2/2 is +0.060 alone; without it +0.018
  [-0.059, +0.092]. Op. 38 +0.031 (counting fills more, groups cross the triplet-16th rests the reading leaves out), Op. 85 p002 +0.019 (meter
  guess), Polish 096 -0.022, Op. 53 FE -0.016 (the uneven-beam target). Pilots (4,000-step fine-tunes, on the 65 hidden-group pages): uneven
  beam ink arm minus control -0.060 / -0.031 / -0.055 / -0.025 (seeds 0-3), one-stem chords -0.050 / -0.038 / +0.016; controls' spread sd
  0.012, range 0.030. Training mix: 0.50 hidden groups per sample in both recipes.
- **Causes (default, pooled):** meter guessed from plain-read bars 0.072 (ablation: gold's bar carried in, GPU, reader's choice live: page
  scores -0.080 pooled, tuplet edits -0.065; 1210 -0.090 / -0.075); counting fills the wrong runs 0.043; number drawn on hidden groups 0.042;
  reader marks the wrong notes 0.041; triplets read as other values (invisible to counting) 0.037; overfull voice with no filling 0.031;
  beam-group rule 0.016.
- **Invisible to counting:** 0.109 never reaches it: 0.072 under the guessed bar (visible under the print's bar), 0.037 truly (value misreads;
  the cue is the beam count, e.g. Op. 53 FE). The reader writes ratios itself in 682 of 835 gold hidden-group measures. Spacing not measured.
- **Grouping 0.028:** counting's single filling 0.011, the reader 0.008, the choice 0.003; 0.024 is right onsets and lengths bracketed otherwise.
- **Next gain:** the bar counting is given (no training), then the reader; training data is not short of hidden groups (about 170,000 a epoch).
  One child review proposed: cause "reader marks the wrong notes". No gold candidates.
- GPU 6 minutes (9 page-set reads under the shared lock, about 2 hours of lock waits); peak memory 5.9 GB (scoring, 8 GB cap). No repo code,
  gold or doc changes besides the review.

### 2026-12-12 16:10: Solution Review, a joint probabilistic model of meter, hidden tuplets and bar counting (design; no training)

Times US Eastern. Solution Review https://claude.ai/artifact/BF92b5jM9kFYUtvb3Mxchu, for the Problem Review "Hidden tuplets on the default
reader" (https://claude.ai/artifact/2Z5gTvYS9jQE6vWCwZrCtB), causes 1, 3, 6, 7 and 1210's misread signature (p047). Design only: no repo code
changed, no GPU. Work: scratch/2026-12-12_sr_joint_meter/ (stage0a.py, slips.log/json, priors.log/json, changes.log).
- **Model:** hidden meter M_b per bar (a Markov chain; changes almost only at a printed signature) and each voice's true rhythm R_bv
  (fills M_b, or a legitimately partial voice with a small explicit probability). Observed: the signature as read, P(S | M) with
  misreads; the reading X_bv through a learned noisy-channel slip model P(X | R, context) (value x2 or /2, dot, tuplet not marked or
  invented, note dropped or added, note/rest, plus "other" for voice and bar failures). Rhythm prior P(R | M) from training labels. The
  reader's teacher-forced score is not multiplied in (it would double count); its token probability is a slip-model feature.
  Forward-backward gives each bar's meter posterior, Viterbi the joint path; later bars revise earlier ones; pieces read in order
  carry the forward message across pages. Candidates: the reading, counting's fillings, the page rules' proposals, writable slips
  undone; note-dropped explanations count for the meter only. Every decision logged and counted on the page's report line.
- **Stage 0a, data sufficiency (CPU, the default's stored reads of 100 unseen held-out PDMX scores, 2 systems each, clean and
  augmented, scratch/2026-12-11_render_vs_scan/out/ref):** 47 of 1,706 voice-bars slip (2.8%; augmented 47 of 1,693); 43 of 47 in
  voices whose label fills the bar, and 15-17 of those readings still fill it (invisible to counting). Voice-bars per type per 200
  systems (clean, aug): note dropped 19, 16; added 14, 16; value other 9, 9; value x2 9, 5; value /2 6, 6; note/rest 6, 3; tuplet
  invented 5, 5 (one score); tuplet not marked 4, 4; dot dropped 3, 2; dot added 2, 1. About 200 events per type needs ~2,300-6,700
  systems for drops, additions and value slips, 16,000-27,000 for dots; hidden-tuplet slips need renders with training's tuplet
  hiding. 935 unseen held-out scores exist. Dev slips 3-4x more often (10.8% of bars flagged), mostly from the music and layout
  (render_vs_scan), so stage 0 draws long, dense systems. Signatures: 1 of 139 read differently on clean renders (cut as 7/4), 0 of
  139 augmented; dev 0 (default), 3 (1210): P(S | M) rests on a prior. Meter changes in 8,000 training systems: 2,213 in-system changes
  at printed signatures (7.3% of bars, 18% of scores; mostly MuseScore irregular bars as 1/4), none unprinted by construction; voices
  short of a known bar 1.2% (57% in a system's first bar).
- **Real scans:** only OLiMPiC scanned dev's 54 songs with a training copy (823 systems) qualify (not trained, not scored, not a
  benchmark; music seen through PDMX). The user's call.
- **Stages (each judged on dev only at its end; guard: bars turned wrong vs fixed, every stage):** 0 slip model + calibration
  (held-out slope 0.8-1.2, ECE < 0.01, log-loss 10% under type rates; ~1 GPU h first slice); 1 meter posterior replacing likely_bar
  (>= 75% of the oracle's -0.080 pooled, no right system turned wrong); 2 P(S | M) + carry (p047 12.51 -> <= 1.0, no one-signature page
  moved off gold); 3 joint rhythm choice replacing counting's single-filling test and the reader's choice (hidden-tuplet cost <= 0.24
  from 0.283, page CI excludes 0); 4 reader alternatives only if >= 30% of stage 3's wrong bars lack the true rhythm among candidates.
  Expected: hidden-tuplet 0.283 -> about 0.17-0.21; page score about -0.09 to -0.13 pooled.
- **Waiting on the user:** approve stage 0; decide on OLiMPiC's 54 non-clean dev songs as the scan check.

### 2026-12-12 21:15: Stage 0 of the joint meter/tuplet/counting model: the reader's slip model, fitted on held-out renders, checked on scans (no training, no repo change)

Times US Eastern. Solution Review https://claude.ai/artifact/BF92b5jM9kFYUtvb3Mxchu, stage 0, approved 2026-12-12. Work:
scratch/2026-12-12_stage0_slips/ (pool.py, draw.py, read.py, events.py, slipmodel.py, fit.py; out/fit/report.json, slips.tsv,
model.npz; NOT_FOR_EVAL.md). Reader: l_system_mix1207_100k average_100000, greedy, each crop alone.
- **Data.** Unseen held-out PDMX scores less the synthetic benchmark's dev and test (and pieces shared with them), license
  conflicts and one dev work by title: 523 piano scores. Spec 4's cause sets hold 491 of them (left out, only 85 scores / 853
  systems remain), so they are kept and flagged: **spec 4 must not judge anything fitted here**. Every system of every score,
  cut with dev's bars per system, drawn by build_seq_dataset's SystemDrawing with the "often" hiding mix, every tuplet system
  drawn again all-hidden (training's unmarked rule), the engraving draw nearest dev's width chosen and justified out to it
  (median 108 interlines), crops padded to dev's crop aspect: 4,446 systems (4,145 + 301 all-hidden copies; 1,975 hidden and
  875 shown groups). Read clean (all, decoder states kept) and augmented (2,780: 5 of 8 shards, the GPU budget ran out).
  Density is below dev's (median 9.5 advancing events a bar against 11-15).
- **Decoding.** A key/value-cached copy of the reader's greedy loop (identical tokens in float32 on CPU; 548 of 556 identical
  readings in bf16 on GPU against the uncached loop, the rest bf16 near-ties): 90x faster.
- **Alignment and model.** Per voice-bar, label and reading events aligned on a pair lattice (match with a typed outcome,
  drop, add), EM with forward-backward (4 iterations); outcome = masked softmax over 11 slip types + same on 19 context
  features + the reader's confidence at the read event, class weights = family + own (own penalised harder); added = logistic
  per read event; "other" (voice count differs, voice on another staff, bar count differs, or most of a voice's edits
  unexplained by any slip type) = logistic per voice-bar. Penalties by 5-fold CV by score (smallest won).
- **Held-out renders (CV by score, 71,000 voice-bars, 305,000 events): PASS.** Calibration slope 0.96 (mark 0.8-1.2), ECE
  0.0002 (mark < 0.01), log-loss 31.9% under type rates alone (mark >= 10%). Weak spots: added slope 2.6 (under-confident);
  "other" ECE 0.022 on its own; tuplet invented slope 0.51, ratio other 0.64.
- **Slipped voice-bars (clean + aug):** note dropped 1,252; added 674; tuplet not marked 713; value /2 397; x2 273; tuplet
  invented 217; other substitution 206; dot dropped 117; note<->rest 117; value other 101; dot added 68; ratio other 58.
  "Other" 6.9% of voice-bars clean, 7.7% augmented, 9.0% scans. Hidden-group events left unmarked: 27% renders, 40% scans.
- **Scan check (OLiMPiC scanned dev's 54 songs with a training copy, 812 of 823 systems; 11 lack a v2 label): slope 0.73
  before (mark 0.5-2: pass); one scale factor per family fitted on one half of the songs, judged on the other: 0.76 and
  0.89 (mark 0.8-1.2: one half fails).** Factors on all 54 songs: value 1.2, dot 2.7, tuplet 0.74, note<->rest 1.2,
  substitution 0.94, drop 0.94, added 1.95, other 1.41 (unstable: value 1.1 vs 2.1 between halves). The reader has seen this
  music through PDMX, so scan slip rates may be understated; these songs are now NOT for evaluation (NOT_FOR_EVAL.md).
- **On priors:** dot added (68 slipped voice-bars), ratio other (58), value other (101), dot dropped and note<->rest (117) are
  under Q4's ~200, held up by family smoothing; signature misreads P(S | M) and unprinted meter changes stay on priors.
- GPU 87 min (73 of them one uncached shard that ran 8 s a crop; the rest 14); peak memory 8.2 GB (fit), reads 5.0 GB, renders 1.9 GB.

### 2026-12-12 21:35: woven two-hand bars pilot, FAIL

Solution Review https://claude.ai/artifact/TGVdHz7cDSPgMe4j4Pgi7F (results section). Work: scratch/2026-12-12_woven_hands/ (out/report_final.txt).
Woven against plain fine-tunes (default reader init, 3,000 steps, seed 0); averaged / raw weights.
- P1 (61 wrong staff-bars fixed on crop and 0.5-il shift): -2 (p 0.63) / -4 (p 0.29); mark >= +8. FAIL.
- P2 (dev cross-staff-beam staff-bars wrong): -1.8 pts [-4.5, +0.5] / -0.5 [-3.6, +1.9]; mark <= -4 with interval below 0. FAIL.
- P3 (synthetic cross-staff bars wrong): -1.2 / -1.4 pts; mark <= -10. FAIL.
- G1 dev pooled: +0.027 [-0.103, +0.147] / +0.059 [-0.069, +0.191] (woven worse, not significant). G3 long-systems cases hold (A -13/-16 of 288).
- Misled other-staff bars: +1 wrong (4 right, 5 wrong) / 7 and 7. Lower-staff missed notes unchanged. OLiMPiC monitor 0.0518 vs 0.0540.
- Conclusion: 5-15x more woven bars in training does not move the near-tie readings; layout rarity alone is not the cause. No training change.
  GPU 197 min.

### 2026-12-12 22:30: the bookmark landed for the next full run (scratch/2026-12-12_land_bookmark/)
The user, 2026-12-12 ~13:10: "Put bookmark with long system and number shifting into next run". Not committed.
- **Code (all off by default; old checkpoints read byte-identically):** train/seq/bookmark.py (place head after decoder layer
  2, hint in the cross-attention of layers 0-2 carried as 32 extra q/k dims so fused attention still works), seq/places.py
  (a word's place = x of the last note/rest so far, from <sample>.x.json), seq/teach_bookmark.py (true-marks share 0.5,
  withheld, offset numbering 0-100 with <bos> kept at 0, place loss on 2 columns, bookmark weights at 10x lr). Seq2Seq
  `enable_bookmark()`, train_seq.py `--bookmark --place-weight --withheld-bookmarks --offset-numbers`, kept in checkpoint
  args; seq_predict loads it; seq_pages prints unsettled bookmarks. Settled bookmarks stop at 32 passes (tolerance 0.02) and
  count + log any left unsettled. Refused loudly: beam search (and its reading checks/retries), note_mask, ONNX/C++ export,
  --own-readings, interline/staff models, offset numbering with the rotary decoder. Pilot checkpoints do not load (other key names).
- **Tests:** test_bookmark.py (15: plain decode equals nn.TransformerDecoder exactly; zero init reads as plain; causality;
  word-by-word equals whole; batched equals alone; padding; unsettled counted; finite gradients; withheld; offset numbers;
  refusals; checkpoints with and without). Train suite 660 OK in the repo after landing. Default reader
  (l_system_mix1207_100k) reads 4 OLiMPiC dev crops byte-identically on the landed code.
- **Data (deterministic, scripts/build_seq_data.sh):** pdmx_xs_rests_arcs (56,727 crops = pdmx_xs_rests' PNGs to the byte
  but 2 (Verovio state, pre-existing), x files; labels differ only by the slur/tie fix, MARKS.md) and pdmx_long_systems_arcs
  (11,522 systems of 7-12 bars from 16,875 training scores, width <= 8x height, benchmark pieces 0, x files). Both have staff
  positions. 24 + 24 crops checked by eye. 3.6 GB + 1.4 GB.
- **Mix (weight 2 for long):** 407,500 crops, long systems 6.1%, place taught on 18.7% (76,028).
- **Rehearsal on the RTX 5080 (proposed recipe from scratch):** 1,000 steps, resumed to 1,500, plain control 300 steps.
  26-27 samples/s with the bookmark vs 29 plain (about 8% slower); GPU memory peak 13.96 GB vs 13.53 GB plain (of 16.3);
  host RAM 9.1 GB. From scratch it reads nothing yet at 1,500 steps (dev SER 1.0, as
  expected). Fine-tuned 500 steps from the default reader with the bookmark (rehearsal/finetune.sh): dev SER 0.0161 on 60
  OLiMPiC crops, place loss 0.14 -> 0.002, and seq_pages reads 3 Polish + 3 Spec 5 dev pages end to end, 0 unsettled
  bookmarks, notes and bars equal to the default reader's reads but 1 note (6 pages). Not scored: a rehearsal, not an arm.

### 2026-12-13 Other staff: asking the reader (default reader l_system_mix1207_100k, ownership crop, greedy; no training)
Problem Review: https://claude.ai/artifact/KFqykdojt9GinuvwTzDzNQ section 6. Files: scratch/2026-12-12_other_staff_probes/.
- Near-tie branches (tie_branch.py): on the 61 wrong staff-bars, taking the runner-up word at one near-tie (< 1.5 nats, in or
  just before the bar) and reading on gives gold's count in 33; on the 29 controls none of 59 such branches breaks the count.
  Wrong bars 5.1 near-ties each, controls 2.0. Earliest fixing word: drawn word 16 bars (0.015 pooled), layout word the page
  does not draw (hidden rest, voice number, forward, rest at a voice's start) 10 (0.013), tuplet marking 7 (0.007); no single
  fix 28 (0.039). Total real cost of the 61: 0.074 pooled.
- Occlusion at the turn (occl.py, 2x2-interline patches to bare staff): a patch in or before the bar flips 28 of 33 turns,
  far-bar patches 2 of 33; median 1% of patches flip. Deciding ink: this staff 16, other staff 7, gap 6, outside 4.
- Synthetic mechanism (synth3.py, same heads drawn three ways, 1,280 bars each): other hand's cross-staff notes sharing this
  staff's columns 73.6% bars wrong, 31% of the notes written with the own head's pitch; same heads as an ordinary second voice
  12.1% / 2%; cross-staff but alone in their column 16.7% / 0%. Copy rate grows with head distance (21% at 1 step, 48% at 5+).
- Linear probe (probe_s3.py, renders, exact head x/y, test systems held out, probe never saw a cross note): cross note in a
  shared column found 78%, same head as second voice 99%, cross note alone 94%. Where the decoder copies, the probe still finds
  the note 79% (88% where it is right): mostly a decoder binding failure inside the right column. Dev: 4 of 33 missed target
  notes share a column; dev-wide shared-column miss rate 1.06% [0.62, 1.64] vs 0.84% [0.48, 1.26].
- Oracle height hint (oracle_y.py; bias -s*(dy/32px)^2/2 in decoder layers 0-2 at the next pitch's ink y, no training):
  s=0.1 true y fixes 18/48 wrong bars (1/29 controls broken) but a random y fixes 23/48 (2 broken); s=0.25 true 20/48 (4
  broken) vs other-staff 9 (17) / random 8 (18). On renders the hint does not cure the copy and breaks voice/header words.
  An untrained hint cannot set the ceiling of a learned y.
- GPU 35 min, peak memory 3.4 GB. Next: count invisible layout words (hidden rests, forward, voice numbers) in labels vs print
  and test a label form without them; a trained y-hint pilot judged on the synthetic cross figure with the second-voice control.

### 2026-12-13 Other staff: the bars with no single fix, and words the page does not draw (same reader; no training)
Problem Review section 6.6-6.7. Files: scratch/2026-12-12_other_staff_probes/ (build_gold_lmx, tf_gold2, occl_gold, nt_all,
nt_features, undrawn_words, undrawn_cost2; tables *.txt).
- Gold as labels: pinned kern -> MusicXML -> the scan's systems -> training linearizer; then put in the reader's form (its stem
  words, its voice numbers; dev gold has no stems and numbers lower-staff voices 2-4). Teacher-forced, greedy re-reads forcing
  the first k divergences, each of those k left out in turn to find the needed ones.
- The 28 no-single-fix bars (0.039 pooled): 23 fixed by needed words (59: 35 undrawn layout, mostly gold's hidden rest opening
  a voice where the reader writes the note at once; 23 drawn; 1 tuplet; median 2 per bar), 4 by gold before the window (the
  error starts earlier in the system), 1 without a gold label. One-word drawn fixes are confident misreads (3.4-7.7 nats),
  which the near-tie search could not see. Occlusion: a local patch flips 30 of 59 needed words (far-bar placebo 2); gap 15,
  this staff 12, other staff 2; every needed word flips in 8 of 23 bars.
- Near-ties: wrong bars 4.17 per bar, other bars of their systems 2.15, other bars of control systems 1.70, controls 1.31. Half
  the variance is between systems (editions 0.18); a wrong bar is still +1.70 over its own system's other bars. Strongest bar
  feature: a voice absent for part of the bar (gold hidden rest): 80% of wrong bars, 31% of controls; such bars 3.77 near-ties,
  others ~0.9. Accidentals, beams, tuplets, cross-staff beams, interline: no effect.
- Undrawn words per 100 bars, dev gold vs training (weighted): hidden rests 81.7 vs 16.3 (shared_beams_full sets 238-274,
  OLiMPiC 21, xs_rests ~2), forward 1.7 vs 6.0, voice numbers 272 vs 239, voice opened by a drawn rest 35 vs 33.
- Scored cost: of 3,517 dev bars, 2,432 draw exactly what gold draws; 2,111 spelled alike and 171 differing only in hidden rest
  vs forward cost 0 (already equal in the scorer); 150 split the same events into voices otherwise: 0.075 pooled. That is the
  most a label form without undrawn words could recover on the score; canonical gaps (Nov., 3 seeds, Polish -0.13 [-0.62,
  +0.36]) already tested the gap-spelling half. Scorer equivalence still missing: voice splits that print alike (needs stems
  in gold; stays charged under "when in doubt, charge").
- GPU 8 min this round (42 total), peak 3.7 GB.

### 2026-12-13 Other staff: bars where a voice is absent for part of the bar (same reader; no training)
Problem Review section 6.8. Files: partial_voices, pv_counts, vsplit, look_vsplit/, vsplit_looks, read_oli, oli_table (*.txt).
- Partial voice = a staff of 2+ voices where one voice's drawn notes/rests do not cover the bar. Per staff-bar: dev gold
  10.1% (Polish) / 13.8% (Spec 5); training mix-weighted 3.6% (shared_beams_full, cross_staff_rests, lone_rests 17-22%;
  OLiMPiC 10%; grandstaff, xs_rests, smashcima 0.5-2%); OLiMPiC synthetic dev 7.5%. Spelling: dev gold always hidden rests
  (start and end); training starts with forward 31% / hidden rest 29%, ends hidden 35% / left open 30% / forward 9%. The
  scorer takes the spellings as equal.
- Voice-split bars (drawn as gold, voices otherwise): the 0.075 pooled sits in 55 of 150 bars (the rest differ only in
  numbering across staves, cost 0). Per staff: regrouped 39 (21 with a partial voice, 0.032), split 1->2 12 (0.019), merged 4.
  By eye on the 10 costliest (0.035): print decides for gold 2 (0.009), for the reading against gold 3 (0.006; one stem
  through an octave/chord that gold splits into two voices: Polish 022 b7, 110 b10, 083 b0, same pattern in 110 b7/b11/b13,
  083 b18/b20; gold candidates for the user), ambiguous 5 (0.020).
- Renders: partial-voice staff-bars grouped otherwise when drawn right: dev scans 6.5%, dev gold drawn clean 11.5%,
  held-out OLiMPiC synthetic dev 10.9% (opened by forward 5.1%, by hidden rest 15.8%); whole-bar voices 1.9% / 0.1% / 1.1%.
  Drawn right: partial 37% / 47% / 63% against whole-bar 73% / 90% / 87%. The failure is there on clean engraving in the
  training convention: a label/data problem (partial voices, mixed spellings, voice not tied to stem), not the scan look.
- GPU 2 min (read_oli), peak 2.1 GB; 44 min for the review in total.

### 2026-12-13: joint meter model, stage 0 fixes and stage 1 (meter posterior over the bar chain): stage 1 fails on dev

Solution Review "joint meter-tuplet-counting model". Work in scratch/2026-12-12_meter_stage1/ (CPU only, no repo change).

**Stage 0 fixes (held-out renders only; dev not touched).** Diagnosis (s0/diag.py):
- "added" was under-confident (slope 2.6) because the fit's fixed L2 penalty (1e-3) on the "added" logistic was too strong. Penalties of 1e-4 to 1e-6 give a slope of 0.95 to 1.16. The "added" and "other" penalties are now chosen by the same CV as the rest.
- "Other" was miscalibrated (ECE 0.022) because its features were linear counts. Observed vs predicted: one voice in a bar 5.3% vs 0.9%; eleven bars in a system 85% vs 10%. They are now one-hot by count (voices 1 to 5, system bars 2 to 11).

Refit, 5-fold CV by score (out/fit_v2, with token confidence):

| Measure | Before | After | Pass mark |
|---|---|---|---|
| Slope | 0.96 | 0.94 | 0.8 to 1.2 |
| ECE | 0.0002 | 0.0003 | under 0.01 |
| Log-loss reduction | 31.9% | 36.5% | at least 10% |
| "Added" slope | 2.61 | 0.99 | |
| "Other" ECE | 0.022 | 0.017 | |

- Still weak: "tuplet invented" slope 0.50 (over-confident), ratio "other" 0.69. The remaining "other" misfit is reader failure (the system's bar count differs).
- Scan check (the 54 OLiMPiC songs, check only): slope before the factors 0.73 (pass, range 0.5 to 2). After the per-family factors, judged on the other half: 0.74 and 0.83, so one half still fails 0.8.
- The value factor is still unstable between halves (1.1 vs 2.3). The scan tuplet-family slope is 0.66, which no scale factor fixes.
- Without confidence (out/fit_v2_noconf, which stage 1 uses since dev reads carry no token probabilities): slope 0.91, ECE 0.0008, reduction 28.6% (pass). Scans after factors: 0.75 and 0.84.
- Peak memory 5.8 GB per fit.
- Stage-0 data overlaps spec 4's cause sets, so spec 4 must not judge anything fitted on it.

**Stage 1 design** (s1/): forward-backward and Viterbi over the page's bars.
- Emission per voice: a mixture over true rhythms within one slip of the reading. The slips are a value doubled or halved, a dot added or dropped, a group invented, a note added, a note dropped, and counting's hidden fillings under M. A voice can also be partial, or "other".
- Rhythm prior: a first-order Markov chain over units, where a tuplet group of equal values is one unit and its members' kinds are charged separately. Fitted on held-out labels, smoothed to the unigram. F(M) comes from a Markov-renewal DP.
- Page group share: a beta-binomial (p0 0.0069, alpha 5.3) updated only from the reader's own marked groups.
- Chain: the meter changes with probability 1e-3 per bar, or 0.71 where a signature is read. A changed meter is drawn from the labels' bar lengths, and a read signature fixes its bar.
- A changed system bar needs a posterior of at least 0.95. That threshold was set on renders: the best net there; no threshold gave zero breaks.

Fixes made on renders before dev, each found by a break:
- A unigram prior made hidden groups of 32nds cheaper than plain 32nds, so the prior is now a bigram.
- A group share counted from the best path fed on itself, so it now counts only the reader's own marked groups.
- Group units ignored rests inside groups: six eighths of rests and notes read as two hidden triplets. Members' kinds are now charged.
- Changes to rare bar lengths were drawn uniformly, so changed meters are now drawn from the bar prior.

Held-out render check (each score read as one page, opening signature removed; 2,938 systems judged, today right 2,872):

| Threshold | Fixed | Broken |
|---|---|---|
| 0 | 39 | 25 |
| 0.95 | 32 | 12 |

The remaining breaks are small per-bar margins (about 1 nat) for an odd length (15/4, 13/4, 9/2) that repeat bar after bar. The chain adds them as independent evidence, so the posterior reaches 1.0.

**Dev (one run, default reader's stored reads new.E).** Reader's choices were replayed from stored pages: no GPU needed and no page left unwritten. Both arms were written by the same code (s1/rewrite.py) and scored with score_dev.sh. 78 pages got a stage-1 bar; 6 pages' MusicXML differ.

Systems guessed by today's rule:

| Set | Systems | Today right | Stage 1 right | Fixed | Broken |
|---|---|---|---|---|---|
| Polish | 130 | 127 | 130 | 3 | 0 |
| Spec 5 | 244 | 240 | 234 | 2 | 8 |

Spec 5's breaks:
- Six are Mendelssohn Op.38 006, 007 and 008, at 3 read as 9/2, explained as "tuplet invented", the slip stage 0 left over-confident.
- Three are Czerny p041, at 4 read as 7/2 ("note added"); they change no output.

OMR-NED, stage 1 minus today:

| | Mean | 95% range | Pages |
|---|---|---|---|
| Polish | -0.082 | -0.249 to +0.003 | 096: -4.07; 069: +0.05 |
| Spec 5 | **+0.111** | -0.013 to +0.283 | Heller 038: -1.14; Op.38 006: +2.53; 008: +2.84; 007: +5.74 |
| Pooled | **+0.014** | -0.102 to +0.123 | |

The oracle (gold's bar), on the same scorer, is pooled -0.070 (range -0.174 to -0.008).

**Verdict: stage 1 fails.**
- Pass mark: -0.060 or better pooled, with the range excluding 0, and no system right today turning wrong.
- Pooled is worse than today and 8 systems turn wrong. Polish alone reaches the oracle's gain.
- Stage 2 was not prepared further and not judged. Only the hooks exist: signature_emission, the carried first-bar prior, and s1/renders_check2.py.
- Next: calibrate the "tuplet invented" slip, which caused all of the Op.38 loss. Stop the chain from counting repeated, correlated bar evidence as independent, for example by tempering the per-bar emission, set on renders. Then re-check on renders before any second dev look.

Peaks: stage-0 fits 5.8 GB; render checks 0.8 GB; dev pages.py 0.3 GB; scoring 3.8 GB.

### 2026-12-13 Other staff: the partial-voice mechanism on clean renders (same reader; no training)
Problem Review section 6.9. Files: stem_consistency, stem_where, oli_factors, tf_oli(_table), synth_pv(_errors), timing_only.
- Stems vs label voices (explicit stem words, 30-37% of notes): a voice mixing directions or two sounding voices sharing one,
  partial-voice staff-bars: training mix-weighted 37% (cross_staff_rests 61-70%, long_accents 41-57%, lone_rests 5%),
  OLiMPiC synthetic dev 33%; whole-bar voices 6.5% / 5.7%.
- OLiMPiC synthetic dev, drawn right, grouped otherwise: partial stems agree 6.5% [4.4, 9.6], disagree 21.7% [15.7, 29.1];
  whole-bar agree 0.3%, disagree 25.7% (35). Hidden rest 16.0% vs forward 6.9%; with stems agreeing 8.5% vs 3.3%; matched on
  stems, position and absent share +13 points (residual, unexplained). Position and length of the absence: no trend.
- Teacher-forced on 54 OLiMPiC failures (50 controls): median 2 divergences in the bar (controls 0), first-divergence gap
  median 4.3 nats (confident). Needed words (84): ~47 a choice between invisible time and a drawn note (hidden rest->note 21,
  note->hidden rest 11, forward->note 5, ...), 13 which note comes next, 10 durations, 5 voice numbers.
- Dose test (clean renders as written, voice 2 absent 1-3 beats at start/middle/end, stems always by voice, 30 systems x 4
  bars per condition): grouped otherwise 0% everywhere; drawn right: middle 1/2 beats 43% / 64%, end 3 beats 78%, start
  96-100%; failures leave the middle gap out (notes moved earlier) or miswrite its length. Hidden rest and forward identical.
- Timing-only errors (same notes, other onsets) per partial-voice staff-bar: OLiMPiC 10.7% (whole-bar 1.8%), dev clean 9.7%
  (2.1%), dev scans 6.7% (2.3%).
- Mechanism: (a) grouping follows stems, and a third of training's partial-voice bars have stems disagreeing with the label
  voices; (b) the length of a voice's invisible stretch is counted wrong (mid-bar above all), even with consistent stems.
- GPU 2 min this round (46 total), peak 2.0 GB.

### 2026-12-13 Other staff, round 5: what grouping and mis-timing are worth; stems causal; bookmark; counting
Scripts and outputs in scratch/2026-12-12_other_staff_probes (size_ab.py, redraw_stems.py + redraw/, read_arms.py + arms/,
arms_table.py, counting_check.py; *.txt beside each). Problem Review section 6.10.
- Dev cost (stored scan reads, pinned scorer's charges per bar, whole bar charged = upper bound). Grouped otherwise,
  partial-voice staff: 0.032 pooled (Polish 0.036, Spec 5 0.029), whole-bar voices 0.023. Mis-timed (same notes, other
  onsets), partial: 0.052 (Polish 0.029, Spec 5 0.074), whole-bar 0.010.
- Stems causal for the reader: 127 OLiMPiC dev systems with stems disagreeing with the label's voices, drawn as written and
  with stems normalized (lowest voice up, others down). Grouped otherwise 23/117 -> 4/105; paired 15 fixed, 0 broken, 3
  stay (McNemar p ~6e-5). Dev's grouping cost is mostly in bars the print leaves ambiguous (round 3 by eye: 1/4 decided as
  gold, 1/6 against, 1/2 ambiguous). Pilot spelled out, not run: stem-normalized redraws of disagreeing training bars
  (scan sources: leave them out of the voice loss) vs a matched control; ceiling ~0.03 pooled.
- Bookmark vs own control (dose renders drawn right: middle 1 / middle 2 / end 3 beats; OLiMPiC partial-voice timing-only):
  short 48/61/81, 9.6%; mark 42/62/99, 11.5%; offset 59/62/97, 10.7%; long 47/45/75, 10.7%; mark_long 42/56/89, 9.9%;
  default 43/65/78, 10.6%; landed rehearsal fine-tune (500 steps) 19/69/75, 11.0%. No cut in mid-bar gap errors; trailing
  silence fixed by the short-trained bookmark arms. 120 bars from 30 systems per cell: under ~15 points is noise.
- Counting: of timing-only partial-voice failures, a voice fails to fill the bar in 81/84 (OLiMPiC) and 52/60 (dev scans).
  Gap placement aligned with the other voices' onsets is determined (one candidate) for 26/86 short voices (18 right) on
  OLiMPiC and 11/52 (5 right) on dev; several fit 41 / 17; none 19 / 24. Counting can flag, not repair.
- GPU 39 min this round (85 total), peak 2.1 GB.

#### 2026-12-13 03:45 ET addendum: after the stop rule (held-out renders and the scan check only; dev not looked at)

**"Tuplet invented" cause.** It is not a rare-class or penalty problem: 1,860 invented events sit in 26 of 521 held-out scores, and five scores hold 87%. Those scores print plain eighths beamed in threes. The reader writes them as hidden triplets (`eighth 3in2 ... tuplet:start tuplet:hidden`), because a plain beam of three looks exactly like a hidden triplet. The slip model saw only "beamed", not the beam's size.
- Fix: the label features "beamed in 3" and "beamed in 6+". Refit out/fit_v3 and out/fit_v3_noconf.
- Renders still pass:

  | Fit | Slope | ECE | Log-loss reduction |
  |---|---|---|---|
  | With confidence | 0.96 | 0.0002 | 38% |
  | No confidence | 0.92 | 0.0002 | 30% |

- "Tuplet invented" slope: 0.50 to 0.75 with confidence, 0.48 to 0.68 without. The rest is per-score: no per-event feature says which three-beamed scores the reader triplets.
- The scan tuplet-family slope (0.67 to 0.70) has the same cause. "Tuplet not marked" is 1,401 observed vs 1,788 expected, with 94% in 5 songs; one song expected 325 has 0, another expected 333 has 630. "Ratio other" is 399 observed in 6 songs. A song's reading habit is not visible to a per-event model; it belongs in a per-page or per-system latent.

**Stage-1 fixes found on the way:**
1. "Other" voices still mostly fill the bar. On held-out renders, 974 of 1,252 read voices in bars whose voice count differs, and 351 of 558 in systems whose bar count differs, sum to the bar. So "other" now splits 0.73 / 0.27 into "fills the bar" (rhythm prior over M) and "unrelated to M". Before, a right voice cost only log p_other under any wrong meter.
2. A bug in all stage-1 results up to checks_v4. The no-confidence model was applied with the confidence features switched on, so the "no read event" input was 0 instead of 1. That moved some slip logits by up to 0.7 nats, and it affected the 2026-12-13 dev run too. load_model now asserts the model has zero confidence weights and switches the features off.

**Evidence models compared on renders** (fit_v3_noconf; fixed/broken among systems today gets right):
- Systematic slips were built algorithmically (s1/systematic.py). The same slip is applied in every bar of the first voice of held-out scores, so an odd length repeats as on Op.38:
  - value doubled: 40 scores
  - value halved: 40 scores
  - dot dropped: 40 scores
  - hidden triplets over three-beamed eighths: 14 scores
- No held-out score shows Op.38's natural pattern often enough to test it alone.

| Evidence model | Natural, at 0 | Natural, at 0.95 | Dot dropped | Triplets invented | Value /2 | Value x2 |
|---|---|---|---|---|---|---|
| Independent bars | 37/21 | 27/12 | 9/5 | 25/1 | 9/6 | 115/3 |
| Repeated readings as copies (q = 0.286) | | 31/14 | 7/5 | 25/0 | 8/29 | 137/3 |
| Systematic slip per system (as built) | 32/757 | 25/542 | 5/26 | 13/7 | 2/32 | 145/4 |
| Systematic slip + repeats | 39/630 | 26/465 | 5/23 | 13/0 | 2/25 | 146/3 |
| Power 0.2 on the evidence (baseline) | 57/13 | 53/12 | 9/0 | 22/0 | 11/2 | 173/2 |

Systematic-set columns are at 0.95. The repeat row is from checks_v4, which still had the confidence mismatch and has no natural figure at threshold 0. Today gets 2,872 of 2,938 natural systems right.

- **Systematic slip per system, as built, fails.** The state is (meter, systematic slip type z). z is drawn per system from rho, the held-out share of systems with that slip in at least half the bars of one voice slot (0.02% to 0.8%). Under z, the slip's occurrence is waived in every bar. Most breaks are 4 to 7/2 (358) and 4 to 15/4 (58): under a free "note added" or value slip, every voice in every bar can lose a note. The shorter rhythm also has one unit fewer to pay for in the prior. Waiving a slip everywhere in the system is too permissive. A systematic slip must be tied to one voice slot and one rhythmic place (the same event in the same pattern), not offered to every voice.
- **Repeated readings as copies** fixes the repeated-ostinato case but makes the halved-value set worse (29 broken). It discounts the right voices' identical bars while the slipped voice, whose music varies, still counts in full.
- **Power 0.2** is a crude stand-in for correlation, not a model. It is the best here but still breaks 12 natural systems at 0.95. Its gain comes from letting the meter prior and today's per-system evidence weigh more.
- **Broken reaches 0 nowhere** on the natural renders. On the systematic sets it does only for power 0.2 (dot dropped, triplets invented) and the repeat variants (triplets invented).

**Next:**
1. A systematic slip tied to a voice slot and its position in the bar (one event per bar, the same place), fitted on held-out runs.
2. A page-level reading-habit latent for tuplets (like the group share θ) in place of per-event tuplet probabilities.
3. Then re-check the natural and systematic sets, requiring zero broken before any dev look. The dev question is with the user.

**Peak memory:** v3 fits 5.9 GB each (two in parallel); checks under 1 GB each (at most 20 at once, 1.5 GB caps).

#### 2026-12-13 04:40 ET addendum: systematic slip per voice slot, page tuplet habit (held-out renders only; no dev, smoke tests on held-out scores)

**Chain over segments.** Stage 1 now steps over segments: runs of bars of one meter, meaning a system cut at read signatures, since unprinted changes never happen in the labels (Q9). Before, it stepped over bars.

**Systematic slip per voice slot** (s1 code in arms_1213/; rho from held-out alignments).
- A slot (a system's voice at one staff place) may make one slip type at one onset in the bar, in at least 2 and at least half of its bars. Within a segment it is then paid once (rho of the type, spread evenly over the slot's onsets) instead of per bar.
- rho per slot: note added 0.26%, counting's hidden fill 0.21%, tuplet invented 0.20%, value x2 and /2 0.06% each, dot dropped 0.02%, dot added 0.01%.
- It still breaks more than it fixes on natural renders. Tying the slip to one slot and onset stopped the system-wide collapse (542 broken became 54) but not the effect: a wrong meter whose explanation is one repeated slip (005055: 4 read as 15/4 via a value slip in every bar) becomes cheaper too.

**Page tuplet habit** (a mixture over the page: whether its reading marks threes of eighths in beams of 3, 6, 9 or 12 as tuplets).
- Held-out scores: 2.9% read with the habit at rate 0.25 per three; the rest at 0.006. Score 016588 has 120 of 376 marked.
- The meter decides as required. In a compound bar a marked three fits only as the "tuplet invented" slip, whose rate the habit sets; in a simple bar it is the reading as is.
- It changes posteriors (2,889 of 2,938 records) but no system's decision on any set. The page evidence mostly favours "without", because every three read plain costs log(0.75) under the habit.

Fixed/broken among systems today gets right, at posterior 0.95 (natural renders: 2,872 of 2,938 right today):

| Model | Natural | Dot dropped | Triplets invented | Value /2 | Value x2 |
|---|---|---|---|---|---|
| Segments, independent voices (kept) | 39/18 | 9/7 | 25/1 | 10/4 | 131/5 |
| + systematic slip per slot | 40/54 | 9/9 | 25/1 | 9/8 | 187/6 |
| + page habit | 39/18 | 9/7 | 25/1 | 10/4 | 131/5 |
| + both | 40/54 | 9/9 | 25/1 | 9/8 | 187/6 |
| For reference: bars, independent (checks_v5) | 27/12 | 9/5 | 25/1 | 9/6 | 115/3 |
| For reference: bars, power 0.2 (checks_v5) | 53/12 | 9/0 | 22/0 | 11/2 | 173/2 |

At threshold 0 the kept model is natural 40/18, value /2 10/10 and value x2 144/5.

**No model reaches zero broken** on the natural plus synthetic sets at any threshold. I stopped there as instructed. Both arms were trimmed from page_posterior; the code that ran them is in arms_1213/. The trimmed code reproduces the kept row exactly (out/checks_v8).

**What the confidence bug did to the stage-1 dev result (dev not re-run).**
- That run used fit_v2_noconf with the confidence features switched on: the "no read event" input was 0 where the fit had 1, moving some slip logits by up to 0.7 nats.
- On held-out renders, fixing it (same bar chain, checks_v3 to v5) changed fixed/broken from 39/23 to 37/21 at threshold 0, and from 32/13 to 27/12 at 0.95. A small effect.
- The dev failure's main loss, Op.38 (3 read as 9/2 via "tuplet invented"), comes from the beam-of-threes habit. The bug did not cause it, and fit_v2 lacked the beam feature anyway.
- So the dev verdict (fail) very likely stands. Its exact figures are not those of the fixed code.

**Peak memory:** habit and slot estimates 1 to 2 GB; checks 0.82 GB each (at most 20 at once, 1.5 GB caps).

#### 2026-12-13 05:40 ET addendum: stages 1 and 2 together on held-out renders (signatures kept; no dev)

**Why.** The stage-1 render check took the opening signature out. With it gone, the chain had to tell "4 with a value slip in every bar" from "15/4" using the readings alone, which is nearly unidentifiable by construction, and that is the case that broke (005055). The printed signature separates the two, and it belongs to stage 2.

**Setup.**
- Signatures are kept as read and go through a fitted misread channel (s1/signature_channel.py, out/signature_channel.json):
  - Stage 0's held-out render reads, hidden second drawings left out: 32 misread of 3,479 read (clean 15 of 2,280; augmented 17 of 1,199), plus 4 invented.
  - Smoothed toward 1% with 100 signatures' weight, which gives an error of 0.92%.
  - A misread's length is drawn from the meter prior.
- Each score is cut into pages of 6 systems (an assumed page length; renders have none). Each later page starts from the meter posterior the page before ended on. Today carries the bar across pages, as seq_pages does.
- Every system is judged by the majority over its measures: today's bar (the read signature in force, else likely_bar) against the chain's.
- A new misread-signature set (s1/signature_misread.py) covers 40 scores (every 10th eligible one, deterministic). Their opening signature is misread with beats +1, beats -1, or the beat type halved or doubled; a printed C or cut C is never misread as digits. Every bar fills the printed meter, as in Heller p047.

**Result.** Fixed/broken systems against today (out/checks_v9; the trimmed code reproduces power 0.2 exactly in out/checks_v10). The last column is the lowest threshold at which no set breaks a system.

| Model | Natural (3,960 of 4,037 right today) | Dot dropped | Triplets invented | Value /2 | Value x2 | Misread signature (174 of 420 right today) | Threshold |
|---|---|---|---|---|---|---|---|
| Segments, independent voices + signature, at 0.95 | 43/38 | 0/8 | 0/0 | 1/7 | 1/36 | 226/4 | none |
| + power 0.2, at 0.95 | 36/1 | 0/0 | 0/0 | 0/0 | 0/0 | 223/0 | |
| + power 0.2, at 0.9999 | **27/0** | 0/0 | 0/0 | 0/0 | 0/0 | **200/0** | 0.9999 |

Power 0.2 at each threshold, natural and misread (the four slip sets are 0/0 from 0.8 up):

| Threshold | 0 | 0.5 | 0.8 | 0.9 | 0.95 | 0.99 | 0.995 | 0.999 | 0.9999 | 0.99999 | 0.999999 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Natural | 44/3 | 43/3 | 39/3 | 36/1 | 36/1 | 35/1 | 35/1 | 29/1 | 27/0 | 26/0 | 22/0 |
| Misread signature | 241/1 | 237/0 | 229/0 | 224/0 | 223/0 | 223/0 | 217/0 | 209/0 | 200/0 | 181/0 | 164/0 |

**Power 0.2 with threshold 0.9999 reaches zero broken on natural, the four slip sets and the misread set**, which meets the stop rule. With independent voices, every threshold breaks systems.

Caveats:
- The power and the threshold were both chosen on these sets.
- The slip model and the signature channel are in-sample here.
- The margin is thin: the one natural break left at 0.999 (011207/8, a bar of 2 read by the chain as 4) has posterior 0.99985.
- The slip sets mostly test "breaks nothing": with signatures kept, today is already right on nearly all of their systems.
- 46 misread-set systems stay wrong (for example 018125, a bar of 4 read as 5).

**Trim.** The power is now a constant (pages.py EVIDENCE_POWER = 0.2), and the --power option is gone. The arm code is in logs/*.bak_power_arm. renders_check.py now always runs stages 1 and 2 together, and the stage-1-only render check is in logs/*.bak_pre_stage12. renders_check2.py is superseded and kept as logs/renders_check2.py.bak_superseded.

**Dev.** Not touched. Stages 1 and 2 together were never run on dev; that needs the user.

**Peak memory:** about 0.80 GB per check (1.5 GB caps, 12 at once).

#### 2026-12-13 06:15 ET addendum: nested two-fold cross-fit (held-out renders, CPU; no dev)

**Why.** The 0.9999 result in the third addendum was in-sample on two counts. The slip model and signature channel were fitted on the same 521 scores they were checked on, and the power and threshold were picked by looking at all of them. No fresh unseen piano scores exist under stage 0's exclusions (all 523 are in the pool), so this cross-fit takes their place.

**Setup.**
- The 521 scores are split by score with a fixed seed (s1/halves.py, seed 20261213): A has 260 scores, B has 261.
- On each half:
  - Refit the slip model (fit_v3_noconf's recipe with FIT_UNITS; penalties chosen by 5-fold cross-validation within the half).
  - Refit the signature channel: A 18 misread, smoothed error 1.08%; B 14 misread, 0.78%.
  - Run the six checks at powers 1, 0.5 and 0.2.
  - Choose the setting on that half alone. Per power, the threshold is the lowest at which no set breaks a system. Among powers, the lowest such threshold wins; a tie goes to the most systems fixed, then to the power nearest 1.
- Then apply everything frozen to the other half.
- The synthetic sets are built as before, restricted to each half's scores.
- Code: run_crossfit.sh, s1/crossfit_report.py; outputs in out/crossfit/ (report.json, fit_A, fit_B).

**Chosen settings.**
- On A: power 0.2, threshold 0.9. Powers 1 and 0.5 break systems at every threshold.
- On B: power 0.2, threshold 0.9999. Same for powers 1 and 0.5.

**Held-out halves.** Each cell is systems fixed / broken against today, at the threshold chosen on the other half:

| Direction | Natural | Dot dropped | Triplets invented | Value /2 | Value x2 | Misread signature |
|---|---|---|---|---|---|---|
| Chosen on A (0.2, 0.9), judged on B | 17/**1** (1,880 of 1,914 right today) | 0/0 | 0/0 | 0/0 | 0/0 | 115/0 (75 of 202 right today) |
| Chosen on B (0.2, 0.9999), judged on A | 13/0 (2,080 of 2,123 right today) | 0/0 | 0/0 | 0/0 | 0/0 | 91/0 (99 of 218 right today) |

Curves for power 0.2 on the held-out half (natural; misread):

| Threshold | 0 | 0.5 | 0.8 | 0.9 | 0.95 | 0.99 | 0.995 | 0.999 | 0.9999 | 0.99999 | 0.999999 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| On B (fit A): natural | 18/3 | 18/3 | 18/2 | 17/1 | 17/1 | 17/1 | 17/1 | 15/1 | 14/0 | 14/0 | 14/0 |
| On B (fit A): misread | 125/0 | 124/0 | 118/0 | 115/0 | 114/0 | 113/0 | 112/0 | 109/0 | 107/0 | 96/0 | 87/0 |
| On A (fit B): natural | 26/2 | 25/2 | 20/1 | 19/0 | 18/0 | 18/0 | 17/0 | 14/0 | 13/0 | 12/0 | 12/0 |
| On A (fit B): misread | 116/1 | 114/0 | 110/0 | 110/0 | 110/0 | 109/0 | 104/0 | 99/0 | 91/0 | 80/0 | 72/0 |

On A at threshold 0, value /2 is 0/6; every other slip-set cell is 0/0.

**Verdict.**
- Power 0.2 is chosen on both halves.
- Zero broken holds on the held-out half in one direction of two. Chosen on B and judged on A: zero broken. Chosen on A (threshold 0.9) and judged on B: one break.
- That break is 011207/8, the same system that set 0.9999 on the full data. Its posterior is 0.99983 under fit A and 0.99987 under fit B.
- The score prints 2/4 at measure 3 of system 8 and never prints a return to 4, yet the label's later systems fill 4. The chain reads the three 2/4 bars as a misread signature inside 4, not as two changes, one of them unprinted (which the chain's EPSILON prior makes rare).
- So the threshold is set by one score, and the in-sample 0.9999 does not generalise cleanly to a half that lacks that score: half A's own threshold came out at 0.9.
- At 0.9999, both held-out halves would have zero broken (B: 14/0 natural, 107/0 misread; A: 13/0, 91/0). That is a reading of the curves, not a selection made on held-out data.

**Time and peak memory:** fits took 6.2 to 6.6 min each and peaked at 3.6 to 3.7 GB (8 GB cap). Checks about 0.80 GB each (1.5 GB caps, 16 at once).

#### 2026-12-13 06:50 ET addendum: gap-left-out slip and stage 3 (held-out renders, CPU, cross-fit; no dev)

**Gap left out** (slipmodel.GapSlip, s3/gap_fit.py, s3/timing.py).
- The slip: the reader writes a voice's drawn events without the invisible time between two of them, so every later note moves earlier (other-staff review 6.9-6.10).
- How it is fitted: on each half's held-out render reads (clean and augmented), with voices paired by order. Onsets count from each voice's own start. A read backup is one fixed length, so a slip in the voice before it moves where the next voice starts.
- Rates, all held-out scores:
  - label voices with such a gap: 137 of 66,381 (0.21%);
  - left out: 10 of 37 single-gap voices whose drawn rhythms the reading has, smoothed to 0.28 (A 0.20, B 0.38);
  - notes after a true gap that all start on another voice's onset: 82 of 110, smoothed to 0.74.
- PDMX held-out renders hold too few mid-bar gaps to fit more than rates.
- In the channel it is one more explanation of a short voice. Each place after a drawn event is a candidate, with GapSlip.aligned shared among the aligned places.
- It was never the likeliest rhythm on any voice-bar of any set. The "partial voice" explanation is about 50 times likelier a priori than share × left out (4e-4), so a short voice is called partial and left as read.

**Stage 3** (s3/stage3.py, s3/stage3_report.py, run_stage3.sh; out/stage3/).
- Each voice's written rhythm is chosen by its posterior summed over the bar's meter posterior. This uses the stages 1+2 chain: signatures kept, pages of 6, power 0.2, and each half's fit.
- Candidates: the reading; one value or dot slip undone; invented tuplets undone; counting's fillings; the beam-group rule's groups; a gap put back. Non-writable explanations leave the voice as read.
- Judged per voice-bar against today (page rules, then counting without the reader's choice) on 7 sets: natural, 4 slip sets, misread signature, and hidden tuplets (all-hidden second drawings).
- The pass marks were fixed in the Solution Review before the run (06:20 ET).

**Result: stage 3 fails.** On both selection halves, no threshold meets marks 1 and 3, so no setting is chosen for either direction.

Fixed/broken on the selection half (natural):

| Threshold | 0.5 | 0.6 | 0.7 | 0.8 | 0.9 | 0.95 | 0.99 | 0.999 |
|---|---|---|---|---|---|---|---|---|
| A (fit A) | 99/61 | 97/60 | 95/53 | 94/55 | 92/58 | 92/61 | 91/66 | 88/72 |
| B (fit B) | 7/63 | 7/65 | 6/74 | 7/84 | 7/85 | 6/81 | 6/63 | 5/70 |

Other sets:
- The triplets-invented set breaks 20-26 (A) and 69-136 (B) voice-bars, with none fixed.
- The hidden-tuplet set breaks 37-76 (A) and 27-54 (B).
- Value x2, value /2, dot dropped and misread signature are clean wins: for example value x2 221/0 at 0.5 on A, with breaks of 0-6.

For reference only (no threshold was chosen), the held-out halves at 0.7:

| | Natural | Hidden | Triplets invented | Value x2 | Value /2 | Dot dropped | Misread |
|---|---|---|---|---|---|---|---|
| Fit A, judged on B | 6/60 | 5/32 | 0/69 | 91/1 | 13/1 | 18/0 | 79/3 |
| Fit B, judged on A | 94/55 | 82/44 | 0/26 | 61/0 | 87/1 | 5/0 | 110/2 |

Fixes come from half A's scores whichever fit is used: they hold the counting-fillable voices.

Why it breaks:
- Today's rules fix voice-bars that stage 3 leaves as read. On A natural at 0.7, 29 of 53 breaks have the reading as the best rhythm, 24 of them where today added a correct tuplet, and 13 have a value-x2 explanation below the threshold.
- Today's WRONG_MARKS_CLEARED fixes the invented triplets; the slip model, which knows the reader invents them in three-beamed eighths, keeps the reading as likeliest.
- On B, fit B writes 21 wrong counting fillings on natural.
- In short, the slip model's posterior prefers the reading over the rules' repairs too often to replace them.

Meter (mark 4, gap slip in the emission, each half's earlier threshold): fit A judged on B at 0.9 gives natural 17/1 (the same 011207/8); fit B judged on A at 0.9999 gives zero broken. Unchanged from the meter cross-fit.

**Cost and memory:** CPU 0.43-0.55 s per system (natural). Checks peaked at 0.89 GB (1.5 GB caps, 16 at once).

**Not tried (would need choosing again on a selection half):** stage 3 as an override of today's rules rather than a replacement (below the threshold, keep today's voice rather than the reading); the gap slip's prior against "partial".

#### 2026-12-13 07:20 ET addendum: stage 3 as an override of today, and why invented triplets are kept (held-out renders, CPU; no dev)

**Override rule** (s3/stage3_report.py; out/stage3_override/).
- Today's voice is the default, and it is a candidate too: its posterior is that of the candidate with its layout, or 0 if none has it.
- Stage 3 writes another rhythm only where that rhythm's posterior beats today's by the threshold. The other rhythm may be the reading itself, undoing today's repair.
- Pass marks, halves and selection rule are unchanged.

**Result: fails.**
- **Chosen on A: threshold 0.95.** Every mark holds on A: natural 82/6, hidden 76/6, triplets invented 0/0, misread 104/0.
- **Frozen on B, at 0.95:**

| Natural | Hidden | Triplets invented | Value x2 | Value /2 | Dot dropped | Misread |
|---|---|---|---|---|---|---|
| 4/4 | 3/2 | **0/15** | 1/0 | 0/0 | 0/0 | 79/1 |

- On B, marks 1 and 2 fail. Mark 3 holds: right 3,915 against today's 3,914, and wrong fillings 15 against 19.
- The 15 triplets-invented breaks are today's cleared marks overridden back to the reading ("note dropped" is its likeliest explanation).
- **Chosen on B: none.** Every threshold breaks at least a third as many as it fixes on some set, for example natural 2/2 at 0.99 and 0/1 at 0.999.
- Today's voice is rarely missing from the candidates (5 of 18,355 natural voice-bars on B). It is missing on 74 misread-set voice-bars, where today's misread meter gives rhythms no candidate holds.
- Meter (mark 4) is unchanged: fit A judged on B at 0.9 gives natural 17/1; fit B judged on A gives 0 broken.

**Why the slip model keeps invented triplets** (s3/diag_invented.py, s3/diag_invented_terms.py; the replacement rule's 108 breaks on the triplets-invented set, fit B, judged on B).
- The plain-eighths candidate ("tuplet invented" undone) **is generated** in all 108 cases, and the meter path is the label's in all 108.
- The bars are compound, not simple: bar lengths 3 (6/8; 56 cases), 9/2 (9/8; 31), 6 (12/8; 13), 3/2 (7), 5/2 (1).
- Under the label's meter the plain candidate is the likeliest in 49 cases. In 59, "note dropped" beats it, with "partial" second.
- Example: held-out score 006442, system 0, bar 0, in 12/8. Twelve eighths read as four hidden 3in2 groups, total 4 against 6. Log probabilities, under fit B:

| Term | Plain candidate | Reading + note dropped | Reading as partial |
|---|---|---|---|
| Channel | -8.14 (reading's -5.35; invented slip and read event's background -2.79) | -5.35 | -5.35 |
| Prior | **-8.00** | **-0.87** | -0.87 |
| Other | -log F 0.12 | dropped note -4.98, -log F 0.12 | log P(partial) -3.73, -log S -1.78 |
| Total (before the voice's p_other) | about -16.0 | about -11.1 | about -11.7 |

- The prior decides it. The page's group share θ is the posterior mean given the tuplet groups the reader itself marked, and here the reader marked every beamed three, so **θ = 0.62**. Under that share, four triplet units cost -0.87 and twelve plain eighths cost -8.0. The invented marks vouch for themselves.
- The rhythm prior is also not conditioned on the meter: nothing says beamed threes are plain in 6/8, 9/8 or 12/8.
- A dropped half note fills the deficit for -4.98, without asking whether a half could sit in a run of beamed eighths.
- Pointed fixes, not tried (each needs choosing again on a selection half):
  - θ from groups that are evidence of hidden groups (not the reader's own marks, or marks discounted by the invented-tuplet rate);
  - a meter-conditioned prior on beamed threes;
  - a dropped note's prior conditioned on its neighbours.

**Cost and memory:** CPU 0.47-0.60 s per system. Peak at most 0.9 GB per check (1.5 GB caps).

### Addendum 2026-12-13 07:50 ET — three model fixes, override cross-fit re-run (out/stage3_fixed2/)

**Fixes, each fitted per cross-fit half**

- **θ from marks through the slip channel** (pages.page_group_share). Each marked run is either a true group or a "tuplet invented" slip, under the meter class's prior. θ is the beta-binomial posterior mean given the expected true groups, iterated to its fixed point by EM.
- **Rhythm prior per meter class.** rhythm_prior.py fits one bigram for simple and one for compound meters (meters.py). Priors are per half (out/crossfit/prior_{A,B}.json), which removes the leak across halves. Meter states carry the class. The signature channel is refitted by meter (out/crossfit/signature_channel_meter_{A,B}.json), with errors unchanged.
- **Dropped note's value from its neighbour.** s3/drop_fit.py fits P(value step | neighbour beamed) on single-drop alignments and writes fit_{A,B}/drops.json.

**Results.** Cells are fixed/broken.

| Direction | Threshold | Natural | Hidden | Triplets invented | Value x2 | Dot dropped | Misread |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A→B | 0.8 | 6/22 | 5/8 | 0/0 (was 0/15) | 46/0 | 10/0 | 79/1 |
| B | none | | | | | | |

- **Marks 1–3** fail on B. On the hidden set, wrong fillings fell from today's 21 to 5.
- **Mark 4 (meter)** now fails: A→B natural 17/4 (was 17/1); B→A natural 15/2 and misread 92/2 (was 0 broken).
- **Natural breaks** all keep the plain reading over today's right rhythm. 14 of the 22 drop counting's hidden-tuplet filling, and 14 come from two scores (016588, 016648).
- **Cost:** 0.26–0.74 CPU s per system.

## 2026-12-13 Stem-consistency pilot: training stems made to agree with label voices (negative)

**Question.** Does the reader misgroup partial-voice bars because training pictures draw stems that contradict the label's voices? This is the causal test from Problem Review 6.10/6.11.

**Arms.** Both fine-tune from runs/l_system_mix1207_100k/average_100000.pt with the woven recipe: 3,000 steps, lr 3e-5, warmup 400, seed 0, batch 10, height 512.

Both arms rebuild the same flagged scores in 20 rendered sets from frozen code. Rebuilding with today's code drifts 4-8% from the stored data, so the control is the plain rebuild, not the stored data.
- **stems:** in every flagged staff-bar, each pitched note gets an explicit stem: up for the lowest voice, down for the rest. Verovio draws it and the label writes it.
- **plain:** no change.

Scan and other non-rendered sources keep their picture and their label, left as is (OLiMPiC written, MuseScore, Smashcima, MusiCorpus, shared heads, beamed graces).

**Coverage and checks.**
- The rebuilt sets hold 62.5% of the mix-weighted flagged samples. Flagged samples are 5.7% of the mix.
- 14,342 labels change, in stem words only. 106 change otherwise, 78 of them lone-rest systems that dropped out.
- Residual flags in the stems arm are almost all on staves with 3+ voices.
- 40 crops checked by eye: every drawn stem matches its label.
- Confound: the shared-beams sets lose their same-direction two-voice pictures.

**Results.** Marks were fixed before training. Shown as averaged weights (raw weights).

| Mark | Result |
|---|---|
| 1. OLiMPiC dev partial-voice grouped otherwise (2/3 of plain, CI < 0) | 11.6% -> 11.1%, -0.6 pt [-1.9, +0.8] (raw -0.4 [-2.0, +1.1]): FAIL |
| 2. As-written redraws, fixed > broken (sign p < 0.05) | 0 fixed / 1 broken (raw 0/2): FAIL |
| 3. Whole-bar grouping within +0.5 pt | +0.17 pt (raw +0.16): PASS |
| 4. Dev pooled CI upper < +0.05 | +0.014 [-0.095, +0.115] (raw -0.025 [-0.183, +0.109]): FAIL, on CI width only |

Dev OMR-NED, plain -> stems:
- Polish: 2.776 -> 2.787.
- Spec 5: 3.183 -> 3.200.

Split by whether the label's stems disagree with its voices, grouped otherwise on OLiMPiC (default / plain / stems):
- Stems disagree: 22.2 / 20.3 / 21.1%.
- Stems agree: 6.6 / 8.1 / 7.0%.

**Conclusion.** Negative. Inconsistent training stems do not cause partial-voice misgrouping. The reader follows the stems drawn in the picture (6.10), and the dev cost lies in ambiguous prints and prints that disagree with gold (6.8). Do not adopt.

**Caveats.**
- Small dose: 3k steps, about 1.1k changed samples seen.
- OLiMPiC written itself is not covered.
- Single seed.
- Loader orders differ by one sample.

**Cost.** GPU 138 min. Peaks: training 9.5 GB, reads 2.0 GB, builds 2.3 GB.

**Files.** scratch/2026-12-13_stem_pilot/: judge_avg.txt, judge_raw.txt, diag.txt, compare_avg.txt, compare_raw.txt, check_arms.json, eye/.

### Addendum 2026-12-13 11:45 ET — mark 4 diagnosed; narrow stage 3 (out/stage3_narrow/)

**Mark 4: every break comes from three scores** (s1/diag_meter.py; ablations in out/mark4/).

- **011207/8:** the old break, an unprinted return to 4.
- **016648/18–23 (label 4, chain 6 or 15/4):** a reader failure. Chord tones were read as extra 16ths, so under 4 only hidden sextuplets explain the voices. The chain still picks 6 under every ablation: classless prior, all-521 prior, unigram dropped-note prior, naive θ.
- **016669/9–10 (6/8 read as 4):** the old pass was in-sample. The all-521 prior held this score's own 104 units of 4in3 quarters; half B holds none.

**Two modelling errors fixed.** Neither moves these breaks.

- A class's unigram now backs off to the pooled unigram (Witten-Bell), not to the floor.
- θ now weighs each mark through the voice's whole emission over the bar's meter posterior (EM from a p0 pass), not out of the bar's context.

Mark 4 after the fixes: A→B natural 17/6; B→A natural 15/2 and misread 92/2.

**Narrow rule, set in the doc before the run.** Stage 3 may override only to undo a value x2, value /2 or dot dropped slip where today added no tuplet, or where the chain's bar overrules today's at the half's frozen meter threshold. It never adds a tuplet.

**Override cross-fit.** Cells are fixed/broken on the held-out half.

| Rule, direction | Threshold | Natural | Hidden | Value x2 | Dot dropped | Misread | Marks 1/2/3 |
|---|---|---|---|---|---|---|---|
| All, A→B | 0.7 | 6/11 | 5/12 | 68/0 | 15/0 | 79/1 | fail/fail/fail |
| Narrow, A→B | 0.5 | 2/1 | 1/0 | 62/0 | 32/0 | 76/0 | fail/pass/pass |
| Either rule, B | none | | | | | | |

- **Narrow A→B:** the one break is 011207/0/1/1, a value /2 undone at p 0.79.
- **Narrow on B:** natural is 2/1 at every threshold; the break is 016648/22, through the wrong meter.
- **Cost:** 0.33–0.92 CPU s per system.

Correction (12:50 ET): 016648 is not a reader failure. Its label has hidden 16th triplets in 4/4, read as plain 16ths, which add up like 6/8 (Problem Review cause 1). On 011207/8, the bar's notes fill 4 quarters under a carried 2/4 signature, so the label may be stale.

### 2026-12-13 — Hidden-tuplet decider: beam rule re-measured with counting; a learned decider loses to today's rules

Solution Review: https://claude.ai/artifact/SHaH3mkkudgvg8ZAgtQZsv (child of the hidden-tuplet Problem Review,
https://claude.ai/artifact/2Z5gTvYS9jQE6vWCwZrCtB). Work in scratch/2026-12-13_tuplet_decider/. CPU only, no repo changes.

**Step 1: the beam-group page rule (PageRule.IMPLIED_TUPLETS) re-measured with counting on.**
Dev: the default dev reads (2026-12-08 new.E) replayed with the rule off and on, with counting and the reader's stored
choices (rule_ablation.py), scored with the headline scorer under score.lock (score_dev_arms.sh, dev_report.py).
The arms differ on 15 pages. 2 pages need a reader's choice the stored page never made (GPU) and are left out of
both arms: Op. 38 SIBLEY p020 (off arm only) and Heller p038. 17 on-arm pages differ from the stored new.E page through
code drift since 12-08; both arms run the same current code.

| Set | Rule off minus on (OMR-NED) | 95% range | Pages better / worse / same with the rule off |
|---|---|---|---|
| Polish (49) | +0.008 | [-0.014, +0.035] | 1 / 2 / 2 |
| Spec 5 (90) | -0.001 | [-0.007, +0.003] | 2 / 2 / 6 |
| Pooled | +0.003 | [-0.007, +0.017] | 3 / 4 / 8 |

Tuplet charges, rule off minus on (pooled page points): hidden extra -0.005, hidden missed +0.001, number shown vs
hidden -0.001, shown missed +0.006 (Polish 087), shown grouping +0.002.
Held-out renders (clean reads; render_ablation.py), tuplet voice-bars right with the rule on / off: A natural 269/263,
A hidden 260/247, B natural 296/294, B hidden 277/270. Bars without tuplets: off fixes 3 and breaks 0 (A), and changes
nothing (B). Verdict: keep the rule. It helps a little on renders and is a wash on dev.

**Step 2-3: the decider (decider.py, crossfit.py).**
Per voice-bar, the candidates are the reader's marked runs (cut at brackets), beam groups of 3/5/6 equal notes and
counting's runs. The options are every set of candidates that makes the voice add up, plus the reading as is. A
conditional logit over the options ranks them. Its features are the options' groups' features summed (meter, signature
printed, the reader's log-prob margin for the tuplet word, overfill, fillings, another voice filling the bar, beamed as
a unit, page evidence, today's rule verdicts) plus whether the option adds up, is the reading, clears or adds groups.
The pass marks were fixed in the review before any fit. The cross-fit fits on one half (clean and augmented looks, plus
half the OLiMPiC scans) and judges the other half's augmented look against today (page rules then counting, without the
reader's choice).

| Judged | Set | Tuplet voice-bars | Right today | Right decider | Fixed | Broken | No-tuplet voice-bars | Fixed | Broken |
|---|---|---|---|---|---|---|---|---|---|
| B | natural | 216 | 166 | 155 | 1 | 12 | 10,778 | 27 | 2 |
| B | hidden | 210 | 153 | 140 | 1 | 14 | 1,825 | 0 | 0 |
| B | triplets invented | 0 | - | - | 0 | 0 | 437 | 0 | 0 |
| B | scans | 277 | 260 | 154 | 0 | 106 | 2,663 | 0 | 0 |
| A | natural | 167 | 133 | 124 | 0 | 9 | 9,912 | 11 | 3 |
| A | hidden | 164 | 125 | 115 | 0 | 10 | 1,834 | 3 | 0 |
| A | triplets invented | 0 | - | - | 0 | 0 | 109 | 0 | 0 |
| A | scans | 184 | 122 | 120 | 18 | 20 | 2,811 | 0 | 0 |

It fails the pass marks on every set with enough changes. Scan sample 4985990 gives 105 of the 106 B scan breaks (2/4,
all triplet eighth chords; where no voice fills the bar, counting's single filling is right and the decider keeps the
reading). Candidate recall is 78-97%, so the candidate set is not the limit. There are too few hard cases: only 304-745
voice-bars per half have more than one option and a known right answer, and the two halves' weights disagree. Four
designs were tried in turn (per-group logistic with a bar search; plus a misfit rate; plus today's verdicts as
features; a voice-option conditional logit), all on the same pass marks; none passed (out/v2-v8, v8 = final code).

Reads: render and scan reads carry per-token log-probs and top-5 alternatives; the stored dev reads do not, so a dev
look would need a ~20 GPU min re-read with scores. Not run, and not recommended given the render result.
Peak memory: 4.4 GB (scoring), 1.7 GB (cross-fit).

## 2026-12-13 Mid-bar silence pilot: real training systems with a voice silent mid-bar (dose test fixed; OLiMPiC and dev unchanged)

**Question.** Do partial voices that fall silent mid-bar get miscounted because training almost never shows undrawn mid-bar time?
This is mechanism (b) in Problem Review 6.12.

**Count** (count_gaps.py). A mid-bar silence is a voice silent between two of its drawn events.

| Set | Staff-bars with a mid-bar silence | Silences per 100 bars |
|---|---|---|
| Dev gold P+V | 7.26% | 27.2 |
| Training, mix-weighted | 1.20% | 9.3 |
| Training without the shared-beams sets | 0.64% | 1.8 |
| OLiMPiC synthetic dev | 1.24% | 2.7 |

- Training's silences are 82% 16ths, which are the shared-beams sets' fillers.
- Silences of a quarter or longer: dev 2.7 per 100 bars, training 0.6.

**Arms.** Built by build_gap.py, modelled on build_woven.py, from the training scores (no benchmark pieces).
- gap: up to 6 systems per score that hold a mid-bar silence, drawn as written.
- plain: a same-score system with no mid-bar silence, closest in label length, same style.
- 1,716 matched pairs (fit_sets.py), each set about a fifth of the mix (repeat 38).
- The label keeps the score's own spelling: 64% hidden rests, 36% forwards.
- Fine-tune from runs/l_system_mix1207_100k/average_100000.pt: 3,000 steps, lr 3e-5, warmup 400, seed 0, frozen code tree.
- 40 crops checked by eye: 0 mismatches.

**Results.** Marks were fixed before training. Shown as averaged weights (raw weights).

| Mark | Result |
|---|---|
| 1. Dose test, bars right, gap - plain >= +15 pt, CI > 0 (480 bars each) | middle/1 31.7 -> 64.0% (+32.3, CI [+25.0, +40.0]); middle/2 61.5 -> 86.0% (+24.6) (raw +41.9, +39.0): PASS |
| 2. OLiMPiC partial-voice timing-only <= 2/3 of plain, CI < 0 | 9.78 -> 9.66% (raw 9.51 -> 9.00%): FAIL |
| 3. Whole-bar timing-only within +0.5 pt | -0.07 pt (raw +0.07): PASS |
| 4. Dev gap - plain <= +0.15 pooled and per set | Polish 2.834 -> 2.908 (+0.074); Spec 5 3.117 -> 3.185 (+0.068); pooled +0.071 [-0.062, +0.217]: PASS |

Raw dev: pooled +0.007, Polish -0.137, Spec 5 +0.151. Not clean: another agent edited repo reader files during the raw reads.

**Why marks 1 and 2 split.**
- OLiMPiC's 89 staff-bars that hold a mid-bar silence: drawn otherwise 64.0% -> 60.7%; timing-only 16.9% in both arms.
  - In the gap reading only 15 of the 89 are timing-only; 39 have notes that differ.
- Dev's 351 such staff-bars: drawn otherwise 67.0 -> 71.2% (CI [-1.8, +10.6]); timing-only about 6%.
- Mark 2 is mostly start/end partial voices (701 of 790), which the arm did not target.

**Conclusion.**
- The coverage gap is real and fixable: the dose test's mid-bar failure comes from training rarely showing undrawn mid-bar time.
- It is not what costs OMR-NED on OLiMPiC or dev, where those bars fail mostly for other reasons.
- Do not adopt as is.

**Caveats.**
- Single seed.
- The dose test is the arm's closest match, with quarter-note gaps in simple music.
- Two dev V reads took 18 and 15 min.

**Cost.** GPU 169 min. Peaks: training 8.7 GB, scoring 5.0 GB, build 3.1 GB.

**Files.** scratch/2026-12-13_gap_pilot/: count_gaps.txt, judge_avg.txt, judge_raw.txt, diag.txt, dev_gap*.txt, compare_*.txt, look/.

### Addendum 2026-12-13 15:20 ET: the dev look at stages 1+2 (user-approved, one look)

Settings were frozen before the run in the Solution Review (2026-12-13 13:35 ET): evidence power 0.2 and threshold
0.9999. The model, drops, gap, per-half prior and signature channel were all refit on all 521 held-out scores
(out/all521). The page carry runs only between following pages of the same source. Stage 3 is off. Output is
written by rewrite.py with stored reader choices replayed (no page needed the GPU), and scored with the headline
scorer under score.lock with 4 jobs. Result in out/dev12b (meter minus today, negative = better):

| Set | Pages changed | Mean | 95% CI |
|---|---|---|---|
| Polish | 2 | -0.082 | [-0.249, +0.003] |
| Spec 5 | 4 | -0.047 | [-0.108, -0.0005] |
| Pooled | 6 | **-0.064** | **[-0.168, -0.005]** |

**This passes the adoption rule:** the pooled CI excludes 0 and neither set is worse.

- **Systems changed:** 7 of 768 were replaced, 6 fixed and 1 broken. The broken one is Czerny p046 sys 5 (4 → 9/2), and it still scored -0.043.
- **Cause-1 pages:** the four the meter touched equal the oracle's gold-bar re-reads exactly.
  - Polish 096: -4.065
  - Heller p037: -1.846
  - Op.85 p002: -1.407
  - Op.38 p006: -0.897
- **Cause-1 pages left alone:**
  - Heller p038: the right bar scored p 0.50, so it was kept.
  - Op.85 p010: today's bar was already right.
- **Ceiling:** the meter takes 0.064 of the 0.065.
- **Hidden-tuplet charges:** "hidden tuplet missed" moved by -0.060 pooled. The other tuplet kinds moved by about 0.
- **Only page worse:** Polish 069, +0.047, the same as the oracle. The bar is right (13/8 → 3/2, gold). The reader's
  duration error in m.26-27 is re-spelled from an extra duration to a missing dot.

**A first run (out/dev12) had a bug in the writing arm and is superseded.** Systems the meter did not replace were written as
lists of nulls, which rewrite.py reads as "no bar", so they lost today's bars. That run gave pooled -0.004
[-0.094, +0.072], with Op.38 p006 at +4.31. The fix is a single null per system, meaning "today's bars"
(dev12.py, rewrite.py, pick_pages.py; backups in backups/2026-12-13/dev12_fix). No setting changed.

**Peak memory:** fit 6.0 GB, meter pass 334 MiB, scoring 2.8 GB.

### 2026-12-13 — counting++ (one probabilistic hidden-tuplet decision per voice-bar): Q1's ceiling 0.011 pooled, stopped at the gate

Solution Review: https://claude.ai/artifact/L8vkdr1SpwgpD4uimvSaFW (child of the hidden-tuplet Problem Review,
https://claude.ai/artifact/2Z5gTvYS9jQE6vWCwZrCtB; linked under causes 2, 3, 5, 6, 7). Work in scratch/2026-12-13_counting_pp/.
No repo changes. GPU 8.2 min under the shared lock (gpu_minutes.log, one 99 s run crashed on a sequence past the
decoder's 1,023 positions and was rerun). Peak memory 3.8 GB.

**Design under test (the user's, 2026-12-13):** per voice-bar, candidates from every hidden-tuplet step (reading as is,
counting's fillings, beam-group rule, the reader's hidden marks undone, value x2/÷2, dot +/-, today's output), scored by
the reader's teacher-forced likelihood of the whole system (the eye) + the meter model's bar + a small prior. Gate fixed
before any scoring: stop if Q1's ceiling on dev is under about 0.02 pooled.

**Today with the meter bar:** page rules, then counting with the reader's choice replayed from stored pages, the meter
model's bars (meter_stage1 dev12b/bars.json). In-scope hidden-tuplet cost (the Problem Review's per-edit dump, the
meter's 6 changed pages from its stage-1 arm, shown-vs-hidden numbers left out): **0.182 pooled** (Polish 0.060,
Spec 5 0.304); shown vs hidden 0.042 more.

**Q1 (dev_q1.py, tf_score.py, q1_report.py):** gold's rhythm transplanted onto each charged staff-bar's paired voices
(same events, rests in place, gold's pitch on half the notes), written in the reader's form, teacher-forced against
today on the system's crop (the height where the raw reading scores best).

| Charged staff-bars | Pooled |
|---|---|
| Gold transplantable by rhythm alone | 0.052 |
| … reader prefers gold over today (margin > 0) | **0.011** (6 bars) |
| … gold within 4 / 8 nats | 0.011 / 0.016 |
| No voice pairs with gold (voice or note counts differ) | 0.061 |
| Some voice unpaired, paired ones match gold | 0.059 |
| All paired and matching (alignment, respelling) | 0.010 |
| Past the decoder's 1,023 positions | 0.003 |

Examples: Polish 012 b5 (cause 3) gold +7.1 nats over counting's wrong single filling; Polish 093 b17 +12.3; Op. 53 FE
p007 b15-17 (cause 5, two-tone beams) gold 46-73 nats behind the 16ths the reader sees.

**Q2/Q3/Q6 (dev_cands.py, cand_report.py, q6_sweep.py; diagnostic, nothing fitted on dev):** 3,473 dev voice-bars
with something to decide, 37,689 candidates; 2,954 pair with gold (today right 2,825, wrong 129). Gold is a candidate
on 100 of the 129 (78%, 0.021 of their 0.042 points); sources proposing gold: value ÷2 34, value x2 30, counting 21,
dot + 17, undo 5, beam rule 3, dot - 2. Eye-only choice with a fit bonus B: B=0 fixes 4 / breaks 87; B=5 38/46;
B=10 56 (0.013 pooled) / 50; hard 64 (0.012) / 48. The raw reading is the reader's own greedy output, so pure
likelihood almost always keeps it; with the bar, breaks are 0.8-0.9 of fixes (the pass mark allows a third).
27 short and 3 overfull right voices do not end on the meter's bar (hard constraint breaks them).

**Q5:** 56 passes per system with candidates, about 210 passes/s, 1.3 GPU s per dev page (about 15% on a dev read).
**Q8:** the reader scores today's rhythm higher in its own form (brackets on counting's groups) on all 85 systems
where the forms differ, median +35 nats per system: candidates must all be in the reader's form, as the reader's choice
already does. Q4 (renders, scans) and Q7 (meter posterior: 38 of 768 systems under 0.9999) not run, by the gate.

**Verdict:** do not build counting++; keep today's rules with the meter bar. The remaining hidden-tuplet cost is mostly
upstream of any decision (voices or notes that do not pair with gold, 0.12 pooled; misreads the reader is sure of),
so the next lever is the reader. Side note: seq_pages.ReadersChoice has no guard for a sequence past the decoder's
1,023 positions (the reader's form of one Czerny p055 system is 1,064 tokens); unlikely in production, which adds words
to one voice of a raw reading.

Files: rhythm.py (a voice's rhythm read and written in the reader's form; test_rhythm.py round-trips all 8,987
modelled dev voices), candidates.py, gold_events.py (gold per voice, musicdiff venv), dev_today.py, dev_q1.py,
dev_cands.py, tf_score.py (GPU teacher forcing, dev crops cached in out/dev_crops), q1_report.py, cand_report.py,
q6_sweep.py, q6_ends.py, unpaired.py; out/q1_report.json, out/cand_report.json.

### 2026-12-13 — Partial-voice timing sizing: what mis-timed partial voices cost (CPU oracle, no fix)

Question: how many OMR-NED points the default reader loses because a voice silent for part of the bar is timed otherwise
than gold, per kind: late start, early end, mid-bar silence. Problem Review "the other staff misleads the reader", §6.13.

Method (scratch/2026-12-13_timing_sizing/: timing_fix.py, sizing.py):
- Inputs: the stored default dev reads (2026-12-08 new.E lmx.json) and the default reader's OLiMPiC synthetic dev reads.
- For each gold partial voice, take the reading's voice with the same drawn note groups. It is given gold's timing:
  hidden rests and forwards, start in the bar (backups rewritten, other voices unmoved), and drawn lengths.
- Pitches, marks, graces, voice numbers and other voices are untouched. Voices whose notes differ are left alone and counted.
- Pages are rebuilt as seq_pages writes them (page rules and counting, without the reader's choice). The base is rebuilt
  the same way: Polish 2.778 and Spec 5 3.321, against stored 2.82 and 3.32.
- Scored with the headline scorer (pinned, --whole-page-alignment, voicing, slurs by note, print fixes), paired page
  bootstrap.

| corrected | Polish | Spec 5 | pooled [95% CI] | pooled w/o largest page per set | voices corrected | bars P/V |
|---|---|---|---|---|---|---|
| start | −0.106 | −0.001 | −0.053 [−0.151, −0.001] | −0.006 | 64 | 30/30 |
| end | −0.004 | −0.005 | −0.004 [−0.022, +0.010] | +0.003 | 43 | 8/31 |
| middle | −0.088 | −0.023 | −0.056 [−0.150, −0.002] | −0.005 | 38 | 6/28 |
| all three | −0.107 | −0.014 | −0.060 [−0.163, +0.001] | −0.007 | 116 | 35/69 |
| all, onsets/silences only (drawn lengths as read) | −0.018 | −0.010 | −0.014 [−0.027, −0.003] | – | 88 | 28/50 |

- **Concentration.** The start/middle points are almost all on two pages: Polish 096 (12.19 → 7.62) and Spec 5 Czerny
  Op. 821 page 046 (−1.22). On both, a partial voice's hidden-tuplet notes are written as plain values (`forward` +
  quarters instead of a hidden triplet eighth + `quarter 3in2`). That is counting's ground, and the reader's choice was
  not in this rebuild.
- **Lengths.** 28 corrected voices had drawn lengths changed: 12 differ only in the tuplet ratio, 16 in the values.
- **Coverage on dev.** Of 1,228 gold partial voices:
  - 26% are already right;
  - 9% were corrected;
  - 31% are on a staff with the same notes but grouped into other voices (220 regrouped, 166 merged);
  - 33% are on a staff whose notes differ.
- **Dev partial staff-bars.** Drawn otherwise 52.9% → 48.1% (all); timing-only 8.5% → 5.0%.
- **OLiMPiC synthetic dev.** 966 partial voices: 55% already right, 10% corrected, 12% grouped otherwise, 23% notes differ.
  - Token SER: 5.796% → 5.780 (start), 5.732 (end), 5.714 (middle), 5.701 (all), 5.710 (all onsets).
  - Partial staff-bars drawn otherwise: 36.6% → 28.5% (all).
  - Timing-only: 14.2% → 10.3 / 10.6 / 9.9 / 6.3% (start / end / middle / all).
- **Oracle artifact.** One Spec 5 page (Mendelssohn Op. 19b, page 013) gets worse, by +0.44 to +1.15. The oracle keeps a
  grace note with its note, while gold writes it before a hidden rest.

Verdict:
- Mis-timing alone costs about 0.01 pooled on dev, spread over the three kinds; no kind deserves its own root-cause look.
- The larger apparent cost is hidden tuplets inside partial voices on two pages, which belongs to counting.
- Most partial voices are blocked earlier, by grouping (31%) or notes (33%).

CPU only, 16:10–18:02 ET. Peaks: rebuild 0.7 GB, scoring 4.7–5.2 GB.

### Addendum 2026-12-13 16:10 ET: landing stages 1+2 paused before any repo change (scoping)

The user approved landing the meter. I stopped before touching the repo because making the fit reproducible from a
fresh clone hits a design question. The fit's inputs are GPU reads (stage 0: scratch/2026-12-12_stage0_slips) of
held-out renders:
- **Augmented reads are a budget cut.** Clean reads cover all 521 drawn scores (8 shards, 4,446 crops). Augmented
  reads cover only shards 0–4 of 8 (2,780 crops), because the GPU step limit stopped the rest. Reproducing dev12b's
  parameters exactly means encoding that cut. Reading all 8 shards gives different parameters, which dev has not seen.
- **The render layout is drawn from dev measurements in other scratch folders.** These are 2026-12-11_render_vs_scan's
  render_pages P.json/V.json (bars per system and scan widths) and stage 0's dev_aspects.json (crop aspect ratios
  from 2026-12-10_pr_repetition/dev_all).
- **Size of the port:**
  - pool, draw, read, slip fit, drop fit, gap fit, rhythm prior, signature channel and the chain/page model: about
    2,500 lines out of scratch.
  - Proving that the same parameters come back costs about 90 GPU minutes plus a few CPU hours.
  - bf16 GPU reads may not repeat bit for bit on another GPU.
- **The fitted parameters are small:** about 60 KB (model.npz, background/drops/gap json, prior.json, signature
  channel).

Options went back to the coordinator. Nothing in the repo was changed.

### Addendum 2026-12-13 20:20 ET: option 2 (full-data refit) passed; the meter model is landed (uncommitted)

**The refit.** I read augmented shards 5–7 with the same reader and code (3 GPU minutes, peak 3.3 GB). I refit on all
8 clean and 8 augmented shards of all 521 scores with the frozen settings (power 0.2, threshold 0.9999, stage 3 off).
The refit is out/all8; the fit peaked at 7.1 GB.
- prior.json is byte-identical. The signature error moved from 0.00922 to 0.00952.
- 0.9999 is still the lowest threshold with 0 systems broken on the renders (29 fixed), so nothing needed re-tuning.

**The dev check (out/dev_all8).** It ran exactly as dev12b, with the single-null path, after a pre-run statement in
the Solution Review.
- It replaced the same 7 systems, and every page scored the same as dev12b:
  - pooled -0.064 [-0.168, -0.005]
  - Polish -0.082 [-0.249, +0.003]
  - Spec 5 -0.047 [-0.108, -0.0005]
  - per page: P 069 +0.047, P 096 -4.065, Czerny p046 -0.043, Op.38 p006 -0.897, Op.85 p002 -1.407, Heller p037 -1.846
- The only other change across all 768 systems: a kept chain on Czerny p025 systems 0–1 moved from 3 to 15/4 (still
  kept). It passed the adoption rule.

**Landing.**
- `train.sh` → `scripts/fit_meter.sh`:
  - eval/meter_renders.py draws (seeded) into $NW_DATA/meter_renders.
  - eval/meter_reads.py reads 8+8 shards on the GPU (cached greedy decoding, bf16; train/seq/cached_greedy.py).
  - `python -m seq.meter_model.fit` fits into $NW_RUNS/$NW_SEQ_RUN/meter.
- eval/meter_render_layout.json holds the dev layout inputs, with derivation notes.
- The runtime is train/seq/meter_model/page.py (PagesInOrder, page_decision). It is wired into eval/seq_pages.py
  transcribe_pages and transcribe_score as a plain `meter_bars` argument down to counting (lmx_tuplets.bars_in_force).
  - The default is `--meter` beside the checkpoint; `--no-meter` turns it off.
  - The summary line reads "meter: N systems replaced, M kept below the threshold, K pages failed". A failed page
    prints a LOUD line.
- The parameters (76 KB) are committed in train/seq/meter_model/params/l_system_mix1207_100k/, with a README noting
  that bf16 reads can differ between GPUs.

**Reproduction.** The whole landed chain (draw → reads → fit) was run in scratch/2026-12-13_land_meter. Replaying the
stored dev readings through the landed runtime with its parameters gave the same 7 systems replaced, and 6 of 6
changed pages byte-identical to out/dev_all8. The same holds with the scratch parameters and with the landed fit on
the scratch reads.
- A redraw is byte-identical (114/114 files).
- Against stage 0's draw, 239 of 13,338 files differ, all from today's committed arc-labelling builder changes.

**Peak memory:** reads 3.0–3.3 GB, fit 6.6–7.1 GB, draw under a 6 GB cap, dev replay 330 MiB.

**Tests:** train 688 OK (test_meter_model 11 and test_cached_greedy 2 among them), eval 182 (.venv) + 125
(.venv-musicdiff) OK.

Committed as 450db04 (2026-12-13 ~20:25 ET).

## 2026-12-13 Problem Review: dev error on clean renders, by root cause (conditions, not symptoms)

**Question.** On clean renders of dev gold, the reader pipeline loses 1.60 OMR-NED per page (95 faithful pages), against 0.55 per training-style crop. Which conditions on the page produce the reader's first mistakes, and is the pipeline (crop, page rules) to blame?

**Method.**
- **First mistakes.** A guided greedy decode on each system's pipeline crop forces the likeliest gold-consistent word wherever the reader would leave gold (the first-mistake acceptor), so every forced place is a first mistake in right context. Knock-on bars go to the nearest earlier forced place.
- **Weights.** Every headline charge is placed on a gold bar; the placed charges add up to the headline. What the label itself is charged there is subtracted (the render/gold artifact).
- **Classes.** Ordered written rules (classes.py) name each first mistake by its condition. A mistake with no condition is "unknown cause - symptom X".
- **Confirmation.** Edit tests on 45 pages (hidden rests drawn; one voice per staff; a placebo re-render). Pipeline arms: P, P-R, G (gold-cut crops), G+R. Undo per class. Label counts against training. A density split.
- **Renders.** The old renders were used, so slurs across system breaks (0.027) are left out of the class rows.

**Results** (pooled, CI = page bootstrap within each set; total 1.572 + 0.027 = 1.599):

| Root cause (condition) | Polish | Spec 5 | Pooled [95% CI] | Share | Undo check | Status | Symptoms of its first mistakes | Explains most of (share of kind) |
|---|---|---|---|---|---|---|---|---|
| partial voices (invisible gaps) | 0.273 | 0.563 | 0.418 [0.218, 0.666] | 27% | 0.403 [0.208, 0.675] | partly confirmed (edit test) | voice split 0.335, rest 0.030, voice left out 0.028, voice timing (gap) 0.017, mark 0.006 | voice 59%, rest missed/extra 47%, space 45% |
| voices on a staff | 0.415 | 0.230 | 0.323 [0.183, 0.484] | 21% | 0.321 [0.181, 0.497] | confirmed (edit test) | duration 0.155, voice split 0.102, chord note 0.023, pitch 0.021, mark 0.012, voice left out 0.004, rest 0.004 | chord note 59%, shown tuplet missed 49%, beam 41% |
| render/gold artifact | 0.158 | 0.305 | 0.232 [0.150, 0.322] | 15% |  | measured (label floor) |  | duration 71%, tie 59%, clef/key/time/ottava/other 52% |
| unknown cause - symptom pitch | 0.068 | 0.157 | 0.112 [0.027, 0.219] | 7% |  | unknown | pitch 0.112 | hidden tuplet missed 15%, note missed/extra 13%, beam 13% |
| notes between the staves | 0.111 | 0.105 | 0.108 [0.026, 0.220] | 7% | 0.103 [0.023, 0.211] | by eye | staff 0.108 | bar missed/extra 48%, rest missed/extra 27% |
| unknown cause - symptom marks in right bars | 0.102 | 0.097 | 0.100 [0.077, 0.124] | 6% |  | unknown |  | articulation 43%, slur 36%, tie 21% |
| grace notes | 0.046 | 0.124 | 0.085 [0.015, 0.197] | 5% | 0.080 [0.012, 0.183] | by eye | grace 0.069, voice split 0.008, pitch 0.008 | grace note missed/extra 73%, beam 15%, shown tuplet missed 12% |
| clef change in the bar | 0.063 | 0.044 | 0.054 [0.008, 0.113] | 3% |  | by eye | pitch 0.054 | space 11% |
| unknown cause - symptom staff | 0.042 | 0.020 | 0.031 [0.005, 0.065] | 2% |  | unknown | staff 0.031 | rest missed/extra 11% |
| unknown cause - symptom bar lost (system read with another bar count) | 0.033 | 0.025 | 0.029 [0.000, 0.072] | 2% |  | unknown |  | bar missed/extra 35% |
| unknown cause - wrong only after counting or page rules | 0.000 | 0.057 | 0.028 [0.001, 0.064] | 2% |  | unknown |  0.028 |  |
| unknown cause - symptom tuplet ratio | 0.040 | 0.000 | 0.020 [0.000, 0.060] | 1% |  | unknown | tuplet ratio 0.020 | hidden tuplet extra 32% |
| empty staff (nothing drawn) | 0.023 | 0.000 | 0.012 [0.000, 0.033] | 1% |  | by eye | rest 0.012 |  |
| hidden tuplet numbers | 0.007 | 0.008 | 0.007 [0.000, 0.017] | 0% | 0.006 [0.000, 0.016] | by eye; prior review | tuplet ratio 0.007 |  |
| ottava sign | 0.000 | 0.007 | 0.004 [0.000, 0.011] | 0% |  | by eye |  |  |
| unknown cause - symptom rest | 0.006 | 0.000 | 0.003 [0.000, 0.009] | 0% |  | unknown |  |  |
| unknown cause - symptom duration | 0.003 | 0.002 | 0.002 [0.000, 0.006] | 0% |  | unknown |  |  |
| tremolo | 0.000 | 0.005 | 0.002 [0.000, 0.007] | 0% |  | by eye |  |  |
| unknown cause - symptom voice split | 0.000 | 0.004 | 0.002 [0.000, 0.006] | 0% |  | unknown |  |  |
| unknown cause - symptom mark | 0.001 | 0.000 | 0.001 [0.000, 0.002] | 0% |  | unknown |  |  |
| unknown cause - symptom notes missed (bar ended) | 0.001 | 0.000 | 0.001 [0.000, 0.002] | 0% |  | unknown |  |  |
| slurs across a system break (left out: the old renders do not draw them) | | | 0.027 | | | measured | | |
| **total** | 1.392 | 1.753 | **1.572** + 0.027 = 1.599 headline | 100% | | | | |

**Edit tests** (class bars, all wrong before; bars right after):

| Arm | partial voices | voices on a staff | other wrong bars | controls |
|---|---|---|---|---|
| placebo re-render | 5% | 20% | 7% | 94% |
| hidden rests drawn | 30% | 16% | 26% | 95% |
| one voice per staff | 60% | 86% | 45% | 94% |

**Undo** (class bars replaced by the label, pages rebuilt with page rules; the rebuild alone reproduces the stored pages to -0.001):

| Undo: class bars replaced by the label (base minus undo) | Polish | Spec 5 | pooled [95%] |
|---|---|---|---|
| partial voices (invisible gaps) | 0.252 | 0.554 | 0.403 [0.208, 0.675] |
| voices on a staff | 0.414 | 0.228 | 0.321 [0.181, 0.497] |
| notes between the staves | 0.099 | 0.106 | 0.103 [0.023, 0.211] |
| grace notes | 0.044 | 0.116 | 0.080 [0.012, 0.183] |
| hidden tuplet numbers | 0.007 | 0.006 | 0.006 [0.000, 0.016] |
| every class | 1.085 | 1.251 | 1.168 [0.787, 1.582] |

**Pipeline vs reader.** The pipeline is not to blame.
- P 1.599, P-R 1.890, G (gold-cut crops) 2.009, G+R 1.664.
- Gold-cut crops are no better than the pipeline's: -0.118 [-0.327, +0.095] without rules. Bars right: Polish 648 against 648, Spec 5 1,421 against 1,410.
- The page rules and counting take off 0.291 [0.137, 0.473].
- So the gap from 0.55 per training crop to 1.60 per page is the dev music, not the crop or the page step.

**Findings.**
- **Voices on a staff** (two or more full voices) is a confirmed root cause: removing the second voice makes 86% of its bars right (placebo 20%, other wrong bars 45%). Drawing hidden rests does not help it.
- **Partial voices** (a voice with invisible gaps) is the largest class and is partly confirmed. Drawn rests fix 30% (placebo 5%, but other wrong bars 26%); one voice fixes 60%. The 37 bars still wrong with one voice sit on Mendelssohn Op.38 (the beamed cross-staff figure), Czerny and Musorgsky, and 21 of the 37 hold hidden tuplets.
- **Dense notes are not a cause on their own.** Single-voice bars stay at about 2% wrong at every density. Multi-voice bars get worse with more notes (9.6 / 13.8 / 30.3% by tercile), not with crowding (15.2 / 17.2 / 16.4% by notes per interline).
- **Training is thin where dev is thick.** Partial voices are in 2.1% of PDMX staff-bars and 8.3% of OLiMPiC, against 8.9% (Polish) and 11.7% (Spec 5) of dev. Two or more voices: 15.5% and 27.7% against 29.9% and 39.0%.
- **Small conditions:** notes between the staves, grace notes, clef change in the bar, empty staff, ottava sign, tremolo. All are by eye; the largest is about 0.11.
- **Unknown causes:** pitch 0.11; marks in right bars 0.10; staff 0.03; bar lost 0.03 (2 systems); wrong only after counting or page rules 0.03.
- **Timing of partial voices** is worth only about 0.014 (timing sizing). The lever is grouping.

**Recommendation.** Two child Problem Reviews: partial voices (sub-mechanisms: beamed cross-staff figures, interleaved voices, hidden tuplets inside a partial voice), and voices on a staff (training share against length reading in two voices).

**Cost.** GPU 56 min. Peak memory 4.9 GB (scoring, capped 8G); GPU steps 2.2 GB host; CPU analysis about 2.5 GB.

**Files.** scratch/2026-12-13_pr_render_root_causes/: doc.md and doc/index.html (the review), logs/analyze.log (all tables), logs/judge_edit.log, results.py, top_table.py, classes.py (class rules), gpu.py (guided decode), edit_render.py, look/fig/. Review: https://claude.ai/artifact/NmvbUPGnF2Lm1oqo6H1X4g

### 2026-12-13 22:40: engraving vs music, every charge kind undone on the scan and on a clean render (Problem Review; no training)

Times US Eastern. Work: scratch/2026-12-13_pr_engraving_vs_music/ (README.md, tables.md). Review:
https://claude.ai/artifact/2LFxBp1UsNYLLtju3CgQA6 (predecessor: the 2026-12-11 review, P55F1Si9nWgP4mEzR4oHeS).

**Looks.**
- scan: the stored default dev reads with today's counting (2026-12-08_sr_hidden_tuplets/out/start0_nc). They were not re-read,
  for the GPU budget. They lack only bd9c9c4, the slur-stop assembly fix (about 0.005 pooled).
- render: each page's gold, drawn as training draws and laid out as printed, at HEAD 0080f2a (slurs over a system break drawn).
  Read by today's seq_pages with the default reader, crop model, counting and the reader's choice, with --no-meter (the meter
  model landed at 20:19, after the first reads).
- Renderer fix (scratch only): gold_xml.py now sets the print fixes that change the drawing (whole_bar_rest, strong_accent,
  hide_accidental, slur) before drawing. The 37 faithful pages with such fixes were drawn and read again.
- Found by eye: Spec 5 BSG 008 drew gold's dotted-half rest where the print has a whole-bar rest. On the bars named by those
  fixes, the render was charged 0.136 against the scan's 0.093, mostly as duration.

**Method.**
- undo_kinds.py applies the scorer's own edit script, one charge kind at a time (23 kinds), to the reading's annotated score
  and rescores the page. Gain = headline score minus the undone score.
- Checks: arm none = score_dev's score and arm all = 0 on all 278 page reads (0 loud lines).
- Engraving = scan gain - render gain. Music = render gain. The interactions make the parts add up exactly to the scan total.
- 95% paired page bootstrap. Faithful pages = no cross-staff beam print fix (36 + 59, as on 12-11).

| Pages | | Polish | Spec 5 | pooled [95%] |
|---|---|---|---|---|
| faithful (36 + 59) | scan | 1.978 | 2.947 | 2.463 |
| | **music** (render) | 1.305 | 1.732 | **1.518** [1.112, 1.962], 62% |
| | **engraving** (scan - render) | 0.673 | 1.215 | **0.944** [0.548, 1.416], 38% |
| all (49 + 90) | scan | 2.783 | 3.270 | 3.027 |
| | music | 1.967 | 3.037 | 2.502 [1.978, 3.047] |
| | engraving | 0.816 | 0.234 | 0.525 [0.106, 0.940] |

**Engraving by kind** (faithful, pooled, clear of 0 unless marked):
- slur +0.150
- chord note +0.118 (Spec 5 +0.208, Polish +0.029)
- articulation +0.097
- pitch +0.073
- grace notes +0.070 (CI spans 0) and grace value/slash +0.046
- beam +0.051
- tuplet number shown vs hidden +0.036 and shown tuplet +0.021
- clef/key/time +0.021, other marks +0.019, ottava +0.017, expression +0.016
- interaction -0.026

These twelve kinds sum to 0.67. Notes, voices, hidden tuplets, bars, rests, durations and hidden rests: 1.21 on the scan,
0.99 on the render, every interval spanning 0.

**Changes from 12-11** (renders 1.60 -> 1.52 faithful): durations, rests and ties go from -0.038 to +0.034. That was the
render drawing gold, not the print. The rest is within 0.02 of 12-11's cause table.

**Reading.** About three fifths of the dev error is the music, read wrong on a clean drawing of the printed layout. The two
fifths that are engraving are marks and glyphs: slurs, chord heads, graces, articulations, fingering read as accidentals or
tuplet numbers, signs. The music review (scratch/2026-12-13_pr_render_root_causes) takes the render reads, the per-page
music table (music_per_page.csv) and the undo lines (out/undo/*.jsonl) from here.

**Cost.**
- GPU: 61 minutes (renders 13 + 35, re-reads 3 + 9, about 1 for a read stopped when the meter model was found on).
- Peak memory: 6.4 GB (undo of scan V), scoring 5.0 GB, reads 1.8 GB, renders 2.6 GB.

### 2026-12-13 23:10: the gold rulings of 2026-12-13 landed; both dev readings rescored

Times US Eastern, bars from 0 unless said. The user approved all 27 rulings of the doc "Gold rulings: pending questions
(dev pages)" at about 22:20. Work: scratch/2026-12-13_gold_rulings_apply/ (land.py made the edits; golddiff_trial.txt is
every parsed note, rest and slur that changed; sheets/ and row*.png render each ruled bar before and after beside the
print). No scorer change, no GPU. Uncommitted.

- **Gold.** Polish rebuilt into runs/analysis_2026-12-13/gold_rulings/gold_polish_print (scripts/score_dev.sh's new
  default; the 2026-12-11 build is reproduced byte for byte from the old overrides). 9 kern pages differ (018, 022, 055,
  057, 066, 070, 083, 087, 110); 026, 096 and 103 change through print fixes only. Spec 5 unchanged.
  - eval/polish_overrides.jsonl: 22 added, 15 removed. eval/polish_print_fixes.jsonl: 6 added.
  - A1-A4: 4 printed slurs added (A3 and A4 at the recommended ends).
  - B1, B3: one slur from the grace F4 to the next bar's B4; the short grace slur removed. Gold's B4 already closed an
    open slur from an earlier C5 half (022 b12, 055 b1), which the doc did not see; a second stop keeps that pairing as it
    was, so no unruled slur moves.
  - B2, B4, B5, B7 (second only), B8: the grace slurs (earlier overrides of 2026-11-22) removed. B6, B9-B11, C4: no change.
  - C1, C2: grace slurs and the G5 start added. C3, the new convention (two arcs on a chord pair = two slurs, top to top
    and bottom to bottom): a second slur as a print fix in 018 b24, 026 b7, 096 b5 and b6, 103 b5.
  - D1-D8: the octave on one stem is one chord in the voice of the later stems-up quarters; the stems-down half alone in
    the other voice after a hidden quarter rest (D1: E2 with E4 and D#4). Three earlier overrides folded into the new lines
    (022 b7's hidden rest, 110 b7's two shown flats). D8: of the two printed arcs into the octave, D3-C#3 stays in kern and
    D2-C#2 becomes a print fix (kern keeps one slur per chord), so both stay.
  - Parsed diff: only the ruled bars change (plus the D8 arc's start in 083 b19).
- **Scores** (same readings, today's scorer, page bootstrap, 10,000 draws):

| | gold before | gold now | change [95%] | pages better / worse |
|---|---|---|---|---|
| default (1207), Polish | 2.777 | 2.736 | -0.041 [-0.077, -0.013] | 11 / 1 |
| default (1207), Spec 5 | 3.312 | 3.312 | 0 | 0 / 0 |
| default (1207), pooled | 3.045 | 3.024 | -0.021 [-0.038, -0.007] | |
| meter model, Polish | 2.695 | 2.654 | -0.041 [-0.077, -0.013] | 11 / 1 |
| meter model, Spec 5 | 3.260 | 3.260 | 0 | 0 / 0 |
| meter model, pooled | 2.978 | 2.957 | -0.021 [-0.038, -0.007] | |

  The meter-model reading is the default's dev reads with the 6 pages the meter model changed
  (scratch/2026-12-12_meter_stage1/out/dev_all8/stage1). The one page worse is Polish 096 (+0.06): C3's second slur, which
  the readings do not write there.
- Each reader gains 0.021 pooled (0.041 Polish) from the gold alone; compare later runs only on this gold. The cases came
  from places where a reading disagreed with gold, so a drop was expected; it is not a reader gain.
- Before-gold scores here (default Polish 2.777) differ from the 2026-12-11 entry's 2.783 on the same gold (that entry
  scored another store of the default's reads, or the scorer has moved since; not checked). Both columns above are
  scored now, with the same code, so the change is the gold's alone.
- Peak memory 2.2 GB RSS (largest scoring process; 8 GB cap, 4 jobs, about 10 min a reading). Tests: test_gold_overrides
  and test_omr_ned, 109 OK.

### 2026-12-13 Problem Review: partial voices on clean renders (child of the clean-render root-cause review)

Doc: https://claude.ai/artifact/3VwognxLc9AHW6j6zNAYd6. Work: scratch/2026-12-13_pr_partial_voices. Code frozen at 450db04. Default reader, reads with `--no-meter`. Base: the parent's old renders; checked against the engraving-vs-music redraws (91/93 class bars still wrong there).

- **Class:** 93 bars, 0.418 pooled [0.224, 0.672]; Polish 0.273, Spec 5 0.563.
- **Ablation ("partial voices taken off"):** fixes 79/93 class bars, worth 0.369 of the 0.418. Comparisons:
  - placebo re-render: 5/92;
  - wrong bars on the same pages with no partial voice: 2/30;
  - right bars on the same pages that stay right: 495/505.
- **Causes, by first matching condition (pooled):**
  - a figure across the staves written as two partial voices that take turns: 0.123. Ablation confirms partial voices; why is unknown. Rests drawn fix 3/22, one voice 4/22.
  - a late start beside a full voice: 0.096. Confirmed: one voice fixes 20/21, rests drawn 11/21.
  - a partial voice in a bar with hidden tuplets: 0.090. Showing the tuplet numbers fixes 1/19, so the tuplets are not the cause.
  - one line written as two voices on one staff: 0.065, all on Czerny p046.
  - an early end beside a full voice: 0.033. One voice fixes 11/13, rests drawn 1/13.
  - a mid-bar gap: 0.009.
- **Scarcity is not the main cause.** Partial-voice bars are about 4× as error-prone as other multi-voice bars in every source:

  | Bars wrong | held-out PDMX (in-distribution) | OLiMPiC synthetic dev | dev clean |
  |---|---|---|---|
  | with a partial voice | 70% | 47% | 44% |
  | 2+ voices, none partial | 17% | 11% | 11% |

- **GPU:** 21 minutes. **Peak memory:** 2.6 GB (render).

### 2026-12-14 Why partial-voice bars are 70% wrong in-distribution (held-out PDMX): follow-up to the partial-voices review

Doc: https://claude.ai/artifact/3VwognxLc9AHW6j6zNAYd6, section 5. Work: scratch/2026-12-14_partial_voice_mechanism. Frozen code 450db04, default reader. Held-out reads are greedy, clean look, with no counting or page rules. The base is 544 held-out PDMX partial-voice bars, 381 of them wrong.

**The judge and the steps after the reader are not the cause.**
- The acceptor forgives the label's spelling choices:
  - voice order swapped: 569/574 accepted;
  - hidden rest ↔ forward: 313/313 and 319/321;
  - trailing gap dropped: 319/321.
- Nothing after the reader mangles partial voices (dev clean):
  - the rules turn 0 right bars wrong and fix 17;
  - gold's own export costs 0.011 page-points per partial bar against 0.010 for other bars.

**Training spelling.** Invisible voice openings are 0.6% of voices in PDMX xs_rests and 3.5% in OLiMPiC written_v2. Drawn-rest openings are 10.6% and 12.1%.

**Failure mix differs from dev.** Held-out has fewer regroupings and more wrong or added pitches:

| Wrong bars | held-out PDMX | dev |
|---|---|---|
| other timing | 41% | 52% |
| notes left out | 22% | 20% |
| notes differ or added | 21% | 4% |
| regrouped | 8% | 22% |

- 3+ voices on a staff: 99% wrong, 24% of the failures. The reader can write 3 voices: it does on 290 of the 434 bars whose gold has 3 or more.

**Edit test on held-out.**
- The redraw is pixel-identical without an edit: 326/326 systems.
- Drawing every invisible stretch (678 hidden rests drawn, 460 forwards drawn as rests, 35 left LOUD) fixes **41/357** wrong partial bars and breaks 54/161 right ones.
- So invisibility, and with it the scarcity of invisible gaps, is not the in-distribution cause. On dev, the same edit fixed 11/21 late starts.

**Status: unknown cause, symptom other timing and notes left out**, concentrated in:
- 3+ voices on a staff;
- staggered entries (83% vs 62% wrong; correlation, held-out only);
- unisons.

**Next.**
- "Partial voices taken off" read: [see the doc's Updates].
- A proposed controlled test needs approval: fine-tune with PDMX partial-voice systems oversampled 4× against a plain fine-tune of the same length.

**Resources.** GPU: see the final report. Peak memory: 1.7 GB for the renders (memory.log).

**Update, 2026-12-14 01:30 ET: "partial voices taken off" on held-out.**
- Fixes 127/375 wrong partial-voice bars (34%). On dev the same edit fixed 79/93.
- Controls hold: 156/162 right partial bars and 636/654 bars without a partial voice stay right.
- Two thirds of the held-out bars stay wrong without the partial voice. The in-distribution 70% is mostly the dense polyphony these bars sit in.
- GPU total: 2 minutes.

## 2026-12-14 Problem Review: two or more full voices on a staff (child of the clean-render root-cause review)

Doc: https://claude.ai/artifact/VdQVFa26bqWjQUb3hiZ6Ly · folder scratch/2026-12-13_pr_multi_voice_staff/

**Question.** Why does the reader get lengths and voice grouping wrong on staves with 2+ full voices? The parent's class "voices on a staff" holds 0.323 of the 1.599 pooled OMR-NED on 95 faithful clean-render dev pages.

**Method.**
- The parent's guided first mistakes and per-bar points were used again; its 0.323 reproduces bar for bar.
- **Edit tests:** the gold was redrawn with one condition changed, read by l_system_mix1207_100k with crop_model_own (frozen 450db04, seq_pages `--no-meter`), and each bar judged against its own edited label. The arms:
  - null (same draws, no edit), the control;
  - apart (shared heads moved a third);
  - twovoices (each staff cut to two voices);
  - unbeam (beams off on multi-voice staves);
  - restfirst / restlater (one voice's note at an onset with different lengths drawn as a rest of the same length);
  - uncross (crossings moved apart by octaves).
- **Populations:** held-out PDMX (land_meter renders, 100k, greedy) and dev clean reads, judged by first mistake (mechanisms.py).

**Results** (pooled [95% page bootstrap], Polish / Spec 5):

| root cause | bars | pooled | P / V | status |
|---|---|---|---|---|
| capture: another voice's symbol at the same onset written into the voice being read (borrowed length 11, head 2, chord 1) | 14 | 0.105 [0.052, 0.165] | 0.158 / 0.051 | partly confirmed |
| three or more voices on the staff | 5 | 0.046 [0.000, 0.128] | 0.077 / 0.014 | partly confirmed (twovoices +26.2% [+11.9, +47.1] on all 3+ voice bars) |
| not the voice condition (16th stub in a triplet group; 15 32nds; other) | 13 | 0.103 | | by eye / unknown |
| two voices, mechanism not found | 12 | 0.032 [0.007, 0.068] | 0.039 / 0.025 | onevoice fixes; unknown |
| unsteady under re-rendering | 10 | 0.019 | | |
| shared notehead | 4 | 0.011 | | confirmed for these 4 |
| not tested | 4 | 0.007 | | |
| total | 62 | 0.323 [0.187, 0.483] | 0.415 / 0.230 | |

- **Borrowed lengths** (bars wrong in null): onevoice fixes 13/13; apart 0/12; unbeam 0/13; the other voice's note drawn as a rest 0/11; uncross 0/13.
  - In 5 of 13 bars the mistake *follows the edited symbol*: the reader writes the moved head, the rest, or the other voice's head into the voice being read. That is 10 of 15 edited readings of those bars.
  - Rejected as the condition: the beam, the shared head, and the other note itself.
- **Populations:**
  - A borrowed length is about 1% of eligible 2-voice bars: held-out 0.5%, dev 1.2%.
  - Bars where voices start notes of different lengths together are not wrong more often: 20.9% against 20.0% held-out, 17.8% against 17.4% dev.
  - About half of the first wrong pitches on 2-voice staves are another voice's head: held-out 181/376, dev 50/91. Misread heads are 19% and 3%.
- **3+ voices:** 81% wrong on held-out, 33/42 wrong on dev. In 58–64% of wrong bars the reader writes fewer voices than gold. When the first mistake is a pitch, it is another voice's head in 83/107 (held-out) and 24/25 (dev).
  - The training share (0.9–1.5%) is no lower than dev's.
  - Error does not move from 20k to 100k steps.
- **Crossing is ruled out:** uncross gives −5.8% [−17.6, +5.8] on crossing bars.
- **Chord or second voice:** merges happen only where voices start together with equal lengths (held-out 26/491 against 1/1963). This is an association, not an edit test.
- **Also ruled out:**
  - scarcity of training data;
  - the print-fix artifact (no duration bar in the class has a print fix);
  - beams: unbeam lowers bars where voices start notes of different lengths from 278/359 to 193/359 right.

**Next.** Run a Solution Review for voice assignment (capture), with 3+ voices folded in. First, one edit test with `<stem>` added to the gold, to see whether stem direction alone keeps the voices apart. No data pilot: more multi-voice data, 4x weighting, beam fixes and shared-head fixes are all ruled out.

GPU 71 min (53 + 18 in the deep dive). Peak memory 5.3 GB (dose read; renders 2.6 GB, reads 1.9 GB).

## 2026-12-14 Partial-voice pilot: partial-voice systems drawn 4× as often (single seed; fails)

Approved by the user on 2026-12-14 at about 01:45 ET. The design and pass marks were written before training: Problem Review "partial voices", section 6. Folder: scratch/2026-12-14_partial_voice_pilot.

- **Arm (partial4x).** The plain fine-tune recipe exactly:
  - frozen code scratch/2026-12-13_stem_pilot/code/train, with the hash check passed;
  - init l_system_mix1207_100k; 3,000 steps, lr 3e-5, batch 10, seed 0;
  - the same sets in the same order;
  - plus one pool set (weight 3) per PDMX-drawn set, listing the 23,867 training samples with a partial-voice bar.

  The pool was built by build_pool.py, which is deterministic. It holds 0 held-out-score samples; 72 dev-work samples were left out. No new renders and no label changes. I checked 20 seeded pool crops by eye and all matched their labels.
- **Controls.** The stem pilot's runs/plain (seed 0) and the slur pilots' runs/plain_s1 (seed 1).
- **Held-out reads.** 326 systems with partial bars plus 400 seeded multi-voice systems, read greedy with the clean look (meter_reads.py, frozen 450db04).

| held-out wrong rate | arm | plain | plain_s1 |
|---|---|---|---|
| partial-voice bars (574) | 69.3% | 69.2% | 71.4% |
| common base (527, as the review's 544) | 67.0% | 67.2% | 68.9% |
| multi-voice bars without a partial voice (1,437) | 19.3% | 19.6% | 20.0% |
| unison (159) / late start (322) / turns (81) / 3+ voices (97) | 75.5 / 80.1 / 91.4 / 99.0% | 73.0 / 80.1 / 91.4 / 99.0% | 76.1 / 82.6 / 93.8 / 99.0% |

- **(a) FAIL:** +0.2 pt, where a fall of more than 5 pt and more than the 2.3-pt seed spread was required.
- **(b) PASS:** −0.2 pt against a 0.4-pt spread.
- **(c) PASS:** dev pooled arm − plain = +0.019 [−0.127, +0.167].
  - Read with the slur pilots' reader_frozen and dev.sh; scored on the pinned 12-11 gold (2026-12-11_sr_skipped_bars) with print fixes.
  - Arm: Polish 2.810, Spec 5 3.187. Plain: 2.776, 3.183.
- **Dev class (93 bars):** the arm reads 1 right, plain 0.

**Verdict.** Exposure is not the lever for partial-voice bars. The arm moves reads about as much as a seed change, but not these bars. Do not oversample further. The condition to change is in the drawing or the target (review sections 5.3–5.5).

**Cost.** 49 GPU minutes. Peak memory 8.3 GB (training).

### 2026-12-14: Pitch errors by root cause (Problem Review, no training)

Doc: https://claude.ai/artifact/7AiHuVoUR7BBFLAWF7bCcb. Folder scratch/2026-12-14_pr_pitch/ (code frozen at f6bc9e4 in code/). Gold f6bc9e4 (Polish gold_rulings 2026-12-13, Spec 5 spec5_dev_gold). Scan reads: stored new.E (default reader, before the meter model, i.e. --no-meter). Render reads: engraving review's render.E (--no-meter). Scorer score_dev.sh (Voicing, whole-page alignment). 95 faithful pages.

- Pitch charge: scan 0.199 [0.150, 0.254] pooled of 2.464; render 0.134 [0.077, 0.204] of 1.526. Undo equals the per-edit sum (0.199 vs 0.200).
- By axis, scan / render: grouping (mis-paired notes charged as pitch) 0.055 / 0.069; state (clef, ottava; no key errors) 0.012 / 0.036; name 0.046 / 0.016; accidental 0.087 / 0.012.
- Scan print look: 82% of the scan's pitch charge (0.164) is on heads the clean render of the same gold, same layout, reads right (look_split.py). A sign read as another (26 of 37 a natural as a sharp) 0.040, one step off 0.038. Synthetic repro failed: a third of the resolution + blur, and the same with ink spread, kept 78/82 and 79/82 target heads right. So the mechanism is not resolution, blur or ink spread; still unknown.
- Render: ottava not restated after a system break is a render artifact (0.033, 120 of 128 charges, heads read at the right sound). Mis-paired notes 0.069, in 2+ voice bars.
- Clef change inside a system: scan 0.010, render 0.003. Edit test (later clefs removed): 10/10 render heads right, placebo 1/10. Confirmed.
- Grace heads: scan rate 6.8% vs 1.0% (excess 0.017, part of the look); full-size graces fixed 2/8 render heads, placebo the same 2: no effect shown.
- Recommendation: one child review on the scan print look (0.164, mechanism unknown). No training pilot until the mechanism is found. Renderer should restate carried ottavas.
- GPU 11 min (646 s, 11 read steps), peak memory 6.8 GB (pitch_charges render V).

### Addendum 2026-12-14 ~04:00 ET: the stem cue, where capture happens, and partial voices as capture (doc section 11)

- **Stem arms** on the 20 pages holding the capture, "mechanism not found" and 3+ voice bars. Each writes an explicit `<stem>` on multi-voice staves:
  - samestem: all stems up;
  - flipstem: each voice reversed;
  - pitchstem: the highest voice up, the others down.
- **samestem** breaks 2-voice bars that read right: 214/284 → 131/284 (−29.2% [−43.7, −14.5]). It fixes 0 of 14 capture bars. **The reader uses stem direction to separate voices.**
- **The render artifact.** The gold has no `<stem>`, so the renders go by voice-number parity: odd voices up, even down.
  - In 70 of 263 multi-voice bars this draws the highest voice's stems down ("inverted").
  - The reader gets inverted bars right 40% of the time, against 83% for conventional ones.
  - **pitchstem** lifts inverted bars to 59% and leaves conventional ones at 83%. It is +6.7% [+2.2, +11.7] on bars where two voices start notes of different lengths, and +23.8% on other 2-voice bars.
  - pitchstem fixes 14 class bars: 0.061 pooled [0.024, 0.105].
  - 31 of the class's 62 bars are inverted (0.187 pooled), including all 5 bars with 3+ voices.
  - So part of "voices on a staff" on clean renders is a render/gold artifact. Clean renders should draw stems as the print does before more review work on them.
- **Not run:**
  - stems as the print draws them: there are no print stem data, and a detector would break the single-reader rule;
  - an exaggerated stem cue: Verovio has no MusicXML control for it;
  - crop occlusion: it needs each head's pixel position.
- **Capture position** (held-out PDMX at 100k, and dev):
  - Captures right after a backup: 18% and 11%, against chance rates of 15.6% and 14.4%.
  - 46% of held-out captures come before any backup.
  - At a shared onset, the captured head is the other voice's head nearest in pitch: 33/40 and 21/22.
  - So capture is not a token-format or backup problem.
- **Partial voices are mostly capture with a gap.**
  - In wrong held-out partial-voice bars, 49% of first mistakes are captures (dev 40%). In bars without a partial voice it is 28% (dev 20%).
  - 90 of the 169 held-out captures fall exactly where gold wants a hidden gap.
  - The shared-beams turn-taking labelling is rare among captures (6/322 held-out, 7/87 dev) and absent from the class.
- GPU 7 min this round, 78 min in total. Peak memory unchanged at 5.3 GB; renders 2.6 GB, reads 1.9 GB.

### Addendum 2026-12-14 ~04:40 ET: training stems, stem-fixed renders, capture on scans (review section 12)

Frozen code 450db04 (`code/`), `--no-meter`, default reader + crop model, the parent's pinned scorer. GPU 26 min (104 in total); peak memory 4.8 GB.
- **Training:** the voice-number default inverts only 2.4% of the 2+ voice staff-bars in 600 raw PDMX training scores. Most sources carry `<stem>`, and their own stems put the highest voice down in 14.1%. Per set, by the labels: 8–10% (pdmx/beams/round/marks_xs_rests, musescore), 12% (olimpic_written_v2), 17% (pdmx_shared_heads), 24% (pdmx_shared_beams_full), 29% (pdmx_cross_staff_rests). Labels agree with drawings. On held-out PDMX, inverted bars are wrong 48.1% vs 25.4%, with capture 19.5% vs 8.3%: the case is hard for the reader even in distribution.
- **Stem-fixed diagnostic renders** (stems by pitch, 95 faithful pages, paired with the same pages drawn with stems by voice number):

  | | was | stems by pitch |
  |---|---|---|
  | render total | 1.518 | 1.400 (paired +0.118 [−0.180, +0.361]; one Czerny page +10.8; ~0.21 without it) |
  | engraving / music split | 0.944 / 1.518 | 1.063 / 1.400 |
  | "voices on a staff" class | 0.336 | 0.175 [0.083, 0.300] |
  | its capture row | 0.103 | 0.051 |

- **Capture on scans:** 8.9% of 2+ voice bars [5.7, 12.7] (render 6.6%, stem-fixed render 4.8%). A by-eye sheet of 20 scan capture bars: all 20 print conventional stems. Capture survives conventional stems and is a real scan failure.

### 2026-12-14: Pitch misreads on scans that a clean drawing reads right (child Problem Review, no training)

Doc: https://claude.ai/artifact/DSzj4gSdJw5ZBY6bq6QMMp (child of https://claude.ai/artifact/7AiHuVoUR7BBFLAWF7bCcb). Folder scratch/2026-12-14_pr_scan_pitch/ (code frozen at f6bc9e4). Gold f6bc9e4; scan new.E reads (--no-meter); render.E; reads of edited pages with the default reader + crop_model_own, --no-meter. 30 test pages hold 0.133 of the 0.164.

- Method: page images edited and reread; each head judged by sounding pitch at its staff, bar and onset; every arm against a reread of the same page list (a Spec 5 page's reading depends on the page before it: 7 of 17 differ from the full-run reads; Polish identical).
- Sign beside the head (accidental zone): render zone pasted on scan fixed 11/15 targets; scan zone pasted on render broke 11/16 (10 as the scan read them); controls 69/73. Confirmed both ways. By eye: faint stroke-less naturals read as sharps (Polish 055/087/095/022/049), fingerings and marks beside heads (Spec 5 p195 '1' -> sharp), print conventions renders never draw (natural-flat pair, old double sharp, spaced double flat). Ruled out: thin strokes removed on the render (0/15), white paper (3/28).
- Head's own ink (one step off, 0.038): render head on scan fixed 13/21 (12/21 at the scan head's own height); scan head on render broke 6/21. Binarizing the page fixed 24/42 (controls -1.9%, naturals -17%); white paper only 8/44. Ruled out: head height, staff lines (regularised lines no gain), grey+blur render (0/44).
- Scan-only mis-pairing 0.031: 0.021 is gold's pitch read at its onset in another voice or chord (voice assignment).
- Recommendation: no further child review; Solution Review / pilot: print-like signs and heads in training (algorithmic), binarization probe.
- GPU 42.6 min (24 read steps), peak memory 1.8 GB.

### Addendum 2026-12-14 ~05:20 ET: what condition makes capture happen (review section 13)

`probe.py`: greedy reads at one crop setting (frozen 450db04, default reader, no reader's choice, rereads or page rules), plus a teacher-forced pass keeping top-5 log-probs. Arms are paired bar by bar with their control and a placebo. GPU 17 min (121 in total); peak 4.3 GB.
- **Resolution is not the cause.** At the default crop the model sees 16 px per interline (8 px per step). On 42 scan pages, capture is 16.4% (control), 16.1% (placebo, 2.10 padding), 15.7% (no padding, larger heads) and 18.2% (3.0, smaller heads; general damage: 46% of right bars turn wrong). Larger heads fix 12 of 124 capture bars, against 6 for the placebo. Held-out crops in training's tight format: 8.4% against 8.7%.
- **Context is not the cause.** Stem-fixed renders redrawn with at most 2 bars per system: capture 5.3% against 5.1%; 54 of 68 capture bars stay captured. Scans show no trend with system length either.
- **Captures are confident.** The margin of the read word over the best allowed word is under 0.5 nats in only 5–9% of captures, over 2 nats in 70–80%, and over 5 nats in 31–48%. This is at least as confident as other first mistakes. Right decisions: 91–97% over 5 nats.
- **Pitch distance.** On held-out PDMX, bars whose voices meet at a unison or second capture at 15.6% and 15.1%, against 6–9% for wider gaps. On scans: unison 12.2%, third 11.4%, wider 5–7%. Captured heads are mostly 1–3 steps away, with an octave peak.
- Reading: capture is a confident, learned voice assignment, more likely when voices are close. Next: label consistency of voice splits for such configurations, and voice order after `backup`.

### Addendum 2026-12-14 ~05:50 ET: is capture a learned label convention? (review section 14)

`voice_conventions.py`, CPU only (no GPU). At each staff-onset with 2+ heads: the drawn configuration (relative pitches, stem as drawn, type, dots) and the label's split into chord or voices. Training: 3,000 labels per builder set, 361,901 onsets.
- **Training labels are consistent.** The entropy of the split given the drawing is 0.033 bits, with the most common split at 99.3%. In the stems-alike families (where the drawing does not show the split) it is 97.6–99.4%. Per set: 0.013–0.069 bits.
- **No convention link.** At held-out capture onsets, gold's split is training's most common in 98.4% (right bars 98.2%). Dev gold agrees with training at 4,608 of 4,609 onsets (one P 055 fourth, listed, not flagged). Nothing for the user to rule on.
- **Voice order.** Training writes the highest voice first in 92.5% of staff-bars, gold in 91–93%. Lower-first bars capture 3.5× as often on held-out (24.6% vs 7.0%), mostly through partial voices. Without a partial voice: 4.4% vs 10.1% (scans 4.8% vs 15.6%). A partial voice multiplies capture 4–7× (held-out 4.4% → 32.1%).
- Reading: capture is not a label convention. The strongest condition is a partial voice in the bar (capture with a gap); a lower voice written first and voices a unison or second apart each roughly double it.

### Addendum 2026-12-14 ~06:00 ET: localising capture inside the reader (review section 15)

`gap_probe.py`: greedy reading plus teacher-forced passes over it and over gold, keeping top-5 log-probs and decoder layer 1's cross-attention peak column. Layer 1 was the most spatial of six on a smoke check; its columns agree with the gold pass for right heads in 99% (held-out) and 90% (renders) of cases; its y is too coarse to use. GPU 20 min (141 in total); peak 4.9 GB.
- **Gold prefix at gaps** (forward, hidden rest, voice ending early). In bars the free reading captured, silence is the top word at only 60% (held-out) and 52% (renders) of gaps, with P(silence) ≈ 0.5. In right bars: 92% / 87%, P 0.79 / 0.74. About half of capture is intrinsic: the reader does not firmly represent a silent voice.
  - Where gold's prefix gives silence, the free reading's first departure is in an earlier bar in 102 of 146 cases (held-out). It is usually itself a voice/gap error (a head written for a hidden rest, `backup` for a hidden rest). This is exposure bias.
  - Hidden rests and gaps of an eighth or less fare worst.
- **Attention.** Where the two places differ, the reader looks at the onset gold wanted more often than at the captured head (38 vs 22 held-out, 14 vs 2 renders): the right place, the wrong voice assignment.
- **Elapsed time.** No in-bar slip precedes a first mistake (by construction). Wrong bars follow wrong bars for captures and other mistakes alike: previous bar wrong 59% / 52% / 8% for capture / other / right on held-out, 65% / 56% / 16% on scans.
- Pointers for a Solution Review: teach silence explicitly (varied partial-voice gaps, hidden rests especially), and the exposure half (own-reading training; `own_readings` is 0 in this model).

#### Addendum 2026-12-14 06:40 ET: synthetic repros, round 3 (no training)

Same doc, section 5. repro.py draws arms on the clean render from parameters alone, with no scan ink. Each arm is judged head by head against render_base on the 30 test pages, with controls.

- **Naturals read as sharps: reproduced.**
  - nat_blobs_soft draws each natural as two thick crossbars (0.45 interline) with a steep rise (0.4), stubs of 0.2, no verticals between them, and a 0.3-interline edge ramp.
  - Result: 11 of 12 targets read as sharps, exactly as on the scan, and 23 of 39 control naturals read as sharps.
  - Ablations:
    - crisp: 8 of 12 targets, 13 of 39 controls;
    - the render's rise of 0.25 with short, thick, gapped bars: 1 of 12 and 3 of 39;
    - short verticals, thick bars or a soft edge alone: 0 to 2 of 51;
    - placebo redraw: 0 of 51.
- **Heads one step off: not reproduced.**
  - Measured at page scale: the failing scan heads have a 10-90% edge ramp of 7.5 px (0.37 interline) and a dark core of 0.57 of the width. Scan heads read right have 5.3 px and 0.68. Render heads have 1 px and 0.93.
  - Heads drawn from their own mask with that ramp and core: 0 of 22 targets changed, and 0 of 906 controls.
  - The other arms reached at most 1 of 22 targets: a stronger ramp, grey at the scan's contrast, taller, tilted 20°, and all ledger lines removed.
  - Grey, tilt and missing ledgers do break controls: 67 and 29 of 906, and 25 of 235 ledger notes. These are other failures, not this one.
  - One-step targets are enriched in ledger notes (29 of 76, against 22% of controls) and in seconds (9 of 76, against 3%).
  - Next test: a split head transplant, the scan head's own ink mask against the scan box around the head.
- **Cross-page state: none with --no-meter.**
  - The reader's LMX is byte-identical between the stored full run and the reread on all 30 pages. Three pages reread in another order and list give identical MusicXML.
  - The 7 Spec 5 pages differ because new.E's MusicXML was written by 3df8159's writer. bd9c9c4 (slur stop vs later start) explains p195 and Sibley 008 and 009. 2f9f99d (hidden counting from the measure's start) is the only counting commit in range for 853965 p014 and the reader's-choice pages Mendelssohn Op.53 005, 006 and 007 and Gurlitt 023.
  - Not a bug; it was a confound in round 2, and the round-2 arms are unaffected.
  - Effect on targets: at most about 0.0002 of the 0.164.
- GPU: 47.0 min over 33 read steps, 2 min over the 45-minute budget. Peak memory 1.8 GB.

### 2026-12-14: Chord-note and grace-note misreads on scans that a clean drawing reads right (child Problem Review, no training)

Doc: https://claude.ai/artifact/KMWHLNtrV6Exa4VhxnUjwY (child of the engraving-vs-music review https://claude.ai/artifact/2LFxBp1UsNYLLtju3CgQA6). Folder scratch/2026-12-14_pr_chords_graces/ (code frozen at f6bc9e4 by git archive). Gold f6bc9e4; scan new.E reads (--no-meter); engraving review's render.E; OMR-NED Voicing, --whole-page-alignment, headline options. 95 faithful pages; 30 test pages hold 0.127 of the 0.150 chord targets and 0.150 of the 0.153 grace targets.

- Targets (scan charges the render does not make, gross): chord notes 0.150 pooled (Polish 0.059, Spec 5 0.240); graces 0.153 (missed 0.079, extra 0.018, value 0.046, slash 0.010). Spec 5's chord charge is two-thirds voice assignment (head read, written in the wrong voice or chord).
- Method: page images edited and reread with the frozen pipeline; each gold chord judged at staff, bar and onset (exactly gold's pitches = right); controls = chords both looks read right; every arm against a reread of the unedited pages in the same list (rereads equalled the stored reads on every judged note).
- Two voices printed as one chord column (0.087 pooled, Spec 5 0.162; about 0.072 estimated): whole-column transplant render->scan fixed 46/53, scan->render broke 48/53 (39 as the scan). Split both ways:
  - second voice drawn on the chord's stem (reading adds the other voice's head; p191): column less heads fixed 12/13 and broke 11/11 (9 as scan); heads alone 1/13, 0/11.
  - voices' heads fused or shared (reading writes gold's head in the other voice; Sibley 034b, Songs w/o Words op.38 shared unison heads): heads only fixed 20/27, broke 22/27 (19 as scan); rest alone 1/27, 8/27.
  - dense clusters (Sibley 034b pp. 8-9, head moved across voices, 0.049): needs both (whole column 11/13 and 13/13; halves about 6/13 each).
  - controls: heads-only 3/215 and 1/102 broken; column and column-less-heads 29-37/215 and 8/102.
- Dropped chord heads (0.039): in the column both ways (22/47 fixed, 30/46 broken), no part alone (heads 8/47, rest 17/47). Unknown condition; data: Spec 5 heads a second from another head of their chord missed 9.4% vs 0.9% (render 0.4% vs 0.2%).
- Graces: unknown. Grace-zone transplants fixed 7/17 but broke 12/32 controls; scan->render broke 2/9 (0 as scan). Binarize 3/48.
- Ruled out: soft ink (binarize: 0/81 voice chords, 4/88 dropped; controls -4.5%), ledger lines (1.2% vs 1.5%), arpeggios (2 target heads), equal lengths as a requirement for merges (Spec 5 voice rows 83 units equal, 119 unequal).
- Recommendation: 1 child review (graces). P1 pilot (not run): print-style two-voice columns in training (shared stem, unison head printed once, touching cluster heads), decided together with the multi-voice capture Solution Review. P2 test: seconds with the displaced head on the printed side.
- GPU 39.5 min (21 read steps), peak memory 6.2 GB (scoring the scan's Spec 5 pages, 4 jobs).

#### Addendum 2026-12-14 07:25 ET: the head transplant split, and a partial repro, round 4 (no training)

Same doc, section 6. Arms are judged head by head: split arms against base, render arms against render_base.

- **Split transplant on the scan.** Same 21 one-step targets and 27 controls as round 2's head_r2s. The render is scaled to the scan's interline and centred head on head; a head taken away is bridged row by row.
  - Render head ink only: 15 of 21 fixed.
  - Whole box: 13 of 21.
  - Render surroundings only, scan head kept: 4 of 21.
  - Placebo: 1 of 21.
  - Controls: 1 to 3 of 27 broken.
  - The failure is in the scan head's own ink, not the lines, ledgers or paper around it.
- **Where the ink sits** (centroid against gold's row, paired scan − render): failing scan heads sit +0.40 half-space toward the misread at the median (65% above +0.25), against 0.00 for controls (12%).
  - Round 2's "head height ruled out" is withdrawn. It used box centres, and locate.py only finds heads within 0.25 interline of gold's row (26 of 76 one-step targets located).
- **Synthesis on the render** (lone heads only; 8 targets and 503 controls judged):
  - moved 0.4 half-space, crisp: 1 of 8 targets, 3% of controls a step off;
  - soft alone (round 3): 0;
  - **moved 0.4 and soft (ramp 0.37, core 0.57): 3 of 8 targets and 11% of controls**;
  - softer (0.55, 0.45): 3 of 8 and 15%;
  - 0.25 and soft: 1 of 8 and 2%.
  - Partly reproduced: displacement and softness interact. Still missing: outline, chord heads, and heads printed further off.
- By-eye sheet of 20 one-step targets (scan, render, gold's row ticked, reading): figs/one_step_sheet.png.
- GPU 24.8 min over 18 read steps (budget 30). Peak memory 1.8 GB.

### 2026-12-14: P2, seconds drawn the print's way round (test for dropped chord heads, no training)

Doc: section 3.2 of https://claude.ai/artifact/KMWHLNtrV6Exa4VhxnUjwY. Folder scratch/2026-12-14_pr_chords_graces/ (seconds.py, redraw.py, p2_table.py). The 7 Spec 5 pages with dropped-second targets (Mendelssohn op. 53 FE pp. 5-7 hold 65 of 70 of them).
- Measured on both looks: Verovio always draws the upper head of a second right of the stem. The op. 53 print puts the lower head right on 19 of 40 located targets and on 0 of 9 located controls.
- Repro: the render drawn again with every lone second flipped (MEI @ho on the two notes; stem and spacing unchanged), judged against the same drawing through MEI with no offset (the placebo: 2/108 targets and 2/681 controls changed against the stored render).
- Result: the 19 targets whose print uses the flipped arrangement read right on the flipped render 18 times (1 reproduced). Ruled out as the cause of the dropped heads.
- Side finding: the flip loses a head of the second on 17 of 98 chords holding a second that read right on the placebo (controls 5/16). That is a weakness training never exercises, since Verovio never draws seconds that way. No dev charge is known to depend on it.
- The second's offset head alone was not transplanted: per-head masks for touching cluster heads needed open-ended rules. The earlier heads-only transplant (8/47) bounds it.
- GPU 3 min (2 read steps); peak memory 1.8 GB (reads). The renders ran under an 8G cap; their peak was not logged.

### 2026-12-14: Grace-note misreads on scans that a clean drawing reads right (child Problem Review, no training)

Doc: https://claude.ai/artifact/J9cQJRhDXNYJ3Q1axY3ywB (child of https://claude.ai/artifact/KMWHLNtrV6Exa4VhxnUjwY). Folder scratch/2026-12-14_pr_chords_graces/ (redraw.py, grace_places.py, grace_masks.py, grace_glyphs.py, reads_batch.sh). 21 pages holding the grace targets (0.154 pooled: Polish 0.084, Spec 5 0.070); 58 target and 144 control groups.
- Gold: f6bc9e4 (12-13 rulings). The stored render was drawn from 12-11 gold, so every grace arm is drawn again from f6bc9e4's gold through an MEI placebo (g_mei: 0 of 202 judged groups changed against the stored render). The scan reread equals the stored reads (1 of 135 controls changed).
- Exact render glyphs come from grey-coloured redraws (colour keeps the layout; hiding stems does not, since Verovio spaces flags), each system aligned to the pixel. Groups are placed on the scan by bar columns and staff lines, then moved along the row to the print's grace heads: 26 targets and 114 controls placed.
- Grace stems turned down (0.048: Polish 042 0.025, IMSLP853965 p14 0.022): the prints draw them down, Verovio up. Render redrawn with grace stems down reproduces 14 of 15 groups there (as the scan); it also breaks 68 of 144 controls and 25 of 51 targets elsewhere, where the prints draw stems up. Fix direction not isolated (p14 groups not placed). Gold records no grace stem direction; the training share of down-stem graces is not counted.
- The print's acciaccatura slash and flag (~0.023): zone less heads, render->scan fixed 9/14 slash targets (15/26 all), scan->render broke 8/12 (4 as the scan); controls broken 20/109 and 34/103. Heads alone weaker: fixed 7/24, broke 5/26; controls 26/98 and 40/114.
- Ruled out (repros on the render): graceFactor 0.6 (2/51 targets, 0/144 controls) and 0.5 (4/51, 5/144); faint graces at 45% (2/35, 1/124).
- Unknown, ~0.08: heads dropped from grace triples (Polish 091, 103), Sibley p8 pairs, Czerny p38.
- Recommendation: a builder option to draw a share of grace groups stems down (count the training share first). A slash pilot needs a cleaner repro first. No further child review.
- GPU 27.7 min (6 batch read steps); peak memory 4.0 GB (grace_masks.py).

- 2026-12-14 follow-up (graces): training draws grace groups stems down in 0.8% of 88,714 groups (dedicated grace sets 0.1–0.2%); held-out PDMX has 1 of 784. The reader breaks 68/144 right dev grace groups when drawn stems down, so a builder option drawing a share of grace groups stems down is the likely lever (scratch/2026-12-14_pr_chords_graces/grace_stems.py; graces doc §3.1).

### 2026-12-14: Beam errors on scans that a clean drawing reads right (child Problem Review, no training)

Doc: https://claude.ai/artifact/Gt1wHBtrTnA1ZVCSJoZXYe (child of the engraving-vs-music review https://claude.ai/artifact/2LFxBp1UsNYLLtju3CgQA6). Folder scratch/2026-12-14_pr_beams/ (code frozen at f6bc9e4 by git archive). Gold f6bc9e4; scan new.E reads (--no-meter); engraving review's render.E; OMR-NED Voicing, --whole-page-alignment, headline options; beam charges = the scorer's insbeam/delbeam/editbeam on paired notes. 95 faithful pages; 15 test pages hold 0.087 of the 0.110 targets.

- Check: scan beam charge 0.117 pooled, render 0.064 (parent's 0.117 / 0.064). Targets (scan charges the render does not make, gross): 241 notes, 0.110 pooled (Polish 0.123, Spec 5 0.096).
- By what the reading did: one beam level gained on a main note (eighth as 16th, 16th as 32nd) 0.037 (Spec 5 0.061; Heller op.45 Lemoine p22, Mendelssohn op.53 FE pp.5-7, IMSLP853965 p14); graces read in or out of a beamed group 0.026 (Polish 017, 065, 091, p14); grouping 0.019; other values 0.012; grace notes' own beams 0.011; level lost 0.005.
- Level gained, located partly: the printed beam ink is necessary, not sufficient (about 0.030 estimated).
  - Four beam-only scan edits fix it (base reread charges all 126): thin to render thickness 104/126, painted solid 95, beams-only binarize 107, page binarize 115. Controls (2,456 beamed gold notes) break 1.6-5.8%.
  - Not reproduced on the render: thickened to the scan's thickness 6/126, plus greys and blur 6, speckled 0, thickened and speckled 9 (142 controls broke).
  - The scan's own beams pasted on the render (greys mapped to black on white; placebo 0 changes) break 8 of 62 reached, all p14. Whole beamed-group zones break 8 of 69. Heller p22: 35 of 35 reached, 0 broke.
  - Data: eighth beams on target bars 0.82 interline thick vs 0.67 on bars read right (render 0.51), but 20% of right eighth bars are ≥0.8. Hollow share equal (0.04).
  - Scan pitch review's reads: flatten (paper only) fixed 13/75 level-up, binarize 74/75.
- Graces in beamed groups (0.026): unknown. Beams-only binarize fixed 13/26 (065, 091). The graces review's grace-stems-down repro reproduces 1/22. A grace opened or closed inside a group leaks beam levels into the next group.
- Grouping (0.019) and the rest: unknown. Scan thin fixed 8/17 grouping (Polish 087).
- Brief's candidates sized: cross-staff 0 (none in gold), group open across bar or system 0.006, rest in group 0.009, stubs or partials in group 0.029 (overlaps), feathered none, slurs or ledger lines not measured.
- Recommendation: 0 child reviews. Graces-in-groups goes to the graces review.
  - Next tests: render beams onto the scan (reverse transplant); scan beams on the render in the scan's greys and paper; single beam properties on the render.
  - P1 (not run): beam-ink augmentation in the builder, only once a repro exists.
  - P2 (not run): beams-only binarize at read time, to score dev-wide. On test pages the beam charge goes 0.089 → 0.074, but 2.6% of controls break.
- GPU 40.8 min (10 batch reads), peak memory 5.8 GB (scoring the scan's Spec 5 pages, 4 jobs).

### 2026-12-14: Beam review round 2: what besides the beam ink (no training)

Doc: section 3.1.1 of https://claude.ai/artifact/Gt1wHBtrTnA1ZVCSJoZXYe. Folder scratch/2026-12-14_pr_beams/ (round 2: beam_transplant.py reverse/raw, beam_props.py, system_swap.py, seq_pages_rows.py, crop_compare.py, per_page.py). 5 pages holding 111 of the 126 level-up targets (Heller p22, op.53 FE pp.5-7, IMSLP853965 p14); same base rereads; controls 994 beamed gold notes.

- The render's beams pasted onto the scan fix 60 of 68 reached targets. Thinning fixes 100/111. So the beam is the part that varies.
- The scan's beams pasted onto the render:
  - in the scan's own greys and paper patch: 22/111 broken (20 as the scan), 22 of 68 reached;
  - with the beam–stem junctions: 25;
  - mapped to black on white (round 1): 8.
- Single properties drawn on the render at the scan's measured values (soft edge about 3 px, far edge band, long streaks) break 0/0/0. After thickening they break 6/6/6, the same as thickness alone.
- System swap:
  - The scan's strip of the most-targeted system in the render page breaks 56/111, all as the scan. That is 55 of 56 on op.53 and p14, and 0 of 29 on Heller.
  - The render's strip in the scan page fixes 92/111 (79 of 79 reached).
  - So on op.53 and p14 the condition lives in the system's own print, not in the rest of the page.
- Ruled out:
  - Crop: the scan read with the render's crop margins fixes 7; the render with the scan's breaks 0; `--crop emptiest` fixes 5. The default reader scales the whole crop to 512 rows, 14.4-22.1 px per interline, and this does not track the failures.
  - Batch: `--batch 1` changes no reading.
- Heller p22 is a knife edge:
  - System 3 reads right once resampled into the render page, and system 4 once its neighbour is swapped, under no clean condition.
  - On op.53 the print's lower-staff beams lie above the staff while the render's lie below (gold has no stem directions), so the beam transplants matched about half the beams.
- Next tests (not run): T4, render gold with the print's stem side; T5, bisect the scan system strip (heads, staff lines, paper).
- GPU 18.3 min (4 batch reads; total 59.1), peak memory 2.2 GB in round 2 (5.8 GB overall).

### Addendum 2026-12-14 ~11:00 ET: why the reader breaks (review section 16)

No training. Default reader, frozen 450db04. GPU 3 min (144 in total); peak 2.2 GB.
- **Stem, beam and length on captured heads** (`capture_stems.py`). Where the two voices' stems differ, the stem the reader gives the captured head is the captured head's voice's in 68.5% [52, 81] of held-out cases, 83.3% on stem-fixed renders and 56% on scans. Where it writes a stem word on that head: 91% / 97% / 77%. Its length is the captured head's in 70% / 95% where they differ. The baseline (right bars' stems as drawn) is 97% / 94% / 87%. The reader reads the other voice's note intact and assigns it to the wrong voice: assignment, not perception.
- **Overlap across readers** (`model_overlap.py`, scan reads of 95 dev pages, 8 readers). Jaccard of capture bars: 0.78–0.87 among the default and its fine-tunes (seed pairs 0.82–0.83), and 0.45–0.59 for separately trained readers. Chance is 0.05. Other mistakes: 0.80–0.86 and 0.56–0.60. 67 bars are captured by all 8. Capture is driven by the input, not an arbitrary habit.
- **Scan captures without silence** (`scan_conventional.py`): 58 bars; the stem-fixed render reads 43 right. A by-eye sample of 20 shows no single condition:
  - 7 are inner heads of dense two-voice clusters, given to the other voice or dropped;
  - 5 are grace notes;
  - 3 are on Spec 5 31761040752289 p195, where gold's bars do not line up with the print (not flagged; no ruling exists);
  - 5 are other errors.
  - Binarizing the scans leaves 87% of captures in place, so the cause is not texture.
- **Silence factors** (`silence_factors.py`, gold-prefix gaps). P(silence) is 0.5–0.7 almost everywhere. A near other-voice head (0–1 steps) lowers it on renders (59% top vs 78–85%), but not on held-out PDMX. Short gaps with a near head are worst (42% / 61%). No single cue dominates.
- **Image vs prefix** (`swap.py`). With the capturing reading's own prefix held fixed, the stem-fixed render's image removes the capture in 81% of inverted-render bars (17/21) and 90% of scan bars (28/31); the binarized scan in 13%. Capture follows the image.
- Reading: capture is an image-conditioned voice assignment of a correctly perceived head. The drawing's configuration tips it: inverted stems, cluster inner heads, print engraving. A fix belongs in training images (engraving and cluster variety), alongside round 6's silence pointers.
- Correction: round 6's render intervals were bootstrapped over the two sets, not pages; points unchanged.


### 2026-12-14: Beam review round 3: stem side (T4) and the system strip bisected (T5) (no training)

Doc: section 3.1.2 of https://claude.ai/artifact/Gt1wHBtrTnA1ZVCSJoZXYe. Folder scratch/2026-12-14_pr_beams/ (render_edit.py, voice_edits.py copied from the multi-voice review, stem_sides.py, strip_bisect.py). Same 5 pages (111 level-up targets), base rereads, 994 controls.

- T4, stem side:
  - Gold redrawn with the print's stem side (stems_forced "bypitch" on 2+ voice staves; 1,246 stems; stem_sides.py confirms op.53's lower-staff beams now lie above as printed) breaks 0/111 against its placebo redraw (which breaks 0 vs the stored render).
  - The stem-side cue does not drive the gained beam level. Noted for the capture work's round 7.
- T5, the scan's system strip in the render page (55 of 56 broken on op.53/p14):
  - paper flattened (greys stretched to black/white, paper white): 55 → 3;
  - clean staff lines at the print's rows: 56;
  - heads redrawn as black ellipses where found: 41.
- The same flattening over the whole scan (scan_contrast) fixes 97/111 (Heller 35/35, op.53 p7 21/30), with 9 of 994 controls broken. Heller's paper is already white, so there the grey ink stretched to black is the change.
- Neither half reproduces the failure:
  - Grey alone: the render in the scan's greys breaks 0; plus the scan's raw beams it breaks 20, against 22 on white.
  - Shape alone: the scan's beams in black on white break 8; the flattened strip breaks 4.
  - So the condition is the print's own shapes in grey, low-contrast ink (paper 205-217, ink 85-132 on op.53/p14) over the system, showing at the beams (render beams on the scan fix 60/68 reached).
- Next: T6, a render repro (print-look beams and heads plus the scan's contrast), before P1 (low-contrast print augmentation). P2b candidate (read-time contrast stretch) to score dev-wide on every charge.
- GPU 6.2 min (2 batch reads; total 65.3); peak memory 2.2 GB this round (5.8 GB overall).

### Addendum 2026-12-14 ~11:30 ET: is it the stems, and which ones? (review section 17)

No training. Default reader, frozen 450db04. GPU 4 min (148 in total); peak 2.4 GB.
- **Grouping by drawn stems** (`grouping.py`; staff-onsets where two voices both have heads). When the stems differ conventionally, the reader puts 98.5% / 98.2% / 97.1% of heads in the right voice (held-out / stem-fixed renders / scans). Only 2.3% / 3.1% / 5.7% of such onsets have a head in a wrong voice. Inverted stems give 7.6% wrong-voice onsets on held-out (9.5% where a voice is inverted over the bar). Voices crossing inside a bar with conventional stems give 30% on renders. Stems alike: 7.3% held-out.
- **Minimal flip** (`flip_render.py`, `flip_probe.py`; 14 inverted-render capture bars). Under the capture prefix, giving only the captured head the convention's stem removes 10 of 14 captures; the capturing voice's head 6 of 10; both 13 of 14. Correcting every other note of the bar, with both heads left inverted, removes 9 of 14. Back from the stem-fixed render, removing both heads' stems restores capture in 5 of 6 that changed, and the whole bar's in 13 of 14. Verovio respaces the system, so the edits are minimal in the music, not in pixels.
- **Head paste into scans** (`paste.py`; 24 scan captures that reproduce). The render's band around the captured head (attention-located, ±1–2 interlines, staff-aligned) leaves 63–71% captured, against a placebo paste's 58–79%.
- **Pitch rank** (`pitch_rank.py`). Only 8–9% of captures take a head that pitch rank would give to the writing voice (baseline 2–3%). Not the main mechanism.
- **Interleaving** (observed): bars whose voices interleave at an onset capture 23.5% on renders and 15.9% on scans, against 3.7% and 8.5% for voices apart; held-out shows no difference (7.4% vs 6.1%). **Synthetic** (`synth_interleave.py`; 102 dev render bars, the lower voice moved gap+1 steps up into the upper voice, or the same distance down as a control, stems kept): capture 10.8% vs 1.0%, paired +9.8 points [+3.2, +16.5]; other bars unchanged.
- **p195:** gold matches the print bar for bar. The print's systems hold 10/7/7/6/8/10; the reader read 47 bars, and the parent's "spread" cut put gold's extra bar in system 0, so systems 1–5 are compared one bar late. The same cut was used on 3 other faithful pages (BSG 8NOR p016, Czerny Op. 821 p038 and p055), unchecked. This is not a gold error; it is a dev system-cut issue for the user.
- Reading: the reader groups by stems. Capture follows the bar's stem pattern where stem and pitch disagree (inversions, crossings, interleaving), and it can be reproduced synthetically. Training data with crossing and interleaving voices whose stems are kept per voice is the candidate fix.


### 2026-12-14 — Capture: the easy case (no training)

Question (user, ~11:30 ET): if a bar is neatly sorted by stem direction, why can't we group voices properly? Doc: https://claude.ai/artifact/JaA5y7bUq2H8VgG8uzxvvh. Folder: scratch/2026-12-14_capture_easy_case/ (frozen f6bc9e4). Reader l_system_mix1207_100k/average_100000.pt, greedy, single reader.

- **Easy case** = staff-bar with exactly 2 voices, both sounding all bar (no rests, no hidden gaps), conventional stems, no unison/second/crossing, no grace/tuplet/cross-staff, upper voice written first, not both on whole notes at one onset. Grouping judged per staff-bar (a gold head in the read voice paired with the other gold voice).
- **Easy case grouped wrong:** held-out PDMX 0.2% (2/847); dev stem-fixed renders 0/338; dev scans 4.3% (14/327). All 14 scan bars read right on the render. 10 are the inner head of a column stacked in thirds that both stems touch (SIBLEY p008/p009, p191, Mendelssohn).
- **Ladder (exactly one rule broken), grouped wrong:** partial voice 14.5% / 6.8% / 14.0% (held-out / renders / scans); 3+ voices 36–56%; crossing 7–13% (few bars); inverted 2.5% (3/122 held-out); rest, unison, second, grace, tuplet, lower-first 0–3%. 228 of 286 held-out grouping errors break 2+ rules (inverted+partial 26%, 3+ voices+partial 27%).
- **Synthetic grid** (32 cells × 200 systems, training builder, held-out crop handling): with staff lines ≥ 10 px apart in the input, **1 of 23,930** staff-bars grouped wrong across rhythm, gap, notes, beams, dots, position, clef, bars per system, inverted stems, second, unison, crossing, rest, partial, lower-first and stacked-third clusters. Under 10 px (wide systems padded to a dev aspect), 31/1,660, worst for crossing 8/36, SIBLEY's figure 12/80 and seconds 5/36.
- **Probe of the synthetic failures:** near-ties (median margin 0.94 nats), mostly a pitch one step off or half for quarter; attention on the right column 27/27; gold's prefix fixes 3/27. Perception at small scale, not the confident capture of the review.
- **Conclusion:** the basic stem-sorted grouping is learned. Capture comes from the conditions around it (a silent voice, 3+ voices, combinations), and on scans from print clusters that Verovio does not draw.
- **Next:** synthetic combinations (partial + inverted / unison), and a print-like stacked cluster.
- GPU 11 min; peak memory 3.7 GB (probe).

### 2026-12-14: Beam review round 4: T6, a render repro by parameters (no training)

**Round 4 addendum (2026-12-14 11:55 ET; T6; no training; 32.9 GPU min, 2.9 over the 30 asked; peak 2.4 GB):**
- T6 is a grid on the 5 V pages of round 2 (111 level-up targets, 994 controls). Each arm is the render changed by parameters alone (t6.py):
  - thickness 0/1/1.5x the page's scan-render gap;
  - contrast: white; the scan's beam ink; Otsu ink and paper; or lighter still;
  - look: plain; print (measured edge, streaks, 1.2 px blur); or two-tone (training's UnevenBeamInk at its midpoints).
  - The placebo is byte-identical to the render.
- Without two tones, at most 14/111 break. Contrast alone breaks 0. The print look adds nothing over plain.
- Two tones on thickened beams break: 34 (k10, white), 44 (k10, scan greys), 78 (k15, scan greys; Heller 33/35), almost all as the scan read them.
- Two tones on the render's thin beams break 0.
- Not specific: the two-tone arms break 18-42% of controls, since every beam on the page is drawn heavy.
- Minimal set: beam >= ~0.9 interline + two tones; grey levels add to it.
- Training's capture_degradation draws ink U(0,70) and paper U(170,255), so contrast 0.39-1.0. The pages' paper (205-255) and contrast (0.54-0.92) lie inside that range. Their Otsu ink (85-132) lies above it, but so does the ink of pages with few targets.
- The default reader (mix1207) was trained without UnevenBeamInk. 1210 has it at 0.25 (plus one-stem chords 0.4). Its stored dev reads fix 102/111 targets and break 3/994 controls; the default's stored reads fix 0. Not isolated from the other recipe change (same seed 0 in both runs; corrected in round 5).
- Next, not run:
  - T7: two tones only on heavy beams (specificity).
  - T8: the T6 arms on 1210 (~10 GPU min).

### 2026-12-14: Beam review round 5: T8 (the 1210 reader) and T7 (specificity) (no training)

**Round 5 addendum (2026-12-14 12:37 ET; T8 then T7; no training; 29.9 GPU min; peak 2.4 GB):**
- **T8:** the same edited images were read by l_system_mix1210_100k (--no-meter; judged against its own rereads), on the 5 V pages, 111 level-up targets and 994 controls.
  - Unedited scan: 1210 charges 9/111 (op. 53 p7 6, p6 3); the default charges 111.
  - T6 otsu/k15/twotone: 1210 breaks 8 targets and 15 controls; the default 78 and 420.
  - The other two-tone arms: 1210 breaks 2-8 targets, against 0-44 for the default.
  - The scan's system strip in the render page: 1210 breaks 1; the default 56.
  - The scan's raw beams on the render: 1210 breaks 8 (5 on grey); the default 22 (20).
  - 1210 resists both the parametric repro and the print. The one-stem-chords change trained in the same run is not excluded.
- **T7:** T6's repro was pasted only into the render bars whose scan beams are measured heavy (>= 0.75 il; 97 of 230 bar-staves) or two-toned (stem-side band paler by >= 0.05; 25 bar-staves). No reading was used to choose them.
  - Default reader, heavy: 59/111 targets broken, 166/994 controls (17%). Two-toned: 17 targets, 65 controls (6.5%).
  - 1210, heavy and two-toned: 8 targets each, 12 and 6 controls.
  - Not specific: on these pages the print's clean bars are as heavy (median 0.88 il, against 0.82 for target bars) and as two-toned as the target bars.
  - Which systems fail for the default reader is not explained by any per-bar beam measurement.
- Code: lib.sh READER overridable; reader-tagged arms <arm>__m1210 (judge_beam.base_of); bar_tone.py; t7.py.

### 2026-12-14: Capture: the easy case, round 2 (no training)


Same frozen code (f6bc9e4), the same reader, no training. GPU 8 min; peak 2.6 GB. Doc sections 8–11: https://claude.ai/artifact/JaA5y7bUq2H8VgG8uzxvvh

- **Dev scale.** Every synthetic system is padded to staff lines 14–18 px apart in the 512-row input (median 15.9). There are 800 staff-bars a cell.
  - Every single two-voice condition is grouped wrong in 0 bars: partial (hidden half-bar rest), inverted, unison, second, crossing, rest, lower-first and stacked thirds. Round 1's small-scale failures vanish at this scale.
  - **3 voices** alone: 28.5% [25.0, 32.1].
- **Combinations do more than multiply.**
  - partial + inverted: **10.8%** [7.0, 14.5], from 0% and 0%;
  - 3 voices + partial: **97.5%**;
  - 3 voices + rest: 66.2%;
  - partial + unison, partial + second and partial + lower-first: 0.
- **Confident capture** (more than 2 nats, head copied intact) appears first with combinations:
  - partial + inverted: 31 of 80 probed first mistakes;
  - 3 voices + partial: 90 of 117 (median margin 4.9);
  - 3 voices alone: 3 of 47 (median 0.8, near-ties).
- **Shared trait.** The reader writes a silent voice *before another voice of the same staff*, then fills the silent half with that voice's heads. A silent voice written last is never filled.
  - Training labels (data/seq2/pdmx): of 216,981 multi-voice bars, only 497 (0.23%) have an early-ending voice followed by another voice of its staff; 13,961 have it last.
  - With gold's voice order forced, every pitch of the bar is top in 53 of 80 partial + inverted bars.
  - This is a lead, not a tested cause.
- **SIBLEY p008/p009** (10 scan-captured bars):
  - The scan draws stacked thirds as one straight-sided solid column. Verovio's slanted heads leave notches between heads. Strokes are 1.5 times as thick; stems and spacing match.
  - Render toward scan: heads grown into a solid column switch 3 of 10 bars to capture (mean forced margin −6.1 → −2.1). Hull-filling breaks 9 of 10 but mostly into other mistakes. Stroke weight does nothing.
  - Scan toward render: thinning, smaller heads and carved notches remove **0 of 10** captures; margin about +5.
  - The minimal switch is one-way: the column drawing partly creates the capture on Verovio, but the scan's capture also depends on something beyond the column.
- **Files:** scratch/2026-12-14_capture_easy_case/: logs/synth_analysis_dev_scale.log, logs/synth_failures_dev_scale.log, logs/partial_counts.log, logs/cluster_report.log.

### 2026-12-14: Capture: the easy case, round 3 (no training)


No training. GPU 5 min (order_force, peak 4.8 GB). Doc section 12: https://claude.ai/artifact/JaA5y7bUq2H8VgG8uzxvvh

- **Prevalence.** The pattern is a voice silent for part of the bar in gold, which the reader writes before another voice of its staff, with the capture filling the silence. Over the review's settled captures it fits:
  - held-out **7.8%** [3.6, 12.0] (14/179);
  - renders **29.2%** [7.9, 48.9] (14/48);
  - scans **26.5%** [6.5, 46.5] (9/34).

  3+ voices on the staff: 27.9% / 31.2% / 26.5%. The pattern or 3+ voices: 34% / 50% / 50%.
- **Order conventions.** Training labels (22 sets of mix1207, unweighted) write the stem-up voice first: 94.3% overall, and in stem/pitch conflicts 80% (pdmx 96%). The reader follows the stem in 93% of conflicts on held-out.
  - Dev gold writes a silent voice first in 24.2% of one-silent-voice staff-bars, against 7.5% in training.
  - In real pattern captures, the reader's first voice is gold's own first voice in 32 of 37.
- **Forcing only the voice order.** Gold's first word is given at the reader's first voice on the staff; the controls reproduce 96–99% of captures.
  - Synthetic partial + inverted: **86/86 right**.
  - Real captures: 70% already happen in gold's order. Where the order differs, forcing fixes 2/53 held-out, 3/15 renders and 0/9 scans.
  - So **order is not the lever for real captures**. The reader fills a hidden rest with the next voice's heads even in gold's order.
- **Size of the lead.** These are per staff-bar shares of a silent voice written before another voice of its staff.
  - 2 voices, silence running to the bar's end: 1.0% in pdmx, beams, round, marks, musescore and smashcima; **30–33% in the four shared-beams sets**; 3.7% over all sets. Silence anywhere: 6.5%. 3 voices: 10.9% / 17.1%.
  - **Correction to round 2's "0.23%":** that figure was per multi-stretch bar in one set.
  - Dev gold: 2.4% (at end) / 7.0% (anywhere). The reader's own output on dev scans: 9.1% / 9.6%. This includes voices the reader leaves short.
- **Files:** scratch/2026-12-14_capture_easy_case/: voice_order.py, real_captures.py, order_counts.py, forced_greedy.py, order_force.py; logs/real_captures.log, logs/order_counts.log, logs/order_force.log.

### 2026-12-14: Capture: the easy case, round 4 (no training)


No training. GPU 5 min (silence_read, interleave_read; peak 1.7 GB). Doc section 13: https://claude.ai/artifact/JaA5y7bUq2H8VgG8uzxvvh

- **Hidden rest drawn** (stem-fixed renders; round 3 pattern captures in gold's order). The cases are 7 bars with a hidden rest in the capturing voice; the 5 Mendelssohn Op.19b p013 bars have none to draw, because gold writes voice 1 as two stretches of stacked lengths.
  - Bar-local redraw with the review's render functions. Null is pixel-identical to the stored render.
  - Free capture: null 7/7, placebo 5/7, **shown 3/7** (2 right, 2 move to the next voice's own hidden rest).
  - Forced with the capturing prefix: the captured word is top 7/7 on null; `rest` is top 4/7 when shown (P 0.87–0.90).
  - Of the 3 that persist, the rest sits far above the staff in one, and P(captured) falls to about 0.5 in two.
  - The attention column is unchanged. **Unseen silence is causal for the pattern.**
- **The other captures** (neither the pattern nor 3+ voices: 118 / 24 / 17), by rule in order:
  - interleaved: held-out 9%, renders **46%**, scans **29%**;
  - clustered: 11 / 8 / 18%;
  - partial, not the pattern: **31%** / 4 / 6%;
  - another onset: **28%** / 25 / 18%;
  - chord member: 4 / 4 / 0%;
  - other: 16 / 13 / 29%.

  The previous bar is wrong in 43% of the held-out ones. By eye, the scan "other" captures are register slips in chords.
- **Interleaving on/off** (11 render captures):
  - null: capture 10/11;
  - lower voice down an octave (no longer interleaved): **3/11**;
  - both voices down an octave (interleave kept): 7/11.
  - The apart bars mostly go wrong another way (7/11), not examined.
- **Files:** silence_render.py, silence_read.py, capture_classes.py, class_sheet.py, interleave_render.py, interleave_read.py; logs/capture_classes.log, logs/interleave_read.log, logs/silence_read.log.

### 2026-12-14: Capture: the easy case, round 5 (no training)


No training. GPU 10 min (two synthetic reads, three_read, three_force; peak 2.8 GB). Doc section 14 and a cause table at the top: https://claude.ai/artifact/JaA5y7bUq2H8VgG8uzxvvh

- **3 voices on one staff** (synthetic, dev scale, about 800 staff-bars a cell). Grouped wrong:
  - three_voices 28.5%;
  - inner voice stems down 12.6%;
  - inner and lower moved apart 53.5%;
  - inner in quarters 38.5%;
  - inner in its own rhythm 17.7%;
  - **inner heads drawn as chords of the lower voice 0/800**.
- **The failure is a voice read twice, not a head taken.** In 98–100% of wrong bars the reader writes three voices, repeats one and leaves a gold voice out.
  - It happens when the reader writes the stems-up inner voice second. Its third stretch then repeats a voice in 55–81% of bars, against 6–9% when the lower voice is second.
  - The wrong bars write stems up/up/up (139); the right ones write up/down/up (528).
- **Training labels** (data only): 6.4% of multi-voice staff-bars have 3 voices. In written order their stems go up/down/up 41.0% and up/down/(none) 29.2%. Up/up/down, the synthetic gold's order, is only 3.4%.
- **Forcing** the left-out voice's first head at the third stretch makes **756 of 853** repeat bars right (89%). The control (own word) reproduces 852 of 853 as captures and 1 as other. The reader can read the third voice; it picks the wrong start.
- **Real 3+ voice captures** (50 / 15 / 9):
  - The inner voice is in the pair in 78–100%; the two voices share a stem direction in 33–60%.
  - The synthetic repeat is only 7 / 1 / 1. The rest spread over the usual classes, so 3+ voices is a setting, not a cause.
  - Render edits (10 cases): flipping the inner stems frees 4 of 7 visible (2 right); moving the partner an octave outward frees 3 of 9 (0 right); merging is visible in 2 only.
- **Head from another onset** (exclusive class: 49 / 9 / 5):
  - **Not a timing slip.** The bar matches gold up to the departure, so no earlier duration in the bar is wrong. The captured head is earlier, not later, in 65% / 8 of 9 / 5 of 5. The previous bar is wrong in 45% of held-out ones, against 47% of all captures.
  - Mechanisms, held-out: rest-led 15 (the stretch opens with another voice's drawn rest; 11 of the 15 from piece 007583), own voice silent 8, own earlier head 6, own later head 4, one step off 2, another voice only 14.
  - For rest-led, round 3's forcing of gold's first word removes the capture in 11 of 12 but leaves another mistake.
  - No single on/off condition.
- **Cause table** (exclusive; held-out / renders / scans):
  - pattern 7.8 / 29.2 / 26.5%;
  - a voice read twice 14.5 / 6.2 / 11.8%;
  - interleaved 5.6 / 29.2 / 23.5%;
  - clustered 8.4 / 2.1 / 5.9%;
  - partial, not the pattern 23.5 / 2.1 / 2.9%;
  - another onset 27.4 / 18.8 / 14.7%;
  - chord member 3.4 / 2.1 / 0%;
  - other 9.5 / 10.4 / 14.7%.
- **Files:** synth_scores.py (5 cells), three_voices.py, three_counts.py, three_render.py, three_read.py, three_force.py, causes.py; logs/three_voices.log, logs/three_counts.log, logs/three_read.log, logs/three_force.log, logs/causes.log.

### 2026-12-14: Capture: the easy case, round 6 (no training)


No training. GPU 10 min (synthetic read, held-out silence reads, scan-look reads; peak 3.0 GB, the held-out redraw). Doc section 15: https://claude.ai/artifact/JaA5y7bUq2H8VgG8uzxvvh

- **"Partial voice, not the pattern"** (held-out, 42 captures):
  - Where the silence sits: the capture fills the voice's silent span in 29, a span running to the bar's end in 26; the voice never starts the bar silent.
  - The capturing stretch is the last on its staff in 35 of 42, so its silence waits on no later voice.
  - **31 of 42 are read with fewer voices on the staff: two voices merged.** 11 are an exact hocket (each voice sounds only in the other's silence).
  - 23 of the 42 are from two pieces, 011232 and 011207.
- **Synthetic, dev scale (800 staff-bars each):**
  - **hocket, silences hidden: 67.9% grouped wrong, all of them merged**;
  - the same with the lower voice written first: 65.4%;
  - the voices overlapping by a quarter: 11.9%;
  - **the silences drawn as rests: 0.0%**;
  - a voice silent at the start while the other sounds throughout: 25.9%, none merged (the pattern);
  - round 2's step_partial: 0%.
- **Held-out with silences drawn** (each system redrawn as land_meter drew it; null pixel-identical on 42 of 42):
  - capturing voice's silences drawn: 28 visible, 23 still captured, 5 other;
  - every voice's silences drawn: 36 visible, 22 captured, 10 other, **4 right**.
  - So 14 of 36 freed. Verovio's rests collide with the notes they interrupt. In 011232 the print is one line; the voice split is encoding only.
- **Scan interleave** (8 captures):
  - 4 are the stem-fixed render's own interleave capture (same cause, no scan look needed);
  - 2 are wrong on the render in another way;
  - 2 read right on the render (P 066, Rimsky p012). On those, adding thick strokes, bigger heads, solid columns, grey levels with blur, or all together leaves P(captured) under the scan's prefix at 0.00–0.09, against 0.85–0.88 on the scan.
  - No tested scan-look property brings it back.
- **Files:** synth_scores.py (5 cells), heldout_silence.py, heldout_silence_read.py, scanlook_edits.py, scanlook_read.py; logs/heldout_silence.log, logs/heldout_silence_read.log, logs/scanlook_read.log, logs/synth_analysis_dev_scale.log.

### 2026-12-14: Capture: the easy case, round 7 (no training)


No training. GPU 2 min (stem_split_read 78 s, scan_paste_read 55 s; peak 1.7 GB). Doc section 16: https://claude.ai/artifact/JaA5y7bUq2H8VgG8uzxvvh

- **By-eye sheets** of every dev case: look/dev/{render,scan}_{elsewhere,other}/.
- **Rule sub-classes**, another onset (renders 9 / scans 5):
  - rest-led 2 / 0;
  - own voice silent 2 / 2;
  - own voice's head 0 / 2;
  - same stem 2 / 1;
  - unnamed 3 / 0.
- **Rule sub-classes**, other (5 / 5): same stem 3 / 1; unnamed 2 / 4 (P 022 voice swap, Heller p022, Gurlitt p023 ×2).
- **Other facts:** none is cross-staff or has an open beam; one has a grace note.
- **"Same stem"** (the captured head's stem points the way the writing voice's do) holds in 6 of 14 render and 3 of 10 scan captures, all on staves with 3+ voices.
- **On/off, 6 same-stem render captures** (null pixel-identical):
  - turning the captured voice's stems in that bar: **1 capture**, 3 other, 2 right;
  - turning the writing voice's own stems: 6 captures.
  - The reader follows the other voice's stem when it points its own way.
- **Scan-only interleave** (P 066, Rimsky p012): the scan's own bar pasted into the render bar, binarized and mapped on staff lines and barlines.
  - **Rimsky: P(captured) 0.07 → 0.65 (top word)**; placebo, the bar before pasted: 0.16. The onsets are about 2.4 staff spaces apart on both looks, so it is not the spacing. A drawn element of the scan is not separated: pair slurs, a hairpin, displaced second heads, or heavier lines.
  - P 066: 0.03. The paste is rough (a light, skewed scan), so not settled.
- **Files:** dev_sheet.py, dev_subclasses.py, stem_split_render.py, stem_split_read.py, scan_bar_paste.py, scan_paste_read.py; logs/dev_subclasses.log, logs/stem_split_read.log, logs/scan_paste_read.log.

### 2026-12-14: Capture: the easy case, round 8 (no training)


No training. GPU 4 min (paste_bisect_read 110 s, then 123 s after splitting a window; peak 1.8 GB); same_stem.py peak 0.3 GB. Doc section 17.

- **Same stem over all settled captures, every class** (same_stem.py).
  - Share of heads that point the writing voice's way, gold stems:
    - captured head;
    - other heads of another voice in the same bar;
    - heads in bars read right, same voice count.

| population | staves | captured head | other heads, same bar | right bars |
|---|---|---|---|---|
| held-out | 2-voice | **44%** (51/116) | 33.5% | **3.9%** |
| held-out | 3+ voice | 62% | 45% | 21% |
| renders | 3+ voice | **47%** (7/15) | **4.3%** | 31% |
| scans | 3+ voice | 33% (3/9) | 5.0% | 30% |

  - Dev 2-voice staves never have a same-stem head.
  - **On dev**, same stem is common in right bars, so it does not mark a bar. Within a captured bar, though, the taken head is the same-stem one far more often than the bar's other heads.
  - **On held-out**, captures also cluster in bars whose two voices share a direction.
- **Rimsky p012 bisect** (P(captured) under the scan's prefix: pasted 0.65, render 0.07).
  - Slurs, hairpin and staff-line weight, found by rule: taken out of the pasted bar 0.66 / 0.66 / 0.74 (all three 0.73); added to the render 0.08 / 0.08 / 0.05 (all three 0.04).
  - Scan regions copied into the render: upper staff 0.65; lower staff 0.08; the beat-3 chord alone **0.59**; the grace note alone 0.16.
  - In the scan, voice 2's B5 and the head above it print with their ledger lines as one block over voice 1's stem, and voice 2's up-stem is a faint stub.
  - Correction to round 7: the "seconds on the other side of the stem" difference was a misreading.
- **Files:** same_stem.py, paste_bisect.py, paste_bisect_read.py. scanlook_read.read_looks now takes the cases.

## 2026-12-14 Beam groups and graces: root causes (no training)
Doc: https://claude.ai/artifact/Tqxv6w28PU6E9M7JRv6rpA. Folder scratch/2026-12-14_pr_beam_groups/, code at f6bc9e4,
default reader (mix1207 + crop_model_own, --no-meter) against the 1210 reader's stored dev reads.

The beam review left 3.2 (graces read in or out of beamed groups, 0.026 pooled scan-only) and 3.3 (beams grouped
otherwise, 0.019) unknown.
- Classes on faithful pages, scan-only / both / render-only:
  - 3.2: 26 / 3 / 2 notes, 0.026 / 0.001 / 0.002;
  - 3.3: 37 / 6 / 39 notes, 0.019 / 0.002 / 0.013.
- Pages with no render add 143 3.3 notes (0.035), mostly cross-staff beams.
- The whole scan charge on all dev pages is 3.2 0.022 and 3.3 0.049.

Named:
- **Main notes read as graces (8 notes, 0.009) are the beam review's heavy grey beams (3.1).**
  - Off: beam-only binarize fixes 8 of 8.
  - On: heavy two-tone beams on the render break 5 of 8, and plain heavy beams 4 of 8, mostly as a gained level.
  - 1210: fixes 7 of 8 on the stored reads and breaks 0 of 8 under the repro.
- **Polish 017 (a slashed grace under a double beam, 8 notes, 0.014): off-only causes.**
  - Bar 23 is fixed by thinning or binarizing the printed beams; whiting out the grace changes nothing.
  - Bar 21 is fixed by whiting out the grace; beam edits leave it wrong.
  - Nothing on the render switches it on: heavy beams, a slur below as printed, and stems all break 0.

Not the cause:
- **Cross-staff groups.** On 243 held-out clean groups they are read wrong 66% of the time, against 6%. Redrawing them on one staff gives 64%, and 1210 gives 67%.
- The failure is the group or its voice being dropped, in systems that are hard overall: other groups in them are wrong 21% of the time.

Unknown:
- 087's 32nd and rest groups (0.005): thinning fixes 4 of 7, and 1210 is the same;
- p14 graces read as main notes (0.003);
- beams left open and events lost (0.008);
- Heller's 3+3 secondary beams (render-only).

Labels (mix1207, 350,793 systems):
- grace inside a beamed group 4.55%, mostly the beamed_graces sets;
- grace beside 4.53%;
- rest inside 3.01%;
- across the staves 3.19%;
- across a barline 0.17%.

GPU 13.4 min. Peak memory 6.0 GB (scoring, under an 8G cap).

### 2026-12-14 Problem Review: hidden rests (https://claude.ai/artifact/PC2RT5XNJxxwKcdfwm4nje)

Code frozen at f6bc9e4; default reader, `--no-meter`; pinned 12-13 print gold. scratch/2026-12-14_pr_hidden_rests/.
- Bars where a voice falls silent with no rest drawn: 385 of 2,311 judged scan bars on the 95 faithful dev pages, 53% wrong vs 16% for other bars (renders 38% vs 4.7%). The problem (first mistake on the silent staff): 181 bars, **0.870 pooled [0.425, 1.462]** of 2.250 placed (P 0.560 / V 1.180).
- Edit test (render, every silence drawn, 58 pages; null pixel-identical, reads 1,440/1,440 equal): fixes 45 of 133 problem bars, 0.126 pooled; breaks 39 of 203 right hidden-rest bars; control bars 5 fixed / 5 broken.
- Causes (scan points): hocket 0.343 (drawing breaks 24/29; 80% Op.38 p005–007 + Czerny p046, two-voice encoding of one printed figure, needs a ruling); 3+ voices 0.169 (0/16 fixed, unknown cause); late start 0.145 (11/27 fixed); silent voice written first 0.083 (20/25 fixed, confirmed; P(silence) 0.24–0.27); small cells 0.13.
- Dev gold holds hidden silences on 10.9% of staff-bars (0.4% spelled forward) vs 1.1–1.5% in the main training sets (~50% forwards). No builder draws what its label hides.
- 4x partial-voice pilot: P(silence) at 1,293 dev silences 0.57 vs plain 0.56 vs default 0.56; at silent-voice-first silences 0.27/0.27/0.27. Exposure did not move it.
- GPU 27 min; peak memory 4.9 GB (scoring).

## 2026-12-14 Crossing and interleaved voices: root causes (no training)
Doc: https://claude.ai/artifact/FQfMKdBWcfc2QkzGYQ942T. Folder scratch/2026-12-14_pr_interleaved_voices/, code at f6bc9e4.
Default reader (mix1207 + crop_model_own, --no-meter). Stored dev reads: scans new.E, stem-fixed renders render.E (95 faithful pages).

Shapes by rule on gold (shapes.py): crossing at an onset, crossing a held note, interleaved, apart. Each is split by
**partial voice** (a voice silent for part of the bar, no rest drawn).
- **Crossing alone is not a cause.** With full voices, crossing bars get a wrong-voice head about as often as apart bars:
  render 1/149 vs 0.1%, held-out 1.6–2.8% vs 1.9%.
- **The failures need a partial voice.** 39 of the 40 render crossing failures have one. Crossing at an onset with a partial
  voice is wrong-voice in 44% of render staff-bars (22/50) and 29% of held-out (12/42), against 17–18% for partial voices
  that stay apart.
- **The held-out gap is the mix.** Crossing-at-an-onset bars have a partial voice in 60% of dev bars but 14% of held-out.
  Training has plenty of crossing with a partial voice (44–70% in the augmented sets); base pdmx and held-out have few.
- **Cost:** crossing and interleaved staff-bars carry 0.515 of 3.02 pooled on scans and 0.378 of 1.41 on renders; 0.364 and
  0.321 of that are on bars with a partial voice. Wrong-voice heads are 0.077 and 0.123 of it.
- **On/off, the 40 render failures redrawn** (null 37/40 wrong-voice, control = both voices down an octave):
  - onset crossings (22): control 15, crossing removed 8, silence drawn 17, both 8. The crossing is causal for about a
    third; drawing the silence does not help.
  - interleaved (13): control 11, silence drawn 5, crossing removed 7, both 2. Mostly the hidden-rest problem.
  - 11 of 39 stay wrong-voice with both edits: unknown.
- **Unknown, scan-only:** 10 interleaved full-voice bars are wrong-voice on scans, 0 on renders. 6 of them are one Spec 5
  page (IMSLP853965 p014: a grace figure beamed into voice 2) and 2 are SIBLEY p009 (clef change).
- **Not measurable on dev:** held-out stems drawn per pitch at a crossing, 14.7% vs 0.5% per voice. Dev renders draw stems
  per voice.
- Recommendation: 1 child review, on onset crossings with a partial voice (causes 1 and 3).

GPU 9.7 min (8.1 of them in a full seq_pages pass, stopped as too slow at 2.6 pages a minute). Peak memory 7.1 GB
(scoring Spec 5 under an 8G cap).

### 2026-12-14: stem loose ends: one dev-gold renderer, render numbers rechecked on stem-fixed reads, shared-beams stem labels (diagnosis; no training)

Times US Eastern. Work: scratch/2026-12-14_stem_loose_ends/ and scratch/dev_renders/. The user approved both tasks at about
15:20. CPU only: no GPU, no new reads, no repo changes. Follows the stem Solution Review
(https://claude.ai/artifact/BN4xHWen8ModSmMGmMAcag, scratch/2026-12-14_sr_stem_cue/).

**One dev-gold renderer** (`scratch/dev_renders/`: `render.sh SET OUT [PAGE...]`; README says every dev-gold render uses it, and why).
- `pitch_stems.py`: the rule of voice_edits.stems_forced "bypitch". `gold_xml.py` and `render_pages.py` take an output folder.
  `code/` is `git archive 450db04 eval train`. `counts.json` holds the stored bars per system.
- Check: with the 12-11 Polish gold that the stored renders drew, Polish 003, Polish 005 and Spec 5 31761040752289__195
  come out **byte-identical** to the multi-voice review's stem-fixed PNGs, with identical layout.json. The gold MusicXML
  differs only in music21's random part id.
- The whole dev set was not redrawn. The README points to the stored stem-fixed renders and reads (stem_render/), and
  notes the six faithful Polish pages whose gold changed in the 12-13 rulings: 022, 055, 057, 066, 070, 087 (slurs, plus
  one voice-order swap on 022).

**Pitch review's render-side grouping charge, on the stem-fixed reads** (its pitch_charges.py and causes.py copied; its
scorer and gold of f6bc9e4; 95 faithful pages; paired 95% page bootstrap). The control "nostem" re-reads the same
voice-number renders with the same 450db04 code as the stem-fixed reads. It reproduces the review's rows exactly
(difference 0.000 on every row).

| render-side charge | voice-number stems (review) | pitch-convention stems | paired change |
|---|---|---|---|
| grouping (mis-paired), pooled | 0.069 [0.038, 0.106] | **0.041** [0.024, 0.064] | **-0.029** [-0.061, +0.000] |
| grouping, Polish / Spec 5 | 0.054 / 0.085 | 0.025 / 0.056 | -0.028 / -0.029 |
| of which notes of different onsets paired | 0.028 | 0.014 | -0.014 [-0.033, +0.002] |
| of which a rest paired with a note | 0.015 | 0.007 | -0.007 [-0.022, +0.003] |
| undo of pitch charges on pairs at different onsets | 0.052 | 0.029 | |
| pitch, all axes | 0.134 | 0.105 | -0.029 [-0.067, +0.006] |
| state / name / accidental | 0.036 / 0.016 / 0.012 | 0.039 / 0.013 / 0.013 | each within ±0.003 |

The Solution Review projected about 0.035. The fall is 42%, all of it in the grouping axis. Grouping charges went from 209 to 125.
- Not covered by the stored reads: the 44 pages with a cross-staff beam print fix (the review's "all 139 pages" render
  pitch of 0.152). The stem-fixed set holds only the 95 faithful pages.
- Not covered either: the review's edit-test reads (clef, grace, degrade, placebo), which drew voice-number stems.
- Not recomputed, though the stored reads would allow it: its head-level redraw split (scan 0.164 / 0.012 / 0.025) and
  the 0.87% against 0.15% head rates.

**Other render-based numbers that depend on multi-voice stems** (other_numbers.py, eng/stem_nets.py; pinned scorer; 95
faithful pages; stem - nostem paired):
- render_vs_scan (12-11):
  - clean total on faithful pages: 1.60 (12-11 renders); 1.518 with stems by voice number; **1.400** with stems by pitch.
    The share of the scan falls from 65% to 57%.
  - Error kinds that move: beam 0.064 → 0.030 (**-0.034** [-0.065, -0.010]), pitch 0.134 → 0.105 (-0.029 [-0.070,
    +0.006]), hidden tuplet missed 0.140 → 0.119 (-0.021), hidden tuplet extra 0.050 → 0.036; voice 0.253 → 0.262 and
    notes missed/extra 0.344 → 0.334, both unresolved.
  - Its aug and short looks and its all-pages rows have no stem-fixed reads: not recomputed.
- engraving_vs_music (12-13), by undo:
  - music / engraving 1.518 / 0.944 → **1.400 / 1.063**.
  - By kind, music gain: beam 0.064 → 0.030 (-0.034 [-0.065, -0.011]); hidden tuplet 0.200 → 0.162 (-0.038 [-0.101,
    +0.013]); pitch 0.135 → 0.108; voice 0.260 → 0.277 (+0.017 [-0.099, +0.178]).
  - The engraving shares grow by the same amounts: pitch +0.073 → +0.100, beam +0.051 → +0.085, hidden tuplet +0.061 → +0.099.
  - Its all-pages rows (139) are not covered.
- render_root_causes (12-13), each class's membership fixed (the 12-11 classes):
  - voices on a staff 0.336 → **0.175** (-0.160 [-0.287, -0.064]; reproduces the multi-voice review);
  - unknown cause, symptom pitch 0.116 → **0.061** (-0.055 [-0.128, -0.000]);
  - partial voices 0.413 → 0.416 (+0.004 [-0.126, +0.210]): **unchanged**;
  - notes between the staves, grace notes, clef change: within ±0.011;
  - bars outside every class 0.184 → 0.281 (+0.098 [+0.004, +0.190]). Nearly all of it is Spec 5, much of it the one
    unstable Czerny page.
  - The table's classification itself (guided decodes) and its edit tests were not redone: they need new GPU reads.

**Shared-beams cross-staff stem labels.**
- Code (train/seq/shared_beams.py, `across`): the moved notes lose `<stem>`. OLiMPiC's Linearizer writes `stem:` only where
  `<stem>` is present and differs from the voice's last stem word. So a moved note's label inherits the stem of the run
  note before it, while Verovio picks the drawn stem.
- By eye, 20 seeded crops with a moved note (`shared_beams/look/uniform_*.png`), 86 moved notes: 85 drawn as labelled,
  1 not (pdmx 019805/s1 bar 2: B4 labelled down, drawn up).
- At scale, all 12,675 samples of the four `*_shared_beams_full_arcs2` sets (`moved_stems.py`). Each label is redrawn by
  Verovio with the moved notes stemless, and each drawn stem is read from the SVG.
  - 5,184 samples hold 31,808 moved notes.
  - The redraw's stem differs from the label on **168 of 31,691 (0.53% [0.46, 0.62])**, in 103 samples (2.0% of the
    samples with a moved note). It finds no stem on 117 notes.
  - The redraw's own noise, measured on run notes that keep an explicit stem: 0.25% [0.20, 0.31].
  - By eye, 10 seeded disagreeing samples: 10 notes really differ in the training crop, the redraw was wrong on 2, and 3 are unclear.
  - So about 0.4–0.5% of moved notes carry a wrong stem word: about 140 notes in about 100 samples, roughly 0.03% of
    the mix's samples.
- Where it happens: the run note before the moved one stems toward the other staff, so Verovio puts the beam between
  the staves, and the moved note stems toward that beam, the other way from the inherited word.
- Base rate: in pdmx_xs_rests_arcs2, which shared_beams never touches, 30 of 56,727 samples hold such a group.
- **Fix (not applied):** keep the moved notes' `<stem>` (delete the removal in `across`), or set each to its run's stem.
  The label then states what Verovio is told to draw, by construction. Writing Verovio's drawn direction into the
  label would need the SVG at build time, which is more code for the same result. The size is too small to justify a
  rebuild of its own: take the fix with the next rebuild of the four sets.

Peak memory: 6.6 GB (pitch_charges, Spec 5); scoring 4.7 GB, undo 6.2 GB, renderer 2.1 GB, shared-beams redraw 1.2 GB.
Each ran under an 8 GB cap. Scoring ran under score.lock with 4 jobs.

A first scoring pass failed on every page: the frozen scorers had no NW_DATA. Its rows are kept in failed_first_run/; lib.sh now sets NW_DATA.

## 2026-12-14 Solution Review: silent voices the print does not draw (phase 1 draft, no results yet)

Asked for by the user on 2026-12-14 at about 16:50 ET. Doc: https://claude.ai/artifact/6C3ekCuZX9EnjAfc8HRKTy. Folder: scratch/2026-12-14_sr_silent_voices/.

- Covers two Problem Reviews: hidden rests (https://claude.ai/artifact/PC2RT5XNJxxwKcdfwm4nje; causes late start, silent voice written first, both ends or mid-bar, end filled) and crossing/interleaved voices (https://claude.ai/artifact/FQfMKdBWcfc2QkzGYQ942T; onset crossing over a silent voice, interleaving over an unseen silence). Hocket (awaiting a ruling) and 3+ voices are out of scope.
- Phase 1 only: seven candidates (silence-free target with counting restoring the silence, in two variants; drawn "ghost" rests in training images; failure-shaped training data; the silence placed after the reader; one spelling and voice order; a column-major label; live with it) and ten key questions (Q1-Q10), awaiting the user's review before any answer.
- No training, no GPU, no repo change. Peak memory: negligible (no heavy step).

### Addendum 2026-12-14 ~17:50 ET: phase 2 (approved by the user ~17:10 ET)

Doc updated in place (same link). Frozen code f6bc9e4 (code/, git archive). Default reader l_system_mix1207_100k, 95 faithful dev pages, the hidden-rests review's first-mistake judge.

- **Onset buckets** (onset_buckets.py; per gold note on multi-voice staves, first-mistake rate, 95% page-resampled intervals): S sequential 0.8% [0.6, 1.2] renders / 1.9% [1.3, 2.6] scans; A after a hidden start silence 8.4% [4.1, 12.7] / 7.0% [2.9, 12.1]; A after a mid silence 2.5% / 2.1%; E before a hidden end silence 9.4% [3.8, 16.1] / 12.8% [4.9, 22.4]. A failures are length/onset errors (renders 18 of 26), not wrong-voice heads (1). E: 6 of 20 scan failures fill the silence with another voice's head, 5 write a drawn rest. In count S still dominates (A+E = 41 of 132 render, 42 of 239 scan first mistakes). Unplaceable departures counted LOUD (35 render, 81 scan).
- **x-alignment shift test** (arms.py: canonical renderer, notes moved 1.5 interlines in the SVG; null pixel-identical to the stored render on 56/59 pages, 3 changed with the 12-13 gold rulings left out): the reader does not size a silence from alignment. Moving the next head: P(length) 0.58 → 0.57, top-1 changed 1/25, P(next head) 0.79 → 0.52. Moving the partner: nothing changes (0/25).
- **Ink** (Q9, 239 in-scope silences): a 25% grey rest is already read as a drawn rest (top opener 62%; 82% at full ink); P(print-object:no) 0.45 → 0.21 → 0.10.
- **Spelling** (question c): P(next head) 0.78 vs 0.78 and P(length) 0.62 vs 0.61, hidden vs forward; continuations differ (49% vs 77% scans) because the hidden rest's staff word is misnamed at 40% of start silences; the reader already writes ~85% of leading silences as forwards.
- **Q4 headline** (scan reads transformed, paired by page, other pages 0): B +0.011 [0.005, 0.018], gap +0.033 [0.023, 0.043] pooled, both worse.
- **Counting** (Q3/Q4): stripping silences (A) is uniquely right for 10% of gold voices and breaks 62-65 in-scope read bars; length-free marks (B) 70% unique, and fix 0-3 / break 6 bars on reads; the gap step fixes 1-5 / breaks 3-4.
- **Q1**: in-scope wrong scan bars 0.364 pooled; the silence's own family (space) 0.014, note missed/extra 0.093, voice 0.048, hidden tuplet 0.063.
- **Q2** (20-page gold edits): deleting hidden rests +0.535 pooled [0.295, 0.851]; respelling as forwards +0.125 [0.004, 0.344]; drawing them +4.59 [2.54, 6.97]; dropping end silences ~0.
- **Positions and training** (facts.py): dev start 253 / mid 397 / end 339 stretches, 30% of voices with 2+; the pool and mix sets are not short of start silences with full partners (63-94%); mid silences in training are mostly shared_beams hockets.
- **Recommendation: candidate 2.8, pairwise alignment** (the next head after a start/mid silence names its partner `with:PITCH`, a certain post-step computes the silence; written only where the rule reproduces gold: 88% of in-scope start/mid silences). Carried on the next base-model run, judged on the A-bucket rate; alone, 2.7. Expected −0.04 pooled [−0.07, 0.00], below seed noise.
- GPU: 9 runs, 7 min total (gpu_minutes.log). Peak memory: scoring 6.7 GB, probe 4.4 GB, arms 2.4 GB, facts/transforms < 1 GB. No training, no repo change.
- **Relational onsets** (the user's widening of 2.8, anchors.py on dev gold): after a start silence, a head of another voice sits at the A note's onset 72% of the time (mid: 21%, mostly hockets); `with:PITCH` repairs to gold's onset for 163/243 start and 80/391 mid A notes (93-98% of those with a head); `sync:up/down` only 5-7% (repair cannot see columns); voice/event pointers need counting; anchors on every note add 6.7% to the target. Round trip lossless on 183/195 anchored bars (the rest chain through a partial voice: builders anchor only bars that round-trip). Anchors shorten dev targets by 0.7%.
- Also published the mechanism into both Problem Reviews (hidden rests section 3a; crossing section 3.2a, where onset crossings fail at sequential notes, 6% per note on renders, while interleaved bars fail at the note after a start silence, 11%).

### 2026-12-14 Problem Review: turn-taking figures (hockets)

Review: https://claude.ai/artifact/XMcAAsZPoJN5gubxuPFDuh. Work in scratch/2026-12-14_pr_turn_taking (code frozen at f6bc9e4).
Reader: the default (l_system_mix1207_100k + crop_model_own), stored scan reads, edit-test reads `--no-meter`. CPU and 2 GPU minutes; no training.

- **Cost.** Turn-taking bars (rule on dev gold: two voices that never sound together, each sounding in the other's silence, with at least one handoff) cost 0.586 [0.302, 0.944] pooled points (Polish 0.162, Spec 5 1.009), on 419 bars of 61 pages. By kind:
  - shared beam: 0.173;
  - two-voice with rests drawn: 0.171;
  - hidden, across staves: 0.149;
  - hidden, same staff: 0.093.
- **Edit test** (clean renders, one condition changed per arm):
  - Op.38 p005–007, 53 bars, notes moved onto one staff: dropped bars fall from 18 to 3.
  - Op.38, beamed as one voice: read as drawn in 36 bars, against 1; dropped bars fall to 10.
  - Op.38, every silence drawn as a rest: worse; wrong onsets go from 7 to 34.
  - Czerny p046: drawn as one line, 0 of 106 figure notes are missing. With the voices stemmed apart as the scan draws them, 77 are missing; with the chords also taken out, 49; with rests also drawn, 69.
- **Gold question.** Merging the hidden pairs into one voice:
  - pooled change −0.024. Czerny p046 (−0.061 on the Spec 5 mean) is all of it, and that page's print draws two voices stemmed apart, so gold is right there.
  - Op.38 p005–007: unchanged, because the scorer splits voices by staff.
  - Held-out: 011232 falls from 7.130 to 5.408 (its label splits one printed line); 011207 moves only from 16.711 to 16.460.
- **Training convention.** Across the staves, training labels write the figure as one voice 6 to 25 times as often as two. For example, the shared_beams sets have 145–170 one-voice bars per 1,000 against 6–7 two-voice. Dev gold always writes two voices. The scorer splits voices by staff, so the conflict costs little.
- **Unknown causes:** the shared-beam figures (pages never judged) and the drawn-rest pairs that lose a voice.
- **Recommended child reviews:** shared-beam figures; voices stemmed apart on one staff.

### 2026-12-14 20:05 ET - Problem Review: a figure handed across the staves, rests hidden (child of turn-taking)

Doc: https://claude.ai/artifact/2hgK3EfEjgbWcAtdTETdLR (scratch/2026-12-14_pr_turns_across_staves). Single reader, --no-meter, frozen f6bc9e4.

- Size: 111 dev bars on 21 pages, 0.149 [0.036, 0.312] pooled on scans (Polish 0.011 / Spec 5 0.288); on the 8 faithful pages 0.121 on scans, 0.081 on clean renders. By eye: the lone form (Op.38 p005-008, lone flagged 16ths handed to the treble staff) 59 bars, 0.115; whole beamed groups handed across (Op.102 p005 and 10 others) 43 bars, 0.024; not a figure 9 bars, 0.010.
- Cause (edit test, Op.38 p005-007, 53 bars, 835 figure notes): the lone flagged note joined to nothing. Drawn under a beam between the staves with the staff change kept, missing notes 191 -> 18, dropped bars 18 -> 2. Staff change removed but note still flagged: 183 missing (drops become timing errors), so the parent's staff-change cause is not a cause. Melody removed: 200. Read noise between near-identical drawings: about 65 notes.
- Mechanism: never written on the wrong staff. Lost lone notes are skipped (the next bass note written in their place; on the clean render, teacher-forced top-1 is the next bass note at 40 of 155 lone steps) or replaced by a hidden rest with no treble voice following (scans). Written inside the bass voice (training's one-voice form) they are lost 0 of 44 times; layer-1 attention then stays on the bass staff (93% of steps).
- Training: lone flagged excursions 0.9 per 1,000 training bars (about half false positives by eye) against 30 per 1,000 lone beamed; dev gold 34.8. No held-out instance.
- Recommendation: 0 child reviews; next step is a Solution Review (synthetic lone flagged cross-staff notes).
- GPU 7.5 min; peak memory 1.9 GiB (probe).

### 2026-12-14 Problem Review: voices stemmed apart on one staff

Review: https://claude.ai/artifact/7z4yjW2dhGLDiMQZLucVpv (child of the turn-taking review). Work in
scratch/2026-12-14_pr_stemmed_apart (code frozen at f6bc9e4). Reader: the default, `--no-meter`. 36 GPU minutes; no training.

- **Render fix.** dev_renders/pitch_stems.py now stems apart two voices that take turns. Before, with 3+ voices, every
  voice but the highest was stemmed down, so Czerny p046's two figure voices drew as one line. On the 139 dev pages only
  Czerny p046 b0-7 changes. Check pages (Polish 003, 005, Spec 5 195) are byte-identical. Known and left alone: the
  mean-pitch up voice is wrong in Polish 012 b9 (chords against a figure).
- **Size.** By rule on gold and then by eye: 22 bars of the form on 3 pages (Czerny p046, Czerny p071, Heller Op.45
  p048). They cost 0.129 [0.000, 0.375] pooled points on scans, Czerny p046 0.116 of it. 40 more bars are beams across
  the staves (0.067, for the shared-beam child).
- **Transfer.** Held-out PDMX pieces in training's same-staff form read well: 136 of 149 instances as drawn, 3.5% of
  notes missing (Czerny: 73%). Czerny's form differs. It opens off the beat (100%; training 5%), each voice has one beam
  over 2+ beats (100%; 5%), there are chords on the staff (100%; 2%), and the voices are 2 steps apart (7). Both of the
  first two occur together in 17 of 4,654 training instances.
- **On/off (Czerny p046 b0-7, clean render, figure notes missing):**
  - as drawn: 77 of 106;
  - training's beams, rests, uncrossing and no chords: 87;
  - plus an on-beat opening: 20 of 121;
  - beams by beat + on-beat + no chords: 12 of 121;
  - dropping any one of those three: 34 to 87;
  - rests, crossing and spread do not matter.
- **Unknown cause:** Czerny p046 b8-13 (0.047), where the lone flagged 16ths stemmed up are dropped; and Czerny p071
  (0.013).
- **No child reviews.**

## 2026-12-14: Problem Review, shared-beam figures (child of turn-taking)

Doc: https://claude.ai/artifact/RKaygujQVi5ChbzUu8CKKS. Folder: scratch/2026-12-14_pr_turns_shared_beam. Code f6bc9e4 (git archive),
default reader l_system_mix1207_100k average_100000 + crop_model_own, `--no-meter`, single reader.

- Size: bars with a figure handed between the hands under one beam across the staves cost 0.173 pooled on 148 bars
  of 33 pages (Op.53 p017 0.067). On the scan, 51 of those bars fail (dropped or timing; 0.110).
- These pages had no clean render because a MusicXML <beam> belongs to one voice, and gold writes the figure as two voices.
  The figure written as one cross-staff voice breaks Verovio 6.4's MusicXML import (chords lost). print_beams.py draws
  the print's beam in MEI instead: 239 of 263 beams fixes drawn, 141 of 148 bars drawn as printed, checked by eye on 9
  pages. With no fix marked, the render is pixel-identical to the canonical one. Gold and labels are unchanged.
- Scan against the print render (137 bars judged on both): 38 fail on the scan only (0.075), 9 on both (0.022), 7 on
  the render only (0.009), and 83 on neither (0.029, charges for slurs and rests). The reader reads the figure right on
  a clean render: 16 of 139 bars fail there.
- The canonical render (flags) fails 101 of 139, against 16 for the print render: the print's beam helps the reader.
- Arms on the 10 pages where print fails:
  - one_staff (no crossing) fixes 8 and breaks 11;
  - no_chord fixes 4 of 16 and breaks 1;
  - scan_tones (Op.53 p017 in the scan's grey and grain) fails 3 of 29 (print 4, scan 29).
  So contrast and grain are ruled out. The staff gap is ruled out by data (Op.53 9.6 against 10.3 interlines; Op.85 p001
  at 9.8 fails nothing).
- Label convention: the reads already write the figure as one voice across the staves (80 of 93 scan bars). The scorer
  doesn't charge it, and merging gold makes the score worse by 0.020 pooled.
- Unknown: Op.53 p017 scan-only (25 bars, 0.057; symptom: the alternation of chords and A#3 misread, chord notes
  dropped) and 13 other scan-only bars (0.019; Op.85 p002 system 0 read off the beat). Not tested: the engraving's shapes
  (head size, beam thickness, chord-stack spacing). Not read for lack of GPU budget: no_third, wide, up, engraver
  (renders built).
- GPU 34.7 min (gpu_minutes.log). Peak memory: 1,847 MiB per read, 300–400 MiB per render page, 2,394 MiB for one
  early pooled render run (killed).

## 2026-12-14 Solution Review: turn-taking forms the builders never draw (phase 1, no training)

Approved by the user on 2026-12-14 at about 21:00 ET. Covers the across-staves review's causes 3.1/3.2 (lone flagged note on the
other staff; Op.38, 0.115 pooled) and the stemmed-apart review's 3.1 (beat-straddling figure; Czerny p046 b0-7, 0.069) and 3.2
(lone flagged 16th stemmed up, unattributed; 0.047): 0.231 pooled in scope. Doc: https://claude.ai/artifact/97P7u5Bpf1MKgeyVUVDT1y.
Folder: scratch/2026-12-14_sr_turn_forms.

- Solutions listed: shared-beams extension (across flagged, off-beat, beams over beats, third voice kept, lone flagged voice),
  real-form mining from PDMX and training sources, synthetic figures in synthetic_bars, mix weights, label convention (one voice
  vs voice per stem group, a choice inside the others), live with it.
- Eleven key questions (Q1-Q11): real-instance counts, prototype repro on ~200 GPU-read systems, mechanism match, label cost,
  expected gain against seed noise 0.09-0.15, why exposure differs from the failed 4x partial-voice pilot, the shared_beams
  Retrospective, guardrails, set size, the sibling rests-drawn review, builder acceptance rates.
- Phase 1 only: no answers yet; waits for the user's review. No GPU, no training, no repo changes.

### 2026-12-14 — Problem Review: two voices take turns, rests drawn (child of the turn-taking review)

Doc: https://claude.ai/artifact/3fRE39tJKvF6k1CdKe17yL (scratch/2026-12-14_pr_turns_rests_drawn/doc.md). Single reader
(l_system_mix1207_100k + crop_model_own), `--no-meter`, frozen code f6bc9e4. No training, no repo changes.

- **Size (scans, pooled OMR-NED on the pair voices less the label floor):** 0.171 [0.053, 0.323] on 148 bars of 22 pages.
  Czerny p046 b8–13 0.060 (6 bars; b0–7 are charged under "hidden, same staff"); 138300 p014 0.027 (24 bars);
  Czerny p039/p049/p071 0.051 (18 bars); 17 other pages 0.033 (100 bars).
- **Pairs:** on scans 97 of 132 read as gold, 15 late (timing), 20 dropped — 16 of the dropped on Czerny p046. The parent's
  "35 a voice missing" lumped timing with dropped; 138300 p014 drops nothing (10 late). Renders: 138300 23 of 24 as gold,
  Czerny p046 0 of 20. Held-out PDMX renders (land_meter): 285 of 346 pairs as gold (82%), like dev renders off p046 (81%).
- **Cause 1, graces stemmed down in a voice sharing its staff (138300 p014):** the scan draws the middle voice's grace 32nds
  stems down; the reader writes them as plain 32nds and the 8th lands a 16th late. Edit `grace_down` on the clean render:
  as gold 23 → 6 of 24, timing 0 → 18. Teacher-forced p(`grace`) at the first middle-voice grace: 0.00–0.04 (scan,
  grace_down) vs 0.72–0.93 (null). Training: 0 of 367 graces in a staff-sharing voice are stemmed down.
- **Cause 2, lone flagged voice beside a busy figure (Czerny p046 b8–13):** the upper voice (one flagged 16th per beat over
  the lower voice's triplet pairs) is dropped on scan and render. Edit `no_lower`: missing flagged pitches 24 → 8 of 24
  (the rest late: hidden-triplet counting). `rests_hidden` (17 of 24) and `tuplets_shown` (24 of 24) do not help. Training:
  2 such bars in 295,608.
- **Ruled out:** drawn rests (hiding them hurts 138300: 23 → 1 of 24), main-note stem direction, hidden tuplet numbers,
  rarity of the kind in training (20.65 rests-drawn pairs per 1,000 bars).
- **Unknown:** Czerny p039/p049/p071 (lower voice lost or late on the renders, 0.051); recommended as 1 child review.
- GPU 10.3 min (17 holds); peak memory 1.76 GB.

## 2026-12-14 Solution Review: turn-taking forms the builders never draw (phase 1 + phase-2 evidence; no training)

Approved by the user on 2026-12-14 at about 21:00 ET. Phase 1 is not yet reviewed by the user; phase-2 measurements were run
at the coordinator's request while the user was away, and no solution is chosen. Doc: https://claude.ai/artifact/97P7u5Bpf1MKgeyVUVDT1y.
Folder: scratch/2026-12-14_sr_turn_forms. In scope: Op.38's lone flagged note across the staves (0.115 pooled), Czerny p046's
beat-straddling figure (0.069) and lone flagged voice (0.047-0.060, now with on/off evidence from the rests-drawn review);
candidate addition: graces stemmed down beside another voice (138300 p014, 0.027).

- Real instances (Q1): in 16,875 training-eligible PDMX scores (611,362 bars) the lone flagged form across the staves is written
  in 166 bars (0.27 per 1,000; 38 pieces, top 3 pieces 52-64%); Czerny's full form in 21 bars (mostly hymn settings). Dev gold:
  34.8 per 1,000. Mining real scores cannot supply the forms.
- Prototypes (Q2, Q3): four new shared_beams forms (scratch only) drawn from held-out PDMX scores, 282 crops read by the default
  reader (meter_reads clean, under 1 GPU minute). Figure notes missing: across_flagged 52.1% [38.7, 63.8] vs existing across
  20.5% [9.4, 33.3]; offbeat_long 71.3%, czerny 74.2% vs existing same-staff 13.7% [6.5, 23.6]; lone_voice 40.8%. Mechanism
  matches dev for across_flagged (lone notes skipped: 29 of 89) and the off-beat forms (two voices read as one: 39 of 64,
  35 of 57); lone_voice loses both voices alike, unlike dev (needs the triplet-pair drawing).
- Labels (Q4): keep today's conventions (one voice across the staves costs 0.000 on Op.38; two voices on one staff).
- Supply (Q11): each new form can take 9-42 bars per 1,000 of PDMX, from 511-1,635 scores (existing across: 15 per 1,000).
- Estimates: dev gain 0.07-0.17 pooled if taught (Spec 5 only), inside one seed's noise: judge on the targeted measure
  (dev figure notes missing on these bars + held-out prototype cells, about +/-10 points per form). Dose about 2-3k systems a form.
- Q7 waits on the shared_beams Retrospective (held-out: +28 / +50 points of bars right with the sets).
- Peak memory 3.4 GB (Q1 count); GPU under 1 minute. No repo changes.

- 2026-12-14 21:30 ET follow-up (stemmed apart): the fixed-stem render costs 0.107 [0.000, 0.321] pooled on the form (Spec 5 0.214), against 0.129 on scans and 0.138 on the old render. Czerny p046 b0–7 now cost 0.069 on the render, the same as on the scan; the old rule charged 0.098 because it drew the two voices as one line. The first scoring run failed (NW_DATA not exported, page charged 100) and was rescored; size.py now stops loudly on an error row.

## 2026-12-14 Retrospective: shared_beams figure sets (cause 3.3, "beam count differs, head right")

Doc: https://claude.ai/artifact/2vEwQgj6v54G8yKGddjYsk (Problem Review QsA41QUjGnYogbyGovQ8vh, Solution Review EnGJcM5d8wrGHRZ4QpZJm1).
Work: scratch/2026-12-14_retro_shared_beams (README.md). No training; no dev rereads. Code frozen at f6bc9e4.

**Verdict: Keep, with follow-up.** The sets teach the figure on held-out renders. On dev the cause did not move because of them.

Dev method: stored greedy own-crop reads (12-04 layouts), each written by f6bc9e4's page rules with counting off, scored
with Voicing + whole page on 12-13 Polish print gold and frozen Spec 5 gold. Pooled = mean of the sets; paired page bootstrap.
Pooled numbers are counting-off numbers, not the headline.

| Reader | Sets | Polish | Spec 5 | Pooled | 3.3 beam units | Op.53 p017 5 bars | Czerny p046 b7 | Shared-beam slice |
|---|---|---|---|---|---|---|---|---|
| dpo_control | no | 2.807 | 3.851 | 3.329 | 12 | 162 | 73 | 0.183 |
| l_system_100k s0 | no | 3.111 | 4.744 | 3.927 | 8 | 160 | 57 | 0.239 |
| l_system_100k s1 | no | 3.269 | 4.436 | 3.852 | 0 | 218 | 58 | 0.221 |
| l_system_100k s2 | no | 2.863 | 4.615 | 3.739 | 8 | 149 | 63 | 0.225 |
| mix1202 | yes | 2.772 | 4.242 | 3.507 | 8 | 126 | 58 | 0.203 |
| mix1207 | yes | 2.730 | 3.648 | 3.189 | 9 | 146 | 58 | 0.173 |
| mix1210 | yes | 2.633 | 3.763 | 3.198 | 6 | 143 | 58 | 0.184 |

- The class recount reproduces the review on its own reads (dpo_control beam 4, 11-24 scoring): 28 units, 15 / 3 / 10.
  Before the sets it was already 0-12, because the extra_beams_dropped rule was removed (11-30) and crop E landed.
- Shared-beam slice, mix1202 minus s0 / s1 / s2 / dpo: -0.036 [-0.109, +0.034], -0.018 [-0.088, +0.057],
  -0.022 [-0.098, +0.038], +0.020 [-0.032, +0.081]. No interval excludes 0.
- Pooled, mix1202 minus s0 / s1 / s2: -0.420 [-0.719, -0.136], -0.345 [-0.612, -0.076], -0.232 [-0.519, +0.055].
  This is the whole 12-02 mix (+10.1% new data, augmentation fix), not the sets.
- Czerny p046 bar 7 is about 41 voice units (second voice dropped) for every reader. Op. 53 bar 6 is 5 units under
  mix1202 alone; the later readers don't keep it.

Held-out: the training builder's `--shared-beams` on 624 held-out PDMX scores gave 396 crops (294 across bars, 469
same-staff, 880 other). Greedy reads; percentage of bars exactly right:

| Reader | Across | Same staff | Other |
|---|---|---|---|
| dpo_control | 2.4 | 0.0 | 49.4 |
| l_system s0 / s1 / s2 | 4.4 / 4.4 / 3.4 | 0.0 / 0.0 / 0.0 | 55.8 / 51.9 / 52.7 |
| mix1202 / 1207 / 1210 | 32.7 / 31.6 / 33.7 | 50.1 / 52.0 / 51.4 | 60.2 / 60.5 / 60.0 |

- mix1202 minus s0: across +28.2 [+22.0, +34.8], same staff +50.1 [+43.6, +56.7], other +4.4 [+2.1, +6.7].
- Later mixes are within +-2 points.

Confounds:
- No pair differs by the sets alone: mix1202 also has broken beams, accents and the augmentation fix.
- There is one seed per mix recipe. The seed spread is 0.19 pooled and 149-218 units on Op. 53's bars.

Follow-up:
- Czerny's form: Problem Review "voices stemmed apart on one staff" (https://claude.ai/artifact/7z4yjW2dhGLDiMQZLucVpv).
- The non-Op.53 0.106 of the slice: "Problem Review: shared-beam figures" (in progress).
- The moved-note stem-label fix goes in at the next rebuild.

Resources:
- GPU: 8.1 min under gpu.lock (held-out reads only).
- Peak memory: 5.3 GB (ned_costs, Spec 5) under an 8 GB cap; held-out build 1.25 GB.
- Scoring: about 2 h 10 min at 4 jobs.

## 2026-12-14 Solution Review "turn-taking forms": prep work before the user's review (no training, no choice)

Run at the coordinator's request while the user was away; CPU plus one short GPU read. Doc (updated, still no solution chosen
and no pilot design): https://claude.ai/artifact/97P7u5Bpf1MKgeyVUVDT1y, version 1797301650-28ff. Folder:
scratch/2026-12-14_sr_turn_forms (README steps 7-10).

- across_flagged fixed (v3, scratch prototype): runs cut to whole beats, each home beat stays beamed (no single flagged notes
  left on the home staff), the moved note at most 1 ledger line on the other staff. Diagnosis of the stricter rule over 3,000
  scores / 8,093 runs: 3,889 had under 2 whole beats and 2,571 needed 3+ ledger lines. v3 draws 43 systems from the 624
  held-out scores at up to 4 a score (v1: 36 at 1). Read the same way: 52.5% [41.3, 63.0] of figure notes missing (v1 52.1%,
  existing across form 20.5%); lone notes kept 53, skipped 34, absent 29, other pitch 17 of 133, mostly the dev skip.
- lone_triplet (new; Czerny p046 b8-13's drawing: drawn rest + beamed triplet-16th pair stemmed down, lone flagged triplet 16th
  stemmed up): 55.4% [40.2, 67.8] missing on 40 crops. The reader now drops mainly the flagged voice, as on dev: 76 of 91
  flagged notes missing (84%) against 253 of 503 in the triplet voice (50%); dev: 24 of 24 against 16 of 96. The plain
  lone_voice form (no triplets) lost both voices alike (33% / 44%).
- By eye (docs/TRAINING_DATA_CHECKS.md), 20 crops each of across_flagged v3, offbeat_long, czerny, lone_triplet: 0 label
  mismatches in 76 strips cut cleanly (4 failed cuts are the checking tool's barline count at repeat/double bars). Drawing
  problems to fix before any set is built: czerny where another voice on the staff stems the same way (014519: bass quarters
  sit on the form's lower beam, 3 of 17; 3 more crowded); lone_triplet in 20 of 20: the lower voice's rest at the lone note's
  onset is pushed above the lone note's flag, unlike the dev print. logs/eye_crops.md.
- GPU: 2 reads, 13 s total under gpu.lock. Peak memory 1.6 GB (reads); whole review peak 3.4 GB (Q1 scan).

## 2026-12-14 Solution Review "turn-taking forms": second prep round (no training, no choice)

Run at the coordinator's request while the user was away. Doc: https://claude.ai/artifact/97P7u5Bpf1MKgeyVUVDT1y, version
1797302128-e43b. Folder: scratch/2026-12-14_sr_turn_forms (README steps 11-13).

- czerny v2 (scratch prototype) takes a staff only where exactly one other voice sounds during the run (three or more voices
  refused) and that voice starts no note while the run plays, as Czerny's held bass does. A first rule, refusing only
  same-direction stems at the same onset, still let neighbouring-onset notes sit on the form's beams (014519, 016415).
  - Result: 19 systems from 8 of the 624 held-out scores, 011108 alone giving 5 (v1: 37).
  - Read the same way: 69.4% [60.4, 80.6] of figure notes missing (v1 74.2%); the two voices are read as one in 23 of 35
    pairs, as on dev.
  - By eye: 12 strips, 0 label mismatches, no collisions.
- lone_triplet v3: each of the pair's drawn rests is placed explicitly four steps below the lowest of the lone note and
  the pair (MusicXML display-step/octave; at 2 steps the rest's hook still touched the lone notehead). Labels unchanged.
  - By eye: 12 strips, 0 mismatches, rest under the lone note in every strip.
  - Read: 58.1% [43.0, 70.1] missing. The flagged voice is missed in 78 of 94 notes (83%) and the triplet voice in 276 of
    515 (54%); dev is 24 of 24 against 16 of 96. The raised rest was not why the busy voice is lost (v2: 84% / 50%).
- GPU: 2 reads, 13 s under gpu.lock. Peak memory 1.6 GB (reads), builds 1.2 GB.

### 2026-12-14 Problem Review: Czerny turn-taking, lower voice lost (child of "two voices take turns, rests drawn")

Doc: https://claude.ai/artifact/VeH9LRZYvmMJXcUodtfoSM; folder scratch/2026-12-14_pr_czerny_turns/. Reader
l_system_mix1207_100k + crop_model_own, --no-meter, code f6bc9e4. On/off edits of clean renders, pair outcomes
(not scored).

- Czerny Op. 821 p039 b8-14, p049 b8-11, p071 b8-14 cost 0.051 pooled on scans. 0.041 of it is one cause: the lower
  voice falls silent with nothing drawn on its staff (an undrawn silence on the lower staff). Drawing those silences
  removes the failure: p039 31 -> 0 of 98 pair notes lost (7/7 pairs as gold); p071 20 -> 0 of 362, and drawn as the
  print draws it (cross-staff chords on one stem and beam) 48 -> 0. p049: b10 fixed, b8-9 not (unknown, 0.004).
  p071 b11-13 fail on the scan only (unknown, 0.006).
- The siblings' causes do not apply: no beam spans 2+ beats (beat-straddling); beaming the render's flags (lone flagged
  note) and showing triplet numbers change nothing beyond noise; removing p039's third voice changes nothing.
- Probe: at the silence, the reader puts the voice's next pitch on top (p071 b9: B3 0.56 against the hidden rest 0.33,
  then 0.00).
- Training has the form in 10.7 bars per 1,000 (mostly the cross_staff_rests sets, 102/1,000) against 37 (Polish dev)
  and 55 (Spec 5) in dev gold. Held-out clean PDMX: 196 of 448 notes on such staves read (44%), against 96% elsewhere.
- Same family as the hidden-rests review. No child reviews recommended.

## 2026-12-14: Problem Review, shared-beam figures that fail only on the scan (child of shared-beam figures)

Doc: https://claude.ai/artifact/B2x51hYndoWeGvNnEDkKeQ. Folder: scratch/2026-12-14_pr_shared_beam_scan. Code f6bc9e4 (git
archive), default reader l_system_mix1207_100k average_100000 + crop_model_own, `--no-meter`, single reader.

- Problem: 31 shared-beam bars (Op.53 p017 25, Op.85 p002 6) fail on the scan and read right on the parent's print
  render: 0.066 pooled. Cause unknown after the root-cause recipe.
- Op.53 p017 is bar-local and needs the whole scan bar: a scan bar pasted into the render fails 29 of 29; a render bar
  in the scan fails 6 of 29 (paper placebo 6, render base 3); either half of a bar from the render reads right (13 of
  29 against base 8). Thirds of a group are confounded by seam placebos (10-22 fail).
- No single property switches it, both directions (scan fixes 0, render breaks 0-3): tones, binarization, bar widths,
  beam-group placement, beam weight (gap, hollow, slab, grow), ink weight, head size, tilt, arcs, pedal marks.
- Partial parametric repro: the render at the print's bar widths with heavy beams (grown + joined), taller heads and
  bolder ink breaks 12 of 26 Op.53 bars, mostly with the scan's own missing pitches; 4 of 38 control bars (Op.85
  p001/p002, Czerny p039); 3 at the render's own spacing; beams alone 8. Not a cause: the reverse on the scan
  (beams opened, heads shrunk, ink lightened, at either spacing) fails 29 and 28 of 29.
- Op.85 p002 system 0 (extra triplet group in the melody voice, bars 1-3 off the beat) needs all four scan bars of
  the system and is a knife-edge: removing arcs or shrinking heads fixes it, removing arcs + pedal marks does not.
  Bars 4-5 are bar-local; bar 19 depends on its neighbours.
- Recommendation: no child review. Next: element-level alignment from the MEI's note positions, or a Solution Review
  on algorithmic heavy-beam dense-figure augmentation (the repro brings back about half the failure).
- GPU 22.5 min (9 batches). Peak memory 1,772 MiB per read batch (8 GB cap); variant builds 385-451 MiB.

### 2026-12-14 ~22:20 ET: dev housekeeping: the "spread" system cut, and the Sibley p009 gold check (no training, no GPU)

Folder scratch/2026-12-14_dev_housekeeping/. No repo file changed; no gold edited.

**Where the spread cut lives.** It is not in the scorer. omr_ned.py (whole-page alignment) and scoring.py have no per-system
cut, so the stored dev reads (new.E) score the same under either cut; nothing was rescored. The cut is in
scratch/2026-12-11_render_vs_scan/counts.py. That script cut gold into the scan's systems to draw the clean, aug and short renders.
Where the reading's bar total was not gold's, it spread the difference over the systems. Its out/counts.json (and a copy in
2026-12-13_pr_engraving_vs_music) feeds every later render-based review: capture, multi-voice staff, beams, beam groups, slur engraving
and silent voices.

**By eye, the 6 spread pages** (print bars per system, from the dev scans):

| Page | Read | Old cut (spread) | Print | Verdict |
|---|---|---|---|---|
| Polish 051 | 7/6/5/5 | 8/6/5/5 | 8/6/5/5 | right, by luck |
| Polish 060 | 6/6/6/5/5/4 | 7/6/6/5/5/4 | 6/6/6/5/5/5 | systems 1–5 a bar late |
| Spec 5 p195 | 10/7/7/6/8/9 | 11/7/7/6/8/9 | 10/7/7/6/8/10 | systems 1–5 a bar late |
| BSG 8NOR p016 | 6/6/6/7/7 | 6/6/6/7/6 | 6/6/6/6/7 | systems 3–4 wrong |
| Czerny Op. 821 p038 | 2/2/2/2/2 | 2/2/2/1/1 | 8 bars; 2 cross system breaks | no whole-bar cut exists |
| Czerny Op. 821 p055 | 3/3/3/4/4/3 | 3/3/3/4/3/3 | 3/3/3/3/4/3 | systems 3–4 wrong |

**New rule** (system_cut.py, test_system_cut.py with 6 tests, print_systems.json):
1. Use the print's by-eye bar counts. They must sum to gold's bars, with one count per read system.
2. Leave a page out when its print carries a bar across a system break.
3. Otherwise use the reading's counts, but only when their total is gold's.
4. Otherwise leave the page out, loudly.

It never spreads. Out: out/counts.json, in the old schema, with systems null for pages left out (only Czerny p038). The old
counts.json files are left as they were, for the frozen reviews.

**Weight of the miscut pages in 2026-12-11 render_vs_scan** (out/impact_render_vs_scan.md; with the pages left out, not re-rendered):
- All pages: clean/scan 84% [71, 99] → 88% [74, 103], with Polish 060 and the 4 Spec 5 pages left out.
- Faithful pages: 65% [54, 79] → 68% [56, 83].
- aug − clean: +0.09 → +0.10 on all pages, and +0.17 → +0.18 on faithful pages.
- The reading holds. Czerny p038 (scan 26.9, clean 10.8) weighs most.
- Re-rendering and re-reading the 4 recuttable pages needs the reader (GPU); that was not done.

Caveat: 133 pages use the reading's own counts, which are not checked by eye. A bar lost in one system and gained in another
would pass.

**Sibley 034b p009 (Spec 5 dev).** All 16 bars were checked against the print (300-dpi rasterization of the PDF, and a Verovio
drawing of gold in the print's 4/4/4/4 systems):
- Notes, rhythm, clef changes (bars 1, 3, 12, 14) and voicing match the print. No mistranscription was found.
- The 2 "interleaved, wrong-voice on scans, clef change" bars are bars 1 and 12, the same music. The clef change is on the lower
  staff, and the error is on the upper staff. Their failure is the stacked-third columns (F#4-A#4-C#5, B4-D#5-F#5). There the
  reader gives the middle head to the down-stem voice, the same case as the captured bars 9–12.
- Which voice owns a middle head is already settled by the "Gold confirmed by you" convention row: "a middle head both stems
  pass through, where the print doesn't decide which voice owns it", confirmed as is.
- One weak new cue: in bars 7, 9 and 10, the middle head's tie bows down, as a lower-voice tie would. This does not reopen the
  row. Gold follows bar 9 beat 3, where the voices are apart: the lower voice is only the bottom note. Sheet:
  look/sibley009_stacked_thirds.png.

CPU only; peak memory under 1 GB (no scoring run). GPU 0 min.

- 2026-12-14 ~22:30 ET follow-up (system cut): the canonical renderer (scratch/dev_renders) now uses the corrected cut; pages with no whole-bar cut (Czerny p038) are listed as not drawn. Polish 051/060, p195, p016 and p055 were redrawn (p195 and p055 checked by eye against the print: right) and read by the default reader (GPU 74 s): page OMR-NED on the render, old cut → corrected, p195 1.630 → 1.664, p016 0.799 → 0.799, p055 0.733 → 1.591 (the reader on a correct drawing). Files: scratch/2026-12-14_dev_housekeeping/rerender/; README change log in scratch/dev_renders/.

### Addendum 2026-12-14 ~22:26 ET: resumed with the Czerny form (un-parked by the user ~22:10 ET)

Doc updated in place (section R; same link https://claude.ai/artifact/6C3ekCuZX9EnjAfc8HRKTy, version 1797305171-6a42); the
Czerny Problem Review (https://claude.ai/artifact/VeH9LRZYvmMJXcUodtfoSM) links back from its cause 4.1. Folder unchanged.

- **Staff gap** (the Czerny review's form: a voice silent with nothing drawn on its staff while the other staff plays;
  staff_gap.py, matching gaps.py on the 20 faithful-page bars). Dev scans, all 139 pages (gap_size.py, headline pages,
  floor where there is one): Czerny p039/049/071 0.026 on the gap staves (0.041 by that review's pair measure); turn-forms
  pages (Op. 38 p005-008, Czerny p046) 0.020; 35 other pages 0.094 [0.045, 0.151], an upper bound (mostly print-fix pages,
  no floor). Faithful-page edit arm (all hidden rests drawn): gap-staff notes 39 -> 62 of 78, bars right 0 -> 5 of 19.
- **2.8 does not cover it:** with:PITCH is certain for 3 of 18 gap silences on p039 (14 have no head at the re-entry),
  6/8 p071, 2/3 p049, 8/33 faithful, 37/90 held-out. Widened with after:PITCH ("start where that head ends"): p039 17/18,
  held-out 63/90; faithful still 8/33.
- **Builder prototype** (gap_proto.py: hide drawn start/mid rests of a voice kept to one staff while its staff is otherwise
  blank and the other staff sounds; held-out PDMX, each system built hidden and drawn with identical draws; default reader,
  clean look). Gap cell: 148 systems, 1,743 notes on the gap staves: found 47.6% hidden against 95.9% drawn
  (-48.3 [-54.9, -41.9]); bars all found 16.1% vs 89.9%; controls equal. Layout-unmoved subset 50.5% vs 95.1%. Covered
  silences (another voice draws on the staff): 74.4% vs 91.0%. The reader skips the silence (e.g. 008482 b2: the bass's
  hidden quarter read as A1 at 0).
- **Exposure so far:** the 4x partial-voice pilot's pool held gap bars at 45-176 per 1,000 (sets 1-101); held-out gap-staff
  notes (44 bars, 374 notes) plain 38.8%, plain_s1 38.8%, partial4x 43.0%: +4.3 [-2.2, +11.8] / [+0.3, +8.2]. Training has
  the form at 10.7 per 1,000 against 37 (Polish) and 55 (Spec 5) on dev.
- **Repo builder as a patch** (silent_voices_staff_gap.patch, scratch only): seq/hidden_staff_rests.py plus `--form
  staff_gap` in build_lone_rest_crops.py (plain/hidden twin, drawn_as_intended filter) and one set in build_seq_data.sh
  (pdmx_staff_gap_rests_arcs2). On a fresh export of fe3405f: 166 crops from 246 training scores, 456 gap bars per 1,000;
  two builds byte-identical; the default lone form byte-identical to the unpatched builder (92 files).
- **Recommendation:** pilot the staff-gap set on top of the approved next-run recipe (_arcs2 sets, UnevenBeamInk 0.25):
  3,000-step fine-tunes from l_system_mix1207_100k, arms control / gap4 (~4% of samples, ~28 gap bars per 1,000) / gap8
  (~8%, ~46 per 1,000, dev's level). Primary: the gap cell's hidden copies, pass at >= +8 points over control with the
  paired interval excluding 0; guardrails: the drawn copies and controls within 2 points, no extra drawn rests, held-out
  multi-voice bars, the headline on each set. Expected headline -0.03 pooled [-0.05, 0.00] (below seed noise); targeted
  47.6% -> 55-70%. 2.8 stays parked; widened 2.8 (with:/after:) only if the builder moves the cell < 8 points.
- GPU: 4 prototype reads, 84 s under gpu.lock. Peak memory: reads 2.6 GB, builds 1.4 GB, analyses < 0.4 GB. No training,
  no repo change, no commit.

## 2026-12-14 Solution Review "turn-taking forms": recommendation, pilot design, ported builders (no training)

After the user approved phase 1 (about 22:10 ET: no candidates changed, target about 0.12 pooled, graces 2.7 in scope).
Doc: https://claude.ai/artifact/97P7u5Bpf1MKgeyVUVDT1y, version 1797305643-d231. Folder: scratch/2026-12-14_sr_turn_forms
(README steps 14-17).

- Recommendation: 2.1 (shared-beams extension) as three forms, across_flagged, beat_straddling (offbeat_long with
  czerny's held third voice folded in) and lone_triplet, plus 2.7 graces_down, four sets piloted together in one arm.
  czerny alone is not worth a set: 19 systems from 624 held-out scores (about 510 over 16,871 training scores, a few
  dozen pieces). Plain lone_voice dropped (lone_triplet replaces it).
- Q7 from the Retrospective on shared_beams: held-out bars read right about 3% -> 33% (across) and 0% -> 50% (one staff),
  but the dev shared-beam slice moved -0.036 to +0.020 pooled, no interval excluding 0. So the pilot is judged on the dev
  bars; held-out cells are diagnostic only.
- Expected: 0.08-0.19 pooled if the forms carry like the dev arms (Q5 with graces), about 0 if like the shared_beams
  sets. Low confidence; one seed cannot show it on the headline.
- Builders: train/seq/turn_forms.py, `build_seq_dataset.py --turn-form FORM`, train/test_turn_forms.py (12 tests), as
  scratch/2026-12-14_sr_turn_forms/port/turn_forms.patch against fe3405f (applies cleanly; not committed). Full train
  suite: 686 tests, all pass but test_bookmark (imports seq_predict, missing from the archived train/ tree before and
  after the patch).
- Held-out cells of the ported builders (624 held-out scores, 4 systems a score, default reader): across_flagged 55.8%
  [44.5, 66.3] figure notes missing (43 crops), beat_straddling 77.5% [73.3, 81.1] (136), lone_triplet 49.1% [39.0, 59.2]
  (68); graces_down 84.6% [80.6, 88.5] of 703 graces missing stemmed down against 21.1% [16.8, 25.5] for the same figures
  stemmed up (304 crops; mostly written as plain notes, as on 138300 p014). PDMX alone has 5 such systems in 624 scores,
  so graces_down also adds a seq.beamed_graces figure inside a lower voice's group stemmed down.
- graces_down's first port took the voice's majority stem; on the held-out read it turned graces leading into
  up-stemmed groups (019055). Graces now take the stem of the note they lead to.
- By eye: 12 beat_straddling strips and 8 graces_down crops (2 from the final build), 0 label mismatches; the full
  20-crop check per set comes before training.
- Pilot design (waits for the user's go): fine-tune from l_system_mix1207_100k on the approved recipe (_arcs2 sets,
  UnevenBeamInk 0.25), 3,000 steps, lr 3e-5, seed 0; arm adds the four sets (about 1,500 samples each, a fifth of the
  mix), control adds the same scores drawn plain. Pass: missing figure notes over Op.38 p005-008, Czerny p046 b0-13 and
  138300 p014 fall with the interval below 0 and at least two pages better; guardrails per Q8, headline within +0.15.
  Estimated 1.6 h GPU, 1.5 h CPU.
- GPU: 6 held-out reads, 137 s under gpu.lock. Peak memory 1.9 GB (builds), reads about 1.5 GB.

### 2026-12-15 — Cost map of the dev OMR-NED on today's default reader (CPU, no training)

Doc: https://claude.ai/artifact/GL8vVrSubzamwPhGo8iZHH. Folder: `scratch/2026-12-15_cost_map/`.

- **Reads.** The memory note's store `scratch/2026-12-08_full_run_eval/out/new.E` is *not* today's default reader. It predates three adopted changes: the meter model (450db04), counting from the measure start (2f9f99d) and the slur-stop writer (bd9c9c4). The reads were replayed on the CPU at HEAD 6f7cd71 (`replay.py`, the reader's choice, meter pages in order) and written to `out/head.E`. 23 pages differ from new.E.
- **Headline (Voicing, whole-page, slurs by note, print fixes, gold of 12-13):** Polish 2.659, Spec 5 3.219, **pooled 2.939**.
  - The stored meter headline was 2.957: today is −0.018 [−0.037, −0.002], from counting and the writer.
  - new.E on today's gold scores 3.024: −0.085 [−0.185, −0.019], the adopted fixes.
- **Per-edit dump that adds up.** `costs.py` sums exactly to each page's headline score. The 12-11 `ned_costs.py` lacked the refunds, the measure-rest fill and either-ottava, and does not add up.
- **By status** (edit-level attribution to the reviews' own slice lists, most specific first):

| status | pooled [95%] | share |
|---|---|---|
| in the running pilot | 0.460 [0.201, 0.799] | 15.7% |
| parked by the user | 0.451 [0.225, 0.757] | 15.4% |
| explained but unfixed | 0.953 [0.778, 1.158] | 32.4% |
| unexplained (looked) | 0.165 | 5.6% |
| unexplained (not studied) | 0.909 [0.713, 1.130] | 30.9% |

- **Largest unexplained chunks:**
  1. two-voice staves: notes or voices lost, added or written in the other voice, outside every reviewed form — 0.189 [0.117, 0.270];
  2. articulations, staccato and accent both ways — 0.119 [0.084, 0.162];
  3. one-voice staves: notes lost near grace runs — 0.069;
  4. the unexplained-notes leftovers — 0.067;
  5. shown tuplets — 0.063.
- **Contexts:**
  - two-voice staves hold 56% of the points;
  - hidden tuplet bars 14.8% (Spec 5 mostly);
  - cross-staff beam bars 15.4%;
  - first and last bars of a system cost about 1.15 times their share.
- **Peak memory:** 4.98 GB (Spec 5 scoring and dump, 8 GB cap).

## 2026-12-15 Problem Review: shown tuplets (printed numbers) lost or misgrouped

Doc: https://claude.ai/artifact/Wvpg3Zi6HYY31d7aYjvgKv · folder scratch/2026-12-15_pr_shown_tuplets/

**Question.** Why does the default reader (l_system_mix1207_100k + crop_model_own + meter + counting, the cost map's head.E replay) lose shown tuplets? They cost 0.105 pooled [0.038, 0.198] OMR-NED (Polish 0.107, Spec 5 0.104), and 0.063 of that is the cost map's unexplained "not studied" chunk.

**Method.**
- Charges split by mode (lost 0.075, number missed 0.013, grouping 0.010, bracket 0.006, hidden 0.002) and by form.
- 147 scan/render sheets judged blind for the printed number's size, position and enclosure.
- Scan against render of gold: the scan base reproduces the replay 56/56.
- On/off arms, read with the frozen 6f7cd71 code, `--no-meter`:
  - render: small, arc, heads (number placed by the noteheads), no number;
  - scan: a clean number drawn over the beam;
  - writer: brackets stripped.
- Synthetic one-system pages of long numbered runs.
- Training counts from 1,500 samples per 1207 set.

**Results** (pooled [95% page bootstrap]):

| cause | pooled | evidence |
|---|---|---|
| Long irregular runs (9–23 notes: 9:6, 20:16, 23:16 have no token; 11:8, 15:8 never in training) | 0.045 [0.000, 0.126] | Synthetic repro on clean plain-look pages: controls right 11–12/12; runs of 9, 10, 11, 12, 13, 15 and 20 right 0/12 each. 7/7 dev staff-bars fail. |
| Small number by the noteheads (old plates) | 0.029 [0.007, 0.059] | Scan on-edit (clean number over the beam): 6/6 fail→pass, 0 changes elsewhere. Render heads arm: 11/56 passing bars break, with the scan's symptoms. Render small 0/56, arc 0/56. Blind look: small + heads fail 45%, small + beam side 13%, normal + beam side 0%. |
| Gold 6 over printed 3s (gold candidates, not edited) | 0.012 [0.002, 0.027] | Polish 060 b31, 076 b19, 081 b21, 095 b11; Trente p016 b7; Op.38 p005 b0. Print shows "3 3" or nothing; no ruling in the confirmations doc. |
| Writer's bracket (gold cannot record brackets) | 0.006 [0.002, 0.011] | Brackets stripped: all 0.836 page-points vanish, nothing else changes. |
| Unattributed (number missed on small beam-side numbers, some lost; 13 of 14 pass on render) | 0.012 [0.003, 0.023] | |

- Training (per epoch): 100.5k shown groups. 9+ note groups are 0.36% of training against 2.6% of dev. There are no varied-tuplet-look sets.
- GPU 29 min. Peak memory 4.4 GB (scoring).

**Next.**
- Solution Reviews:
  - long runs: the reader writes the number and span, and counting sets the ratio; or long-run builder sets plus tokens;
  - old-plate numbers: a builder look with the number by the heads, small, sometimes in an arc.
- User rulings: the 6 gold candidates; brackets in the writer and gold.

### 2026-12-15 — Solution Review: pitch misreads on scans that a clean drawing reads right

Doc: https://claude.ai/artifact/JDPQcAfs3LF3qqwHAMcoFC (work in scratch/2026-12-15_sr_scan_pitch/). Reader: l_system_mix1207_100k average_100000 + crop_model_own + meter + counting; code frozen at 6f7cd71.

- **In scope after the next run:** about 0.055 pooled, made of sign targets about 0.033 (naturals read as sharps: 25 heads, 0.033 today) and one-step heads about 0.022.
- **The approved fingering fine-tune:**
  - signs added or left out −0.006 [−0.009, −0.003];
  - naturals read as sharps: 21 of 25 still wrong (24 of 25 on its control);
  - one-step heads −0.0015 [−0.0045, +0.0015].
- **Print-look naturals repro on the canonical renders:**
  - Page-wide: breaks 8 of 12 targets (all as the scan misreads) and 128 of 220 control naturals.
  - Only where the scan's natural is short: 5 of 12 targets (5 of 5 drawn) against 25 of 220 controls (25 of 41 drawn). That is 42% against 11%, partly specific (the beam review's T7, 53% against 17%, was called not specific).
- **Print-look heads repro:**
  - Each head's own measured offset and edge: 2 of 9 targets against 86 of 833 controls (10%).
  - Page-wide: 4 of 9 against 57 of 765 (7%).
  - Not shown specific; only 9 targets can be drawn (chord heads can't).
- **Read-time Otsu binarization:**
  - On the 28 test pages: fixes 24 of 42 one-step heads, but breaks 1.9% of plain controls and 17% of naturals.
  - On all 139 dev pages, paired against head.E: pooled **+0.626 [+0.318, +0.990]** worse (Polish +1.018 [+0.601, +1.452], 37 of 49 pages worse; Spec 5 +0.234 [−0.179, +0.847]). Ruled out.
- **Far-threshold and gamma variants:** ruled out on the test pages (3.7% of controls broken; gamma changes bar counts on 9 pages).
- **Decision:**
  - No read-time change and no head augmentation.
  - At most one narrow pilot, waiting for the user's go: `--print-naturals` (prototype in scratch/2026-12-15_sr_scan_pitch/proto/print_naturals.patch), a 4,000-step fine-tune at lr 3e-5 from the default reader, arm against matched control.
  - Pass: 8 or more extra of the 25 natural targets fixed, with no sharps cost.
  - Expected −0.010 to −0.025 pooled, below the seed noise; the headline is a guardrail only.
- **Cost:** 55 GPU minutes. Peak memory 5.2 GB (scoring).

## 2026-12-15 Solution Review: shown tuplets, long runs and old-plate numbers (no training)

Doc: https://claude.ai/artifact/RT4gKnfYNChYkapHu2oqeK (phase 1 drafted 06:49 ET; phase-2 evidence, recommendation and
pilot design 08:33 ET, before the user's phase-1 review). Problem Review: https://claude.ai/artifact/Wvpg3Zi6HYY31d7aYjvgKv
(causes 3.1 long irregular runs 0.045, 3.2 small number by the noteheads 0.029; linked back under both). Folder
scratch/2026-12-15_sr_shown_tuplets/. Code frozen at 6f7cd71; prototypes as port/shown_tuplets.patch; no repo change.

- **Q1, long runs on clean crops.** A prototype `long_runs` builder form drew one numbered run of 9-24 notes into one
  system of each held-out PDMX score. The default reader read 0 of 480 right (256 lost, 218 other groups). The same
  spans drawn plain were right 407/505 (81%), 3:2 / 6:4 beats 459/502 (91%), and the rest of each crop read alike
  (88.6-90.1%). Only 15% of long runs keep every head. The builder drops systems whose label holds a ratio with no
  token (9:6, 14:8, 17:12, 20:16, 23:16), so the arm held only in-vocabulary ratios.
- **Q2, old-plate numbers on clean crops** (260 held-out tuplet systems, paired against the plain look). Beamed groups
  with their number by the heads, small and in an arc: net −20.5 pt (137 right→wrong, 17 fixed; number missed 64, lost
  37). By the heads at full size: −5.7. Small arc on the beam side: −8.3. The proposed per-score old-plate draw: −10.9
  on its heads-side groups, +0.6 on its beam-side groups in the same crops. Existing `--varied-tuplet-looks`: −3.6.
- **Q3, counting (gold-derived oracle).** N = the span's written total, M by bar fill, else the largest power of two
  under N. Right on 7/7 whole dev long groups (the 8th is a 5-note fragment gold splits across Czerny b6); the
  convention alone misses 081's 9:6. Sources (4,000 PDMX scores): right on 120/137 run-like long groups (88%), the
  convention alone 96. Applied to every shown group it gets 29/272 dev groups wrong, so it is for long groups only. The
  reader would emit the span (tuplet:start/stop), written values and one "shown, counted" mark.
- **Q4.** Today's dev reads have every head of the run in 5 of 8 long groups. On the bench this falls from 10/12 (9
  notes) to 0/12 (20).
- **Q5/Q6.** Training: about 850 9:8 groups a epoch, 0 long 32nd runs, 0 of 9:6/20:16/23:16. Heads-side numbers: 1
  in 19,361 in the sources, 0 of 950 in the plain look. The sources' run-like long ratios: 11 distinct, 8 of the 14
  (with dev's) have no token. Appended tokens are cheap mechanically (weights_for_model, checkpoint-sized readers).
- **Q7, reachable.** 3.1: 0.038 with counting, 0.020 with today's tokens (Czerny b3-b5), 0.006 unreachable (b6
  fragment). 3.2: 0.013 confirmed (on-edit and heads-arm bars) to 0.019; 0.010 fails on renders too.
- **Recommendation.** One pilot arm with two orthogonal sets on the approved next-run recipe: the old-plate look
  (`--old-plate-tuplets`) and long runs with today's tokens (`--long-runs long`). The counted ratio follows only if
  the held-out long-run cell rises. Expected 0.016 [0, 0.039] pooled for the first pilot, 0.024 [0, 0.058] with
  counting; the headline cannot show it (seed noise 0.09-0.15), so the pilot is judged on held-out cells and dev slices.
- **Pilot design (awaiting the go).** Fine-tune from l_system_mix1207_100k, 3,000 steps, lr 3e-5, seed 0. Arm: +1,500
  long-run crops and +1,500 old-plate systems. Control: the same scores drawn plain.
  - Pass marks: held-out long cell 0% → ≥30% (control ≤5%); old-plate cell −10.9 → ≥ −4 pt; bench 9-15:8 ≥6/12;
    dev 3.2 slice interval below 0; Czerny b3-b5 reported.
  - Guardrails: headline within +0.15; dev shown 3:2/6:4 bars ≤ control + 3 failing; hidden-tuplet points ±0.02.
  - About 50 GPU min of training.
- GPU 4.1 min held (9 reads). Peak memory 2.9 GB (reads); builds 1.1 GB.

### 2026-12-15 — Problem Review: notes lost beside grace runs, and the rest of the cost map's one-voice chunk (16 GPU min, no training)

Doc: https://claude.ai/artifact/3toa7mxo27wD8X23Zv6wd1. Folder: `scratch/2026-12-15_pr_grace_losses/`. Reader: the cost map's HEAD replay (l_system_mix1207_100k + crop_model_own, meter, counting fix).

- **Main notes are not lost beside grace runs; the graces are.** Over all 139 dev pages, main notes lost or added beside a run cost 0.001 pooled. The cost map's 5.3 examples (Polish 091 b1's C5, 103 b7's F5) are middle graces of 32nd triples.
- **Size:** graces lost or in the wrong voice, 0.097 pooled (27 runs). Less the bar-ink attribution (Polish 042), 0.078. With added graces and non-grace notes in grace bars, 0.114 [0.062, 0.174]. Grace value, slash and marks, a further 0.083, were not re-diagnosed.
- **Causes:**

| cause | pooled | evidence |
|---|---|---|
| dense 32nd grace triples (Polish 091, 103, 047: heads touching) | 0.021 | render squeezed to half the head-to-head distance drops one head on 4 of 5 targets (6 of 8 with pitch-charged ones); scan zone pasted into the render fails on 2 of 3; pairs unaffected (1 of 9 controls); but it also breaks 6 of 7 scan-right triples on those pages |
| graces stemmed against their voice (bar-ink 4.1, 12-14 3.1) | 0.020 | scan zone pasted: 5 of 5 fail, placebo 0 of 5 |
| unknown: single acciaccatura lost or moved | 0.014 | slash flip: nothing; zone paste 1 of 1 (main note cut) |
| unknown: 16th grace pair in the lower voice (Sibley 034b p008) | 0.013 | whole-bar and zone pastes read right: not the bar's ink |
| render fails too | 0.017 | plain render wrong |
| not judged | 0.013 | |

- **Ruled out:** spacing to the main note (the render already sets runs as tight: median 0.1 interline to move); the slash (0 of 94 controls broken); count alone (render wrong on 3 of 46 triples, 1 of 28 pairs); size (12-14).
- **Robustness gap with no dev cost:** grace runs drawn with flags instead of beams break 31 of 69 controls.
- **Training:** 32nd triples are 2.1% of training grace runs, against 13.7% of dev runs, and are always drawn with Verovio's spacing.
- **Rest of 5.3 (0.037, no grace):** drawn rests 0.014, octave chords added 0.011, chords 0.009, single notes 0.003. Scattered over 21 staff-bars, mostly scan-only; unknown cause, not tested on/off.
- **Recommendation:** one grace Solution Review, merging dense compact runs into the stems-against-voice direction (builder drawing options, labels unchanged). Up to 0.041 pooled of lost graces, plus up to 0.022 of value charges on IMSLP853965 p14 (pilot slice). No child reviews.
- **Costs:** 16.4 GPU minutes; peak memory 2.4 GB.

### 2026-12-15 — Solution Review: graces drawn as prints draw them (no training)

[Solution Review](https://claude.ai/artifact/NPZeazBgRvr7rFDMh9p78m) for the grace-losses Problem Review's causes 4.1 (dense 32nd triples, 0.021) and 4.2 (graces stemmed against their voice, 0.020). Default reader, frozen 6f7cd71, `scratch/2026-12-15_sr_graces/`.

- **Dense triples are not spacing.** Each of the 15 Polish 32nd triples (047, 091, 103) was redrawn on the clean render at its scan's own head spacing (0.85-1.45 interline) and stem gap (0.2-1.6). All 15 read right in all four matched arms. The reader starts dropping a head only below about 0.8 interline between heads (dose 0.8: 4 of 8 scan-lost and 3 of 7 scan-right triples broken). That is tighter than any print here, and not specific. The scan's pasted zone still fails, so the cause is in the print's ink (hairline stems, a slur under the run: untested). 4.1 goes back for root cause.
- **The turn-forms graces_down set does not teach graces stemmed against the voice.** On the bar-ink grace_down repro, pilot_1214_turn_forms reads 27 of 32 wrong and its control 29. It fixes 2 of the 5 Polish 042 staff-bars.
- **Held-out drawings (624 PDMX systems):**
  - Compact runs break 60 of 256 runs the plain drawing reads right (+15.9 points [+11.3, +20.5]).
  - Flagged runs break 235 of 256 (+71 points).
  - Stems against vs with is unreadable at +5.4 [−5.6, +16.8]: the inserted figures sit inside main-note beams and are read wrong 57% of the time even plain.
- **Training:** graces stemmed against their voice are 0.29% of graces, flagged multi-grace runs 1.9% of runs, and beamed 32nd triples 1.5%.
- **Recommendation:** an against-voice grace set alone, with its figure re-placed before a main note of a beside voice and re-checked on held-out systems. Pilot it inside the shown-tuplets pilot, with its plain twin in that pilot's control. Expected −0.010 [0, −0.020] pooled. Pass marks are per cell. Waiting for the user's go.
- GPU 8.5 min held; peak memory 2.6 GB (reads), 1.2 GB (builds).

## 2026-12-15 Solution Review: knock-on errors after an early mistake (exposure bias; no training)

Doc: https://claude.ai/artifact/FBhLp8Dr6BQgCoAXgTXaUj (phase 1 08:39 ET; phase 2 12:44 ET, before the user's phase-1
review). Problem Review: https://claude.ai/artifact/82kJFrA3AxVuED5Ltaph1d (cause 3.4, widened to all classes; linked back
under 3.4). Folder scratch/2026-12-15_sr_knock_on/. Code frozen at 6f7cd71; default reader l_system_mix1207_100k. No repo
change. GPU 43 min held; peak memory 4.7 GB (scoring).

- **Method.** The 93 dev pages with gold cut into scan systems (496 systems, 479 read). A word-for-word gold prefix is
  off the reader's spelling, so the reader is steered (kn_guided.py): the first-mistake acceptor judges each word as
  music and the likeliest accepted word is fed in the reader's spelling. A hidden tuplet's ratio is taken silently
  (feeding `3in2` switched the reader to shown-tuplet spelling and cost up to 3 points a system). Rounds k = 0..3 put the
  first k mistakes of each system right, the reader free after. Assembled with page rules, meter and counting, scored
  with the cost map's recipe, pooled page bootstrap. Round 0 scores 2.412 against 2.426 for the stored reads.
- **Q1 ceiling.** First three mistakes put right: 2.412 → 2.196, **0.216 [0.006, 0.414]** pooled, the mistakes
  themselves included. First mistake only: 0.110 [−0.061, 0.276]. Gains in missed notes 0.076, missed voices 0.074,
  chord heads 0.052, pitch 0.031; bar −0.088 worse; slurs 0 (marks are free in the acceptor, so slur knock-ons are not
  measured). All of it in systems with 1-3 mistakes; 102 systems stuck (kept free). Of the 254 systems whose first
  mistake was put right, 138 cost less and 82 more. A "local" reading (the reader's word kept at each mistake, gold
  around it) scored 3.41 and is not usable: a word in place of `measure` or `staff:2` merges bars or moves staves.
- **Q2 reach.** 0.191 [0.038, 0.338] of the 0.216 lies in the first mistake's bar, 0.044 in later bars (no interval
  excludes 0). Readings agree again within the bar in 57% of systems, by the next in 11%, never in 7%.
- **Q3 kinds.** 81% substitutions, 14% drops, 5% inserts. Pitch 82, length 37, grace dropped 16, pitch for a gap 14,
  `measure` for `backup` 12. Points removed: lengths 0.071, graces 0.049, early `measure` 0.030; pitch −0.018.
- **Q4 readout** (teacher-forced, one corrupted word, flips per 100 later words right under the clean prefix): synthetic
  0.59 [0.55, 0.64], the reader's own mistakes 0.94 [0.78, 1.14]; about 2-3 per 100 in the bar, 0.2-0.5 per later bar.
- **Q5.** (n) − (m) scheduled sampling: own mistakes −0.16 [−0.29, −0.04] (replaced words 0.92 → 0.54), synthetic −0.02,
  yet (n) lost on dev in 2026-11. Bookmark (mark_long − long, two seeds): −0.03/−0.04 synthetic, about one seed gap.
  Seed pairs: ≤ 0.03.
- **Recommendation: no knock-on training change.** Expected gain of 2.2/2.4 ≈ 0.2-0.4 × at most 0.2 → under ~0.04
  pooled, below pilot seed noise (0.15). Keep the next run as approved (bookmark in). Next: the first mistakes
  themselves (lengths, dropped graces, a bar closed before the second voice). Parked prototype: proto/prefix_noise.py
  (corrupted prefixes with aligned targets, 7 tests).
- **Guardrail for the next run:** `kn_gpu.py corrupt` readout, own mistakes ≤ 1.10 and synthetic ≤ 0.65 per 100.

## 2026-12-15 Final run prep: l_system_mix1215_100k (recipe, `_stems` sets, rehearsal; not launched)

Folder scratch/2026-12-15_final_run/. Recipe as approved (TODO.md "Next training run", FINAL RUN): the 24 `_arcs2` sets,
UnevenBeamInk 0.25, fingering beside heads 0.25, A1 (pdmx_cross_staff_chords_v2) 0.4, the four turn-form sets, the
bookmark (e972b28) with long systems (827278b, pdmx_long_systems_arcs2) and offset numbers. Left out: shown tuplets,
graces against the voice, print naturals, staff gap. Launch is the user's (launch.sh OFFER_ID COMMIT). GPU 30 min held;
peak memory 7.5 GB (rehearsal), 2.5 GB (builds), 2.0 GB (tests).

- **Shared-beams label fix (`_stems`).** seq.shared_beams.across no longer strips the moved notes' `<stem>`, so the label's
  stem word is the one Verovio is told to draw. The four shared-beam sets rebuilt as `*_shared_beams_full_stems` (replacing
  the `_arcs2` ones; same options). They differ from `_arcs2` in only 22-40 samples a set. Redrawn moved notes drawn against
  their label: pdmx 0.58% → 0.17%, beams 0.47 → 0.16, round 0.51 → 0.13, marks 0.44 → 0.15 (kept notes stay 0.2-0.26%);
  wrong stem words 244 → 119. **Finding:** the rest is Verovio overriding given stems where one beam holds staff-1 notes up
  and staff-2 notes down; an exact fix (read stems back from the SVG) is parked. Eye check, 20 per set: 45 better, 26 same,
  5 worse, 4 the redraw could not match; every label agrees with its drawing beyond the redraw's list. Kept (user).
- **Mix.** Long systems at weight 2 = 4.9% of items (user; the taught place share is 14.9%). Turn sets weighted to the
  pilot's item counts: 25,500 / 27,110 / 24,260 / 23,126 over 2,552 / 5,485 / 5,214 / 11,572 → 10 / 5 / 5 / 2, shares
  5.01 / 5.38 / 5.12 / 4.54% (pilot 5.02 / 5.34 / 4.78 / 4.56). Turn positions equal the pilot's byte for byte.
- **Rehearsal** (RTX 5080, exact command): from scratch 500 steps, 25-26 samples/s, loss 29.9 → 8.7, GPU 12.5 GB. Fine-tune
  of l_system_mix1207_100k 500 steps: dev SER 0.0153 (12-12: 0.0161), place loss 0.23 → 0.06; whole pages (3 Polish + 3
  Spec 5) 0 unsettled bookmarks, bars equal to 12-12.
- **R2:** the 8 new sets and their positions pushed (17 shards); the 20 held `_arcs2` sets were already up.
- **Tests:** 701 OK, after passing the `form` argument in test_builder_arcs's lone-rests call (broken since 6f7cd71).
- **Cost:** about 250 steps/min on a 5090 → 100k steps in 8.5-9 h, $6-8.
