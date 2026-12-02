# Problem Review: rests charged on the dev sets

> **Started and written overnight 2026-12-02 WITHOUT the user's approval (spare cycles); not reviewed.**

Target: a new Problem Review doc (no doc exists yet). Figures are in `pending_docs/rests_png/`. Scripts and outputs
are in the session scratchpad, folder `rests_pr/`:
`/tmp/claude-1000/-home-erikg-projects-noteworthy/4f812198-a044-467a-aa6f-b9c88d97d2e9/scratchpad/rests_pr/`.
It builds on the edition-glyph survey (`pending_docs/glyph_survey_problem_review.md`, its section 3.5) and reuses its
attribution (`glyph_survey/attribute.py`) unchanged. The skill file `problem-review` could not be loaded by name; its
last copy (in `~/.claude/skills/.trash/`) was followed. Its asking step was skipped, as the brief said: the problem
statement below is drafted, not agreed.

## 1. Problem

On the dev sets, the reader's rests are charged 866 OMR-NED units, and **only about half of them are reading errors
about rests at all**. 27% are the scorer and gold: a whole-bar rest is spelled by its length in gold (18.5%), and
gold hides rests that the print draws (9.0%). Another 11% come from one rest that the print draws for two voices: the
scorer charges for which voice owns it. Of the rest, 44% follow from the reader misreading the voice structure (whole
textures, a voice's rests on the wrong staff, rests left undrawn or added), and 18% are a bar's rhythm misread around
a rest.

The glyph survey found that rests are the largest of its eight classes (866 of 2,206 units) and that every rest shape
on the dev sets is one training draws. So the cost is not in the glyph. This review asks where it is.

## 2. Measurement

- **Metric:** OMR-NED units charged on rests: an edit in which a rest is inserted, deleted, changed in value, or
  swapped with a note (the survey's "rest" class). A whole voice inserted or deleted (`voiceins`/`voicedel`) is not
  in the class, even when the voice holds rests.
- **Current: 866 units.** That is 168 on Polish (5.4% of its 3,094) and 698 on Spec 5 (5.7% of its 12,157). Together
  they are 5.7% of all 15,251 dev units. They fall on 72 of the 139 pages, and half of them on 9 pages.
- **Baseline / target:** none earlier. The target is the part the reader causes. Section 3 gives the share charged
  against a correct reading.
- **Source:**
  - **Readings:** dpo_control, beam 4, learned crop E, as stored by the crop guardrail
    (`runs/analysis_2026-12-01/crop_adopt/reads/learned/{P,V}`). They are reused; nothing was re-read.
  - **Gold:** Polish print gold rebuilt by `eval/gold_overrides.py` (the survey's `gold_P_print/`). Spec 5 gold is the
    `runs/spec5/val_2026-11-22/gold` links: 50 pages from `runs/spec5/gold` and 40 from `gold_retx`.
  - **Scorer:** the headline, `eval/omr_ned.py` with Voicing, slurs by note, `--whole-page-alignment` and each set's
    print fixes. It gives Polish 2.74 and Spec 5 3.81.
  - **Edit dumps:** the survey's dump (`ned_costs.py --whole-page` with the same fixes) was run again by
    `edits_with_onsets.py`. That script adds each note's real onset and length in the bar, because musicdiff's
    `note_offset`, which the dump writes as "onset", is 0 for every note under Voicing. The new dump reproduces the
    survey's 3,094 and 12,157 units page for page.
  - **Places:** `bar_events.py` writes every staff-bar's voices on both sides. Hidden rests are kept and marked as not
    drawn.
  - **Causes:** `classify_rests.py` gives each rest edit a mechanism, by what the other side holds at the rest's place.
    `final_causes.py` then gives it a root cause. Bars are aligned through the alignment's inserted and deleted bars.
    One page (Czerny p071, staff 2) does not line up. Its 43 units go to cause 3.2, which covers the whole page.
  - **By eye:** the bar sheets are `sheets/hidden_{P,V}_*.png` (`sheet.py`), and the single bars are in `png_raw/`
    (`show_bar.py`).
  - **Ablations:** `ablate.py` changes the parsed scores on the scorer side and dumps the edits again.
    `compare_ablation.py` measures the change.

**How the scorer treats rests** (read in `eval/omr_ned.py` and musicdiff):
- musicdiff compares only drawn notes and rests. `M21Utils.get_notes_and_gracenotes` skips anything with
  `style.hideObjectOnPrint`.
- Kern's `ryy` parses as a hidden rest, which is skipped.
- The reading's MusicXML `<forward>` makes no object at all, and its `print-object="no"` rest is hidden. So a space and
  a hidden rest cost the same: nothing. The forward/hidden-rest convention test in MULTI_VOICE.md agrees.
- Under Voicing, a rest's head is its `duration.type` and its dots. A rest in a voice the other side does not pair is
  charged as deleted and inserted.
- No print fix touches rests. The Polish overrides do, by `hide_rest`, `hide_rests`, and the padding that
  `move_up`/`move_down` give a moved voice.

## 3. Root causes

| # | Cause | Polish | Spec 5 | Both | Share | Whose |
|---|---|---|---|---|---|---|
| 3.1 | Whole-bar rest spelled by its length | 33 | 127 | 160 | 18.5% | scorer / gold convention |
| 3.2 | Interlocking voices (known texture) | 0 | 180 | 180 | 20.8% | reader |
| 3.3 | Rhythm misread around a rest | 18 | 135 | 153 | 17.7% | reader (symptom level) |
| 3.4 | Gold hides rests the print draws | 78 | 0 | 78 | 9.0% | **gold error** |
| 3.5 | Cross-staff voice's rests on the wrong staff | 0 | 76 | 76 | 8.8% | reader |
| 3.6 | Rest left undrawn in a voice the reader writes | 7 | 59 | 66 | 7.6% | reader |
| 3.7 | One rest for two voices, given to the other voice | 10 | 54 | 64 | 7.4% | convention (voice owner) |
| 3.8 | Upbeat read as a bar of rests | 0 | 31 | 31 | 3.6% | reader (one bar) |
| 3.9 | One rest for two voices, written in both | 11 | 18 | 29 | 3.3% | reader |
| 3.10 | Rest added where the print draws none | 11 | 18 | 29 | 3.3% | reader |
| – | Unattributed | 0 | 0 | 0 | 0% | |
| | **Total** | **168** | **698** | **866** | | |

**How the units are assigned.** Each unit has exactly one cause, taken in the order of `final_causes.py`: page-level
(3.2 interlocking pages, 3.8 the upbeat), then by mechanism.

**Stray ink and the glyph.** No line is stray ink: no charged rest was found to be a mark that is not a rest. The
survey already showed the rest glyphs are covered.

**Unattributed is 0 by construction, not by proof.** Every unit gets a mechanism. Causes 3.3 and 3.10 are mechanism
labels whose root is only partly known (see their confidence).

### 3.1 Whole-bar rest spelled by its length

**Contribution:** 160 units (18.5%) on 55 staff-bars of 20 pages. Most are on BSG 7 p008 (33), Sibley Op. 38 aec1
p021 (24) and Op. 30 p007 (12). **Ablation:** with every whole-bar rest given the whole rest's notehead on both
sides, rest units fall by 156 and all units by 162. Page OMR-NED in the dump falls by 0.030 on Polish and 0.064 on
Spec 5 (`ablate_whole_bar/`). That is 241 whole-bar rests changed.

**What it is:** a bar where a staff (or a voice) rests throughout. The print draws it as the whole-rest glyph, in
any meter. Gold's kern writes it by its length (`2.r` in 3/4, a dotted half), which music21 types as a dotted half.
The reader writes `<rest measure="yes"/>`, which music21 types as a whole: 4 quarters, or zero length where it reads
a meter. Under Voicing the notehead and the dot are compared. So a right reading costs 3 units per staff-bar where gold's
rest is dotted (head 2 + dot 1), and 2 in 2/4.

**When it happens:** every full-bar rest outside 4/4 (and C). By the gold length: dotted half (3/4) 126 units, dotted
quarter (3/8) 24, half (2/4) 10.

**Why it happens:** two conventions meet. Kern has no notation for "a bar of rest drawn as a whole rest" that
converter21 reads as such. musicdiff compares the visual type, which is right for every other rest.

**Why are we sure this is a problem?** Confidence: high.
- **Ablation:** above. Of the 160 units, 156 disappear and nothing else moves much.
- **Mechanism:** `bar_events.jsonl` has, for example, Sibley Op. 38 aec1 p021 bar 1 staff 2:
  - gold `[0, 3, rest, half, 1]`;
  - reading `[0, 4, rest, whole, 0]`.
  The stored reading is `<note><rest measure="yes"/><voice>5</voice><staff>2</staff></note>`, with no `<type>` and
  no `<duration>`.
- **By eye:** the print draws the whole-rest glyph on BSG 7 p008 bars 12 and 16 (`rests_png/whole_bar_bsg008.png`),
  and on Sibley Op. 38 aec1 p021 bars 1 and 9 (`png_raw/V_0op._38__021_b1.png`). Not every one of the 55 bars was
  looked at.
- **Ruled out:** a misread rest. The reading's rest is the bar's only rest in every case: the rule requires one drawn
  rest from the bar's start, alone in its voice, on both sides.
- **Root, not symptom:** one level down, this is a representation choice in gold and in the comparison. Nothing in
  the image or the reader is involved.

**Side note (loud):** 36 of the 160 units are reading rests that music21 parsed at zero length (type "zero"), because
the reader's writer emits a measure rest with no `<duration>`. The scorer charges them the same as the whole-typed
ones. Writing the duration would make the reading's own file well-formed. It does not change this cause.

**Examples:**
- BSG 7 p008 bars 2, 4, 8, 12, 16, 20, 24, 26 and 28-29, staff 2;
- Sibley Op. 38 aec1 p021 bars 1, 9-10, 18-19, 35-36, 52;
- Polish 083 bars 32-34, Polish 088 bars 1-3.

### 3.2 Interlocking voices (known texture)

**Contribution:** 180 units (20.8%), all on the four pages that MULTI_VOICE.md names for interlocking voices:

| Page | Units |
|---|---|
| Czerny Op. 821 p046 | 90 |
| Czerny Op. 821 p071 | 46 (43 of them on bars the alignment does not pair) |
| Op. 53 FE colour p017 | 32 |
| Czerny Op. 821 p049 | 12 |

Measured as every rest unit on those pages.

**What it is:** a figure that alternates between two voices, each full of rests. The rests are drawn in some voices
and hidden in others (Czerny No. 98, `png_raw/V_93_scan__046_b9.png`: a 16th rest before every pair). The reading
does not hold the voice structure. On p046 bar 9 it writes the upper staff as two half-note chords plus one voice of
16ths, against gold's two interlocking voices (`show_bar.py V scan__046 9`). Every rest of the bar then moves.

**Why are we sure this is a problem?** Confidence: high that the rest units here follow from the texture; the
texture's own cause is the existing one.
- **Data:** these four pages carry 21% of all rest units, against 3% of the dev pages.
- **Mechanism:** at the bar level, the reading's voices differ wholesale from gold's.
- **Earlier evidence:** MULTI_VOICE.md, Log 2026-12-01 and 2026-12-02. Same-staff interlocking (Czerny p046) is a
  data gap that figure renders close; across the hands (Op. 53 p017), a visual gap.
- **Root, not symptom:** the root is the texture's, already under review there. Nothing rest-specific was found.

### 3.3 Rhythm misread around a rest

**Contribution:** 153 units (17.7%) on 55 staff-bars of 35 pages. Off the interlocking pages, it is the rest edits
where the reading draws as many voices sounding at the rest's onset as gold does:
- a rest lost while a note or another rest moves into its place (`missing_replaced`, 63);
- a rest added in a note's place (`extra_replacing`, 42);
- a rest read as a note, or a note as a rest (`note_for_rest`, 46);
- a rest's value misread (2).

45 of the units are in bars with a tuplet.

**What it is:** the reading has the right voices but another rhythm, and the rest is where the difference shows.
- **Op. 85 p010 bar 10, staff 2:** the inner voice's entry is read half a beat early. Its eighth rests and notes then
  pair rest against note (6 units).
- **Op. 46 p016 bar 9, staff 2:** a sextuplet of 16ths with two rests is read as plain 16ths. Two rests are lost
  (12 units).
- **Op. 30 p003 bars 1, 19 and 36:** `8.r 16r 16r` is read as `8.r 16r`, and the chord comes a 16th early.

**Why are we sure this is a problem?** Confidence: medium, at the symptom level.
- **Data:**
  - 84 of the 153 units are in staff-bars where the reading is charged 6 or more other units on notes. Outside 3.2,
    3.3 and 3.7, that share is 41 of 461.
  - The bars are the multi-voice and tuplet bars that MULTI_VOICE.md already charges: entry gaps that are wrong, and
    tuplets inside a voice.
- **Not tested:**
  - whether the rest itself is what the reader fails on. No crop edits were made;
  - whether these bars are the known causes or something rest-specific.
- **Root:** not reached here.

### 3.4 Gold hides rests the print draws

**Contribution:** 78 units (9.0%), all Polish, on 14 staff-bars of 4 pages:

| Page | Units | Bars |
|---|---|---|
| 069 | 61 | 12, 19, 20, 23, 25, 27, 28, 29 |
| 057 | 10 | 13, 14, 15 |
| 047 | 4 | 5, 6 |
| 062 | 3 | 15 |

**Ablation:** with the 20 listed rests drawn in gold, Polish rest units fall from 168 to 93 (−75). All units fall
by 85, and Polish page OMR-NED in the dump by 0.055 (`ablate_unhide/`). Loud: 22 rests were drawn for 20 listed
places, because two places hold two hidden rests.

**What it is:** the reading draws a rest the print draws, and gold has it as `ryy`.
- **Polish 069:** the 2026-11-15 split-staff review hid these rests with `hide_rest` overrides. The reason given is
  "gold pads a voice of a split staff with a rest; the print draws no 32nd rest here for this voice". But the upper
  staff is not split there, and the print draws the 32nd and 16th rests (`rests_png/gold_hides_069.png`; bars 27-29 in
  `png_raw/P_069_b27_29.png`).
- **Polish 057, 047 and 062:** the hidden rests come from no `hide_rest` at all. They come from the `move_up` /
  `move_down` padding: `gold_overrides.hidden_rest_like` fills a moved voice's gaps with `ryy`, on the stated
  assumption that "the print fills [them] with nothing". In 057 bars 13-14 (move_up at line 106) the print draws an
  eighth rest at the moved chord voice's start, and in bar 15 two quarter rests. The same holds in 047 bars 5-6 and
  in 062 bar 15.

**Why are we sure this is a problem?** Confidence: high.
- **By eye:** every one of the 14 staff-bars was checked on the page (`sheets/hidden_P_*.png`).
- **Ablation:** above.
- **Ruled out:**
  - Rests the print draws once for two voices. Those are 3.9, kept apart by the rule "gold draws a rest in another
    voice at that onset".
  - Polish 076 and 088. These look the same in the dump, but by eye the print draws no rest (076 bar 5 upper) or
    one rest for two voices (088 bar 22). They are counted in 3.10 and 3.9, not here.
- **Root, not symptom:** one level down there are two reviewing steps:
  - a hand review whose "split staff" reason did not match the page;
  - a padding rule that is not always true.

The gold proposals are below.

### 3.5 Cross-staff voice's rests on the wrong staff

**Contribution:** 76 units (8.8%) on 14 staff-bars of 7 Spec 5 pages:

| Page | Units |
|---|---|
| Op. 102 p005 | 18 |
| Op. 38 p005 | 14 |
| Heller Op. 47 p038 | 14 |
| Op. 38 p008 | 10 |
| Czerny p052 | 8 |
| Op. 38 p006 | 7 |
| Czerny p039 | 5 |

Measured as pairs: a rest missing on one staff and a rest of the same onset and length extra on the other.

**What it is:** a figure that starts on one staff and crosses to the other, with its rests drawn on the staff where
the figure ends. The reader writes the rests on the staff where the figure starts (the hand's staff). Op. 102 p005
bar 29 shows it: the arpeggio rises from the bass staff into the treble, and its 16th rests are drawn on the treble
staff. The reading puts both rests on the bass staff (`rests_png/wrong_staff_op102_005.png`). Each rest is charged
on both staves (4 + 5).

**Why are we sure this is a problem?** Confidence: medium.
- **Data:** the pairing is exact (same bar, onset and length).
- **By eye:** in Op. 102 p005 bar 29 and Op. 38 p005 bar 5, the print draws the rests on the staff the gold gives.
- **Not tested:** what in the crop decides the staff. No edit of the real crop was made, and there was no GPU time
  spent on this. Whether training's cross-staff voices draw their rests on the far staff was not counted.
- **Root:** not reached. The next "why" is training's labels and renders of cross-staff rests.

### 3.6 Rest left undrawn in a voice the reader writes

**Contribution:** 66 units (7.6%) on 18 staff-bars of 14 pages. Measured as missing rests where the reading draws
fewer voices sounding at the rest's onset than gold. In all but 3 units it does write the voice in the bar
(`gap_for_rest` 63, `voice_dropped` 3).

**What it is:** the reading keeps the voice but writes the stretch as a hidden rest or a gap where the print draws a
rest. Heller Op. 47 p038 bar 6 shows it (`rests_png/left_out_heller47_038.png`). The inner triplet voice opens each
half with an eighth rest. The reading writes the first as a rest and the second as `8ryy`, and does the same in
bars 7 and 8 (18 units). This is the earlier symptom list's "of notes and rests lost on two-voice staves, 46% are
rests" (MULTI_VOICE.md, 2026-11-15).

**Why are we sure this is a problem?** Confidence: medium.
- **Data:** the reading writes the rest hidden at the place of the drawn one (`show_bar.py V EP__038 6`).
- **By eye:** Heller p038 bar 6.
- **Not tested:** a crop edit, for example whiting the first rest to see if the second flips. Training's ratio of
  drawn to hidden rests in inner voices was not counted. The engraver-hiding sources teach hidden rests in inner
  voices, which is a candidate root.

### 3.7 One rest for two voices, given to the other voice

**Contribution:** 64 units (7.4%) on 11 staff-bars of 7 pages:

| Page | Units |
|---|---|
| Op. 19b p011 | 16 |
| BSG 7 p008 | 14 |
| Op. 38 p008 | 12 |
| Polish 096 | 6 |
| Night p011 | 6 |
| Czerny p041 | 6 |
| Polish 077 | 4 |

Measured as pairs within a staff: a rest of the same onset and length, missing in one voice and extra in another.

**What it is:** two voices rest at the same time and the print draws one rest. Gold gives the drawn rest to one voice
and hides the other's. The reader gives it to the other voice.
- **BSG 7 p008 bar 13:** half note and quarter-note voices, one quarter rest. Gold gives it to the half-note voice,
  the reading to the quarter-note voice (`rests_png/whole_bar_bsg008.png`, red box).
- **Op. 19b p011 bar 2:** gold gives the bass's rests to the eighth-note voice, the reading to the half-note voice.

Voicing charges 2 units per rest per side.

**Why are we sure this is a problem?** Confidence: high for the mechanism. Whether it should be charged is a rule
question.
- **Data:** in 60 of the 64 units, gold hides a rest in the reading's voice at that onset. Gold itself says the
  print draws one rest for both voices.
- **Note:** the print does not say which voice a shared rest belongs to. The project's rule is that voice assignment
  is charged, and `--either-voices` allows only notes split across voices, not rests. So under the current rules
  this is a reader cost, and it cannot be fixed from the image. It is the user's call (see below).

### 3.8 Upbeat read as a bar of rests

**Contribution:** 31 units (3.6%), one bar: Heller Op. 45 p019 bar 1 (`rests_png/pickup_op45_019.png`). The upbeat is
one quarter note over a rest, in 2/4. The reading writes six eighth rests on each staff and drops the note.

**Why are we sure this is a problem?** Confidence: high that it is one misread; there is no root.
- It is the only bar charged this way. How the other upbeats on the dev sets are read was not checked.

### 3.9 One rest for two voices, written in both

**Contribution:** 29 units (3.3%) on 11 staff-bars of 9 pages:

| Page | Units |
|---|---|
| 138300 p009 | 7 |
| Polish 076 | 5 |
| BSG 7 p008 | 4 |
| Night p011 | 3 |
| Polish 037 | 2 |
| Polish 062 | 2 |
| Polish 088 | 2 |
| Op. 85 p003 | 2 |
| Op. 102 p001 | 2 |

Measured as extra rests where gold hides a rest at that onset and draws one in another voice of the staff.

**What it is:** where the print draws one rest for two resting voices, the reader writes a drawn rest in both voices.
Rendered, that would print two rests. Examples:
- BSG 7 p008 bars 17 and 21, upper staff, quarter rest at beat 3;
- Polish 088 bar 22, quarter rest at beat 1;
- Polish 076 bar 5, lower staff.

**Why are we sure this is a problem?** Confidence: medium.
- **By eye:** these four bars.
- **Not tested:** training's convention. Whether MuseScore and Verovio renders draw one or two rests for two resting
  voices, and what the labels then say, was not counted.

### 3.10 Rest added where the print draws none

**Contribution:** 29 units (3.3%) on 9 staff-bars of 6 pages: the remaining extra rests over gold's hidden rests (18),
and extra rests that make an extra lane (11).

| Page | Units |
|---|---|
| Heller Op. 45 p021 | 7 |
| Polish 051 | 6 |
| 31761040752289 p157 | 6 |
| Polish 076 | 5 |

**What it is:** the reading closes a voice with drawn rests where the print leaves it silent. Examples:
- Heller Op. 45 p021 bars 5-6, lower staff: no rest drawn;
- 31761040752289 p157 bars 11 and 23: a lower-staff rest under the upper staff's eighth rest;
- Polish 076 bar 5, upper staff.

**Why are we sure this is a problem?** Confidence: medium for the bars seen (4 of 9), low for the rest.

## 4. Grouping and follow-up

**Groups:**
- **Not the reader: scorer and gold (238 units, 27.5%).** 3.1 and 3.4. Both are measured by ablation, and both are
  fixed without training: a scorer rule (3.1) and gold corrections (3.4).
- **One rest drawn for two voices (93 units, 10.7%).** 3.7 and 3.9. One mechanism: the print draws one rest where two
  voices rest. Either the scorer cannot tell the owner (3.7), or the reader draws it twice (3.9).
- **The reader's voice structure (382 units, 44.1%).** 3.2, 3.5, 3.6, 3.10 and 3.8. The reader puts rests in the
  wrong voice structure:
  - the whole texture (3.2, known);
  - the wrong staff (3.5);
  - undrawn (3.6);
  - added (3.10);
  - a whole bar (3.8).
- **Rhythm (153 units, 17.7%).** 3.3: symptoms of the multi-voice rhythm causes in MULTI_VOICE.md.

**Recommendation: 1 child Problem Review.** 3.5, 3.6, 3.9 and 3.10 are 200 units (23%) of reader cost. They are
diagnosed only at the mechanism level: there are no crop edits, no reproduction and no training-label counts. They
share one question: how training labels and draws the rests of inner and cross-staff voices.
- 3.2 is under review already (MULTI_VOICE.md).
- 3.3 is the known rhythm causes seen through rests. It needs no review of its own unless the child finds a
  rest-specific part.
- 3.1, 3.4 and 3.7 are rule and gold decisions, not diagnoses.
- 3.8 is one bar.

| Child review | Covers | Metric | Why it needs its own review |
|---|---|---|---|
| On the dev sets, the reader draws inner and cross-staff voices' rests where the print does not, or not where it does, at a cost of 200 units | 3.5, 3.6, 3.9, 3.10 | OMR-NED units on those mechanisms (`final_causes.py`), with each set's count | 23% of rest cost. Each cause rests on by-eye checks and the dump's mechanism only. The candidate roots (training's labels and render conventions for inner-voice rests, cross-staff rest placement, and the engraver-hiding sources) are untested, and real-crop edits and label counts are needed. |

### Gold and scorer proposals (not applied; "Gold confirmed by you" unavailable tonight)

1. **Polish 069: undo the `hide_rest` overrides on rests the print draws.** All were checked by eye on the page.
   Override lines (page 069, `eval/polish_overrides.jsonl`):

   | Bar | Lines | Rests |
   |---|---|---|
   | 12 | 91, 92 | 16th |
   | 19 | 162 | 32nd |
   | 20 | 176 column 1 | 32nd |
   | 23 | 203, 210, 212 | 32nd, 16th, 32nd |
   | 25 | 233, 239, 241 | 32nd, 16th, 32nd |
   | 27 | 260 column 2 | 32nd |
   | 28 | 274 column 2 | 32nd |
   | 29 | 287 column 1 | 32nd |

   The other `hide_rest` overrides on 069 were not checked. Some ("both voices rest and the print draws one rest")
   may be right. **About 61 units.**
2. **Polish 057, 047 and 062: drawn rests in a moved voice.** The overrides have no op that shows a padded rest, so
   this needs a new op (for example `show_rest`) or a `replace`. That is the user's call. The rests are:
   - 057 bars 13-14: an eighth rest at the bar's start, in the upper staff's chord voice (move_up, line 106);
   - 057 bar 15: quarter rests at beats 2 and 3;
   - 047 bars 5-6: a quarter rest at beat 3, upper staff;
   - 062 bar 15: an eighth rest at the bar's start, upper staff.

   **About 17 units.** The padding rule's comment ("the print fills [the gaps] with nothing") is not always true. Each
   move's padding should be checked against the page.
3. **Scorer: give a whole-bar rest the whole rest's notehead on both sides** (3.1). The rule: a voice that is one
   drawn rest from the bar's start. **About −162 units; Polish −0.030, Spec 5 −0.064 page OMR-NED (dump).** This
   changes the headline metric, so it is the user's call.

   The rule is certain only if every edition draws a full-bar rest as a whole rest. That held on every bar seen. A
   3/2 or 4/2 bar drawn as a breve rest would be an exception: none is on the dev sets.
4. **Rule question: the owner of one rest drawn for two voices** (3.7, 64 units). Either:
   - charge it, as now; or
   - treat a rest drawn once for two resting voices like `--either-voices` treats notes, so that either voice may own
     it.

   This is the user's call.

## Updates
- 2026-12-02 12:30 EST: Written overnight without approval:
  - 866 rest units split into 10 causes;
  - 27.5% is the scorer and gold, measured by two ablations (whole-bar rests −162 units, gold-hidden rests −85);
  - one child review proposed, for the reader's inner and cross-staff voice rests;
  - no GPU used.

---

## Tracker row: "Reviews waiting on you" (https://claude.ai/artifact/8DFgRX5iT4bupoMRfqjFPK)

**Where:** section 1, "Problem Reviews", a new row, labelled as started without approval.

> **Rests charged on the dev sets** (pending_docs/rests_problem_review.md; no doc yet; started WITHOUT approval,
> spare cycles).
> - **Units:** 866 rest units (5.7% of dev cost).
> - **Not the reader, 27.5%:**
>   - whole-bar rests spelled by length in gold, 160 (ablation −162);
>   - gold hides rests the print draws (Polish 069, 057, 047, 062), 78 (ablation −85).
> - **One rest drawn for two voices, 10.7%:** given to the other voice, 64; written in both, 29.
> - **The reader's voice structure, 44.1%:**
>   - interlocking textures, 180 (known);
>   - rests on the wrong staff in cross-staff figures, 76;
>   - left undrawn, 66;
>   - added, 29;
>   - one upbeat, 31.
> - **Rhythm misread around a rest, 17.7%:** 153.
> - **Children:** 1, the reader's inner and cross-staff voice rests (200 units).
> - **Your calls:**
>   - the whole-bar rest scorer rule;
>   - undoing the 069 `hide_rest` overrides and a `show_rest` op for 057, 047 and 062;
>   - whether the owner of a shared rest is charged.
