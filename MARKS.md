# Marks: slurs, ties, beams, articulations, grace notes, ottavas

The log for all work on marks, started 2026-11-24 (the user): the summary sections at the top, kept current as results
land, and "Log" at the end (dated sections, newest last). Mark results go here, not in EXPERIMENTS.md; earlier
mark results from EXPERIMENTS.md are summarized below with the section each came from. Multi-voice work has its own
file (MULTI_VOICE.md).

**Metric.** OMR-NED with `--voicing` (the user, 2026-11-24; EXPERIMENTS.md "The metric is OMR-NED with --voicing").
Every number in this file from 2026-11-24 on is that metric. Older mark numbers are the authors' default and are
quoted only as context. Mark edits cost the same under both (one edit per mark); what changed is the total, which
fell by about 40%, so marks are a larger share than they were (16% of Polish's cost on 2026-11-22, 31% now).

Terms (musicdiff's edits, as `ned_costs.py` records them): *missing* is a mark the gold has and the reading lacks
(`ins*`), *extra* one the reading has and the gold lacks (`del*`), *changed* one both have but differently (`edit*`:
a slur's span, a beam's type, a grace note's pitch or slash).

## The picture so far

- **Marks are the largest single error group under Voicing**: 31% of Polish's cost and 23% of Spec 5's (best recipe:
  dpo_control at beam 4 + four greedy readers, keep_filled, count_fill; mean page cost 3.08 / 3.80).
- **Slurs lead on Polish (12.8% of all cost), beams on Spec 5 (8.8%).** Then ties, staccato and accents, grace notes
  and ottavas, each 0.5-3%. Marks with no token in our vocabulary are nearly nothing (mordents, 7 units).
- **Ties: 73% (Polish) and 81% (Spec 5) of gold ties are written right.** Of the missing ones, 37-46% are written
  as a slur that the page rules could not turn into a tie, 21-42% have no arc at all, and about a fifth follow a
  wrong note. One concrete bug explains most of Spec 5's slurred ties: page assembly pairs slur starts and stops per
  staff, ignoring the voice, so two slurs open at once in different voices get crossed (below).
- **Slurs: 77-79% of gold slurs are written right.** The rest is mostly a slur with one end on another note (174
  and 260), then slurs not drawn at all (105 and 211), then slurs gold does not have (61 and 79). Ties read as slurs
  and slurs read as ties are the smaller part.
- **Beams on Spec 5 are mostly "changed"** (774 of 1,041): grouping differences, part of them the gold's own limit
  (kern cannot beam across spines; print fixes cover six pages, several more remain).

## Ties and slurs by deep root cause (2026-11-24)

About 1,460 tie and slur errors on the two dev sets together (best recipe, arcs matched by `arcs.py`; each about one
cost unit), about 16% of Polish's cost and 9% of Spec 5's. Buckets overlap a little; counts are approximate.

| # | deep root cause | arcs | share | fixed by |
|---|---|---|---|---|
| 1 | **The reader misreads the arcs themselves**: doesn't draw a printed arc (~400), puts an end on the wrong note (~350), draws an arc the page doesn't have (~200) | ~950 | ~65% | model |
| 2 | **Tie and slur confused and the page rules can't repair it**: partial chord ties (~45: no rule is certain, measured both ways and rejected), a tie and a slur from one note written as one arc (~25, data), plain confusion either way (rest) | ~270 | ~19% | model, data |
| 3 | **Page-assembly bugs**: two voices' slurs crossed on one staff (~50), a slur left open at a system's end paired with a stop systems later (~80); both fixed in the working tree by pairing slurs within each system first (Log) | ~130 | ~9% | deterministic |
| 4 | **The note under the arc is wrong** (pitch or onset) | ~130 | ~9% | inherited from note errors |
| 5 | **Training data lacks a tie and a slur on one note** (0.2-0.3% of tie starts in the bulk sets, 6-8% in the gold) | ~25 | ~2% | data |

On #1: the gold is right (6 of 7 checked by eye), the training labels are consistent (2026-11-13), and the decoder
looks at an arc's end note as much when it gets the arc wrong (2026-11-14). Deterministic: #3, done. Everything else
is model or data side.

**Rule for deterministic fixes** (the user, 2026-11-24): a page rule must be certainly right whenever it fires (a slur
between the same pitches is a tie; a bar overrunning its meter is wrong). A rule that only helps more than it hurts is
not allowed, however it measures; that behaviour belongs to the model.

## Where the cost is (2026-11-24, Voicing)

`runs/analysis_2026-11-24/voicing_rescore/` (`rescore.sh`, `error_types.py`, `marks.py`; tables in
`error_types.best.txt` and `marks.best.txt`). Best recipe; Polish dev 49 pages, Spec 5 90 pages; cost units.

| kind | Polish missing / extra / changed | % of cost | Spec 5 missing / extra / changed | % of cost |
|---|---|---|---|---|
| slur | 186 / 163 / 85 | 12.8 | 429 / 257 / 134 | 6.9 |
| beam, length right | 31 / 41 / 55 | 3.7 | 102 / 89 / 449 | 5.4 |
| beam, length also wrong | 20 / 19 / 25 | 1.9 | 36 / 40 / 325 | 3.4 |
| tie | 95 / 16 / 0 | 3.3 | 112 / 89 / 0 | 1.7 |
| staccato | 55 / 32 / 0 | 2.6 | 156 / 72 / 0 | 1.9 |
| accent | 47 / 8 / 0 | 1.6 | 86 / 22 / 0 | 0.9 |
| strong accent | 0 / 1 / 0 | 0.0 | 49 / 6 / 11 as accent | 0.6 |
| grace note: pitch or look, slash | 0 / 0 / 68 | 2.0 | 0 / 0 / 93 | 0.8 |
| ottava | 14 / 20 / 1 | 1.0 | 24 / 64 / 16 | 0.9 |
| tremolo, arpeggio, fermata, trill, mordent | 50 in all | 1.5 | 51 in all | 0.4 |
| **all marks** | 1,053 of 3,394 | **31.0** | 2,725 of 11,903 | **22.9** |

("beam, length also wrong": the same note also has its length, dot or tuplet edited, so the beam follows a misread
length. The marks group in `error_types.py` leaves ottavas with clef, key and meter: 30.0% and 22.0%.)

How concentrated, share of each kind's cost on its five worst pages: slurs 27% (Polish, 44 pages) and 22% (Spec 5, 80
pages): spread out. Ties 45-46%. Beams 43-44% (Spec 5: Trente études Op. 46 pp. 016-017, 138300 p009, the BNE
manuscript pp. 019-020). Articulations 53% on Polish (065, the handwritten page, 44 of them) and 26% on Spec 5.
Ottavas 97% on six Polish pages, 51% on Spec 5. Grace notes 49-68%.

## Ties and slurs: what causes them (2026-11-24)

`arcs.py` (same folder; table in `arcs.best.txt`): every tie and slur of our page output against the gold, arc by arc,
on the scored two-staff pages whose bar counts agree (Polish 47 of 49, Spec 5 85 of 90). Counts are arcs, not cost units;
musicdiff's own alignment of slurs differs a little, so the totals do not match the cost table exactly.

**Ties.** Polish: 472 gold ties, 346 right (73.3%), 126 missing, 35 extra. Spec 5: 768, 619 right (80.6%), 149
missing, 100 extra.

| missing tie, cause | Polish | Spec 5 |
|---|---|---|
| we slurred it, and the page rules left it a slur | 46 | 69 |
|   - the slur runs past the next note (its stop is elsewhere) | 20 | 43 |
|      (of these, gold also has a slur from the note: print draws a tie and a slur) | 11 | 13 |
|   - not every pitch of the chord goes on (a partial chord tie, or our pitch wrong) | 24 | 19 |
|   - an articulation on one end | 2 | 7 |
| no arc at all | 53 | 32 |
| our note is not there (wrong pitch or onset) | 23 | 35 |
| half written (a stop alone, or a tie on another pitch of the chord) | 4 | 13 |

Extra ties: Polish 35 (gold has nothing 12, gold has a slur there 8, gold's note is not there 15); Spec 5 100 (gold has
nothing 52, gold has a slur 31, gold's note is not there 17).

**The crossed-slurs bug.** 27 of Spec 5's 43 "slur runs past the next note" are on one page (31761040752289 p195), a
held E2-B2 pedal tied bar to bar under a moving inner voice. The reader writes it as `slur:start` on the chord and
`slur:stop` on the next bar's chord: a same-pitch slur that `ties_from_slurs` would turn into a tie. But
`page_musicxml.pair_slurs` closes each stop against the latest slur open *on its staff*, in document order, which is
voice by voice within a bar. Bar 4: voice 5's D#3 opens slur 1, voice 6's E2-B2 opens slur 2. Bar 5: voice 5's F#3
stop closes slur 2 (the pedal's), voice 6's E2-B2 stop closes slur 1. Both slurs are now wrong, and the tie rule sees
neither. Pairing within the voice first, then the staff, undoes it: done and measured, see Log (Spec 5 -0.033
[-0.073, -0.006], 9 pages better, none worse; Polish -0.003, n.s.; pooled -0.018 [-0.040, +0.001]). The same
crossing shows in the slur tables as extra slurs whose ends are in different voices (Spec 5: 27).

**Slurs.** Polish: 1,424 gold slurs, 1,124 right (78.9%); Spec 5: 2,384, 1,843 (77.3%).

| | Polish | Spec 5 |
|---|---|---|
| one end on another note (span) | 174 (last end elsewhere 120) | 260 (last end elsewhere 148) |
| missing: no arc drawn | 105 | 211 |
| missing: we wrote a tie | 15 | 48 |
| missing: its first note is not ours | 6 | 22 |
| extra: gold has nothing there | 61 | 79 |
| extra: gold has a tie there | 18 | 39 |

- Undrawn slurs are of every length: to the next note 53 / 85, over 2-4 notes 30 / 69, over 5+ 20 / 52. On Polish
  26 of them are grace-note slurs (the readers draw grace slurs about half the time: EXPERIMENTS.md 2026-11-22 night).
- Extra slurs where gold has nothing are mostly short (next note or 2-4 notes). Not checked by eye this time; on
  2026-11-08 the remaining extras on 057 and 022 were small slurs on a faint scan. On Spec 5, 27 extra slurs run from
  one voice to another: the crossed-pairing signature.

**So, by cause, for ties and slurs together:**
1. *The reader puts an arc's end on the wrong note* (slur spans; slurs past the next note): the largest. Seen before
   (2026-11-13: one end missed or moved, far more often than a whole slur missed). In two-voice staves the slur also
   goes to the other voice (2026-11-22 night, by eye: 037 b15, 060 b14 and b27, 077 b15).
2. *Page assembly crosses slurs of two voices on one staff* (`pair_slurs`): a deterministic bug, concentrated
   (Spec 5 p195), also feeding the tie misses.
3. *Arcs not drawn at all*: 42% of Polish's missing ties, 21% of Spec 5's; three quarters of missing slurs.
4. *Arcs on notes we got wrong*: about a fifth of missing ties, a few slurs.
5. *Two arcs from one note* (a tie and a slur): the reader writes one. 24 ties.
6. *Partial chord ties*: page rules only tie a chord whose every note goes on (a shared-pitch version made a false
   tie on 049, 2026-11-08). 24 / 19.
7. *Tie against slur confusion*: tie read as slur (8 / 31 extra-tie-where-gold-slurs is the reverse), slur read as
   tie (15 / 48). Smaller than it was before the page rules.

## Other kinds

- **Beams.** A third of beam cost on Polish and 40% on Spec 5 is on notes whose length is also wrong. Spec 5's is
  mostly "changed": the gold's beam groups against the reader's. 2026-11-22: kern cannot beam across spines, so the
  gold had cross-staff beams unbeamed; `spec5_print_fixes.jsonl` fixes six pages (811 of 1,507 cost there); left by
  eye: Czerny 049/059, 071, Heller 038, 138300 009 (about 190); and Op. 53 p017's gold has 28 beam marks on 735
  sixteenths. Earlier, Polish: thick beams read as an extra level ("Thick beams and round heads in training"), open beam groups in
  gold (`beams_closed`), beams lost by staff moves (gold bug, fixed), one beam too many (`extra_beams_dropped`).
- **Articulations.** Missing outnumbers extra (staccato 55 / 32 and 156 / 72; accent 47 / 8 and 86 / 22). Polish's are
  concentrated on 065 (handwritten); Spec 5's spread over 72 pages. Strong accents on Spec 5: 49 missing even after
  the 117 `strong_accent` print fixes of 2026-11-22. 2026-11-08: reading misses and false dots, not placement.
- **Grace notes**: the grace note's pitch or look (68 / 93) and its slash; concentrated (Polish 091, Spec 5 138300
  p014, Op. 67 p011, "colour" pp. 005-006).
- **Ottavas**: few pages; on Spec 5 mostly extra (64 against 24 missing). 2026-11-14: the staff model wrote none; the
  seq reader does.
- **Marks the vocabulary cannot write**: inverted mordent 6, mordent 1. Everything else has a token.

## Earlier work on marks (from EXPERIMENTS.md)

- **Page rules for arcs** (`eval/page_musicxml.py`): `pair_slurs` (numbers slurs, stop closes the latest open on its
  staff); `ties_from_slurs` (2026-11-08, P10: a slur to the voice's next event whose notes all go on becomes a tie;
  ties found 215 to 310 of 396 on Polish; carried accidentals and accents fixed the same day); `mend_ties` (P9);
  `ties_across_system_breaks` (2026-11-08); `ties_switching_voice` and `voice_switches_over_breaks` (2026-11-22
  night); `slurs_from_ties_between_chords` (2026-11-22 night). Refuted: closing orphan slur stops against the other
  staff (2026-11-08).
- **Gold**: one slur per chord in Print gold (`one_slur_per_chord`, 931 extra marks gone); grace slurs added where the
  edition draws them (46 overrides, 2026-11-22 night); Spec 5 beam and strong-accent print fixes (2026-11-22 night).
  Skipped ties, 12-case sample (2026-11-22): no gold errors; 5 follow a wrong note, 2 read as slurs, 3 true skips.
- **Training labels** (2026-11-13): ties and slurs follow the rule in every source (tie-like slurs 2-4%); arcs open at
  a system's edge are 10% of arcs; GrandStaff dropped its open ties, so such systems are now left out.
- **Attention** (2026-11-14): the decoder looks at an arc's end note no less when it gets the arc wrong.
- **Previous doc**: "Slurs, ties and marks" (2026-11-22, https://claude.ai/artifact/UeKrc9CcMNEAbU4RjmGrtH), on the
  authors' metric.

## Open questions and next experiments

1. ~~Pair slurs within each system, by voice first; over a break only what each system left unpaired~~: done in the
   working tree, adopted by the rule (Log: pooled -0.022 [-0.040, -0.008], no page worse). Not yet committed.
2. ~~A tie under a slur~~: not a certain rule (a slur over repeated notes need not hide a tie); dropped under the
   rule above. Left to the model and data. Where our slur starts on a note and the voice's next event repeats its pitches inside the
   slur, add the tie and keep the slur (gold has both on 24 such notes). Check for repeated notes the print slurs
   without a tie before adopting. The training data nearly lacks this pattern (Log): 0.2-0.3% of tie starts in the
   PDMX and MuseScore sets carry a slur start too, against 6-8% in the dev gold. Their sources are the same (0.5% in
   raw PDMX MusicXML), so it is the data, not the builder; OLiMPiC (4.5%) is the one set that has it.
3. ~~Partial chord ties~~ (measured, rejected; not certain either): tie the shared pitches when the slur's next event keeps some of them (the
   2026-11-08 shared-pitch rule, rejected for one false tie on 049, measured again on both sets). Training has them
   (19-22% of tied chords in every set but GrandStaff's 4%; dev gold 19% and 32%): not a data gap.
4. **Slur ends on the wrong note**, sorted (Log): one note off, a system break between the ends, the other voice, 4+
   notes off. Next: the system-break group (ours runs on into the next system in 25 of 33 and 42 of 45): whether a
   start left open at a system's end pairs with an unrelated stop in the next system, which a page rule could stop.
5. **Arcs not drawn**: 6 of 7 Spec 5 cases checked by eye are printed plainly and gold is right: reader misses.
   Model side. A slur starting where another ends is missed about twice as often as others.
6. **Beams on Spec 5**: the remaining cross-staff pages as print fixes; then what is left is the reader's grouping.
7. **The model side of arcs (#1 of the root-cause table): find the root cause before trying fixes.** Steps a-c
   have run (`runs/analysis_2026-11-24/arc_probe/arc_probe.py`; Log 2026-11-25): renders near-perfect, OLiMPiC scans
   poor for ties. Not a root cause yet: questions 8 and 9. The steps as planned:
   a. *Arc recall by source*, free reading on crops with system labels: the spec 4 renders clean and degraded (exact
      labels, unseen scores) and OLiMPiC dev scans. Renders near-perfect and scans poor: the images (scan quality,
      engraving style). Renders poor too: the reader itself.
   b. *How close the misses were* (teacher-forced, as the voice-entry probe): at each gold arc token the reader got
      wrong, the probability and rank of the right token. Near misses: calibration, which decoding can reach (a bias on
      arc tokens, the beam). Never considered: perception.
   c. *Which arcs*: miss rate by the arc's size at the reader's input (length and height in pixels, stroke width at
      input resolution), above or below, crossing beams or stems, starting between two notes.
   d. *A causal render test*, if c points at visibility: the same scores rendered with heavier arcs (as EXPERIMENTS.md "Right pitch,
      wrong time: beam thickness" did for beams), read before and after.

8. **Are the OLiMPiC scans different from our renders musically or visually?** (the user, 2026-11-25) Unusual uses of
   ties and slurs, or only another engraving? Plan (not run): the same probe on one piece of music drawn several ways,
   same crops, scored arc by arc. OLiMPiC dev v2 has the pairs: 1,418 systems are in both `scanned` and `synthetic`
   (MuseScore), 1,413 with identical labels.

   | images | music | engraving | print and scan | a step down from the row above is |
   |---|---|---|---|---|
   | our renders (two voices, clean) | PDMX | Verovio | clean | |
   | OLiMPiC labels drawn by our renderer | OLiMPiC | Verovio | clean | the music |
   | OLiMPiC synthetic | OLiMPiC | MuseScore | clean | the engraver |
   | OLiMPiC synthetic, degraded | OLiMPiC | MuseScore | our degradation | synthetic noise |
   | OLiMPiC scanned | OLiMPiC | old print | real scan | real print and scan (or the print differs from the label) |

   Caveats: the reader trained on OLiMPiC synthetic (other songs), so MuseScore's look is familiar; the print may
   really differ from the label, so arcs right on synthetic and missed on the scan get checked by eye.
9. **Is there a pattern to the OLiMPiC ties and slurs missed that the read ones do not have?** (the user, 2026-11-25)
   Plan (not run): one row per arc with what the reader wrote instead (slur for tie, nothing, the other note, one end
   only) and whether the page rules would repair it; musical features from the label and visual ones from the image;
   compare missed against read arcs within a song, since misses cluster by song; check the leading features on songs
   held out and by eye on a blind mix of missed and read arcs; then change that one feature in a render and see whether
   the misses appear.

## Log

Dated sections, newest last. Each also updates the summary above where it changes the picture.

### 2026-11-24: marks under Voicing, and ties and slurs arc by arc

Rescored the dev sets with Voicing (`runs/analysis_2026-11-24/voicing_rescore/rescore.sh`: `ned_costs.py --whole-page`
with each set's print fixes; best recipe and dpo_control at beam 4 alone). Best recipe, mean page cost: Polish 3.08
(4.67 on the authors' default), Spec 5 3.80 (6.77). The new classifier (`error_types.py`) names Voicing's own edits
(whole voice added or dropped, pitch edited in place, a chord's pitch added or dropped, spaces) and stops on any it
does not know; the old one filed them under marks. `marks.py` splits the marks by kind, direction and page; `arcs.py`
matches ties and slurs arc by arc on the scored two-staff pages (Polish 47 compared, 2 left out for bar counts;
Spec 5 85, 5 left out). Voices in `arcs.py` are ranked within each bar, since music21 gives a one-voice bar no
voice: a first version that used music21's voice ids called most ties "into another voice". Tables in this file's
summary sections; raw output `error_types.best.txt`, `marks.best.txt`, `arcs.best.txt`. The crossed-slurs bug was
found from the page-195 examples (tokens of bars 4-7 and 38-39 against the kern).

### 2026-11-24 (later): pair_slurs by voice, the training data, wrong ends and undrawn arcs

**pair_slurs by voice first** (`eval/page_musicxml.py`; 3 new tests in `test_page_musicxml.py`, 86 pass, two of them
fail on the old version). A slur stop closes the latest slur open in its own voice, or failing that the latest on its
staff (a slur from one voice to another). Measured on the best recipe's readings re-joined with the old and the new
`page_musicxml` (`runs/analysis_2026-11-24/pair_slurs/measure.sh`; the old join reproduces the saved pages byte for
byte), scored with Voicing:

| | before | after | after - before | pages better / worse |
|---|---|---|---|---|
| Polish | 3.079 | 3.077 | -0.003 [-0.023, +0.020] | 5 / 3 |
| Spec 5 | 3.797 | 3.765 | -0.033 [-0.073, -0.006] | 9 / 0 |
| pooled | | | -0.018 [-0.040, +0.001] | |

Spec 5 cost 11,903 to 11,839: p195 133 to 99, the three pages of 31761040752289 next to it (222, 223) and five more;
by edit kind extra slurs -29, missing ties -23. Polish 3,394 to 3,387; 062 +6 (two voices crossing the staves, long
slurs that are wrong either way), 088 -6, 083 -4. Not adopted yet: the pooled interval just reaches zero.

**Training data** (`runs/analysis_2026-11-24/arc_labels/count.py`, 10,000 crops a set; dev gold from the parsed
kern):

| set | tie starts | of them with a slur start too | tied chords | tied in part |
|---|---|---|---|---|
| OLiMPiC written | 20,374 | 4.5% | 6,274 | 23% |
| GrandStaff v2 | 7,809 | 0 (no slurs) | 1,720 | 4% |
| PDMX (pdmx, beams, round, marks) | about 17,500 | 0.3% | about 5,550 | 19-21% |
| MuseScore | 14,607 | 0.2% | 4,854 | 22% |
| Smashcima | 16,445 | 0.2% | 5,341 | 19% |
| dev gold: Polish / Spec 5 | 488 / 784 | 7.6% / 5.7% | 127 / 214 | 19% / 32% |

Raw PDMX MusicXML (300 scores): 0.5% of tie starts carry a slur start: the sources lack it, not the builder.

**Slurs with one end elsewhere** (`voicing_rescore/arc_cases.py`, cases in `arc_cases.*.jsonl`):

| | Polish (174) | Spec 5 (260) |
|---|---|---|
| one note off | 18% | 32% |
| 2-3 notes off | 14% | 6% |
| 4+ notes off | 33% | 13% |
| a system break between our end and gold's | 19% (ours longer 25 of 33) | 17% (42 of 45) |
| our end in the other voice, same bar | 11% | 15% |
| our end on the other staff | 0 | 13% |

The last end is the wrong one more often (69% and 57%). Our wrong end is a note gold has in 95-96%. By eye (Spec 5):
an arc starting between two notes put on the neighbour (Op. 53 p005, Heller 036), and a grace slur ended on the main
note's other voice (BSG p008).

**Arcs not drawn** (no arc of ours at either end, both notes ours): Polish 102 slurs and 26 ties, Spec 5 205 and 15.
Slurs: to the next note 41-49%, 2-4 notes 29-33%, 5+ 20-24%; a quarter of Polish's are grace slurs; half in bars of
2+ voices (no more than slurs in general); system edges not over-represented. Gold slurs that start where another
ends (12% and 6% of slurs) are missed 21% and 27% of the time against 12% and 16% for the rest. Undrawn ties are
mostly in bars of 2+ voices (88% and 60%); Polish 096 holds 10. By eye, 7 Spec 5 slurs (`runs/analysis_2026-11-24/
arc_eye/`, crops by `crop.py`): 6 printed plainly with the gold right (a five-bar phrase slur in Heller 020, short
slurs over a moving inner voice in Op. 30 006, a chord slur in Op. 38 008, two slurs starting where the previous
end in the BNE p039, a grace slur in Op. 38 008); one too cut off to judge. Reader misses, not gold.

### 2026-11-24 (night): slurs paired per system; partial chord ties rejected

**Why the voice-first pairing hurt Polish 062.** Four long phrase slurs cross a system break, and the reader numbers the
voices afresh in each system (a slur starts in voice 2 and stops in voice 1 or 5). By voice first, their stops closed
other open slurs. Voice numbers are reliable within a system, not across a break.

**pair_slurs, second version** (`eval/page_musicxml.py`: `pair_slurs`, `notes_by_system`, `paired_within`,
`take_latest`, `number_slurs`; 3 more tests, 89 pass, the run-on test fails on the old code). Within each system a stop
closes the latest open slur in its voice, else on its staff. Over a break only marks each system left unpaired are
matched: a start still open at a system's end closes with a stop the next system could not pair, by staff alone; a
start with no such stop stays open (a half arc, or a slur to the next page; music21 ignores it, as the old code did)
and can no longer close a stop systems later. A stray stop goes, as before. Best recipe re-joined, Voicing:

| | before | after | after - before | pages better / worse |
|---|---|---|---|---|
| Polish | 3.079 | 3.067 | -0.013 [-0.027, -0.003] | 6 / 0 (062 -1) |
| Spec 5 | 3.797 | 3.766 | -0.031 [-0.065, -0.007] | 12 / 0 |
| pooled | | | -0.022 [-0.040, -0.008] | |

By edit kind: Polish slur spans -12, extra slurs -6, missing ties -4, missing slurs +6; Spec 5 extra slurs -30,
missing ties -21, spans -19, missing slurs +7. Adopted by the dev-set rule; uncommitted.

**Partial chord ties, two ways** (against the version above; working tree reverted after):
- tie the shared pitches and drop the slur: Polish -0.003 [-0.018, +0.014], Spec 5 +0.011 [+0.001, +0.022] (false ties
  +26, slurs lost +36);
- tie the shared pitches and keep the slur: Polish +0.000, Spec 5 +0.003 [-0.004, +0.010] (24 ties found, 32 false).
A chord slurred into one that keeps some of its notes is a tie about as often as not: no certain rule. Rejected, and
under the user's rule it would not be allowed anyway.

### 2026-11-25: the arc probe, renders against OLiMPiC scans

`runs/analysis_2026-11-24/arc_probe/` (`arc_probe.py`, `tally.py`; rows `dpo_control.jsonl`, `dpo_control_rest.jsonl`).
dpo_control, greedy, no page rules. An arc end is missed when its note was read and the mark was not.

| set | ties missed | slurs missed | right mark is the first choice, fed the label | marks invented, per label mark |
|---|---|---|---|---|
| two-voice renders, clean (371 crops with rows) | 0.9% of 1,086 | 1.6% of 250 | 98.9% | 1.2% |
| two-voice renders, degraded (first 300; 287 with rows) | 0.8% of 856 | 1.0% of 202 | 99.0% | 0.9% |
| OLiMPiC dev v2 scans (first 300; 238 with arcs) | 24.1% of 754 | 6.2% of 2,069 | 93.5% | 9.7% |
| the same, without the probe bug below | 22.1% of 733 | 6.0% of 1,988 | | |

- *Our synthetic degradation costs arcs nothing.*
- *Of OLiMPiC's 311 misses, 50% are rank 0 when fed*, 39% rank 1: half are lost to what the reading wrote before.
- *Another 23% of OLiMPiC's slur ends (613 of 2,694) have no matching note in the free reading*, in 50 crops; fed, the
  mark is first choice for 98%. Likely timing errors (not checked).
- *Ties miss by song, from 0% to 86%.* The 300 crops are 20 of dev's 100 songs, and one song (5652250) holds 236 of
  the 733 tie ends with a 1% miss rate; the other songs together miss 32.0% of 497.
- *The label mix differs a lot from the renders'.* Ties: on chords 85% (renders 72%), over a barline 57% (12%), in a
  2+ voice staff 21% (58%), partner outside the crop 10% (0%). Slurs: 25% on chords (3%). So the sets differ in music
  as well as in look, and this run cannot separate the two (question 8).
- *By eye, two crops only.* 6264558 p7-s4: the missed ties are grace notes tied to their chord (an unusual use; the
  synthetic draws the same). 5098678 p3-s1: ordinary chord ties, printed plainly.

**Probe bug found by eye:** notes are matched by staff, pitch and onset, and a tied grace note shares all three with
its main note (as do unisons), so an end can be scored against the wrong note. It affects 21 OLiMPiC tie ends (95% counted
missed) and 81 slur ends; ties under 10 staff spaces, 57% missed of 92, are 48.7% of 76 without it. The render sets
have no tie of span zero. Not fixed yet; needed before questions 8 and 9.

**Limits.** "Missed" does not say what was written instead: a tie written as a slur counts, and `ties_from_slurs` may
repair it on the page, so 22% overstates what reaches the score. The scans' labels have not been checked against
the print.

### 2026-11-25 (afternoon): the same music drawn five ways; ties moved to a slur's place

`runs/analysis_2026-11-25/arc_pairs/`: `read_crops.py` keeps each crop's label, free reading and fed probabilities;
`page_arcs.py` and `arcs.py` compare whole arcs (grace notes kept apart: the probe bug above), `five_ways.py` the same
arcs across sets. **After the page rules** (reading and label both through `joined_musicxml`); dpo_control, greedy;
arcs with both ends in the crop. The four OLiMPiC rows are the same 2,932 ties and 4,101 slurs (1,412 systems, 85 and
92 songs); intervals over songs.

| images | ties right | slurs right |
|---|---|---|
| our renders, two voices (other music; 600 crops) | 98.0% [96.3, 99.4] | 97.2% [92.1, 99.6] (218) |
| OLiMPiC music, Verovio | 93.9% [92.1, 95.7] | 88.5% [85.1, 91.6] |
| the same, MuseScore | 96.4% [94.5, 97.9] | 89.8% [86.7, 92.9] |
| the same, MuseScore through training's degradation | 96.6% [94.7, 98.0] | 90.0% [86.9, 93.0] |
| the same, real scan | 89.3% [85.3, 92.5] | 83.1% [79.9, 86.4] |

Question 8: **both.** The scan costs about 7 points on each (ties 96.4 to 89.3, slurs 89.8 to 83.1) with the music
fixed; the music costs slurs about 9 (two sets of other selection, so a rough figure) and ties 2-4. The engraver and
our synthetic degradation cost nothing. Of the ties' scan cost, 4.0 points are notes not there (pitch or onset wrong),
the rest the arc itself.

- *Before the page rules* ties read as slurs go 1.2% (MuseScore) to 13.7% (scan); the rules repair all kinds but
  **partial chord ties** (part of the chord goes on): right after the rules 94.8% on MuseScore, 68.8% on the scan, 3.3%
  and 19.7% left slurs (209 and 208 ties). All six swapped ties checked by eye were partial.
- **Causal test** (`build_tie_looks.py`): the Verovio systems redrawn with only the tie curves moved. Read as a slur
  before the rules: as drawn 0.2%, tips 0.6 interline out over the heads 1.5%, curve lifted 0.6 11.7%, both 24.1%
  (scan 13.5%). Partial chord ties left slurs after the rules: 1.4% to 47.6%. So the reader tells a tie from a slur by
  where its tips sit, and the same arc in a slur's place is read as a slur. That this is what happens on the scans is
  supported by eye (3 songs that swap half their ties against 3 that never do; the first have tips over the heads and deeper curves,
  but also longer ties), not proven.
- *Eye check of scan misses (right on MuseScore).* Undrawn slurs: 7 of 8 printed plainly, 1 the label draws slurs the
  print does not. "One end" slurs: most of the 6 looked at are not clean reader errors (timing, grace slurs sharing a place,
  a label pairing, an end the print draws elsewhere), 1 clean miss. So the "one end" share is an upper bound.
- *Cross-staff slurs*: 187 of 4,508 label slurs start and stop on different staves in one voice and `pair_slurs` (by
  staff) drops them. The dev golds hold none (kern), so nothing to gain there.

### 2026-11-25 (afternoon, later): neighbouring ink, slur supply, wrong start, slur shapes; arc cases for training

Runs in `runs/analysis_2026-11-25/` (`bleed/`, `wrong_start/`, `arc_pairs/`, `arc_cases_set/`, `tie_finetune/`). Arcs after the
page rules unless said; dpo_control, greedy; OLiMPiC dev scans and pairs as above.

- *Ink of the neighbouring systems* (the user's question; scans have it at the bottom edge 66% of the time against 27% on
  MuseScore, 100% and 98% at the top): whitened with a connected-component mask (imperfect: some left, some text lost). Ties right
  -0.3 [-1.1, +0.3], slurs right -0.5 [-1.4, +0.2]: no effect found.
- *Slur supply* (`slur_supply.py`, the dpo_control mix by weight): OLiMPiC's MuseScore renders are 10.3% of the crops and
  **57.6% of the slurs** (0.99 a bar, every other set but `unmarked` 0.00-0.10 and musicorpus 0.42). Ties are spread
  (OLiMPiC 12%). So slurs are learned mostly from one clean look.
- *Musically*, OLiMPiC's dev music is in the mix's OLiMPiC songs (same rates: slurs 0.78 against 0.80 a bar, from
  chords 34 and 32%, ties over a barline 33 and 37%). On clean MuseScore slurs are 89.9% right, worst where a slur starts where another
  arc ends 75% (183), a grace slur 74% (257; partly the comparison: graces share a place), 2+ voices 86%.
- *Wrong start* (`wrong_start.py`: label and the same sequence with one arc as the other kind, scored teacher-forced; ties 1,260,
  109 of them partial; 97 slurs to the next event sharing a pitch). At the start chord the right kind is likelier for 82.7%
  of ties on scans (99.0% on MuseScore); over the whole sequence 86.4% (fixes 4.8, breaks 1.1). Of the 209 the free
  reading swapped: start 22.0%, after the start 64.1%, whole 36.8%; single-to-single 15.3 / 52.9 / 20.0%. The reader does not
  recognize a slur between two equal pitches as wrong once it has written both: it has not learned to use the
  later note. So reranking would gain about 4 points of raw ties (7 of partial ones); whether a neutral start, the
  kind declared at the stop, would teach it is untested.
- *Slur shapes on Verovio* (slurs only, the rest the same): right as drawn 88.5%, ends 0.8 interline short 78.2%, curve 1.0 further
  75.2%, both 66.4% (scan 83.2%). The reader is sensitive to a slur's place, undrawn and misplaced alike; prints looked at
  set ends close, so the look to blame is not named. Half as deep and 0.35 interline nearer: 77.0% (paired against as drawn -11.3 [-13.3, -9.3];
  some curves then touch the heads). Every change of slur shape tried, nearer or farther, costs 10-22 points.
- *Fine-tune on ties in varied places* (`tie_finetune/`, 3,000 steps at 5e-5, crops alike but the tie curves, half moved; control the same crops unmoved):
  ties read as slurs before the rules on scans -3.0 [-4.4, -1.9] against the control, ties right after them +0.8 [0.0,
  +1.8], slurs -0.8 [-2.1, +0.3]. On the Verovio ties in a slur's place swaps went 27.2% to 14.3%: half learned. Longer runs queued.
- *Arc cases* (`build_arc_cases.py`): 11,334 PDMX systems with added phrases, chained and double slurs, slurs from chords and
  in every voice, partial and whole chord ties (1.4 slurs a bar on a 60-score sample); drawn plain or with ties and slurs in varied places; labels alike in both.
  Fine-tuned as above, running.

### 2026-11-25 (evening): the arc-case arms, no gain on scans, and what that can and cannot say

`runs/analysis_2026-11-25/arc_cases_set/`. Three fine-tunes of dpo_control, 3,000 steps at 5e-5, each with the OLiMPiC written v2
training set: control (PDMX systems without added arcs, tie_finetune/ft_plain), arc cases drawn plain, arc cases drawn
in varied places. OLiMPiC dev, after the page rules, same arcs in all:

| | scans: ties right | slurs right | MuseScore: ties right | slurs right |
|---|---|---|---|---|
| dpo_control | 89.7% | 83.2% | 96.4% | 89.8% |
| control fine-tune | 89.8% | 84.0% | 96.8% | 92.4% |
| arc cases, plain | 90.2% | 83.6% | 96.8% | 92.1% |
| arc cases, varied | 90.6% | 83.3% | 96.9% | 91.5% |

Paired on scans: arc cases plain against the control, ties +0.4 [-0.7, +1.6], slurs -0.4 [-1.8, +0.6]; varied against plain, ties +0.5 [-0.4, +1.5], slurs -0.6
[-1.7, +0.4]. Varied against the control: tie/slur swaps -0.34 [-0.67, -0.09]; partial chord ties (212) 65.9 to 72.2%
(not tested). No gain for slurs.

**Check that the looks were learned** (first crops of the Verovio slurs drawn far, 372 systems every reading has, 1,938 slurs): one end wrong
plus undrawn: control 16.9%, arc cases plain 16.1%, varied 15.2%, dpo_control 16.1% (9.1 undrawn, 7.0 one end). The varied
arm has not learned the far slurs, so its null result on scans says little about whether varied looks help; it says
3,000 steps at this rate did not teach them. The same holds in part for the ties (half learned). Longer runs (8,000 steps at 1.5e-4): ties (tie_finetune) running,
the arc-case arms queued with the tie control as theirs.

### 2026-11-25 (evening, later): a generic arc, repaired by pitch (the user's idea), tested without training

`runs/analysis_2026-11-25/generic_arc/`.

- *How far the pitches decide the kind* (`pitch_decides.py`; arcs between neighbouring events of one lane; OLiMPiC dev
  labels, 5,632 arc groups): single to single with another pitch, and chords sharing no pitch: slur 100% (1,331).
  Single to single, same pitch: tie 94.7%, slur 5.3% (492). Whole chord goes on: tie 83%, slur 9%, both 8% (1,043).
  Part of the chord goes on: tie 42%, slur 37%, both 22% (274). Not the next event: tie 9%, slur 91% (2,492). So "different notes"
  is certain; "same notes" is not (about 1 in 20 of the single ones, 17% of whole chords, per OLiMPiC's labels, not checked by eye).
- *The partial-chord prior differs between sources*: tie 91% in PDMX training (265), 31% in OLiMPiC training (830), 42% in OLiMPiC dev.
- *Ceiling* (`ceiling.py`; scans, after the page rules): marks of either kind at both ends of 92.4% of ties (89.3% right) and
  85.9% of slurs (83.1%): perfect kinds would add at most 3.1 and 2.7 points. Before the rules 15.7% of ties: the rules
  already collect nearly all of it.
- *Merging the probabilities at decode* (`read_merged.py`: tie and slur marks of one end count together, the likelier
  written; kinds left to the page rules): 30 of 1,413 readings change; ties right +0.1 [-0.2, +0.4], slurs +0.1 [0.0, +0.2]. The vote is not split.
- *Longer tie fine-tune* (8,000 steps at 1.5e-4, half the crops' ties moved; its control still training): ties moved to a slur's place on
  Verovio are now read as slurs 9.6% of the time (24.0% before, 14.3% short), but on scans 13.3% (13.7% before; short control 15.2%). Read
  against dpo_control this looked like no effect on scans; against its own control it is one (next entry).

### 2026-11-25 (night): the longer tie fine-tune against its control

`tie_finetune/ft_long_moved` and `ft_long_plain` (8,000 steps at 1.5e-4; the same systems, half the crops' ties moved or
none). OLiMPiC scans, arcs compared in 1,413 systems:

| | ties read as slurs, before the rules | ties right, before | ties right, after | slurs right, after |
|---|---|---|---|---|
| dpo_control | 13.8% | 71.1% | 89.4% | 83.2% |
| control (plain crops) | 17.3% | 68.5% | 88.9% | 83.9% |
| moved ties | 13.5% | 74.1% | 89.3% | 83.2% |

Moved against control, paired: before the rules swaps -3.9 [-6.2, -2.2], ties right +5.7 [+2.1, +9.7]; after the rules ties right +0.4 [-0.9, +1.9], swaps -0.3
[-0.8, +0.2], slurs right -0.8 [-1.7, +0.2]. On Verovio ties in a slur's place: control 30.9%, moved 9.7%. So the moved
look was learned (69% of those swaps gone) and about a quarter of the scans' swaps went with it (17.3 to 13.5%). **Tie placement explains a part of the
scans' tie/slur swaps, not most of it**, and nothing measurable after the page rules; partial chords 67.6% and 70.9% right (213, not tested). Training on
more plain Verovio and MuseScore crops made the swaps worse (13.8 to 17.3%): the clean looks teach the tip cue.

### 2026-11-25 (night): the longer arc-case arms

`arc_cases_set/ft_long_plain`, `ft_long_varied` (8,000 steps at 1.5e-4), control `tie_finetune/ft_long_plain` (the same
PDMX systems without added arcs). OLiMPiC scans after the page rules, 1,413 systems:

| | ties right | slurs right |
|---|---|---|
| dpo_control | 89.4% | 83.2% |
| control | 88.9% | 83.9% |
| arc cases, plain | 89.6% | 84.7% |
| arc cases, varied looks | 90.2% | 83.1% |

Paired: plain against control, ties +0.7 [-0.7, +2.3], slurs +0.7 [-0.4, +1.9]; varied against plain, ties +0.5 [-0.5, +1.5],
**slurs -1.8 [-3.4, -0.5]**. Slurs drawn far (Verovio, 2,007 slurs, first 400 crops): right control 79.6%, plain 81.2%,
varied 83.3%: the varied look was learned a little, and on scans it costs slurs. 159 of 300 slurred, untied varied crops differ from their plain twins;
the moves are mostly small (by eye, 3 crops), so "far" is at the edge of what was trained. Added arcs drawn plain: no
significant gain. **Neither more slurs nor slurs drawn in varied places helps scans**; the random looks hurt. The
slurs' scan cost (about 7 points) is still unexplained. Next: measure real scan arcs (where the reader misses them
against where it reads them) rather than simulate looks.

### 2026-11-25 (night, later): where the scans lose slurs

`arc_pairs/slur_eye.py` (sheets in `slur_eye/`), `slur_crowding.py`, `slur_classes.py`. Slurs right on the MuseScore twin and
missed on the scan (295; 16 looked at by eye, bars zoomed): 14 printed plainly and missed by the reader, 2 too unclear
to tell, no clear label error. Recurring: slurs over staccato notes (3), grace notes (3), a tie on the same notes (2),
long slurs over a barline (3), two voices (2).

By class (notes read, after the page rules, all slurs of the paired systems):

| | MuseScore missed | scan missed |
|---|---|---|
| a tie inside it, same staff (405) | 9.9% | 29.9% |
| over a barline (392) | 8.4% | 19.4% |
| first note a grace note (198) | 20.9% | 32.3% |
| none of these (3,016) | 2.5% | 6.9% |

Pooled over songs, articulations under the slur do not matter (odds ratio 1.1); a tie inside it (2.2), a barline (2.1)
and a grace first note (2.0) do. Those three classes are 23% of the slurs and 53% of the scans' misses (182 of 344).
By share of the scan cost: a tie inside about 29%, a barline 15%, grace 8%, the rest (a general 4.4 points) about half.

**A tie inside a slur, causally:** on the Verovio renders, moving only the ties to a slur's place makes slurs with a tie inside
missed +6.6 points [+2.7, +11.4] and leaves the others (-0.4 [-1.0, +0.4]); on scans, the fine-tune that learned moved ties
makes them worse, +5.7 [+1.9, +8.8] against its control (others +0.1). When ties and slurs look alike, a slur over a tie is
lost to it. Of the scans' 121 such misses, 82% keep the tie right; 44% are a slur on the tie's own notes written as the
tie alone (one arc where the print has two), 46% the slur's other end elsewhere. That ties to #5 of the root-cause table (a tie and a slur
from one note, nearly absent from training: 0.2-0.3% of tie starts outside OLiMPiC).

Not explained yet: the barline and grace classes on scans, and the general 4.4 points.

**The barline and grace classes, and the rest** (`class_paired.py`, `none_class.py`). Added arcs (arc cases, plain, against
the control) cut scan misses of slurs over a barline -3.6 [-6.4, -1.3] (short run) and -3.8 [-7.6, +0.3] (long); grace-start
slurs +8.2 [-1.8, +19.0] and -3.7 [-10.2, +4.0]: no reading; slurs with a tie inside +0.3 and -1.0, the rest +0.1 and +0.2. So
slurs over a barline respond to more of them in training (the MuseScore and PDMX sets have 10-17% of slurs over a barline,
OLiMPiC 14%; scans 19.4% missed against MuseScore 8.4%). The rest ('none', 2,879 slurs, 5.6% missed on scans against 2.5%
on MuseScore): pooled over songs, 2+ voices on the staff (odds 2.1) and slurs to the next note (1.8) matter a little; chords, density,
staff, length, slurs sharing an end do not; the scale at the reader's input is not small (interline 16.8 px median, none under 6).
The misses cluster by song (the top 10 of 87 songs hold 48% of them and 25% of the slurs): edition, not a feature of the slur we can name.
A fine-tune on ties under a slur on the same notes (ARC_FOCUS=tie_slur, 8,000 steps; control the long arc-case arm) is running.

### 2026-11-25 (night, last): ties under a slur on the same notes in training

`arc_cases_set/ft_long_tie_slur` (ARC_FOCUS=tie_slur: 25% of neighbouring shared pitches tied, half of them under a slur on the
same notes; 8,000 steps; control the long arc-case arm without it). Scans, slur misses by class, against its control: a tie inside +1.3
[-3.2, +5.0], over a barline -0.8 [-2.7, +1.3], grace +6.2 [-7.0, +16.7], the rest -0.6 [-1.6, +0.4]; against the plain control, over a
barline -4.6 [-9.0, -0.8] (the added arcs' effect again). Slurs on exactly a tie's notes (about 142):

| | MuseScore twin right | scan right |
|---|---|---|
| dpo_control | 88.7% | 66.0% |
| arc cases (long) | 91.0% | 68.3% |
| plus ties under slurs (long) | 91.6% | 68.1% |

**The reader can write a tie and a slur on the same notes**: 89-92% on clean renders, with or without many more examples. On
scans a third are lost however it is trained. Together with the causal tests above (ties drawn in a slur's place: slurs over
them lost; trained to take such arcs for ties: lost more on scans), the slur-over-a-tie loss is visual: on real prints the reader
cannot tell the two arcs apart, and Verovio's look teaches nothing that transfers. More data of this kind will not fix it; a
real-print look of ties and slurs together would be needed, or a check that a tie under a slur is kept apart (not certain, so not a rule).

## Summary of the arc root causes found on 2026-11-25 (OLiMPiC scans against their MuseScore twins, after the page rules)

1. Scans cost about 7 points on ties and on slurs with the music held fixed; engraver, synthetic degradation and neighbouring ink do not.
2. Ties: the reader tells a tie from a slur by where its tips sit (causal on renders); on scans that cue fails. The page rules
   repair most of it; what is left is partial chord ties (pitch cannot decide them: 42% tie in OLiMPiC dev, 91% in PDMX training) and
   wrong notes under ties (4 of the 7 points).
3. Slurs: half the scans' cost is in three classes (23% of slurs). A tie inside the slur (about 29% of the cost): the two arcs
   cannot be told apart on real prints (causal on renders; not a data gap: clean renders 89-92%). Over a barline (15%): responds to more
   examples (-3.6 to -4.6 points). Grace-note slurs (8%): no reading. The rest (half): clustered by edition, no slur feature found.
4. Not causes: a split tie/slur vote at decode (merging changes 30 of 1,413 readings), the reader not knowing ties from same pitches at the
   stop (it doesn't, but reranking gains about 4 raw points the rules already take), random arc shapes in training (hurt slurs -1.8).

### 2026-11-25 (late): the arc cases on the dev sets; the neutral arc start

**Dev sets** (`runs/analysis_2026-11-25/dev_check/`: greedy readings of Polish and Spec 5 pages by the long arc-case arm and its
control, scored with Voicing by `ned_costs.py`): Polish 3.909 to 3.624, -0.284 [-0.627, +0.009]; Spec 5 4.717 to 4.675, -0.042
[-0.292, +0.231]; pooled -0.128 [-0.329, +0.077]. Not adopted (the interval reaches zero). The arc edits themselves barely move
(ties missing -9 and -6); most of Polish's change is bars and voices, not arcs.

**Neutral arc starts** (the user's idea; `train/seq/neutral_arcs.py`, `LabelForm(neutral_arcs=True)`, `train_seq.py --neutral-arcs`,
`arc:start` added at the end of the vocabulary; 8 tests in `train/test_neutral_arcs.py`). An arc that closes in the crop starts
`arc:start`; its stop says tie or slur, written after both of its notes. An arc open at the crop's edge keeps its kind (nothing later in
the crop can tell). Pairing as the page rules pair: ties first by staff and pitch, then slurs by voice, else staff, among the starts
left. Round trip on labels (3,000 crops a set): OLiMPiC training 2,996, PDMX 2,999, arc cases 2,989, OLiMPiC dev 1,422 of 1,422
exact; the misses are orphan tie stops in the labels. A neutral start no stop takes is read as a slur and counted
(`read_crops.py` writes `unresolved_arcs`). Of the labels' arc starts, 91-99% become neutral. Running: the long arc-case arm again with
`--neutral-arcs` as the only change (`arc_cases_set/run_neutral.sh`), its control ft_long_plain.

**Neutral arc starts, result** (`arc_cases_set/ft_long_neutral` against `ft_long_plain`, the same run but for `--neutral-arcs`; OLiMPiC
scans, 1,413 systems). Worse, not better:

| | ties right before / after the rules | ties read as slurs, before | slurs right before / after |
|---|---|---|---|
| control | 70.6% / 89.5% | 16.5% | 81.9% / 84.6% |
| neutral starts | 70.8% / 89.1% | 16.2% | 80.2% / 82.4% |

Paired, after the rules: slurs right -2.3 [-3.6, -1.1], ties right -0.3 [-1.5, +0.6]; slurs with a tie inside missed +5.5 [+1.8, +9.1],
grace +7.0 [0.0, +13.0], the rest +1.3 [+0.3, +2.3]. Partial chord ties 69.3% to 66.0%. 679 neutral starts in 395 crops found no stop
(read as slurs; mostly the slurs' "one end" errors, 5.6% to 8.5%).

**What it shows:** deciding the kind at the stop, with both notes written, changes nothing about the kind: ties are still written
as slurs 16% of the time, now with `slur:stop` on a note of the same pitch as the start. The reader does not decide by the notes it
has written but by the look of the arc, wherever in the sequence it says so. And an arc whose kind is not fixed at the start
is closed less reliably: neutral starts left open by a missing stop cost slurs. The user's hypothesis (the order forces a blind
choice) is refuted for this reader; the kind error is visual, as the causal tests found. Not to be adopted.

### 2026-11-25 (night): the real-scan ceiling (the user's question: does real print fix it?)

`runs/analysis_2026-11-25/real_scans/`. OLiMPiC dev split by song (seed 0): dpo_control fine-tuned (4,000 steps at 1e-4, with
the OLiMPiC written v2 training set; the 741 systems weighted 6) on the **real scans** of 50 songs, against the same on those
systems' **MuseScore twins** (same music and labels, only the look). Both read on the scans of the other 50 songs (672
systems; 1,007 ties, 1,760 slurs). OLiMPiC dev is no longer an untouched measure after this.

| held-out scans | ties right, before / after rules | ties read as slurs, before | slurs right, before / after |
|---|---|---|---|
| dpo_control | 58.8% / 86.8% | 22.3% | 79.2% / 85.0% |
| fine-tuned on MuseScore | 58.5% / 87.1% | 27.5% | 82.0% / 84.3% |
| fine-tuned on real scans | 69.2% / 88.8% | 16.4% | 82.8% / 84.8% |

Real scans against MuseScore, paired: before the rules ties right **+10.6 [+7.1, +15.7]**, ties read as slurs **-11.0 [-16.4, -6.9]**; after
the rules ties right +1.4 [-0.3, +3.1]; slurs right +0.4 [-0.9, +1.7] (with a tie inside +3.9 missed [-2.5, +9.3], over a barline 0.0,
grace +1.5, the rest -0.7). Bars right in their voices: multi-voice **+4.0 [+1.3, +6.9]** (893), one-voice +3.2 [+0.1, +7.5] (1,561).

**Ties: real print teaches the look.** 741 real systems remove most of the tie/slur confusion the scans add (before the rules,
swaps 27.5% to 16.4%, where clean MuseScore readings sit at about 1%), so it is learnable from the image; the page rules had already taken
most of it, so the score gains little. **Slurs: not at this scale.** The slur-over-tie loss and the rest did not move with 741 real systems;
a bigger real set, or a cause other than the look, is still open. **Notes and voices**: real print helps reading in general (multi-voice
bars +4.0, one-voice +3.2), consistent with the voices' scan gap being general reading of the print, not voice structure.

**Slur misses, near or blind** (`slur_near_miss.py`; scans, slurs right on the MuseScore twin, fed the label): of the missed, the start is the
reader's first choice for 44-64% by class (lost to what the free reading wrote earlier), under 0.01 for 6-13% (not seen); median probability
0.2-0.5 against 0.9 on the twin. Where the start is not first, it prefers `tied:start` (65) or the next chord note (39). **Beam 4** against
greedy (500 crops): slurs right after the rules -0.6 [-2.1, +1.2], no class moves. The reader mostly sees these slurs, is unsure, and search
does not recover them.

### 2026-11-26 (night): what slurs lose to misread notes; the other marks on scans

**Slurs and the notes around them** (`arc_pairs/slurs_given_notes.py`; slurs right on the MuseScore twin): missed on the scan 8.8% where every note
of the bars it spans is right on the scan (2,707), 17.1% where one is not (1,125). By class, clean / not: a tie inside 24.9 / 30.8%, over a
barline 12.7 / 22.8%, grace start 25.7 / 40.0%, the rest 5.6 / 12.6%. If the misread bars did as well as the clean ones, about 93 of the
430 misses would go: **misread notes explain about a fifth of the scans' slur misses; the rest fail with every note right** (a tie inside most of all).

**Other marks, scan against MuseScore twin** (`arc_pairs/other_marks.py`; label notes found in the reading by pitch and order in the bar, grace kept
apart; right = the reading's note has the mark; split by whether every note of the bar is right):

| mark (scan count) | right: MuseScore / scan | in bars all right | in bars with a note wrong | added per mark |
|---|---|---|---|---|
| beams (18,102 notes) | 98.5 / 96.7 | 99.5 / 98.8 | 84.4 / 82.9 | 0.00 / 0.00 |
| staccato (3,696) | 95.0 / 92.8 | 95.3 / 93.4 | 89.4 / 88.0 | 0.01 / 0.04 |
| arpeggio (2,886) | 90.9 / 86.0 | 92.2 / 87.6 | 61.4 / 78.1 | 0.05 / 0.07 |
| accent (739) | 95.9 / 82.4 | 96.1 / 85.7 | 94.3 / 72.2 | 0.07 / 0.07 |
| grace note (625) | 89.9 / 80.0 | (by construction 100) | 54.9 / 56.7 | |
| strong accent (494) | 64.9 / 69.6 | 65.0 / 71.3 | 64.3 / 57.6 | 0.03 / 0.04 |
| fermata (223) | 91.1 / 87.0 | 92.4 / 90.8 | 71.4 / 59.3 | 0.05 / 0.02 |
| tenuto (141) | 89.7 / 78.7 | 89.8 / 79.8 | 88.9 / 75.0 | 0.02 / 0.16 |
| grace slash (141) | 100 / 95.0 | 100 / 99.0 | 100 / 86.7 | |

- **Beams on scans are downstream of note errors** (98.8% right in clean bars of the scan, 99.5% on MuseScore): Spec 5's beam cost is grouping
  and the gold's limits (Open question 6), not the print.
- **Accents and tenuti have a real-print gap** (accents 96 to 86% even in clean bars; tenuti 90 to 80%, and the scan invents 8 times as many):
  visual, like ties. Staccato, arpeggio and fermata lose 2-5 points.
- **Strong accents are a training gap, not a print gap**: about two thirds right on clean renders too (the Spec 5 strong-accent cost, 49
  missing after the 2026-11-22 print fixes, has the same look).
- Grace notes lost on scans sit in bars with misread notes (in those bars about 55% on both).

**Do the hard songs look different?** (`arc_pairs/song_looks.py`; 56 songs with 20+ slurs; Spearman over songs; chance reaches |rho| 0.27 one time in
20): slur miss rate against interline at the reader's input -0.03, staff-line thickness +0.10, ink grey +0.07, mid-grey share (binarized or not)
+0.07, sharpness +0.20: **no whole-image measure predicts which editions lose slurs**; what differs is not print quality in general but, as far
as the eye checks go, the slurs themselves. Ties read as slurs (26 songs with 15+ ties): thinner staff lines -0.48, the only one of note.

**Spec 5's beam cost, page by page** (best recipe, Voicing; 1,041 beam cost units on 60 pages). Of the 774 beams "changed", 381 are notes the
gold parses as partial (hooks) and the reading beams. Two different things behind it:
- *Trente études Op. 46 pp. 016-017* (235 units, the costliest): the print breaks the second beam inside each group (2+2 sixteenths, checked
  by eye on p. 017's first system) and the gold's kern does the same (`LL ... J ... L ... JJ`). **The gold is right; the reader does not break
  secondary beams.** A reader error, not a print fix.
- *138300 pp. 008-009* (105 units): runs of short notes (triplet thirty-seconds and sixteenths) the print beams, the kern leaves partly unbeamed or
  parses as hooks. A gold limit: print fixes, as on 2026-11-22. Candidates generated from the parsed gold
  (`runs/analysis_2026-11-26/beam_fixes/candidates.py`: 11 groups, 33 notes on the two pages; single-beam groups not yet included), **not
  checked against the print yet, not added**. Still to look at the same way: Heller BNE pp. 019-020 (140 units, the manuscript), Czerny 046, Op. 38
  p. 020, Op. 19b p. 011.

### 2026-11-26 (night): a bias on the slur marks (the user's 3c: under-confident?)

`arc_pairs/read_bias.py`, `run_bias.sh`: dpo_control greedy with a constant added to the log-probabilities of `slur:start` and `slur:stop`, first 500
paired OLiMPiC scans, after the page rules (slur bias against none, paired over songs):

| bias | slurs right | slurs with a tie inside, missed | slurs added (not in the label) | ties right |
|---|---|---|---|---|
| 0 | 83.6% | | 219 | 86.6% |
| +0.5 | +0.74 [+0.17, +1.46] | -7.0 [-12.0, 0.0] | 244 | -0.73 [-1.78, 0.00] |
| +1 | +0.99 [+0.09, +2.10] | -6.2 [-12.5, +1.1] | 259 | -1.03 [-2.45, +0.24] |
| +2 | +0.16 [-1.29, +1.66] | -6.5 [-13.3, +1.0] | 332 | -2.64 [-5.49, -0.33] |

**Partly under-confident, mostly not.** A small bias recovers about a quarter of the slurs lost over a tie (about 7 points of that class) and about 1 point of
slurs overall, and pays in slurs it invents (+12% at +0.5, +18% at +1) and in ties written as slurs (-0.7 to -1.0 points of ties). Past +1 it loses. The
net on the score is not measured (an invented slur costs as a missed one); at best about +0.5 point of arcs, so not a fix: the slur's own reading is the
problem, as the near-miss probe said (median probability 0.2-0.5).

**The real-scan ceiling, seed 1** (`real_scans/ft_*_s1`, same split and settings): real scans against MuseScore twins, held-out songs. Before the rules ties
right +8.5 [+5.4, +12.2], read as slurs -7.6 [-10.8, -4.4] (seed 0: +10.6, -11.0); slurs right +2.6 [+1.0, +4.8]. After the rules ties +0.3 [-1.0, +1.9];
**slurs right +1.5 [+0.2, +3.0]** (seed 0 +0.4 [-0.9, +1.7]), with a tie inside -1.3 [-7.0, +1.5], the rest -1.7 [-4.2, -0.1]. Multi-voice bars right
in their voices 64.0 to 68.1% (seed 0 +4.0). The tie result holds on both seeds; the slur gain is small and on one seed of two; the bars' gain holds.

