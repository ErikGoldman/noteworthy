# Problem Review: edition glyphs the reader has never seen

> **Written overnight 2026-12-02 (queued by the user); not yet reviewed.**

Target: a new Problem Review doc (no doc exists yet). Figures are in `pending_docs/glyph_survey_png/`. Scripts and
outputs are in the session scratchpad, folder `glyph_survey/`:
`/tmp/claude-1000/-home-erikg-projects-noteworthy/4f812198-a044-467a-aa6f-b9c88d97d2e9/scratchpad/glyph_survey/`.
The skill file `problem-review` could not be loaded by name tonight; its last copy (in `~/.claude/skills/.trash/`) was
followed instead.

## 1. Problem

On the two dev sets, the reader misreads symbols that an edition draws in a shape training never renders. Training
renders with Verovio's five fonts, MuseScore's six and the plate imitations. OMR-NED charges for each misread
symbol.

The survey was queued by the user on 2026-12-01 to find such shapes edition by edition, beyond the ones already
known:
- V accents;
- long accents;
- staccato strokes;
- staccatissimo.

The fingering review (MARKS.md, 2026-12-01 18:20) also handed it one question: what in these editions' numerals
suppresses a stacked mark (section 3.4 below).

## 2. Measurement

- **Metric:** OMR-NED units charged on symbols of the eight surveyed classes, counted in the edition × symbol cells
  whose printed shape is outside training's shapes. The classes are:
  - rests;
  - accents;
  - staccato;
  - flags;
  - accidentals;
  - clefs;
  - time signatures;
  - dynamics.
- **Current: 150 units in uncovered cells.** That is 31 on Polish and 119 on Spec 5. It is 6.8% of the 2,206 units
  charged on the eight classes, and 1.0% of all 15,251 dev units. Dynamics carry no units: OMR-NED compares none,
  and no dynamic edit appears in the dumps.
- **Baseline / target:** none earlier. The target is 0.
- **Source:**
  - **Readings:** dpo_control, beam 4, learned crop E, as stored by the crop guardrail
    (`runs/analysis_2026-12-01/crop_adopt/reads/learned/{P,V}`). They are reused; nothing was re-read.
  - **Scoring:** the headline scorer, `eval/omr_ned.py` with Voicing, slurs by note, `--whole-page-alignment`,
    `--ambiguous-marks --either-ottava` and each set's print fixes. It reproduces the guardrail: Polish 2.74 and
    Spec 5 3.81.
  - **Polish print gold:** rebuilt today by `eval/gold_overrides.py` (3,642 overrides on 109 pages).
  - **Edit dumps:** `runs/overnight_2026-11-14/ned_costs.py --whole-page`, with the same print fixes, gives each
    edit. `attribute.py` assigns each edit to a class by what the scorer charges:
    - a rest inserted, deleted or changed;
    - one accent, strong accent, staccato, staccatissimo or spiccato missing, extra or changed;
    - a beam edit on a note whose every beam entry is "partial" (how musicdiff writes a flag; graces kept apart);
    - accidental edits;
    - clef extras;
    - time-signature extras.

| Class | Polish | Spec 5 | Both |
|---|---|---|---|
| Rests | 168 | 698 | 866 |
| Accidentals | 156 | 221 | 377 |
| Flags (graces apart: 9 / 22) | 41 | 239 | 280 |
| Staccato | 68 | 195 | 263 |
| Accents | 52 | 175 | 227 |
| Time signatures | 20 | 68 | 88 |
| Clefs | 24 | 50 | 74 |
| Dynamics | 0 | 0 | 0 |
| **Surveyed classes** | **538** (of 3,094) | **1,668** (of 12,157) | **2,206** |

### How cells were judged covered or uncovered

- **Editions.** Spec 5's 90 pages come from 15 editions, read from the page IDs. The five Breitkopf-style Mendelssohn
  books (Op. 30, 38, 67, 85 and 102) draw alike and count as one. Polish has no edition metadata, and its plates
  change from page to page (contact sheets of all 49 pages). So each Polish page was judged on its own, wherever a
  class is charged 3 units or more on it.
