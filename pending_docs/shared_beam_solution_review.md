# Solution Review updates: "beam shared with another voice or hand"
https://claude.ai/artifact/EnGJcM5d8wrGHRZ4QpZJm1

Written 2026-12-02 by the shared-beam agent, as the doc could not be edited after the account switch. Three pieces:
1. **Section 3 (Key questions):** a new table row for Q14, after the Q13 row. Also change the lead sentence.
2. **Section 4 (Answers):** a new sub-section "Q14", after Q13's.
3. **"Two core problems, solved differently" and section 5:** the cross-hand updates, marked with where they go.

Then the tracker row text, in its own section at the end.

Scripts and outputs: `/tmp/claude-1000/-home-erikg-projects-noteworthy/4f812198-a044-467a-aa6f-b9c88d97d2e9/scratchpad/sr_beam_shared_q14/`.
That scratchpad is called `sr_beam_shared_q14/` below.

---

## 1. Section 3: Key questions

**Replace the lead sentence** ("Eleven questions. Q1–Q3, …") with:

> Twelve questions. Q1–Q3, Q9, Q10 and Q12 need only saved readings, data and the CPU. Q6 and Q11 need new reads or renders. Q13 and Q14 need short pilot fine-tunes on renders. Q9–Q13 were added on 2026-11-30 at the user's request; they ask whether the figure is learnable and how much data it takes. Q14 was added on 2026-12-01 at the user's request; it asks what about the scan defeats the figure.

**New row after Q13:**

| # | Question | How to answer | Decides between |
|---|---|---|---|
| Q14 | What about the scan makes Op. 53's cross-staff figure fail when clean renders read right? Op. 102 p005 bar 20 is in the same group. | The root-cause recipe on the real crops. (1) Edit or white out one feature at a time and read again. (2) An occlusion map, teacher-forced on gold. (3) Check the crop under E. (4) An algorithmic degradation that makes clean renders fail the same way, with a control. (5) Only if (4) reproduces: a pilot fine-tune with it against the matched control (ft_plain) on both dev sets. | For the cross-hand problem: a scan-look augmentation (Option 7 with new data) against Option 6 |

---

## 2. Section 4: Answers. New sub-section after Q13

### Q14. What about the scan defeats Op. 53's cross-staff figure?

**Answer:** no one feature does it. Three properties of the scan add up:
- **The heavy beam.** Its two levels are fused into one black bar about 1.3 interlines tall, and the chord heads sit right on it.
- **The ink's tone and grain.**
- **The tight engraving.** The scan prints 0.95 onsets per interline. Verovio draws the same bars at 0.64–0.69 at its tightest.

A degradation of fused beams plus scan tone makes clean renders fail as the scan does. The other hand's notes kept inside the beam fall from 95% to 30%, while the other notes stay at 89%. A fine-tune on that degradation repairs the renders (33% to 67% of cross notes, against the matched control). It does not transfer to the scan: Op. 53 system 1 keeps 0 of 20 cross notes, against the control's 6. Both dev sets get worse: pooled +0.439 [+0.236, +0.656].

Op. 102 p005 bar 20 has a different cause: the old crop. It cut the low beam of the bass run. Under the learned crop E the bar is read with both beam levels, and its beam units are 0.

**Data.**
- **Crop.** E's rows and the old emptiest-row rows were compared on the three cause pages (`dump_crops.py`). On Op. 53 p017 all six systems have identical rows, so the crop plays no part there. On Op. 102 p005 the crop of system 5 changes:
  - old crop: rows 2,127–2,485, which cut the beam under the bass run E2–B3;
  - E: rows 2,094–2,510, which include it.
- **Edits.** System 1 of Op. 53 p017 (bars 6–10) was edited on the page, one feature at a time (`edits.py`), and re-cut at E's rows at both crop heights. Each edit was scored two ways:
  - **Greedy:** read by dpo_control greedily on the CPU (fp32), then scored per bar on tokens (`rescore_edits.py`). "In beam" counts the 20 cross notes written as gold's form B has them: inside the shared beam, on staff 2. "Anywhere" counts the cross notes' pitches on staff 2 anywhere in the bar, a separate voice included.
  - **Teacher-forced:** gold in form B is written out from the kern (`op53_render.system_lmx`). The score is the summed log p of the 20 cross notes' pitch tokens (`occlusion.py`). A clean render of the same bars scores −3.1.

