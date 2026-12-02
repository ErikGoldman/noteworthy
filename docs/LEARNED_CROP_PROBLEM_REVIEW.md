Problem Review: the learned crop E still crops 27% of edges wrong
Dec 1, 2026 · @Erik
1. Problem
The learned system crop E, adopted on 2026-12-01, still crops 408 of the 1,536 census edges wrong: 13.2% on Polish dev and 32.6% on Spec 5 either leave out some of the system's own ink or take in foreign ink the crop could have left out.
E replaced the emptiest-row crop because that crop cut the system's own ink on 15–20% of edges (System crops cut off the system's own ink). E keeps own ink on 98.5% / 97.0% of edges, but takes foreign ink on 11.7% / 29.6%, about twice as often as the old crop. The user asked for this review to work on E as a whole (Solution Review: system crops, section 5; Retrospective: learned crop E adopted). The reader is judged by OMR-NED, but here crop correctness is the metric; OMR-NED is a guardrail.
2. Measurement
• Metric: wrong edges, the share of crop edges that are not clean (an edge is clean when it cuts none of the system's own ink and takes no foreign ink past the tight row, its outermost own-ink row). Beside it: own ink kept (the requirement), takes foreign, and foreign ink in interline² per edge.
• Current (E): Polish 63 of 478 edges wrong (clean 86.8% [82.5, 91.6]); Spec 5 345 of 1,058 (clean 67.4% [61.8, 73.1]). Own ink kept 98.5% / 97.0%; takes foreign 11.7% / 29.6%; foreign 0.47 / 1.28 il² per edge.
• Baseline (the old emptiest-row crop): clean 81.0% / 65.7%; own kept 85.1% / 80.5%; takes foreign 4.2% / 14.8%. Target: 100% clean on edges where a clean row exists.
• Source: the crop-edge census, eval/crop_edges_gold.jsonl (1,536 edges, 139 piano pages: 49 Polish dev, 90 Spec 5; every mark owner reviewed by eye), scored by eval/crop_edges.py with 95% page-bootstrap intervals. E's rows from eval/dev_crop_rows.py learned (identical to the archived E rows, CPU and GPU). 9 marks held for the user's ruling (Polish 056 "rechte", Polish 077's accents) are unscored.
• How causes were found: for each wrong edge, pr/mechanism.py replays E on the page and records the network's mean own-probability for every census mark involved, which marks it skips as borders or as too small, and the row E started from; each edge then gets one mechanism (own ink cut first, then how foreign ink came in). A labeller read every edge's marked-up picture for what the ink is (pr/content_labels.jsonl). Files under runs/analysis_2026-12-01/crop_adopt/.
3. Root causes
Every wrong edge has one cause below (own ink cut first, then how the foreign ink came in), so the counts add up to the 408 wrong edges. Two causes are in E's row search, which the network does not touch (3.1, 3.2); four are the network giving a mark to the wrong owner (3.3–3.6). Foreign ink is also given in interline² (il²) summed over the edges, since a whole Ped. row and a one-pixel sliver both count as one edge.
#
Cause
Wrong edges (Polish / Spec 5)
Share of 408
Foreign ink taken, il²
3.1
Rows never move inward
147 (18 / 129)
36%
211
3.2
Least-ink row lands past interleaved ink
83 (12 / 71)
20%
359
3.3
Neighbour's notes, slurs and text given to the system
57 (10 / 47)
14%
461
3.4
Page furniture and scan borders given to the system
53 (7 / 46)
13%
216
3.5
Own fingering and dots given to the neighbour
38 (6 / 32)
9%
(own ink cut)
3.6
Upper system's Ped. row given to the lower system
29 (7 / 22)
7%
334
–
Unattributed
1 (1 / 0)
0.2%
0
3.1 Rows never move inward
Contribution: 147 of 408 wrong edges (36%; Polish 18, Spec 5 129), 211 il². Measured per edge: E's row is the old crop's row, which already took foreign ink past the tight row.
What it is: E starts each row where the old emptiest-row crop put it and only ever moves it outward. When the old row already sits past the system's outermost own ink, the foreign ink between them stays in the crop. When it happens: wherever the emptiest row within 7 interlines, aimed at the middle of the gap, lies beyond the system's own ink and some foreign ink. By content (each edge's picture read by eye): scan borders 50 (the dark bands of the two BSG books), page footers and numbers 30 ("Edition Peters", plate numbers), the neighbour's notes, slurs and fingering 43, stains 10, other 14. 67 of the 147 also hold a foreign mark the network gives the system (3.3, 3.4), so moving the start alone would not clean those. Why it happens: a design choice: the old row was kept as a floor so that E could only ever add ink.
Why are we sure this is a problem? Confidence: high for the mechanism, medium for the size of a fix.
• Ablation (pr/whatif.py, network unchanged): starting the search at the staff side of the gap instead of the old row. Spec 5 takes foreign −2.4 points [−3.4, −1.4] and clean +2.2 [+1.1, +3.3]; Polish takes foreign −2.5 [−4.1, −1.2], clean +0.6 [−1.3, +2.6].
• The floor also protects own ink: the same ablation loses own ink on Polish (−1.9 points [−3.1, −1.0]; Spec 5 −0.2). The old row shelters own marks E does not see: ones under a quarter interline across, and ones within a quarter interline of the staff line, outside E's gap.
• Root, not symptom: the next "why" is that E's search can only take ink in. A search that can also give rows back needs E to see every own mark, including dots near the staff.
Examples: Czerny Op. 821 p009 system 6 bottom ("Edition Peters" and plate 6990, kept from the old row); BSG 8NOR p016 system 0 top (the scan's dark band at the left edge).
3.2 Least-ink row lands past interleaved ink
Contribution: 83 wrong edges (20%; Polish 12, Spec 5 71), 359 il². Measured per edge: E moved the row, but none of the foreign marks it took in is one the network gave the system.
What it is: after taking in the system's marks, E puts the row at the least-ink row between the farthest such mark and the neighbour, nearest the mark. Rows just past the mark often cross the neighbour's notes and slurs, so the least-ink row is further out, past whole foreign marks. The search counts ink a row crosses, not foreign ink it takes in. When it happens: in tight, interleaved gaps (most of these edges are "overlapping" in the census): the neighbour's beams and slurs reach past the middle of the gap. By content: neighbour's notes and beams 25, slurs 19, page header and number 11, tempo text 4, other 24. Why it happens: a design choice inherited from the emptiest-row crop: cutting through ink looked worse than taking it whole.
Why are we sure this is a problem? Confidence: high.
• Ablation: stopping at the first row past the farthest mark the system needs. Spec 5 takes foreign −6.7 points [−9.0, −4.6], foreign ink −0.53 il² per edge, clean +5.5 [+3.5, +7.5]; Polish takes foreign −2.3 [−4.0, −0.8], clean +1.7 [−0.2, +3.5].
• The same cost as 3.1: own ink kept falls 1.2 points on Spec 5 [−1.9, −0.6] and 0.6 on Polish, because the least-ink row also shelters small own marks just past the last kept one.
• Root, not symptom: the next "why" is the search's cost, ink crossed; it has no term for foreign ink taken.
Examples: Mendelssohn Op. 102 p002 system 2 bottom (picture): the row drops 2.4 interlines into the lower system's beamed figures (53.9 il², the largest single edge); Czerny p064 system 0 top (above the page number "64").
 
Op. 102 p002, system 2's bottom edge. Green: the tight row. Grey: the old row. Blue: E's row, the least-ink row past the system's last mark, 2.4 interlines down. Red: the lower system's beams and slurs it takes in. The network owns none of them.
3.3 Neighbour's notes, slurs and text given to the system
Contribution: 57 wrong edges (14%; Polish 10, Spec 5 47), 461 il², the most foreign ink of any cause. Measured per edge: the network gives the system at least one of the neighbour's marks (mean probability ≥ 0.5), and the row moves past it.
What it is: marks in a gap are owned by distance. The network gives a mark to whichever system's staff, or nearby ink, is closer in interlines, and hardly uses what the mark is or which note it lines up with. The upper system's ledger-line bass chords hanging 3.5 interlines down go to the lower system; a tempo heading halfway between two systems goes to the upper one. When it happens: when a mark sits closer to the neighbour than training ever placed it. By content: the upper system's low notes and beams 27, slurs 13, fingering 8, tempo headings 4, 8va lines 3, other 2. Why it happens: the training renders never show the case. Verovio keeps every mark close to its own staff and at least about 4 interlines from the next system (fingering: 0 of 2,305 sampled pieces nearer the neighbour, the closest 4.1 interlines from it). Most of the dev cases sit 0.7–3.9 interlines from the neighbour.
Why are we sure this is a problem? Confidence: high for notes, medium for tempo headings.
• Edits to the real page (pr/recipe/, CPU): Op. 30 p007 system 4 top, the upper system's detached ledger noteheads 3.6 interlines from their staff and 3.5 from the lower one, have mean probability 0.51–0.52; adding one interline of paper above the lower staff drops it to 0.01 and the edge comes out clean.
• Czerny p059 system 0 bottom, "Allegro vivace" 5.6 interlines below the upper staff and 5.2 above the lower: only its i-dot is owned (0.52), and the row then takes the whole word. Whiting out the i-dot cleans the edge. Moving the heading 1 interline toward the upper system makes the letters 0.86; toward the lower one, 0.05. Whiting out the lower system's 8va lines next to it gives the whole heading to the upper system (0.83): nearby ink tips the balance.
• Renders: for tempo headings moved to the dev distances, 1 of 3 fails the same way; the control fails 0 of 8. A weak reproduction, hence medium confidence there.
• Ruled out: the mark's shape. Pasting "Allegro" over a page number gives 0.10; the deciding edits are all distances.
• Root, not symptom: the next "why" is training data. Distance is enough to label every training mark right, so nothing taught the network to use content or column alignment.
Examples: Op. 30 p007 system 4 top (48.9 il², the upper system's ledger chords taken whole); Czerny p059 system 0 bottom (picture).
 
Czerny p059, system 0's bottom edge. Before: only the i-dot of "Allegro vivace" is owned (orange box, 0.52), and the row takes the whole heading. Whiting out the lower system's 8va lines gives the whole heading to the upper system; moving the heading 1 interline down gives it none. Numbers are each mark's mean probability.
3.4 Page furniture and scan borders given to the system
Contribution: 53 wrong edges (13%; Polish 7, Spec 5 46), 216 il².
What it is: the network gives a page's first or last system the page furniture next to it: plate numbers and "Edition Peters" footers 24, scan border lines 10 (the Heller Lemoine border, which passes E's border test where it breaks into pieces short of the page edge), page numbers 10, headers 3, stains and stamps 6. When it happens: on Spec 5's scanned editions, mostly Czerny Op. 821 (Peters) and Heller Op. 45 (Lemoine). Why it happens: in training, headers and footers are nobody's, and the network learned that well (headers sit a median 1.4 interlines above the first system in training). What tips the dev cases is nearby ink of the system's own plus digit shapes that look like fingering.
Why are we sure this is a problem? Confidence: medium-high for page numbers, medium for footers (not edited).
• Edits: Czerny p055's page number "55" (probability 0.82) sits 2.6 interlines above the end of the system's own 8va bracket. Whiting out the bracket's hook drops it to 0.07; moving the number 1 interline up, to 0.14; moving it over the middle of the system, to 0.03. Adding 2–6 interlines of paper above the page leaves it near 0.8, so the window's edge is not the cause.
• Shape: the word "Allegro" pasted in the number's place gets 0.10; bold digits look like fingering, which is always the system's own in training.
• Not reproduced on renders, and footers were not edited: the footer half of this cause rests on the per-edge data only.
Examples: Czerny p055 system 0 top (picture); Czerny p009 system 6 bottom ("Edition Peters" and "6990", boxed); Heller Op. 45 p021 system 0 top (the right border line and page number, 33.5 il²).
 
Czerny p055, system 0's top edge. The page number "55" (0.82) sits 2.6 interlines above the end of the system's own 8va bracket. With the bracket's hook whited out it drops to 0.07 and the edge is clean.
3.5 Own fingering and dots given to the neighbour
Contribution: 38 wrong edges (9%; Polish 6, Spec 5 32), the only cause that cuts own ink: 39 cut edges in all with the one unattributed. Fingering and staccato dots 18, the system's notes and beams 6, Ped. marks 5, slurs 3, tempo text 3, page numbers 2 (gold counts them as own; see below), expression text 1. Most are on the Czerny pages.
What it is: the same distance rule as 3.3, the other way: the system's own fingering, printed above high ledger notes, sits far from its own staff and just under the neighbour's, so the network gives it away and the row cuts it. When it happens: fingering stacked above notes high over the staff, 0.7–2.9 interlines from the neighbour's staff. Why it happens: fingering is on 2.5% of training pages, and none of 2,305 sampled pieces sits nearer the neighbour's staff (5th percentile 7.4 interlines from it).
Why are we sure this is a problem? Confidence: high.
• Edits: Czerny p064 system 2 top, "5", "4" and a dot 0.7 interlines below the upper staff and 7.9 above their own: probabilities 0.00 / 0.004 / 0.08. Moving them down 3 interlines gives 0.59 / 0.97 / 0.95 and the edge keeps its own ink; inserting 3 interlines of paper under the upper staff gives 0.86 / 0.98 / 0.99. Whiting out the upper system's ledger note beside them changes nothing (0.001 / 0.008 / 0.11).
• Czerny p049: probabilities 0.02–0.06 rise to about 0.97 with 3 interlines of paper inserted.
• Renders: fingering moved to the dev placement is given away in 15 of 15 systems; the control, 0 of 15; with the neighbour 4 interlines away, 0 of 15.
Examples: Czerny p064 system 2 top (picture); Czerny p049 system 1 top.
 
Czerny p064, system 2's top edge. Before: its own "5", "4" and dot, 0.7 interlines under the upper staff, are given away (0.00–0.08) and cut. Moved 3 interlines down, or with 3 interlines of paper inserted under the upper staff, they are kept (0.86–0.99), and the upper system's hanging ledger notes flip to the lower system too.
3.6 Upper system's Ped. row given to the lower system
Contribution: 29 wrong edges (7%; Polish 7, Spec 5 22), 334 il²: few edges, but each takes a whole row of marks.
What it is: the upper system's pedal marks (Ped. and release stars) printed under its bass staff are given to the lower system, whose top row then moves above the whole row. The reverse also happens (Heller Op. 47 p037, its own Ped. given away, in 3.5). When it happens: on Mendelssohn Opp. 30, 67, 85, 102 and some Polish pages, where the Ped. row sits 2.5–3.9 interlines above the next system. Why it happens: pedal marks are on 7.2% of training pages, 80% of them between the system's own two staves; of those below a system, none is under 3 interlines from the next one and the median is 12.9.
Why are we sure this is a problem? Confidence: high.
• Edits: Op. 85 p001 system 4 top, the Ped. row 4.07 interlines below the upper staff and 3.29 above the lower: mean probability 0.53 (14 of 24 marks owned). Moving the row up 1 interline gives 0.02 and a clean edge; down 1 interline, 0.90; inserting 1 interline of paper above the lower staff, 0.10. Whiting out the upper system's notes makes it worse (0.78); whiting out the lower system's staff gives 0.14. Op. 85 p001 systems 2 and 3: 0.15 becomes 0.68 and 0.89 moved 1 interline toward the lower staff, 0.003 away.
• Renders: 14 systems on 8 training pages with the Ped. row moved to the dev placement: the lower system takes it in 12 of 14, the owner loses it in 14 of 14; the control, 0 of 14. Only the own distance raised to 4.07 interlines: 0 of 14. The distance to the neighbour decides.
Examples: Op. 85 p001 system 4 top (picture; 43.5 il²); Op. 102 p002 system 6 top; Polish 096 systems 2 and 4 top.
 
Op. 85 p001, system 4's top edge. Before: 14 of the upper system's 24 Ped. marks are given to the lower system (orange, mean 0.53) and the blue row moves above the whole row. After: the same row moved 1 interline up; nothing is owned and the edge is clean.
Unattributed and possible gold issues
Unattributed: 1 edge. Polish 038 system 3 bottom: the network owns "Da Capo al Fine" (0.99), yet the row cuts 93 pixels of it; the census measures the gap with the lower system's interline and E with the upper's, so the mark may be split differently. Not traced further.
Possible gold issues (8 edges, for the user's ruling, none changed): Polish 069 and 110 system 0 top count the page number as the system's own ink; Op. 85 p001 system 5 top, Heller Op. 47 p038 systems 0 and 1 bottom count a neighbour's mark as own; Czerny p017 system 2 bottom and Heller p020 system 3 bottom count the top of the next system's tempo heading as own; Czerny p067 system 0 bottom's "2"s are fingering over the lower system's notes, labelled the upper's. Check them against "Gold confirmed by you" before any change.
4. Grouping and follow-up
Groups:
• Row search (3.1, 3.2; 230 edges, 56%): E's own code, not the network. The search only adds ink and prefers rows that cross little ink, so it never gives back foreign ink the old row took and steps past interleaved marks. Both were measured by ablation. Both also shelter small own marks E cannot see, so changing either needs E to see dots near the staff first, or it trades foreign ink for cut own ink (up to −1.9 points own kept on Polish).
• Ownership by distance (3.3, 3.5, 3.6 and the page-number half of 3.4; about 160 edges, 39%): one mechanism. The network gives a mark to the nearer system, because the Verovio training pages never put a mark nearer the wrong system. Moving a mark by one interline flips it in every case edited; renders with marks placed as on the dev pages fail the same way (Ped. 12 of 14, fingering 15 of 15) while the controls do not (0 of 14, 0 of 15).
Recommendation: no child Problem Review. Each group's mechanism is shown by ablation or by edits and a render reproduction, and the evidence points at specific changes (a search that can move inward and counts foreign ink; training pages with marks placed near the neighbour). The next step is a Solution Review. The one thinner part, footers and border lines given to the system (about 34 edges of 3.4), was not edited; it can be checked inside that Solution Review rather than in a review of its own.
Updates
• 2026-12-01 16:05 ET: First draft. 408 wrong edges in six causes; row search 56%, ownership by distance about 39%; no child reviews.