- **Training's shapes.**
  - A two-staff specimen holding every surveyed symbol was engraved by Verovio in its five fonts and by MuseScore
    3.6.2 in its six. Each used training's own code (`specimen/make_specimen.py`, `ms_specimen.py`). See
    `training_reference.png`.
  - The specimen covers:
    - all rests from whole to 16th;
    - accent, strong accent, staccato, staccatissimo, tenuto and spiccato;
    - 8th and 16th flags in both directions;
    - sharp, flat and natural;
    - both clefs;
    - 4/4;
    - p, f, ff, mf, pp, sf and fz.
  - The plate imitations also count as covered. Those are:
    - old-style quarter rests (20% of renders);
    - naturals shrunk to 0.6-0.85 (`shrink_naturals`);
    - C and cut-C meters;
    - thick beams and round heads;
    - text ottavas.

    The builder options approved on 2026-12-02 (long accents, V accents) are not counted as covered: dpo_control
    was never trained on them.
- **By eye.** For each edition there is a specimen sheet: two systems at 18 px per interline, from the segmenter's
  stored layouts (`systems_sheet.py`). For each charged class there is an error sheet: every charged bar cut out,
  with the charges written over it (`error_sheet.py`, `bars.py`). A bar whose system's barlines did not match the
  reading's bar count was shown as its whole system, labelled LOUD; each sheet prints how many.
- **Shape measure (accents).** `shape_measure.py` takes, in each bar with a missing accent, the accent-like
  components and measures them:
  - **Component test:** staff lines removed; 0.9-6 il wide, 0.35-1.5 il high, width/height ≥ 1.6, at most 45% of
    the box inked.
  - **Measure:** width in interlines.
  - **Training's range:** 1.36-1.77 il (the SMuFL boxes of Verovio's fonts, 250 units per interline).

  The measure overcounts, since it also picks up hairpins and beam fragments, so it only supports the by-eye call.
  Editions with long accents score a median of 1.4-2.3 il, with 24-58% of components wider than 2.2 il. Plain
  editions score lower: Op. 30 has none wider than 2.2 il, and Heller Op. 47 has 5%. The same test for staccato
  (height/width) was too noisy to use: stem fragments between staff lines pass it. Staccato was judged by eye only.

### The survey

✓ = drawn in a shape training draws; ✗ = outside it. Units are the cell's charge, Polish / Spec 5.

| Edition (pages) | Rests | Accents | Staccato | Flags | Accidentals | Clefs | Time sig. | Dynamics |
|---|---|---|---|---|---|---|---|---|
| Czerny Op. 821, Peters (15) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Mendelssohn Op. 30/38/67/85/102 (20) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Heller Op. 45, Lemoine (11) | ✓ | **✗ strong accent as a V below** (54) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| 31761040752289 (8) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Heller Op. 47, Ruthardt EP (7) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ (Ped. as 𝒫, not surveyed) |
| Mendelssohn Op. 53 FE colour (4) | ✓ | ✓ (long, 1 unit) | **✗ 0.55-il strokes** (8) | ✓ | ✓ | ✓ | ✓ | ✓ |
| Mendelssohn Op. 19b FE mono (4) | ✓ | **✗ long thin** (9) | **✗ tapered strokes** (20) | ✓ | ✓ | ✓ | ✓ | ✓ |
| Heller Op. 46, Lemoine (4) | ✓ (old quarter rest) | **✗ long thin, in the gap** (20) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| 138300 (3) | ✓ (old quarter rest) | **✗ long, in the gap** (8) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| BSG 7 and 8 (3) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ (C) | ✓ |
| Sibley Op. 38 aec1 (3) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| MacDowell, Woodland Sketches (3) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ (C) | ✓ |
| Musorgsky/Rimsky, Night (2) | ✓ | ✓ (median 2.3 il, 2 units) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Sibley 034b (2) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Gurlitt Op. 101 (1) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Polish pages, one by one (49) | ✓ | ✓ (056/069/071/077 have some long accents, 1-2 units each) | **✗ p065: faint thin ticks** (31); p055 mixed, not counted | ✓ (p065 hairline flags, 0 flag units) | ✓ (small naturals, as the shrink imitation) | ✓ | ✓ | ✓ |

No new uncovered shape was found outside the four classes already known. Every rest, flag, accidental, clef, time
signature and dynamic on the dev sets is drawn in a shape that training's fonts or plate imitations draw. The 2,056
units charged on covered shapes come from other mechanisms, listed in section 3.5.

## 3. Root causes

The 150 units in uncovered cells split into three causes. Each cause's cell units add up to the 150. The column
"Confirmed by edits" counts the cell's missing marks that the recipe's first step flipped: an edit of the real crop
lifts teacher-forced p(mark) above 0.5. The rest of each cell is in the Unattributed line: extra marks in those
cells, and missing marks that no edit flipped.

