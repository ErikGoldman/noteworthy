# Solution Review: page furniture and scan borders given to the system

> Both phases done overnight 2026-12-02 without the user's review of the options and questions (the user authorised this); nothing adopted.

Problem Review: "Problem Review: the learned crop E still crops 27% of edges wrong" (https://claude.ai/artifact/8ZF24z9u9GsobAAYh216Kb, local copy `docs/LEARNED_CROP_PROBLEM_REVIEW.md`)
Scope: cause 3.4 "Page furniture and scan borders given to the system" only. 3.6 has its own review (`pending_docs/crop_sr_3_6.md`). The row search (3.1, 3.2) and ownership by distance between systems (3.3, 3.5) have theirs (`crop_sr_3_1.md`, `crop_sr_3_2.md`, `crop_sr_3_3.md`, `crop_sr_3_5.md`); this review reuses their tools and notes where the fixes meet.

Work files: `runs/analysis_2026-12-02/crop_furniture_pedal/` (pilot script, caches, rows, `edge_line.py`, `figures.py`) and the scratchpad `sr34/` (edits, render reproductions, training-data counts). Code: `train/page_furniture.py` (new, tested by `train/test_page_furniture.py`) and a `--furniture` flag on `train/train_crop.py` (default 0: trains exactly as before). Figures: `crop_sr_furniture_pedal_png/`.

## 1. The problem

**Problem:** the network gives a page's first or last system the printed ink next to it that belongs to no system, and E's row moves out past it. This happens on 53 of E's 408 wrong edges (Polish 7, Spec 5 46), with 216 il² of foreign ink. By content (the Problem Review's labels):

- plate numbers, "Edition Peters" and other footers: 24
- scan edge lines: 10 (all on Heller Op. 45, Lemoine; the dark edge of the scanned page, a little short of the image's edge, so E's border test misses it)
- page numbers: 10
- headers: 3
- stains, specks, a library stamp: 6

The network is sure of most of it: footers are owned at p 0.96–0.99. The Problem Review edited page numbers (Czerny p055: what tips it is the system's own 8va hook nearby, and the bold digits' fingering-like shape) but did not edit footers or edge lines; this review does.

**Metric:** wrong edges, the share of census edges that are not clean (`eval/crop_edges.py`, 1,536 edges, 95% page-bootstrap CIs, `--paired` for differences). Beside it: own ink kept (the requirement; it must not fall), takes foreign, foreign il² per edge. OMR-NED is a guardrail only.

| E today | Polish dev | Spec 5 |
|---|---|---|
| Clean | 86.8% [82.5, 91.6] | 67.4% [61.8, 73.1] |
| Own kept | 98.5% | 97.0% |
| Takes foreign | 11.7% | 29.6% |

Target: 0 of the 53 edges wrong, with no own ink lost.

## 2. Possible solutions

Three edges are traced through every option. In the figures each ink pixel is coloured by the network's probability that it is the system's (red owned, blue not); green is the gold tight row (the system's outermost own ink) and the black dashes are the crop row.

- **Czerny Op. 821 p023, system 5's bottom edge** (3.9 il²): "Edition Peters" and plate number 6991, 4.7 interlines under the bass staff, p 0.98.
- **Czerny p055, system 0's top edge** (1.7 il²): page number "55", p 0.82 (the Problem Review's example).
- **Heller Op. 45 p021, system 0's top edge** (33.5 il², the largest 3.4 edge): the scan's dark edge line at the right, p 0.56. E's row goes up past it to the top of the page and takes in the title "9e ÉTUDE" and page number "18".

### 2.1 Furniture renders
**What it is:** retrain E's network with page furniture drawn on its training pages and labelled as nobody's: a footer line under the last system ("Edition Peters. 6990.", "A.C. 36703", "Stich und Druck …"), a page number or running header over the first system, both 2.5–9 interlines from the staff (the dev distances are 3.4–8.5), and a dark margin line beside the music, whole or broken. Text uses OpenCV's built-in Hershey fonts, so nothing depends on font files. Furniture is placed only on clear paper half an interline from any ink, so no system's mark is touched and every label stays exact.

**How it works in practice:**

```
training page (render + per-pixel owner) ──► with chance P: footer / page number or header / margin line, each 1/2
   ──► drawn on clear paper, owner = nobody (weight 1, target 0); page grown with paper if it falls off
   ──► window around a system ──► scan-like degradation ──► train as today
```

