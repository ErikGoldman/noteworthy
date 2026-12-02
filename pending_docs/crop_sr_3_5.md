# Solution Review: the system's own fingering and dots given to the neighbour

> Both phases done overnight 2026-12-02 without the user's review of the options and questions (the user authorised this); nothing adopted.

Problem Review: "Problem Review: the learned crop E still crops 27% of edges wrong" (https://claude.ai/artifact/8ZF24z9u9GsobAAYh216Kb, local copy `docs/LEARNED_CROP_PROBLEM_REVIEW.md`)
Scope: cause 3.5 "Own fingering and dots given to the neighbour" only. Its mirror, 3.3 "Neighbour's notes, slurs and text given to the system", has its own review (`pending_docs/crop_sr_3_3.md`). The two share their solutions and one pilot, and this review points to that one for the shared method rather than repeating it. 3.1 and 3.2 (the row search) belong to another review (`pending_docs/crop_sr_3_1.md`, `crop_sr_3_2.md`). This cause is the one their review found the row search waits on (their Q1 and Q7), so the interaction is a question here (Q6).

Work files: `runs/analysis_2026-12-02/crop_ownership/`. Code: `train/gap_squeeze.py` (with `train/test_gap_squeeze.py`) and the `--squeeze` and `--init` flags on `train/train_crop.py` (defaults unchanged). Figures: `crop_sr_ownership_png/`.

## 1. The problem

**Problem:** this is the same distance rule as 3.3, the other way round. Some of the system's own marks sit far from its own staff and just under or over the neighbour's: fingering stacked above notes high over the staff, 0.7 to 2.9 interlines from the neighbour's staff. The network gives those marks away, and the row cuts them. This happens on 38 of E's 408 wrong edges (Polish 6, Spec 5 32). It is the only cause that cuts own ink, which is the requirement: 39 cut edges in all, with the one unattributed edge. By content:

- fingering and staccato dots: 18
- the system's notes and beams: 6
- Ped. marks: 5 (the reverse of 3.6)
- slurs: 3
- tempo text: 3
- page numbers that gold counts as own: 2
- expression text: 1

Most are on the Czerny pages. Fingering is on 2.5% of training pages, and in none of 2,305 sampled pieces does it sit nearer the neighbour's staff (5th percentile: 7.4 interlines from it).

**Metric:** as in the Problem Review: wrong edges (`eval/crop_edges.py`, 1,536 edges, 95% page-bootstrap CIs). Own ink kept is the requirement; here it is the cause itself. Beside it: takes foreign, foreign il² per edge. OMR-NED is a guardrail.

| E today | Polish dev | Spec 5 |
|---|---|---|
| Own kept | 98.5% (7 cut edges) | 97.0% (32 cut edges) |
| Clean | 86.8% [82.5, 91.6] | 67.4% [61.8, 73.1] |

Target: 0 of the 38 edges wrong. Own kept at 100% wherever the gold is right (Q7).

## 2. Possible solutions

The same five options as the 3.3 review, which has the full description and diagram of each. Here they are traced on 3.5's own cases:

- **Czerny p064, system 2's top edge** (349 own pixels cut). Its own "5", "4" and a dot sit 0.7 interlines under the upper staff and 7.9 above their own, at p 0.00 / 0.004 / 0.08. The Problem Review showed that moving them 3 interlines down gives 0.59 / 0.97 / 0.95.
- **Czerny p049, system 1's top edge** (145 px): fingering at 0.02 to 0.06, which rises to about 0.97 with 3 interlines of paper inserted.
- **Op. 30 p006, system 2's top edge** (441 px): an own slur given away.

![Czerny p064 edits](crop_sr_ownership_png/pr_cz64_fingering_edits.png)
*From the Problem Review: Czerny p064 system 2's top edge, before, and with the fingering moved 3 interlines down or 3 interlines of paper inserted.*

### 2.1 Gap squeeze
**What it is:** retrain E's network with the gap-squeeze augmentation (3.3 review, 2.1). In training, the blank rows on one side of a random row in the gap to a neighbour are mostly deleted, with every pixel keeping its owner. A system's own fingering, dots and text then often sit right under the neighbour's notes, still labelled as the system's.

**How it works in practice:** on Czerny p064 the "5" and "4" sit 0.7 interlines under the upper staff. In training the network has now seen fingering a fraction of an interline from the upper system's bass notes, labelled with the lower system (the figure in the 3.3 review shows "4 4" and "marcato 1+2" squeezed under the upper system). Expected: p for the lower system rises above 0.5, the row takes the fingering in, and the edge keeps its own ink. Where it may still fail: the dev fingering also sits 7.9 interlines above its own staff. The squeeze only removes rows, so it never shows a mark that far from its own staff unless Verovio already put it there, above high ledger notes.

**Solves:** 3.5 partly to fully; the pilot is Q3.

**Evidence it's right:** the squeeze fine-tune keeps own ink on 3.5 edges that the control fine-tune still cuts, without new own cuts elsewhere. It also passes the fingering render reproduction (dev placement: E 7 of 7 given away on held-out pages).

**Evidence it's wrong:** no more 3.5 edges kept than the control, or new own cuts elsewhere.

### 2.2 Class moves
**What it is:** the Problem Review's render reproduction as training data: fingering, Ped. and tempo text moved to the dev placement, including paper inserted between a mark and its own staff (3.3 review, 2.2).

**How it works in practice:** on Czerny p064's case, training would hold fingering 7.9 interlines above its staff and 0.7 under the neighbour, exactly the reproduction that fails 7 of 7 today.

**Solves:** 3.5 for the chosen classes.

**Evidence it's right:** 2.1 leaves fingering at the 7.9 / 0.7 placement failing (Q4).

**Evidence it's wrong:** 2.1 already fixes it.

### 2.3 Joint owner
**What it is:** inference only. A mark is the system's when its own pass scores it higher than the neighbour's pass (3.3 review, 2.3). For 3.5, the variant that can give a mark back is "joint_max": the system's when p > the neighbour's p.

**How it works in practice:** on Czerny p064 the lower system scores the "5" at 0.00. If the upper system's pass scored it lower still, it would come back. It scores it 0.99.

**Solves:** 3.5 only where the neighbour's pass is even less sure than the owner's.

### 2.4 Paper at the old row
**What it is:** inference only. Blank paper is inserted at the old emptiest-row crop's row before each pass (3.3 review, 2.4).

**How it works in practice:** on Czerny p064, the old row lies between the fingering and the upper staff only if the old crop kept the fingering. The old crop cut own ink on 15 to 20% of edges, and those are exactly the cases where paper at its row pushes own marks away.

### 2.5 Live with it
**What it is:** keep cutting these marks. Fingering is not read by the reader's notes-and-rhythm scope, but notes, slurs, Ped. and tempo text are, and own ink kept is the requirement.

## 3. Key questions

| # | Question | How to answer | Decides between |
|---|---|---|---|
| Q1 | Does the neighbour's pass score the given-away own marks lower than the system's own pass? | Both passes' p for each cut own mark; rows for joint_max | 2.3 |
| Q2 | Does paper at the old row give the marks back without new own cuts elsewhere? | Network passes with 1 and 3 interlines of paper; rows scored paired | 2.4 |
| Q3 | Pilot: does the gap-squeeze fine-tune keep own ink on 3.5 edges beyond the control fine-tune, with own kept not falling anywhere else? | The shared pilot (3.3 review, Q3) | 2.1, 2.5 |
| Q4 | Which kinds does it fix, and does it pass the fingering and Ped. render reproductions on held-out pages, including the 7.9 / 0.7 placement? | Per-kind tally; `repro_heldout.py` | 2.1 vs 2.2 |
| Q5 | Side effects on the other causes and the synthetic validation | Per-cause tally | 2.1 |
| Q6 | Interaction with the row search: once 3.5 is fixed, does the row-search review's give-back keep own ink at higher τ, and does the staff start stop cutting own ink? | Give-back and the staff-start variants on the squeezed network's cache | order of work with 3.1/3.2 |
| Q7 | How many of the 38 edges are possible gold issues? | The Problem Review's list of 8 | the expected change |
| Q8 | Reader guardrail | Shared with the 3.3 review, Q8 | 2.1 |

## 4. Answers

Method as in the 3.3 review, section 4 (`cache_own.py`, `variants_own.py`, `tally.py`, `ownership.py`; the replay reproduces E exactly).

### Q1. Does the neighbour's pass score the given-away own marks lower than the system's own pass?
**Answer:** no. The neighbour's pass claims them. Of the 71 own marks given away and cut on the 38 edges, the neighbour's pass scores 54 at p ≥ 0.5 and 57 higher than the system's own pass; 11 have no neighbour pass (page edges). No joint rule can give them back.

**Data:** `ownership.py cache_E.pkl` (`ownership_inference.txt`); rows in `scored/metrics_inference.txt`.

- joint_max cleans 1 of the 38 edges (Czerny p067 system 3 top, fingering).
- joint_max cuts own ink on 1 new edge and makes 4 clean edges wrong.
- "joint" by construction cannot give a mark back.

**Example:** Czerny p064 system 2 top: "5" is 0.00 for its own system and 0.99 for the upper; "4" is 0.004 and 0.98.

**What it means:** 2.3 is ruled out for 3.5. Both passes apply the same distance rule.

**Confidence:** high.

### Q2. Does paper at the old row give the marks back?
**Answer:** hardly, and it cuts far more own ink than it saves. With 1 interline of paper, ownership is fixed on 2 of the 38 edges and 1 is cleaned. With 3 interlines, 3 are fixed and 2 cleaned. Meanwhile 19 (1 il) and 65 (3 il) edges that E keeps are newly cut.

**Data:** as in the 3.3 review's Q2 (`scored/metrics_inference.txt`): Spec 5 own kept −1.5 [−2.4, −0.7] at 1 interline and −4.7 [−6.3, −3.2] at 3.

**Why it fails here:** of the 71 given-away own marks, the old row lies between the mark and its own staff for 62 and cuts through 9; it never lies on the neighbour's side of one. That is why the old crop cut them. Paper inserted there pushes the marks further from home.

**What it means:** 2.4 is ruled out.

**Confidence:** high.

### Q3. Pilot: does the gap squeeze keep own ink on 3.5 edges beyond the control?
**Answer:** barely. Fingering class moves do more. Own ink is kept on 3 of the 38 edges by the control fine-tune, 5 by the squeeze, 6 by squeeze + stretch, and **11 by squeeze + class moves**. All of those are among the 30 edges whose gold is not in question (Q7). The class-move arm is the only one whose own kept rises against the control with a CI excluding 0: Spec 5 +0.8 [+0.2, +1.4]. It ends with E's total of 39 cut edges, where the other arms end with 43 to 45.

**Method:** the shared pilot (3.3 review, Q3): E fine-tuned 6,000 steps per arm on the 11,984 training pages, scored at step 6,000, network passes on the CPU. The fourth arm was added for this cause after the squeeze and stretch arms left fingering given away. It adds `--move-classes` with fingering masks (`train/render_class_masks.py --class fing`: 255 of the training pages have fingering), `--move-chance 0.8` and `--move-weight 8`. On a fingering page, `train/class_moves.py` takes the fingering in one of the system's gaps, whichever system owns it, and moves it. It is brought to 0.3 to 4 interlines from the other system's staff by deleting blank rows, and up to 8 interlines of paper go between it and its own staff. Fingering pages are drawn 8 times as often, which gives 48,052 training systems against 41,276.

| arm | 3.5 ownership fixed | 3.5 own kept | 3.5 cleaned | of which fingering kept (18) | cut edges in all (E: 39) | edges E keeps own ink on, now cut |
|---|---|---|---|---|---|---|
| control | 4 | 3 | 0 | 0 | 45 | 9 |
| squeeze | 6 | 5 | 2 | 2 | 43 | 9 |
| squeeze + stretch | 6 | 6 | 2 | 2 | 43 | 10 |
| squeeze + class moves | 8 | **11** | 5 | 4 | **39** | 11 |

"Ownership fixed" means every given-away own mark on the edge now has p ≥ 0.5. "Own kept" can be higher, because a mark partly fixed can be taken in by the search through a neighbouring mark.

Paired, own kept (`scored/metrics_*_vs_control.txt`, `metrics_class_vs_E.txt`):

| | Polish own kept | Spec 5 own kept | Polish clean | Spec 5 clean |
|---|---|---|---|---|
| squeeze + class moves − control | −0.4 [−1.1, 0.0] | **+0.8 [+0.2, +1.4]** | +0.4 [−0.8, +1.9] | +0.8 [−0.2, +1.8] |
| squeeze + class moves − E | −0.6 [−1.4, 0.0] | +0.3 [−0.4, +1.0] | +0.6 [−0.6, +2.1] | +0.9 [0.0, +1.9] |
| squeeze − control | −0.2 [−0.6, 0.0] | +0.3 [−0.3, +0.9] | +0.6 [−0.4, +1.9] | +0.9 [+0.1, +1.7] |

The Polish losses are the fine-tune's drift, shared by every arm (3.3 review, Q3). They are slurs 6 to 7 interlines out (Polish 108 system 2 top), plus Polish 026 and 060 system 0 top, whose own marks sit just under 0.5 in the class-move arm (0.42 to 0.51; 060 is cut by the squeeze arm too).

**Examples** (given-away marks' p for their own system, E → control → class moves; `cache_*_last.pkl`):

- Czerny p064 system 1 top, the "5" over a high note: 0.19 → 0.35 → **0.93**, kept (figure).
- Czerny p049 system 1 top: 0.02 / 0.05 → 0.01 / 0.03 → 0.41 / 0.57; one of the two is still given away.
- Op. 30 p006 system 2 top, an own slur: 0.02 to 0.04 → 0.00 to 0.02 → 0.49 to 0.63.
- Heller Op. 47 p037 system 1 bottom, its own Ped. (3.6's reverse): 0.04 to 0.10 → 0.23 to 0.43 → 0.80 to 0.88.
- **Not fixed:** Czerny p064 system 2 top, the Problem Review's example: "5" and "4" stay at 0.00 / 0.04. So do the 3176 book's fingering (0.00 to 0.09) and Czerny p023 (0.00 to 0.05).

![Czerny p064 s1 top](crop_sr_ownership_png/czerny_p064_s1_top_pilot.png)
*Czerny p064, system 1's top edge. Orange: marks the network gives system 1. The "5" over the last high note (right) is 0.19 under E and 0.35 under the control, both given away and cut. Under squeeze + class moves it is 0.93, and the row (blue) takes it in. The edge still takes 95 px of the upper system's ink, which is give-back's job.*

**What it means:** generic geometry (squeeze, stretch) does not reach 3.5. Fingering-targeted moves (2.2) do, partly: 11 of the 30 undisputed edges keep their ink, against 3. The flagship case is not fixed in 6,000 steps.

**Confidence:** medium. One run per arm; the 8-point gap against the control is above the fine-tune noise seen elsewhere (about ±5 edges), but not by much.

### Q4. Which kinds does it fix, and does it pass the reproductions?
**Answer:** under squeeze + class moves, own ink is kept on 4 of 18 fingering edges, 2 of 6 notes, 2 of 5 Ped., 2 of 3 slurs and 1 expression text. It keeps none of the 3 tempo-text and 2 page-number edges, which are mostly gold-issue edges. On the held-out render reproductions no arm passes fingering placed 7.9 interlines from its own staff and 0.7 from the neighbour: 7 of 7 given away, p 0.000 to 0.001 in every arm.

**Data:** `tally_class6k.txt`, `repro_table.txt`; the full reproduction table is in the 3.3 review's Q4.

**Why the reproduction still fails:** that placement puts a mark on blank paper 7.9 interlines from its staff and 0.7 from the neighbour's. On the real page the "5" and "4" stand on top of a stack of high ledger notes, so their own ink reaches them. With nothing between a mark and its staff, nearness to the other staff is a cue the network keeps trusting. The class moves cover that corner (0.3 to 4 interlines near, up to 8 far) only rarely: about 1% of moves land at 0.7 or nearer with 7 or more behind. A full-length run, or a heavier draw toward that corner, is the next question. It is not answered here.

**What it means:** 2.2 is the right tool for 3.5 (Q3), and its settings are not done. The reproduction at 7.9 interlines is a harsher test than the dev page. The census, where 11 edges now keep ink, is the measure to use.

**Confidence:** medium.

### Q5. Side effects
**Answer:** as in the 3.3 review's Q5. The class-move arm cleans 3.3 17, 3.4 1, 3.5 5, 3.6 5, and spoils 15 edges E has clean (the control spoils 13). Its synthetic validation at step 6,000: ink accuracy 0.99969, edges within one interline 0.987, as E.

**What it means:** no side effect rules it out. The Polish own-kept dip is shared drift (Q3).

### Q6. Interaction with the row search
**Answer:** this cause is what the row search waits on. The 3.1/3.2 review showed that give-back loses own ink as τ rises because own marks are given away; its gold oracle cleans 155 edges with no own loss. Fixing 3.5 is that unlock.

The pilot moves it only part of the way. Edges E keeps own ink on that give-back newly cuts, per τ:

| network | τ = 0.005 | 0.02 | 0.05 | 0.1 | 0.2 | 0.5 |
|---|---|---|---|---|---|---|
| E | 0 | 2 | 5 | 16 | 24 | 39 |
| control | 10 | 13 | 17 | 21 | 28 | 43 |
| squeeze | 11 | 16 | 17 | 19 | 30 | 41 |
| squeeze + class moves | 12 | 14 | 20 | 21 | 24 | **32** |

The pilot networks start about 10 edges worse at τ = 0.005 from fine-tune drift. From τ = 0.005 to 0.5, the class-move arm adds 20 own-cut edges, the control 33 and E 39. That is a flatter curve, but it is not yet a network on which τ can rise safely.

**Data:** `tally_rowsearch_6k.txt`, `tally_E_rowsearch.txt`, using the 3.1/3.2 review's `touch.py` give-back unchanged on each network's cache. Staff start ("inward"), for comparison, newly cuts 14 edges on E and 27 on the class-move arm.

**Ceiling** (gold owners, 3.3 review's Q6): with every own mark owned, E's own search already keeps own ink on 34 of the 38 edges. The 4 left: two page numbers gold counts as own, which are on the user's list; one tempo heading outside E's gap; one overlapping edge. Give-back on top cleans 34.

**What it means:**

- The Problem Review's grouping note ("needs E to see small own marks near the staff first") should read "needs E to stop giving away its own far marks". Small dots cost at most 2 edges (3.1/3.2 review, Q1). The far marks are this cause and 3.6's reverse case.
- Order: give-back at τ = 0.005 now; the ownership retrain (with class moves); then re-tune τ on the retrained network.
- Do not raise τ on any of tonight's fine-tunes.

**Confidence:** high for E and the oracle; medium for the arms.

### Q7. How many of the 38 edges are possible gold issues?
**Answer:** all 8 edges the Problem Review lists for the user's ruling are 3.5 edges. 3.5's true size is therefore between 30 and 38.

| Edge | Gold says | Possible issue |
|---|---|---|
| Polish 069 system 0 top | page number is own | page number is furniture |
| Polish 110 system 0 top | page number is own | page number is furniture |
| Op. 85 p001 system 5 top | a neighbour's mark is own | |
| Heller Op. 47 p038 system 0 bottom | a neighbour's mark is own | |
| Heller Op. 47 p038 system 1 bottom | a neighbour's mark is own | |
| Czerny p017 system 2 bottom | top of the next system's tempo heading is own | heading belongs below |
| Heller Op. 47 p020 system 3 bottom | top of the next system's tempo heading is own | heading belongs below |
| Czerny p067 system 0 bottom | "2"s are the upper system's | fingering over the lower system's notes |

None was changed. They wait for the user's ruling, checked against "Gold confirmed by you", which this session cannot read tonight. Every count below is on the gold as it stands. Where an answer depends on these edges, it says so.

**What it means:** if the user rules all 8 as gold errors, E's network is right on them, and any fix that "keeps own ink" there is taking foreign ink. Q3 reports what the pilot does on these 8 separately.

**Confidence:** high for the list. The rulings are the user's.

### Q8. Reader guardrail
**Not answered tonight;** same reasons as the 3.3 review's Q8. The pilot networks are not candidates, and the re-read belongs to the full retrain. Own ink kept on more edges is the requirement's direction, so the reader is not expected to lose. Fingering is not read (notes and rhythm scope), but slurs, Ped. and notes among these marks are.

## 5. Recommended solution

| Solution | Q1 both views | Q2 paper | Q3 pilot | Q4 kinds / renders | Q5 side effects | Q6 row search | Q7 gold | Q8 reader |
|---|---|---|---|---|---|---|---|---|
| 2.1 Gap squeeze | neutral | neutral | **weakens:** own kept on 5 of 38 against the control's 3 | weakens: fingering reproduction 7/7 | neutral | weakens: τ curve as the control's | neutral | not measured |
| 2.2 Class moves (fingering) | neutral | neutral | **supports:** own kept on 11 of 30 undisputed edges against 3; Spec 5 own kept +0.8 [+0.2, +1.4] against control | partly: 4 of 18 fingering edges; reproduction at 7.9 il still 7/7 | neutral | supports in part: flatter τ curve (+20 own cuts from τ 0.005 to 0.5, against +33) | neutral | not measured |
| 2.3 Joint owner | **rules out:** the neighbour's pass claims 54 of 60 marks | neutral | neutral | neutral | neutral | neutral | neutral | – |
| 2.4 Paper at the old row | neutral | **rules out:** 1 to 2 cleaned, 19 to 65 newly cut | neutral | neutral | neutral | neutral | neutral | – |
| 2.5 Live with it | neutral | neutral | rules out: class moves keep 8 more edges' ink | neutral | neutral | rules out: the row search waits on this cause | weakens: true size 30, not 38 | – |

**Coverage:**

| Subproblem (3.5 by content, 38 edges; 8 possibly gold errors) | Class moves + squeeze (pilot, own kept) | Not covered |
|---|---|---|
| fingering and dots (18; 3 on the gold list) | 4 | 11 undisputed edges still cut: the dev placement at 0.7 interlines from the neighbour with high ledger notes underneath (Q4) |
| notes and beams (6) | 2 | 4 |
| Ped. (5; 1 on the gold list) | 2 | the 3.4/3.6 review's Ped. pull (`class_pull.py`) covers this class; not duplicated here |
| slurs (3) | 2 | 1 |
| tempo text (3; 2 on the gold list) | 0 | 1 undisputed (Polish 049: a heading outside E's gap, a search matter) |
| page numbers (2; both on the gold list) | 0 | wait for the user's ruling |
| expression text (1) | 1 | – |

**Recommendation:** add fingering class moves (`--move-classes`, `class_moves.py`) to E's training, with the gap squeeze from the 3.3 review, in one full retrain alongside the 3.4/3.6 review's Ped. pull and furniture. Before that, answer one more question: what draw toward the dev corner (fingering 0.3 to 1 interline from the neighbour, 6 to 9 from its own staff) fixes the held-out reproduction without new own cuts? That is a short pilot like tonight's. Give-back from the 3.1/3.2 review goes in first, independently. τ is re-tuned only after the retrain.

**Why:**

1. The neighbour's pass claims these marks too (Q1), and paper insertion pushes them further away (Q2). Only training can change the owner.
2. Generic squeezing and stretching barely move 3.5 (Q3: own kept 5 and 6 of 38, against 3 for the control). The fingering-targeted moves keep 11, with Spec 5 own kept +0.8 [+0.2, +1.4] against the control (Q3).
3. They also flatten give-back's own-ink cost as τ rises (Q6). That cost is what blocks the row-search fixes; with gold owners, E's search keeps own ink on 34 of 38 edges.
4. Judgement call: recommend the class moves despite the unfixed reproduction (Q4) and the unfixed flagship edge (Czerny p064 system 2), because the census gain is real against the control and the remaining corner is a settings question. The extra pilot above settles it.

**Why the others lost:**

- 2.1 Gap squeeze alone: barely reaches 3.5 (Q3). It is kept for 3.3.
- 2.3 Joint owner: both passes agree on the wrong owner (Q1).
- 2.4 Paper at the old row: the old row lies on the mark's own side 62 times in 71 (Q2).
- 2.5 Live with it: own ink kept is the requirement, and the row search waits on this cause (Q6).

**What would change the decision:**

- If the user rules that more of the 8 listed edges are gold errors, nothing here changes: no arm "keeps" those marks, so the network already agrees with the corrected gold.
- If the corner-draw pilot cannot fix the reproduction without own cuts elsewhere, fingering 0.7 interlines under another system may not be learnable from geometry alone. The next option would then be a deterministic rule only if certainly true. Note that no rule here is certain: Czerny p067 system 0 bottom's "2"s are disputed exactly this way.
- If the full retrain does not reproduce Q3 against its own control, the class moves stay out.

## 6. Metrics

**Expected change:**

- **Class moves + squeeze, pilot:**
  - 3.5 from 38 to about 33 wrong (5 cleaned), with own ink kept on 11 of the 38 edges against 0.
  - Cut edges overall 39 → 39 in the pilot: 11 new cuts from drift offset 11 fixed. The retrain is expected to remove the drift (judgement; see the 3.3 review's Q3), which would give 39 → about 28.
  - Spec 5 own kept: 97.0 → 97.3 (+0.3 [−0.4, +1.0] against E; +0.8 [+0.2, +1.4] against the control).
  - Polish own kept: 98.5 → 97.9 in the pilot (−0.6 [−1.4, 0.0], drift). The retrain must show ≥ 98.5.
- **With give-back at τ = 0.005:** 3.5 cleaned 8 (own-kept edges become clean once the foreign ink goes too).
- **After the gold ruling:** if all 8 listed edges are gold errors, 3.5 is 30 edges.
- **Range after the recommended set:** 3.5 from 38 to 22 to 33 wrong. Ceiling with gold owners: 4.

**Guardrails:**

| Metric or test | Current (E) | Regression if |
|---|---|---|
| Own ink kept, Polish / Spec 5 | 98.5 / 97.0 | any fall with a paired CI excluding 0 |
| Cut edges in all | 39 | more than 39 |
| Clean, per set | 86.8 / 67.4 | any fall |
| 3.3, 3.4, 3.6 edges | 57 / 53 / 29 wrong | more than E |
| Held-out fingering reproduction, own distance as placed, 0.7 il from neighbour | 0/7 fail | any failure beyond 1/7 |
| Give-back τ sweep: new own cuts from τ = 0.005 to 0.5 | 39 (E) | no flatter than E's after the retrain |
| OMR-NED re-read, pooled | E's reads | CI excludes 0 on the worse side |

## 7. Decision
No decision recorded yet.

## Updates
- 2026-12-02 10:20 ET: Both phases written overnight with the user's authorisation. Q1, Q2: inference-only options rejected. Q3: fingering class moves keep own ink on 11 of 38 edges against 3 for a control (squeeze alone: 5). Recommendation: class moves plus squeeze in a full retrain, after one more pilot on the dev corner.
