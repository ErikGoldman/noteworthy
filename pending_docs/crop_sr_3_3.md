# Solution Review: the neighbour's notes, slurs and text given to the system

> Both phases done overnight 2026-12-02 without the user's review of the options and questions (the user authorised this); nothing adopted.

Problem Review: "Problem Review: the learned crop E still crops 27% of edges wrong" (https://claude.ai/artifact/8ZF24z9u9GsobAAYh216Kb, local copy `docs/LEARNED_CROP_PROBLEM_REVIEW.md`)
Scope: cause 3.3 "Neighbour's notes, slurs and text given to the system" only. Its mirror image, 3.5 "Own fingering and dots given to the neighbour", has its own review (`pending_docs/crop_sr_3_5.md`). The two share their solutions and one pilot. 3.1 and 3.2 (the row search) belong to another review (`pending_docs/crop_sr_3_1.md`, `crop_sr_3_2.md`); this one covers only where they meet (Q6). 3.4 and 3.6 are out of scope, but the pilot reports what it does to them.

Work files: `runs/analysis_2026-12-02/crop_ownership/` (scripts, caches, rows files and logs, named in section 4). Code: `train/gap_squeeze.py` (new, tested by `train/test_gap_squeeze.py`) and two new flags on `train/train_crop.py` (`--squeeze`, `--init`; the defaults train exactly as before). Figures: `crop_sr_ownership_png/`.

## 1. The problem

**Problem:** the network gives a mark in the gap to whichever system is nearer, and hardly uses what the mark is. The upper system's ledger-line chords hanging 3.5 interlines down are given to the lower system. A tempo heading halfway between two systems goes to the upper one. The crop row then moves out past the mark and takes it in whole. This happens on 57 of E's 408 wrong edges (Polish 10, Spec 5 47), with 461 il² of foreign ink, the most of any cause. By content:

- the upper system's low notes and beams: 27
- slurs: 13
- fingering: 8
- tempo headings: 4
- 8va lines: 3
- other text: 2

The Problem Review traced it to training data. Verovio keeps every mark close to its own staff and about 4 interlines or more from the next system, while the dev cases sit 0.7 to 3.9 interlines from the neighbour.

**Metric:** wrong edges, the share of census edges that are not clean (`eval/crop_edges.py`, 1,536 edges, 95% page-bootstrap CIs). Beside it:

- own ink kept (the requirement; it must not fall);
- takes foreign;
- foreign il² per edge.

OMR-NED is a guardrail only.

| E today | Polish dev | Spec 5 |
|---|---|---|
| Clean | 86.8% [82.5, 91.6] | 67.4% [61.8, 73.1] |
| Own kept | 98.5% | 97.0% |
| Takes foreign | 11.7% | 29.6% |

Target: 0 of the 57 edges wrong.

## 2. Possible solutions

Three cases are traced through every option:

- **Op. 30 p007, system 4's top edge** (48.9 il²). The upper system's detached ledger noteheads sit 3.6 interlines below their own staff and 3.5 above the lower one, at p 0.51 to 0.52 for the lower system. The row takes the whole run of chords.
- **Czerny p059, system 0's bottom edge** (11.1 il²). Only the i-dot of "Allegro vivace" (the lower system's heading) is given to the upper system (p 0.52), and the row then takes the whole word.
- **Op. 102 p002, system 6's top edge** (33.7 il²): the upper system's low notes and beams.

### 2.1 Gap squeeze
**What it is:** retrain E's network with an augmentation that moves marks toward the other system. For each training system, each of its two gaps to a neighbour is squeezed with probability 0.5. A random row of the gap is picked, and 50 to 100% of the blank rows on one side of it are deleted. Only rows with no ink are deleted, and every blank run keeps at least one row, so no mark is cut or merged. Every pixel keeps its owner from the render, so the labels stay exact. Marks on the far side of the cut end up as close to the other system's staff as the page allows: ledger notes hanging into the next system, fingering right under the neighbour's notes, tempo text close to the upper staff. The network then can no longer settle ownership by distance alone. Inference does not change.

**How it works in practice:**

```
training page (render + per-pixel owner) ──► pick system k
   for each gap to a neighbour, with chance 0.5:
       random row r in the gap; delete 50-100% of the blank rows on one side of r (each run keeps one)
       ──► page, owner, staff bands shifted together; labels unchanged
   ──► window around k ──► scan-like degradation ──► train (BCE on ink pixels, as today)
```

![gap squeeze on a training page](crop_sr_ownership_png/gap_squeeze_training_page_001545.png)
*Training page 001545, system 1 (blue) as Verovio placed it (left) and squeezed (right). Its own "4 4" fingering, "marcato 1+2" and "T poco rit." now sit just under the upper system's bass notes (red). They are still labelled blue. The lower gap is squeezed too, and system 2's "91" heading comes up under blue's bass staff.*

