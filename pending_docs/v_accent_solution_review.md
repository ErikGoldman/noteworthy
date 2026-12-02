# Solution Review updates: "Strong accent drawn as V"
https://claude.ai/artifact/LtpzcBa8Tox2rtR89kMYV6 (Problem Review https://claude.ai/artifact/Rw7vg1VAZRvrZaWRJXfFei)

> **Answered overnight 2026-12-02; questions queued by the user; nothing adopted.**

Written 2026-12-02 (US Eastern) by the V-accent agent, because the doc could not be edited. Five pieces:
1. **Section 3 (Key questions):** two new rows, Q8 and Q9. The MARKS.md log names Q1–Q7, so these follow Q7. If
   the doc already has a Q8, renumber both.
2. **Section 4 (Answers):** two new sub-sections, Q8 and Q9, after Q7's.
3. **Section 5 (Recommended solution):** one added paragraph and two option rows.
4. **Section 6 (Metrics):** one sentence.
5. **The tracker row text**, in its own section at the end.

Annotated PNGs are in `pending_docs/v_accent_png/`. Scripts and outputs are in the session scratchpad, folder
`sr_strong_v2/`:
`/tmp/claude-1000/-home-erikg-projects-noteworthy/4f812198-a044-467a-aa6f-b9c88d97d2e9/scratchpad/sr_strong_v2/`.

---

## 1. Section 3: Key questions

**Add two rows after Q7's:**

| # | Question | Why it matters |
|---|---|---|
| Q8 | Why are p041's 12 Vs still missed, even by the v pilot arm? (Your question, 2026-12-01.) | p041 is the page where the pilot gained nothing: 12 of its 13 Vs stay missed. If the cause is not the V's shape, 2.1's builder will not fix it. |
| Q9 | Cause 3.2, the wedge over a dotted stem-down chord, as a cause of its own: why, and does a fine-tune fix it? (Your ruling, 2026-12-01.) | The reader is weak on this shape on renders too, so the gap may be in training, not the print. |

**Add after the table:**

> Q8 and Q9 were added on 2026-12-01 at the user's request and answered overnight on 2026-12-02. Both follow the
> root-cause recipe: edits of the real crop under the learned crop E, an occlusion map, synthetic renders with a
> control, then label counts.

---

## 2. Section 4: Answers. New sub-sections after Q7's

### Q8. Why are p041's 12 Vs still missed, even by the v pilot arm?

*Answered overnight 2026-12-02.*

**Answer:**
- **The page is Heller Op. 45 (Lemoine) p041**, not Op. 46. The Op. 46 pages in scope are 010, 011, 016 and 017.
  - The v arm's in-scope read (beam 4) missed 12 strong accents on Op. 45 p041, all in system 1, bars 1–4.
  - That system prints 13 Vs. The arm wrote one of them, the F4–A4 chord that opens bar 2 in the upper staff.
- **Gold is right on all 13.** Each V sits under a dotted triplet eighth, and gold has `^^` with a staccato on every
  one. Checked against the print: bar 1 notes 7 and 10, and bar 2 notes 1, 7 and 10, on both staves; bar 4 lower
  staff notes 4, 7 and 10.
- **Three causes, 5 + 4 + 3 = 12; unattributed 0.** The causes and their counts come from the v arm under E on the crop
  height seq_pages keeps for this system (2.06).

  | # | Cause | Vs | Test that names it |
  |---|---|---|---|
  | 1 | **The first V gates the rest** (the decoder conditions on its own earlier omissions) | 5 | With gold's earlier marks fed, the arm gives these 0.54–0.90. Fed its own reading, which has no V before them, they fall to 0.00–0.36. |
  | 2 | **A V in a row of dotted notes** | 4 | Even with gold's earlier marks fed these sit at 0.00–0.40. Whiting the other notes' dots (the V notes keep theirs) lifts each one to 0.80–0.89. |
  | 3 | **Bar 4: the B3+G4 chords under the treble staff** | 3 | p ≤ 0.01 in every edit, for every reader; the bar alone ≤ 0.25. Every reader drops or merges some of the bar's 12 chords. Not reproduced on renders. |
  | – | Unattributed | 0 | |

