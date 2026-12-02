# Solution Review: the upper system's Ped. row given to the lower system

> Both phases done overnight 2026-12-02 without the user's review of the options and questions (the user authorised this); nothing adopted.

Problem Review: "Problem Review: the learned crop E still crops 27% of edges wrong" (https://claude.ai/artifact/8ZF24z9u9GsobAAYh216Kb, local copy `docs/LEARNED_CROP_PROBLEM_REVIEW.md`)
Scope: cause 3.6 "Upper system's Ped. row given to the lower system" only. It is the same distance rule as 3.3 and 3.5, whose review (`pending_docs/crop_sr_3_3.md`, `crop_sr_3_5.md`) owns the shared "gap squeeze" retrain; this review measures that retrain on 3.6, adds a Ped.-specific option and pilot, and weighs one retrain covering 3.3, 3.5 and 3.6 together. 3.4 has its own review (`crop_sr_3_4.md`); the row search (3.1, 3.2) has `crop_sr_3_1.md` and `crop_sr_3_2.md`.

Work files: `runs/analysis_2026-12-02/crop_furniture_pedal/` (pilot script, caches, rows, `figures.py`) and the scratchpad `sr34/` (pedal masks, counts). Code: `train/render_class_masks.py` (which ink of a training page is Ped.) and `train/class_pull.py` (new, tested by `train/test_class_pull.py`), and a `--pull-pedal` flag on `train/train_crop.py` (off by default: trains exactly as before). Figures: `crop_sr_furniture_pedal_png/`.

## 1. The problem

**Problem:** the upper system's pedal marks (Ped. and release stars) printed under its bass staff are given to the lower system, whose top row then moves above the whole Ped. row. This happens on 29 of E's 408 wrong edges (Polish 7, Spec 5 22), with 334 il² of foreign ink: few edges, but each takes a whole row of marks. It happens on Mendelssohn Opp. 30, 67, 85, 102, Heller Opp. 45 and 47, Op. 46 and some Polish pages, where the Ped. row sits 2.5–3.9 interlines above the next system.

The Problem Review traced it to training data: pedal marks are on 7.2% of training pages, 80% of them between the system's own staves; of those below a system, none is under 3 interlines from the next one (median 12.9). Edits on Op. 85 p001 flip ownership by moving the row one interline, and Ped. rows moved to the dev placement on renders are taken by the lower system in 12 of 14 (control 0 of 14).

The reverse also happens: a system's own Ped. row given to the upper system and cut (5 edges, counted under 3.5).

**Metric:** wrong edges, the share of census edges that are not clean (`eval/crop_edges.py`, 1,536 edges, 95% page-bootstrap CIs, `--paired` for differences). Beside it: own ink kept (the requirement), takes foreign, foreign il² per edge. OMR-NED is a guardrail only.

| E today | Polish dev | Spec 5 |
|---|---|---|
| Clean | 86.8% [82.5, 91.6] | 67.4% [61.8, 73.1] |
| Own kept | 98.5% | 97.0% |
| Takes foreign | 11.7% | 29.6% |

Target: 0 of the 29 edges wrong, with no own ink lost.

## 2. Possible solutions

Two edges are traced through every option. In the figures each ink pixel is coloured by the network's probability that it is the lower system's (red owned, blue not); green is the gold tight row and the black dashes are the crop row.

- **Op. 85 p001, system 4's top edge** (43.5 il²): the upper system's 24-mark Ped. row, 4.07 interlines under its bass staff and 3.29 above the lower staff; 14 of 24 marks owned by the lower system (mean 0.53).
- **Polish 096, system 2's top edge**: 7 of 30 marks owned, up to 0.96.

### 2.1 Gap squeeze (the 3.3/3.5 review's retrain)
**What it is:** retrain the network with the gap squeeze: in training, the blank rows on one side of a random row in each gap between two systems are mostly deleted, so marks end up near the other system while keeping their owner (`train/gap_squeeze.py`; full description in the 3.3 review, 2.1).

**How it works in practice:** on Op. 85 p001, the network has now seen marks of many kinds hanging under one system and close to the next, labelled with the upper system. Ped. rows hanging over a next system are in only 721 gaps of the training pages, so it sees few Ped. rows that way.

**Solves:** 3.6 partly (Q3).

### 2.2 Ped. pull
**What it is:** retrain with the Problem Review's render reproduction turned into training data. Each training page's Ped. ink is found by rendering the page again with Verovio's `pedal` class hidden (`train/render_class_masks.py`; 861 of the 11,997 training pages hold pedal marks, and 721 gaps between two systems hold a Ped. row). When a sampled system has such a gap, with probability 0.8 the blank rows between the Ped. row and the neighbour's staff are deleted until the row sits a random 1–4 interlines from that staff (`train/class_pull.py`). Only blank rows go and each blank run keeps one, so labels stay exact. It runs alongside the squeeze, as one retrain for 3.3, 3.5 and 3.6.

**How it works in practice:**

```
training page + its Ped. mask ──► gap between systems k, k+1 holds Ped. ink of system k?
   yes (p 0.8): delete blank rows between the Ped. row and system k+1's staff until 1-4 il remain
   ──► page, owners, staff bands shifted together ──► gap squeeze as in 2.1 ──► window, degradation, train
```

![Ped. pull on a training page](crop_sr_furniture_pedal_png/train_pedal_pull_000002.png)
*Training page 000002. Left: as rendered; the upper system's (blue) Ped. brackets (green) sit far above the lower system (red). Right: pulled; they now sit just over the lower system's staff, still labelled blue.*

On Op. 85 p001 the network has now seen hundreds of Ped. rows 1–4 interlines above a lower staff, every one labelled with the upper system. Expected: the lower system's p for the row drops well below 0.5. Where it may fail: E's search, even with the row given back, still lands at the least-ink row past the system's own top marks, which can be above the Ped. row (Q1).

**Solves:** 3.6 partly to fully (Q4).

**Evidence it's right:** the squeeze + pull fine-tune frees more 3.6 Ped. rows than the squeeze alone, passes the held-out Ped. reproduction, and keeps own ink.

**Evidence it's wrong:** no better than the squeeze, or it gives away the lower system's own marks above its staff.

### 2.3 Joint owner (the 3.3 review's 2.3)
**What it is:** inference only. A mark is the system's only when its own pass scores it at least 0.5 and at least as high as the neighbour's pass.

**How it works in practice:** on Op. 85 p001 the lower system scores the Ped. row 0.53. If the upper system's pass scores it higher, it goes back to the upper system.

**Solves:** 3.6 only where the upper system's pass is the more confident.

### 2.4 Paper at the old row (the 3.3 review's 2.4)
**What it is:** inference only. One or three interlines of blank paper inserted at the old emptiest-row crop's row in each gap before the network runs.

**How it works in practice:** on Op. 85 p001 the old row lies between the Ped. row and the lower staff, so the paper pushes the row away from the lower system: the Problem Review's own edit (1 interline of paper: 0.53 → 0.10).

**Solves:** 3.6 where the old row lies under the Ped. row; it pushes own marks the wrong way wherever the old row cut them.

### 2.5 Ped. rule
**What it is:** a deterministic rule: a pedal mark above a system's top staff is never that system's (pedalling is printed under the bass staff, or between the staves). Musically this is as close to certain as notation gets. But E has no idea which marks are Ped.; this needs a Ped. detector, which the crop path does not have.

**Solves:** 3.6 fully, if a detector were exact.

**Evidence it's right / wrong:** whether the retrain (2.2) already fixes ownership; if it does, a detector is not worth building.

### 2.6 Give back after the retrain (the 3.1/3.2 review's rule)
**What it is:** the 3.1/3.2 review's give-back, at whatever τ the retrained network allows. Listed because ownership alone may not clean the edge: after the Ped. row is given back, E's search still puts the row at the least-ink row past the lower system's own top marks.

**Solves:** the part of 3.6 a fixed network cannot clean through E's search (Q1, Q5).

### 2.7 Live with it
**What it is:** leave 3.6 alone: the lower system's crop holds the upper system's Ped. row, which the reader's notes-and-rhythm scope ignores.

## 3. Key questions

| # | Question | How to answer | Decides between |
|---|---|---|---|
| Q1 | If ownership were perfect, how much of 3.6 would E's search clean, and how much needs give-back? | The 3.3 agent's gold-ownership oracle (`oracle_own.py`): E's search and give-back at τ 0.5, tallied for 3.6 | all (whether a network fix alone can be enough), 2.6 |
| Q2 | What do the inference-only options (joint owner, paper at the old row) clean on 3.6, and at what own-ink cost? | The 3.3 agent's rows, tallied per cause | 2.3, 2.4 |
| Q3 | Does the gap-squeeze fine-tune free the Ped. rows, beyond its control fine-tune? | Each 3.6 edge's foreign marks' p under E, control and squeeze caches; rows; held-out Ped. reproduction | 2.1 |
| Q4 | Pilot: does adding the Ped. pull to the squeeze free more Ped. rows and clean more 3.6 edges, with own kept? | E fine-tuned 6,000 steps with `--squeeze 0.5 --pull-pedal`, against the squeeze arm; census rows paired; held-out Ped. reproduction | 2.2 vs 2.1 |
| Q5 | With the retrained network, how far can give-back's τ rise without own loss, and what do retrain + give-back clean on 3.6? | Give-back τ 0.005–0.5 on the new cache; per-cause tally; newly cut edges | 2.6, the order of work |
| Q6 | Side effects of the pull on the other causes, including the 5 reverse-Ped. edges in 3.5 | Per-cause tally against the squeeze arm | 2.2 |
| Q7 | Are any of the 29 edges possible gold issues? | The Problem Review's list of 8; the 9 unscored marks | the expected change |
| Q8 | Does the reader read the changed crops as well? | Re-read changed systems; paired OMR-NED | guardrail |

## 4. Answers

How the answers were measured: as in the 3.4 review, section 4. Every network is replayed on the census with `crop_ownership/cache_own.py` and `variants_own.py` (exact on E). All fine-tunes start from E, run 6,000 steps at batch 16, lr 5e-4 on the same pages, and are compared at their last checkpoint, one run each. Arms: **control** and **squeeze** (`--squeeze 0.5`; both the 3.3 agent's), **squeeze + pull** (`--squeeze 0.5 --pull-pedal`, this review's pilot) and **combined** (squeeze + pull + `--furniture 0.5`, the one-retrain option). For each 3.6 edge, `sr34/mark_p.py` reads the probability, for the lower system, of every foreign mark E's row takes in past the tight row (the Ped. row and anything taken with it); `sr34/mark_p_36.txt` has them per edge.

### Q1. If ownership were perfect, how much of 3.6 would E's search clean?
**Answer:** only 10 of the 29. With give-back at τ 0.5 on top, 28 of the 29. A network fix alone cannot clean most 3.6 edges: once the Ped. row is given back, E's search still puts the row at the least-ink row past the lower system's own top marks, which is usually above the Ped. row.

**Data:** the 3.3 agent's `oracle_own.py` (every E gap mark owned by gold) on E's cache, tallied: oracle E's search 10 of 29; oracle give-back 28 of 29 (1 newly own-cut edge on each set over all causes). Gold-based: a ceiling.

**What it means:** whatever retrain is chosen, 3.6 turns into clean edges through the 3.1/3.2 review's give-back (2.6), and at a τ high enough to reach Ped. marks the network is unsure of. Give-back alone (τ 0.005 on E) cleans 0 of the 29.

**Confidence:** high.

### Q2. What do the inference-only options clean on 3.6?
**Answer:** little, and paper at the old row costs own ink.

| Option (3.3 agent's rows) | 3.6 cleaned | Newly own-cut edges, all causes (P / V) |
|---|---|---|
| Joint owner | 2 | 0 / 1 |
| Joint owner, max | 2 | 0 / 1 |
| Paper at the old row, 1 il | 7 | 1 / 18 |
| Paper at the old row, 3 il | 9 | 11 / 54 |

**What it means:** 2.3 is too weak, 2.4 breaks the requirement (the 3.3 review's Q2: Spec 5 own kept −1.5 to −4.7, CIs excluding 0).

**Confidence:** high.

### Q3. Does the gap-squeeze fine-tune free the Ped. rows, beyond its control?
**Answer:** no. Fine-tuning itself frees many Ped. rows: the control has an owned foreign mark on 16 of the 29 edges against E's 29. The squeeze adds nothing for 3.6 on top (17 edges; 4 cleaned against the control's 6). Neither passes the held-out Ped. reproduction.

**Data:**

| Arm | 3.6 edges with an owned foreign mark | Owned marks (of 621) | 3.6 cleaned (E's search) | Held-out Ped. reproduction, Ped. row at 4.07 / 3.29 il: taken by the lower system |
|---|---|---|---|---|
| E | 29 | 110 | – | 4 of 5 |
| control | 16 | 33 | 6 | 4 of 5 |
| squeeze | 17 | 39 | 4 | 4 of 5 |

(The held-out reproduction, `crop_ownership/repro_heldout.py` on the last 300 training pages, finds only 5 such cases; the Problem Review's 12 of 14 was on training pages.)

**What it means:** the generic squeeze rarely puts a Ped. row near the next system (a Ped. row hangs under a system with a neighbour below in 721 gaps of the 11,984 training pages, on at most 861 of them, and the squeeze moves the row toward the neighbour only when its random split falls between the two), so it does not teach this case. 2.1 alone does not address 3.6.

**Confidence:** medium. One run per arm; the gap between control and E (29 → 16) shows how much a fine-tune's drift alone moves these borderline marks (E's own probabilities for them are mostly 0.5–0.98).

### Q4. Pilot: does adding the Ped. pull to the squeeze free more Ped. rows?
**Answer:** yes, modestly. With the pull, 10 of the 29 edges keep an owned foreign mark (squeeze 17, control 16), and E's search cleans 9 (squeeze 4, control 6). Over all edges it is level with the squeeze; against the control, Spec 5 clean +0.9 [+0.3, +1.8] and Polish +1.0 [0.0, +2.5], own kept unchanged. It does not pass the held-out reproduction at the dev placement.

**Data** (`metrics_pull_vs_squeeze.txt`, `metrics_pull_vs_control.txt`):

| Arm | 3.6 edges with an owned mark | Owned marks (of 621) | 3.6 cleaned | Polish clean Δ | Spec 5 clean Δ | Polish own kept Δ | Spec 5 own kept Δ |
|---|---|---|---|---|---|---|---|
| squeeze + pull, against squeeze | 10 (17) | 24 (39) | 9 (4) | +0.4 [0.0, +1.1] | +0.1 [−0.5, +0.7] | 0.0 [0.0, 0.0] | +0.1 [−0.4, +0.6] |
| squeeze + pull, against control | 10 (16) | 24 (33) | 9 (6) | +1.0 [0.0, +2.5] | +0.9 [+0.3, +1.8] | −0.2 [−0.6, 0.0] | +0.4 [−0.2, +1.0] |
| combined (+ furniture) | 11 | 27 | 8 | see the 3.4 review | | | |

Held-out reproduction (5 cases), squeeze + pull: Ped. row at 4.07 / 3.29 il: 4 of 5 taken by the lower system (squeeze 4 of 5); own distance unchanged, 3.29 from the neighbour: 2 of 5 (squeeze 4 of 5). This reproduction deletes the gap's emptiest rows even where they hold ink (up to 23,305 sliced pixels on page 011900), so its placements also mangle the lower system's notes, which the pull never shows; the census is the better test here.

**Examples:**

- Op. 85 p001 system 4 top (figure): E owns 14 of 44 marks (max 0.95); control 3, squeeze 5, squeeze + pull 3. The first "Ped." on the left stays near 0.5–0.9 in every arm and keeps the row above the Ped. row.
- Mendelssohn Op. 67 p011 system 1 top: E 13 of 33 owned, squeeze 9, squeeze + pull 0.
- 31761040752289 p122 system 2 bottom (the reverse direction: a lower system's Ped. row taken by the upper system): E 1 owned, every fine-tune 4 (0.97–0.98). The pull moves only upper-owned Ped. rows down; this case is not covered.

![Op. 85 p001](crop_sr_furniture_pedal_png/fig_3_6_op85_p001_s4_top.png)
*Op. 85 p001, system 4's top edge, under E, the squeeze and squeeze + pull (colour: p for the lower system, red owned, blue not; green: tight row; dashes: crop row). The pull turns most of the Ped. row blue, but the leftmost "Ped." and the star after it stay half-owned, and the row stays above the whole Ped. row.*

![Polish 096](crop_sr_furniture_pedal_png/fig_3_6_polish096_s2_top.png)
*Polish 096, system 2's top edge, the same three networks.*

**What it means:** a Ped.-targeted move does what the generic squeeze does not, but leaves 10 edges with a half-owned mark and 10 more edges where the Ped. row is given back but the row still lands above it (Q1). The 3.3 agent's `train/class_moves.py` (fingering, with stretch and oversampling of class pages) does the same thing more generally; the two should be merged into one class-move augmentation fed with the pedal masks (see section 5).

**Confidence:** medium (one run per arm; small effect over all edges; the per-edge ownership readings are direct).

### Q5. With the retrained network, how far can give-back's τ rise, and what do they clean together?
**Answer:** on 3.6, give-back adds only 1 edge (9 → 10) at any τ from 0.005 to 0.1. The remaining Ped. marks sit at p 0.1–0.5, above any τ that keeps own ink. And τ cannot rise on the fine-tuned networks: each step up cuts more own ink.

**Data** (squeeze + pull network; `tally.py`):

| τ | 3.6 cleaned | All causes cleaned | Newly own-cut edges (P / V), against E |
|---|---|---|---|
| E's search only | 9 | 27 | 2 / 7 |
| 0.005 | 10 | 95 | 2 / 9 |
| 0.02 | 10 | 115 | 4 / 10 |
| 0.05 | 10 | 131 | 4 / 12 |
| 0.1 | 10 | 153 | 4 / 14 |

The combined network gives the same picture: 3.6 cleaned 8 / 10 / 11 / 10 at E's search / τ 0.005 / 0.02 / 0.05. Gold ceiling: 28 at τ 0.5 (Q1).

**What it means:** for 3.6, the retrain plus today's give-back leaves about 19 of 29 edges. The rest needs the network to push the half-owned Ped. marks well below 0.1, so that give-back can use a τ near 0.1–0.5, and that in turn needs the 3.5 fix (own marks given away) so that τ does not cut own ink. This is the same chain the 3.1 review found.

**Confidence:** high for the counts.

### Q6. Side effects of the pull
**Answer:** none found beyond the fine-tune drift every arm shows. Against the squeeze: 3.3 cleaned 14 against 16, 3.5 2 against 2, newly wrong 9 against 8, newly own-cut 9 against 9. The 5 reverse-Ped. edges of 3.5 (own Ped. given to the upper system): 1 cleaned in both arms.

**Confidence:** medium (one run per arm).

### Q7. Are any of the 29 edges possible gold issues?
**Answer:** none. The 8 edges the Problem Review lists for the user's ruling are all 3.5 edges (the 3.5 review, Q7), and the 9 unscored marks lie in Polish 056's gap between systems 3 and 4 and Polish 077's gaps 1 and 2, none on a 3.6 edge. Nothing was changed; both lists wait for the user.

**Confidence:** high (matched by page, system and side).

### Q8. Does the reader read the changed crops as well?
**Answer:** yes, as far as one re-read can show. The combined fine-tune with give-back at τ 0.005 changes 180 systems on the census pages; re-read under both croppings, OMR-NED is flat to slightly better: pooled −0.025 [−0.074, +0.025].

**Data** (`crop_furniture_pedal/run_reads.sh`, the 3.1 review's `reread_rows.py`: dpo_control average_001500, beam 4, both crop heights, the better kept by bar fill; scored with Voicing, whole-page alignment, slurs by note and print fixes; 5,000 page draws; log `reads.log`):

| | Polish (49 pages) | Spec 5 (90 pages) | Pooled (139) |
|---|---|---|---|
| combined + give-back τ 0.005, minus E | 2.735 → 2.723, −0.012 [−0.056, +0.027]; 9 better, 7 worse | 3.853 → 3.821, −0.032 [−0.108, +0.042]; 21 better, 22 worse | −0.025 [−0.074, +0.025] |

Best pages: Heller Op. 45 p019 (−1.96) and p021 (−0.63), where the Lemoine edge line, title and page number leave the crop; Czerny p046 (−0.61, a footer page). Worst: BSG 7_1NOR p008 (+1.97; also the worst page of the 3.1 review's give-back re-read, so likely give-back's or read noise, not traced), 31761040752289 p195 (+0.93), BSG 8NOR p016 (+0.36), Czerny p067 (+0.29) and p009 (+0.25).

**What it means:** the reader does not block the recommended retrain. The fine-tune read here is not the model to adopt; the full retrain needs its own re-read.

**Confidence:** as the CIs show; one read per side, and earlier re-reads of unchanged crops reproduced 250 of 292 readings, so single-page swings of ±1 are within read noise.

## 5. Recommended solution

| Solution | Q1 ceiling | Q2 inference | Q3 squeeze | Q4 pull pilot | Q5 give-back | Q6 side effects | Q7 gold | Q8 reader |
|---|---|---|---|---|---|---|---|---|
| 2.1 Gap squeeze | caps any network fix at 10 of 29 | neutral | **weakens:** nothing beyond the control for 3.6 | neutral | neutral | neutral | neutral | supports (combined + give-back): pooled −0.025 [−0.074, +0.025] |
| 2.2 Ped. pull (class move) | as 2.1 | neutral | neutral | **supports:** owned edges 17 → 10, cleaned 4 → 9, own kept unchanged | neutral | supports: none found | neutral | supports (combined + give-back): pooled −0.025 [−0.074, +0.025] |
| 2.3 Joint owner | neutral | **weakens:** 2 cleaned | neutral | neutral | neutral | neutral | neutral | – |
| 2.4 Paper at the old row | neutral | **rules out:** own kept falls | neutral | neutral | neutral | neutral | neutral | – |
| 2.5 Ped. rule (needs a detector) | neutral | neutral | neutral | weakens: the pull already frees most Ped. rows without a detector | neutral | neutral | neutral | – |
| 2.6 Give back after the retrain | **supports:** 18 of the 28 reachable edges need it | neutral | neutral | neutral | supports only at higher τ than today's network allows (+1 now) | neutral | neutral | measured by the 3.1 review: flat |
| 2.7 Live with it | weakens | neutral | neutral | weakens | neutral | neutral | neutral | – |

**Coverage:**

| Subproblem | Ped. class move in the one ownership retrain | Give-back after it (τ 0.005 today) | Give-back at a raised τ, once 3.5 is fixed |
|---|---|---|---|
| 3.6 Ped. row given to the lower system (29) | 9 cleaned (8 in the combined arm); ownership freed on 19 | +1 | up to the gold ceiling of 28; how far depends on how low the retrain pushes the half-owned marks |
| Reverse case (own Ped. given to the upper system, in 3.5: 5) | 1 | – | the 3.5 review |
| Lower system's Ped. taken by the upper system (p122 s2 bottom) | – (the pull moves only upper-owned rows down; the merged class move, which moves either system's ink, would cover it) | – | |

**Recommendation:** put a Ped. class move into the single ownership retrain the 3.3/3.5 review recommends (gap squeeze, fingering class moves, page furniture from the 3.4 review), by giving the merged class-move augmentation the pedal masks, and keep the 3.1/3.2 review's give-back after it; then re-tune give-back's τ on the retrained network. The steps go in that order: the retrain, then τ.

**Why:**

1. No network fix alone cleans more than 10 of 29 (Q1); give-back has to follow, which the 3.1/3.2 review already recommends.
2. The inference-only options are too weak or cut own ink (Q2).
3. The generic squeeze does nothing for 3.6 beyond a plain fine-tune (Q3), because Ped. rows near the next system are rare in training even after squeezing.
4. A Ped.-targeted move frees more Ped. rows than the squeeze (owned edges 17 → 10, cleaned 4 → 9), with own kept unchanged and no side effects found (Q4, Q6).
5. It costs nothing to add to the one retrain: it is a flag on the same trainer, and in the combined arm it ran alongside the furniture and the squeeze with own kept unchanged against the control (the 3.4 review, Q3).
6. Judgement call: merge `class_pull.py` into the 3.3 agent's `class_moves.py`. That one moves either system's ink, inserts paper toward the owner, and oversamples class pages: a superset of the pull. Feeding it the pedal masks is expected to do at least what the pull did, but that run was not made tonight.

**Why the others lost:**

- 2.1 Gap squeeze alone: no 3.6 gain over the control (Q3); it stays in the retrain for 3.3.
- 2.3 Joint owner: 2 edges (Q2).
- 2.4 Paper at the old row: own kept falls (Q2).
- 2.5 Ped. rule: needs a Ped. detector that does not exist, and the pull frees most rows without one (Q4).
- 2.7 Live with it: a measured, free gain exists (Q4), and 334 il² of foreign ink is the most per edge of any cause.

**What would change the decision:**

- If the merged class move (pedal masks in `class_moves.py`) frees fewer Ped. rows than tonight's pull, keep the pull's simpler move for Ped.
- If the full retrain leaves Ped. marks at p 0.1–0.5 as tonight's fine-tunes do, 3.6 stays at about 19 wrong until a τ above 0.1 is safe, which waits on 3.5.
- If seed-to-seed noise of the fine-tune is as large as the pull's effect (one run per arm), Q4 weakens to "unproven"; the full retrain's census run settles it.

## 6. Metrics

**Expected change** (wrong edges; one cause per edge, nothing counted twice):

- **Ped. class move in the retrain, with give-back at τ 0.005:** 3.6 from 29 to about 19 (10 cleaned in the squeeze + pull pilot). Range 19–23: 23 if the retrain gains only what a plain fine-tune did (6). Foreign ink on 3.6 edges falls with the cleaned edges; tonight's runs did not sum il² per cause.
- **With τ raised after 3.5 is fixed:** up to 1 wrong (the gold ceiling, 28 of 29). Realistic range not measurable tonight.
- **Whole combined retrain + give-back** (all causes, the run reported in the 3.4 review): 408 → about 304; Spec 5 clean +8.7 [+5.8, +12.3], Polish +2.5 [+0.6, +4.6] against E.

**Guardrails:**

| Metric or test | Current (E) | Regression if |
|---|---|---|
| Own ink kept, Polish / Spec 5 | 98.5 / 97.0 | any fall whose paired CI excludes 0; any own Ped. row newly cut (the reverse case) |
| The 5 reverse-Ped. 3.5 edges | 5 wrong | more cut |
| Takes foreign, foreign il² per edge | 11.7 / 29.6; 0.47 / 1.28 | a rise |
| Held-out Ped. reproduction | 4 of 5 taken | worse than E |
| Synthetic validation, edges within 1 il | 0.987 | below 0.975 |
| OMR-NED, paired, changed systems re-read | E's reads | pooled CI excludes 0 on the worse side |

## 7. Decision
No decision recorded yet.

## Updates
- 2026-12-02 11:50 ET: Both phases written overnight, unreviewed. Recommendation: a Ped. class move inside the one ownership retrain, with give-back after it. Pilot: squeeze + Ped. pull frees Ped. rows on 19 of 29 edges and cleans 9 (squeeze 4, control 6), own kept unchanged; the squeeze alone adds nothing for 3.6; any network fix is capped at 10 of 29 without give-back.