![furniture on a training page](crop_sr_furniture_pedal_png/train_furniture_000003.png)
*Training page 000003, as rendered (left) and with furniture (right, orange: nobody's): a footer "17952" under the last system and a header word over the first. No margin line was drawn on this draw.*

On Czerny p023 the network has now seen text 3–9 interlines under a last system, labelled nobody's; Verovio's pages have none there. Expected: p for the footer drops below 0.5, E's search stops above it, and the edge comes out clean. On Heller p021 it has seen dark margin lines beside the music. Where it may fail: the network may also learn "text far under the last system is nobody's" and give away the system's own tempo text or Ped. row there, which is the requirement. The census shows own ink reaching up to 9–12 interlines from the staff on page-edge sides (Q7).

**Solves:** 3.4 partly to fully; the pilot is Q3.

**Evidence it's right:** the fine-tune cleans 3.4 edges that a control fine-tune (same pages, steps, schedule) does not, with own ink kept.

**Evidence it's wrong:** it cleans no more than the control, or own kept falls on first and last systems.

### 2.2 Edge-line rule
**What it is:** inference only. A gap mark that is a tall, thin vertical line (at least 5 interlines high, at most 1.5 wide, four times taller than wide) and lies wholly left or right of the system's staff lines is the scan's page edge, nobody's. It joins E's existing border test (marks touching the image's side, or over 40 interlines wide), and like it, it is only a geometric check.

**How it works in practice:** on Heller p021 system 0 top, the staff lines end at column 2,369 and the edge line runs at 2,615–2,635, 15.7 interlines tall and 1 wide: nobody's. E's search starts at the old row, so the rule needs the 3.1/3.2 review's give-back to move the row back in. With give-back the row comes down from row 12 to 341, but the network still owns part of the title "9e ÉTUDE", so 4,915 px of foreign ink stay; the edge is cleaned only where the line was the last owned foreign mark (5 edges, Q5).

**Solves:** the 10 edge-line edges at most, and only where nothing else foreign is owned.

**Evidence it's right:** it cleans edges and matches no own mark on the census.

**Evidence it's wrong:** it matches own marks, or cleans nothing beyond give-back.

### 2.3 Give back (the 3.1/3.2 review's rule, unchanged)
**What it is:** after E's search, move each row inward past ink the network is sure is not the system's (p < 0.005), marks hanging from the neighbour, and marks at the page's side edge. Listed here because it is being recommended anyway and changes which 3.4 edges a network fix can clean.

**How it works in practice:** on Czerny p023 the footer is at p 0.98, so give-back keeps it: no change. On Heller p021 the edge line is at 0.56: no change.

**Solves:** 3.4 not at all with today's network (it never passes a mark at p ≥ τ); it decides how much of a network fix turns into clean edges (Q6).

### 2.4 Position rule
**What it is:** inference only. On a page's first and last systems, ink more than some distance past the staff (say 3.5 interlines) is furniture.

**How it works in practice:** on Czerny p023 the footer starts 4.7 interlines under the staff: given back. On a last system whose own Ped. row or "rit." sits 5 interlines down, that ink would be given back too and cut.

**Solves:** 3.4 fully if own ink never lies that far out on page-edge sides.

**Evidence it's right / wrong:** whether own ink and furniture overlap in distance from the staff on the census (Q7). The project's rule is that deterministic rules must be certainly true.

### 2.5 Live with it
**What it is:** leave 3.4 alone. The crop then holds a footer line or page number, which the reader may or may not read as notes.

**Evidence it's right:** the reader ignores the furniture (OMR-NED unchanged when it is removed), and every fix costs own ink.

## 3. Key questions

| # | Question | How to answer | Decides between |
|---|---|---|---|
| Q1 | Why does the network own footers? Is it the footer's distance to the system, the system's own ink nearby, or its shape? (The Problem Review did not edit footers.) | Edits to Czerny p023 system 5 bottom: move the footer, insert paper, white out the system's own ink, copy the footer to the header position; render reproduction on held-out training pages with a control | 2.1 (what the renders must show) |
| Q2 | Why does the network own the Heller edge lines, and does a geometric rule catch them with certainty? | Edits to Heller p021 system 0 top; render reproduction; every census mark the rule matches, by owner | 2.1, 2.2 |
| Q3 | Pilot: does a furniture fine-tune clean 3.4 edges beyond a control fine-tune, with own ink kept? | E fine-tuned 6,000 steps with `--furniture 0.5`, against the 3.3 agent's control (same pages, steps, schedule); census rows; `crop_edges.py --paired`; per-cause tally | 2.1, 2.5 |
| Q4 | Which kinds does it fix (footers, page numbers, edge lines, stains), and does it pass the render reproduction? | Per-kind tally; Q1's reproduction rerun on the fine-tune | 2.1 vs 2.2 |
| Q5 | What does the edge-line rule clean, with give-back, and with the furniture network? | Rows replayed on each cache | 2.2 |
| Q6 | How much of 3.4 can any ownership fix clean through E's search, and how much needs give-back? | Gold-ownership oracle (the 3.3 agent's `oracle_own.py`): E's search and give-back at τ 0.5 | 2.1 + 2.3, the order of work |
| Q7 | Do own ink and furniture overlap in distance from the staff on page-edge sides? | Every census mark above a first system or below a last one, by owner | 2.4 |
| Q8 | Side effects: own ink kept on first and last systems, other causes | Per-cause tally; newly cut and newly wrong edges against E and the control | 2.1 |
| Q9 | Does the reader read the changed crops as well? | Re-read the systems whose rows change (dpo_control, beam 4); paired OMR-NED | 2.1 (guardrail) |

## 4. Answers

How the answers were measured:

- Every network is replayed on the census with the 3.3/3.5 agent's tools: `crop_ownership/cache_own.py` (one pass, each census mark's probability for both its systems; CPU) and `variants_own.py` (E's search, and the 3.1/3.2 review's give-back at τ from 0.005 to 0.5). On E's own cache the replay reproduces `rows_learned.json` on all 768 census systems. `crop_ownership/tally.py` gives each of E's 408 wrong edges its Problem Review cause and content kind.
- All fine-tunes start from E and run 6,000 steps at batch 16, lr 5e-4, on the same 11,984 pages, exactly as the 3.3/3.5 agent's control and squeeze arms. As that agent does, every arm is compared at its last checkpoint (`last.pt`): the "best" checkpoint is picked on a synthetic validation that does not see the dev failures (the control's best was step 1,000). One run per arm, so seed noise is not measured.
- Arms used here: **control** (no augmentation; the 3.3 agent's), **furniture** (`--furniture 0.5`), **combined** (`--squeeze 0.5 --pull-pedal --furniture 0.5`, the one-retrain option; see the 3.6 review for the pull).
- Paired scores: `crop_edges.py --paired`, 1,000 page draws, in `crop_furniture_pedal/metrics_*.txt`.

### Q1. Why does the network own footers?
**Answer:** distance from the last system, and nothing else that was tried. Below the last system, Verovio's pages never have ink that is not the system's, so the network gives the system everything there out to about 7–8 interlines from the staff. Moving the footer 4 interlines further away makes it nobody's; the system's own ink nearby does not matter.

**Data:** edits to Czerny Op. 821 p023, system 5's bottom edge ("Edition Peters" and "6991", 19 marks, top 4.7 interlines under the bass staff; `sr34/edits34.py`, CPU, E):

| Edit | Mean p | Marks owned |
|---|---|---|
| As printed | 0.98 | 19 of 19 |
| Footer moved 1 il up / 1 il down / 2 il down | 0.98 / 0.98 / 0.92 | 19 / 19 / 19 |
| 2 il of paper inserted above the footer | 0.92 | 19 |
| 4 il of paper inserted above the footer | 0.09 | 0 |
| 8 il of paper inserted above the footer | 0.001 | 0 |
| The system's own ink under its staff whited out | 0.97 | 19 |
| Footer copied over system 0 at the same distance (a header's place) | 0.36 | 5 |
| Footer whited out | – | edge clean |

Training data (`sr34/furn_counts.py`, every 6th of the 11,984 training pages, 1,998 pages): ink of nobody's under the last system on **0** pages; over the first system on 258 pages (13%), 3.3–9.0 interlines above the top line (5th–95th percentile). The last system's own ink reaches 2.1 interlines below its staff at the median and 7.0 at the 95th percentile.

Render reproduction on held-out training pages (the last 300, never trained on; `sr34/repro_furn.py`; Hershey text "Edition Peters. 6990." drawn under the last system and centred):

| Placement | E | control fine-tune |
|---|---|---|
| Footer 5.6 il under the staff (dev median) | 19 of 19 owned | 19 of 19 |
| Footer 3.8 il under (dev nearest) | 18 of 18 | 18 of 18 |
| Footer 12 il under (control) | 1 of 20 | 1 of 20 |
| Same text as a header 5.6 il over the first system | 11 of 15 | 13 of 15 |
| Bold "55" 4.3 il under / over | 19 of 19 / 16 of 17 | 19 / 16 |

**Examples:** Czerny p023 system 5 bottom (figure in Q4).

**What it means:** the footer half of 3.4 is the same training-data gap as the rest of the "ownership by distance" group, at the page edge: furniture renders (2.1) must put nobody's ink 3–9 interlines under the last system. It also shows the header half is not safe either: training has headers, but the network still owns text at 5.6 interlines over a first system 11 times in 15.

**Confidence:** high for footers (edits, render reproduction with a far control, training counts). The render text is drawn by the same generator the furniture training uses, so Q4's render result after that training is optimistic; the census is the real test.

### Q2. Why does the network own the Heller edge lines, and does a geometric rule catch them with certainty?
**Answer:** not traced to a cause. Whiting the line out cleans the edge, but drawn lines did not reproduce the failure on renders. A geometric rule (tall, thin, vertical, outside the staff lines) matches no own mark on the census, but it is not certainly true: own thin marks reach 4.3 interlines tall against its 5-interline limit, and finding the staff lines' horizontal extent on scans is unreliable.

**Data:** Heller Op. 45 p021 system 0 top (`sr34/edits34_heller.py`): the line (rows 276–580, columns 2,615–2,635, 15.7 × 1.0 interlines; staff lines end at column 2,369) has p 0.56. Whiting out the page number and title leaves it at 0.56. Whiting out the line moves the row from 12 to 484 (13 px of foreign ink left, a 3.1 remainder). Extending the line to the image's edge, so E's border test drops it, still leaves 389 px.

Renders: a dark line 2 interlines right or left of the staves, drawn the full page height: 0 of 16 / 0 of 14 owned by any system, under E and under the control. The real lines are short, grey-to-black, uneven pieces close to the title and page number; what makes the network own them is not known.

Census check of the rule (`crop_furniture_pedal/edge_line.py --census`): 33 matches, all furniture, 0 own, 0 neighbour. But marks at least 3 interlines tall and thin include 30 own stems, up to 4.3 interlines; and on some Czerny pages the staff-line extent found is far too short (one system's lines found ending at column 1,544 of 2,256), so "outside the staff" is not reliable either.

**What it means:** 2.2 is not certainly true, so by the project's rule it is not a candidate as a deterministic rule (its measured value is in Q5, for the user's judgement). 2.1's margin lines, as drawn, are not what the network fails on.

**Confidence:** medium. One page edited; the reproduction failed to reproduce.

### Q3. Pilot: does a furniture fine-tune clean 3.4 edges beyond the control?
**Answer:** yes, but alone it costs own ink. The furniture fine-tune cleans 8 of the 53 edges (the control 1). Spec 5 clean +1.6 [+0.8, +2.5] against the control, but own kept −0.9 [−1.7, −0.2]. Combined with the squeeze and the Ped. pull in one fine-tune, it cleans 14 of the 53, Spec 5 clean +2.4 [+1.3, +3.7], and own kept does not fall (+0.3 [−0.5, +1.1]).

**Data** (paired against the control fine-tune; `metrics_furniture_vs_control.txt`, `metrics_combined_vs_control.txt`):

| Arm | 3.4 cleaned | 3.4 edges with an owned foreign mark | Owned 3.4 marks (of 502) | Polish clean Δ | Spec 5 clean Δ | Polish own kept Δ | Spec 5 own kept Δ |
|---|---|---|---|---|---|---|---|
| E | – | 53 | 419 | | | | |
| control | 1 | 51 | 419 | | | | |
| furniture | 8 | 32 | 151 | +0.6 [−0.4, +1.9] | +1.6 [+0.8, +2.5] | −0.4 [−1.0, 0.0] | **−0.9 [−1.7, −0.2]** |
| furniture (step 2,000) | 13 | 29 | 93 | +1.0 [−0.2, +2.5] | +1.6 [+0.9, +2.4] | −0.4 [−1.0, 0.0] | −0.3 [−1.0, +0.4] |
| **combined** | **14** | **23** | **99** | +1.7 [0.0, +3.5] | **+2.4 [+1.3, +3.7]** | −0.2 [−0.6, 0.0] | +0.3 [−0.5, +1.1] |

Against E itself, the combined arm: Spec 5 clean +2.6 [+1.5, +3.6], Polish +1.9 [+0.2, +3.6]; own kept −0.2 [−1.2, +0.8] and −0.4 [−1.1, 0.0].

**Where the furniture arm's own ink goes:** it cuts own ink on 12 edges the control keeps. None is a page-edge text case; they are mid-page: the upper system's own Ped. rows (Op. 30 p006 s6 bottom, p 0.03–0.24), slurs and ties (Op. 102 p003 s5, Op. 30 p006 s7), accents, and one Czerny "Allegro vivace" at step 2,000. The network learned to give away more far-off text and lines everywhere, not only at the page edge. In the combined arm, where the squeeze and the pull show own marks near the neighbour labelled own, those cuts are gone (combined: 43 own-cut edges, control 45, furniture 56, E 39).

**What it means:** 2.1 works on ownership (owned 3.4 marks 419 → 99 to 151), but only as part of the combined retrain; alone it breaks the requirement. One seed per arm: that the combined arm's own kept is fine may be partly luck, which the full retrain must confirm.

**Confidence:** medium-high for the ownership gain, medium for the own-ink conclusion (one seed per arm; the control itself cuts 9 more edges than E, the fine-tune drift the 3.3 review describes).

### Q4. Which kinds does it fix, and does it pass the render reproduction?
**Answer:** footers mostly; page numbers and edge lines little. On renders, footers go from 19 of 19 owned to 0 of 19; page numbers over the first system stay owned (13 of 17).

**Data:** cleaned 3.4 edges by kind:

| Kind (edges) | furniture | combined | combined + give-back | gold-owner ceiling, E's search / with give-back (Q6) |
|---|---|---|---|---|
| Footers (24) | 4 | 8 | 8 | 19 / 24 |
| Page numbers (10) | 2 | 3 | 3 | 7 / 10 |
| Edge lines (10) | 1 | 1 | 5 | 1 / 10 |
| Headers (3) | 0 | 0 | 0 | 1 / 3 |
| Stains, other (6) | 1 | 2 | 2 | 5 / 6 |
| **All (53)** | **8** | **14** | **18** | **33 / 53** |

Footers left: 17 of 24 still hold at least one owned mark under the furniture arm, usually a single digit. On Czerny p023 every letter of "Edition Peters" drops to 0.05–0.15 and "699" to 0.10–0.23, but the final "1" of "6991" stays at 0.83, and that one mark keeps the row under the footer.

![Czerny p023](crop_sr_furniture_pedal_png/fig_3_4_czerny_p023_s5_bottom.png)
*Czerny p023, system 5's bottom edge, under E, the control and the furniture fine-tune (colour: p for system 5, red owned, blue not; green: tight row; dashes: crop row). The furniture network gives the footer away except the final "1", and the row still stops under the footer.*

![Czerny p055](crop_sr_furniture_pedal_png/fig_3_4_czerny_p055_s0_top.png)
*Czerny p055, system 0's top edge: the page number "55" is given back by the furniture network and the edge is clean (row 80 → 123, tight row 124).*

![Heller p021](crop_sr_furniture_pedal_png/fig_3_4_heller45_p021_s0_top.png)
*Heller Op. 45 p021, system 0's top edge. Under E the row climbs to the page top; under the control and the furniture network the edge line is no longer taken in whole, but the old row's 389 px remain. With give-back as well, the furniture network's edge is clean (row 485 = tight row).*

Renders (held-out pages, Q1's set-up), furniture arm: footer 5.6 il 0 of 19, 3.8 il 3 of 18, 12 il 0 of 20; header over the first system 1 of 15; bold "55" under the last system 6 of 19, over the first system 13 of 17.

**What it means:** footers are learned; page numbers need more or nearer examples (the augmentation draws one only on 0.5 × 0.5 × 0.7 ≈ 18% of furniture pages, 2.5–9 interlines out, and single bold digits look like fingering); edge lines are not learned from the drawn lines, and are cleaned only with give-back.

**Confidence:** medium. Q1's caveat applies to the render numbers.

### Q5. What does the edge-line rule clean?
**Answer:** with give-back, 13 more edges than give-back alone on E's network (5 of them 3.4 edge lines), 6 more on the combined network; no own ink lost on either.

**Data** (`rows_line_E`, `rows_line_combined`; `metrics_line.txt`):

| | Cleaned edges (all causes) | of them 3.4 | Newly own-cut | Spec 5 clean Δ |
|---|---|---|---|---|
| Give-back τ 0.005 (E) | 52 | 0 | 0 | |
| + edge-line rule (E) | 65 | 5 | 0 | +1.2 [+0.2, +2.7] against give-back |
| Combined + give-back | 111 | 18 | 14 | |
| Combined + give-back + edge-line rule | 117 | 20 | 14 | |

Alone, with E's search, the rule cleans nothing: those rows start at the old row, which already lies past the title (3.1).

**What it means:** a small, measured gain, but the rule is not certain (Q2). Listed for the user's call; not recommended under the project's rule.

**Confidence:** high for the counts.

### Q6. How much of 3.4 can any ownership fix clean through E's search, and how much needs give-back?
**Answer:** with gold owners, E's search cleans 33 of the 53; give-back at τ 0.5 cleans all 53. So the furniture retrain alone can reach at most 33, and give-back is needed for the rest: the old row already lies past the furniture (start excess) or the least-ink row lands past it.

**Data:** the 3.3 agent's `oracle_own.py` on E's cache, tallied (`rows_oracle`): oracle E 33 of 53 (footers 19, page numbers 7, stains 4, header 1, edge line 1, other 1); oracle give-back 53 of 53, with 1 newly own-cut edge on each set over all causes. It uses gold, so it is a ceiling.

**What it means:** the furniture retrain and give-back are complementary, as for 3.3. With today's give-back threshold (τ 0.005) the combined network turns 14 cleaned edges into 18.

**Confidence:** high (gold ceiling).

### Q7. Do own ink and furniture overlap in distance from the staff on page-edge sides?
**Answer:** yes, widely. On the census, own marks above a first system reach 9.7 interlines from the staff (99th percentile 8.5) and below a last system 11.7 (99th percentile 7.2), while furniture starts as near as 0.2 interlines (5th percentile 2.8 above, 2.9 below). 2,416 own marks above first systems and 1,319 below last ones lie further out than the nearest 5% of furniture.

**Data:** every census mark of the 278 page-edge gaps by reviewed owner (`sr34/edge_side_reach.py`). The farthest own marks: 31761040752289 p204 system 0's tempo text 9.6 interlines up; Woodland Sketches p045 system 4's Ped. 11.7 interlines down.

**What it means:** a position rule (2.4) cannot be certainly true; it is ruled out.

**Confidence:** high.

### Q8. Side effects: own ink kept, other causes
**Answer:** the furniture arm alone cuts own ink mid-page (Q3). The combined arm does not, and it also cleans 3.3, 3.5 and 3.6 edges (from its squeeze and pull). Against the control, it spoils fewer clean edges than the control spoils against E.

**Data** (`tally.py` against E's rows):

| Arm | Cleaned (all causes) | Newly wrong (P / V) | Newly own-cut (P / V) |
|---|---|---|---|
| control | 16 | 3 / 10 | 1 / 8 |
| furniture | 29 (3.3 14, 3.4 8, 3.6 7) | 2 / 4 | 3 / 14 |
| combined | 42 (3.3 16, 3.4 14, 3.5 3, 3.6 8) | 3 / 3 | 2 / 10 |
| combined + give-back τ 0.005 | 111 | 3 / 4 | 2 / 12 |

Synthetic validation (edges within 1 il) at step 6,000: control 0.977, furniture 0.985, combined 0.985 (E 0.987).

**What it means:** furniture belongs in the combined retrain, not on its own. Every fine-tune, the control included, cuts own ink on about 9–12 edges E keeps; the 3.3 review traces this to fine-tune drift and recommends a full retrain from scratch, which must show own kept not falling.

**Confidence:** medium (one seed per arm).

### Q9. Does the reader read the changed crops as well?
**Answer:** yes, as far as one re-read can show. The combined fine-tune with give-back at τ 0.005 changes 180 systems on the census pages; re-read under both croppings, OMR-NED is flat to slightly better: pooled −0.025 [−0.074, +0.025].

**Data** (`crop_furniture_pedal/run_reads.sh`, the 3.1 review's `reread_rows.py`: dpo_control average_001500, beam 4, both crop heights, the better kept by bar fill; scored with Voicing, whole-page alignment, slurs by note and print fixes; 5,000 page draws; log `reads.log`):

| | Polish (49 pages) | Spec 5 (90 pages) | Pooled (139) |
|---|---|---|---|
| combined + give-back τ 0.005, minus E | 2.735 → 2.723, −0.012 [−0.056, +0.027]; 9 better, 7 worse | 3.853 → 3.821, −0.032 [−0.108, +0.042]; 21 better, 22 worse | −0.025 [−0.074, +0.025] |

Best pages: Heller Op. 45 p019 (−1.96) and p021 (−0.63), where the Lemoine edge line, title and page number leave the crop; Czerny p046 (−0.61, a footer page). Worst: BSG 7_1NOR p008 (+1.97; also the worst page of the 3.1 review's give-back re-read, so likely give-back's or read noise, not traced), 31761040752289 p195 (+0.93), BSG 8NOR p016 (+0.36), Czerny p067 (+0.29) and p009 (+0.25).

**What it means:** the reader does not block the recommended retrain. The fine-tune read here is not the model to adopt; the full retrain needs its own re-read.

**Confidence:** as the CIs show; one read per side, and earlier re-reads of unchanged crops reproduced 250 of 292 readings, so single-page swings of ±1 are within read noise.

## 5. Recommended solution

| Solution | Q1 cause | Q2 edge lines | Q3 pilot | Q4 kinds | Q5 rule | Q6 ceiling | Q7 overlap | Q8 side effects | Q9 reader |
|---|---|---|---|---|---|---|---|---|---|
| 2.1 Furniture renders | **supports:** footers are owned by distance, and training has none under a last system | weakens: drawn lines do not reproduce | **supports in the combined retrain** (14 of 53, Spec 5 +2.4 [+1.3, +3.7], own kept unchanged); **rules out alone** (own kept −0.9 [−1.7, −0.2]) | supports for footers; weak for page numbers, edge lines | neutral | supports: 33 of 53 reachable through E's search | neutral | supports only combined | supports (combined + give-back): pooled −0.025 [−0.074, +0.025] |
| 2.2 Edge-line rule | neutral | **rules out as a deterministic rule:** not certainly true | neutral | neutral | small gain: +5 3.4 edges with give-back, 0 own lost | neutral | neutral | neutral | not measured |
| 2.3 Give back | neutral | neutral | neutral | turns 14 into 18 (edge lines 1 → 5) | neutral | **supports:** the other 20 of 53 need it | neutral | neutral | measured by the 3.1 review: flat |
| 2.4 Position rule | neutral | neutral | neutral | neutral | neutral | neutral | **rules out:** own ink reaches 9–12 il out, furniture starts at 0.2 | neutral | – |
| 2.5 Live with it | weakens | neutral | rules out: a measured gain exists | neutral | neutral | neutral | neutral | neutral | neutral: the reader gains slightly when the furniture goes (Q9) |

**Coverage:**

| Subproblem | Furniture renders, in the combined retrain | Give-back (3.1/3.2 review), after it |
|---|---|---|
| 3.4 footers (24) | 8 cleaned (17 still hold an owned digit) | +0 |
| 3.4 page numbers (10) | 3 | +0 |
| 3.4 edge lines (10) | 1 | +4 |
| 3.4 headers (3) | 0 | 0: not covered; the header part of the augmentation (1 in 15 owned on renders afterwards) has not reached the 3 dev headers |
| 3.4 stains, other (6) | 2 | 0 |
| 3.3, 3.5, 3.6 | through the squeeze and the pull in the same retrain (their reviews) | |

**Recommendation:** add `--furniture 0.5` to the single ownership retrain the 3.3/3.5 and 3.6 reviews recommend (gap squeeze, fingering class moves, Ped. class move, page furniture; a full run from scratch with the adopted recipe, not tonight's fine-tunes), never on its own; keep the 3.1/3.2 review's give-back after it. The order is the 3.1 review's: give-back can go in first; the retrain needs its own census run, own-kept check and reader re-read.

**Why:**

1. Footers are owned because nothing under a last system is ever foreign in training (Q1), so the network must see such ink; no geometric rule can separate furniture from own ink by position (Q7).
2. Furniture renders make the network give footers and page numbers away: owned 3.4 marks fall from 419 to 99–151 of 502 (Q3).
3. Alone, the furniture fine-tune cuts own ink mid-page (Spec 5 own kept −0.9 [−1.7, −0.2], Q3, Q8). In one retrain with the squeeze and the Ped. pull, which show own marks far out still labelled own, it cleans more (14) with own kept unchanged (Q3). So it goes in that retrain, not by itself.
4. Give-back is needed for the edges E's search cannot clean even with perfect owners (20 of 53, Q6); with it the combined network cleans 18 (Q4).
5. Judgement call: the combined arm's own-ink result rests on one seed per arm; the full retrain's census run settles it (the same caveat as the 3.3 review's).

**Why the others lost:**

- 2.2 Edge-line rule: not certainly true (Q2); its gain is 5 edges (Q5). The user may want it anyway; it is behind no flag yet.
- 2.3 Give back alone: cleans no 3.4 edge with today's network (Q4, Q6); kept as the partner.
- 2.4 Position rule: own ink and furniture overlap in distance (Q7).
- 2.5 Live with it: a measured gain exists (Q3).

**What would change the decision:**

- If the full retrain's own kept falls with a CI excluding 0 and the cuts trace to furniture (as in the furniture-only arm), furniture comes out of the retrain and 3.4 waits for a narrower augmentation (footers only, or furniture only beside the page's first and last systems' outer side).
- If the reader re-read (Q9) is worse pooled, adoption waits.
- If page numbers matter to the user more than their 10 edges, the next step is a page-number-heavy variant (more and nearer bold digits) and the 2.2 rule for edge lines.

## 6. Metrics

**Expected change** (wrong edges; each wrong edge has one cause, so nothing is counted twice):

- **Furniture in the combined retrain, with give-back at τ 0.005:** 3.4 from 53 to about 35 (18 cleaned in the pilot). Range 35–45: 45 if the retrain gains only what the furniture-alone arm with give-back did (12, which also lost own ink), 35 if it matches the combined pilot. Foreign ink: the combined pilot's 3.4 edges' il² is not separately summed; across all edges the combined + give-back arm takes Spec 5 foreign ink from 1.28 to 0.60 il² per edge.
- **Whole combined retrain + give-back** (all causes, from the pilot against E): 408 → about 304 wrong edges (111 cleaned, 7 spoiled: 408 − 111 + 7); Spec 5 clean 67.4 → 76.1 (+8.7 [+5.8, +12.3]); Polish 86.8 → 89.3 (+2.5 [+0.6, +4.6]); own kept −0.4 [−1.5, +0.6] and −0.4 [−1.1, 0.0] (fine-tune drift; the full retrain must show 0). These numbers count 3.3, 3.5 and 3.6 too; the 3.3 and 3.6 reviews report the same run.
- **Ceiling** (gold owners + give-back at τ 0.5): 3.4 to 0.

**Guardrails:**

| Metric or test | Current (E) | Regression if |
|---|---|---|
| Own ink kept, Polish / Spec 5 | 98.5 / 97.0 | any fall whose paired CI excludes 0; any newly cut own Ped., slur or tempo text on review |
| Own ink on first and last systems' outer edges | E's | any newly cut tempo heading or Ped. row there |
| Takes foreign, foreign il² per edge | 11.7 / 29.6; 0.47 / 1.28 | a rise |
| Footer render reproduction (held-out) | 19 of 19 owned | above 3 of 19 |
| Synthetic validation, edges within 1 il | 0.987 | below 0.975 |
| OMR-NED, paired, changed systems re-read | E's reads | pooled CI excludes 0 on the worse side |

## 7. Decision
No decision recorded yet.

## Updates
- 2026-12-02 11:50 ET: Both phases written overnight, unreviewed. Recommendation: page furniture renders inside the one ownership retrain (squeeze + class moves + furniture), never alone, with give-back after it. Pilot: combined fine-tune cleans 14 of 53 (18 with give-back), own kept unchanged; furniture alone cuts own ink (Spec 5 −0.9 [−1.7, −0.2]). Footers traced to distance; edge lines not reproduced; position rule ruled out; edge-line rule not certain.