| Edit on the scan (system 1) | In beam / anywhere, of 20 (height 2.06; tight) | Bar 6 in beam, of 4 (height 2.06; tight) | Teacher-forced log p (height 2.06; tight) |
|---|---|---|---|
| none | 2 / 2; 8 / 8 | 0; 0 | −45.0; −37.0 |
| paper whitened, ink kept | 0 / 8; 4 / 4 | 0; 0 | −46.0; −38.6 |
| binarized | 0 / 10; 0 / 7 | 0; 0 | −50.3; −42.9 |
| fused beams opened by a slit | 3 / 11; 5 / 13 | 1; 3 | −52.4; −44.1 |
| beams filled uniform black | 4 / 8; 2 / 9 | 0; 0 | −43.9; −35.5 |
| stems under the beams whitened | 4 / 12; 4 / 11 | 0; 0 | −48.3; −41.0 |
| the left hand's own notes removed | 0 / 0; 2 / 6 | 0; 0 | −50.2; −37.5 |
| staff gap +2 interlines | 2 / 2; 2 / 2 | 0; 0 | −52.8; −39.5 |
| slurs, hairpin and *sf* whitened | 4 / 4; 4 / 12 | 0; 0 | −44.8; −40.2 |
| crop edges 1.5 interlines looser | 2 / 6; 2 / 6 | 0; 0 | −45.2; −43.9 |
| crop stretched 1.7× sideways | 8 / 11; 5 / 14 | 0; 0 | −24.6; −27.6 |
| clean renders of the same bars (reference, 16 renders) | 95% in beam | 100% | −3.1 |

- **Occlusion map.** A paper-toned patch, 1 interline square, was slid over the 2.06 crop at a 0.5-interline stride: 12,096 positions, teacher-forced on GPU. Per bar, the score without a patch is −4.3, −7.6, −12.9, −7.4 and −12.8.
  - Patches on the fused beam, and on the chord heads touching it, raise the bar's cross-note log p by +5 to +7 (summed over all bars, up to +9.5).
  - Patches on the cross notes' own heads lower it by 4 to 6.
  - Nothing above the chords (melody, slurs, *sf*) or on the bass staff moves any bar by more than 1.3.
- **Density.** Onsets per interline of width (`density.py`):

| Crops | Onsets per interline | Crops this dense or more |
|---|---|---|
| Op. 53 p017 system 1, the scan | 0.95 | |
| The same bars from Verovio, 16 renders (median) | 0.64 | 0% |
| The same bars at Verovio's tightest spacing | 0.58–0.69 | 0% |
| Training's rendered sets, 1,400 crops (median) | 0.39 | 0.2% |
| Q13's figure sets, 400 crops (median) | 0.63 | 7% |

- **Synthetic reproduction.** Op. 53 bars 6–10, 11–12, 14–15 and 16–18 were written in form B from gold and drawn by training's renderer (`op53_render.py`). Each was drawn 8 times per style, in plain and thick-beam styles: 64 renders. Algorithmic looks were applied, using no scan texture (`looks.py`); the paper and ink figures are the Op. 53 crop's own statistics:
  - **scan_paper:** grey paper at 206 with a mottle and grain, and grey ink with grain;
  - **fused_beams:** the white between beam levels filled;
  - **squeezed:** 0.67 of the width;
  - **padded:** white bands, as crop_at_rows pads a grey crop.

  Reads were greedy on GPU (`synth.py`). The teacher-forced score is on bars 6–10, three renders per style (`synth_tf.py`).

| Look on the renders | dpo_control: cross / other notes kept, 64 renders | Bars 6–10 cross notes in beam | Teacher-forced log p, bars 6–10 |
|---|---|---|---|
| clean (the control) | 98% / 98% | 95% | −3.1 |
| scan_paper + padded | 89% / 98% | 75% | −13.6 |
| fused_beams | 98% / 98% | 96% | not measured |
| squeezed | 96% / 97% | 90% | −9.4 |
| squeezed + scan_paper + padded | 83% / 97% | 71% | −25.6 |
| **fused_beams + scan_paper + padded** | **73% / 89%** | **30%** | not measured |
| squeezed + fused_beams + scan_paper + padded | 70% / 93% | 31% | not measured |
| the scan itself, system 1 (greedy; height 2.06 and tight) | | 10%; 40% | −45.0; −37.0 |

- **Pilot** (`ft_look.py`, `gpu_b.sh`, `score_arm.sh`, `compare.py`, `beam_guard.py`):
  - **Arm:** dpo_control fine-tuned with Q13's recipe (1,500 steps of cross-entropy at 1e-5, batch 8). Each batch held 2 figure crops, 2 hidden-group crops and 4 ordinary rendered crops. The figure crops were 2,000 of Q13's shared-beam training renders under fused_beams + scan_paper + padded, applied before training's own augmentation. No real scans were used.
  - **Matched control:** sr_inner_breaks' ft_plain: the same recipe, its arm crops plain renders. Its greedy dev reads under the learned crop E come from the grace review (`grace_ab/out/{P,V}.control`), scored here the same way.
  - **Scoring:** OMR-NED Voicing, slurs by note, whole-page alignment, `--ambiguous-marks --either-ottava`, each set's print fixes. Polish print gold is the one rebuilt on 2026-12-01; Polish dev is 49 pages without its songs. The paired page bootstrap used 5,000 resamples, and pooled is the mean of the two sets' changes.