On Op. 30 p007 the network has now seen ledger chords hanging into the next system's space, still labelled with their own system. The expected result is that the lower system's p for them drops well below 0.5, and E's search stops above them. On Czerny p059 it has seen tempo text close to the upper staff, labelled with the system below. Where it may still fail: marks that really are ambiguous by shape alone, such as a slur end, an 8va dash or a lone dot halfway between two systems. For those, only the column (which notes the mark lines up with) tells the owner.

**Solves:** 3.3 partly to fully (and 3.5, 3.6 by the same mechanism; see their reviews). How much is the pilot's question (Q3).

**Evidence it's right:** a fine-tune with the squeeze cleans 3.3 edges that a fine-tune without it (same steps, same pages) does not, with own ink kept at E's level or better. It also passes the Problem Review's render reproductions on pages it never trained on.

**Evidence it's wrong:** it cleans no more than the control, or it buys cleaner 3.3 edges by giving away own marks (own kept falls).

### 2.2 Class moves
**What it is:** the Problem Review's render reproduction (`pr/recipe/repro.py`) turned into training data. On training pages that hold a given class (fingering, Ped., tempo text, low ledger notes), that class's ink is moved to the dev distances. The class's pixels come from a second render with the class hidden. The move deletes rows toward the neighbour and inserts paper toward the owner, so a mark can also sit far from its own staff.

**How it works in practice:** as 2.1, but per class, and with paper inserted between a mark and its own staff, which 2.1 never does. On Czerny p059, "Allegro vivace" style headings would be placed halfway between two systems in training, labelled with the lower system.

**Solves:** 3.3 for the classes chosen. It needs one more render per class per page, and a list of classes.

**Evidence it's right:** 2.1 leaves some class failing (Q4) that a targeted move would reach.

**Evidence it's wrong:** 2.1 already fixes every class.

### 2.3 Joint owner
**What it is:** inference only, no retraining. Each system's network pass already scores the gap's marks. Today each system decides alone, with p ≥ 0.5. The joint owner also asks the neighbour's pass about the same mark. The mark is the system's only when p ≥ 0.5 and p ≥ the neighbour's p ("joint"), or simply when p > the neighbour's p ("joint_max"). At a page edge nothing changes.

**How it works in practice:** on Op. 30 p007 the lower system's p is 0.52. If the upper system's pass says, say, 0.9 for the same chords, the chords are no longer the lower system's and the row stays above them. If the upper system's pass also gives them away (p < 0.5), nothing changes.

**Solves:** 3.3 only where the two passes disagree and the owner's pass is the more confident.

**Evidence it's right:** on the 57 edges, the owner's pass scores the misowned marks higher than the other system's pass.

**Evidence it's wrong:** both passes agree on the wrong owner. The distance rule is symmetric, so this is the risk.

### 2.4 Paper at the old row
**What it is:** inference only. Before each system's pass, insert 1 or 3 interlines of blank paper at the old emptiest-row crop's row in each gap to a neighbour, and map the probabilities back. The Problem Review's edits showed that inserting paper flips ownership (Op. 30 p007: one interline above the lower staff takes 0.52 to 0.01). This option makes such an edit automatic, at the row the old crop would have cut.

**How it works in practice:** on Op. 30 p007, if the old row lies between the hanging chords and the lower staff, the chords are pushed away from the lower system and given back. If the old row lies above the chords, they are pushed toward the lower system, which is worse. The old row cuts own ink on 15 to 20% of edges, so paper inserted there will sometimes push own marks to the wrong side.

**Solves:** 3.3 where the old row separates the two systems' ink correctly.

**Evidence it's right:** it cleans 3.3 edges with own kept unchanged.

**Evidence it's wrong:** own kept falls.

### 2.5 Live with it
**What it is:** leave the network as it is. The 3.3 edges take foreign ink but cut no own ink, and the reader reads most of them. The row-search review's give-back cannot help here, because it never moves past a mark with p ≥ τ.

**Solves:** nothing.

**Evidence it's right:** every option either does not clean 3.3 or costs own ink or OMR-NED.

**Evidence it's wrong:** some option cleans 3.3 edges for free.

## 3. Key questions