- **Not the cause:** the glyph, its distance from the dot, stem direction, slurs, beams, fingering, the words and
  pedal marks, the crop edge, and the V's place in a long sequence (Data).
- **Dose, yes, for cause 2.** Training's sources put a V under a dotted note in a dotted row 170 times out of 8,679
  V-eligible strong accents (2.0%). The v pilot's crops carry about 275 dotted strong accents out of 4,513. The arm
  learned Verovio's dotted rows from that, but not Lemoine's.

**Data:**
- **Scored sequence.** dpo_control's own beam-4 reading of the system under E. A strong accent is added at each of
  the 13 V notes. Bar 4's lower staff is taken from gold, because every reading drops chords there.
  - All three readers are scored on this one sequence (`p041.py`).
  - Score: teacher-forced log p of the gold strong accent at each V.
- **Readers:** dpo_control, the v arm (`sr_strong_v/out/ft_v`) and the matched control ft_plain.
- **Beam-4 reads under E** (seq_pages, stored layout): dpo_control, v and ft_plain miss 12, 11 and 12 of the 13 Vs.
  - The v arm writes the bar-2 chord.
  - The v arm also drops one bar-4 chord, so ned_costs charges that V as a missing note, not a missing mark.
  - The pilot's own read, under the old crop, missed 12.

Edits (`p041_edits.py`). Each cell gives how many Vs have p > 0.5 (bars 1–2 out of 10, bar 4 out of 3) and the
bars 1–2 median p. Each reader is scored at the crop height seq_pages keeps for it.

| Edit | dpo_control (height 0) | v arm (2.06) | ft_plain (0) |
|---|---|---|---|
| print | 1/10, 0/3 (0.09) | 6/10, 0/3 (0.67) | 1/10, 0/3 (0.04) |
| Vs whited (control) | 0/10, 0/3 (0.01) | 0/10, 0/3 (0.01) | 0/10, 0/3 (0.01) |
| words and pedal marks whited | 1/10, 0/3 (0.07) | 7/10, 0/3 (0.66) | 1/10, 0/3 (0.04) |
| **other notes' dots whited** | **5/10**, 0/3 (0.54) | **10/10**, 0/3 (0.89) | **5/10**, 0/3 (0.52) |
| the V notes' own dots whited | 0/10, 0/3 (0.03) | 2/10, 0/3 (0.13) | 0/10, 0/3 (0.02) |
| each V lowered half an interline (Verovio's gap) | 1/10, 0/3 (0.15) | 6/10, 0/3 (0.77) | 1/10, 0/3 (0.10) |
| Verovio's V pasted in place | 1/10, 0/3 (0.06) | 4/10, 0/3 (0.39) | 1/10, 0/3 (0.03) |

Notes on the edits:
- **Own dots whited** leaves the sequence's staccato on those notes, so its fall partly reflects that mismatch.
- **Other dots whited** also takes the periods off "Ped.". Whiting the words and pedal marks alone does nothing.

**The gate** (`own_prefix.py`), bars 1–2. p at each V, teacher-forced on the reader's own reading (no V written
before it) against the same reading with gold's earlier Vs fed:

| V (staff, bar, note) | s1 b1 #7 | s1 b1 #10 | s1 b2 #1 | s1 b2 #7 | s1 b2 #10 | s2 b1 #7 | s2 b1 #10 | s2 b2 #1 | s2 b2 #7 | s2 b2 #10 |
|---|---|---|---|---|---|---|---|---|---|---|
| v arm, gold's earlier Vs | 0.00 | 0.86 | 0.89 | 0.80 | 0.90 | 0.00 | 0.54 | 0.90 | 0.02 | 0.40 |
| v arm, own reading | 0.00 | 0.01 | 0.53 (written) | 0.21 | 0.13 | 0.00 | 0.00 | 0.36 | 0.00 | 0.00 |
| dpo_control, own reading | 0.02 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |

- ft_plain's own reading matches dpo_control's (≤ 0.02 everywhere).
- The system's first V (s1 b1 #7) is under 0.01 for the v arm even with gold fed. Once it is missed, the later Vs
  collapse.
- **Cause 1** is the five that are readable with gold fed (≥ 0.5) and lost on the reader's own reading: s1 b1 #10,
  s1 b2 #7 and #10, s2 b1 #10, s2 b2 #1.