| Dev set (greedy, crop E) | Control ft_plain | Arm | Arm − control, 95% CI | Pages better / worse |
|---|---|---|---|---|
| Polish (49 pages) | 3.033 | 3.543 | +0.509 [+0.204, +0.835] | 16 / 33 |
| Spec 5 (90 pages) | 4.179 | 4.547 | +0.369 [+0.122, +0.637] | 35 / 54 |
| Pooled | | | **+0.439 [+0.236, +0.656]** | |

The cause pages, at beam 4 under E. Units are OMR-NED edits (ned_costs.py, whole page, print fixes):

| Reader | Op. 53 p017 page | Op. 53 bars 2 / 6 / 10 / 14 / 26 | Op. 53 system 1 cross notes in beam, of 20 | Czerny p046 page / bar 7 | Op. 102 p005 page / bar 20 (beam units) | Renders: bars 6–10 in beam, under the look |
|---|---|---|---|---|---|---|
| dpo_control | 624 | 38 / 35 / 35 / 32 / 22 = 162 | 4 | 1,357 / 65 | 76 / 35 (0) | 30% |
| control ft_plain | 650 | 38 / 35 / 32 / 36 / 16 = 157 | 6 | 890 / 65 | 78 / 35 (0) | 33% |
| arm | 697 | 29 / 33 / 28 / 28 / 32 = 150 | 0 | 967 / 50 | 87 / 34 (0) | 67% |

Guardrail on the sibling class "heavy single beam read as two": beam units by levels on both dev sets, control against arm.

| Set | Single read as two | Two read as one | Other beam edits |
|---|---|---|---|
| Polish | 32 → 27 | 27 → 30 | 164 → 197 |
| Spec 5 | 108 → 31 | 54 → 77 | 719 → 688 |

**Op. 102 p005 bar 20.** Under the old crop at height 2.06, the bass run is read `E2 eighth … beam:begin` with one level, greedy and beam 4. That is section 2's reading. Under E it is `E2 16th … beam:begin beam:begin`, at both heights, greedy and beam 4 (`op102.py`). On the full page read under E (dpo_control, beam 4), bar 20 has 0 beam units, where section 1 counted 4. The bar still costs 35 units of other kinds, the same in every reader.

**Examples.**
- **Scan, bar 6, second group.** dpo_control reads `E4 16th beam:begin beam:begin chord G4 chord B4 D4 16th chord F4 …`: the D#4 becomes the base of a staff-1 chord.
- **Fused-beam render, same group.** It reads `chord G4 chord B4 E4 16th chord G4 chord B4 E4 16th`: the cross note again gives way to the right hand's chord run, and the voice stays one voice.
- **On the real crop, the texture edits** (paper whitened, binarized) bring the D#4s of bars 6–7 back only as a separate voice 6, `D4 16th sharp stem:up beam:begin beam:begin D4 D4 D4`, back to back at the wrong onsets. That is Q11's two-voice failure, not the figure.

**What it means.**
- **Op. 53's failure is visual and compound.** The fused beam, with the chord heads on it, is what the reader looks at instead of the cross notes. On renders it bites only when the ink is scan-toned, and on the scan the tight spacing adds to it. No single edit of the real crop restores the figure; stretching it sideways comes closest, and bar 6 never comes back.
- **The reproduction holds on renders but is incomplete for the scan.** Training on it repairs the renders and leaves the scan as it was (Op. 53 system 1: 0 of 20). It costs both dev sets about 0.4 points. The pilot moved beam-level errors from "single read as two" to "two read as one" on Spec 5 (108 → 31, 54 → 77) and added Polish beam edits. That is the risk the fused look carries.
- **This rules out the fused-beam + texture augmentation** as Option 7's data for the cross-hand problem. Spacing is the one property no render reaches (0.95 against 0.69 at most), so a render-only augmentation would have to squeeze glyphs, which the synthetic test did not show to help.
- **Op. 102 p005's 4 units are a crop cause**, already fixed by E. The cross-hand problem is now Op. 53 p017 alone: 15 units single pass in section 1's count. After the "one beam too many" rule's removal, 3 of them are beam units (bar 14); the rest of the bars' cost is the dropped voice (Q7).