| # | Question | How to answer | Decides between |
|---|---|---|---|
| Q1 | Do the two systems' network passes disagree on the misowned marks? Would a joint owner clean the edges? | Each misowned census mark's p under both systems (one cache of both passes); rows for "joint" and "joint_max", scored paired against E | 2.3 |
| Q2 | Does paper at the old row clean 3.3 edges without cutting own ink? | Network passes with 1 and 3 interlines of paper inserted; rows scored paired against E | 2.4 |
| Q3 | Pilot: does a gap-squeeze fine-tune clean 3.3 edges beyond a control fine-tune (same pages, steps and schedule, no squeeze), with own ink kept? | E fine-tuned 6,000 steps both ways on the 11,984 training pages; census rows; `crop_edges.py --paired`, per-cause tally | 2.1, 2.5 |
| Q4 | Which kinds of mark does the squeeze fix, and does it pass the Problem Review's render reproductions on pages it never trained on? | Per-kind tally of Q3; `repro.py` rerun on the held-out validation pages for E, control and squeeze | 2.1 vs 2.2 |
| Q5 | What does the squeeze do to the other causes (3.1, 3.2, 3.4, 3.6) and to the synthetic validation? | Per-cause tally; edges E has clean that the squeeze gets wrong; training logs | 2.1 (side effects) |
| Q6 | Interaction with the row search: with the squeezed network, how far can give-back's τ rise with no own ink lost, and what does it clean? | The 3.1/3.2 review's give-back (`crop_row_search/touch.py`) on the squeezed network's cache, τ from 0.005 to 0.5 | order of work with 3.1/3.2 |
| Q7 | Are any of the 57 edges possible gold issues? | The Problem Review's list of 8 | the expected change |
| Q8 | Does the reader read the squeezed model's crops as well as E's? | Re-read the changed systems under both croppings, paired OMR-NED | 2.1 (guardrail) |

## 4. Answers

How the answers were measured:

- `cache_own.py` runs a network once over the 139 census pages. For every E gap mark it keeps the system's p and the neighbour's p, and for every census mark it keeps p for both of its systems. It writes the same cache format as `crop_row_search/cache_probs.py`, so the 3.1/3.2 review's search variants run on it unchanged.
- `variants_own.py` replays E's search (and the joint owner, and give-back) on the CPU. Replayed on E's own cache, it reproduces `rows_learned.json` exactly on all 768 census systems.
- `tally.py` gives the Problem Review's cause and content kind to each of E's 408 wrong edges (the same split as the review: 57 / 38 / 53 / 29 and so on). It counts what each variant cleans per cause, and which edges E has clean or own-kept that the variant spoils.
- Scores: `crop_edges.py --paired`, 1,000 page draws, in `scored/metrics_*.txt`.

### Q1. Do the two systems' passes disagree on the misowned marks?
**Answer:** mostly not. On 3.3 edges the owner's own pass gives most of its own marks away as well. The joint owner fixes ownership on 17 of the 57 edges, but cleans only 7, because the row then lands past the same ink for another reason (3.2's least-ink placement).

**Data:** `ownership.py` and `both_views.py` on `cache_E.pkl`.

The offending marks are the neighbour's marks the system owns (p ≥ 0.5) past the tight row: 225 of them on the 57 edges. Their owner's pass scores:

| | marks |
|---|---|
| p ≥ 0.5 for the owner | 69 |
| p for the owner higher than the system's | 46 |
| owner's p < 0.5 (both passes call it the system's, or nobody's) | 156 |

Rows (`scored/metrics_inference.txt`; `tally_inference.txt`):

| variant | 3.3 ownership fixed | 3.3 cleaned | other causes cleaned | newly own-cut edges | Polish clean Δ | Spec 5 clean Δ | Spec 5 own kept Δ |
|---|---|---|---|---|---|---|---|
| joint | 17 of 57 | 7 | 3.6: 2 | 1 (V) | +0.4 [0.0, +1.1] | +0.7 [+0.2, +1.2] | −0.1 [−0.3, 0.0] |
| joint_max | – | 7 | 3.5: 1, 3.6: 2 | 1 (V); 4 newly wrong | +0.4 [0.0, +1.1] | +0.4 [−0.2, +1.0] | +0.1 [−0.2, +0.5] |

**Examples:**

- **Op. 30 p007 system 4 top:** the two hanging noteheads are 0.51 / 0.52 for the lower system and 0.93 / 0.98 for the upper. So the joint owner gives them back. But the row then has to take in a 7-pixel own dot at row 2171 (p 0.84) under the old row. E's least-ink search for that dot lands at the same row 2107, so the edge stays at 48.9 il². Ownership is fixed, but the edge is not clean: what is left is a 3.2 edge.
- **Czerny p059 system 0 bottom:** the i-dot is 0.52 for the upper system and only 0.17 for the lower, its owner. The lower system's pass gives "Allegro vivace" away too (letters 0.12 to 0.47). Joint changes nothing.
- **Op. 102 p002 system 6 top:** the upper system's notes are 0.55 to 0.83 for the lower system and 0.08 to 0.17 for the upper. Both passes agree on the wrong owner.

**What it means:** the distance rule is symmetric, so the owner's pass usually gives the mark away too. 2.3 is weak: 7 edges cleaned. It stays a cheap option to stack on a retrained network, not a fix.

**Confidence:** high. These are direct readings, and the replay reproduces E exactly.

### Q2. Does paper at the old row clean 3.3 edges without cutting own ink?
**Answer:** no. It fixes ownership on 29 (1 interline) to 42 (3 interlines) of the 57 edges. But it cuts own ink on 19 to 65 edges that E keeps, because it pushes own marks that lie past the old row away from their staff.

