# Solution Review: articulation between the staves — Q6 and Q7

**Target doc:** Solution Review "articulation between the staves", https://claude.ai/artifact/M1P977CHyCtp16zs7EFXr4
(Problem Review: https://claude.ai/artifact/VztF9iqvMg36THiafn7b7p).

The questions are numbered after Q5, the last one in MARKS.md. If the doc already has a Q6, renumber them.

> **Banner (put at the top of the doc, under the title):** Answered overnight 2026-12-02; questions queued by the user; nothing adopted.

Where each piece goes:
1. **Section 3 (Key questions):** two new table rows, Q6 and Q7, after Q5 (text below).
2. **Section 4 (Answers):** two new sub-sections, "Q6" and "Q7", after Q5's (text below).
3. **Section 5 (Recommendation):** replace the recommendation paragraph with the text under "Section 5" below.
4. **Figures:** in `pending_docs/between_staves_place/`, uploaded into the doc where named:
   - `q1_op46_p011_moves.png`
   - `q2_gap_distance_histogram.png`
   - `q2_op46_p011_gap_bands.png`
   - `q2_training_crops.png`
   - `q2_synthetic_examples.png`

Scratch code and data are in the session scratchpad, `sr_between_place/`.

---

## Section 3: new rows

| # | Question | How | Answers what |
|---|---|---|---|
| Q6 | Is the misses' cause placement, on the real page? On Op. 46 p011's real crops under crop E, move the missed accents nearer their notes, with a sideways control. | Root-cause recipe step 1. The same accent pixels are moved on the real crop: to Verovio's head-side place, just under the beam, and the same distance sideways as a control. One feature at a time: height, length, the crop's top rows. Scored by p(accent), teacher-forced, and by greedy and beam-4 readings. Run for dpo_control, the 2.6 pilot arm (ft_marks) and its matched control (ft_plain). | Whether "a placement problem" is true, or what else differs |
| Q7 | If it is placement, does a gap-placement pilot fix it? | The distances real pages print accents at in the gap, measured by eye. Verovio renders with the accent glyph moved into the gap at those distances (on top of 2.6's long accents). A 1,500-step fine-tune from dpo_control, against ft_plain. Synthetic reads by gap distance, the long-accent pages, greedy dev on both sets under crop E with paired page-bootstrap CIs, and accents added. | Whether 2.6 should also move accents into the gap |

---

## Section 4: answers

### Q6. Is it placement, on the real page?

**Answer.** For the 2.6 arm, yes. On the real crop, the same accent pixels moved next to their note are read; moved the same distance sideways, they are not. For dpo_control and ft_plain, placement is not enough on its own: at Verovio's place a 2.6-4.5-interline accent is still dropped. That is the width cause, which 2.6 already addresses.

Two findings change earlier numbers:
- **"Op. 46 p011 stayed at 11 → 11" was measured with the old crop.** The pilot was read before crop E was adopted on the afternoon of 2026-12-01. Under crop E the 2.6 arm misses 2 of p011's 12 accents, and ft_plain misses 12 (beam 4 and greedy alike). Read again with the old crop, both arms miss 11, as reported.
- **The 2.6 arm's reading of bars 2-3 is fragile.**
  - Teacher-forced on its reading with the accents taken out, only bar 2's first two accents get a real p (0.42, 0.63); the other six get 0.02-0.10.
  - The free reading writes all 8 because, once the first is written, the rest follow.
  - Papering the 20 rows of slur tops that crop E keeps and the old crop cut takes the free reading from 8 accents to 0, while p barely moves (0.17 → 0.19).

**Data.** System 0 of p011 (bars 1-3), crop E, 2.06 height; all three checkpoints' readings took that height. There are 10 gold accents, each on the first D6 of a stem-down beamed triplet, printed under the beams:
- bar 1: 2 accents, 4.2-4.5 interlines long, centred 2.1-2.5 interlines below the staff;
- bars 2-3: 8 accents, 2.6-3.7 interlines long, on the staff's bottom line.

Each accent is cut out as the ink in its window that is neither staff line nor beam; where a staff line crosses it, the line is bridged. It is removed (ink and a 2-pixel rim set to paper, the line refilled from the clean column beside it), and the same pixels are redrawn at the target. p is the mean teacher-forced p(accent) at the gold notes, on each checkpoint's own reading with every accent token taken out. Greedy and beam 4 agree except where marked.

| Edit (all 10 accents unless named) | 2.6 arm p, bar 1 / bars 2-3 | 2.6 arm greedy, of 2 / of 8 | ft_plain p | dpo_control p |
|---|---|---|---|---|
| As printed | 0.00 / 0.17 | 0 / 8 | 0.00 / 0.03 | 0.00 / 0.01 |
| Accents removed (negative control) | 0.00 / 0.00 | 0 / 0 | 0.00 / 0.00 | 0.00 / 0.00 |
| **Head side**, Verovio's distance (0.87 il, centre to head centre; raised clear of the next heads) | **0.65 / 0.61** | **2 / 8** | 0.00 / 0.13 | 0.00 / 0.03 |
| Control: the same distance sideways | 0.01 / 0.01 | 0 / 0 | 0.00 / 0.00 | 0.00 / 0.00 |
| **Just under the beam** (0.5 il below it, centred on the head) | **0.34 / 0.71** | **2 / 8** | 0.00 / 0.43 | 0.00 / 0.25 |
| Control: the same distance sideways | 0.00 / 0.00 | 0 / 0 | 0.00 / 0.00 | 0.00 / 0.00 |
| Bar 1 only, under the beam | 0.33 / 0.12 | 2 / 8 | 0.00 / 0.02 | 0.00 / 0.01 |
| Bar 1 raised to bars 2-3's height, x kept | 0.00 / 0.15 | 0 / 0 (beam 4: 0 / 8) | 0.00 / 0.03 | 0.00 / 0.01 |
| Bar 1 raised to bars 2-3's height, centred on the head | 0.01 | 0 / 7 | 0.00 | — |
| Bar 1 squeezed to 3.1 il (bars 2-3's mean) in place | 0.00 | 0 / 8 | 0.00 | — |
| Bars 2-3 lowered to bar 1's height | 0.00 / 0.00 | 0 / 0 | 0.00 / 0.00 | 0.00 / 0.00 |
| Crop E with the 20 rows above the old crop's top papered | 0.00 / 0.19 | 0 / 0 | 0.00 / 0.02 | 0.00 / 0.00 |
| The old crop (emptiest rows) | 0.00 / 0.19 | 0 / 0 | 0.00 / 0.02 | 0.00 / 0.01 |

dpo_control and ft_plain write accents in bars 2-3 in only two rows: 7 of 8 when the accents are moved under the beam (both checkpoints), and 7 of 8 at the head side (ft_plain, beam 4 only). The Q7 gap arm was run through the same edits afterwards: as printed, bar 1 gets 0.005 and bars 2-3 0.22; under the beam 0.34 / 0.71; at the head side 0.17 / 0.41.

Page level, Op. 46 p011, accents missed of 12, beam 4:

| Crop | dpo_control | ft_plain | 2.6 arm |
|---|---|---|---|
| Old (emptiest rows) | — | 11 | 11 |
| E | 12 | 12 | 2 |

**Examples.** `q1_op46_p011_moves.png`: the crop as printed and after each move. Each row is labelled with the 2.6 arm's and ft_plain's p and the 2.6 arm's greedy count.

**What it means.**
- For a reader that has seen long accents, what stops it on p011 is where the accent sits: how far it is from its note's end (stem tip and beam, or head), not from the staff.
- Bar 1's accents, 2 interlines into the gap, read p 0.003. The same pixels at the head side read 0.65, and under the beam 0.34. Moved the same distance sideways, they stay at 0.00-0.01.
- Lowering bars 2-3's accents 1.5-2 interlines into the gap takes them from 8 read to 0.
- Length is not bar 1's obstacle (squeezed in place: 0.00). Nor is height alone (raised to bars 2-3's height: 0.00-0.01).
- The sideways controls have a flaw: a 4-9-interline move also puts an accent under the next group. The vertical one-at-a-time rows do not have that flaw, and they agree.
- The "11 → 2" on p011 is mostly crop E's doing, and it rests on two accents at p 0.4-0.6 starting a run.

**Confidence.**
- High that placement is the 2.6 arm's remaining cause on this system: moves, controls and free readings agree.
- Medium that it holds generally: one page and one figure.
- No occlusion map was run, because the first step of the recipe answered the question.

### Q7. A gap-placement pilot

**Answer.** It does not fix it, and it misses the adoption bar.
- **Synthetic.** The gap arm reads 4.2-interline accents in the gap 0-2% of the time. The 2.6 arm reads 0-8%, and the control 0%.
- **Real page.** On Op. 46 p011 bar 1 the gap arm's p stays at 0.005.
- **Long-accent pages.** It misses 9 accents, against 8 for the 2.6 arm and 24 for the control.
- **Dev, against ft_plain.** Pooled −0.005 [−0.154, +0.142]; Polish is worse in its point estimate.
- **Accents added** rise further than with 2.6: Op. 30 p003 has 13 extra, against 12 for 2.6 and 2 for the control.

Not recommended.

**Data.**

*Distances on the real pages.* Measured by eye on crop E crops with an interline guide (`q2_op46_p011_gap_bands.png`), on Op. 46 p010 and p011, Op. 19b p013, 138300 p009 and Polish 022. An automatic ">" finder was tried first and dropped: it found beams and clef parts and missed accents crossing a staff line. The distance is from the accent's centre to its own staff's gap-side line:
- 24 accents of upper-staff notes, below the upper staff: 0-3.2 interlines, median 1.0, with 8 on the line (Op. 46 p011 bars 2-3) and 7 at 1.9-2.8;
- 13 accents of lower-staff notes, above the lower staff: 3.0-5.3, median 3.2.

Training renders put gap-side accents at a median of 1.37 interlines from the staff. See `q2_gap_distance_histogram.png`.

*Renders.*
- The 2.6 pilot's systems and long accents (print_marks) were kept.
- On 70% of systems with accents, every accent glyph is then moved in the SVG to its own staff's gap side. The distance is drawn from the measured lists, ±0.3 interlines, and held at least 1 interline clear of the other staff; x is kept.
- This gave 1,502 accents moved in the plain set. 58 were held nearer their staff because the gap was too narrow, all logged; 0 were unread.
- The labels are unchanged. The systems are the same as ft_plain's and ft_marks' (same sample list).
- 4 crops were checked by eye (`q2_training_crops.png`). The accents sit in the gap, sometimes over a note low in the staff, as some prints do.

*Fine-tune.* ft_marks' recipe (1,500 steps from dpo_control, 1e-5, batch 2 arm + 2 hidden-group + 4 ordinary crops, seed 0), with the arm crops swapped. The control is ft_plain.

*Synthetic*: quarters in the upper staff, about 60% accented, 176 accents per cell, clean and degraded, greedy, crop E.

| Accent width | Arm | Verovio's place | 0.5 il | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|---|---|
| 1.4 il | control (ft_plain) | 100% | 60% | 100% | 100% | 100% | 100% | 48% |
| 1.4 il | 2.6 arm | 100% | 99% | 100% | 100% | 100% | 100% | 39% |
| 1.4 il | gap arm | 100% | 99% | 100% | 100% | 100% | 100% | 5% |
| 4.2 il | control | 0% | 0% | 0% | 0% | 0% | 0% | 0% |
| 4.2 il | 2.6 arm | 99% | 0% | 0% | 8% | 0% | 0% | 0% |
| 4.2 il | gap arm | 90% | 0% | 0% | 2% | 0% | 0% | 0% |

The places are in interlines below the upper staff. At 4 and 5 interlines below the upper staff the gap arm writes the most accents on other notes (mostly the lower staff's): 120 and 190 of the 1.4-il cells' "extra" accents, against 8/146 for the control and 13/170 for 2.6. The gap arm moves the 1.4-il accent at 5 interlines to the lower staff (5% read on its own note).

*Long-accent pages* (Op. 46 p010 and p011, Op. 19b p013, 138300 p009, Polish 022), greedy, crop E; accents missed / added:

| Page | control | 2.6 arm | gap arm |
|---|---|---|---|
| Op. 46 p011 | 12 / 0 | 2 / 0 | 2 / 0 |
| Op. 46 p010 | 3 / 1 | 2 / 1 | 2 / 1 |
| Op. 19b p013 | 6 / 0 | 4 / 0 | 4 / 0 |
| 138300 p009 | 1 / 0 | 0 / 0 | 0 / 0 |
| Polish 022 | 2 / 0 | 0 / 0 | 1 / 1 |
| **Total** | **24 / 1** | **8 / 1** | **9 / 2** |

*Dev*, greedy, crop E. Headline OMR-NED: Voicing, whole page, each set's print fixes. Polish print gold is as rebuilt on 2026-12-01 at 15:28, with the 022 bar 18 accents; Polish has 49 two-staff pages, Spec 5 has 90. The CIs are paired page-bootstrap 95% CIs, 5,000 resamples.

| Comparison | Polish | Spec 5 | Pooled |
|---|---|---|---|
| **Gap arm − ft_plain** (the pilot) | +0.084 [−0.142, +0.323] | −0.095 [−0.284, +0.067] | **−0.005 [−0.154, +0.142]** |
| 2.6 arm − ft_plain (2.6 re-measured under crop E) | +0.056 [−0.169, +0.293] | +0.127 [−0.039, +0.302] | +0.091 [−0.047, +0.235] |
| Gap arm − 2.6 arm | +0.029 [−0.185, +0.250] | −0.222 [−0.371, −0.086] | −0.096 [−0.224, +0.033] |

Accent and staccato units:

| | Control | 2.6 arm | Gap arm |
|---|---|---|---|
| Accents missed, Polish / Spec 5 | 33 / 60 | 15 / 22 | 17 / 21 |
| **Accents added**, Polish / Spec 5 | 11 / 19 | 23 / 49 | **31 / 65** |
| Staccatos missed, Polish / Spec 5 | 40 / 121 | 36 / 117 | 39 / 143 |
| Staccatos added, Polish / Spec 5 | 31 / 70 | 48 / 82 | 33 / 139 |

Most accents added against the control:
- gap arm: Op. 30 p003 +11, Op. 38 p020 +8, Op. 38 p021 +6, Heller Op. 45 p045 +5;
- 2.6 arm: Op. 30 p003 +10, Heller Op. 45 p045 +5, Op. 38 p021 +5.

**Examples.**
- `q2_synthetic_examples.png`: a 4.2-il accent at Verovio's place (read) and 2 interlines below the staff (missed by every arm), and a 1.4-il accent there (read).
- `q2_training_crops.png`: the same training systems in the 2.6 arm and the gap arm.
- `q1_op46_p011_moves.png`: the real case the gap arm still misses.

**What it means.**
- Gap renders at this dose do not teach long accents in the gap. Of the arm's 4,834 crops, 599 have accents and 286 (6%) have long accents moved into the gap; at 2 arm crops a step, each was seen about once. Real accents of that kind (Op. 46 bar 1, 138300, Op. 19b) stay unread.
- What the renders do teach is to write an accent wherever there is one in the gap, and on the nearer staff. That is the doubling and lower-staff attachment the 2.6 pilot already showed, made larger: dev accents added 30 → 96, against 30 → 72 for 2.6.
- Its dev result is a draw with the control. The Spec 5 gain over the 2.6 arm (−0.222, CI below 0) is not about accents: the two arms miss the same number of accents. That gain sits with the 2.6 arm's own Spec 5 point estimate of +0.127 against the control, so it reads as fine-tune variance between arms, not a gap effect.
- **Under crop E, 2.6's own pilot no longer leans better.** Pooled +0.091 [−0.047, +0.235], with both sets' point estimates worse and neither CI excluding 0. Under the old crop it was −0.023. It still cuts accents missed by more than half (93 → 37) and more than doubles accents added (30 → 72).

**Confidence.**
- High that this gap pilot does not fix the long-in-the-gap misses: synthetic, the real crop and the pages agree.
- Medium on its dev effect: one seed, and the CI spans ±0.15.
- The distance lists were measured by eye on 5 pages (37 accents), to about ±0.3 interlines.

---

## Section 5: recommendation (replace the paragraph)

- **2.6 stays as approved:** long accents at Verovio's place, as `train/seq/long_accents.py` builds them, without the gap move. Q7 says not to add the gap move: no gain on dev or on the long-accent pages, and more accents added.
- The earlier wording "also moved into the gap" is withdrawn.
- **Two things for the user before the full run:**
  1. **Under crop E, the 2.6 pilot measures pooled +0.091 [−0.047, +0.235] against its control.** Neither set is significantly worse, but both point estimates now lean worse. The approval was given on the old-crop figure of −0.023. Accents added roughly double (Spec 5 19 → 49; Op. 30 p003 2 → 12). Expected effect of 2.6 in the full run: about −56 accents missed and +42 added on dev, net NED about 0 (within noise).
  2. **The remaining miss is long accents 2 or more interlines into the gap** (Op. 46 p011 bar 1, 138300, part of Op. 19b). Its cause is now known (Q6: distance from the note's end), but neither 2.6 nor gap renders at this dose teach it.

     Options:
     - live with it;
     - a dedicated pilot whose arm crops are mostly long accents in the gap, which is a bigger dose than the 6% here, with the doubling watched;
     - ask a gold question: whether such accents can be told from short hairpins at all.

     The reviewer's lean: live with it. The 2.6 arm still misses 37 accents on the two dev sets; how many of them are long accents in the gap was not counted.
- 3.2 and 3.3: live with them, as before.
- **Retraction:** the earlier "Op. 46 p011 11 → 11" for 2.6 was the old crop. Under crop E it is 12 → 2, though fragile (Q6).