| # | Cause | Units in cells (P / V) | Confirmed by edits | Share of 150 |
|---|---|---|---|---|
| 3.1 | Staccato drawn as a stroke | 59 (31 / 28) | 14 (this review) | 39% |
| 3.2 | Strong accent drawn as a V below | 54 (0 / 54) | 39 (V-accent review, old crop) | 36% |
| 3.3 | Long thin accents | 37 (0 / 37) | 29 (between-staves review, old crop) | 25% |
| – | Unattributed within the cells | (150 − 82) | 68 | — |

The three causes overlap with no other: each cell belongs to one cause.

### 3.1 Staccato drawn as a stroke

**Contribution:** 59 units in three cells:
- Polish 065: 31 (23 missing, 8 extra);
- Op. 19b FE mono: 20 (11 missing, 9 extra);
- Op. 53 FE colour: 8.

Measured as the cells' charge. 14 missing staccatos are confirmed by crop edits.

**What it is:** These editions print staccato as a short vertical stroke or tick, not a dot. Op. 19b's strokes are
tapered wedges, by eye about 0.6-1 il long. Polish 065's are faint grey ticks above ledger-line notes. Op. 53's are
0.55-il strokes. Gold codes all of them as staccato, which is right by the Print standard: the print means
staccato.

**When it happens:** on every page of those plates. The reader drops the stroke-drawn marks. Their extras (17)
fall on other notes of the same pages and are not shown to be stroke-caused.

**Why it happens:**
- **Mechanism.** Training renders staccatissimo with Verovio's glyph and labels it with nothing: the vocabulary has
  no staccatissimo token. In the render sources that is 4,204 unlabelled staccatissimo notes, against 74,270
  staccatos (MARKS.md, 2026-11-30 23:30). In Bravura and Petaluma (Verovio) the glyph is a thin vertical stroke, in the
  other fonts a small wedge (`training_reference.png`, bar 1, G4).
- **What the reader learns.** A label count over 60,000 training crops (pdmx, musescore, marks; 20,000 each) finds
  53,189 staccato tokens and 0 staccatissimo. So a stroke above a note is the one shape training teaches to read as
  nothing.

**Why are we sure this is a problem?** Confidence: high for Op. 19b and Op. 53, medium for Polish 065.
- **Crop edits (`strokes/probe.py`, CPU, teacher forcing on the stored E reading).**
  - **Strokes found:** components 0.45-1.4 il tall, at most 0.4 il wide, height/width ≥ 2, staff lines removed,
    and not part of a vertical run of 1.6 il or more. That last test drops the stem pieces between ledger lines.
  - **Edits:** each stroke is replaced by a dot of training's size (0.38 il), or whited, or kept in its shape and
    inked black.

  | Page | Missing staccatos probed | p > 0.5 as printed | Stroke → dot | Whited | Stroke inked black |
  |---|---|---|---|---|---|
  | Polish 065 | 23 | 0 | **9** | 0 | 4 |
  | Op. 19b p005 | 4 | 0 | **2** | 0 | 0 |
  | Op. 19b p006 | 5 | 0 | **3** | 0 | 0 |
  | Op. 19b p013 | 2 | 0 | 0 | 0 | 0 |
  | Polish 055 (other plate, for comparison) | 8 | 1 | 1 | 1 | 1 |
  | Polish 022 (other plate, for comparison) | 5 | 0 | 0 | 0 | 0 |

  On 065, bars 5, 2 (F5), 1, 19 (×2), 16 (E5), 23 (×2) and 20 go from 0.001-0.06 to 0.83-0.91
  (`strokes_065.png`). Whiting the stroke never helps. Inking it black helps on 065 alone (4), where the plate is
  faded. So on 065 part of the cause is contrast. On Op. 19b it is the shape alone.