- **Cause 2** is the four under 0.5 even with gold fed: s1 b1 #7, s2 b1 #7, s2 b2 #7 and #10. Each rises to 0.80–0.89
  when the other dots are whited.

**Occlusion** (`occlusion_fig.py`; patch 1.5 interlines, stride 0.75; v arm and dpo_control at both heights).
- Hiding a V lowers its own p.
- For cause 2's Vs, the patch that helps most lies over the neighbouring heads and dots in the same row, beside the
  V's own column, by +3.5 to +4.8 log p. No patch over text, beams or the crop's edges helps.
- For bar 4, the best patches lie over the bar's G4 heads and beams, by +1.5 to +2.6 log p. Every V there stays
  under 0.1.

**Position and the crop edge** (`p041_splice.py`).
- Bars 1–2 cut out and read as a system of their own (426 tokens instead of 850) give the same p as in the whole
  system: v 0.66, 0.89, 0.90, 0.28, 0.74, 0.03, 0.61, 0.86, 0.00, 0.71.
- Bar 4 alone rises only to 0.00, 0.10 and 0.25.
- E's rows keep every V and the Ped. row inside the crop. The two crop heights give similar p, the v arm 6/10 at 2.06
  and 7/10 at 0.

**Glyph and gap.**
- Lemoine's V is 1.2 interlines wide and 1.5 tall, in thin strokes. Verovio's (Leipzig) is 1.05 × 1.05, heavier.
- Lemoine's V touches its dot or sits 0.3 interline under it. Verovio leaves about half an interline.
- Neither the paste nor the lowering helps (table above).

**Synthetic, step 3** (`synth_v.py`).
- The system's two bars are drawn by training's renderer, 16 seeds, Vs placed below as `v_accents.py` does.
- Score: teacher-forced p > 0.5, and greedy marks written, out of 160 Vs.

