# Solution Review: the least-ink row lands past interleaved ink

> Both phases done overnight 2026-12-02 without the user's review of the options and questions (the user authorised this); nothing adopted.

Problem Review: "Problem Review: the learned crop E still crops 27% of edges wrong" (https://claude.ai/artifact/8ZF24z9u9GsobAAYh216Kb, local copy `docs/LEARNED_CROP_PROBLEM_REVIEW.md`)
Scope: cause 3.2 "Least-ink row lands past interleaved ink" only. 3.1 has its own review (`pending_docs/crop_sr_3_1.md`); the recommended change is the same for both. 3.3 and 3.5 (ownership by distance) are another agent's review; this one only notes where they interact.

Work files: `runs/analysis_2026-12-02/crop_row_search/`. Figures: `crop_sr_row_search_png/`.

## 1. The problem

**Problem:** after E takes in the system's marks, it puts the row at the least-ink row between the farthest such mark and the neighbour, choosing the one nearest the mark. In tight, interleaved gaps the rows just past the mark cross the neighbour's beams and slurs, so the least-ink row lies further out, past whole foreign marks. The search counts the ink a row crosses. It does not count the foreign ink the row takes in. This cause covers 83 of E's 408 wrong edges (Polish 12, Spec 5 71), carrying 359 il² of foreign ink, the second most of any cause. By content: neighbour's notes and beams 25, slurs 19, page header and number 11, tempo text 4, other 24.

**Metric:** wrong edges, the share of census edges that are not clean (`eval/crop_edges.py`, 1,536 edges, 95% page-bootstrap CIs). Beside it: own ink kept (the requirement; it must not fall), takes foreign, and foreign il² per edge. OMR-NED is a guardrail only.

| Under E | Polish dev | Spec 5 |
|---|---|---|
| Clean | 86.8% [82.5, 91.6] | 67.4% [61.8, 73.1] |
| Own kept | 98.5% | 97.0% |
| Takes foreign | 11.7% | 29.6% |
| Foreign il² per edge | 0.47 | 1.28 |

This cause accounts for 83 wrong edges. Target: none, wherever a clean row exists.

## 2. Possible solutions

All examples use Mendelssohn Op. 102 p002, system 2's bottom edge, the Problem Review's example and the largest single edge (53.6 il²), plus Sibley Op. 38 p008, system 2's bottom edge, where tightening goes wrong. The figures draw these lines:

| Colour | Row |
|---|---|
| Green | Tight row (gold) |
| Grey | Old row |
| Blue | E's row |
| Pink | Give-back row (2.3) |
| Red | Stop at the mark (2.1) or give-back at τ = 0.1 |

![Op. 102 p002 s2 bottom](crop_sr_row_search_png/fig_3_2_op102_p002_s2_bottom.png)
*Op. 102 p002, system 2's bottom edge. E (blue, row 1515) takes the lower system's beamed figures whole. Stop at the mark (red, 1460) is clean of them but cuts own ink. Give-back at τ = 0.005 (pink, 1488) leaves out the beams the network is sure about (53.6 → 19.3 il²) and keeps the rest.*

### 2.1 Stop at the mark
**What it is:** the Problem Review's ablation (`at_mark`). After taking in its marks, the row stops at the first row past the farthest one.

**How it works in practice:** on Op. 102 p002, the row moves from 1515 to 1460. The beams are gone. But two of the system's own marks past 1460, which the network scores 0.47 and 0.02, are now cut.

**Solves:** 3.2 nearly fully (73 of 83). It costs own ink wherever the least-ink row used to cover a given-away own mark.

**Evidence it's right:** clean rises and own kept holds.
**Evidence it's wrong:** own kept falls.

### 2.2 Short reach
**What it is:** keep the least-ink rule, but each search looks only r interlines past the mark (r = 0.25, 0.5, 1). This is a crude foreign-aware cost: it still prefers empty rows, but no longer walks far past foreign marks to find one.

**How it works in practice:** on Op. 102 p002 with r = 0.5, the row lands within half an interline of the last mark. That is still inside the beams, so most of them stay.

**Solves:** 3.2 partly.

**Evidence it's right:** less foreign ink with own kept unchanged.
**Evidence it's wrong:** few edges actually become clean, or own ink is lost.

### 2.3 Give back
**What it is:** the same pass as in the 3.1 review. After E's search, move the row inward, but only as far as needed to leave out three kinds of ink:
- marks the network is sure are not the system's (p < τ);
- marks hanging from the neighbour's staff (unless p ≥ 0.5);
- marks at the page edge.

It never passes any other mark. Wide marks are judged by p.

**How it works in practice:** on Op. 102 p002, the beams with p < 0.005 are given back. A beam at p in [0.005, 0.5) stops the row at 1488, so 19.3 il² of 53.6 stays.

On Op. 38 p008, the system's own Ped. row has p 0.001–0.008. At τ = 0.005 the edge keeps all of it (E's own components there average at or above 0.005; the census's per-piece values differ slightly because the two measure the gap with different interlines). At τ = 0.1 it is cut. This is why τ must stay small with today's network.

![Op. 38 p008 s2 bottom](crop_sr_row_search_png/fig_3_2_op38_p008_s2_bottom.png)
*Sibley Op. 38 p008, system 2's bottom edge. The system's own Ped. row under its bass staff is given to the lower system (p ≤ 0.008, the reverse of 3.6). Give-back at τ = 0.005 (pink) keeps it. At τ = 0.1 (red, 14 rows up) it is cut.*

**Solves:** 3.2 partly now (16 of 83 at τ = 0.005). Once own marks stop being given away it covers almost all of it (79 of 83 in the oracle, Q6).

**Evidence it's right:** clean rises with no own loss.
**Evidence it's wrong:** no safe τ exists, or the reader suffers.

### 2.4 Ownership retrain first, then stop at the mark
**What it is:** wait for the ownership-by-distance retrain (another agent, causes 3.3, 3.5 and 3.6), then switch to 2.1.

**How it works in practice:** on Op. 38 p008, once the Ped. row is owned, 2.1 keeps it.

**Solves:** 3.2 fully, if the retrain fixes the given-away own marks.

**Evidence it's right:** 2.1's lost own ink is all given-away marks.
**Evidence it's wrong:** 2.1's lost own ink is something a retrain will not touch.

### 2.5 Live with it
**What it is:** keep the least-ink rule. Its reason was that cutting through ink looked worse than taking it whole.

**Solves:** nothing.

**Evidence it's right:** the reader reads cut-through crops worse.
**Evidence it's wrong:** it reads them as well or better.

## 3. Key questions

| # | Question | How to answer | Decides between |
|---|---|---|---|
| Q1 | What own ink does stop-at-the-mark cut that E keeps, and why? | Replay; classify each newly cut census own mark (p, size, distance, reviewer's note) | 2.1, 2.4 |
| Q2 | Does a short reach keep own ink and clean edges? | Rows for r = 0.25, 0.5, 1, scored paired | 2.2 |
| Q3 | Pilot: what does give-back clean of 3.2 at the τ that keeps own ink? | Give-back τ grid, per-cause attribution (`attribute.py`) | 2.3 |
| Q4 | Does the reader read crops that cut through a neighbour's marks worse than crops that take them whole? | Re-read the changed systems under E, give-back τ = 0.005, and the gold oracle that tightens most; paired OMR-NED | 2.5 vs 2.1/2.3 |
| Q5 | What blocks the 3.2 edges give-back leaves? | The best p among each remaining edge's taken marks | 2.3, 2.4 |
| Q6 | How much would 2.1 or give-back clean if own marks were never given away? | Gold oracle (own marks scored ≥ 0.5), give-back at τ = 0.5 | 2.3 vs 2.4, order of work |

## 4. Answers

Method as in the 3.1 review, section 4. In short: the network ran once on the GPU, rows were replayed on the CPU, and the replayed E matches the adopted rows exactly.

### Q1. What does stop-at-the-mark cut, and why?
**Answer:** it cuts own ink on 15 edges that E keeps. In 14 of them the cut marks are ones the network gives away (p < 0.5): tempo text, Ped. rows, a slur, notes. In 1, the mark is seen. None are small dots. The least-ink row had sheltered these marks by chance.

**Data:** `v1/at_mark_cuts.jsonl` against `v1/E_cuts.jsonl`. Paired (`v1/metrics_at_mark.txt`):

| Set | Own kept | Takes foreign | Foreign il²/edge | Clean |
|---|---|---|---|---|
| Spec 5 | −1.2 [−1.9, −0.6] | −6.7 [−9.0, −4.6] | −0.53 | +5.5 [+3.5, +7.5] |
| Polish | −0.4 [−1.1, 0.0] | — | — | +1.9 [0.0, +3.5] |

It cleans 73 of the 83 cause-3.2 edges.

**Examples:**

| Edge | What is cut | Network's p |
|---|---|---|
| Czerny p071 system 2 top | "Allegro vivace" | 0.08–0.26 |
| Czerny p038 system 0 top | "Andante con moto" | 0.09 |
| Op. 30 p006 system 6 bottom | Ped. | 0.05–0.15 |
| Op. 38 p006 system 4 top | slur over the lower beamed group | 0.085 |
| Op. 67 p011 system 1 bottom | Ped. | 0.20 |
| Op. 102 p002 system 2 bottom | two marks | 0.47 and 0.02 |

**What it means:** the Problem Review read this as the least-ink row sheltering "small own marks just past the last kept one". That is not what happens: the sheltered marks are given-away marks of every size. 2.1 is therefore blocked by 3.5 and 3.6 (the network giving own marks to the neighbour), not by small marks. 2.4's premise holds.

**Confidence:** high.

### Q2. Does a short reach help?
**Answer:** hardly. It removes foreign il² but cleans almost no edges, and it still loses own ink.

**Data:** `v3/metrics.txt`, paired against E:

| Variant | Set | Own kept | Takes foreign | Foreign il²/edge | Clean |
|---|---|---|---|---|---|
| r = 0.5 | Spec 5 | −0.3 [−0.7, 0.0] | −0.9 [−1.5, −0.5] | −0.42 | +0.7 [+0.2, +1.1] |
| r = 0.5 | Polish | −0.2 | — | — | −0.2 |
| r = 0.25 | Spec 5 | −0.8 [−1.3, −0.3] | — | — | +0.8 |

Over all 1,536 edges, r = 0.5 cleans 7 and loses own ink on 4.

**What it means:** 2.2 is ruled out. Moving the row a little shrinks foreign marks without leaving them out, so the edges stay unclean.

**Confidence:** high.

### Q3. Pilot: what does give-back clean of 3.2?
**Answer:** at τ = 0.005, which loses no own ink on either set, give-back cleans 16 of the 83 edges (Polish 2, Spec 5 14) and removes 82 of 359 il². At τ = 0.1 it would clean 50, but it cuts own ink on 15 edges across the census.

**Data:** `attribute.py`, `tradeoff.json`, `v4/metrics_ink.txt`.

| Give-back | 3.2 edges cleaned | 3.2 il² removed | Own-kept edges lost, all causes | Spec 5 clean (paired) | Spec 5 own kept (paired) |
|---|---|---|---|---|---|
| τ = 0.005 | 16 | 82 | 0 | +4.7 [+2.5, +7.6] | 0.0 |
| τ = 0.02 | 26 | 117 | 2 | +5.5 [+3.0, +8.4] | −0.2 [−0.5, 0.0] |
| τ = 0.1 | 50 | 277 | 15 | +8.1 [+5.1, +11.6] | −1.2 [−1.9, −0.6] |
| stop at the mark | 73 | 296 | 15 | +5.5 [+3.5, +7.5] | −1.2 [−1.9, −0.6] |

The τ = 0.005 row's clean and own figures cover both causes; 3.2's share of them is in the first two columns.

By content, the 16 edges cleaned at τ = 0.005 are: notes and beams 8, scan borders 5, slurs 2, fingering 1.

The 2-fold page split (3.1 review, Q4) supports only τ ≤ 0.005.

**What it means:** 2.3 is the only option that gains on 3.2 with no own loss today. Its gain is modest because most of 3.2's foreign marks have uncertain probabilities (Q5).

**Confidence:** high for this census. τ is fragile above 0.005.

### Q4. Does the reader suffer from crops that cut through the neighbour's marks?
**Answer:** no measurable harm. The oracle crop, which cuts through the neighbours' beams wherever its row lands, reads as well as E: pooled +0.019 [−0.077, +0.113]. Give-back at τ = 0.005: pooled −0.021 [−0.060, +0.012].

**Result** (paired change in OMR-NED, give-back minus E; lower is better; 5,000 page draws):

| | Polish (49 pages) | Spec 5 (90 pages) | pooled (139) |
|---|---|---|---|
| give-back τ = 0.005 (96 systems re-read) | 2.727 → 2.716, −0.011 [−0.028, −0.001]; 5 better, 1 worse | 3.876 → 3.849, −0.027 [−0.088, +0.025]; 12 better, 13 worse | −0.021 [−0.060, +0.012] |
| gold oracle, τ = 0.5 (321 systems; Q7) | +0.047 [−0.021, +0.126] | +0.004 [−0.142, +0.147] | +0.019 [−0.077, +0.113] |

Reading for 3.2: the least-ink rule's premise, that cutting through a neighbour's ink reads worse than taking it whole, is not borne out. The oracle cuts through neighbours' beams on most of its 321 systems, and the reader is flat (pooled +0.019 [−0.077, +0.113]). Give-back at τ = 0.005 does not hurt the reader; Polish is a hair better, and the CI just excludes 0. Spec 5's best page is Heller Op. 45 p019 (−2.02), where the Lemoine border goes. Its worst is BSG 7_1NOR p008 (+1.13), a page where the scan band goes. That one was not traced: one page, inside the read noise seen elsewhere (a re-read of unchanged crops reproduced 250 of 292 readings at adoption). Even the oracle, which tightens 321 systems and cuts through neighbours' beams, is flat (pooled +0.019 [−0.077, +0.113]). It has large single-page swings both ways (Czerny p049 +3.18, Op. 19b p013 −4.06), which a follow-up should trace before τ is raised.

**Data:** `reread_rows.py` re-read every system whose rows change, under E and under each variant (dpo_control average_001500, beam 4, both heights, the better reading kept by bar fill). Scored with `crop_adopt/score.sh`; `compare.py` used 5,000 page draws. The oracle tightens the most, cutting through neighbours' beams on most of the 316 systems it changes, so it is the stronger test of the least-ink rule's premise.

**What it means:** this rules out 2.5's premise, and it removes the reader as an objection to 2.1 or 2.3.

**Confidence:** as the CIs show.

### Q5. What blocks the 3.2 edges give-back leaves?
**Answer:** of the 67 left at τ = 0.005, 65 hold a foreign mark that the network scores between 0.005 and 0.5. The network is unsure about them, and own marks that it gives away sit in the same range (down to 0.008). The other 2 are other cases. No 3.2 edge holds a foreign mark the network owns; that is how 3.2 is defined.

**Data:**

| Remaining edges | Best p among taken foreign marks |
|---|---|
| 39 | 0.005–0.1 |
| 26 | 0.1–0.5 |
| 2 | other |

By content: notes and beams 17, slurs 17, Ped. 6, page numbers 6, page headers 5, fingering 5, tempo text 4, other 7.

**What it means:** the remaining 3.2 edges need the network to be confident. The question is not whether foreign marks are owned (they are not) but whether own marks are given away. That is what keeps τ from rising, which favours the order "give-back now, re-tune after the retrain".

**Confidence:** high.

### Q6. What if own marks were never given away?
**Answer:** with every gold-own mark scored ≥ 0.5, give-back at τ = 0.5 cleans 79 of the 83 cause-3.2 edges and removes 357 of 359 il², with no own ink lost.

**Data:** `ink_ownfix.py`, `v4/metrics_oracle_px.txt`. Both causes together: Spec 5 clean +12.8 [+9.2, +16.6], Polish +4.2 [+1.9, +6.7], own kept 0.0 on both sets.

2.1 was not run under the oracle. Its 15 own losses are all given-away marks (Q1), so under the oracle it would keep them; give-back additionally drops page-edge and hanging marks.

**What it means:** 2.4 and 2.3 should converge once ownership is fixed (2.1 under the oracle not measured). Give-back is the one that is also safe before the fix, so it wins on order. Give-back never moves a row outward, so it cannot make an edge cut own ink that E keeps: it removes only ink scored below τ.

**Confidence:** high that this is the ceiling. A real retrain will land somewhere between today's 16 and this.

## 5. Recommended solution

| Solution | Q1 | Q2 | Q3 | Q4 | Q5 | Q6 |
|---|---|---|---|---|---|---|
| 2.1 Stop at the mark | rules out for now: 15 own-kept edges lost, all given-away marks | neutral | weaker: 73 cleaned, but 15 own lost | neutral: cutting through ink does not hurt the reader | neutral | supports once ownership is fixed |
| 2.2 Short reach | neutral | rules out: 7 cleaned, 4 own lost | neutral | neutral | neutral | neutral |
| 2.3 Give back | supports: avoids the given-away marks by τ | neutral | supports: 16 cleaned, 0 own lost | supports: OMR-NED pooled −0.021 [−0.060, +0.012] | blocked above τ = 0.005 until ownership is fixed | supports: 79 of 83 ceiling |
| 2.4 Retrain, then stop at the mark | supports its premise | neutral | neutral | neutral | supports | matches 2.3's ceiling, minus page-edge and hanging marks |
| 2.5 Live with it | weakens | neutral | rules out: 16 edges free | rules out: the reader does not suffer from cut-through crops | neutral | neutral |

**Coverage:**

| Subproblem | Give back, τ = 0.005 (now) | Give back re-tuned after the ownership retrain |
|---|---|---|
| 3.2 Least-ink row past interleaved ink | 16 of 83 edges, 82 of 359 il² | up to 79 edges, 357 il² (ceiling) |
| 3.1 Rows never move inward (other review) | 36 of 147 | up to 76 |
| 3.3–3.6 | – (another agent's review). Give-back depends on 3.5/3.6 to raise τ. | – |

**Recommendation:** one change covers both 3.1 and 3.2. Add give-back after E's search, behind a new flag, at τ = 0.005. Re-tune τ once the ownership retrain lands. The order matters: the retrain is what makes a larger τ safe.

**Why:**
1. Stopping at the mark loses own ink only through given-away marks (Q1). The fix for that is in the network, not the search.
2. A short reach does not clean edges (Q2).
3. Give-back at τ = 0.005 cleans 16 edges of 3.2 (52 with 3.1) and loses none (Q3).
4. What it leaves is uncertainty in the network's probabilities (Q5). With own marks fixed, it reaches 79 of 83 (Q6).
5. The reader does not suffer, either from give-back (pooled −0.021 [−0.060, +0.012]) or from the oracle's tighter, cut-through crops (Q4).

**Why the others lost:**
- 2.1 Stop at the mark: loses own ink on 15 edges with today's network (Q1). After the retrain it is matched by give-back (Q6).
- 2.2 Short reach: cleans 7 edges and loses own ink on 4 (Q2).
- 2.4 Retrain first: waiting gives up 16 edges now (Q3). Afterwards, give-back covers what it would (Q6).
- 2.5 Live with it: it gives up 16 edges (Q3), and its premise fails (Q4).

**What would change the decision:**
- If Q4 had shown the reader clearly worse on crops that cut through marks, the least-ink rule's premise would stand. The fix would then become one that cuts nothing: drop whole foreign marks, but keep the row where it is wherever that would split a mark.
- If the retrain leaves own marks below p ≈ 0.01, τ stays at 0.005 and 3.2 stays around 67 edges.

## 6. Metrics

**Expected change:**

| | 3.2 wrong edges | 3.2 foreign il² | Both causes, E's 408 wrong edges | Spec 5 clean | Polish clean | Own kept |
|---|---|---|---|---|---|---|
| Give-back, τ = 0.005, alone | 83 → 67 (−16: Polish 2, Spec 5 14) | 359 → 277 | → 356 | 67.4 → 72.1 (+4.7 [+2.5, +7.6]) | 86.8 → 87.2 (+0.4 [0.0, +1.0]) | unchanged |
| After the ownership retrain, re-tuned (ceiling 79) | 83 → between 67 and 4 | — | — | +4.7 to +12.8 | +0.4 to +4.2 | — |

The clean and own-kept figures cover both causes. The 3.1 review gives the same figures; they are not additive.

**Guardrails:**

| Metric or test | Current (E) | Regression if |
|---|---|---|
| Own ink kept, Polish / Spec 5 | 98.5 / 97.0 | any fall with CI excluding 0, or any newly cut edge on review |
| OMR-NED, paired, per set and pooled | E's reads | pooled CI excludes 0 on the worse side |
| Two-fold τ check after any network change | holds at 0.005 | any held-out own cut |
| Systems whose rows change | 96 of 795 | many more, which would mean rows are moving through blank paper |

## 7. Decision
No decision recorded yet.

## Updates
- 2026-12-02 09:10 ET: Both phases written overnight. The recommendation is the same change as 3.1's: give back at τ = 0.005 now (16 of 83 here, 0 own lost); ceiling 79 once own marks stop being given away. Stopping at the mark loses own ink on 15 edges, all of them given-away marks, not small dots.