**Data:** `cache_own.py --paper 1` and `--paper 3` (CPU), `scored/metrics_inference.txt`, `tally_inference.txt`, `ownership_inference.txt`.

| variant | 3.3 ownership fixed | 3.3 cleaned | other cleaned | newly own-cut edges (P / V) | Polish own kept Δ | Spec 5 own kept Δ | Polish clean Δ | Spec 5 clean Δ |
|---|---|---|---|---|---|---|---|---|
| paper 1 il | 29 | 16 | 10 (3.6: 7) | 1 / 18 | −0.2 [−0.6, 0.0] | −1.5 [−2.4, −0.7] | +1.7 [+0.6, +3.0] | +1.1 [+0.4, +1.9] |
| paper 3 il | 42 | 24 | 14 (3.6: 9) | 11 / 54 | −2.3 [−3.8, −1.0] | −4.7 [−6.3, −3.2] | +0.8 [−0.4, +2.3] | +1.1 [+0.2, +2.2] |

**Examples:** Czerny p059 system 0 bottom is cleaned by 1 interline of paper; so are Op. 85 p003 system 1 bottom and Polish 088 systems 3 and 4 top (slurs). The own cuts are the old crop's own failures coming back: wherever the old row cut an own mark, the paper now separates that mark from its staff.

**What it means:** 2.4 is ruled out by the requirement, since own kept falls with CIs excluding 0 on Spec 5 at both sizes. It does confirm the Problem Review's mechanism at scale: moving ink by 1 to 3 interlines flips ownership on half to three quarters of the 3.3 edges.

**Confidence:** high.

### Q3. Pilot: does the gap squeeze clean 3.3 edges beyond a control fine-tune, with own ink kept?
**Answer:** yes, partly. The squeeze fixes ownership on 35 of the 57 edges, against 18 for the control fine-tune. It cleans 16, against 9 for the control. Own kept does not fall against the control. Alone it moves the metric only a little, because a fixed owner often leaves a 3.2-style row behind (Q6 covers the combination with give-back).

**Method:** E (`runs/crop_model/best.pt`) fine-tuned 6,000 steps on the same 11,984 training pages as the adopted model. The pages were rendered here with `train/render_crop_masks.py`, bit-for-bit the recipe of `scripts/train_crop.sh`, into the scratchpad. Each arm used batch 16, lr 5e-4 with a one-cycle schedule, 16 loader workers, under the GPU lock, about 17 minutes. The arms differ only in augmentation:

