# Solution Review: the learned crop's rows never move inward

> Both phases done overnight 2026-12-02 without the user's review of the options and questions (the user authorised this); nothing adopted.

Problem Review: "Problem Review: the learned crop E still crops 27% of edges wrong" (https://claude.ai/artifact/8ZF24z9u9GsobAAYh216Kb, local copy `docs/LEARNED_CROP_PROBLEM_REVIEW.md`)
Scope: cause 3.1 "Rows never move inward" only. 3.2 has its own review (`pending_docs/crop_sr_3_2.md`). The recommended solution is the same change for both. 3.3 and 3.5 (ownership by distance) belong to another agent's review. This one only notes where they interact.

Work files: `runs/analysis_2026-12-02/crop_row_search/` (scripts and rows files, listed in section 4). Figures: `crop_sr_row_search_png/`.

## 1. The problem

**Problem:** E starts each crop row where the old emptiest-row crop put it, and only ever moves it outward. When the old row already sits past the system's outermost own ink, any foreign ink between the two stays in the crop. On the census this happens on 147 of E's 408 wrong edges (Polish 18, Spec 5 129), with 211 il² of foreign ink. By content, the review's counts are:

- scan borders: 50
- footers and page numbers: 30
- the neighbour's notes, slurs and fingering: 43
- stains: 10
- other: 14

67 of the 147 also hold a foreign mark that the network gives the system.

**Metric:** wrong edges, the share of census edges that are not clean (`eval/crop_edges.py`, 1,536 edges, 95% page-bootstrap CIs). Beside it:

- own ink kept (the requirement; it must not fall);
- takes foreign;
- foreign il² per edge.

OMR-NED is a guardrail only.

Current values under E:

| | Polish dev | Spec 5 |
|---|---|---|
| Clean | 86.8% [82.5, 91.6] | 67.4% [61.8, 73.1] |
| Own kept | 98.5% | 97.0% |
| Takes foreign | 11.7% | 29.6% |

This cause accounts for 147 wrong edges. The target is 0 of them wrong where a clean row exists.

## 2. Possible solutions

All the examples below use the same edges. The figures draw these lines:

- green: the tight row (gold);
- grey: the old row;
- blue: E's row;
- pink: the give-back row (2.3);
- yellow: the staff start (2.1).

### 2.1 Staff start
**What it is:** the Problem Review's ablation ("inward" in `pr/whatif.py`). E's outward search starts at the staff side of the gap instead of at the old row. Everything else in E stays the same, including the one-interline NEAR chain that decides which own marks are taken in.

**How it works in practice:** on BSG 8NOR p016, system 4's bottom edge, E keeps the old row at page row 3365. That row sits past the system's Ped. marks and takes the scan's dark band at the left edge. With the staff start, the search begins at row 2990. It walks out through the Ped. marks (each within one interline of the last) and stops at 3368, past the band again: the least-ink row nearest the last mark is still beyond it. That edge stays wrong.

On Polish pages, the staff start drops own marks that lie more than one interline past the last chained mark, such as tempo text and Ped. rows far below the staff. The old row had kept them by chance.

![BSG 8NOR p016 s4 bottom](crop_sr_row_search_png/fig_3_1_bsg8nor_p016_s4_bottom.png)
*BSG 8NOR p016, system 4's bottom edge. Grey and blue (E = the old row, 3365) and yellow (staff start, 3368) all take the dark scan band at the left. Pink (give-back) stops at the tight row (green, under pink).*

**Solves:** 3.1 partly. The ablation cleans 19 of the 147 edges.

**Evidence it's right:** clean rises and own kept does not fall.

**Evidence it's wrong:** own kept falls, from far own marks that the chain does not reach.

### 2.2 Staff start, every own mark taken in
**What it is:** 2.1 with E's NEAR limit removed. Every mark in the gap that the network gives the system (p ≥ 0.5) is taken in, wherever it lies.

**How it works in practice:** the same search as 2.1, but the far Ped. row and the tempo text are now taken in. So are foreign marks that the network wrongly owns (3.3/3.4), even when they lie far out.

**Solves:** 3.1 partly. It removes the own-ink cost of 2.1, but it pulls in more 3.3/3.4 ink.

**Evidence it's right:** own kept is back to E's level and clean still rises.

**Evidence it's wrong:** takes foreign rises above E's.

### 2.3 Give back
**What it is:** keep E's search as it is. Afterwards, move each row inward, but only as far as it must go to leave out ink the crop should not hold. That ink is:

- marks the network is sure are not the system's (mean own-probability p < τ);
- marks that hang from the neighbour's staff, i.e. touch the neighbour's side of the gap (unless p ≥ 0.5);
- marks at the page's side edge, which E already calls scan borders.

The row never passes any other mark, and blank paper between marks stays in the crop. Marks wider than 40 interlines count like any other mark, by probability. (E's border test throws them out, but most are long slurs; see Q2.)

**How it works in practice:**

```
E's row (unchanged search) ──► marks inside the crop between the staff and E's row
   given back: p < τ, hanging from the neighbour, at the page edge
   kept:       everything else (any p ≥ τ, any size, any width)
row ──► inward to just inside the innermost given-back mark, never past a kept mark
```

On BSG 8NOR p016 system 4 bottom, the dark band at the left edge is a page-edge mark, so it is given back. The Ped. marks (p ≈ 1) are kept. The row moves from 3365 to 3294, the tight row, and the edge comes out clean.

On Czerny p009 system 6 bottom, the network gives "Edition Peters" and "6990" the system (p ≥ 0.5, cause 3.4). They are kept, so the edge stays wrong: give-back cannot clean ink the network owns.

![Czerny p009 s6 bottom](crop_sr_row_search_png/fig_3_1_czerny_p009_s6_bottom.png)
*Czerny Op. 821 p009, system 6's bottom edge. Every variant keeps the footer, because the network owns it (3.4). Give-back leaves this edge as it is.*

**Solves:** 3.1 partly. It removes the inherited ink the network does not own: 36 edges at τ = 0.005, and up to 76 once own marks are no longer given away (Q7). The same pass also cleans 3.2 edges (see that review).

**Evidence it's right:** clean rises with own kept unchanged at some τ, and that τ holds on held-out pages.

**Evidence it's wrong:** no τ keeps own ink, or the reader reads the tighter crops worse.

### 2.4 Teach E small marks near the staff first
**What it is:** the Problem Review's stated prerequisite: retrain E so that it sees own marks under a quarter interline across, and marks within a quarter interline of the staff. Only then would the search start at the staff.

**How it works in practice:** new training renders with dots and small marks hugging the staff, then 2.1. On BSG p016 it would behave as 2.1 does.

**Solves:** nothing directly. It is a prerequisite for 2.1 if small or near-staff marks are what 2.1 cuts.

**Evidence it's right:** the own ink 2.1 cuts is small marks, or marks in the quarter interline beside the staff.

**Evidence it's wrong:** the cut ink is something else.

### 2.5 Live with it until ownership is fixed
**What it is:** change nothing in the search now. Revisit after the ownership-by-distance retrain (3.3, 3.5, 3.6).

**Solves:** nothing now.

**Evidence it's right:** every search change costs own ink with today's network.

**Evidence it's wrong:** some search change gains clean edges with no own ink lost.

## 3. Key questions

| # | Question | How to answer | Decides between |
|---|---|---|---|
| Q1 | What own ink do the start-changing variants (2.1, and 2.1 combined with "stop at the mark") cut that E keeps, and why: small, beside the staff, past the NEAR chain, ignored as a border, or given away by the network? | Replay each variant from cached probabilities. For every newly cut edge, classify each cut census own mark. | 2.1, 2.2, 2.4 |
| Q2 | Are E's "scan borders" wider than 40 interlines really borders, or are they the system's own long slurs? And does the network score wide marks correctly? | p of every census mark by owner, split into page-edge, wide and normal | 2.3 (its treatment of wide marks) |
| Q3 | Pilot: does give-back keep own ink at some τ, and what does it clean, with CIs? | Rows for τ from 0.002 to 0.5, scored with `crop_edges.py --paired` | 2.3, 2.5 |
| Q4 | Is the τ choice stable across pages? | Two-fold split of the pages: pick τ on one half, apply it to the other | 2.3 |
| Q5 | Are marks hanging from the neighbour's staff ever the system's own? This decides whether giving them back is certain. | Census owners of every mark that touches the neighbour's side of the gap | 2.3 |
| Q6 | How much of 3.1 lies out of the row search's reach because the network owns the foreign mark? | The best p among each remaining edge's taken marks | all (sets the ceiling) |
| Q7 | How much more would give-back clean if the network never gave own marks away? This is the interaction with the ownership retrain. | Gold oracle: every mark holding gold own ink scored ≥ 0.5, then give back at τ = 0.5 | 2.3 vs 2.5, and the order of work |
| Q8 | Does the reader read the give-back crops as well as E's? | Re-read the changed systems under both croppings (dpo_control, beam 4). Paired OMR-NED. | 2.3 (guardrail) |

## 4. Answers

How the answers were measured: `cache_probs.py` runs E's network once over the 139 census pages (GPU, 25 s each run, run twice). It keeps each E gap mark's mean probability and each census mark's probability for both of its systems. `variants.py`, `give_back.py`, `extra.py` and `touch.py` then replay the row search on the CPU.

The replayed E reproduces `rows_learned.json` exactly on every census system. The ablation's own-kept figures differ by up to 0.3 points from `pr/whatif/metrics.txt` (for example, at_mark on Polish is 98.1 here and 97.9 there). The likely reason is that whatif ran on the CPU in float32 and this run used GPU bf16, so marks near p = 0.5 can flip. E's own rows are identical either way.

### Q1. What own ink do the start-changing variants cut, and why?
**Answer:** the review's suspects, small marks and marks beside the staff, account for almost none of it. The new cuts come from three things:

- own marks that the network gives away (p < 0.5) and that the old row happened to shelter;
- own marks past E's one-interline NEAR chain;
- long own slurs that E's border test throws out.

**Data:** each variant against E. An edge counts as a new cut when it cuts own ink and E's does not. Each edge's primary kind is the kind with the most cut pixels (`v1/*_cuts.jsonl`).

| variant | new own-cut edges | given away (p < 0.5) | seen, but not taken in | small (< 0.25 il) | beside the staff |
|---|---|---|---|---|---|
| staff start (2.1) | 14 (P 9, V 5) | 4 | 9 (all past NEAR: none left with NEAR unlimited) | 1 | 0 |
| staff start + stop at the mark | 79 (P 20, V 59) | 38 | 39, of which 24 are wide slurs dropped as "borders" | 2 | 0 |
| staff start, NEAR unlimited (2.2) | 0 net (38 cut edges against E's 39) | | | | |

**Examples:**

- Op. 85 p001, system 3's bottom edge: Ped. and release stars, p 0.03 to 0.26.
- Sibley p122, system 1's bottom edge: a slur under the upper system's bass notes, p 0.18.
- Czerny p071, system 0's top edge: "Allegro vivace", p 0.2 to 0.35.
- Czerny p038, system 2's bottom edge: a 91-interline slur, p 0.96, ignored as a border.
- Polish 097, system 3's top edge: three staccato dots, 0.20 to 0.24 il across. This is the only case of small marks.

**What it means:**

- 2.4 is ruled out as the prerequisite. Small and near-staff marks cost at most 2 edges.
- The real prerequisite is the ownership-by-distance fix (3.5, and 3.6's reverse case), plus judging wide marks by probability.
- 2.1 is weakened, because the NEAR chain loses far own marks.
- 2.2 fixes the NEAR loss (see Q3's table for its cost).

**Confidence:** high. These are direct probability readings on the census's reviewed owners. Primary-kind assignment is per edge, by pixels.

### Q2. Are E's wide "scan borders" really borders?
**Answer:** no. Most marks wider than 40 interlines are long slurs, and the network already scores them correctly. Only marks at the page edge are reliably foreign.

**Data:** every census mark, by owner, from `cache.pkl`'s `census_p`. Each mark is counted once per system of its gap.

| kind | owner | marks | p ≥ 0.5 | median p |
|---|---|---|---|---|
| wider than 40 il, not at the edge | own | 63 | 61 | 0.957 |
| wider than 40 il, not at the edge | foreign | 51 | 2 | 0.001 |
| at the page's side edge | own | 0 | – | – |
| at the page's side edge | foreign | 36 | 3 | 0.037 |
| other | own | 50,130 | 49,425 | 0.977 |
| other | foreign | 43,270 | 1,948 | 0.000 |

**Examples:** Czerny p038 system 2 bottom (91 il, p 0.96); Heller Op. 47 p023 system 5 top (74 il, p 0.94); BSG 7_1NOR p009 system 3 top (84 il, p 0.95). All are the system's own slurs.

**What it means:** 2.3 judges wide marks by p. Without that, give-back at τ = 0.05 cuts 22 more edges (give_0.05_narrow: Spec 5 own kept −1.8 [−2.6, −1.1]). E's own outward search keeps the width test for now. Under E it costs about one edge, because the old row shelters the slurs.

**Confidence:** high.

### Q3. Pilot: does give-back keep own ink, and what does it clean?
**Answer:** yes, at τ = 0.005. It cleans 52 of E's wrong edges (36 in 3.1, 16 in 3.2) and cuts own ink on none.

| | own kept | takes foreign | clean |
|---|---|---|---|
| Spec 5 | 0.0 [0.0, 0.0] | −4.7 [−7.6, −2.5] | +4.7 [+2.5, +7.6] |
| Polish | 0.0 | −0.4 [−1.0, 0.0] | +0.4 [0.0, +1.0] |

Every τ above 0.005 cuts own ink on at least one edge.

**Data:** `crop_edges.py --paired`, 1,000 page draws (`v4/metrics_ink.txt`, `v1/metrics_unpaired.txt`). Counts are over all 1,536 edges against E (`tradeoff.json`).

| variant | cleans | own-kept edges lost | Polish clean Δ | Spec 5 clean Δ | Polish own kept Δ | Spec 5 own kept Δ |
|---|---|---|---|---|---|---|
| staff start (2.1) | 40 | 14 | +0.6 [−1.3, +2.6] | +2.2 [+1.1, +3.3] | −1.9 [−3.1, −1.0] | −0.2 [−0.7, +0.4] |
| staff start, NEAR unlimited (2.2) | – | 0 net | −1.9 | −2.9 | 0.0 | +0.1 |
| give-back τ = 0.002 | 45 | 0 | | | | |
| **give-back τ = 0.005** | **52** | **0** | **+0.4 [0.0, +1.0]** | **+4.7 [+2.5, +7.6]** | **0.0 [0.0, 0.0]** | **0.0 [0.0, 0.0]** |
| give-back τ = 0.01 | 54 | 1 | | | | |
| give-back τ = 0.02 | 61 | 2 | +0.4 [0.0, +1.0] | +5.5 [+3.0, +8.4] | 0.0 | −0.2 [−0.5, 0.0] |
| give-back τ = 0.1 | 106 | 15 | +2.5 [+0.8, +4.5] | +8.1 [+5.1, +11.6] | −0.4 [−1.1, 0.0] | −1.2 [−1.9, −0.6] |
| give-back τ = 0.5 | 138 | 38 | | | | |

For 2.2, takes foreign is Polish 13.6 against E's 11.7, and Spec 5 32.6 against 29.6. It is unpaired in `v1/metrics_unpaired.txt`.

![trade-off](crop_sr_row_search_png/fig_tradeoff.png)
*Edges cleaned against own-kept edges lost, all 1,536 edges. Give-back (blue) dominates the review's ablations (orange). The green diamond is the gold oracle of Q7: what τ = 0.5 would give if no own mark were given away.*

**Examples:**

- Cleaned: BSG 8NOR p016 system 4 bottom (7.4 il², the scan band); BSG 7_1NOR p009 system 1 bottom (6.8 il²).
- The first own loss, at τ = 0.01: Sibley Op. 38 p008 system 2 bottom. The system's own Ped. row has p 0.001 to 0.008 and is cut. This is the reverse of 3.6.

**What it means:** 2.3 is the only variant that cleans 3.1 edges without cutting own ink. 2.1 and 2.2 are dominated.

**Confidence:** high for τ = 0.005 on this census. It is less certain for new pages; see Q4.

### Q4. Is τ stable across pages?
**Answer:** only just. τ chosen on one half does not always transfer, because own marks given away sit as low as p = 0.008. Only τ ≤ 0.005 cut no own ink on either half.

**Data:** `crossval.py`. Pages are split by a hash of their name. On each half, the rule picks the largest τ that cuts no own ink E keeps.

- **Half 0 (69 pages):** picks τ = 0.02. On half 1 that τ cuts 2 edges (Czerny p071, Op. 38 p008) and cleans 34.
- **Half 1 (70 pages):** picks τ = 0.005. On half 0 it cuts 0 edges and cleans 8.

**What it means:** 2.3 is safe only with τ near 0.005. Any larger τ needs the network to stop giving own marks away (Q7). A rule of the form "certainly foreign" cannot be read off today's probabilities above about 0.005.

**Confidence:** medium. There are two folds and few events, but the failing marks are known and are all of one kind: far own Ped., tempo text and notes (3.5/3.6).

### Q5. Are marks hanging from the neighbour's staff ever the system's own?
**Answer:** not on the census. 0 of 15,601 marks that touch the neighbour's side of a two-system gap are the system's own after review. 18 of them have p ≥ 0.5; give-back leaves those alone.

**Data:**

| owner | p < 0.5 | p ≥ 0.5 |
|---|---|---|
| foreign | 15,583 | 18 |
| own | 0 | 0 |
| noise (under the census's dot size) | 3,651 | 0 |

Giving these marks back, besides those with p < τ, adds 16 cleaned edges at τ = 0.005 (give_0.005 without it: 36; with it: 52) and loses no own ink.

**What it means:** giving hanging marks back is as close to certain as the census can show. The caveat is that the census's default owner for such a mark is the touching side, so a reviewer would have had to overturn it. Every owner was reviewed by eye.

The 18 hanging marks the network owns belong to the 3.3 agent. Note for them: on the census, a hanging mark is never own.

**Confidence:** medium-high.

### Q6. How much of 3.1 is out of the search's reach?
**Answer:**

- 67 of the 147 edges hold a foreign mark the network owns (p ≥ 0.5). That needs the 3.3/3.4 fixes.
- 42 hold foreign marks with p from 0.005 to 0.5, which give-back cannot safely call foreign today.
- 36 are cleaned.
- 2 are other.

**Data:** for each 3.1 edge not cleaned at τ = 0.005, the highest p among its taken non-border marks (`pr/wrong_edges_classified.jsonl`).

| | edges |
|---|---|
| cleaned | 36 |
| network owns a foreign mark | 67 |
| p from 0.1 to 0.5 | 17 |
| p from 0.005 to 0.1 | 25 |
| other | 2 |

By content (`pr/content_labels.jsonl`):

- **Cleaned:** scan borders 26, neighbour's notes and beams 8, fingering 2.
- **Remaining:** footers 20, scan borders 24, notes 11, slurs 13, page numbers 10, stains 10, fingering 9, Ped. 7, other 7.

**What it means:** no search change alone gets 3.1 much past 36 to 40 edges with today's network. The rest follows the network's ownership fixes. Give-back is the search change that turns those fixes into clean edges: under E's current search, a fixed network would still leave the inherited ink in the crop.

**Confidence:** high.

### Q7. What would give-back clean if own marks were never given away?
**Answer:** with a network that never gave own marks away, give-back could run at τ = 0.5. It would clean 155 of E's wrong edges (3.1: 76, 3.2: 79) with no own ink lost.

| | own kept | clean |
|---|---|---|
| Spec 5 | 0.0 | +12.8 [+9.2, +16.6] |
| Polish | 0.0 | +4.2 [+1.9, +6.7] |

**Data:** `ink_ownfix.py`. It raises to 0.5 the p of every E mark that has a pixel of gold own ink, and leaves every other p as it is. Scored in `v4/metrics_oracle_px.txt`. (A first version tested bounding boxes instead of pixels. It over-protected beams that box own dots in, and cleaned 143; it is kept as `v4/ink_0.5_ownfix_bbox.json`.)

**What it means:** the row search's own-ink cost comes from cause 3.5 (and the reverse case of 3.6), not from small marks. So the order of work is:

1. give-back at τ = 0.005 now;
2. the ownership retrain;
3. re-tune τ on the census with the new network.

The oracle is a ceiling. The retrain will not fix every given-away mark: the given-away marks include tempo text and notes, not only fingering and Ped.

**Confidence:** high that this is the ceiling. Where a real retrain lands below it is unknown.

### Q8. Does the reader read the give-back crops as well?
**Answer:** yes. Give-back at τ = 0.005 changes 96 systems on 50 pages; re-read under both croppings, OMR-NED is unchanged to slightly better: pooled −0.021 [−0.060, +0.012], Polish −0.011 [−0.028, −0.001].

**Result** (paired change in OMR-NED, give-back minus E; lower is better; 5,000 page draws):

| | Polish (49 pages) | Spec 5 (90 pages) | pooled (139) |
|---|---|---|---|
| give-back τ = 0.005 (96 systems re-read) | 2.727 → 2.716, −0.011 [−0.028, −0.001]; 5 better, 1 worse | 3.876 → 3.849, −0.027 [−0.088, +0.025]; 12 better, 13 worse | −0.021 [−0.060, +0.012] |
| gold oracle, τ = 0.5 (321 systems; Q7) | +0.047 [−0.021, +0.126] | +0.004 [−0.142, +0.147] | +0.019 [−0.077, +0.113] |

Reading: give-back at τ = 0.005 does not hurt the reader; Polish is a hair better, and the CI just excludes 0. Spec 5's best page is Heller Op. 45 p019 (−2.02), where the Lemoine border goes. Its worst is BSG 7_1NOR p008 (+1.13), a page where the scan band goes. That one was not traced: one page, inside the read noise seen elsewhere (a re-read of unchanged crops reproduced 250 of 292 readings at adoption). Even the oracle, which tightens 321 systems and cuts through neighbours' beams, is flat (pooled +0.019 [−0.077, +0.113]). It has large single-page swings both ways (Czerny p049 +3.18, Op. 19b p013 −4.06), which a follow-up should trace before τ is raised.

**Data:** `reread_rows.py` re-reads every system whose rows change under either variant, under E and under that variant (dpo_control average_001500, beam 4, both heights, the better kept by bar fill). Scoring uses `crop_adopt/score.sh`: Voicing, whole-page alignment, slurs by note, print fixes. Pages are compared with `compare.py` (5,000 page draws). Log: `reads.log`.

**What it means:** the guardrail does not block 2.3.

**Confidence:** as the CIs show. Only the changed systems differ between the two sides.

## 5. Recommended solution

| Solution | Q1 | Q2 | Q3 | Q4 | Q5 | Q6 | Q7 | Q8 |
|---|---|---|---|---|---|---|---|---|
| 2.1 Staff start | weakens: loses far own marks past NEAR (9 edges) | neutral | rules out: −1.9 own kept on Polish | neutral | neutral | caps it near 40 | neutral | not run |
| 2.2 Staff start, NEAR unlimited | supports: fixes the NEAR loss | neutral | rules out: takes foreign rises on both sets, clean falls | neutral | neutral | its added ink is 3.3/3.4 | neutral | not run |
| 2.3 Give back | supports: avoids all three sources of own loss | supports: wide marks judged by p | supports: +52 clean, 0 own lost | supports only at τ ≤ 0.005 | supports the hang rule | 36 now, more after the ownership fixes | supports: up to 155 with own marks fixed | supports: OMR-NED pooled −0.021 [−0.060, +0.012], Polish −0.011 [−0.028, −0.001] |
| 2.4 Small marks first | rules out: small and near-staff marks are ≤ 2 edges | neutral | neutral | neutral | neutral | neutral | the real prerequisite is ownership | neutral |
| 2.5 Live with it | weakens | neutral | rules out: a free gain exists | neutral | neutral | neutral | weakens: give-back is needed after the retrain anyway | neutral |

**Coverage:**

| Subproblem | Give back, τ = 0.005 (now) | Give back after the ownership retrain (re-tuned τ) |
|---|---|---|
| 3.1 Rows never move inward | 36 of 147 edges, 67 of 211 il² | up to 76 edges (ceiling), plus whatever the 3.3/3.4 fixes free up among the 67 network-owned edges |
| 3.2 Least-ink row past interleaved ink (other review) | 16 of 83 | up to 79 |
| 3.3, 3.4 (network owns foreign ink) | – (another agent) | – |
| 3.5, 3.6 | – (another agent); give-back depends on them | – |

**Recommendation:** add give-back after E's search, behind a new flag, with τ = 0.005. After the ownership-by-distance retrain lands, re-tune τ with the two-fold check. The two steps must go in that order: give-back is safe now only at a tiny τ, and the retrain is what lets τ rise.

**Why:**

1. The own ink that row-search changes cost comes from marks the network gives away, from the NEAR chain and from the width rule. It does not come from small or near-staff marks (Q1). Give-back avoids the NEAR and width problems by construction: it starts from E's row and judges wide marks by p (Q2).
2. At τ = 0.005 it cleans 52 edges with 0 own-kept edges lost on both sets. The Spec 5 CI excludes 0 (Q3).
3. It is the only variant that cleans 3.1 without trading own ink. 2.1 and 2.2 are dominated (Q3).
4. Giving back marks that hang from the neighbour is supported by the census, with no own exception (Q5).
5. The rest of 3.1 waits on the network (Q6). The oracle shows give-back is the piece that converts ownership fixes into clean edges (Q7).
6. Judgement call: τ = 0.005 is the largest τ that held on both halves (Q4). It is a probability threshold, not a "certainly true" rule, so it must be re-checked whenever the network changes.

**Why the others lost:**

- 2.1 Staff start: it loses own ink on Polish (Q3), through the NEAR chain (Q1).
- 2.2 NEAR unlimited: it takes in more foreign ink than E (Q3).
- 2.4 Small marks first: it fixes a cost that does not exist (Q1).
- 2.5 Live with it: it gives up 52 free edges (Q3), and give-back is needed after the retrain anyway (Q7).

**What would change the decision:**

- If Q8 had shown OMR-NED clearly worse, give-back would wait, and the question would become why tighter crops hurt the reader.
- If the ownership retrain left own marks still given away below p ≈ 0.01, τ could not rise, and give-back would stay at about 52 edges.
- If a reviewer overturned Q5 (an own mark hanging from the neighbour), the hang rule would have to go, which costs 16 edges.

## 6. Metrics

**Expected change:**

- **Give-back at τ = 0.005 alone:**
  - cause 3.1 goes from 147 to 111 wrong edges (−36, all on Spec 5), and foreign ink from 211 to 144 il²;
  - with 3.2's 16, E's wrong edges go from 408 to 356;
  - clean goes from 67.4 to 72.1 on Spec 5 (+4.7 [+2.5, +7.6]) and from 86.8 to 87.2 on Polish (+0.4 [0.0, +1.0]);
  - own kept does not change (0.0 [0.0, 0.0] on both).
- **After the ownership retrain:** 3.1 lands between 111 and 71 wrong edges (the oracle ceiling cleans 76), before counting what the 3.3/3.4 fixes free among the 67 network-owned edges. Range: 3.1 from 147 to roughly 70–110.
- **Combined with 3.2, from the same change:**
  - now: 230 → 178 (−52);
  - ceiling: 230 → 75 (−155).

  No edge is counted twice, because each wrong edge has exactly one cause.

**Guardrails:**

| Metric or test | Current (E) | Regression if |
|---|---|---|
| Own ink kept, Polish / Spec 5 | 98.5 / 97.0 | any fall whose CI excludes 0, or any newly cut edge on review |
| Takes foreign | 11.7 / 29.6 | rises (it cannot, by construction; this checks the code) |
| OMR-NED, paired, per set and pooled | E's reads | pooled CI excludes 0 on the worse side |
| τ two-fold check | holds at 0.005 | any held-out own cut after a network change |
| Systems changed | 96 of 795 | far more, which would mean the pass moves rows through blank paper (a bug) |

## 7. Decision
No decision recorded yet.

## Updates
- 2026-12-02 09:10 ET: Both phases written overnight. Recommendation: give back at τ = 0.005 now (+52 clean edges, 0 own lost; 36 of them 3.1), then re-tune after the ownership retrain (ceiling 76 of 147).