**Confidence:**
- **High:** that no single edit restores the figure; the occlusion pattern; the density gap; the dev result, whose CI excludes 0 on both sets; and Op. 102's crop cause.
- **Medium:** the compound explanation. Greedy reads on the real crop tip from small changes: the same unedited crop keeps 2 cross notes at one height and 8 at the other. The teacher-forced score is the steadier measure.
- **Low:** whether a spacing-faithful degradation would transfer. Verovio cannot draw it, and an anisotropic squeeze changes the glyphs too.
- **Caveats:** one seed; the edits were read on the CPU in fp32; 64 renders from one page's gold, so the renders are the dev page's own music, used as a probe and never trained on.
- **GPU:** about 80 minutes.

---

## 3. "Two core problems, solved differently" and section 5: cross-hand updates

### 3a. "Two core problems, solved differently" table
Change the column "Shared across the hands" in these rows:
- **Bars:** "Op. 53 p017 bars 2, 6, 10, 14, 26 (Op. 102 p005 bar 20 was the old crop's: fixed by the learned crop E, Q14)"
- **Units (single pass):** "15 of 22 (Op. 102's 4 now 0 under E)"
- **Kind of gap:** "visual and compound (Q14): the fused heavy beam under the chords, scan-toned ink and an engraving tighter than any render (0.95 against 0.69 onsets per interline)"
- **How we solve it:** "Not by a scan-look fine-tune: the degradation that reproduces the failure on renders fixes the renders, not the scan, and costs both dev sets (pooled +0.44, Q14). Live with it (Option 6) unless the user allows real scans with the figure in training."

### 3b. Section 5 (Recommended solution)
**Add after the Recommendation paragraph**, as a new paragraph that starts with "Cross-hand problem (updated 2026-12-02, Q14)":

> Cross-hand problem (updated 2026-12-02, Q14): live with it for now (Option 6 for Op. 53 p017). Op. 102 p005 bar 20 is no longer part of it: its 4 units were the old crop's, and the learned crop E fixed them. Op. 53's figure fails on three scan properties at once: the fused heavy beam with the chord heads on it, scan-toned ink, and a spacing tighter than Verovio can draw. An algorithmic degradation of the first two makes renders fail the same way (cross notes kept 95% → 30%), and training on it repairs the renders (33% → 67%). It does not reach the scan: Op. 53 system 1 keeps 0 of 20 cross notes, against the control's 6. Both dev sets worsen, pooled +0.439 [+0.236, +0.656], so it is not adopted. The remaining lever is real scans that carry this figure, from editions outside the benchmarks. That needs the user's OK (no real scans in training without it). The same-staff problem (Czerny 046 bar 7) keeps Option 7's figure data as before.

**Scorecard: new row.**

| Question | 1 Guard or remove the rule | 3 Value from beam tokens | 5 Interlocking data in the main mix | 6 Live with it | 7 Targeted fine-tune |
|---|---|---|---|---|---|
| Q14 what defeats the scan | – | – | X for the cross-hand figure: renders do not reach the scan | S for the cross-hand figure | X with a scan look: pooled +0.44, the scan unchanged |

**Coverage table:** change the row "Op. 102 p005, written by the model" to:

> Op. 102 p005 (old crop) | 4 / 4 | fixed by the learned crop E (Q14) | – | 4 / 4 (already removed)

**"What would change the decision":** add this sentence:

> For the cross-hand figure, a degradation that reproduces the failure on renders and also transfers to the real crop would reopen Option 7. So would the user's OK to train on real scans of other editions with this figure.

**Section 6 (Metrics):** in the subproblem table, change the Op. 102 row's "Option 7: share removed" to "removed by the learned crop E (Q14)". Change the Op. 53 rows to "Option 6 for now (Q14)": 0 removed.

---

## Tracker row text: "Reviews waiting on you"
https://claude.ai/artifact/8DFgRX5iT4bupoMRfqjFPK

**Move** the row "Beam shared with another voice or hand" from "In progress" to **"2. Solution Reviews: decide"**, with this text:

> **Q14 answered (2026-12-02); your call.** Op. 53's cross-staff figure fails on three scan properties at once: a fused heavy beam with chord heads on it, scan-toned ink, and spacing tighter than any render. A matching degradation reproduces the failure on renders and is learned there, but does not transfer to the scan (Op. 53 system 1: 0 of 20 cross notes) and worsens both dev sets (pooled +0.439 [+0.236, +0.656]). Op. 102 bar 20 was the old crop's, fixed by E. Recommendation: live with the cross-hand figure unless you allow real scans with it in training; Czerny's same-staff figure keeps Option 7.
