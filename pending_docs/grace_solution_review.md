# Solution Review updates: "Grace note's flag count"
https://claude.ai/artifact/PCze6wM6VzqP27yXSrwGgf

Written 2026-12-02 by the grace agent, because the doc could not be edited after the account switch. Five pieces:
1. **Section 3 (Key questions):** rows Q16–Q19 are already in the doc's table (added 2026-12-01 17:40, before access
   was lost). One change: the lead note below the table.
2. **Section 4 (Answers):** four new sub-sections, Q16 to Q19, after Q15's.
3. **Section 5 (Recommended solution):** an added paragraph and new rows for the option table.
4. **Section 6 (Metrics):** one sentence.
5. The tracker row text, in its own section at the end.

Scripts and outputs are in the session scratchpad, folder `grace_ab/`:
`/tmp/claude-1000/-home-erikg-projects-noteworthy/4f812198-a044-467a-aa6f-b9c88d97d2e9/scratchpad/grace_ab/`.

---

## 1. Section 3: Key questions

**Add after the paragraph "Option 2.7 …" (the last paragraph under the table):**

> Q16–Q19 were added on 2026-12-01 at the user's request. Each asks whether a fine-tune with one kind of training data
> helps, answered by a pilot against a matched control on both dev sets. A Retrospective follows only a change proven
> there.

---

## 2. Section 4: Answers. New sub-sections after Q15

**Common to Q16–Q19 (put this paragraph once, before Q16):**

> *Answered 2026-12-02.* **Method shared by Q16–Q19.**
> - **Matched control:** the plain arm of the inner-breaks review (sr_inner_breaks/ft_plain).
>   - 1,500 steps from dpo_control at lr 1e-5, cross-entropy, seed 0.
>   - Each batch of 8 holds 2 arm crops (4,354 renders), 2 hidden-group crops and 4 crops of training's rendered mix.
> - **Each arm** changes one thing, keeping the same pool sizes and seed, so the batches are the control's.
>   - (a) and (b) swap in the same systems, drawn with graces inside groups or with wide staff gaps.
>   - (c) adds an augmentation to every pool's crops.
> - **Dev reads:** greedy, under the learned crop E (the default since 2026-12-01). The control's dev pages were read
>   again under E, so both arms share the same crop.
> - **Scoring:** the headline: OMR-NED with Voicing, slurs by note, `--whole-page-alignment`, `--ambiguous-marks`,
>   `--either-ottava`, and each set's print fixes.
>   - Polish print gold was rebuilt on 2026-12-01 with `eval/gold_overrides.py`.
>   - Pages: Polish 49 (dev less its 7 song pages), Spec 5 90.
> - **Intervals:** paired page bootstrap, 5,000 resamples; pooled = the mean of the two sets' mean changes.
> - **Dev graces:** each gold grace paired with the reading's by pitch order, page and staff (as the Problem Review
>   counts). A grace is wrong when its flag/beam count differs from print-fixed gold.
> - **The control under E:** Polish 3.033, Spec 5 4.179. Graces wrong: Polish 17 of 239 found, Spec 5 23 of 264.
> - **Noise:** across the six pilots, the same 4 Polish graces (047 bars 5–6) flip between right and wrong. So a
>   change of ±5 graces on a set is within training noise.

### Q16. Does a fine-tune with graces drawn inside beamed groups help?

**Answer:** no.
- The reader learns the shape:
  - On held-out renders, graces whose value differs from their neighbour are read right 92%, up from 65%.
  - On dev it fixes all 10 of Op. 67 p011's graces, the core of cause 3.2.
- But both dev sets get worse, and pooled is significantly worse: +0.250 [+0.017, +0.512].
  - Dev grace errors rise from 17 to 24 on Polish and from 23 to 33 on Spec 5.
  - The arm writes 52 more graces than the control on Spec 5, inventing graces.
- It fails the adoption bar.

**Data:**
- **Builder option** `--beamed-graces` in `train/build_seq_dataset.py`, with `train/seq/beamed_graces.py` and 8 tests.
  - A figure of 1 to 3 graces goes before an inner note of a beamed group, never its first.
  - Its value matches the next main note's beam count on half the figures and differs on the other half. That
    corrects Q9, whose every grace differed.
  - A single eighth is slashed on 70% of draws.
  - Pitches are copied from the group's notes, so the drawing needs no hidden accidental.