- **Synthetic reproduction (`synth/synth_strokes.py`, CPU, beam 4, training's renderer, 16 seeds).** A 065-like
  system has 28 staccatos per system. Three versions were drawn:
  - dots, the control;
  - Bravura's staccatissimo-stroke glyph (E4AA/E4AB) in the dot's place, with the label unchanged. It is close in
    shape to the staccatissimo that Verovio's Bravura and Petaluma draw unlabelled in training;
  - the same stroke in grey.

  Each version was drawn 16 times, and none was rejected by the renderer:

  | Drawing | Staccatos written | Share |
  |---|---|---|
  | Dot (control) | 448 of 448 | 100% |
  | Bravura's stroke | 4 of 448 | 0.9% |
  | Stroke in grey | 40 of 448 | 8.9% |

  No staccatissimo can be written, as there is no token. The miss is reproduced, with a control that reads every
  mark. See `synthetic_strokes.png`.
- **Earlier evidence:** the clear-miss review (MARKS.md, 2026-11-30 23:30, its 3.2) turned Op. 53 p017's and Op. 38
  p006's strokes into round dots on the real crops: < 1% → 81-91%. Its hand-drawn 0.6-il strokes on renders read
  85-88%, which did not reproduce the miss. A glyph close to the staccatissimo training draws unlabelled, as used
  here, does.
- **Ruled out:**
  - **The crop:** E keeps the strokes; the boxes in `strokes_065.png` are inside the crop.
  - **Neighbouring ink:** whiting the strokes changes nothing.
  - **The notes:** the edits touch only the strokes.
- **Root, not symptom:** one level down, the training labels: staccatissimo has no token, and its stroke-like glyph
  is drawn unlabelled. Whether the print's stroke is a staccato or a staccatissimo is the user's open question
  (MARKS.md, 2026-11-30). Gold says staccato.

**Examples:**
- Polish 065 system 0, bars 1-6 (`strokes_065.png`);
- Op. 19b p006 bars 45-46 (A3 staccato strokes over the eighths);
- Op. 19b p005 bar 4.

### 3.2 Strong accent drawn as a V below

**Contribution:** 54 units, all on Heller Op. 45 (Lemoine): 52 strong accents missing and 2 extra. The V-accent
Problem Review split its 48 old-crop units into:
- 39 on Vs below stem-up notes;
- 7 on wedges over dotted stem-down chords (a covered glyph in a hard context);
- 2 on a gold candidate (applied 2026-12-01).

**What it is:** Lemoine places the strong accent of a stem-up note below, drawn as a V. Training places strong
accents above: 19 of 11,298 stem-up strong accents in the render sources are placed below.

**Why are we sure this is a problem?** Confidence: high (established in the V-accent reviews,
https://claude.ai/artifact/Rw7vg1VAZRvrZaWRJXfFei and https://claude.ai/artifact/LtpzcBa8Tox2rtR89kMYV6).
- **Pilot:** fine-tuning on Vs cuts 39 to 21.
- **Verovio's V pasted onto the print:** reads no better than the print's own V, so it is the placement and dose
  training gives, not the stroke style.
- **Q8 (2026-12-02):** of p041's 12, 5 are gated by the first missed V and 4 by the dotted row.

Not re-tested here. Builder 2.1 (`--v-accents`) is approved for the next full training.

### 3.3 Long thin accents

**Contribution:** 37 units:
- Heller Op. 46 (Lemoine): 20;
- Op. 19b FE mono: 9;
- 138300: 8.

The between-staves review measured 29 units, on the old crop, on accents wider than any training accent.

**What it is:** These plates draw accents 2.2-5 il long and thin, often in the gap between the staves. Every
training font draws them 1.36-1.77 il.

**Why are we sure this is a problem?** Confidence: high (MARKS.md, 2026-11-30 22:45 and 2026-11-30 23:30).
- **Crop edits:** on 138300 p009, squeezing the printed accent to 2.0 il lifts p from 0.07 to 0.64.
- **Synthetic:** Verovio accents stretched to 4.2-5.6 il are read 0% of the time, against 100% for the 1.4-il
  control.

Not re-tested here. Builder 2.6 (`--long-accents`) is approved for the next full training.

### 3.4 The handed question: what in the numerals suppresses a stacked mark (not a glyph cause)

The fingering review found that whiting the numeral over a missed mark lets the reader write it. It asked whether
the editions' numerals differ from training's. **They do not, as far as the reader is concerned: the numeral's
shape and size are not the cause; its place is.**

- **Method.** The 36 stacked cases from the fingering review's Q2 were re-located in E's crops: each numeral box was
  template-matched from the old crop, and all 46 were found. Each system was scored teacher-forced on its stored E
  reading (`numerals/probe.py`, CPU). Every condition has one interline of white added above and below, so that a
  moved numeral is not cut off by the crop edge. The conditions:
  - as printed;
  - numeral whited;
  - Verovio's own fingering numeral (the same digit, in "Times, serif" at 303/180 il, as training draws it) in the
    numeral's place;
  - the printed numeral shrunk to that size, in place;
  - the printed numeral moved 0.6 il further from the staff.

| Condition (36 stacked cases) | p > 0.5 | median p |
|---|---|---|
| As printed | 2 | 0.011 |
| Numeral whited | **10** | 0.032 |
| Verovio's numeral in the numeral's place | 3 | 0.008 |
| Printed numeral shrunk to Verovio's size, in place | 3 | 0.013 |
| Printed numeral moved 0.6 il further from the staff | **9** | 0.043 |
| Control: 16 missed marks in the same systems with no numeral, whited / moved | 1 / 0 | 0.027 / 0.022 |

- **Result.** A numeral in training's own typeface and size suppresses the mark as much as the printed one (3
  against 2 of 36). Moving the printed numeral 0.6 il away frees as many marks as removing it (9 against 10).
- **Room above the crop.** Without the added room, the same probe gave 0 as printed and 9 whited, and the moved
  numeral was cut off by the crop's top edge. That first run is kept as `numerals/probe_v1_no_room.jsonl`.

- **Not the cause:** the numeral's typeface or weight (Verovio's digit suppresses as much), and its size (shrunk to
  training's size, it still suppresses).
- **Open:** why a training-like numeral at the print's distance suppresses on these crops but not on renders. The
  fingering review's Q3 read marks under Verovio numerals, touching ones included, at 192 of 192. That points to
  the real page around the stack, not to the glyph. Heller Op. 47 p021 s4's ten cases are not helped by any edit
  (whited 0.01), so they have another cause.

`numeral_edits_p157.png` shows 31761040752289 p157, system 1, bar 5.

### 3.5 Not this problem: where the 2,056 units on covered shapes come from

These units are charged on the surveyed classes, but the glyphs are training's own shapes. They are listed so that
nobody looks for them under glyphs again. Each is measured from the dumps; causes are at the level found tonight.

- **Flags (280 + 31 grace).**
  - 170 units are a note gold writes flagged while the reading beams it ("gold flag, reading beam"). Of these, 89
    are on 138300 p008 and p009, where the print beams the 32nd groups and the kern has no L/J
    (`gold_beams_138300_p009.png`; gold proposals below).
  - 68 units are gold beamed with the reading flagged.
  - 12 units are a different flag count on both sides: the only real flag misreads.
- **Time signatures (88).**
  - 48 units (Spec 5) are a C the reader writes as C while gold, as scored, has numeric 4/4. On Op. 45 p039 and
    Heller Op. 47 p036, gold has `*met(C)`, but music21's Humdrum reader drops it: the parsed gold has symbol ''.
    On BSG p009, Op. 46 p010, Op. 38 p008 and Op. 47 p020, gold has no `*met`.
  - The rest are meters at new pieces in mid-page:
    - Czerny's numbered exercises, where the reader writes no meter (20);
    - Polish 005, 023 and 097, where the reader writes one that gold lacks (12);
    - 065 and 069 (8).
- **Clefs (74):** a clef change written one bar early or late (an insert-delete pair), or left out at a new
  exercise (Czerny). The glyphs are standard.
- **Rests (866):** mostly the voice structure, not the glyph. The reader writes rests for voices the gold does not
  have (Polish 069, 61 extra; Czerny p046, 60) or leaves them out in interleaved voices (Czerny p071, 34). The rest
  shapes on these pages are standard; Lemoine's and 138300's old quarter rests are covered by the imitation.
- **Accidentals (377):** mostly faint, small accidentals in chords (Polish 087, 022, 055) and extra cautionaries
  (Czerny 33, Op. 53 25). Shapes are within the shrunk-natural imitation.
- **Accents and staccato on covered shapes (about 340):** the fingering stack (3.4; 36 cases), dense chords, marks
  in the gap, faint scans (Polish 055).

## 4. Grouping and follow-up

**Groups:** All three causes are one family: an articulation mark that training draws in only one shape or place,
which some plates draw differently.
- 3.1: a stroke is the staccatissimo training leaves unlabelled.
- 3.2: training places strong accents above.
- 3.3: training draws accents short.

3.2 and 3.3 already have approved builder options (2.1 V accents, 2.6 long accents) waiting for the next full
training. 3.1 has none.

**Recommendation: 0 child Problem Reviews.** All three causes are known at the root, and the uncovered cells are
small: 150 units, 1.0% of dev cost.
- **3.1 is ready for a Solution Review.** Its open part is the user's question, not a diagnosis: should a printed
  stroke be read as staccato (as gold codes it) or given a staccatissimo token? A builder option drawing some
  staccatos as strokes, with the label kept, is the obvious first option. Expected size: at most the 34 missing
  plus the cells' extras, about 0.1-0.2% of dev cost.
- **Outside this problem,** in the order of size:
  - rests charged on covered shapes (866 units, the largest surveyed class) deserve their own Problem Review on
    voice structure;
  - the 138300 beam gold (89 units) is a gold fix;
  - the `*met` parse (48 units) is a scorer fix (user's call).

| Child review | Covers | Metric | Why it needs its own review |
|---|---|---|---|
| (none) | — | — | 3.1-3.3 are diagnosed; the remaining questions are solution questions. |

### Gold and scorer proposals (not applied; "Gold confirmed by you" unavailable tonight)

1. **138300 p009 and p008: beams the print draws, missing from gold.** Spec 5 print fixes count bars from 0; the
   numbers below are music21's measure index + 1.

   | Page | Staff and bar | Units |
   |---|---|---|
   | p009 | staff 2 bar 5 | 6 |
   | p009 | staff 1 bar 6 | 18 |
   | p009 | staff 2 bar 6 | 20 |
   | p009 | staves 1 and 2, bar 10 | 4 + 4 |
   | p009 | staff 1 bar 13 | 2 |
   | p009 | staves 1 and 2, bar 14 | 4 + 3 |
   | p009 | staff 2 bar 16 | 2 |
   | p009 | staff 2 bar 18 | 1 |
   | p008 | staves 1 and 2, bar 14 | 4 + 4 |
   | p008 | staves 1 and 2, bar 22 | 9 + 8 |

   Checked by eye on p009 system 1: the triple-beamed F groups are written `48F#` with no L/J. The other bars need
   a look before any fix.
2. **Candidates only (gold flag, reading beam; not checked by eye):**
   - Polish 030 bars 18, 25, 26 (20 units);
   - Sibley Op. 38 p020 staff 2 bars 27-30 (10);
   - Czerny p059 bars 10-11 (10);
   - Op. 102 p002 bars 4, 5, 15 (9), p003 bars 20-21 (4), p005 bar 20 (4);
   - Op. 46 p017 bar 22 (6).

   The full list is `gold_beam_candidates.txt`.
3. **Scorer: read `*met(C)` / `*met(C|)` on kern gold.** music21's Humdrum reader drops it, so a printed and
   correctly read C costs 3 units per staff against gold's 4/4. That is 48 units on 8 Spec 5 page-bars. This
   changes the headline metric, so it is the user's call. If adopted, the four gold files without `*met`
   (BSG p009, Op. 46 p010, Op. 38 p008 bar 7, Op. 47 p020 bar 29) need `*met(C)` added after a look at the print:
   C is confirmed on BSG p009 and Op. 45 p039.

## Updates
- 2026-12-02 07:20 ET: Written overnight: survey of 15 Spec 5 editions and the charged Polish pages; 150 units on
  uncovered shapes, all in the three known articulation causes; stroke staccatos confirmed by crop edits and a
  render reproduction; numerals ruled out as a glyph cause.

---

## Tracker row: "Reviews waiting on you" (https://claude.ai/artifact/8DFgRX5iT4bupoMRfqjFPK)

**Where:** section 1, "Problem Reviews", a new row. Also mark queued item 4 (the edition-glyph survey) done in
"In progress".

> **Edition glyphs the reader has never seen** (pending_docs/glyph_survey_problem_review.md; no doc yet).
> - **Units:** 150 of 2,206 charged on the eight surveyed classes (1.0% of dev cost) fall on shapes training does
>   not draw.
> - **Causes:**
>   - staccato drawn as a stroke, 59 (new evidence: stroke → dot flips 14 of 34 missing; reproduced on renders);
>   - strong accent as V, 54;
>   - long accents, 37.
> - **No new shape class:** every rest, flag, accidental, clef, time signature and dynamic is drawn in a shape
>   training draws.
> - **Numerals:** not a glyph cause. Verovio's numeral in the print's place suppresses as much; moving the printed
>   numeral away helps.
> - **Children:** none. Recommends a Solution Review for strokes.
> - **Your calls:**
>   - is a printed stroke staccato or staccatissimo;
>   - the 138300 beam print fixes (89 units);
>   - reading `*met(C)` in the scorer (48 units).