- **control:** none beyond the adopted model's;
- **squeeze:** `--squeeze 0.5`;
- **squeeze + stretch:** `--squeeze 0.5 --stretch 6` (up to 6 interlines of paper inserted in the gap's other part);
- **squeeze + class moves:** `--squeeze 0.5`, plus fingering moved to 0.3 to 4 interlines from the other staff with up to 8 interlines of paper behind it, fingering pages drawn 8 times as often. This arm was added for 3.5; see that review.

Every arm is scored at its last checkpoint (step 6,000), so all arms have the same amount of training. `best.pt` picks by synthetic validation, which is noise at this level: it picked step 1,000 for the control. Network passes are on the CPU, like E's.

| arm | 3.3 ownership fixed | 3.3 cleaned | all 408: cleaned | E-clean edges spoiled | edges E keeps own ink on, now cut | cut edges in all (E: 39) |
|---|---|---|---|---|---|---|
| control | 18 | 9 | 16 | 13 | 9 | 45 |
| squeeze | **35** | **16** | 23 | 8 | 9 | 43 |
| squeeze + stretch | 31 | 14 | 23 | 9 | 10 | 43 |
| squeeze + class moves | 35 | 17 | 28 | 15 | 11 | 39 |

Paired against the control (`scored/metrics_pilot_vs_control.txt`, `metrics_stretch_vs_control.txt`, `metrics_class_vs_control.txt`):

| arm − control | Polish clean | Spec 5 clean | Polish own kept | Spec 5 own kept | Spec 5 foreign il²/edge |
|---|---|---|---|---|---|
| squeeze | +0.6 [−0.4, +1.9] | +0.9 [+0.1, +1.7] | −0.2 [−0.6, 0.0] | +0.3 [−0.3, +0.9] | −0.10 [−0.28, +0.04] |
| squeeze + stretch | +0.6 [−0.4, +1.9] | +0.8 [+0.1, +1.6] | −0.2 [−0.6, 0.0] | +0.3 [−0.3, +0.9] | −0.11 [−0.30, +0.04] |
| squeeze + class moves | +0.4 [−0.8, +1.9] | +0.8 [−0.2, +1.8] | −0.4 [−1.1, 0.0] | +0.8 [+0.2, +1.4] | −0.02 [−0.24, +0.19] |

Paired against E (`metrics_pilot_vs_E.txt`, `metrics_class_vs_E.txt`):

| arm − E | Polish clean | Spec 5 clean | Polish own kept | Spec 5 own kept | Spec 5 foreign il²/edge |
|---|---|---|---|---|---|
| control | +0.2 [−0.6, +1.1] | +0.2 [−0.8, +1.1] | −0.2 [−0.6, 0.0] | −0.5 [−1.1, +0.1] | −0.13 [−0.30, +0.09] |
| squeeze | +0.8 [−0.4, +2.3] | +1.0 [+0.3, +1.8] | −0.4 [−1.1, 0.0] | −0.2 [−0.9, +0.4] | −0.23 [−0.37, −0.09] |
| squeeze + class moves | +0.6 [−0.6, +2.1] | +0.9 [0.0, +1.9] | −0.6 [−1.4, 0.0] | +0.3 [−0.4, +1.0] | −0.14 [−0.36, +0.07] |

**The control matters.** A 6,000-step fine-tune of E at this learning rate moves things by itself. It spoils 13 edges E has clean, and it cuts own ink on 9 edges E keeps: slurs 4 to 7 interlines out (Polish 108 system 2 top, Op. 38 p006 system 4 top) and the 3176 book's notes 4 interlines out. Every arm shares those cuts. So the own-kept dips against E are the fine-tune, not the squeeze; against the control, no arm loses own ink with a CI excluding 0. A full retrain with the adopted recipe (20,000 steps from scratch) has no such drift, but it is also a different model, and it needs its own measurement before adoption.

**Examples:**

- **Op. 30 p007 system 4 top**, the largest 3.3 edge. Under the squeeze the two hanging noteheads go from 0.51 / 0.52 to 0.00 for the lower system. The row still lands at 2107, for the 3.2 reason of Q1. With give-back on top, the edge is clean (figure).
- **Polish 087 system 3 top and 088 systems 3 and 4 top**, Czerny p071 system 1 bottom (tempo), Op. 30 p006 system 5 bottom and Op. 85 p003 system 1 bottom (slurs): cleaned by the squeeze and not by the control.

![Op. 30 p007 s4 top](crop_sr_ownership_png/op30_p007_s4_top_pilot.png)
*Op. 30 p007, system 4's top edge (cropped to the right half). Orange boxes: marks the network gives the lower system, with their p. E (top): the upper system's two hanging noteheads at 0.52 and 0.51, and the row (blue) 3 interlines above the tight row (green). Squeeze (middle): both are 0.00, but E's search still puts the row at 2107, to take in a small own dot under the tight row. Squeeze plus give-back (bottom): the row moves back to the tight row and the edge is clean.*

**What it means:** 2.1 works on 3.3's mechanism: ownership fixed on 35 of 57 edges against 18. Its effect on the metric alone is small (+0.9 Spec 5 clean against the control) and needs give-back to turn into clean edges (Q6). The stretch adds nothing for 3.3.

**Confidence:** medium. It is one fine-tune per arm, so seed noise is not measured. The control shows that fine-tune noise is about ±10 edges either way, and the 17-edge ownership gap is bigger than that.

### Q4. Which kinds does the squeeze fix, and does it pass the render reproductions on held-out pages?
**Answer:** on the census it fixes notes, slurs, tempo text and some fingering. On the held-out render reproductions it passes the tempo case, which E fails 1 time in 7 or 8, but not the Ped. case. No arm passes fingering placed 7.9 interlines from its own staff.

**Data, census** (`tally_pilot6k.txt`, `ownership_pilot6k.txt`): 3.3 ownership fixed by content, squeeze against control:

| content | edges | control fixed | squeeze fixed |
|---|---|---|---|
| notes and beams | 27 | 13 | 18 |
| slurs | 13 | 2 | 9 |
| fingering | 8 | 1 | 4 |
| tempo headings | 4 | 2 | 4 |
| 8va lines | 3 | 0 | 0 |
| other text | 2 | 0 | 0 |

**Data, renders** (`repro_heldout.py`). This is the Problem Review's `repro.py` run on the crop training's 300 validation pages, which no arm trained on. One pre-filter was dropped: it counted one staff tag per measure on these SVGs, so it passed almost no page. Failures (`repro_table.txt`):

| placement | E | control | squeeze | squeeze + stretch | squeeze + class moves |
|---|---|---|---|---|---|
| fingering, as placed (control) | 0/7 | 0/7 | 0/7 | 0/7 | 0/7 |
| fingering 0.7 il from neighbour, own distance as placed | 0/7 | 0/7 | 1/7 | 1/7 | 1/7 |
| fingering 0.7 from neighbour, 7.9 from own | 7/7 | 7/7 | 7/7 | 7/7 | 7/7 |
| Ped. 3.29 from neighbour, 4.07 from own | 4/5 | 4/5 | 4/5 | 4/5 | 4/5 |
| tempo 5.6 from neighbour, 5.2 from own | 1/7 | 0/7 | 0/7 | 0/7 | 0/7 |

(For fingering a failure is "owner's p < 0.5". For Ped. and tempo it is "neighbour's p ≥ 0.5", as in the Problem Review.)

**What it means:**

- 8va lines and "other text" are not reached by any arm. Those 5 edges would need class moves of their own (2.2) or the row search.
- The fingering reproduction at 7.9 interlines puts blank paper under the mark. The squeeze cannot produce that geometry, and even the class moves, which can, did not learn it in 6,000 steps (3.5 review, Q4). For 3.3 this matters little: 3.3's fingering is the neighbour's, and the squeeze fixes 4 of its 8 edges.
- The Ped. case is cause 3.6's, which another agent's review covers (`pending_docs/crop_sr_3_6.md`).
- 2.2 is needed for the classes the squeeze leaves: 8va, the remaining fingering and Ped. It is not needed for notes, slurs and tempo text.

**Confidence:** medium. There are few render cases per placement (5 to 8).

### Q5. What does the squeeze do to the other causes and to the synthetic validation?
**Answer:** no harm beyond the fine-tune's own drift, which the control shares. The synthetic validation is unchanged.

**Data:** edges cleaned per cause (`tally_pilot6k.txt`, `tally_stretch6k.txt`, `tally_class6k.txt`):

| cause | control | squeeze | squeeze + stretch | squeeze + class moves |
|---|---|---|---|---|
| 3.1 | 0 | 0 | 0 | 0 |
| 3.2 | 0 | 0 | 0 | 0 |
| 3.3 | 9 | 16 | 14 | 17 |
| 3.4 | 1 | 1 | 1 | 1 |
| 3.5 | 0 | 2 | 2 | 5 |
| 3.6 | 6 | 4 | 6 | 5 |

- E-clean edges spoiled: control 13, squeeze 8, squeeze + stretch 9, squeeze + class moves 15.
- Synthetic validation (unsqueezed, 600 systems) at step 6,000: ink accuracy 0.99969 / 0.99969 / 0.99967 / 0.99969, and edges within one interline 0.977 / 0.980 / 0.983 / 0.987, against E's 0.987 at its best step. That is noise at 600 systems.
- 3.1 and 3.2 are untouched, as expected: those are the search's.

**What it means:** no side effect rules 2.1 out. The squeeze does not trade 3.3 for 3.6 or 3.4. The 3.4/3.6 review's own augmentations (page furniture, Ped. pulls) are separate flags on the same trainer and can be combined.

**Confidence:** medium (one run per arm).

### Q6. Interaction with the row search
**Answer:** the two fixes need each other. The row-search review found that give-back's own-ink cost, as τ rises, comes from own marks the network gives away (its Q1 and Q7, from the 3.5/3.6 mechanism), not from small dots near the staff. This review adds three things:

1. Ownership alone cleans few 3.3 edges, because the row then lands past the same ink for 3.2's reason. Even a perfect owner (gold) under E's search cleans only 25 of the 57. With give-back on top it cleans all 57.
2. With today's give-back (τ = 0.005) on the squeezed network, 3.3 cleaning rises from 16 to 19 edges, and all-cause cleaning from 52 (E with give-back) to 103.
3. The squeeze does not yet let τ rise. The own-ink cost of a higher τ is about the same as the control's, because the squeeze barely fixes 3.5. The class-move arm flattens it somewhat.

**Data, oracle** (`oracle_own.py`, `tally_oracle.txt`, `scored/metrics_squeeze.txt`). Every E mark is owned by gold: p = 1 if it holds gold own ink, else 0.

| | 3.3 cleaned | 3.5 cleaned | all 408 cleaned | Polish clean | Spec 5 clean |
|---|---|---|---|---|---|
| gold owners, E's search | 25 of 57 | 9 of 38 (34 keep own ink) | 78 | 90.4 | 73.0 |
| gold owners, then give-back at τ = 0.5 | 57 of 57 | 34 of 38 | 402 | 99.0 | 99.7 |

The 4 edges left even then: Polish 069 and 110 system 0 top (page numbers that gold counts as own, both on the user's list), Polish 049 system 0 top (a tempo heading out of E's gap) and Czerny p023 system 4 bottom (an overlapping edge).

**Data, give-back on each network** (`tally_rowsearch_6k.txt`, `tally_E_rowsearch.txt`; the 3.1/3.2 review's `touch.py` choosers unchanged):

| network | τ | all edges cleaned | 3.3 cleaned | edges E keeps own ink on, now cut |
|---|---|---|---|---|
| E | 0.005 / 0.1 / 0.5 | 52 / 105 / 138 | 0 / 0 / 0 | 0 / 16 / 39 |
| control | 0.005 / 0.1 / 0.5 | 76 / 129 / 157 | 9 / 9 / 16 | 10 / 21 / 43 |
| squeeze | 0.005 / 0.1 / 0.5 | 103 / 156 / 186 | 19 / 25 / 30 | 11 / 19 / 41 |
| squeeze + class moves | 0.005 / 0.1 / 0.5 | 84 / 143 / 186 | 19 / 22 / 29 | 12 / 21 / 32 |

Paired against E (`metrics_pilot_vs_E.txt`, `metrics_class_vs_E.txt`):

| | Polish clean | Spec 5 clean | Polish own kept | Spec 5 own kept |
|---|---|---|---|---|
| E + give-back 0.005 (the 3.1/3.2 recommendation) | +0.4 [0.0, +1.0] | +4.7 [+2.5, +7.6] | 0.0 | 0.0 |
| squeeze + give-back 0.005 | +1.7 [0.0, +3.7] | +8.0 [+5.4, +11.0] | −0.6 [−1.3, 0.0] | −0.3 [−1.0, +0.4] |
| squeeze + class moves + give-back 0.005 | +1.0 [−0.4, +2.8] | +6.0 [+3.5, +8.6] | −0.8 [−1.7, −0.2] | +0.3 [−0.4, +1.0] |

**What it means:**

- The Problem Review's grouping says the row-search fixes need E to see small own marks near the staff first. That is not the binding constraint: the 3.1/3.2 review found small marks cost at most 2 edges. What binds is ownership. For 3.3 it runs both ways: the row search needs owners fixed to clean 3.3 ink, and the owner fix needs give-back to turn into clean rows.
- Order of work:
  1. give-back at τ = 0.005 (safe now, independent of the network);
  2. the ownership retrain;
  3. re-tune τ on the retrained network with the row-search review's two-fold check.
- The pilot's fine-tunes cut about 10 own edges at τ = 0.005 that E keeps, from drift (Q3). A full retrain must show that this goes away before τ can be re-tuned.

**Confidence:** high for the oracle (gold-based, exact). Medium for the arms (one run each).

### Q7. Are any of the 57 edges possible gold issues?
**Answer:** none. All 8 edges the Problem Review lists for the user's ruling are 3.5 edges (see that review), and none of the 9 unscored marks lies on a 3.3 edge. The 57 stand as measured.

**Confidence:** high (matched by page, system and side).

### Q8. Does the reader read the squeezed model's crops as well as E's?
**Not answered tonight.** None of the pilot networks is a candidate for adoption: they are 6,000-step fine-tunes with the drift Q3 shows. A reader re-read costs about 45 GPU minutes per 300 changed systems (the row-search review's run), and it belongs to the full retrain's adoption check. Assumption meanwhile: the reader is not hurt by crops that take less foreign ink and keep more own ink. The nearest evidence is the 3.1/3.2 review's Q8: give-back at τ = 0.005 left OMR-NED flat (pooled −0.021 [−0.060, +0.012]), and even its gold oracle, which tightens 321 systems, was flat (pooled +0.019 [−0.077, +0.113]).

## 5. Recommended solution

| Solution | Q1 both views | Q2 paper | Q3 pilot | Q4 kinds / renders | Q5 side effects | Q6 row search | Q7 gold | Q8 reader |
|---|---|---|---|---|---|---|---|---|
| 2.1 Gap squeeze | neutral | neutral | **supports:** ownership fixed 35 of 57 against 18; Spec 5 clean +0.9 [+0.1, +1.7] against control | supports for notes, slurs, tempo; leaves 8va and other text | supports: none beyond fine-tune drift | supports: with give-back 103 edges cleaned against 52 | neutral | not measured |
| 2.2 Class moves | neutral | neutral | neutral for 3.3 (17 cleaned, as the squeeze) | supports only for what the squeeze leaves (8va, other text: 5 edges) | neutral | neutral | neutral | not measured |
| 2.3 Joint owner | **weakens:** both passes usually agree; 7 cleaned | neutral | neutral | neutral | neutral | neutral | neutral | – |
| 2.4 Paper at the old row | neutral | **rules out:** Spec 5 own kept −1.5 to −4.7 | neutral | neutral | neutral | neutral | neutral | – |
| 2.5 Live with it | rules out (with Q3) | neutral | rules out: the squeeze fixes 17 more edges' ownership | neutral | neutral | weakens: give-back cannot reach these marks | neutral | – |

**Coverage:**

| Subproblem | Gap squeeze (retrain) | + give-back (3.1/3.2 review) |
|---|---|---|
| 3.3 notes and beams (27) | ownership fixed on 18 (control 13) | cleaned with give-back: 10 |
| 3.3 slurs (13) | 9 (control 2) | 5 |
| 3.3 fingering (8) | 4 (control 1) | 2 |
| 3.3 tempo headings (4) | 4 (control 2) | 2 |
| 3.3 8va lines (3), other text (2) | 0 | 0: not covered by either; needs a class move of its own or a row-search change (5 edges, judged too few to add a solution tonight) |
| 3.5, 3.6 | see their reviews | |

**Recommendation:** add the gap squeeze (`--squeeze 0.5`) to E's training as a full retrain with the adopted recipe (`scripts/train_crop.sh`, 20,000 steps from scratch), together with the 3.5 review's fingering class moves and the 3.4/3.6 review's augmentations, since they are separate flags on one trainer. Put the 3.1/3.2 review's give-back after it. Give-back can go in first and on its own. The retrain's adoption needs its own census run, own-kept check and reader re-read. None of tonight's fine-tunes should be adopted.

**Why:**

1. The cause is ownership by distance, and the owner's own pass agrees with the wrong owner on most marks (Q1). So no inference-only comparison fixes it, and inserting paper costs own ink (Q2). The network has to learn otherwise.
2. Training with squeezed gaps fixes ownership on 35 of the 57 edges against 18 for an identical fine-tune without it, with Spec 5 clean +0.9 [+0.1, +1.7] and no own-ink loss against that control (Q3).
3. It fixes notes, slurs, tempo text and half the fingering, and passes the tempo reproduction on held-out pages (Q4). It harms no other cause (Q5).
4. Its gains turn into clean edges mainly through give-back: 3.3's own ceiling with perfect owners is 25 of 57 under E's search and 57 of 57 with give-back (Q6). The two changes are complementary, not overlapping: give-back alone cleans 0 of the 57.
5. Judgement call: recommend a full retrain rather than the fine-tune, because the fine-tune drifts (Q3: 9 to 11 own-cut edges in every arm, the control included). Q3 cannot say whether a from-scratch run drifts less; the retrain's census run settles it.

**Why the others lost:**

- 2.2 Class moves: for 3.3 it cleans what the squeeze cleans (Q3). It is kept only for the classes the squeeze misses (Q4), and the 3.5 review recommends it for fingering.
- 2.3 Joint owner: both passes share the distance rule; 7 cleaned (Q1).
- 2.4 Paper at the old row: own kept falls (Q2).
- 2.5 Live with it: a measured fix exists (Q3), and give-back cannot reach marks the network owns (Q6).

**What would change the decision:**

- If the full retrain does not reproduce Q3's ownership gain (35 against 18), or its own kept falls with a CI excluding 0, the squeeze stays out, and the next step is class moves for notes and slurs (2.2).
- If the reader re-read (Q8) on the retrained model is worse pooled, adoption waits.
- If seed-to-seed noise of the fine-tune turns out to be as large as the squeeze's effect (one run per arm here), Q3 weakens to "unproven".

## 6. Metrics

**Expected change** (wrong edges, from E's 408; each wrong edge has one cause, so nothing is counted twice):

- **Gap squeeze alone** (pilot, against E): 3.3 from 57 to about 41 wrong (16 cleaned; the control's own 9 are fine-tune noise). The range is 41 to 48 if the retrain only matches the control-adjusted gain (+7). Overall, the pilot squeeze cleans 23 edges and spoils 8 (net −15), so 408 → about 393. Spec 5 clean +1.0 [+0.3, +1.8], Polish +0.8 [−0.4, +2.3].
- **With give-back at τ = 0.005** (the 3.1/3.2 recommendation): 3.3 to about 38 (19 cleaned). All causes together: 103 cleaned, 10 spoiled, 408 → about 315. Give-back alone gives 356.
  - Spec 5 clean 67.4 → about 75.4 (+8.0 [+5.4, +11.0]).
  - Polish 86.8 → about 88.5 (+1.7 [0.0, +3.7]).
  - Own kept −0.6 [−1.3, 0.0] (Polish) and −0.3 [−1.0, +0.4] (Spec 5) in the pilot, from fine-tune drift. The retrain must show 0.
- **Ceiling** (gold owners plus give-back, Q6): 3.3 to 0 wrong.
- **Range for 3.3 after the recommended set:** 57 → 30 to 41.

**Guardrails:**

| Metric or test | Current (E) | Regression if |
|---|---|---|
| Own ink kept, Polish / Spec 5 | 98.5 / 97.0 | any fall whose paired CI excludes 0, or any newly cut edge that review finds own |
| Clean, per set, paired | 86.8 / 67.4 | any fall |
| Takes foreign and foreign il² per edge | 11.7 / 29.6; 0.47 / 1.28 | a rise on either set |
| 3.4 and 3.6 edges | 53 / 29 wrong | more wrong than E |
| Held-out render reproductions (`repro_heldout.py`) | E: tempo 1/7, Ped. 4/5, fingering at 0.7 il 0/7 | any placement failing more often than E |
| Synthetic validation, edges within 1 il | 0.987 | below 0.975 |
| OMR-NED, re-read of changed systems, pooled | E's reads | pooled CI excludes 0 on the worse side |

## 7. Decision
No decision recorded yet.

## Updates
- 2026-12-02 10:20 ET: Both phases written overnight with the user's authorisation. Q1, Q2: inference-only options rejected (joint owner cleans 7; paper at the old row cuts own ink). Q3: a gap-squeeze fine-tune fixes 3.3 ownership on 35 of 57 edges against 18 for a control. Recommendation: squeeze in a full retrain, after give-back.