- **Arm crops:** the control's own 4,834 systems with figures added (each from its own generator, so every engraving
  draw is the control's).
  - In 400 checked systems, graces in the labels went from 202 to 1,316.
  - 5 systems took no figure (logged).
  - 2 Polish-style systems differ from the control's, because Verovio drew them differently; the count is the same.
- Scratch: `build_arm.py`, `ft_arm.py --crops graces`, `eval_graces.py` (held-out: 480 crops of scores 6,400 on).

| Measure | Control | Graces arm | Change [95%] |
|---|---|---|---|
| Polish OMR-NED, 49 pages | 3.033 | 3.372 | +0.338 [+0.002, +0.713]; 19 better, 23 worse |
| Spec 5 OMR-NED, 90 pages | 4.179 | 4.341 | +0.162 [−0.163, +0.540]; 41 better, 43 worse |
| Pooled | – | – | +0.250 [+0.017, +0.512] |
| Polish graces wrong (of found) | 17 of 239 | 24 of 235 | +7 (6 fixed, 13 broken) |
| Spec 5 graces wrong (of found) | 23 of 264 | 33 of 255 | +10 (12 fixed, 22 broken) |
| Graces written, Spec 5 (gold 301) | 289 | 341 | +52 |
| Held-out renders: graces paired | 526 | 1,315 | the control drops most graces inside groups |
| Held-out: right where the grace differs from its neighbour | 173 of 266 (65%) | 589 of 642 (92%) | |
| Held-out: right where it matches | 235 of 260 (90%) | 655 of 673 (97%) | |

**Examples:**
- **Fixed:** Op. 67 p011 bars 4, 8, 12, 16, 18, 20, 28, 32, 36 and 44, the slashed eighth inside a 16th group, now
  eighths. Also Op. 38 p008 bar 11.
- **Broken:**
  - Czerny Op. 821 p023 bars 13–17: four-note 32nd grace groups, right in the control, now read as 16ths. That is 18
    of the 22 Spec 5 breaks. The builder's figures hold at most 3 graces.
  - Polish 047 bars 5–6 and 103 bar 8 (the near-tie and fused-flag graces), 071 bar 10 and 093 bar 5.
- **Beyond graces:** note insertions and deletions rise by 233 units on Polish and 147 on Spec 5.

**What it means:**
- Cause 3.2 is a training gap that this builder closes: the Op. 67 shape reads right after it.
- The arm as built over-teaches graces. The reader invents them on Spec 5 and turns four-note 32nd groups into 16ths.
- A revised builder would need two changes:
  - figures of up to 4 graces, with 32nd groups common;
  - a share of figures before the group, as most print has them.
- Inside a larger fine-tune, with grace units as a guardrail, the shape is worth another pilot. Alone it fails.

**Confidence:**
- High that this version fails: the pooled interval clears 0.
- High that the shape is learned: held-out renders and Op. 67 p011 agree.
- Medium on why it breaks Czerny p023: inferred from the figure sizes, not tested.

### Q17. Does a fine-tune with wider staff gaps (8 to 11.5 interlines) help, and what else does it change?

**Answer:** no.
- The headline does not move: pooled −0.010 [−0.197, +0.206].
- Dev graces split: Polish worse (17 to 20), Spec 5 better (23 to 17).
- The gaps change the kind of error more than the amount. On both sets:
  - Tuplet and voice edits fall: Spec 5 tuplets −290 units, voices −123.
  - Note insertions and deletions and whole bars rise: Spec 5 notes +195, bars +184.
  - The totals barely move: Polish 3,394 to 3,339 units, Spec 5 13,485 to 13,521.