| Look | dpo_control | v arm | ft_plain |
|---|---|---|---|
| eighth triplets, every note dotted (p041's look) | 64%, 27 | 87%, 127 | 59%, 30 |
| sixteenth triplets, every note dotted | 54%, 30 | 94%, 150 | 52%, 19 |
| sixteenth triplets, dots only on the V notes (control) | 72%, 121 | 99%, 160 | 72%, 125 |
| sixteenth triplets, no dots | 91%, 96 | 98%, 157 | 90%, 98 |
| eighth triplets, dotted, lower chords B3+G4 (bar 4's ledger chords) | 62%, 36 | 85%, 126 | 48%, 26 |

- For dpo_control and ft_plain the dotted row reproduces: 19–30 of 160 written, against 121–125 when only the V
  notes are dotted.
- The v arm reads Verovio's dotted rows (127–150), so on renders cause 2 is fixed for it. On the print it is not.
- Bar 4's ledger chords on renders read as well as the plain dotted row, so cause 3 does not reproduce.

**Label counts, step 4** (`label_counts.py`, the 857 render scores with strong accents).

| Strong accents that v_accents.py would draw as V | Count |
|---|---|
| all | 8,679 |
| with a staccato | 282 (3.2%) |
| in a dotted row (the note and both neighbours dotted) | 170 (2.0%) |
| eighths with a staccato | 207 |
| sixteenths with a staccato | 10 |
| chords of 2 heads with a staccato | 141 |

**Examples** (`pending_docs/v_accent_png/`):
- `q8_p041_causes.png`: the system under E with each V boxed by cause: 1 gate (orange), 2 dotted row (blue),
  3 bar 4 (red), read (green).
- `q8_dotted_row_edit.png`: lower staff, bars 1–2, before and after the other dots are whited. The v arm's p at
  s2 b1 #7 and s2 b2 #7 goes from 0.00 and 0.02 to 0.80 and 0.83.
- `q8_occlusion_v_bars_1-2.png`, `q8_occlusion_v_bar_4_lower.png`: the v arm's occlusion maps.
- `q8_synthetic_dotted_rows.png`: the three render looks with their counts.

**What it means:**
- 2.1's V renders teach the glyph, and on renders that is enough. p041 needs two more things:
  - Vs in dotted rows, in a dose the reader generalises from (2.0% of V-eligible accents now);
  - a reader that does not shut the system's later Vs off after missing the first.
- A builder change that fits cause 2 is to dot the neighbours of a V note inside its beamed group, in both drawing
  and label. That keeps the label true to the image. It is not piloted; your call (section 5, option 2.1b).
- Cause 1 is the decoder's own conditioning. It should shrink as cause 2 does, because the gate is the first V.
  - No deterministic rule is certain here: a missed first V does not imply missed later ones on other pages.
  - So none is proposed.
- Cause 3 (3 units) is not reproduced and stays open. Its bar also loses notes, so it overlaps the
  note-reading problems more than the marks.
- **Gold:** no change proposed for p041. All 13 Vs are right.

**Confidence:**
- High on the page and on gold.
- High on cause 1: the counterfactual changes nothing but the earlier marks fed.
- Medium on cause 2:
  - The edit is clean and the renders reproduce it for dpo_control and ft_plain.
  - But the v arm reads Verovio's dotted rows and not Lemoine's, so part of the cause is the print's look, not
    identified.
- Low on cause 3's mechanism; its count is firm.

### Q9. Cause 3.2, the wedge over a dotted stem-down chord: why, and does a fine-tune fix it?

*Answered overnight 2026-12-02.*

**Answer:**
- **Cases.** The 3.2 shape is a strong accent drawn as a wedge over a staccato dot on a stem-down chord.
  - **Polish:** none. Polish print gold holds no strong accent at all.
  - **Spec 5:** 19 cases, all in Heller Op. 45 (Lemoine): p039 bar 12 (3), p045 bars 5, 6, 13, 14 (8), p046 bars 10–11
    (4), p047 bars 5, 6, 9, 10 (4).
  - dpo_control at beam 4 under E misses 6: all of p039's and p047 bars 5, 6 and 9. It reads all 12 on p045 and p046.
  - The Problem Review's seventh 3.2 unit, p040 bar 16, has no dot. It is a wedge touching the "mf" over a half note,
    so it is a different shape and is left out.
- **Why: a training gap that renders reproduce, made worse on the print by crowding.**
  - Training's sources dot 2.6% of stem-down strong-accented chords (319 of 12,346).
  - On renders, every reader is weaker on this shape than on the same chord without the dot, the same dot under a
    single head, or a plain accent over the dot.
  - On the print the missed wedges sit on crowded chords: p039's dense triplet chords, p047's chords in the gap under
    a hairpin. Hiding the chord's own heads raises the wedge's p most. Quarter chords with room around them (p045,
    p046) read.
  - **Cause count:** of the 6 misses, 5 are under 0.5 even with gold's earlier marks fed: p039 bar 12 (3) and p047
    bars 5 and 9. These are the crowded wedge.
  - The sixth, p047 bar 6, reads at 0.90 when fed gold's earlier marks and is lost on the reader's own reading, after
    it has missed bar 5. That is Q8's gate.
  - 5 + 1 = 6; unattributed 0.
- **Pilot.** The builder is plausible: dot every stem-down strong accent in the source, in drawing and label alike.
  So it was piloted (1,500 steps from dpo_control, the inner-breaks recipe, against ft_plain).
  - **Fixed:** synthetic reads and held-out renders; teacher-forced p on the real p039 and p047 wedges goes from
    0.00–0.90 to 0.32–0.96.
  - In scope and on dev: the arm writes every one: missed 6 → 0 of 19 in scope at beam 4, and 4 → 0 on Spec 5
    dev, greedy.
  - **But it fails the adoption bar, and both sets are worse in the point estimate:**
    - Polish +0.047 [−0.146, +0.241];
    - Spec 5 +0.255 [−0.031, +0.572];
    - pooled +0.151 [−0.021, +0.332].
  - **Cost:** it drops plain staccatos. Missing staccatos go 40 → 72 on Polish and 121 → 180 on Spec 5.
  - It also writes 5 extra wedges on p039 bar 12's unmarked dotted chords.

**Data:**
- **Census** (`missed_strong.py`, `pilot/compare_wedges.py`).
  - Source: gold's `^^` on dotted chords of 2+ heads in the dev pages that crop_adopt read under E, checked by eye for
    stem direction.
  - p045 bar 5 is shown in the Examples. Each of p045's and p046's chords hangs its stems down, with the dot and wedge
    over the top head.
- **Edits under E** (`wedge_edits.py`). Teacher-forced p of the gold strong accent on dpo_control's stored beam-4
  reading of the system, whose rows are unchanged by E.

  | Reader (height) | Case | print | wedge whited | own dot whited | other dots whited | wedge raised 0.5 il |
  |---|---|---|---|---|---|---|
  | dpo_control (2.06) | p039 b12 ×3 | 0.01 0.00 0.04 | 0.00 0.00 0.01 | 0.00 0.00 0.01 | 0.02 0.00 0.06 | 0.01 0.00 0.05 |
  | dpo_control (2.06) | p047 b5, b6, b9 | 0.03 0.90 0.34 | 0.00 0.12 0.00 | 0.00 0.84 0.01 | 0.08 0.90 0.35 | 0.00 0.68 0.08 |
  | ft_plain (2.06) | p039 | 0.01 0.00 0.03 | 0.00 0.00 0.00 | 0.00 0.00 0.01 | 0.02 0.00 0.08 | 0.01 0.00 0.03 |
  | ft_plain (2.06) | p047 | 0.11 0.89 0.47 | 0.00 0.05 0.00 | 0.01 0.75 0.00 | 0.21 0.90 0.49 | 0.01 0.64 0.07 |
  | v arm (2.06) | p039 | 0.15 0.00 0.09 | 0.00 0.00 0.01 | 0.00 0.00 0.01 | 0.25 0.00 0.19 | 0.24 0.00 0.10 |
  | **pilot (2.06)** | p039 | **0.82 0.86 0.93** | | | 0.84 0.85 0.94 | 0.80 0.84 0.94 |
  | **pilot (2.06)** | p047 | **0.85 0.95 0.91** | | | 0.87 0.95 0.90 | 0.41 0.95 0.79 |

  - Whiting the wedge or its own dot drops p, so the reader does use both.
    - The dot edit also leaves the sequence's staccato in place, a mismatch that adds to the drop.
  - No edit of the surroundings (other dots, the wedge's gap) lifts p039.
  - The hairpins over p047 were whited in the first round: one note rose to 10–12%.
- **Occlusion** (`wedge_occlusion_fig.py`; patch 1.5 interlines, stride 0.75).
  - For every p039 wedge and p047 bar 5, the patch that helps most lies on the chord's own heads, 3.5–4.2
    interlines under the wedge, by +1.7 to +4.0 log p.
  - Words, beams and the crop's edges do not help.
- **Synthetic, step 3** (`synth_wedge.py`).
  - p039 bar 12's shape is drawn by training's renderer: twelve triplet-eighth chords F4 D5 F5, stems down, a mark
    on every third, 16 seeds, Verovio's look.
  - Score: teacher-forced p > 0.5, and greedy marks written, out of 128.

  | Look | dpo_control | ft_plain | v arm | **pilot** |
  |---|---|---|---|---|
  | **chord dotted, wedge over the dot (3.2)** | 90%, 99 | 85%, 89 | 92%, 91 | **100%, 128** |
  | chord, wedge, no dot (control) | 100%, 128 | 100%, 128 | 100%, 127 | 100%, 128 |
  | single head dotted, wedge (control) | 99%, 120 | 100%, 128 | 100%, 128 | 100%, 128 |
  | chord dotted, plain accent over the dot (control) | 92%, 115 | 95%, 118 | 98%, 120 | 99%, 125 |

  - Renders reproduce the weakness (89–99 of 128 against 115–128 for every control) but less sharply than the print
    (0 of 3 on p039).
  - Verovio sets the wedge outside the staff, so on renders it often sits further from the dot than Lemoine's does.
- **Label counts, step 4** (`label_counts.py`, the 857 render scores with strong accents).
  - Stem-down strong accents: 12,346.
  - With a staccato: 141 single heads, 222 two-head chords and 97 chords of three or more. That is 319 chords, 2.6%.
  - Without a staccato: 5,462, 3,390 and 3,034.
- **The pilot** (`pilot/`).
  - **Builder:** `dotted_wedges.py` with `build_wedges.py`. Every stem-down strong accent alone in its voice gets a
    staccato in the source, so drawing and label change together. Systems without one are skipped.
  - **Data:** 1,036 systems from 397 of the 691 render scores with a stem-down strong accent, up to 10 a score,
    3,180 dotted strong accents. Scores 590 on are held out.
  - **By eye:** two crops checked against their labels (D#6 half and B3/A3 eighths dotted under wedges; A2/B2/C3
    eighths). Each matched.
  - **Fine-tune** (`ft_wedges.py`): the inner-breaks recipe, 1,500 steps from dpo_control at 1e-5, batch 8 of 2 arm,
    2 hidden-group and 4 ordinary crops, seed 0. The arm crops replace the broken-beam crops.
  - **Control:** ft_plain, the same recipe with the inner-breaks review's plain crops, read under E by the grace
    agent.
  - **Held-out renders** (89 crops, 425 strong accents; greedy, read in the right bar): dpo_control 354, ft_plain 364, pilot 412 (97%).

**Dev, greedy under E, against ft_plain** (headline: Voicing, slurs by note, whole page, `--ambiguous-marks
--either-ottava`, print fixes; paired page bootstrap, 5,000 resamples):

| Measure | ft_plain | Pilot | Change [95%] |
|---|---|---|---|
| Polish OMR-NED, 49 pages | 3.033 | 3.080 | +0.047 [−0.146, +0.241]; 20 better, 26 worse |
| Spec 5 OMR-NED, 90 pages | 4.179 | 4.433 | +0.255 [−0.031, +0.572]; 39 better, 46 worse |
| Pooled | – | – | +0.151 [−0.021, +0.332] |
| Spec 5: 3.2 wedges missed (of 19) | 4 | 0 | −4 |
| Spec 5: strong accents missing / extra | 41 / 22 | 35 / 20 | −6 / −2 |
| Spec 5: staccatos missing / extra | 121 / 70 | 180 / 88 | +59 / +18 |
| Polish: staccatos missing / extra | 40 / 31 | 72 / 29 | +32 / −2 |
| Accents missing / extra, Polish; Spec 5 | 33 / 11; 60 / 19 | 30 / 8; 60 / 21 | flat |

Spec 5's largest page moves are both ways and outside the Lemoine pages: Op. 38 p007 +7.44, Czerny Op. 821 p046
+7.00, Op. 38 p006 −4.93. That is fine-tune noise of the size seen in the other pilots.

**In scope** (the 15 pages of the first pilot, beam 4 under E):

| Reader | 3.2 wedges missed (of 19) | Strong accents missing / extra | Staccatos missing / extra | Page cost (units) |
|---|---|---|---|---|
| ft_plain | 6 | 46 / 3 | 23 / 7 | 1,483 |
| Pilot | **0** | 38 / 10 | 21 / 11 | 1,328 |

The pilot's 7 extra strong accents: 5 on p039 bar 12's dotted chords that print no wedge, 1 on p045 bar 5's lower
voice, and 1 on Op. 46 p017 bar 15 at A4 (gold has the print-fixed A5).

**Examples** (`pending_docs/v_accent_png/`):
- `q9_occlusion_p039_dpo_control.png`, `q9_occlusion_p047_dpo_control.png`: occlusion maps. Red over the chord's own
  heads under each wedge (boxed in green).
- `q9_p045_read.png`: p045 bars 5–6, the same shape read right. Quarter chords with room around them.
- `q9_synthetic.png`: the render looks.

**What it means:**
- 3.2 is a training gap, and the builder closes it.
  - The shape is learned: renders 128 of 128, held-out 97%, and every wedge in scope and on dev.
  - It even reads the crowded print cases: p039's three wedges go from 0.00–0.04 to 0.82–0.93.
- **The pilot as built is not adoptable.** It teaches "a dot over a stem-down note comes with a wedge". It then drops
  dots that stand alone (staccato misses +32 / +59) and adds wedges to dotted chords without one.
- **A revised builder would need a matching dose of dots without wedges.** For example, a staccato added to a share
  of unaccented stem-down notes in the same systems, so the dot alone stays a staccato.
  - That is a second pilot, about 40 GPU minutes. Your call; it is not run.
- 3.2 is worth 6 units on Spec 5 (4–6 by reader) and none on Polish, about 0.05% of Spec 5's cost. On its own it
  does not justify a builder in the next full run's mix unless the revision is free of side effects.
- No gold change: all 19 wedges and p039 bar 12's three are right against the print.

**Confidence:**
- High on the count and on gold.
- High that the shape is a training gap. The renders reproduce it with clean controls, label counts show 2.6%, and
  the pilot fixes every case.
- Medium on why the print is harder than the renders (the crowded chord). It comes from occlusion and the p045/p046
  contrast, not from a render that fails the same way.
- High that this pilot fails: both sets are worse in the point estimate, and the staccato loss is large and appears
  on both sets. One seed.

---

## 3. Section 5: Recommended solution

**Where:** after the recommendation's last paragraph (the 2026-12-02 builder note on 2.1), as a dated paragraph.
Then two rows at the end of the option table. They are numbered 2.1b and 2.Q9 so they cannot clash with options
already in the doc; renumber as you like.

> **2026-12-02 (Q8, Q9; nothing adopted).** 2.1 stays as approved: V renders in the next full run.
> - **Q8:** 2.1 alone will not fix p041. Its 12 missed Vs split into:
>   - 5 lost after the system's first V is missed (the gate);
>   - 4 suppressed by the row of dotted notes they sit in;
>   - 3 in bar 4, not reproduced.
>
>   Option 2.1b would extend 2.1's builder to dot the V note's neighbours in its beamed group. It is not piloted.
> - **Q9:** dotting every stem-down strong accent (2.Q9) teaches the shape: every 3.2 wedge is read, in scope and on
>   dev. But dev is worse in the point estimate on both sets, pooled +0.151 [−0.021, +0.332], and plain staccatos are
>   lost (+32 Polish, +59 Spec 5). Not recommended as built. A revision with dots that carry no wedge is your call.
> - **Expected effect:** unchanged from the 2026-12-01 estimate (48 → about 26 units with 2.1). 3.2 is 6 of those
>   48, and stays open.

| Option | What | Status | Evidence |
|---|---|---|---|
| 2.1b | 2.1's builder also dots the neighbours of each V note inside its beamed group (drawing and label), so Vs are seen in dotted rows | Not piloted; your call | Q8: whiting the other dots lifts the v arm from 6 to 10 of 10; dotted rows are 2.0% of V-eligible accents |
| 2.Q9 | Every stem-down strong accent dotted in the source (`sr_strong_v2/pilot/dotted_wedges.py`) | Piloted; fails | Q9: 3.2 missed 6 → 0 in scope and 4 → 0 on dev; pooled +0.151 [−0.021, +0.332]; staccato misses +32 / +59 |

---

## 4. Section 6: Metrics

**Where:** at the end of the metrics section.

> From 2026-12-02 the cause counts are measured under the learned crop E, and the v-arm reads use E too. Under E
> the v arm misses 11 of p041's 13 Vs; the pilot's old-crop read missed 12. Every count above is per V (OMR-NED's
> articulation unit). Cause 3.2 has its own census of 19 wedges on Spec 5 (`pilot/compare_wedges.py`).

---

## 5. Tracker row: "Reviews waiting on you" (https://claude.ai/artifact/8DFgRX5iT4bupoMRfqjFPK)

**Where:** section 2, "In progress". Replace queued item 3 (the V-accent causes), then move the row "Strong accent
drawn as V" to "2. Solution Reviews: decide".

> **Strong accent drawn as V:** Q8 and Q9 answered overnight 2026-12-02, nothing adopted (pending_docs/v_accent_solution_review.md).
> - Q8: p041 is Heller Op. 45 (Lemoine), not Op. 46. Its 12 missed Vs are:
>   - 5 lost after the first V is missed (the gate);
>   - 4 suppressed by the dotted row;
>   - 3 in bar 4, unexplained.
>
>   Gold is right.
> - Q9: 3.2 is a training gap (2.6% of stem-down strong-accented chords are dotted), 19 cases on Spec 5 and 0 on
>   Polish. The dotted-wedge pilot reads all of them but fails dev: pooled +0.151 [−0.021, +0.332], and staccatos
>   are lost.
>
> Your call: pilot 2.1b (dotted rows for Vs), or a revised 2.Q9 with dots that carry no wedge (about 40 GPU min)?