**Data:**
- **Builder option** `--wide-staff-gaps` (spacingStaff 16–23, i.e. 8–11.5 interlines, against training's 3–8).
  - The usual draw is mapped onto the wide range, so a wide build takes the same random draws as a plain one and
    differs in the gap alone (`train/test_staff_spacing.py`, 3 tests).
- Arm crops: the control's systems, identical labels, every crop redrawn with the wider gap.
- Units by kind: `ned_costs.py --whole-page` edits with the print fixes (scratch `units_by_kind.py`).

| Measure | Control | Wide arm | Change [95%] |
|---|---|---|---|
| Polish OMR-NED, 49 pages | 3.033 | 2.982 | −0.051 [−0.268, +0.158]; 23 better, 19 worse |
| Spec 5 OMR-NED, 90 pages | 4.179 | 4.210 | +0.031 [−0.268, +0.416]; 43 better, 36 worse |
| Pooled | – | – | −0.010 [−0.197, +0.206] |
| Polish graces wrong (of found) | 17 of 239 | 20 of 239 | +3 (2 fixed, 5 broken) |
| Spec 5 graces wrong (of found) | 23 of 264 | 17 of 259 | −6 (6 fixed, 0 broken) |

What else changes, units by edit kind (control → wide arm):

| Kind | Polish | Spec 5 |
|---|---|---|
| Beams | 223 → 212 (−11) | 881 → 865 (−16) |
| Graces (pitch, slash, look) | 101 → 106 (+5) | 95 → 86 (−9) |
| Articulations | 119 → 137 (+18) | 345 → 377 (+32) |
| Ties | 106 → 117 (+11) | 152 → 151 (−1) |
| Extras (slurs, dynamics, pedals, fermatas) | 607 → 595 (−12) | 964 → 975 (+11) |
| Expressions | 51 → 49 (−2) | 46 → 41 (−5) |
| Tuplets | 375 → 280 (−95) | 3,163 → 2,873 (−290) |
| Voices | 372 → 323 (−49) | 1,858 → 1,735 (−123) |
| Notes and rests | 669 → 718 (+49) | 3,423 → 3,618 (+195) |
| Pitch and accidentals | 437 → 430 (−7) | 1,257 → 1,326 (+69) |
| Bars | 75 → 112 (+37) | 408 → 592 (+184) |
| Total | 3,394 → 3,339 | 13,485 → 13,521 |

**Examples:**
- Fixed: Op. 67 p011 bars 12–32 (six slashed eighths); Polish 017 bar 29 and 051 bar 9.
- Broken: Polish 047 bars 5–6 (three graces, the noise graces) and 093 bar 5.

**What it means:**
- Polish's wide gaps are not what makes its graces fail. That agrees with Q14, where squashing the gap tipped only
  near-ties.
- Wide-gap renders shift errors between kinds, fewer tuplet and voice edits but more missed notes and bars, with no net
  gain. Polish is the set whose gaps they copy, and it does not improve beyond noise.

**Confidence:** medium. One seed. The kind-by-kind shifts are large and repeat on both sets, but they come from one run.

### Q18. Does a fine-tune with ink bleed, revised until workable, help?

**Answer:** not yet. Five versions were tried; none passes the adoption bar, and none moves the headline beyond noise
(every pooled interval spans 0).
- v4, ink pooling, is the most workable: it fills narrow white without thickening strokes.
  - Pooled +0.019 [−0.108, +0.154].
  - Dev graces 17 to 10 on Polish and 23 to 21 on Spec 5.
  - Beam units −25 and −44.
- v5, the same pooling at twice the share, kept none of that gain. So v4's grace drop may be partly noise.

**Data:**
- Each version is an `omr.augment` setting drawn on its share of every pool's crops: `InkBleed(blur, level, share)`, or
  the new `InkPooling(width, share)`, a morphological closing of the ink.
- Calibration (scratch `calibrate_bleed.py`) measured the scans' beam runs and the white between them as the Problem
  Review did, on the failure pages' renders:
  - scans 0.35–0.38 and 0.16–0.22 interline;
  - clean renders 0.38 and 0.19.
- The v2 setting keeps beams at or under 0.42 and white at or over 0.14. Pooling leaves beam thickness unchanged by
  construction.
- **Why pooling:** on the failure pages' renders, dpo_control with a closing of 0.15 interline reproduces 9 of 16 Spec 5
  scan misreads. Heavy bleed does about as well, and pooling breaks 5 of 33 right graces. Clean renders reproduce 4 (Q19's table).

| Version | Design | Polish change [95%] | Spec 5 change [95%] | Pooled [95%] | Graces wrong, Polish / Spec 5 (control 17 / 23) |
|---|---|---|---|---|---|
| v1 (Q13) | heavy bleed: blur 0.07–0.10, level 210–225, share 0.15 | +0.03 [−0.20, +0.27] | −0.07 [−0.28, +0.13] | −0.02 [−0.17, +0.14] | 12 → 17 / 19 → 22 (old crop, own control) |
| v2 | calibrated bleed: blur 0.03–0.06, level 0.5–0.7, share 0.15 | +0.031 [−0.135, +0.212] | +0.047 [−0.193, +0.321] | +0.039 [−0.108, +0.200] | 18 / 22 |
| v3 | heavy bleed at a lower share, 0.05 | −0.033 [−0.287, +0.214] | +0.052 [−0.154, +0.287] | +0.009 [−0.155, +0.181] | 17 / 17 |
| v4 | ink pooling: white under 0.12–0.25 interline filled, share 0.15 | +0.032 [−0.133, +0.210] | +0.006 [−0.186, +0.210] | +0.019 [−0.108, +0.154] | 10 / 21 |
| v5 | v4 at share 0.30 | +0.010 [−0.194, +0.208] | +0.067 [−0.138, +0.248] | +0.038 [−0.100, +0.170] | 17 / 19 |

Beam units (Polish / Spec 5, control 223 / 881): v2 190 / 868; v3 203 / 855; v4 198 / 837; v5 215 / 891.

**Examples:**
- **v4 fixes:** Polish 017 bars 22, 26 and 29; 051 bar 9; 055 bars 1, 3 and 5 (five graces); Op. 67 p011 bars 4, 16,
  18, 20 and 32.
- **v4 breaks:** Polish 093 bar 5 (two graces) and Spec 5 p014 bar 20 (three).
- **Every version** leaves the fused-flag graces of Op. 53 p005 bars 25, 27, 28 and p007 bar 4 wrong. That is the
  cause (3.1) bleed was meant to teach.

**What it means:**
- Calibrating bleed to the scans (v2) or showing it less often (v3) removes v1's harm but adds no gain.
- Every version lowers beam units on Polish (190–215 against 223), and all but v5 on Spec 5.
- Pooling is the only design that lowers both grace and beam errors on both sets. But its doubled share (v5) does not, so
  the gain is not shown to be real.
- No version teaches the reader to count fused flags on the scans: Op. 53 p005 stays wrong in all five.
- Following Q11, any grace-only change is too small to pass the pooled bar alone. Pooling could ride in the next full
  training as an augmentation, with grace and beam units as guardrails.
- One more seed of v4 against the control would settle whether its gain is real (about 25 GPU minutes).

**Confidence:**
- High that no version passes.
- Low on v4's grace gain: one seed, and v5 does not repeat it.

### Q19. Does a fine-tune with an algorithmic, scan-inspired degradation that reproduces the Polish failures help?

**Answer:** not tested, because no degradation reproduces the Polish failures. Six new looks were drawn on renders with
no real scan texture. None makes the renders fail where the Polish scans do:
- the stable failures (047 bars 5–6, 051 bar 9, 022 bar 6, 091 bar 7, 103 bar 8) stay right;
- the one look that reproduces any Polish misread (rough + mottled + Polish ink) gets only 017 bar 22 and 081 bar 7.
  Those are cause 3.3's heavy flags, which Bravura already reproduced.

Under the user's rule, no fine-tune was run.

**Data:**
- **Reader:** dpo_control at beam 4, crop height 2.06, rows by the learned crop.
- **Pages:** the 18 failure pages' grace systems (58), drawn by Verovio from unfixed gold.
- **Targets:** the graces the scan misreads under crop E (crop_adopt's dpo_control reading): Polish 20 of 231 found,
  Spec 5 18 of 264.
- **Looks** (scratch `scan_looks.py`, `rr.py`, `analyze_looks.py`):
  - rough: stroke edges thresholded against fine noise;
  - mottled: ink lightened by a 0.3-interline texture;
  - closing: white under 0.15 interline filled;
  - Polish ink: 9 px per interline, ink 70 on paper 217;
  - two combinations.

| Look | Polish render graces wrong | Polish scan misreads reproduced | Polish scan-right broken | Spec 5 scan misreads reproduced | Spec 5 scan-right broken |
|---|---|---|---|---|---|
| clean | 1 of 168 | 0 of 17 | 1 of 123 | 4 of 16 | 3 of 33 |
| rough | 2 of 149 | 0 of 17 | 1 of 107 | 9 of 13 | 4 of 31 |
| mottled | 1 of 164 | 0 of 17 | 0 of 119 | 9 of 14 | 5 of 31 |
| closing | 1 of 171 | 0 of 17 | 1 of 126 | 9 of 16 | 5 of 33 |
| Polish ink | 1 of 176 | 0 of 17 | 0 of 128 | 2 of 16 | 3 of 32 |
| rough + mottled + Polish ink | 2 of 168 | 2 of 16 | 0 of 126 | 7 of 13 | 7 of 30 |
| closing + Polish ink | 2 of 177 | 0 of 17 | 0 of 128 | 9 of 15 | 5 of 31 |

**Examples:**
- Spec 5's Op. 67 p011 bars 8–20 and Op. 38 p008 bar 17 fail under rough, mottled and closing, as on the scan.
- Polish 047's 16th pairs stay 16ths under every look; the scan reads them as 32nds.

**What it means:**
- Spec 5's failures follow from ink weight and texture, and three looks reproduce them. That led to Q18's v4.
- The Polish stable failures do not come from any print property tested here or in the Problem Review: about 15
  earlier conditions, plus these 6.
- They remain unattributed. Fine-tune on printed scans with graces (2.9) stays the only option aimed at them.

**Confidence:** high that these six looks do not reproduce Polish. The space of looks is open, so this does not rule
out every algorithmic look.

GPU (all of Q16–Q19): 228 minutes:
- 2026-12-01 17:58–20:51;
- 2026-12-02 00:56–03:34.

The user's machine was needed in between.

---

## 3. Section 5: Recommended solution

**Add as a new paragraph after "Recommendation: …" (the paragraph that starts "Recommendation: have the user judge"):**

> **Q16–Q19 (2026-12-02):** no augmentation passes the bar alone, so the recommendation stands.
> - The beamed-grace builder shows cause 3.2 can be taught: Op. 67 p011's 10 graces are fixed. As built it invents
>   graces and breaks Czerny's 32nd groups (pooled +0.25 [+0.02, +0.51]), so it needs a revision before any full run.
> - Wide staff gaps and every bleed version are neutral on the headline. Ink pooling (Q18 v4) is the one bleed design
>   that lowered grace and beam errors on both sets, but a doubled share did not repeat it.
> - Two candidates could join the next full training's mix, with grace, beam and note units as guardrails:
>   - pooling at share 0.15, after one more seed confirms its gain;
>   - a revised beamed-grace builder, after its own pilot.
> - The Polish stable failures stay unattributed (Q19).

**New rows for the option table (Q16–Q19 as new columns would make it too wide; add these four rows under the table,
as a second small table headed "Q16–Q19"):**

| Option | Q16 | Q17 | Q18 | Q19 |
|---|---|---|---|---|
| 2.1 Live with it | supports: as built the builder makes dev worse | supports: neutral | supports: no version passes | supports: Polish not reproduced |
| 2.6 Contrast grace training data | supports the cause, rules out this build: Op. 67 fixed, pooled +0.25 | neutral | neutral | neutral |
| 2.9 Fine-tune on printed scans | neutral | neutral | neutral | supports: the only option left aimed at Polish's stable failures |
| 2.10 Augmentation that makes renders fail like the scans | neutral | weakens: wide gaps neutral | weakens: 5 versions neutral; pooling the only lead | rules out for Polish: no look reproduces |

---

## 4. Section 6: Metrics

**Add after the "Expected: …" sentence:**

> Q16–Q19 change no expected number: no augmentation was adopted.

---

## 5. Tracker row ("Reviews waiting on you", https://claude.ai/artifact/8DFgRX5iT4bupoMRfqjFPK)

**Move** the "Grace note's flag count" row from "In progress" to "2. Solution Reviews: decide". Put the
"↳ Grace flags misread on scans" Problem Review row right under it.

**New text for its middle cell:**

> Done 2026-12-02 03:45 (Q16–Q19, answers in pending_docs until docs access returns). None passes the bar.
> - (a) Beamed graces: the shape is learned (Op. 67 p011's 10 graces fixed), but pooled +0.25 [+0.02, +0.51]: it
>   invents graces and breaks Czerny's 32nd groups.
> - (b) Wide gaps: pooled −0.01 [−0.20, +0.21]; fewer tuplet and voice edits, more missed notes and bars.
> - (c) Five bleed versions, all neutral. The best is ink pooling: pooled +0.02 [−0.11, +0.15], graces 17 → 10 /
>   23 → 21, but not repeated at twice the share.
> - (d) No algorithmic look reproduces the Polish failures, so no fine-tune.

**New text for its last cell:**

> Your call: one more seed of pooling (about 25 GPU minutes), and a revised beamed-grace builder (up to 4-grace
> figures)? Or live with it.
