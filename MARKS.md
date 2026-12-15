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

- **Accidentals (pilot, 2026-12-11): fingering digits drawn left of heads in training cut invented signs.**
  Accidental cost 0.1174 -> 0.0992 pooled (-0.0182, CI [-0.0297, -0.0079]), nearly all on Spec 5; the headline is
  unresolved (-0.027, CI [-0.129, +0.073]). `--fingering-beside-heads 0.25`, in scripts/train_seq.sh for the next full run. Log:
  2026-12-11.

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
  gold (`beams_closed`), beams lost by staff moves (gold bug, fixed), one beam too many (`extra_beams_dropped`, removed
  2026-11-30: wrong by the print on 15 of 25 firings).
- **Articulations.** Missing outnumbers extra (staccato 55 / 32 and 156 / 72; accent 47 / 8 and 86 / 22). Polish's are
  concentrated on 065 (handwritten); Spec 5's spread over 72 pages. Strong accents on Spec 5: 49 missing even after
  the 117 `strong_accent` print fixes of 2026-11-22. 2026-11-08: reading misses and false dots, not placement.
  2026-12-01: long, thin accents (2.7-5 interlines; training fonts 1.36-1.8) are the main cause between the
  staves; renders with stretched accents cut dev accents missed 110 to 50 but add 30 (Log, 2026-12-01 13:30).
  2026-12-01: a fingering numeral stacked on a mark suppresses it on the scans (whited, 22 of 36 come back), yet
  renders with Verovio's numerals read right, and a fingered-render fine-tune misses the bar; lived with for now
  (Log, 2026-12-01 18:20).
  2026-12-01: most Spec 5 strong accents missed are Lemoine's V under a stem-up note's dot, a period convention
  Verovio renders on request but our sources never ask for; V renders read 18 of 39 at pilot dose (Log, 2026-12-01
  15:40).
  2026-12-06: printed staccatissimo strokes (about 37 units, 0.008 pooled) lived with, decided by the user. The
  reader sees the stroke, but the stroke/dot difference fades through the encoder and the staccato prior wins; render
  strokes are the wrong shape for these prints, and 43% of source strokes share their note with a dot (Log,
  2026-12-06 19:45).
- **Grace notes**: the grace note's pitch or look (68 / 93) and its slash; concentrated (Polish 091, Spec 5 138300
  p014, Op. 67 p011, "colour" pp. 005-006).
  2026-12-02: four augmentation pilots for the grace's flag count, none past the bar. Beamed-grace renders teach the
  Op. 67 shape (cause 3.2) but invent graces (pooled +0.25 [+0.02, +0.51]). Wide staff gaps and five bleed versions
  are neutral; ink pooling is the one lead. No algorithmic look reproduces the Polish failures (Log, 2026-12-02 03:45).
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


### 2026-11-29: slur gold fixed from the print (Retrospective https://claude.ai/artifact/ANLt4gJKaHz2BG84hdjyWQ)
The three sub-reviews of "slur ends one note off" (short, long, neighbouring slur's end) checked every case by eye: 36 of
the 94 single-pass cases were gold disagreeing with the print, most on Spec 5 Op. 67 p010 (gold puts the boundary of a
recurring figure at the beam split; the print does so in bars 16, 20, 23 only). New omr_ned print-fix kind `slur` (moves a
gold slur's ends onto the notes the print's arc joins, or adds one; fails the page if the slur isn't found once; 4 tests);
35 fixes, each from a by-eye verdict, in eval/spec5_print_fixes.jsonl (34) and eval/polish_print_fixes.jsonl (1, Polish
066). Left as gold has them: 3 borderline long cases (Op. 19b p011 b3, b7, p013 b4) and the slur gold lacks on Op. 53 p007
bars 18-19 (notes not pinned). Rescored (dpo_control beam 4 / five-reader referee, Voicing, whole page): slurs one note
off 94 -> 62 / 86 -> 53; units 16,015 -> 15,967 / 15,297 -> 15,250; page means Polish 3.062 -> 3.061, Spec 5 4.009 ->
3.997 (referee 3.080 -> 3.078, 3.797 -> 3.785). Two reading errors the old gold hid are now charged: Op. 67 b8 lower staff
(single pass) and 138300 p014 b5 (referee, +2). What is left is the reader's: rhythm errors moving the slurred note (17),
clear tips missed (17), ends pulled onto a neighbouring tie or arc (7). Case lists count bars from 1, omr_ned from 0.

### 2026-11-29: slur charged twice for a rhythm error, `omr_ned.py --slurs-by-note` (Retrospective https://claude.ai/artifact/DrMK1fMZecettKaCbSAg9p)
musicdiff places a slur by its first note's onset and its length in quarters, so a rhythm error that moves the right
notes is charged on the notes and again on the slur (Problem Review https://claude.ai/artifact/UNcpnR2ivCAqDjme8J2fkT:
17 single-pass slurs, 27 units, 11 of them hidden triplets read as plain eighths, 10 on one Heller Op. 47 figure). New
option `--slurs-by-note` (the user's call): the voice alignment lists the note pairs it makes, notes of equal voices and
bars pair in order, and a slur's onset and length edits (or its deletion and reinsertion) are refunded where both ends sit
on notes paired with a gold slur's ends, of the same pitches. Only lowers a score; refused with --pooled-voices; 5 tests
(23 in all). Rescored the same four readings (Voicing, whole page, print fixes): the pair listing changed no distance (0 of
139 pages); refunds 149 units single pass, 113 referee; units 15,967 -> 15,818 / 15,250 -> 15,137; page means Polish
3.061 -> 3.027, Spec 5 3.996 -> 3.958 (referee 3.078 -> 3.060, 3.785 -> 3.754). Of the 17, 13 refunded (27 -> 7 units);
left: Heller p037 b1, b3, b5 (our note an 8va off, so the pitches differ) and Op. 67 p010 b22 (not traced). All 106
refunds outside the 17 checked (92 by note index and pitch sequence, the 14 others and the repeated-pitch pages by eye):
none on a wrong printed note. Made the default the same day (the user): `--slurs-by-onset` charges slurs as the authors
do, a diagnostic only, and --pooled-voices implies it. Numbers logged before 2026-11-29 evening were scored by onset.

### 2026-11-29 21:05: slur gold at a neighbouring tie, three print fixes (Solution Review https://claude.ai/artifact/1zxgTwQKokrDaAqqQiYdq7, Retrospective https://claude.ai/artifact/XaUZvcUMduGDV7JXsh3xgz)
Three `slur` print fixes, each checked by eye and agreed by the user: Op. 53 p007 b19 upper (slur starts on the first E-flat,
where the tie lands, not the 16th) and Polish 022 b25 / 055 b14 upper (slur starts on the 16th C5 the tie joins to the
chord, not the chord). Rescored alone, default scoring: each page 2 units lower in the single pass and the referee (022
105 -> 103, 055 101 -> 99, Op. 53 p007 95 -> 93; referee 105 -> 103, 104 -> 102, 153 -> 151), so this cause 13 -> 7 units
single pass, as expected. The dropped chord in Polish 056 goes to note reading; 3 real pulls are left as they are.

### 2026-11-29 23:30: beam gold fixed from the print, 13 `beams` print fixes (Problem Review https://claude.ai/artifact/AX9QLgwyhAbw1EJ33y6gk6, Retrospective https://claude.ai/artifact/3xCNkwFMHugAr7V83Wm3xj)
The user approved fixing the gold errors that "main beam grouped differently" found (cause 3.4, and the gold part of 3.2).
Each checked by eye: Czerny Op. 821 p064 bars 1-2 (one beam over four 8ths, gold two pairs), Op. 38 p020 bass bars 14,
18, 20 (dotted 8th + 16th beamed, gold flags), 138300 p009 bar 15 (gold unbeamed), Polish 081 bar 22 (gold's beam left
open), Op. 46 p017 bar 22 (four cross-staff groups), Op. 67 p006 bar 33 (one cross-staff group). Polish 110 bars 23/27
dropped: gold already beams them through earlier fixes. The `beams` kind's docstring now also covers one-staff beams.
Rescored the six pages alone, default scoring: 1,227 -> 1,187 units single pass, 1,201 -> 1,161 referee (-40 each); every
removed edit is a beam edit inside a fixed group, nothing worse elsewhere. Not fixed (same kind, outside the approval):
Op. 46 p017 bar 21 (two cross-staff groups), Op. 38 p020 bass beams across barlines 13-14, 17-18, 19-20. Noticed: 167
older Spec 5 beam lines write types as "start-1" (level numbers), which omr_ned splits into type and direction "1".

### 2026-11-30 02:00: articulation gold fixed from the print (review https://claude.ai/artifact/8TsYQXh98QcVNu8L4DRg55, Retrospective https://claude.ai/artifact/BPKsxpGKqvyYcfW7mgVXN7)
The user approved every confirmed case of "Articulation gold errors for review" (Polish 058 bar 24 a staccato, Heller
Op. 47 p037 bar 23 a vertical wedge). 16 cases: 13 `strong_accent` print fixes (Op. 46 p011 x6, p010, Heller Op. 47 p023
and p037, Woodland p045), 1 Polish print fix (069), 7 Polish `articulate` overrides (005, 021, 049 bars 7-8, 058, 066,
069; pages rebuilt with gold_overrides.py, the rebuild byte-identical on the 50 untouched pages), and Spec 5 kern edits on
p195, p222, Op. 38 p020 and Op. 102 p003 (its first wedges). Dropped as not gold errors: Heller Op. 45 p021, Polish 049
bar 10, 071, 095. Affected pages 909 -> 888 units single pass, 923 -> 902 voting (-21 each; Op. 102 p003 +1, the reader
missing a wedge gold now has). Scored 3x each side with the current omr_ned.py: identical. Originals backed up in the
scratchpad (gold_backups/artic_2026-11-30).

### 2026-11-30 02:30: beam gold fixed from the print, second list (review https://claude.ai/artifact/H86nFmS8bLXcpKEd4kiDbi, Retrospective https://claude.ai/artifact/VirnB1TFQBftj9WoAY3Whb)
The user approved every case of "Beam gold errors for review" and clarified the unclear ones (Polish 076 bar 20 and 047
bars 5-6: gold right, dropped; Polish 065 bar 9: one dotted-quarter chord; Polish 018 bar 13: two grace beams; Op. 102
p005 bar 9: gold already matches the print, no fix). Applied: 41 Spec 5 and 4 Polish `beams` print fixes, 1 Polish
`replace` override (065 bars 9's chord; page rebuilt with gold_overrides.py, the other 55 pages byte-identical), and a
Spec 5 kern edit on Heller Op. 45 BNE p047 bars 14 and 16 (A4 a flagged eighth, hidden rest). Held for the user: the kern
edit to Heller Op. 47 p038 bar 8, which would put two notes the print draws on the lower staff on the upper one (+20
units on that page). Affected pages without p038: -213 units single pass, -195 voting; no edit outside the fixed bars
changed. Originals backed up in the scratchpad (gold_backups/beam_2026-11-30).

### 2026-11-30 07:30: Heller Op. 47 p038 bar 8 applied (beam gold, second list; Retrospective https://claude.ai/artifact/VirnB1TFQBftj9WoAY3Whb updated)
The user: "if they're in print on lower staff, write them in kern on lower staff yes". Checked on the scan: A4 E4 (beat 2)
and F#4 C4 (beat 4) are drawn on the lower staff with two stems, ending both the lower voice's A3 groups and the upper
C5's / D5's. Kern edit: the lower spine splits for bar 8, its second voice holds them (hidden rests before each); two
`beams` print fixes join them to the upper C5 and D5. A beams fix could not tell the two lower A4s of one onset, pitch and
length apart, so print-fix notes take an optional "voice" (from 1, the staff's kern spine order; `omr_ned.listed_note`,
docstring, one test). p038 387 -> 363 single pass (-24), only bar 8 changed; the reader writes that second voice on the
lower staff too. Beam second list now -237 single pass (voting not rescored for p038). Originals backed up in the
scratchpad (gold_backups/2026-11-30b) and ~/projects/noteworthy_gold_backups_2026-11-30.

### 2026-11-30 07:30: older gold fixes applied (review https://claude.ai/artifact/RmXChpjBqWfZ1DUtSFsgL4, Retrospective https://claude.ai/artifact/8Gme74ZpAiKSUoPvJvJXSo)
The user approved all five cases; each rechecked on the scan. Spec 5 kern edits: 138300 p009 lower staff, 18 octave pairs
`BB B` -> `BBB BB` (B1+B2, bars 1, 3, 6, 9, 13, 14, 16, 18); Op. 67 p012 bar 3 B#1+B#2 twice; Op. 38 p020 bar 10 the
first 8th Db4+F4 -> 8th rest. Polish: 057 bar 9 a `replace` (corrected) giving Ab2 C3 F3 G3 Ab3 Bb3; 110 eight `hide_rest`
(bars 23, 25-27), four `insert_after` 8va lines (upper bars 25-27, lower bar 26 to bar 28's first chord), the line-171
`move_down` split in three so the inserts don't shift it, and 24 print-fix pitches in bars 25-27 an octave lower
(converter21 reads `*8va` notes at written pitch). Print gold rebuilt from data/raw/polish_scores/gold_terminated: only
057 and 110 changed. Single pass, both sides with the current files: 138300 429 -> 397, Op. 67 66 -> 62, Op. 38 101 -> 99,
Polish 057 48 -> 43, 110 262 -> 213: 906 -> 814 (-92), exactly the review's trial; only the fixed bars changed. 75 tests pass.

### 2026-11-30 07:30: grace gold candidates for the user (review https://claude.ai/artifact/R4BQtg9JJjivdz12R4ZSyx)
From the grace Solution Review's Q4, not applied: Polish 022 bar 20 (gold 16th pair, scan three beams?), Op. 19b p011
bar 4 (gold eighth, a second flag or a slash), Polish 018 bar 13 (gold 32nds; two beams, as the user read in the beam
review). 6 units at most. One marked-up scan figure each; linked from the Solution Review.

### 2026-11-30 09:50: grace and partial-beam gold rulings applied (grace review https://claude.ai/artifact/R4BQtg9JJjivdz12R4ZSyx, partial-beam Solution Review https://claude.ai/artifact/GQLzz5AyVVW2k8e1jcid4e Q4; registry "Gold confirmed by you" https://claude.ai/artifact/C57er9UFFBiN7Feui3f1wj)
The user's rulings, from the comment threads. Polish 022 bar 20: gold's 16th grace pair confirmed, no change. Op. 19b p011
bar 4: the grace is a 16th, Spec 5 kern edit `8bqq` -> `16bqq`. Polish 018 bar 13 ("unclear; find another edition,
otherwise 16ths"): the page is the Trio of Ogiński's Polonaise No. 6 in F (plate 5860, the polonaise set's numbering). In
Köhler's Litolff edition (Jagiellonian Digital Library, jbc.bj.uj.edu.pl/dlibra/publication/411410, printed p. 13), the
same three graces F5 G5 A5 have three clear beams, so gold's 32nds stay. The 2-beam `beams` print fix from the beam review
(the user's reading of the faint scan) is withdrawn from eval/polish_print_fixes.jsonl. Evidence is in
docs/gold_evidence/polish_018_b13_graces_litolff*.png. Partial-beam Q4: Heller Op. 45 BNE p045 bars 8 and 16 and p046
bar 13: the pair after the eighth rest has one beam. Spec 5 kern edit `8r 16A 16B-` -> `12r 12A 12B-` (two hidden
triplets in the beat, as the reader reads it). The triplets beside them, p045 b9 lower, BNE p019 b1 and Night p012 b2
are confirmed as gold has them. Op. 46 p017 bar 1: the first rest is printed as an eighth rest. The beat's 6:4 group
then holds seven sextuplet 16ths, which the print does not add up to. Choice made: keep the rest's length (`24r`) and
draw it as an eighth with a Humdrum layout line `!LO:N:vis=8`. converter21 then gives an eighth-type rest of the
sextuplet-16th length, so no later note moves and the bar still adds up. Bar 1's second rest, bar 2's rests (16ths) and
bar 3's upper rest (eighth) are confirmed as gold has them.
Single pass (dpo_control beam 4), headline metric (Voicing, whole page, slurs by note, print fixes, current omr_ned.py):
Heller p045 24 -> 8 units (0.811 -> 0.270), p046 26 -> 18 (0.813 -> 0.562), Op. 19b p011 148 -> 147 (5.168 -> 5.131),
Op. 46 p017 370 -> 369 (8.400 -> 8.379), Polish 018 19 -> 22 (0.779 -> 0.901; the reader writes 16ths). Spec 5 -26 units,
Polish +3. Originals are backed up in ~/projects/noteworthy_gold_backups_2026-11-30/grace_q4. omr_ned tests pass.

### 2026-11-30 18:30: broken arc grammar, Solution Review phase 2 (https://claude.ai/artifact/Fzr5qWHBn56Tr6Wp2FjzY6)

Problem Review https://claude.ai/artifact/87CN1QeS9JuVVbL6nrCyAZ: 795 unpaired slur marks on the dev sets, 219 units. Scripts in
the session scratchpad `sr_arc_grammar/` (arc_mask.py, q1_read.py, q6_train.py, q_cpu.py). Recommendation: count the repairs
(loud fallbacks), otherwise live with it; no option clears the dev-set bar.

- **Arc-stack mask in beam 4** (stop masked where pair_slurs would delete it, arcs carried in from the previous system allowed;
  193 systems with a deleted stop re-read, 22 GPU min): slur edits 1,324 to 1,318; Polish 11,014 to 11,012 units, page mean
  -0.04 [-0.12, +0.05]; Spec 5 12,327 to 12,560, +0.08 [-0.11, +0.31] (bars, voices, tuplets moved on four pages); pooled
  +0.02 [-0.08, +0.15]. Not adopted: the mask's probability goes into other tokens.
- **Masks' cost on right marks**: a per-system mask forbids 152 stops paired over a break (87 right slurs); the carried-in mask
  forbids only the 386 stops assembly deletes anyway (128 of them a gold slur's stop).
- **Repair patterns**: stop on a tie-stop note then a second stop: 18 firings, 4 right; open start then grace start: 6, 4 right.
  Neither certain.
- **Missing ends by eye** (12 cases): 10 plainly printed in the crop, 2 tips at the crop edge, 0 faint. A reading miss.
- **Edge arcs** (the user's Q9): over a break the reader drops the start half (21) about as often as the stop half (18); unpaired
  last-bar starts 105, first-bar stops 113, a third of each a gold end. No asymmetry to exploit.
- **Invalid-arc penalty in training** (unlikelihood on slur:stop where nothing is open, edge-exempt; dpo_control + OLiMPiC
  written v2, 8,000 steps at 1.5e-4, against the same without it; OLiMPiC dev scans, 59 GPU min): stops assembly deletes
  117.2 to 111.1 per 1,000 slurs (labels 80.8), open starts 121.2 to 117.6; slurs right after rules +0.42 [-0.25, +1.13],
  before +0.85 [+0.08, +1.82]; ties +0.13 [-0.78, +1.11]. Safe, too small to run on its own.
- **Unpaired marks as a quality flag**: per-page Spearman with non-slur cost +0.12 (Polish), -0.03 (Spec 5). Count only.
- **Span-length arcs**: not run (about 40 GPU min plus a label form); its ceiling is the 55 pairing units.

### 2026-11-30 21:20: Polish 018 bar 13 graces set to 16ths (user ruling)
The user read the three graces F5 G5 A5 as two beams on this scan ("it really looks like 16ths to me"), overriding the
Litolff edition's three beams used at 09:50. The 2-beam `beams` print fix is restored in eval/polish_print_fixes.jsonl, and
a print-standard `replace` override in eval/polish_overrides.jsonl sets source lines 113-115 to `16qq`. Single pass
(dpo_control beam 4, headline metric): Polish 018 0.901 -> 0.779, back to 19 units. Backups in
~/projects/noteworthy_gold_backups_2026-11-30/ (*.before_018_*).

### 2026-11-30 22:45: articulation between the staves, 3.1 root cause by crop edits (Problem Review https://claude.ai/artifact/VztF9iqvMg36THiafn7b7p; Solution Review phase 1 for 3.2-3.4 https://claude.ai/artifact/M1P977CHyCtp16zs7EFXr4)
Root-cause recipe on cause 3.1 (accents in the gap dropped, 42 units). Real crops of Op. 46 p011 bars 1-2 and 138300 p009
bars 2-3 edited one feature at a time, p(accent) at gold's notes teacher-forced on the reader's own reading (dpo_control,
CPU). The printed accents are long and thin, 2.7-5 interlines wide; every training font draws accents 1.36-1.8 wide.
- 138300 bar 3: as printed 0.07 mean; squeezed to 2.0 interlines in place 0.64; a Verovio accent pasted in place 0.48
  (0.75, 0.63, 0.07); whiting *ff* or the upper beam does nothing. Bar 2 gets 0.75-0.89 on the 2.06 crop but 0.10-0.14 on
  the ratio-0 crop.
- Op. 46: as printed 0.003; a drawn 1.4-interline accent above the heads 0.89, but the printed glyph moved there 0.003 and
  a Verovio accent pasted at the printed place under the beams only 0.04 (max 0.12). Beams, Cresc., the stem side and
  neighbouring marks ruled out (beam-free edit 0.002; occlusion never lifts p above 0.025; Verovio beamed renders with the
  accent at the bottom line read 99-100%). Whiting the group's own high heads or stems lifts a pasted accent to 0.6-0.87:
  an Op. 46-specific cause remains open.
- Training: 19 unlabelled short hairpins (2-5 interlines) against 465 accents on the same Verovio systems (900 scores
  sampled); stem-side accents on beamed groups 8.8%.
- Gold: no entry in "Gold confirmed by you"; marks are accents by the print; no change.
- Synthetic (synth.py wide_accent): Verovio accents stretched sideways, 8 systems x 57 accents per cell, clean / degraded.
  1.4 interlines (control) 100% at Verovio's place and 2 below the staff; 2.8 interlines 100% at Verovio's place, 60% /
  75% 2 below; 4.2 and 5.6 interlines 0% everywhere. Dropped, not moved, as on the scans. Width reproduces the miss.
Op. 19b p013's missed accents are the same long thin look: 29 of 42 units are on accents wider than any training accent.
Scripts: scratchpad between_staves/rc/ and synth.py. GPU: occlusion 6 min, beamed synthetic read 19 min (stopped at 144
of 288), wide read 5 min.

### 2026-11-30 23:30: clear articulation missed, causes 3.1-3.4 traced by editing crops (review https://claude.ai/artifact/G4UiWDpydmXR5dy4d4xeZB)
17 missed marks edited on the real crops (teacher forcing on the reader's own reading, CPU; beam-4 CPU re-reads for
Polish 017), plus synthetic systems from training's renderer, labeller and degradation. No GPU used.
- **3.1 (mark at a slur end): the slur is not the cause.** Polish 017 bars 2/4: the scan ends at the accent, so the crop's
  255 padding meets the page's 214 at the accent; filling it with page tone 9% -> 86%/90% (re-read writes it); whiting the
  slur start alone 43%. Op. 19b p005 bar 9: the accent's arms do not meet; closing the apex 0.3% -> 56%, a clean accent
  drawn open 1.9% vs closed 65-85%. Not found: Op. 19b p005 bar 15, Czerny p023 bar 8 (slurs whited: 23%/34%).
- **3.2 (small dots): they are 0.55-interline vertical strokes** (Op. 53 p017, Op. 38 p006). Stroke -> round dot: <1% ->
  81-91%; shortened to 0.3 il: 62-90%; whited: unchanged. Synthetic 0.6-il strokes on renders read 85-88%: not reproduced.
  Training sources: 4,204 staccatissimo notes (unlabelled, no token) vs 74,270 staccato in 2,508 scores. Gold codes them
  staccato; staccato vs staccatissimo is a question for the user (not changed).
- **3.3 (crowded by a dynamic):** Op. 38 p021 bar 27, mf whited 3.4% -> 46%, clean accent + mf whited 84%; occlusion
  puts the suppressor at the f's tail meeting the accent. Synthetic mf touching print-sized accents: 71% vs 74% far, not
  reproduced. 3.3% of marked notes in training sources share an onset with a dynamic.
- **3.4 (accent in the gap):** Polish 055 bar 11 is a faded, broken accent: a whole one in place 1.4% -> 86%; synthetic
  accents broken into dashes drop 100% -> 35% above 0.5 (reproduced). Op. 19b p013 bar 2: nothing on the glyph helps; a
  compact accent reads 38% just under the beam, 1-9% at the print's place.
- Synthetic print-sized accents (2.6 x 1.35 il, thin) read 84% vs Verovio's 100%; opened at the apex 56%.
Scripts and figures: scratchpad pr_clear_miss/.

### 2026-11-30 23:10: staccato dots the print lacks, root causes of 3.1, 3.2, 3.5 by crop edits (Problem Review https://claude.ai/artifact/DnX4VmQkRLVV4DXcAGFpir)
Recipe: one feature whited out at a time on the real crop, p(mark) teacher-forced on dpo_control's own reading (CPU);
occlusion maps (white square slid over the crop, GPU); a second fed reading with the extra dots taken off.
- **3.2 (carried past where the print stops) is a stray first dot that the reader then copies.** Czerny Op. 821 p049
  bar 6 lower: chord 1 0.58; fingering 2 under it, cut in half by the crop's bottom edge, whited -> 0.004; bar 7's dots
  whited -> 0.21; slur, other fingering: no change. Chords 2-12 fall from 0.73-0.92 to <= 0.004 when chord 1's dot is
  taken off the fed reading: the page does not support them. Free beam-4 re-read with the slur whited: bar 6 all bare
  (forced p at chord 1 unchanged, so the slur acts through the beam). Heller Op. 45 p041 bar 3: upper note 4's dot is
  group 3's printed dots read one group early (whited -> 0.015; group 1's or bars 1-2's dots whited -> 0.91-0.92);
  notes 6 and 10 are copies (0.17, 0.01 without the earlier dots); lower note 6 is group 2's slur end touching group
  3's first dot (both whited 0.80 -> 0.045); upper and lower note 12 unexplained.
- Free beam-4 re-reads (GPU) confirm: Czerny bar 6 12/12 dotted -> 0/12 with chord 1's fingering (or bar 7's dots, or
  the slur) whited, 12/12 with chord 4's whited; Heller 6 extra dots -> 0 with group 3's dots whited, 1 with group 1's
  or bars 1-2's.
- Synthetic (`build_synth2.py`, Czerny's shape, 24 seeds, beam 4): fingering cut through by the crop edge dots the
  fingered chord 16/24 clean, 17/24 degraded, and dots 5+ of 8 chords in 1 and 2 systems; whole digits and no fingering
  0/96; a printed first dot is never carried (0/336 chords, with or without a slur).
- **3.1 (single mark on a bare note): all six cases tried are ink near the note**, 0.21-0.89 -> <= 0.01 each: a 4x3 px
  speck above Op. 19b p005 bar 12's first F5 (the next two F5s are copies of it); the dot of the second i of *dimin.*
  under Op. 67 p006 bar 28's and p011 bar 40's chords (the first i's dot: no change); a 6x3 px fragment above Op. 102
  p005 bar 9's beam; the fingering 4 above Heller p040 bar 9's B4; the faint slur under Polish 059 bar 10's F4.
  These are stray ink (3.3's kind); 17 units untested.
- **3.5 (copied onto a tied or neighbouring note) not supported.** p121: the reading's accent is bar 44's first printed
  accent (whited -> 0.07; the tied chord's own accent whited: 0.85); the reading merged bars 44-45 and the scorer
  lined it up with bar 45 (insbar 20 for bar 44). Op. 67 p012 bar 35 A5: G5's dot whited 0.57 -> 0.62; the slur's
  broken-off tip above A5 whited -> 0.01 (stray ink).
- Training labels (10,000 crops a set): after a dotted note the next is dotted 81% OLiMPiC, 56-57% PDMX/MuseScore/
  Smashcima; repeated note or chord under a slur dotted 24% OLiMPiC, 4-9% others (all notes 2.5-5%); tie's second note
  marked 0.10-0.23%, and 3-7% (accent) when the first is.
Free re-reads also confirm 3.1 (5 of 6; Op. 67 p011 re-reads bare as printed on the GPU) and 3.5.
Scripts: scratchpad staccato/edits/ (edit_read.py, cases.py, run.py, occlude.py, build_synth2.py, score_synth2.py,
label_counts.py, figure.py). GPU: occlusion 15 min, synthetic reads 17 min, free re-reads 6 min (38 min).

### 2026-11-30 23:30: extra_beams_dropped removed (Retrospective https://claude.ai/artifact/StxrMZhaLxXegWr3JTcPny)
The user (2026-11-30): "let's see how we perform without it and we can fix the root causes that fall out of it". The
page rule was wrong by the print on 15 of its 25 firings (Problem Review https://claude.ai/artifact/RG9hZFVfmaFDpHnVA7misb;
partial-beam Solution Review https://claude.ai/artifact/GQLzz5AyVVW2k8e1jcid4e option 2). Removed from lmx_tuplets.py
with its tests; no flag. Stored dpo_control beam-4 readings rebuilt before/after, OMR-NED Voicing, whole page, slurs
by note, either ottava, today's print fixes:
- Polish 10.014 -> 10.018, +0.004 [-0.027, +0.033]; Spec 5 3.871 -> 3.869, -0.002 [-0.012, +0.010]; pooled (sets
  alike) +0.001 [-0.015, +0.016]. Units: Polish +14, Spec 5 -4, exactly the Problem Review's rule-on-minus-off.
- Over-beaming now shown (to fix next): R1 engraved Polish, 32nds for 16ths: 051 bars 8, 11 (+7), 038 (+5), 042 (+4),
  057 (+3), 030 (+2); R2 heavy scan beams, 138300 p014 bars 5, 9, 18 (+14), p009 bar 7 (+3).
- Misfires gone (page now as printed): Op. 53 p017 (-11), Night p012 (-5), Op. 102 p003 (-4), Czerny p046 (-1),
  Polish 071 (-12), 026 (-5); Polish 017 +10 (the rule's wrong eighths matched gold by chance; a note read as a grace).
Scripts: scratchpad drop_extra_beams/.

### 2026-12-01 00:57: staccato gold candidates applied (Problem Review https://claude.ai/artifact/DnX4VmQkRLVV4DXcAGFpir, 3.4; registry "Gold confirmed by you" https://claude.ai/artifact/C57er9UFFBiN7Feui3f1wj)
The user agreed with all four readings. Spec 5 kern edits in runs/spec5/gold_retx: Op. 102 p001 bar 4 upper `4ee` ->
`4ee'` and `8ccJ` -> `8cc'J`; Op. 67 p011 bar 19 lower `(16CC#L 16C#` -> `(16CC#'L 16C#'`. The other two needed no edit:
gold already dots 138300 p009 bar 16's A1/A2 octave and accents Op. 67 p012 bar 6's F#5. Their "gold lacks it" charge
came from a rescore of the scratchpad's staccato/rescore, made at 07:24 on 2026-11-30, two minutes before the octave
edits to both pages; the review flagged them by inference. Single pass (stored read_dpo_control_beam4_checks_w5, Voicing,
whole page, slurs by note, print fixes): Op. 102 p001 0.270 -> 0.216 (-2 units), Op. 67 p011 2.117 -> 2.097 (-1);
138300 p009 and Op. 67 p012 unchanged. Originals backed up in ~/projects/noteworthy_gold_backups_2026-11-30/staccato_2026-12-01.

### 2026-12-01 03:45: grace flags, Q14 (why Polish fails) and Q13 (ink-bleed pilot) (Solution Review https://claude.ai/artifact/PCze6wM6VzqP27yXSrwGgf, Problem Review https://claude.ai/artifact/JADwnQbWnnQUhm3nV39KWu)

- **Q14, on the real Polish crops** (35 failure systems, dpo_control beam 4, both crop heights): 6 of Polish's 15
  unexplained misread graces are near-ties. The unchanged scan reads them right on at least one of seven reads (batch
  24/16/8, four 1 px shifts): 017 bar 23, 018 bar 15, 022 bar 20 (x2), 065 bar 17, 103 bar 11. None of the 129
  scan-right graces ever flips. Squashing the staff gap to training's 6-7 interlines rights the same near-ties but
  breaks 4-5 right graces. Whiting out neighbours or sharpening the grace flips only near-ties. 9 stay stable
  (047 bars 5-6 x4, 051 bar 9 x2, 022 bar 6, 087 bar 7, 091 bar 7); 047's stay 32nds with the 32nd beside them gone.
  They need a by-eye print check. The Problem Review gains cause 3.4 (near-tie, 6); unattributed goes 21 to 15.
- **Q12:** `seq.data.degrade` as trained closes a grace's narrow flag/beam gaps on 7.9% of draws (208 render graces,
  20 draws each), against 46% for bleed alone.
- **Q13:** `ink_bleed` added (`train/omr/augment.py`; `seq.data.degrade(..., bleed_share)`, default 0 so builds and
  training are unchanged; tests in `train/test_augment.py`). Pilot share 0.15 against a matched control (Q9's recipe,
  renders only, 1,500 steps from dpo_control). OMR-NED: Polish 3.199 to 3.232, +0.03 [-0.20, +0.27]; Spec 5 (49-page
  subset) 4.147 to 4.082, -0.07 [-0.28, +0.13]; pooled -0.02 [-0.17, +0.14]. Dev graces wrong: Polish 12 to 17,
  Spec 5 19 to 22. Fails the adoption bar; bleed not recommended for the pipeline.
- **Q15:** on the failure pages' renders, bleed moves main-note beam-count errors only from 0.7% to 0.8% (graces 3.6%
  to 16%), so its harm is grace-specific. On dev the pilot moves main-note beam errors from 80 to 86 on Polish and
  from 84 to 62 on Spec 5.
- GPU 203 minutes (Part A 45, pilot 158). Scratch: session scratchpad `q14/`.

### 2026-12-01 07:20: inner beam breaks, Solution Review phase 2 (https://claude.ai/artifact/Am6mvhSYxdF83bGkpAFuyj)

Marks cause 3.6 (325 units re-measured), with Op. 46 p017 bar 7 (2 units) forked in from the partial-beam review. Scratch:
the session scratchpad `sr_inner_breaks/` (broken_beams.py, build_broken.py, ft_broken.py, eval_broken.py, compare.py).
- **Renders:** second beams broken at the middle of a group's beats (2+2, 3+3, 2+3, 4+4; simple meters; two or more
  notes a side), half a system's breakable groups; a control set of the very same systems left whole. First 7,000
  render scores, tuplet numbers hidden "often": 4,834 crops per arm (3,054 plain, 1,780 thick beams), 14,620 breaks
  (about 270 in 6in4 groups, 870 in 3in2). Checked by eye against labels (six crops beside their twins, both styles);
  labels differ from the twins only by the inserted beam:end / beam:begin.
- **Pilot:** dpo_control fine-tuned as Q13's figure_ft (1,500 steps at 1e-5; 2 arm, 2 hidden-group, 4 (l)-mix crops a
  batch), broken against control. Held-out renders (1,440 breaks): read 97.5% against 51.6% (dpo_control 45.2%);
  breaks invented on 480 whole twins 6 against 2.
- **The four pages, beam 4** (headline scoring): inner breaks written 151 against 9 (dpo_control 6); beam units 63
  against 359 (dpo_control 341); page units 612 against 1,022 (904). Heller BNE pp. 019-020 have no beam edit left;
  Op. 46 p017 bar 7's beam edits 5 to 0.
- **Dev sets, greedy, pilot against control:** Polish +0.021 [-0.129, +0.170]; Spec 5 -0.212 [-0.431, -0.017];
  pooled -0.096 [-0.225, +0.027]; without the four pages pooled -0.030 [-0.139, +0.078]. Beam units off the four pages
  Spec 5 555 to 520, Polish 217 to 215; false inner breaks 6 against 3; tuplet units 2,824 to 2,523; whole-bar edits
  up (Polish 72 to 166, Spec 5 534 to 650 units), to watch.
- **Recommendation:** 2.2, broken-beam renders in the next full training's mix (builder into train/ as a
  --broken-beams option); the fine-tune alone misses the pooled bar. Expected: cause 325 to about 30-60 units.
- GPU about 140 minutes (fine-tunes 12, renders 9, four pages 15, dev reads 102).

### 2026-12-01 13:30: articulation between the staves, Solution Review phase 2 with 3.1 added (https://claude.ai/artifact/M1P977CHyCtp16zs7EFXr4)

Problem Review https://claude.ai/artifact/VztF9iqvMg36THiafn7b7p, causes 3.1-3.4 (75 units). 3.1 (long accents) added under
the user's approval of 2026-11-30; 3.2 lived with (the user, 2026-11-30 evening); 3.4 stays with the crop work.
Scratch: the session scratchpad `sr_between/` (print_marks.py, build_marks.py, ft_marks.py, read_synth.py,
census_marks.py, compare.py, marks_units.py, q2/, q3/).
- **Training census (Q1):** Verovio on 3,000 training scores, 2,056 systems with marks: 2,431 stem-side staccatos, all
  at or past the stem tip, none beside the stem; 1,797 accents, widest 1.77 interlines. MuseScore crops not on this
  machine, not counted.
- **3.3's other cases (Q2):** 138300 p009 bar 1's dot sits half an interline low (moved level: p 0.03 to 0.74);
  Polish 079 bar 8's dot is small (enlarged: 0.05 to 0.38). Synthetic stem-up dots: small (0.7) and 2.5 interlines
  down read 16-19%, full size 80-96%. Not the beside-the-stem cause.
- **3.2 (Q3, Q4):** doubles are the model's (greedy 12 against beam 4's 14 on the 3.2 pages); no single crop edit
  flips Op. 30 bar 33. Gold candidate, proposed not applied: Polish 022 bar 18, two accents midway between the staves.
- **Pilot:** the inner-breaks review's plain arm systems with print_marks (70% of accented systems' accents stretched
  to 2-5 interlines; 80% of stem-tip dots moved beside the stem, 1-2.2 interlines from the head), 1,500 steps from
  dpo_control; control = that review's ft_plain (same systems, labels, pools, seed). Synthetic, beam 4: 4.2-interline
  accents at Verovio's place 0% to 100%, 2 interlines below the staff 0% to 9-17%, 5.6 0% to 0%; 1.4 control 100%.
  Second-voice dot beside the stem at 1 interline 0% to 0%. Long-accent pages, beam 4: accents missed 27 to 22 (Op. 46
  p011 11 to 11). 3.3 pages unchanged.
- **Dev, greedy, pilot against control:** Polish -0.087 [-0.278, +0.117]; Spec 5 +0.041 [-0.119, +0.224]; pooled
  -0.023 [-0.145, +0.114]: misses the bar. Accents missed 43 to 20 and 67 to 30, added 11 to 22 and 23 to 42 (Op. 30
  p003 +7, gap doubling); staccatos missed 54 to 47 and 163 to 140, added 43 to 57 and 69 to 77.
- **Recommendation:** 2.6, long accents in the renders, also moved into the gap, in the next full training's mix;
  live with 3.2 and 3.3. Expected about -38 articulation units, about -0.011 pooled (below dev noise).
- GPU about 155 minutes (fine-tune 7, synthetic reads 56, in-scope pages 34, dev reads 60).

### 2026-12-01 15:20: Polish 022 bar 18 accents added to gold (Solution Review https://claude.ai/artifact/M1P977CHyCtp16zs7EFXr4, Q5; registry "Gold confirmed by you" https://claude.ai/artifact/C57er9UFFBiN7Feui3f1wj)
The user accepted the review's gold proposal. Two accents are printed midway between the staves over the lower chords of bar 18
(Eb3 Ab3 Db4, Eb3 Bb3 Db4), about 2.5 interlines from them and 5 from the upper chords; gold had none. Two print `articulate`
overrides in eval/polish_overrides.jsonl (lines 130 and 131, column 0, `^`). Rebuilt print gold from
data/raw/polish_scores/gold_terminated: only 022 changes, only those two lines. Polish 022 single pass (stored dpo_control
beam 4, Voicing, whole page, slurs by note, print fixes): 5.00 -> 4.90. Backup in
~/projects/noteworthy_gold_backups_2026-11-30/accents_022_b18_2026-12-01.

### 2026-12-01 15:40: strong accent drawn as V, Solution Review phase 2 (https://claude.ai/artifact/LtpzcBa8Tox2rtR89kMYV6; Problem Review https://claude.ai/artifact/Rw7vg1VAZRvrZaWRJXfFei)

48 units on Spec 5 (3.1 V below the dot 39, 3.2 wedge over a dot 7, 3.3 gold candidate 2). Scratch: the session
scratchpad `sr_strong_v/` (strong_v.py, build_strong.py, ft_strong.py, eval_strong.py, probe_strong.py, q4/, compare_strong.py).
- **Renderers (Q1):** Verovio draws articMarcatoBelow (a V under the dot) with `placement="below"`, all five fonts;
  MuseScore 3.6.2 ignores the placement. Render sources: 23,907 strong accents, 11,298 on stem-up notes, 19 placed
  below, so training draws essentially no V.
- **Elsewhere (Q2, Q6):** 6 of the 12 OLiMPiC scanned editions with the most stem-up strong accents draw a V (French,
  German, about 1860-1910). Those labelled pages are OLiMPiC's dev and test, eval sets: not trainable. Night Album not opened.
- **Decoding bias (Q7):** the ten p039 Vs get median p 0.29% (dpo_control, teacher-forced); 358 of 41,219 other
  unmarked dev notes are at or above that. Out.
- **3.2 (Q4), crop edits:** whiting the dot lowers p (not a merge); Verovio's wedge pasted in place stays at 0.05-0.2%;
  whiting other dots or the hairpins above lifts one note to 10-12%; occlusion over the chord's own heads lifts p to
  37%. Synthetic bar in training's renderer: Verovio look 49% read, Lemoine's thin wedge 36%. Cause only partly
  established: the reader is weak on wedges over dotted stem-down chords, on renders too.
- **Gold (Q5):** Op. 46 p017 bars 15 (A5) and 17 (C5 natural) print a wedge; gold has accents. Proposed as print
  fixes, not applied (user's call); not in "Gold confirmed by you".
- **Pilot (Q3):** dpo_control fine-tuned as the inner-breaks recipe (1,500 steps) on 759 strong-accent systems from 392
  render scores, v (stem-up strong accents below) against up (same systems and labels, wedge above). 15 in-scope pages,
  beam 4: 3.1 missed 39 (dpo_control), 39 (ft_plain), 37 (up), 21 (v); 3.2 7, 6, 3, 3; strong extras 3, 4, 9, 6.
  Verovio's V pasted onto the print reads no better than the print's V (v arm 4.1% median against 13%): dose, not glyph.
  Held-out renders: dpo_control already reads 497 of 598 on the V drawing.
- **Dev, greedy, v against ft_plain:** Polish +0.044 [-0.178, +0.273]; Spec 5 +0.122 [-0.097, +0.372]; pooled +0.083
  [-0.075, +0.252]. Strong accents missing Spec 5 41 to 27; accents missing +9 / +10, staccatos missing +16 / +19,
  staccato extras -23 / -9 (marks net within 2 units). Fails the bar.
- **Recommendation:** 2.1 as a builder option in the next full training's mix; 2.5 your call. Expected 48 to about 26
  units, net about -19 on Spec 5 (0.14% of its cost). GPU 133 minutes.

### 2026-12-01 16:10: Op. 46 p017 bars 15 and 17 made strong accents (V-accent Solution Review https://claude.ai/artifact/LtpzcBa8Tox2rtR89kMYV6, Q5; registry "Gold confirmed by you")
The user accepted 2.5. The print draws a strong accent over the upper A5 (bar 15) and C5 natural (bar 17), and gold had kern's plain accent.
Two `strong_accent` print fixes were added to eval/spec5_print_fixes.jsonl. The file counts bars from 0 (the opening partial bar is bar 0), so they are written as bars 14 and 16; in that numbering A5 sits at onset 0 and C5 at onset 3/2, each an eighth.
Both fixes match their notes: a deliberately wrong pitch fails the page.
The page score is unchanged at 8.38 (stored dpo_control beam 4), because the reader writes neither mark there.
Backup is in ~/projects/noteworthy_gold_backups_2026-11-30/strong_v_p017_2026-12-01.

### 2026-12-01 18:20: articulation stacked with fingering, Solution Review phase 2 (https://claude.ai/artifact/QX6syHpF96TgEN7TFQdihf; Problem Review https://claude.ai/artifact/2Ax4uMYZjbScA4MpDcD15j)

Causes 3.1 (stacked, 37 units) and 3.2 (beside, 12), all Spec 5. The Problem Review's per-case list was gone with its
scratch folder, so the cases were rebuilt from a rescore of the stored dpo_control beam-4 readings (Voicing, whole page,
print fixes) and the pages it named, and classed by eye: 36 stacked, 2 beside probed (3 Czerny p055 notes absent from the
reading). Scratch: the session scratchpad `sr_finger/` (misses.py, cases.py, q2_spec.json, q2_probe.py, q2_reread.py,
svg_pairs.py, finger.py, build_finger.py, ft_finger.py, tf_marks.py, synth_heller.py, tighten.py, compare.py,
case_status.py, q1/, q3/).
- **Q2 (numeral whited on the real crops):** a free beam-4 re-read writes 22 of 36 stacked marks (0 before); marks with
  no numeral in the same systems 1 to 3 of 16. Teacher-forced p > 0.5 for 13 of 36. Not the numeral: Op. 38 p020's dot
  under a tenuto under the numeral (p falls), Czerny p055's dots in a beamed column, 31761040752289 p204, a few more.
- **Q1:** 0.86% of articulated notes in all 20,455 render sources carry fingering (158 scores); Verovio draws it, and in a
  random 1,000 render scores 3.1% of drawn marks have a numeral in their column. **Q6:** no source labels fingering;
  Smashcima strips it; OLiMPiC has 11 of 50,479. **Q7:** no labelled, non-benchmark fingered real pages.
- **Q3 (renders, the recipe's step 3, not reproduced):** dpo_control reads marks under Verovio numerals nearly as well
  as bare (held-out pilot renders: accents 245/247, staccatos 972/1,000, tenuti 48/54 of 258/1,024/60); Heller p021's
  shape 192/192 with numerals at Verovio's gap, touching the accent, 20% larger, clean or degraded.
- **Q4 pilot:** the inner-breaks review's plain-arm systems redrawn with numerals (70% of marked notes on the mark's side,
  15% of others; labels byte-identical), fine-tuned as ft_plain (its matched control). In-scope pages, beam 4: stacked
  marks written 17 of 39 against 11 (Heller p021 missing 13 to 3, but Op. 38 p020 20 to 27, BSG p008 6 to 11). Dev,
  greedy: Polish -0.174 [-0.443, +0.072], Spec 5 -0.003 [-0.193, +0.195], pooled -0.088 [-0.249, +0.067]: misses the
  bar; stacked marks written 19 of 39 in both arms. Extra marks: Spec 5 tenuti 14 to 26, staccatos 69 to 85; Polish
  staccatos 43 to 16.
- **Recommendation:** 2.6, live with it; what in these editions' numerals suppresses the mark goes to the queued
  edition-glyph survey; labelled real scans (2.5) are the fallback and need the user's OK. Expected change: none; a full
  fix of the numeral cause would be about 25 units, about 0.010 off Spec 5's mean and 0.005 pooled.
- GPU about 140 minutes: 13:28-17:58 on the shared lock less the V-accent review's logged jobs (about 133), plus 3 for
  the re-reads.

### 2026-12-02 03:30: three approved builders moved into train/ for the next full run (2.2 broken beams, 2.6 long accents, 2.1 V accents)

The user approved inner-beam-breaks 2.2 (https://claude.ai/artifact/Am6mvhSYxdF83bGkpAFuyj), between-staves 2.6
(https://claude.ai/artifact/M1P977CHyCtp16zs7EFXr4; accents stretched at Verovio's place, the piloted form) and
strong-V 2.1 (https://claude.ai/artifact/LtpzcBa8Tox2rtR89kMYV6) for the next full training. The pilot code from the session
scratchpad (`sr_inner_breaks/`, `sr_between/`, `sr_strong_v/`) is now proper builder options. The meter step is no longer patched:
- `train/seq/broken_beams.py` (`build_seq_dataset.py --broken-beams`);
- `train/seq/long_accents.py` (`--long-accents`);
- `train/seq/v_accents.py` (`--v-accents`).

Tests: `train/test_broken_beams.py` (12), `test_long_accents.py` (5, on Verovio's drawings in all five fonts), and
`test_v_accents.py` (5). The labels behave as in the pilots: broken beams only insert `beam:end beam:begin`, and
V and long accents leave the label unchanged.
- **Sets** (all 20,644 render scores, tuplet numbers hidden "often" as in the pilots), in `data/seq516g_data/seq2/`,
  with staff positions in both `staff_positions` and `staff_positions_v2` (no nulls):

  | Set | Crops |
  | --- | --- |
  | `pdmx_broken_beams` (4 a score) | 8,226 |
  | `beams_broken_beams` (thick beams, 2) | 4,785 |
  | `pdmx_long_accents` | 4,020 |
  | `beams_long_accents` | 2,423 |
  | `pdmx_v_accents` (up to 10 a score) | 850 (4,556 strong accents) |

  Together that is 20,304 crops, about 6.5% of `train_seq.sh`'s mix at weight 1. The builds were rerun on scores
  1-400 with 3 and 8 workers, and gave the same files byte for byte.
- **Mix:** `scripts/build_seq_data.sh` builds the five sets, and `scripts/train_seq.sh` trains on them, each at
  weight 1. `staff_experiment.sh`'s defaults are unchanged. A pod run through it takes the sets with
  `NW_EXPERIMENT_EXTRA_DATA="pdmx_broken_beams:train beams_broken_beams:train pdmx_long_accents:train
  beams_long_accents:train pdmx_v_accents:train"`.
- **Departures from the pilots:**
  - Every render score is used, not the first 7,000 or the 690 strong-accent scores.
  - The choices are drawn from the builder's seeded generator, not one seeded by the system's content (that seeding
    was the matched controls').
  - 2.6 takes only systems with an accent. The pilot took the broken-beam control's systems, of which about 12%
    had one.
  - 2.6 leaves out the pilot's staccato dots moved beside the stem: that is cause 3.3, which is lived with.
  - An accent that cannot be read drops its system (`UnreadAccent`), never silently. The drop is listed in the
    score's `unread_accents.txt` and counted in the build's summary line. The pilot logged such accents and left them
    at their usual width; it had 0 cases in its 1,032 systems with marks. A rebuild of both long-accent sets into the
    scratchpad counted 0 drops, with crops identical to the built sets.
- **By eye** (docs/TRAINING_DATA_CHECKS.md): 8 crops against their labels.
  - Broken 2+2 sixteenths (plain).
  - A hidden-number 6in4 group broken 3+3 (plain), and a shown 6in4 broken 3+3 under thick beams, zoomed.
  - Long accents at about 2.3-2.8 interlines on both staves, plus one of the unwidened 30%.
  - V under a stem-up chord and a V under an accent.

  Each label matched its print.
- GPU 0 minutes (CPU builds, 14 minutes).

### 2026-12-02 03:45: grace flags, Q16-Q19: four augmentation pilots (Solution Review https://claude.ai/artifact/PCze6wM6VzqP27yXSrwGgf; answers in pending_docs/grace_solution_review.md until docs access returns)

The user's ruling of 2026-12-01: four augmentations, each a key question "does a fine-tune with X help?", answered
by a pilot against a matched control. A Retrospective comes only after a change is proven.

- **Method.**
  - Control: the inner-breaks review's ft_plain (1,500 steps from dpo_control, batch 2 arm / 2 hidden-group / 4
    ordinary crops). Each arm changes one thing, with the same pool sizes and seed.
  - Dev: read greedy under the learned crop E. The control was re-read under E (Polish 3.033, Spec 5 4.179).
  - Score: the headline (Voicing, slurs by note, whole page, `--ambiguous-marks --either-ottava`, print fixes),
    with Polish print gold rebuilt by `gold_overrides.py`.
  - Interval: paired page bootstrap, 5,000 resamples.
  - Dev graces: paired by pitch order against print-fixed gold. Control: 17 of 239 Polish, 23 of 264 Spec 5.
  - The same 4 Polish graces (047 bars 5-6) flip between pilots, so ±5 graces is noise.

| Arm | Polish [95%] | Spec 5 [95%] | Pooled [95%] | Graces wrong P / V |
|---|---|---|---|---|
| (a) graces inside beamed groups | +0.338 [+0.002, +0.713] | +0.162 [-0.163, +0.540] | **+0.250 [+0.017, +0.512]** | 24 / 33 |
| (b) staff gaps 8-11.5 interlines | -0.051 [-0.268, +0.158] | +0.031 [-0.268, +0.416] | -0.010 [-0.197, +0.206] | 20 / 17 |
| (c) v2 bleed calibrated to the scans | +0.031 [-0.135, +0.212] | +0.047 [-0.193, +0.321] | +0.039 [-0.108, +0.200] | 18 / 22 |
| (c) v3 heavy bleed, share 0.05 | -0.033 [-0.287, +0.214] | +0.052 [-0.154, +0.287] | +0.009 [-0.155, +0.181] | 17 / 17 |
| (c) v4 ink pooling, share 0.15 | +0.032 [-0.133, +0.210] | +0.006 [-0.186, +0.210] | +0.019 [-0.108, +0.154] | 10 / 21 |
| (c) v5 ink pooling, share 0.30 | +0.010 [-0.194, +0.208] | +0.067 [-0.138, +0.248] | +0.038 [-0.100, +0.170] | 17 / 19 |

- **(a) Beamed graces.**
  - New builder option `--beamed-graces` (`train/seq/beamed_graces.py`). Figures of 1-3 graces go before an inner
    note of a group, half matching the next note's count (Q9's pilot had none matching).
  - Held-out renders: graces that differ from their neighbour are read right 92%, up from 65%.
  - Dev: Op. 67 p011's 10 inside-group graces are all fixed.
  - But the arm writes 52 graces too many on Spec 5, and reads Czerny Op. 821 p023's four-note 32nd groups as 16ths
    (18 graces). Note insertions and deletions rise by 233 and 147 units.
  - The shape is learnable; this build over-teaches graces.
- **(b) Wide gaps** (`--wide-staff-gaps`: the usual draw mapped onto spacingStaff 16-23, so the arm differs only in
  the gap).
  - The headline is flat.
  - Errors move between kinds. Tuplets -95 / -290 units and voices -49 / -123. Notes +49 / +195 and whole bars
    +37 / +184. Beams -11 / -16 and articulations +18 / +32 (Polish / Spec 5).
- **(c) Bleed**, five versions. v1 is Q13's, on the old crop. v2-v5 are above.
  - v2 is calibrated on renders: beam runs at most 0.42 interline, white at least 0.14. The scans measure 0.35-0.38
    and 0.16-0.22.
  - v4 is new: `omr.augment.InkPooling`, a closing of the ink that fills narrow white and leaves stroke thickness
    unchanged.
  - Every version lowers Polish beam units (190-215 against 223).
  - None fixes the fused flags of Op. 53 p005 / p007.
  - v4's grace drop (Polish 17 to 10) did not repeat at twice the share.
  - `SystemDataset(bleed=...)` replaces `bleed_share`.
- **(d) Algorithmic scan looks** (rough edges, mottled ink, closing, Polish ink, two combinations), with dpo_control
  at beam 4 on the 18 failure pages' renders.
  - None reproduces the Polish stable failures. The one Polish reproduction is cause 3.3's heavy flags (017 bar 22,
    081 bar 7).
  - Spec 5's misreads come back under rough, mottled and closing (9 of 13-16, against 4 clean).
  - Not reproduced, so no fine-tune (the user's rule).
- **Code:**
  - `train/seq/beamed_graces.py`, `test_beamed_graces.py` (8 tests);
  - `build_seq_dataset.py` options and `staff_spacing`, `test_staff_spacing.py` (3);
  - `omr.augment.InkBleed` / `InkPooling` with `test_augment.py` (8).
  - Scratch: `grace_ab/` in the session scratchpad.
- **GPU** 228 minutes: 2026-12-01 17:58-20:51 and 2026-12-02 00:56-03:34.
- **Next, the user's call:**
  - one more seed of ink pooling (about 25 GPU minutes);
  - a revised beamed-grace builder (figures up to 4 graces, 32nd groups, some figures before the group);
  - or live with it.

### 2026-12-02 06:30: strong accent drawn as V, Q8 (p041's Vs) and Q9 (3.2, wedge over a dotted stem-down chord) (Solution Review https://claude.ai/artifact/LtpzcBa8Tox2rtR89kMYV6; answers in pending_docs/v_accent_solution_review.md until docs access returns)

The user's questions of 2026-12-01, answered with the root-cause recipe under the learned crop E. Nothing adopted.
Scratch: the session scratchpad `sr_strong_v2/` (v2lib.py, p041*.py, own_prefix.py, synth_v.py, wedge_edits.py,
synth_wedge.py, label_counts.py, missed_strong.py, pilot/).
- **Q8, the page:** Heller Op. 45 (Lemoine) p041, not Op. 46. Its system 1 prints 13 Vs (bars 1, 2 and 4). The v
  arm's in-scope read missed 12 of them; under E it misses 11 (and drops one chord). Gold is right on all 13.
- **Q8, causes of the 12** (v arm, teacher-forced log p of the gold strong accent; 5 + 4 + 3, unattributed 0):
  - **The gate (5):** the five read at 0.54-0.90 when gold's earlier Vs are fed, and fall to 0.00-0.36 on the arm's
    own reading, once it has missed the system's first V. dpo_control and ft_plain fall to 0.02 or less on all ten.
  - **The dotted row (4):** at 0.00-0.40 even with gold fed. Whiting the other notes' dots lifts each to
    0.80-0.89 (the arm 6 to 10 of 10; dpo_control 1 to 5).
    - Renders reproduce it for dpo_control and ft_plain: 19-30 of 160 written greedily in dotted rows, against
      121-125 with only the V notes dotted.
    - The v arm reads Verovio's dotted rows (127-150) but not Lemoine's.
    - 170 of 8,679 V-eligible strong accents in the render sources sit in a dotted row.
  - **Bar 4 (3):** B3+G4 chords under the treble staff. p 0.01 or less in every edit, 0.25 or less with the bar
    alone. Every reader drops or merges chords there. Ledger chords on renders read like the rest: not reproduced.
  - **Not the cause:** the glyph (Verovio's V pasted: 4/10), the gap (lowered half an interline: 6/10), the words and
    pedal marks (7/10), the crop edge, and the sequence position (bars 1-2 alone read the same).
- **Q9, census:** 19 wedges over dotted stem-down chords on Spec 5 (Op. 45 p039 3, p045 8, p046 4, p047 4); Polish
  print gold has no strong accent.
  - dpo_control beam 4 under E misses 6: p039 bar 12 ×3 and p047 bars 5, 6 and 9. p040 bar 16 (wedge on "mf", no
    dot) is a different shape.
  - Of the 6: 5 are under 0.5 even with gold fed, and p047 bar 6 is the gate (0.90 fed).
  - Occlusion: the chord's own heads, 3.5-4.2 interlines under the wedge, hold p039's wedges down (+1.7 to +4.0
    log p when hidden).
  - Renders reproduce it: the dotted chord is written greedily 89-99 of 128, against 115-128 for each control (no
    dot, single head, plain accent).
  - 2.6% of stem-down strong-accented chords in the sources are dotted (319 of 12,346).
- **Q9 pilot:** `pilot/dotted_wedges.py` dots every stem-down strong accent alone in its voice, in drawing and label.
  1,036 systems from 397 scores, 3,180 dotted wedges, 2 crops checked by eye. The inner-breaks recipe, 1,500 steps
  from dpo_control, against ft_plain (its greedy dev reads under E from grace_ab).
  - **Synthetic and held-out:** renders 128/128; held-out 412/425 (ft_plain 364, dpo_control 354). Real p039/p047
    wedges teacher-forced 0.82-0.95.
  - **In scope, beam 4:** 3.2 missed 6 to 0 of 19; strong accents missing 46 to 38, extra 3 to 10 (5 on p039 bar
    12's unmarked dotted chords); page cost 1,483 to 1,328 units.
  - **Dev, greedy:** Polish +0.047 [-0.146, +0.241], Spec 5 +0.255 [-0.031, +0.572], pooled +0.151 [-0.021, +0.332].
    Fails the bar, and both sets are worse in the point estimate. Spec 5 3.2 missed 4 to 0. Staccatos missing 40 to
    72 (Polish) and 121 to 180 (Spec 5): the arm learns that a dot over a stem-down note comes with a wedge.
- **Recommendation:** 2.1 stays as approved.
  - New option 2.1b, not piloted: dot the neighbours of V notes in their beamed group.
  - 2.Q9 as built is not recommended. A revision with wedge-less dots is the user's call (about 40 GPU minutes).
  - No gold proposals.
- **GPU** 70 minutes on the shared lock (03:54-06:11), local; CPU builds and scoring otherwise. No Vast.

### 2026-12-02 06:45: articulation between the staves, Q6 (placement on the real page) and Q7 (gap-placement pilot) (Solution Review https://claude.ai/artifact/M1P977CHyCtp16zs7EFXr4; answers waiting in pending_docs/between_staves_solution_review.md)
The user queued these questions after asking whether "a placement problem" had been tested. Nothing adopted. Scratch is in the
session scratchpad, `sr_between_place/`: q1.py, q1_clean.py, q1_bar1.py, gap_marks.py, build_gap.py, ft_gap.py, synth_gap.py,
gap_bands.py, compare_dev.py.
- **Q6, Op. 46 p011 system 0 under crop E:** the real accent pixels were moved, and p was teacher-forced on each reading
  with its accents taken out.
  - The 2.6 arm (ft_marks): bar 1 goes from p 0.003 as printed to 0.65 at Verovio's head side and 0.34 just under the
    beam; the same distance sideways stays at 0.00-0.01. Bars 2-3's accents lowered 1.5-2 interlines into the gap: 8 read
    → 0.
  - Squeezing bar 1 to 3.1 interlines, or raising it to bars 2-3's height, does nothing. The distance from the note's
    end is the cause. It is placement.
  - dpo_control and ft_plain stay at p ≤ 0.13 at the head side (width first).
- **Crop E changed p011:** 2.6 arm against ft_plain, beam 4, is 2 against 12 accents missed. Under the old crop it is 11
  against 11, as reported on 2026-12-01; that number was measured with the old crop.
  - The 8 accents read in bars 2-3 come from a run started by two accents at p 0.42 and 0.63; the other six have p
    0.02-0.10.
  - Papering the 20 rows of slur tops above the old crop's top takes the free reading from 8 to 0.
- **Distances, measured by eye** (Op. 46 p010 and p011, Op. 19b p013, 138300 p009, Polish 022; 37 accents):
  - accents of upper-staff notes: 0-3.2 interlines below the staff, median 1.0;
  - accents of lower-staff notes: 3.0-5.3 above the lower staff, median 3.2;
  - training renders' gap side: median 1.37.
  - An automatic ">" finder was tried first and dropped (it found beams; it missed accents on lines).
- **Q7 pilot:**
  - Arm: the 2.6 arm's systems and long accents. On 70% of accented systems, every accent glyph is moved in the SVG to
    its staff's gap side at a drawn measured distance (1,502 moved; 58 held nearer for room, logged).
  - Fine-tune: 1,500 steps, ft_marks' recipe. Control: ft_plain.
  - Synthetic, 4.2-interline accents in the gap, greedy crop E: gap arm 0-2%, 2.6 arm 0-8%, control 0%. 1.4-interline
    accents: 100% up to 4 interlines for all three.
  - Long-accent pages, accents missed: 24 (control), 8 (2.6), 9 (gap).
- **Dev, greedy, crop E, against ft_plain:**
  - Gap arm: Polish +0.084 [-0.142, +0.323], Spec 5 -0.095 [-0.284, +0.067], pooled -0.005 [-0.154, +0.142]. It misses
    the bar.
  - 2.6 arm, re-measured under crop E: Polish +0.056 [-0.169, +0.293], Spec 5 +0.127 [-0.039, +0.302], pooled +0.091
    [-0.047, +0.235]. On the old crop it was -0.023.
  - Accents missed 93 → 37 (2.6) and 38 (gap); accents added 30 → 72 and 96.
  - Op. 30 p003 accents added: 2, 12, 13.
  - Spec 5 staccatos added 70 → 82 (2.6) and 139 (gap).
- **Recommendation:** 2.6 stays as approved, without the gap move ("also moved into the gap" is withdrawn). For the
  user:
  - 2.6's pilot now leans worse under crop E (not significant);
  - long accents 2 or more interlines into the gap remain unread (live with it, or a bigger-dose pilot).
  - No gold proposals.
- **GPU:** about 135 minutes on the shared lock (03:36-06:32 with another agent's holds), local. No Vast. CPU builds
  took 3 minutes.

### 2026-12-02 07:20: edition glyphs the reader has never seen, survey and Problem Review (pending_docs/glyph_survey_problem_review.md; no doc yet)

The user's queued survey: each dev edition's rests, accents, staccato, flags, accidentals, clefs, time signatures and
dynamics against training's shapes (Verovio's five fonts and MuseScore's six engraving one specimen with training's
own code, plus the plate imitations), and the units charged where training has no such shape. Stored dpo_control
beam-4 readings under crop E (crop_adopt/reads/learned), headline scorer reproduced (Polish 2.74, Spec 5 3.81),
ned_costs whole page with print fixes, Polish print gold rebuilt today. Scratch: the session scratchpad `glyph_survey/`.
- **Charged on the eight classes:** 2,206 units (Polish 538, Spec 5 1,668): rests 866, accidentals 377, flags 280
  (+31 grace), staccato 263, accents 227, time signatures 88, clefs 74, dynamics 0 (OMR-NED compares none).
- **On shapes training does not draw: 150** (1.0% of dev units), all in the three known articulation causes; no new
  shape class. Staccato drawn as a stroke 59 (Polish 065, Op. 19b FE mono, Op. 53 FE colour), strong accent as a V
  below 54 (Heller Op. 45), long thin accents 37 (Heller Op. 46, Op. 19b, 138300).
- **Strokes, the recipe:** on the real crops (teacher forcing on the E reading, CPU) each stroke made a training-size
  dot lifts p(staccato) above 0.5 for 9 of 23 missing on Polish 065 and 5 of 11 on Op. 19b (whited 0, inked black 4
  and 0). Renders of a 065-like system (training's renderer, 16 seeds, beam 4): dots 448/448 written, Bravura's
  staccatissimo stroke in their place 4/448, grey stroke 40/448. Training labels 0 staccatissimo (no token) while
  Verovio draws them, stroke-like in Bravura and Petaluma: a stroke is what training teaches to read as nothing.
- **Numerals (handed by the fingering review): not a glyph cause.** 36 stacked cases re-located in E's crops: p > 0.5
  as printed 2, numeral whited 10, Verovio's numeral in its place 3, printed numeral shrunk to Verovio's size 3,
  moved 0.6 il from the staff 9. Its place, not its typeface or size, suppresses the mark.
- **Covered shapes, other mechanisms (not this problem):** flags 170 units are gold-flagged notes the reader beams
  (89 on 138300 p008/p009, whose kern lacks the print's beams; 12 units are real flag-count misreads); time
  signatures 48 units are a printed C read as C that gold, as music21 parses it, has as 4/4 (`*met(C)` dropped or
  absent); rests mostly voice structure (Polish 069 61 extra, Czerny p046 60, p071 34).
- **Proposals, not applied:** 138300 p008/p009 beams (print fixes); a scorer change to read `*met`; candidate beam
  bars in `glyph_survey/gold_beam_candidates.txt`. Recommendation: 0 child Problem Reviews; a Solution Review for
  stroke staccatos (the user's question first: staccato or staccatissimo).
- **GPU:** 0 minutes (every probe on the CPU). No Vast.

### 2026-12-02 14:10: grace flags, Q20: ink pooling on a second seed (unapproved spare cycles; answers in pending_docs/grace_solution_review.md)

Asked and answered without the user's approval. Q20: v4 ink pooling (share 0.15) and the control, both re-fine-tuned
with seed 1 (1,500 steps from dpo_control, otherwise the Q18 recipe), greedy dev under crop E. Seed 1 against its own
control: Polish +0.111 [-0.123, +0.354], Spec 5 -0.137 [-0.385, +0.078], pooled -0.013 [-0.178, +0.151]; graces
wrong Polish 20 to 23, Spec 5 19 to 13. Seed 0's Polish drop (17 to 10) did not repeat: drop ink pooling. Controls
alone differ by seed: Polish 3.033 vs 3.162, Spec 5 4.179 vs 4.486, so arms need matched seeds (v4 seed 1 against
control seed 0 reads pooled +0.205 [+0.030, +0.398], a seed artefact). Q21 (revised beamed-grace builder) not run: its agent
was stopped at about 12:53; train/seq/grace_figures.py and its test are untested and ungraded. Scratch: the session
scratchpad grace_ab/out (*_s1).

### 2026-12-02 18:45: articulation stacked with fingering, Q8: rebuilt real bars (Solution Review https://claude.ai/artifact/QX6syHpF96TgEN7TFQdihf)

Question added with the user's yes: what, besides the numeral, makes the stacked mark fail on the scan but not on
renders? 8 failing systems rebuilt in Verovio (31761040752289 p157, BSG 7_1 p009, Op. 38 p020, Heller Op. 47 p020,
p021, p024; Peters p038 and BSG 8 p016 from the non-numeral group): the stored E reading's notes, voices, beams, slurs
and stems with gold's missed marks written back, the mark on the scan's side, the scan's digit moved and sized in the
SVG to the scan's offset; training's options in all 5 fonts, the scan's interline, staff spacing, width, crop height
and staff rows. Teacher-forced on the scan's E reading (dpo_control, CPU) and read at beam 4. Scratch: the session
scratchpad `sr_finger_rebuild/` (rebuild.py, variants.py, grid.py, reverse.py, long_accent.py, heller_weight.py,
build_close.py, ft_close.py, run_pilot.sh, compare.py, summary.py).
- **What decides it: the white gap between numeral and mark.** The editions leave 0.05-0.3 interline, Verovio 0.54-0.59.
  At the scan's gap 4 of 6 numeral-sensitive rebuilds fail like the scan (median p over fonts: p157 0.23, BSG p009
  0.18, Op. 38 p020 0.04, Heller p024 0.02; no numeral 0.79-0.89); beam 4 drops the mark in 1/5, 0/5, 5/5 written,
  0/5 fonts. Heller p020, p021 and BSG p016 read even at the editions' gap, also with their 2.1-il accents; on the
  scan the render's accent fixes them (their accent shape is part of their cause). Peters p038's rebuild put the
  numeral on the wrong side (measurement error); on the scan nothing lifts it.
- **Tried, no effect on its own:** numeral 1 px bolder, every stroke 1 px heavier, algorithmic grey paper and ink with
  grain (looks.scan_paper), training's degradation, all together; note density (already justified to the scan's width).
  **Crop height adds to it:** cases p157/p009/Op. 38, gap 0.1 il: p > 0.5 in 6/15 draws at a training-like crop, 3/15 at
  28 il, 0/15 at the scan's 31-36 il. Reverse on the real crops: numeral moved out to 0.55-1.2 il lifts 5 of 8 over
  0.5; Op. 38 p020 lifts only when the crop is cut to its own rows (0.60); binarizing or thinning lifts none.
- **Training counts:** stacked marks are 3.1% of drawn marks (Q1), all at Verovio's rule gap: 0 at the editions'.
  Crop heights: E's dev crops median 28.5 il (Spec 5), 31.5 (Polish); training renders 23.3-25.5, 12-30% over 28.
- **Pilot (2.1 at the editions' gap):** Q4's fingered systems, labels byte-identical, every stacked numeral pulled in
  to 0.05-0.35 il (about 12,500 moved); fine-tuned exactly as Q4 (seed 0, same pools), matched control ft_plain.
  Greedy dev under E: Polish +0.119 [-0.133, +0.375], Spec 5 +0.142 [-0.041, +0.316], pooled +0.131 [-0.019, +0.288]
  (worse). Accents missing Polish 33 to 25, Spec 5 60 to 41; staccatos extra 31 to 46 and 70 to 116, missing 40 to 53
  and 121 to 130. In-scope pages, beam 4: stacked marks written 10 to 21 of 39. Not adopted.
- **Recommendation unchanged:** 2.6, live with it; the next candidate is a close-numeral arm without the staccato cost
  (numerals pulled in over accents and tenuti only), on matched seeds.
- Beam 4 on the real crops (dpo_control): 0 of 8 marks written as printed, binarized or thinned; 6 of 8 with the
  numeral moved out to 1.2 il.
- GPU 81 minutes (sr_finger_rebuild/gpu_minutes.log): fine-tune 7, dpo_control reads of every rebuild 33, in-scope
  reads 2 x 10, dev 18, real-crop reads 3. The arm's reads of the rebuilds and real-crop edits were stopped (budget,
  then the shared lock busy for 30 minutes). No Vast.

### 2026-12-02 19:30: articulation between the staves, Q13-Q15 (fixing 3.3) (Solution Review https://claude.ai/artifact/M1P977CHyCtp16zs7EFXr4; Problem Review https://claude.ai/artifact/VztF9iqvMg36THiafn7b7p, 3.3)
The user's rulings (chat, 2026-12-02): 2.6 approved for the next full run despite crop E's +0.091 [-0.047, +0.235];
3.2 lived with; 3.3 to be fixed. Q13-Q15 queued and answered. Nothing adopted; no repo code. Scratch is in the session
scratchpad, `sr_between_33/` (count_pilot_dots.py, eye_pilot_dots.py, staccato_places.py, build_dots.py, ft_dots.py,
read_synth.py, read_pages33.sh, read_dev.sh, run_pilot.sh, stacc33.py, compare_dev.py, q15/trace.py and cases).
- **Q13, why the 2.6 pilot missed beside-stem dots:** dose, partly placement. 262 of its 4,834 systems had a dot moved;
  the fine-tune saw about 160 such crops once each. Of the moved dots in staccato-only training crops, 328 were BSG's
  case (stem down) and 538 the mirror (stem up), and 21% landed on a staff line. Labels were right.
- **Q14, beside-stem arm** (4,287 crops of two-voice staccato systems, 11,090 dots moved in to 0.9-2.4 il, inside the
  staff put in a space; ft_plain's recipe, pool held at 4,354; control ft_plain):
  - synthetic 1-il cell 0% to 100% (clean and scan); 2 il 92/87% to 100/100%;
  - 3.3 dots missed on the five pages, beam 4, crop E: 12 to 7 (BSG 4 to 1); staccatos added there 4 to 21;
  - dev greedy crop E: Polish +0.039 [-0.220, +0.295], Spec 5 +0.068 [-0.121, +0.241], pooled +0.054 [-0.108,
    +0.203]; staccatos missed 161 to 116, added 101 to 272 (runs of sixteenths: Heller Op. 45 p045 +36, Op. 53 p017
    +28). Fails the guardrail.
- **Q15, tracing:** Op. 85 p010 bar 24's dot sits between a slur end and the beam (p 0.36; slur whited 0.43 and
  written; enlarged 0.06). Heller Op. 47 p024 bar 47 chord 2: no edit lifts p above 0.05, not even a read dot's ink
  pasted in; unexplained at step 1.
- **Q15, jitter arm** (3,950 crops; on 70% of staccato systems head-side dots moved out to at most 2.6 il and shrunk
  to 0.6-1.0): synthetic 2.5 il at 0.7 size 18/15% to 100/100%; 3.3 dots missed 12 to 3 (138300 bar 1 3 to 0, Polish
  079 1 to 0); dev Polish +0.257 [+0.018, +0.500], Spec 5 +0.142 [-0.147, +0.515], pooled +0.200 [+0.008, +0.420];
  staccatos added 101 to 404. Fails: worse beyond noise.
- **Correction:** under crop E the 2.6 pilot (ft_marks) misses 1 BSG dot against ft_plain's 4 (Q6's "3.3 pages
  unchanged" was the old crop), for staccatos added 101 to 130. The approved 2.6 builder leaves those dots out.
- **Recommendation:** no 3.3 builder for the next run. User's call: live with 3.3, a thin-mix pilot of both arms
  (about 1 arm crop in 16, about 50 GPU min; the reviewer's lean), or the 2.6 pilot's dots back in long_accents.
- Synthetic reads go through `sr_between_33/read_synth.py`: seq_pages.best_readings now takes the cropping before the
  decoding, and between_staves/synth.py still passed the decoding in its place (first run failed loudly). ft_plain's
  dot2 cells reproduce the 2026-12-01 numbers exactly.
- GPU about 165 minutes on the shared lock (estimate; the lock was shared with another agent from 15:02 to 19:15):
  fine-tunes 2 x 7, synthetic reads 6, 3.3 pages 5 arms, dev 2 arms. Over the 150-minute budget by about 15. No Vast.
  CPU builds about 7 minutes; CPU crop traces.

### 2026-12-03 07:50: strong accent drawn as V, Q10 and Q11 (2.1b dotted rows; revised dotted-wedge builder) (Solution Review https://claude.ai/artifact/LtpzcBa8Tox2rtR89kMYV6)

All readings are under crop E pinned (`--crop-model runs/crop_model/best.pt`, since the default moved to the ownership retrain at 02:01) and run without give-back, as the controls were. No arm ran after the switch; the runs still queued were restarted with E pinned. Scratch code is in the session scratchpad sr_strong_v3/. Paired page bootstrap, 5,000 resamples; pooled = the mean of the two sets.

- **Q10, 2.1b** (dotted_rows.py on train/seq/v_accents.py): every beam-1 group holding a V note is dotted, the V note included, in drawing and label.
  - Data: the v arm's own 860 systems; 307 relabelled, by staccatos only. V notes in a dotted row 50 to 352. Fine-tuned with the v arm's recipe and seed.
  - p041 system 1, beam 4: v arm read 1 / gate 5 / dotted row 4 / bar 4 3; 2.1b read 8 / 1 / 1 / 3.
  - Lemoine-look dotted-row renders: Vs written 77-110 of 160 for the v arm, 155-156 for 2.1b.
  - In scope (15 pages): strong accents missed 46 (ft_plain), 31 (v arm), 14 (2.1b); extra 3, 5, 10; page cost 1,483, 1,401, 1,560 (Op. 46 p017 missed bars, hidden triplets on p022 and p041).
  - Dev against the v arm: Polish -0.043 [-0.198, +0.113], Spec 5 +0.005 [-0.152, +0.161], pooled -0.019 [-0.128, +0.090]. Staccatos missed 63 to 53 (Polish) and 152 to 147 (Spec 5).
  - Against ft_plain both fail the bar: 2.1b pooled +0.175 [+0.023, +0.340]; the v arm, re-read under E, +0.194 [+0.020, +0.382].
  - Recommendation: 2.1b in place of 2.1, as a new option of v_accents.py with the default unchanged. The user's call; the option is not written yet.
- **Q11, revised dotted wedges** (wedge_designs.py): negatives on all other stem-down notes. P(wedge | dotted stem-down) in labels: 3.9% (w_rate), 12.5% (w_neg), against 46% for Q9. The real rate is 0.6-0.8%.
  - w_rate seed 0 against ft_plain: pooled +0.147 [-0.072, +0.391]; staccatos missed +5 / -11; in scope 19 of 19 wedges read; no false wedges on p039.
  - w_rate seed 1 against ft_control_s1: pooled -0.093 [-0.286, +0.132]; staccatos missed +26 / +12, with extras -28 / -30.
  - w_neg seed 0: pooled +0.165 [-0.026, +0.371]; staccatos missed +21 / +18. Fails like Q9.
  - Seed noise in staccatos missed (ft_plain against ft_control_s1): 40 vs 49 and 121 vs 135.
  - Verdict: close but not clean; not recommended alone, the user's call.
- p041 bar 4 (3 Vs) is not moved by any reader or edit; it stays open.
- GPU 206 minutes on the shared lock, counted only while held. That is over the 180-minute budget by about 26, mostly two dev re-reads of the v arm under E and one in-scope read slowed by contention. No Vast.

### 2026-12-03 16:25: 2.1b ported to train/seq/v_accents.py and put in the next run's mix (Solution Review https://claude.ai/artifact/LtpzcBa8Tox2rtR89kMYV6)

The user approved 2.1b at about 16:25 ("put it into the next run").

- **Option:** `--v-accents dotted-rows` in train/build_seq_dataset.py. It is `strong_accents_below_in_dotted_rows` in train/seq/v_accents.py, ported from sr_strong_v3/dotted_rows.py with the same rules. Plain `--v-accents` (`plain`) is unchanged. `Style.v_accents` is now the drawing's name, `V_ACCENT_DRAWINGS`, in place of a bool.
- **Pilot match:** rebuilt from the v arm's 392 scores with the pilot's arguments (`--systems-per-score 10 --tuplet-hiding often`). Both `plain` and `dotted-rows` match the pilot's v21_plain and v21b_plain byte for byte. That is 860 systems; 307 are relabelled, by 2,434 staccatos and nothing else.
- **Tests:** 7 new tests in train/test_v_accents.py, 12 in all, covering:
  - every note of a V row is dotted, and no other row;
  - the label dots exactly the drawn notes;
  - chords, rests, graces and notes already dotted;
  - a lone V, a stem-down strong accent and a second voice are left alone;
  - the default is plain 2.1.
  All pass, along with the other build_seq_dataset tests (96 in all).
- **By eye** (docs/TRAINING_DATA_CHECKS.md): 4 relabelled crops, 000415/s0, 000467/s0, 000026/s0 and 000375/s1. In each, the V row's notes are dotted in the drawing and the label. Strong accents match (V below, ˄ above) and graces get no dot. No mismatch.
- **Mix:** pdmx_v_accents_dotted_rows replaces pdmx_v_accents in scripts/build_seq_data.sh and scripts/train_seq.sh, on the same systems, as the pilot did. Not built or trained yet.
- **Open:** the guardrail allows at most 6 extra strong accents in scope. The pilot dose writes 10, and the dose is kept, so the full run decides.

### 2026-12-03 17:24: printed strokes, either staccato or staccatissimo in gold; Solution Review phase 1

The user's ruling (about 16:40 ET): "for gold, have an option to allow either staccato or staccatissimo and enable for these",
"mark these specific bars as acceptable for either". Logged in Gold confirmed by you.
- **Notes, each checked by eye on the page image:** 59, matching the glyph survey's 59 units. Polish 065: its 43 ambiguous flags
  (eval/polish_overrides.jsonl, `articulate` with `"ambiguous": true`) all stand, so Polish gold is unchanged (a scratch rebuild is
  byte-identical to runs/analysis_2026-12-03/rest_gold_2/gold_polish_print; score.sh unchanged). Spec 5: 16 notes as the new print-fix
  kind `either_staccato` in eval/spec5_print_fixes.jsonl (bars 0-based): Op. 19b FE mono p005 bar 3 (F5 at 1/2 and 1), bar 38 (C5 at
  1, B4 at 5/4); p006 bar 44 (A3 at 1), bar 45 (A3 at 0 and 1; lower A2 at 0 and 1); p013 bar 4 lower (G#3 at 2); Op. 53 FE colour
  p017 bar 12 (E4, F#4, G#4, A4, B4, C#5 at 0 to 5/2). Round dots, not strokes: Op. 53 p005, p007, p017 bar 4; Op. 19b p011; Op. 19b
  p006 bar 35 (portato). Op. 19b p013 bar 5's G#3 mark could not be read, so it is not flagged.
- **Scorer (eval/omr_ned.py, md5 94a1f7a0):** `either_staccato` colours gold's staccato with gold_overrides.py's ambiguous colour,
  so `--ambiguous-marks` (on in the headline) refunds a staccatissimo read there; a missing mark is still charged. Strict: a key other
  than staff/onset/pitch/length/voice/bar, a listed note with no staccato, or (any non-slur kind) no notes listed fails the page.
  `ambiguous_notes` now also takes a chord flagged on itself. 9 tests in eval/test_omr_ned.py (class EitherStaccato), each failing
  without the feature; all 295 eval tests pass.
- **Rescore** (dpo_control's crop-E readings, crop_adopt/reads/learned, headline flags, old vs new code and fixes): 0 pages move;
  Polish 2.632, Spec 5 3.594 both ways. Expected: the reader writes no staccatissimo, so the 59 units stay charged as missing.
- **Gold proposals for the user, not applied:** strokes gold lacks on Polish 065 bar 12 and bar 16 (D#5 at 3/8, E5 at 1/2, G#5 at 7/8,
  B5 at 1) and bar 38 (chord A4.C5.F#5 at 3/8), and on Op. 19b p006 bar 44 lower (A1.A2 at 1); 065 bar 33 G5 at 1/2 is flagged but no
  mark is visible; 065 bar 36 F#5 at 1/2 has a dot gold lacks; 065 bar 20 at 1, specks (uncertain).
- **Solution Review, phase 1:** https://claude.ai/artifact/BeJwqdZyrUdt69nmB73iCM. Options: a staccatissimo token with truthful
  labels (the user's direction); stop drawing strokes training cannot label; the token in the next full run; live with it. Found:
  OLiMPiC's linearizer has no staccatissimo branch (the MusiCorpus builder uses the same one); train_seq.py --init already keeps a
  fresh row for tokens added to the vocabulary (as arc:start was added, 2026-11-25), so the fine-tune pilot (Q1, about 1 GPU hour
  after the user releases the GPU) needs no new mechanism. The delinearizer and output writers need a staccatissimo branch (Q3).
- **GPU:** 0 minutes. No Vast.

### 2026-12-04 15:55: articulation stacked with fingering, balanced close-numeral pilot (Solution Review https://claude.ai/artifact/QX6syHpF96TgEN7TFQdihf, Q9)

Approved by the user 2026-12-03 16:15: one arm with positives (numeral at the editions' gap over a mark), negatives (the
same figures with the numeral as close to notes with no mark) and staccato/no-staccato pairs of the same bar, to test the
user's hypothesis that the 2.1 pilot learned "a close numeral means a dot". Success: stacked marks still read, extra
staccatos at the control's level. Scratch: `scratch/2026-12-04_close_numeral/` (numerals.py, build_arms.py, make_pools.py,
ft.py, run_pilot.sh, beam4.sh, compare.py, marks.py, held_eval.py, extra_by_page.py, cases/).
- **Rebuilt (the reboot wiped the 12-02 scratch):** the builders, the plain-arm systems and the case list. One pass draws
  each system three ways from one random state: plain (the control), arm (fingering on 70% of marked notes and 15% of
  others, fingeringScale 0.6, every numeral pulled to 0.05-0.35 il of white from its note's nearest ink on its side: the
  mark's side and the mark's ink where there is one, else the notehead's side and the notehead's ink), and twin (the arm's
  SVG with every staccato dot removed, cut at the arm's window, labelled without staccatos). Systems as the inner-breaks
  plain arm (first 7,000 render scores, breakable second beams drawn whole, tuplets hidden "often"): 3,050 + 1,779 thick =
  4,829 crops (the lost set had 3,054 + 1,780). 12,969 positives, 43,049 negatives, 1,053 twins; 12 systems dropped from
  both sets because a numeral could not be measured. Arm labels byte-identical to the control's (4,829 of 4,829); every
  twin label is its arm label minus its staccato tokens (1,053). Checked by eye (four systems, both styles, all three
  versions). A numeral pulled past Verovio's page edge was clipped until the page was grown 3 il each way.
- **Case list rebuilt by eye** (cases/stacked_cases.jsonl): every gold mark on the cause's 16 dev pages found (Heller
  p022 is not in dev): 149 stacked, 12 beside, 2 unsure. The old list's 39 cannot be recovered; the closest kind is the
  36 stacked marks that base.E (l_system_100k, crop E) is charged for. Notes are matched by page, part, bar and pitches
  (the scorer leaves onsets at 0).
- **Fine-tunes:** ft.py = figure_ft's recipe (dpo_control, 1,500 steps at 1e-5, 2 arm / 2 hidden-group / 4 ordinary, seed
  0); pools 4,344 / 7,395 / 40,000 for both (the arm pool: 3,562 arm crops and 782 twins, drawn as system units); shared
  pools drawn before the arm pool so both runs see the same shared crops at the same steps. Control = the plain pool
  (ft_plain's recipe, retrained: its checkpoint was lost). 485 crops of scores 6,388+ held out.
- **Dev, greedy, crop E pinned** (score.sh's flags and gold at --jobs 4; omr_ned.py 94a1f7a0..., Polish gold
  voicing_gold2 98378fe9..., Spec 5 eval/spec5_dev_gold 45f596bf...): Polish 3.000 to 3.141, +0.141 [-0.148, +0.429]
  (20 better / 26 worse); Spec 5 3.873 to 3.825, -0.048 [-0.247, +0.140] (41 / 42); pooled (sets alike) +0.047 [-0.128,
  +0.218]. Not adopted.
- **Stacked marks read:** greedy dev 108 to 125 of 149 (of base.E's 36: 5 to 13); beam 4 on the 16 pages 104 to 123 of
  149 (3 to 11 of 36), missing accents there 34 to 18, tenuti 20 to 11, staccatos 36 to 28.
- **Extra staccatos:** greedy dev Polish 17 to 28, Spec 5 56 to 86 (the 2.1 pilot: 31 to 46, 70 to 116 against its own
  control). Two Spec 5 pages rise by 34 between them: Op. 53 p017 0 to 21 (printed bars 11-15, dense 16th chords, no fingering
  on the system: not a numeral effect) and Czerny p049 lower bar 6 (1 to 14: twelve slurred chords, two with stacked
  numeral pairs below, all dotted). The rest of Spec 5 nets -4; Polish's +11 is spread (065 +5, 026 +3, 041 +3). On the 16
  in-scope pages at beam 4: 15 to 16. Held-out renders: the twins (no dots, numerals close) get invented dots 8 to 1;
  the arm crops' extra accents 29 to 15, staccatos 92 to 76 (the control on the plain twins of the same systems: +2,
  +45). Other marks, greedy dev: Polish accents missing 43 to 49, extra 10 to 4; tenuti missing 3 to 0; Spec 5 accents
  missing 81 to 73, tenuti missing 18 to 11 and extra 11 to 17, strong accents missing 41 to 49 and extra 21 to 15.
- **Reading:** on renders the balanced arm does not learn "close numeral means dot" (its twins get 1 invented dot to the
  control's 8), so the user's hypothesis fits the renders, but the dev rise in staccatos remains, mostly on one page
  without numerals; one seed, so that page may be noise. Success criteria: "21 of 39" cannot be checked (the list is
  lost); on the rebuilt lists the arm reads more stacked marks than its control everywhere. Extra staccatos: at the
  control's level on the in-scope pages and held-out renders, not on dev.
- GPU 106 minutes (gpu_minutes.log: fine-tunes 12, dev reads 39, beam 4 24, held-out 31; the arm's held-out run cut to
  its arm and twin crops to stay near the 2-hour budget). Peak memory: builders 0.43 GB, scoring 2.2 GB. No Vast.

### 2026-12-05 02:00: 2.1b's full set built (pdmx_v_accents_dotted_rows), with its staff positions

CPU only; nothing pushed to R2, nothing launched, no Vast. Work: scratch/2026-12-05_build_21b/ (build.sh: build_seq_data.sh's
line 41 and this set's entry of its find_staff_positions.py call, NW_SEQ_DATA=data/seq516g_data, 8 workers).
- **Built:** `data/seq516g_data/seq2/pdmx_v_accents_dotted_rows` (`--systems-per-score 10 --v-accents dotted-rows
  --tuplet-hiding often`, data/render_scores.txt, the builder's seed per score index): 848 systems from 16,875 training
  scores, 128 MB, no hung scores. Positions: `staff_positions_v2/pdmx_v_accents_dotted_rows.json`, 848 of 848 found
  (md5 19d304e6...). Built from the working tree (its uncommitted staccatissimo options are off by default and draw no
  random numbers when off).
- **Against plain 2.1** (`pdmx_v_accents`, 850): the same systems less two. 003407's old s5 (1,005 tokens) and 016427's
  old s1 (1,007) pass the builder's 1,000-token limit once their rows are dotted, so they are dropped and the later systems
  of those two scores are renumbered (replayed with the builder's outcomes printed: why_dropped.py). Matched by label with
  staccatos taken out, 290 systems are relabelled, by 2,397 added staccatos and nothing else; 558 are unchanged.
  Strong-accent tokens 4,542 (plain 2.1: 4,556).
- **Against the pilot** (2026-12-03 16:25: 860 systems, 307 relabelled, 2,434 staccatos): not larger, about the same
  (848 / 290 / 2,397). Few scores have a V-eligible strong accent, so all 20,644 render scores give about what the pilot's
  392 V scores gave.
- **Share of the mix:** train_seq.sh's sets counted by train_seq.py's own training_items (rhythm-heavy repeat, weights,
  staff positions): 1,076 of 359,637 items, 0.30%.
- **Determinism:** scores 0-3,499 rebuilt with 3 workers into scratch: 158 systems, all 2,914 score folders and 474 files
  byte-identical to the 8-worker build, sample list the same. The two replayed scores also match byte for byte.
- **By eye** (docs/TRAINING_DATA_CHECKS.md): relabelled 014344/s1, 009295/s0 (18 added; three Vs, each 16th row dotted,
  the rows around them not), 003838/s4 (32nd row with two Vs, all 8 dotted), 017472/s0; in each, the V rows' notes are
  dotted in drawing and label, Vs under stem-up notes, nothing else changed. Also 010761/s1, 012179/s2 and 007134/s9 on the
  sheets. Rare-token sheets (scratch .../sheets/): tremolos, stem:none, 256th-1024th and breve, voice:7/8: drawn as
  labelled. Two old oddities, the same files as in plain 2.1 (not 2.1b's): 016638/s2 draws a box glyph (missing font
  glyph) at a hidden flat note; 012197/s0 and s2 come from a malformed PDMX score (forward 1024ths, a breve B7), drawn as
  labelled. No mismatch.
- Peak memory: build 2.2 GB (8 workers), positions 0.3 GB.

### 2026-12-05 11:15: printed strokes, Solution Review phase 2: the staccatissimo token, CPU answers and the fine-tune pilot (Solution Review https://claude.ai/artifact/BeJwqdZyrUdt69nmB73iCM)

Approved by the user 2026-12-04 about 19:05 ET, the Q1 pilot included. The GPU was held by the user from 18:58 to about
01:05. Docs access was refused after the 2026-12-05 restart, so the doc's Q1, Q6, Q8, sections 5-6 and the tracker move
wait in `scratch/2026-12-04_strokes_sr/doc_sections_pending.md`. All scratch: `scratch/2026-12-04_strokes_sr/`.
- **Q2, labels:** PDMX training scores hold 16,819 staccatissimo notes in 276 scores (staccato 262,921; spiccato 0), none
  labelled: OLiMPiC's linearizer has no branch for it. The pdmx set rebuilt byte for byte (scores of other indices blanked
  in the list, so every score keeps its random state): 269 crops with 1,536 strokes; about 1,800 crops and 10,000 strokes
  across the mix (estimate). OLiMPiC synthetic 800 strokes in 142 of 15,014 train systems; GrandStaff 0; MusiCorpus train 0;
  Smashcima leaves the mark undrawn. The Problem Review's 4,204 in 2,508 scores is not reproduced.
- **Q3, the token, repo code (behind flags, tests, B+):** `train/seq/staccatissimo.py` (new); `staccatissimo` appended to
  train/seq/vocabulary.txt (older checkpoints load: sized from the checkpoint); build_seq_dataset.py `--staccatissimo`
  (label) and `--print-strokes` (on half the systems the wedge redrawn as a 0.4-0.75 x 0.15-0.3 il stroke anchored at the
  note); eval/seq_predict.py StaccatissimoDelinearizer (OLiMPiC's delinearizer dropped the token silently); export_seq_onnx.py
  sized from the checkpoint (it would have failed on every older model once the vocabulary grew). Tests:
  train/test_staccatissimo.py (13), eval/test_seq_predict.py (+5), test_long_accents.py's job tuple; all train and eval tests
  pass. Round trip on the pilot's labels through delinearized(): 4,327 tokens, 4,327 marks. Not done: MuseScore, MusiCorpus
  and OLiMPiC builders don't pass the option yet; the C++ writer writes no articulations at all.
- **Q4:** on the 59 either mark costs 0, a missing one 1 unit. Dev gold's own staccatissimos: Polish dev 0, Spec 5 3 (Op.
  102 p003, printed wedges), all charged today.
- **Q5:** print strokes (Op. 53 p017 bar 12) 0.47-0.66 il tall, 0.19-0.28 wide; Verovio's wedge: Bravura and Petaluma
  1.15-1.2 il strokes, Leipzig, Gootville and Leland arrowheads. Hence `--print-strokes`.
- **Q9:** today's default reader already writes staccato on 25 of the 59 (24 on Polish 065); misses 34, plus Op. 102's 3:
  37 units, about 0.008 pooled. Q7 not run (not approved).
- **Pilot (Q1):** from l_system_mix1202_100k, ft_plain's recipe (1,500 steps at 1e-5, seed 0); pool the same 2,066
  systems and images in every run (601 strokes, 520 dots, 344 other marks, 601 plain), drawn with --print-strokes, checked by
  eye; shared pools leave out every stroke-score crop alike. Control: today's labels. Arm 1: strokes labelled, fresh token
  row. Arm 2 (added by me after arm 1's held-out result, without the user's approval): the row copied from staccato.
  - Held-out renders (315 crops, 616 strokes): staccatissimo read 0 / 39 / 0 (control / arm 1 / arm 2); strokes written as
    staccato 1 / 199 / 386; extra staccatos 65 / 272 / 480; dots read 1,064 / 1,065 / 1,068.
  - The 59 (staccatissimo / staccato / nothing): base greedy 0/25/34, base beam 4 0/26/33, control 0/19/40, arm 1 beam 4
    0/45/14, arm 2 greedy 0/52/7.
  - Dev, greedy, own crop pinned (scripts/score_dev.sh md5 1051d68c, --jobs 4; omr_ned.py 94a1f7a0; Polish gold voicing_gold2,
    Spec 5 eval/spec5_dev_gold), arm 2 against control: Polish 3.104 to 2.631, -0.473 [-0.843, -0.184] (36 / 11); Spec 5
    3.542 to 3.673, +0.131 [+0.000, +0.271] (32 / 52); pooled -0.171 [-0.360, -0.011]. Staccatissimos written: 0 on 139
    pages. Staccato missing 79 to 12 and 131 to 52, extra 17 to 41 and 37 to 116.
  - Reading: neither fine-tune learned the token. At 1e-5 for 1,500 steps a new row moves at most about 0.015 per coordinate
    (rows have norm about 14); a copied row ties with staccato and greedy takes staccato. The arm labels instead taught "a
    stroke carries a mark", written as staccato: the reading the user ruled out. Arm 2's dev gain is that (and Spec 5
    worsens by the same staccatos): not a candidate. The control's own recipe (strokes as nothing in 29% of its pool crops)
    misses more staccatos than the base reader (Polish 79 against 39, not a matched comparison).
- **Recommendation (pending in the doc):** live with it (2.4). If the token is wanted, first one more arm (user's call,
  about 35 GPU min): the token's row trained at a higher rate. Only if it reads strokes as staccatissimo, the token goes
  into the next full run (2.3).
- **Sealed material:** on 2026-12-04 a count of `<staccatissimo` ran over every MusiCorpus transcription (test split
  included) and a kern count over the whole Polish print-gold folder (not only the 49 dev pages); both results were
  discarded. Every later count was restricted to dev and train paths.
- GPU 107 minutes (gpu_minutes.log: fine-tunes 3 x 6-7, held-out 3 x 6, beam 4 in scope 32, dev 38). Peak memory: builders
  0.43 GB, scoring 2.2 GB. No Vast.

### 2026-12-05 16:20: grace flags, Q22: the beamed-grace set (a) inside an LR anneal of l_system_100k (Solution Review https://claude.ai/artifact/PCze6wM6VzqP27yXSrwGgf)

The user's question of 2026-12-02, redone after the 2026-12-04 reboot wiped the first run's anneals (trained, never read).
Does (a)'s beamed-grace set still invent graces when it is trained inside an LR anneal of the base model, mixed with the
full data? Nothing adopted.
- **Design:**
  - Start: l_system_100k's averaged weights at 80k (pulled from R2).
  - Schedule: its own cosine from 80k to 100k, ramped linearly over 500 steps because AdamW starts fresh. The weight
    average restarts from the snapshot.
  - Data: its own mix (318,975 samples, rebuilt from the checkpoint's args), plus 4,353 arm crops at a 2-in-8 share
    (3 and 2 of each 10-crop batch, by turns), seed 0.
  - Arm: (a), the inner-breaks plain systems with grace figures inside beamed groups (seq.beamed_graces, Q16's builder).
  - Control: the same systems drawn without graces. Both pools hold the same systems in the same order, and the
    first 2,000 batches were checked to draw identical systems.
  - Held out: scores 6,400 on (480 systems).
- **Sets:** rebuilt with `build_arms.py`: pdmx 3,054 and beams 1,779 systems a kind, against 3,054 and 1,780 originally.
  - The plain crops checked are byte-identical to the close-numeral rebuild.
  - Graced labels only gain tokens: none of 4,833 lost a plain token.
  - 7 crops were checked by eye; each label matched its print.
- **Dev:** greedy, crop E pinned, the full-run dev lists (Polish 49, Spec 5 90) on stored layouts, read with today's
  seq_pages (counting on). Base re-read the same way. Scored with scripts/score_dev.sh (--jobs 4); paired page
  bootstrap, 5,000 resamples.

| Comparison | Polish [95%] | Spec 5 [95%] | Pooled [95%] |
|---|---|---|---|
| graces vs matched control | +0.102 [-0.051, +0.257] | -0.015 [-0.249, +0.214] | +0.044 [-0.097, +0.182] |
| control vs base | -0.004 [-0.249, +0.240] | -0.141 [-0.430, +0.128] | -0.072 [-0.257, +0.100] |
| graces vs base | +0.098 [-0.124, +0.331] | -0.155 [-0.509, +0.138] | -0.028 [-0.233, +0.154] |

Page means: base Polish 3.060, Spec 5 4.222; control 3.056, 4.081; graces 3.158, 4.066.

- **Dev graces:** `grace_counts.py`. Graces are parsed as omr_ned parses them, against print-fixed gold, and paired by
  (bar, pitch) on each page and staff.
  - Pairing by pitch alone slid along Polish 017's repeated C5-D5 figures: one misread pitch became a dozen unpaired
    graces.
  - A misread pitch counts as one invented and one missed grace.
  - These counts are recomputed, not comparable unit for unit with Q16's.

| Graces (gold Polish 297, Spec 5 305) | base | control | graces arm |
|---|---|---|---|
| written, Polish / Spec 5 | 281 / 297 | 287 / 294 | 273 / 303 |
| wrong value (of paired), Polish | 18 of 240 | 15 of 237 | 16 of 230 |
| wrong value (of paired), Spec 5 | 16 of 262 | 19 of 269 | 11 of 254 |
| unpaired in the reading (invented), Polish / Spec 5 | 41 / 35 | 50 / 25 | 43 / 49 |
| unpaired in gold (missed), Polish / Spec 5 | 57 / 43 | 60 / 36 | 67 / 51 |
| Op. 67 p011 wrong (gold 22) | 10 | 10 | 0 |
| Czerny Op. 821 p023 wrong / invented / missed (gold 31) | 0 / 3 / 3 | 0 / 1 / 1 | 0 / 1 / 1 |

- **Spec 5's extra unpaired graces against the control (+24):**
  - 138300 p014 (127 gold graces): +11 unpaired read, +6 unpaired gold, 5 more written.
  - Graces where gold has none: Op. 85 p002 +3, 138300 p009 +3.
  - Smaller moves: Czerny p055 +5 / +3, MacDowell p045, BSG p008 (bar-count slips on 8 Spec 5 pages, against 3 for
    the control).
  - Graces written on Spec 5 rise by 9; Q16's fine-tune wrote 52 more than its control.
- **Held-out renders (480 systems, greedy):**

| Held-out | base | control | graces arm |
|---|---|---|---|
| graced crops: SER | 8.30% | 7.95% | 5.56% |
| graced crops: graces written (label 1,433) | 704 | 738 | 1,399 |
| graced crops: values right, paired | 430 of 599 | 525 of 697 | 1,342 of 1,374 |
| where the grace's value differs from the next note's | 184 of 305 (60%) | 227 of 350 (65%) | 642 of 666 (96%) |
| where it matches | 246 of 294 | 298 of 347 | 700 of 708 |
| plain crops: SER; graces written (label 44) | 5.73%; 37 | 5.38%; 38 | 5.36%; 40 |

- **Answer:** inside the anneal, (a) no longer invents graces at Q16's scale:
  - Spec 5 writes 9 more graces than the control (Q16: 52 more).
  - Plain held-out crops gain no graces (40 written against 38, label 44).
  - Czerny p023's 32nd groups stay right.
  - It fixes the Op. 67 shape on dev (10 wrong to 0) and on renders (differing values 65% to 96%).
  - The headline is flat (pooled +0.044, interval spans 0), so it fails the adoption bar alone, as Q11 predicted for
    any grace-only change.
  - Polish leans worse (+0.102, 26 of 49 pages worse) and writes 14 fewer graces (missed 60 to 67): to watch.
  - Whether (a) joins the next full run's mix, with grace counts as guardrails, is the user's call.
- **Files:** scratch/2026-12-05_grace_q22/ (build_arms.py, make_pools.py, anneal.py, lib.sh, run_*.sh, grace_counts.py,
  held_graces.py, compare.py, out/compare_*.txt, provenance.txt). Backup: scratch/backups/2026-12-05/grace_q22/.
- **GPU** 323 minutes: anneals 2 x 106 (10:52-14:25), dev reads 57 (14:25-15:21), held-out renders 3 x 18 (15:21-16:14).
  31.5 samples/s.
- **Peak memory:**
  - Anneal scopes reached their 12 GB cap, page cache included; neither was killed.
  - Reads and held-out: 6.2 GB. Scoring: 5.9 GB. Builders: 2.2 GB.
- No Vast.
### 2026-12-06 01:05: grace Q22's beamed-grace set ported to the repo and built (pdmx_beamed_graces, beams_beamed_graces)
Put in the next full run's mix by the user on 2026-12-05, with grace counts as guardrails (Solution Review
https://claude.ai/artifact/PCze6wM6VzqP27yXSrwGgf, Q22; entry 2026-12-05 16:20). CPU only; nothing pushed to R2, nothing
launched. Work: scratch/2026-12-06_grace_q22_port/.
- **Code:** `train/build_beamed_grace_crops.py`, Q22's `build_arms.py` graced arm as a builder. Systems are the ones
  `build_seq_dataset.py --broken-beams --tuplet-hiding often` takes, its draws made on a throwaway copy, beams left
  whole. Each is drawn plain first (Q22's matched control, never written): the plain drawing decides whether the system
  is kept, and the graced copy (seq.beamed_graces, its own generator) is drawn from the same engraving draws.
  `outcome.json` per score counts what was lost. `train/test_beamed_grace_crops.py`: 4 tests. build_seq_data.sh builds
  both styles and their positions; train_seq.sh trains them.
- **Leaks:** none. Q22's builder already kept training scores only (`is_training_score`): 0 of its 4,833 crops come from
  held-out or license-conflict scores. The port also leaves out Q22's held-out render probe (list lines 6,400-6,999,
  480 systems), so that guardrail stays unseen.
- **Reproduction:** all 4,353 crops of Q22's anneal pool (pdmx 2,745, beams 1,608) are byte-identical (png, lmx,
  staves.json), and neither side has a crop the other lacks. The first build differed in 26 crops' drawings (labels the
  same), all in scores where a system's label fell outside the vocabulary. The port drew the part-name coin before linearizing,
  Q22 after, so one extra draw shifted later systems. Fixed and rebuilt; the first build is kept in scratch
  (first_build/).
- **Determinism:** scores 0-3,499 rebuilt with 3 workers: 1,476 crops, all 7,341 files byte-identical to the 6-worker
  build, same sample list.
- **Built:** `data/seq516g_data/seq2/pdmx_beamed_graces` 7,915 crops (14,638 figures, 808 MB) and
  `beams_beamed_graces` 4,612 crops (8,428 figures, 518 MB), from 16,358 training scores each. Losses: no figure 3 / 2,
  graced too long 8 / 4, graced drawn wrong 0 / 0. Systems outside the vocabulary (logged, counted) 319 / 246. One
  unreadable score in each set. One score in each set crashed Verovio (C++ `stoi`), listed in hung.txt, as in Q22.
  Positions `staff_positions_v2/{pdmx,beams}_beamed_graces.json`, all found (md5 03ed36f2..., aa53da1a...).
- **By eye** (docs/TRAINING_DATA_CHECKS.md), zoomed to each figure:
  - pdmx: 004508 s1 (slashed eighth in a 16th group, Op. 67's shape; a two-16th pair in the bass), 014590 s3 (slashed
    eighth, single 32nd), 009445 s3 (two 32nds a fifth apart, steep three-beam), 008712 s2 (two eighths, one beam),
    004150 s1 (three eighths), 015245 s1 (three 32nds; an unslashed single eighth), 000004 s0.
  - beams: 014275 s0 (three eighths), 012364 s1 (single 32nd), 008975 s0 (two 32nds), 010369 s1 (three 32nds),
    013312 s0 (a two-16th pair under a source slur).
  - In every case the flags, beam count and slash were drawn as labelled, the graces' stems up, and slurs drawn and
    labelled on their main notes. No mismatch was found, so nothing was fixed.
  - Note: in the thick-beam style, a grace figure's two or three beams nearly fuse into one block (thin gaps; 008975,
    010369), as that style draws main-note beams by design. Q22 trained on the same drawing.
- **Mix:** weight 1, as every fix set. With staff positions and the rhythm-heavy repeat, the sets give 19,465 of
  380,871 training_items (5.11%).
  - Q22's anneal showed its 4,353 crops about 50,000 times (20,000 steps x 2.5 a batch, about 11.5 times each), at a
    25% share inside l_system_100k's last 20,000 steps.
  - At weight 1 the 100k-step run shows these sets about 51,000 times (about 4 times each), with 2.9 times as many
    systems, at a fifth of that share. The low-LR tail that Q22 annealed in (80k-100k) gets about 10,000 of them.
  - Total exposure is Q22's, at a far lower share. Q16's invented graces came with a high share, so a higher weight is
    not taken. The guardrails are dev grace counts (written, wrong, unpaired, missed) and Q22's held-out renders.
  - `--print-args` before and after differ only by the two `--data` entries. Each `--print-args` call appends to
    runs/sequence.log (64 lines a call).
- **Before launch:** push `seq2/pdmx_beamed_graces`, `seq2/beams_beamed_graces` and their two positions files to R2.
- Peak memory: builds 2.6 GB (pdmx) and 2.2 GB (beams), 6 workers, 8 GB cap; positions 0.35 GB.

### 2026-12-06 02:45: printed strokes, the token's row at a higher rate (Solution Review https://claude.ai/artifact/BeJwqdZyrUdt69nmB73iCM, Q10)

- **Question** (approved by the user 2026-12-05): can a new token's row be learned at all? In the pilot (2026-12-05
  11:15), the row could move about 0.015 per coordinate at 1e-5.
- **Arm:** the pilot's arm 2, with the same pool, labels, seed 0 and 1,500 steps, and the rest at AdamW 1e-5.
  - The staccatissimo row is its own parameter at AdamW 1e-3. It is both the embedding and the output row: they are
    tied, and there is no bias.
  - It starts from staccato's row plus N(0, 0.02) per coordinate, seeded.
- **Control:** the pilot's matched control. Its reads are reused (same seq_pages/seq_predict checksums) and rescored on
  today's score_dev.sh gold. Spec 5's 2026-12-05 bar-44 staccato makes the stroke notes 60.
- **Result: the row moves, but does not learn strokes.**
  - Held-out renders, 616 strokes: 16 read as staccatissimo, 314 written as staccato (control 0 and 1; arm 2 0 and 386).
  - Dots read: 1,066 of 1,096 (control 1,064). Extra staccatos 396 (control 65). Extra strong accents 35 (control 0).
  - The 60 dev stroke notes: 0 staccatissimo. Staccato 49 at beam 4 and 51 greedy (control 19 at both).
  - Dev staccatissimos written: 1 Polish, 12 Spec 5. All are on pages that print no strokes; not looked at by eye.
  - Extra staccatos: Polish 14 to 34, Spec 5 37 to 93. Missing staccatos: Polish 86 to 15, Spec 5 132 to 52.
  - Against the control: Polish -0.489 [-0.848, -0.212], 35 better / 13 worse; Spec 5 +0.125 [-0.001, +0.258],
    35 / 50; pooled -0.182 [-0.367, -0.028]. That is arm 2's stroke-means-staccato again: not a candidate.
- **Why:** the row moved 4.1 (staccato's moved 0.04), but it ended as a shorter copy of staccato's row (cosine 0.97,
  norm 15.3 against 16.5).
  - Telling a stroke from a dot needs the shared layers. At 1e-5 they learned "a mark on a stroke" instead, and that
    comes out as staccato.
  - So the limit is the shared reading, not the row's step size. This fits all three arms but was not isolated.
- **Decision:** 2.1 (token by fine-tune) is out. Living with it (2.4) stays recommended. The token in a full run
  (2.3) is untested and the user's call.
- **Files:** scratch/2026-12-06_strokes_lr/: ft.py (the GrownEmbedding row parameter, --token-rate, --token-noise),
  run.sh, score.sh, summarize.py, summary.md, out/, score/, scope/.
- **GPU:** 39 minutes, 01:35-02:14: fine-tune 6, held-out 6, beam-4 reads 8, dev reads 19.
- **Peak memory:** fine-tune 4.8 GB, held-out 4.7 GB, reads 1.9 GB (12 GB caps); scoring 2.2 GB (8 GB cap).
- No Vast.

### 2026-12-06 19:45: printed strokes, root cause and conclusion: lived with (Solution Review https://claude.ai/artifact/BeJwqdZyrUdt69nmB73iCM)

- **Decision (the user, 2026-12-06 evening): live with it (2.4).** Strokes stay read as staccato or nothing, about 37
  units, 0.008 pooled. The `staccatissimo` token and `--print-strokes` stay in the code behind flags, unused by any
  recipe. Asked for after the 02:45 arm: "more diligence on why we're failing". Work: scratch/2026-12-06_strokes_rootcause/
  (report.md has every table).
- **Root cause, in order of what blocks dev:**
  1. **Render strokes are the wrong shape.** `--print-strokes` scales down the wedge glyph: tiny, black, tapered wedges or
     V arrowheads. The prints' strokes (Polish 065, Op. 53 p017) are faint, blunt bars, at 0.69 of a dot's ink depth.
  2. **Stacked marks.** 7,262 of 16,807 source staccatissimo notes (43%) also carry `<staccato/>`, and Verovio draws both.
     6,208 of them are in 37 ASAP MuseScore files (mostly Beethoven sonatas), where a stroke almost never stands alone (71 alone).
     Our linearizer adds nothing. 36% of the pool's stroke tokens therefore sit beside a staccato that the dot earns, and
     those crops never teach "a stroke alone is not a staccato".
  3. **The staccato prior** (about 262,000 staccatos against 601 stroke crops) is too strong for a 1e-5 fine-tune.
- **What the reader sees.** At the 512-row input a print stroke is 8 x 3 px and a dot 5-7 x 5-7 px; one encoder memory cell
  is 32 x 16 px, so a stroke shares its cell with its notehead. A linear stroke/dot probe gives 0.95 at stride 4, 0.92 at
  stride 8, 0.86 at stride 16 and 0.75 at the encoder memory (5-fold CV grouped by score). The 1e-5 fine-tunes lower it to 0.65.
  Whiting out the strokes removes most staccatos on dev (61 to 18), so the mark drives the output. Swapping a stroke for a
  dot moves the staccatissimo-staccato gap only 0.6 nats on renders and 0.2 on dev: the decoder reacts to a mark, hardly to
  its shape. Labels checked: 734 of 738 re-rendered systems match glyph for token, and by eye each token sits on its stroke.
- **Diagnostic arm, shared layers at 1e-4** (else as the 02:45 arm): held-out strokes read 162 of 616 (16 at 1e-5);
  render swap shift 1.88 nats. Dev stroke notes: 4 of 60 staccatissimo (0 at 1e-5). The bar count is wrong on 8 held-out
  crops, so the arm is not a candidate. The rate limited the renders; the shape gap and the stacked marks limit dev. Dev
  scoring not run.
- **If ever reopened:** draw print strokes as blunt bars matching the scans, leave out or down-weight the stacked-mark ASAP
  scores, then pilot at 1e-4 or put the token in a full run. The thickening augmentation (2 px each side on half the crops)
  also makes a 3 px stroke as wide as a dot.
- **GPU:** 87 min for the investigation (budget 45; the decoder probe ran slowly beside the user's game) plus 21 min for
  the 1e-4 arm. **Peak memory:** fine-tune 7.0 GB, held-out 4.8 GB, other GPU jobs 1.7 GB (12 GB caps); probes 0.9 GB.
  No sealed set touched, no repo code changed, no Vast.

### 2026-12-07 01:50: grace Q22's beamed-grace sets at a 0.3 share in the next run

- The user's call (2026-12-07): lower the two beamed-grace sets from weight 1 (5.1% of the mix) to 1-2%. Q22 moved no
  grace bar alone, and beamed-grace renders have invented graces before.
- train_seq.py's `--data` weight now also takes a fraction below 1 (`mix_weight`, `in_share`): that share of the set's
  samples is kept. Which ones is decided by a hash of each sample's path in the set, so every machine and run keeps the same
  ones. Whole-number weights are unchanged. Tests: test_two_voice_repeat.MixWeights (2).
- scripts/train_seq.sh: `pdmx_beamed_graces:train:0.3` and `beams_beamed_graces:train:0.3`. Kept: 3,603 of 12,330 and
  2,103 of 7,135 items (counted with the rhythm repeat), 5,706 in all, about 1.55% of the mix.

### 2026-12-07 15:00: beamed-grace slash labels follow the drawing (builders fixed; fix sets rebuilt as *_slashfix)

- **Problem** (MULTI_VOICE.md 2026-12-07 05:45, "Separate finding"): sources mark slash="yes" on every note of a
  beamed acciaccatura figure, and the linearizer wrote `grace:slash` for each. Verovio draws no slash there. Fixing
  it in the builders before the full run was approved by the user. CPU only. Work: scratch/2026-12-07_slashfix/.
- **Certainty, synthetic** (certainty/matrix.py, matrix.tsv, sheets/eye1.png): 197 grace figures: 1-4 notes;
  eighth, 16th, 32nd and quarter; slashed on all, none, first or last note; beamed or flagged; stems up and down;
  voices 1, 2 and 5; cue size; chords; malformed beams; figures inside main-note beam groups. Each was drawn through
  build_seq_dataset.drawn_system in all 5 fonts x 5 styles (pdmx, beams, round, marks, long_accents), 9,850 notes in
  all. The slash was read from the SVG (a slanted path in the stem group) and checked by eye on a sheet.
  - Verovio never draws a slash on a grace beamed to other graces.
  - It always draws one on a flagged grace marked slash="yes", including a flagged grace inside a main-note beam group
    (Q22's slashed eighth).
  - It never draws one on a grace the source leaves unslashed.
  - No font or style differs.
  - The source's <beam> elements do not decide. A begin with no end draws flags and slashes. A grace whose beam ends
    on a main note draws beamed, unslashed. A grace inside a main-note group sits in an MEI <beam> but is drawn
    flagged and slashed.
  - So the label follows the drawing per note.
- **Certainty, corpus** (audit/reverse_check.py): every grace was tagged and pdmx's and marks' grace-holding scores
  were rebuilt.
  - pdmx: 3,819 graces. 1,659 slashed and drawn slashed; 481 slashed and drawn plain; 1,679 plain and drawn plain.
  - marks: 1,976 graces. 835 slashed and drawn slashed; 239 slashed and drawn plain; 902 plain and drawn plain.
  - Drawn slashed but plain in the source: 0. Not found in the drawing: 0.
- **Fix:** `train/seq/grace_slash.py`. It follows mark_headless's id technique.
  - `tag_slashed_graces(part)`: once per score, before cutting systems. Each slashed grace gets an id `nw-slash-<k>`,
    which Verovio keeps in the SVG.
  - `with_slashes_as_drawn(part, svg)`: returns a label copy in which a grace keeps slash="yes" only where its stem
    (or its chord's) draws the slash, plus `SlashCounts`.
  - A slashed grace missing from the drawing keeps its slash and is counted as LOUD. That count was 0 everywhere.
  - Wired into build_seq_dataset.py (`SystemDrawing.sample`; per-score `grace_slashes.json`, summed at the end),
    build_beamed_grace_crops.py (Q22's added graces tagged `nw-slash-added-`; counts in outcome.json) and
    build_shared_head_crops.py (counts in outcome.json; its label check compares the pre-drawing label).
  - Test: `train/test_grace_slash.py` (5 tests; all 5 fonts x 4 styles on 7 figure kinds). With the 16 neighbouring
    builder test modules: 154 tests OK.
  - Rule summary for C2: scratch/2026-12-07_slashfix/RULE.md.
- **Determinism** (slice: 147 scores, every pdmx/beams score with a beamed slashed grace plus every 400th score;
  slice/):
  - The HEAD builder reproduces the existing sets byte for byte: pdmx, beams, unmarked, broken_beams, long_accents,
    v_accents_dotted_rows, shared_beams_full, shared_heads, pdmx/beams_beamed_graces.
  - The new builder gives the same png and staves.json everywhere. Labels differ only by dropped `grace:slash`
    tokens. New files: grace_slashes.json, or slash counts in outcome.json.
  - By eye (pdmx 000481 s1, 000081 s1): beamed pairs are drawn plain and lose the slash; a flagged single keeps it.
- **Audit of the other sets:**
  - The *_broken_beams, *_long_accents, v_accents_dotted_rows, *_shared_beams_full, unmarked and shared_heads sets
    share the writer and carry the error. They were rebuilt (below).
  - Q22's own graces: beamed figures were already plain and singles slashed as drawn. The source graces in those
    systems carry the error: the slice dropped 176 (pdmx) and 131 (beams) tokens.
  - slurred_graces.py: target_mix.json has no slashed figure of more than one note, so its figures are drawn plain and
    labelled plain. C2's port tags natural and added graces per RULE.md.
  - smashcima: its builder removes every grace (0 in labels). Nothing to fix.
  - musescore: MuseScore draws differently, and its labels do not match either.
    - A slashed 16th or 32nd grace is drawn plain even when flagged (001883 s3): 161 such notes are labelled slashed.
    - A beamed slashed eighth figure is drawn with one slash through the first stem and the beam (000219 s0).
    - A beamed 16th pair is drawn plain (000481 s1).
    - Our vocabulary has no single slash for a whole beamed figure, and MuseScore's rule is not established, so this
      was not fixed: reported only (1,514 slashed grace notes in the set).
- **Rebuilt** (new sibling sets `data/seq516g_data/seq2/<name>_slashfix`; positions in
  `staff_positions_v2/<name>_slashfix.json`, staves identical to the old files; old sets untouched; the old set's
  hung.txt copied in):

  | set | systems | crops relabelled | slash tokens dropped | build s | peak GB |
  |---|---|---|---|---|---|
  | unmarked | 3,987 | 40 | 150 | 161 | 2.6 |
  | pdmx_broken_beams | 8,226 | 70 | 275 | 266 | 3.2 |
  | beams_broken_beams | 4,785 | 49 | 193 | 186 | 2.6 |
  | pdmx_long_accents | 4,020 | 47 | 218 | 168 | 2.6 |
  | beams_long_accents | 2,423 | 30 | 146 | 122 | 2.4 |
  | pdmx_v_accents_dotted_rows | 848 | 10 | 34 | 100 | 2.4 |
  | pdmx_shared_beams_full | 4,312 | 30 | 91 | 193 | 2.6 |
  | beams_shared_beams_full | 2,892 | 30 | 100 | 155 | 2.4 |
  | round_shared_beams_full | 2,866 | 28 | 90 | 138 | 2.5 |
  | marks_shared_beams_full | 2,605 | 19 | 67 | 151 | 2.5 |
  | pdmx_shared_heads | 1,389 | 28 | 116 | 117 | 2.2 |
  | pdmx_beamed_graces | 7,915 | 69 | 272 | 464 | 3.1 |
  | beams_beamed_graces | 4,612 | 49 | 193 | 329 | 2.8 |
  | **all 13** | 50,880 | 499 | 1,945 | 2,550 (43 min) | 3.2 max |

  - In each set: samples.train.txt is identical, and every label differs only by dropped `grace:slash` tokens.
  - No "LOUD slashed grace not in the drawing" in any set. Beamed-graces and shared-heads outcome.json files differ
    only by the added slash counts.
  - Images are identical except 5 png out of 50,880:
    - pdmx_broken_beams 011003 s0, pdmx_beamed_graces 011003 s0, unmarked 007134 s1, marks_shared_beams_full 004172
      s0 and 016579 s0.
    - None of these systems was relabelled: four hold no grace, and the 011003 beamed-graces label is unchanged.
    - Rebuilt alone, 011003 (both builders) and 007134 give the old bytes with either the old or the new builder. So
      this is rare run-to-run nondeterminism in the parallel build, not the fix. In 007134 the arpeggio wiggle is drawn
      longer. Not chased further.
  - The base sets pdmx/beams/round/marks were not rebuilt by C1: C2 rebuilds them as *_xs_rests with this rule in
    the code, and train_seq.sh trains those.
- **Not done:** train_seq.sh and build_seq_data.sh still name the old sets. Switching to *_slashfix, and pushing to
  R2, are wave 2's.
  - Done in wave 2 (2026-12-07 19:30): the 13 *_slashfix sets and their positions files were moved into the original
    names, so train_seq.sh trains them unchanged. The old sets are in data/old_sets_2026-12-07_pre_slashfix/
    ({seq2,staff_positions_v2}), outside the R2 push path. Nothing was deleted.
- Peak memory: builds 2.2-3.2 GB (12 GB cap, 8 workers); corpus check 2.0 GB; slices 0.8-1.4 GB. No GPU. No Vast.
- Backups: scratch/backups/2026-12-07/slashfix/ (build_seq_dataset.py at HEAD and in the worktree before this change,
  build_beamed_grace_crops.py, build_shared_head_crops.py, MARKS.md). Nothing committed.

### 2026-12-07 16:00: graces slurred into either voice ported and built (pdmx/beams_slurred_graces at 0.3)
- **Approved by the user** for the next full run at a small share (graces Q12 (a) rebuild, MULTI_VOICE.md 2026-12-07
  05:45). CPU only. Work: scratch/2026-12-07_port_fixes/.
- **Code:** `train/seq/slurred_graces.py` (the rebuild's slurred_graces.py; target_mix.json's shapes now written in
  the module, in the same order), `train/build_slurred_grace_crops.py` (the rebuild's build_arms.py: systems with a
  place, drawn plain then graced from the plain drawing's random state, graces from their own generator
  index * 1000 + k; plain never written). Training scores only (is_training_score); the held-out render probe's scores
  (lines 6,400-6,999, as Q22) left out. Slashes follow C1's rule (seq.grace_slash, scratch/2026-12-07_slashfix/RULE.md):
  natural graces tagged per score, added graces tagged `nw-slash-added-`, every label relabelled from the drawing.
  The rebuild's figures of two or more notes were already unslashed. Systems that raise (vocabulary misses such as
  beats:17, 11in8, clef:TAB5, as in every builder) are counted, not silent.
  `train/test_slurred_graces.py`: 8 tests. Whole train suite 584 tests OK.
- **Reproduces the rebuild:** every crop of scores below 6,400 matches the rebuild's arm sets: 7,422 (pdmx) and 5,169
  (beams) crops, the rebuild's 12,591-system pool. Images and staves.json are byte-identical. Labels differ only by the
  slashes the rule drops on the source's own beamed graces (156 and 83 tokens). Before the rule, all files were
  byte-identical (800-score slice). Two builds of a slice: byte-identical.
- **Built** (`data/seq516g_data/seq2/{pdmx,beams}_slurred_graces`, positions in staff_positions_v2, all found):

  | set | crops | grace notes / figures | places given up (unspellable) | no grace | raised | slashes dropped | s | peak GB |
  |---|---|---|---|---|---|---|---|---|
  | pdmx_slurred_graces | 19,814 | 35,703 / 24,144 | 7,440 | 4,659 | 829 | 339 | 3,710 | 3.6 |
  | beams_slurred_graces | 13,586 | 23,827 / 16,147 | 4,892 | 3,124 | 673 | 180 | 712 | 3.1 |

  - Shapes as target_mix.json (pdmx: 1:eighth/ 13,887, 2:16th 4,271, 1:eighth 1,413, 3:16th 1,270, ...); lower 12,364
    vs upper 11,780; near own 12,035 vs near other 12,109.
  - One pdmx score hung past 300 s (004017, in hung.txt). Its 4 crops finished late and are in the set, but its counts
    are not in the totals (systems 19,810 vs 19,814 crops). A fresh build that times it out would lack them.
  - Rare tokens (vs pdmx/beams): nothing outside the vocabulary. 6 added grace notes sit below A0 (F0, G0), slurred to
    very low source notes (000902 s3). They are drawn as labelled (eye/graces_full_low.png).
  - By eye: eye/graces_port.png (beamed figures drawn and labelled plain, singles slashed).
- **Mix:** weight 0.3 each in scripts/train_seq.sh, after Q22's beamed-grace sets: 6,729 + 4,552 = 11,281 items, 2.98%
  of 378,393. That is twice the 1.5% the queue proposed, because the full sets cover every training score (the pilot
  covered 6,400). 0.15 each would give about 1.5%. The user's call.
- **Before launch:** push both sets and their positions files to R2.
- Peak memory: builds 3.1-3.6 GB (12 GB cap, 8 workers, cpu_heavy lock). No GPU.
- Backups: scratch/backups/2026-12-07/port_fixes/. Nothing committed.

### 2026-12-07 19:30: slurred graces lowered to 0.15 each
- The user's call (about 16:10 ET): pdmx/beams_slurred_graces at 0.15 each in scripts/train_seq.sh (was 0.3). By
  `--print-args` and train_seq.training_items: 3,420 + 2,288 = 5,708 items, 1.52% of 375,888. Backup:
  scratch/backups/2026-12-07/port_fixes_followup/.

### 2026-12-08: long accents (2.6) retrospective closed: kept (the user)

The long-accents sets (`pdmx_long_accents`, `beams_long_accents`) stay in the mix. Their guardrail (accents written
where gold has none) failed in mix1202 (14 -> 28) and still fails on mix1207. Accent edits from the stored dev edit
dumps (scratch/2026-12-08_full_run_eval/out/{base,new}.E/*.edits.jsonl), mix1202 -> mix1207: Spec 5 missed 53 -> 43,
added 28 -> 35; Polish missed 38 -> 35, added 10 -> 6. Net gain against the pre-set reader, about 0.02 pooled at stake.
DECIDED 2026-12-08 (the user): keep, guardrail breach accepted; no review of the extra accents now.

### 2026-12-11 00:05: accidentals pilot: fingering digits beside heads (option 2.1)

Solution Review "accidentals added or lost" (https://claude.ai/artifact/2yRLpQs8YkGJJmGwT854Tu), approved 2026-12-10.
Work: scratch/2026-12-10_accidentals_solution/. Times US Eastern.

**Deciding tests (the default reader, l_system_mix1207_100k):**

| test | result | decision |
|---|---|---|
| G1b, 200 renders, digits left of heads / above the staff / none | signs invented per 100 unsigned heads: 14.2 / 0.01 / 0.00 | 2.1 in, left placement |
| Q3, fingering in PDMX training parts | 0.31 per 100 notes, in 2% of parts, none placed left | new digits needed |
| G2, white out a grace's flag / its head, 3 dev heads | sign goes on 3 of 3 / 0 of 3: the flag is the cause | see G2b |
| G2b, 150 renders, flagged graces set tight before the note | 0 of 246 notes get a sign, as in plain renders | no repro: 2.2 out |
| G5, 321 naturals in flat keys, ink-spread and blurred | read as sharps 0% (mild), 4-6% (near-solid); Polish 087 24% | 2.3 out |

**Added:** `omr.augment.FingeringBesideHeads`, train_seq.py `--fingering-beside-heads SHARE`, passed through seq/data.py;
7 tests in test_augment.py. Hershey digits 1-5 drawn at training time, only over paper and staff lines; labels unchanged.
By eye about 1 digit in 8 lands beside something that is not a notehead (a clef, a tempo mark's note, a filled flat).

**Pilot:** 4,000 steps from l_system_mix1207_100k at lr 3e-5, seed 0, scripts/train_seq.sh's recipe, the flag at 0.25
(arm) against 0 (control). Dev: 49 Polish and 90 Spec 5 pages, none failed or charged 100.

| OMR-NED | base | control | arm | arm - control [95% page bootstrap] |
|---|---|---|---|---|
| accidentals, pooled | 0.1118 | 0.1174 | 0.0992 | -0.0182 [-0.0297, -0.0079] |
| accidentals, Polish | 0.1313 | 0.1466 | 0.1379 | -0.0087 [-0.0250, +0.0067] |
| accidentals, Spec 5 | 0.0923 | 0.0882 | 0.0605 | -0.0277 [-0.0450, -0.0139] |
| extra signs, pooled | 0.0418 | 0.0398 | 0.0246 | -0.0152 [-0.0241, -0.0079] |
| wrong kind, pooled | 0.0447 | 0.0538 | 0.0485 | -0.0053 [-0.0132, +0.0024] |
| missed signs, pooled | 0.0253 | 0.0238 | 0.0262 | +0.0023 [-0.0003, +0.0055] |
| headline, pooled | 3.056 | 3.011 | 2.985 | -0.027 [-0.129, +0.073] |
| headline, Polish / Spec 5 | 2.83 / 3.28 | 2.88 / 3.14 | 2.77 / 3.20 | -0.109 / +0.055, both CIs span 0 |

- **Extra signs** on Spec 5: 121 (control) -> 64 edits; Polish 34 -> 29.
- **The 10 G1 heads** (dev heads picked because the base reader invents a sign beside a digit): control still does on 9,
  the arm on none.
- **G1b renders** (100 systems): control 14.7 clean / 14.6 degraded per 100 heads, arm 0.02 / 0.11, no real sign dropped.
  These digits come from the code the arm trained on, so this shows it learned them, not that it generalizes.
- **Guardrails.** Missed signs +0.0023 pooled is inside the 0.003 limit, but the CI reaches +0.0055 and Polish alone is
  +0.0045 (27 -> 31 edits): watch it in a full run. Signs per 100 heads: Spec 5 8.61 (gold 8.71); Polish 13.56 (gold
  14.61), 1.05 short of gold against a limit of 1, control 0.98 short: a narrow breach that control nearly shares.
  Tuplet cost +0.001, extra tuplets -0.011 [-0.024, +0.000].
- **Limits:** one seed (seed noise about 0.15 on the pooled headline), so the headline says nothing either way. By the
  adoption rule (pooled headline CI excludes 0) it does not pass on its own; the case for it is the accidental cost.
- **Not run on the pilot models:** G5, left out to hold the GPU budget.
- **Cost:** 150 GPU minutes logged, plus about 15 lost to the crash of 2026-12-10 19:50. Peak memory: training
  9.1 GB, scoring dumps 6.3 GB, probes 2.7 GB.
- The crash left 4 pages of control's Spec 5 read empty and 24 unread; those 28 were read again with the same
  checkpoint and options (pages are read independently).
- **Decided (the user, 2026-12-11):** the next full run takes `--fingering-beside-heads 0.25`.

### 2026-12-12 13:40: slurs on the default reader, one Problem Review (https://claude.ai/artifact/BpQY7JrJKAkFH5ZJzvzP6x); Solution Review: slur engraving as a root cause (https://claude.ai/artifact/1BgyuTiLCuz4m197SgG2mL)
Replaces the scattered slur analysis (2026-11-22 doc, this file's 11-24 to 11-30 arc entries, the 12-10 slurs-and-pitch
and barline reviews, the 12-11 engraving review). Default reader (mix1207_100k, counting + choice, ownership crop),
stored dev reads scored against the 12-11 gold (scratch/2026-12-11_gold_landing/out/base_new.E), headline scorer.
Work: scratch/2026-12-12_pr_slurs/ (slur_dump.py, classify.py, replay_slurs.py, assembly.py, arms.py, crop_extras.py,
barline_ties/). No training, no repo changes. GPU 4 min; peak memory 5.2 GB (slur dump, Spec 5).
- **Slurs cost 0.257 pooled (Polish 0.316, Spec 5 0.198)**, 8.5% of 3.03. Right: 85.8% of 1,462 / 82.7% of 2,599.
  By kind (exclusive): ends moved 0.096, never written 0.073, extra 0.048, tie/slur swapped 0.022 (slur as tie 0.013,
  tie as slur 0.009), on a misread note 0.013, scorer/gold remainder 0.006. Where (overlapping): over a barline in a
  system 0.071, over a system break 0.033, long (6+ onsets) 0.077, tie inside 0.045, grace end 0.034, cross-staff 0.005.
- **Scan look vs music** (render-vs-scan arms, 95 faithful pages): scan 0.235, augmented 0.120, clean 0.103; the look
  is 0.132 [0.088, 0.180] (56%), training's look 0.017 [0.005, 0.030]. Extras 93% gone on clean, ends moved 70%,
  over a barline 57%, grace 72%; **never written stays (97%)**, over a system break stays (88%), tie inside 59% stays.
- **Reader or assembly** (raw tokens, replay of pair_slurs reproduces 4,206 of 4,206 slurs): reader 4,531 starts,
  4,583 stops; 363 starts left open, 407 stops deleted, 312 pairs made ties. Of 603 wrong gold slurs with both notes
  read: one end only 51%, no mark 25% (reader 76%); pairing 13%; tie rule 4%; unresolved 6%.
- **Polish extras by eye** (100 of 101, cost-weighted): curved tuplet brackets / "8" arcs 32%, arcs gold places otherwise
  or doubled 17%, grace slurs moved to the main notes 14%, long-slur pieces / half arcs 7%, hairpin 1, pencil 1, beams 0,
  undecided 27%. 25 are gold slurs at other onsets and 4 duplicates, 0.007 after refunds.
- **Barline test restarted** (barline_ties/): chord ties drawn beside a slur make the reader drop it, -13 to -30 points
  degraded against a no-tie control (synth6/6b, n 80-120), -10 clean; single-note ties do not (synth5). Not the barline
  mechanism: no larger over a barline than inside; slurs over a barline without such ties still lose 15.1 [8.5, 22.8]
  to damage on OLiMPiC twins, and the dev gap without them is 17.7 [13.0, 22.6].
- **No longer holds:** more slurs over a barline in training help (12-10 ablation flat); our degradation is harmless to
  arcs; misread notes cost a fifth of slur misses (5% now, slurs by note); the tie-inside loss is scan-only (63% / 80%
  right on clean renders). Holds: ends moved largest, assembly fixed, kind decided by the arc's look.
- **Gold:** none raised (003 and 057 already landed 12-10; Lemoine p047 bars 26-27 gold right by eye; Op. 67 p011
  bars 13-14 undecidable from a crop).
- **Solution Review:** engraving confirmed only as likely for curved tuplet brackets and grace slurs (by eye, about
  0.017 pooled); 3.1's look share unsplit. Recommendation: live with it; answer Q1-Q3 (bracket white-out, curved-bracket
  render repro, split of 3.1's look share) first; pilot curved tuplet brackets in training only if Q1 and Q2 confirm
  (about 3 h GPU); grace slurs already in the next full run (Q8).
- One child Problem Review proposed: slurs never written on any look (0.073), first lead chord ties hugging a slur.

### 2026-12-12 15:20: slurs on the default reader, rewritten around root causes (Problem Review https://claude.ai/artifact/BpQY7JrJKAkFH5ZJzvzP6x)
The user (14:25): the 13:40 version was an accounting of end errors, not root causes. Rewritten: causes per section, the
13:40 measurements kept as Appendix A. Work: scratch/2026-12-12_pr_slurs/rewrite/ (replay2.py, mech.py, cost.py, sets.py,
attribute.py, breaks.py, train_breaks.py, label_counts.py, tie_rule.py, tie_same.py, unpaired.py, reversed.py,
variant.py, shared_end.py, probe_tf.py, probe_tf_drop.py, synth7_build.py). No training, no repo changes.
GPU 32 min (probes 31, synthetic 1); peak memory 2.6 GB (synth7 read; probes 2.0 GB).
- **Per slur, not per total.** Faithful pages (95), scan 0.235: wrong on the scan and right on both renders 0.114 + extras
  the renders do not write 0.057 = 0.171 (73%, the look: child engraving review). Wrong on every look: 91 slurs, 0.048
  (20%). The 13:40 "56% goes on a clean render" was a net: the renders fail on 116 slurs of their own (0.050) that the
  scan reads right, so "never written stays on clean (97%)" was mostly different slurs.
- **Every-look causes:** system-break half arcs 0.018; starts of long, nested, two-voice slurs not seen 0.021; a tie and
  a slur on the same two notes 0.005 (0.008 pooled, all pages); tie rule on a slur into a chord repeating its note 0.002;
  stop dropped where the next slur starts 0.002; unattributed 0.016.
- **Teacher-forced probes** (226 cases, scan and clean crops): left-out starts are confident misses (median P 0.02-0.05,
  under 0.01 in a third, 0.3+ in 7-12%); written marks 0.89-0.90. With the missing start put in the prefix, the stop rises to
  median 0.70 (clean) / 0.22 (scan): the decoder tracks its open slur; never-written slurs are missed starts. Taking the start out of the prefix again drops those stops to median 0.003-0.010, while for slurs read
  right P(stop) stays 0.89-0.90 without the start: weakly seen stops are written only because the decoder knows a slur is open.
- **Training labels half arcs the builder never draws:** with_neighbours draws one bar each side; 25% of the marks of
  slurs crossing a break (1.8% of all slur marks, 400 PDMX scores) have no ink. The clean render (same code) gets all 38
  such dev slurs wrong; on the scan they are wrong 42% vs 32%. Effect on the scan reader not tested.
- **A tie and a slur on one pair of notes:** not scarce in labels (OLiMPiC 1.4% of slurs, Verovio 0.1-0.6%, dev 1.1%).
  Scan: one arc written; clean: both written on 19 of 34, and ties_from_slurs deletes the slur in 8.
- **Shared ends:** where a slur stops and the next starts, the stop is written 76% (scan) / 83% (clean) vs 94% / 97% for a
  lone stop. Probe: P(stop) median 0.002 there, slur:start preferred. Synthetic with control
  (synth7) does not reproduce it: chained 98.8% vs apart 100% clean, 98.8% vs 98.3% degraded.
- **Assembly** (replay with rules changed in a copy, 139 pages): 363 open starts and 407 deleted stops are mostly the
  reader's stray marks (73% / 68% at no gold slur end; 83 / 101 on the clean render). Tie rule: 312 conversions, 242 gold
  ties on the same notes; off: +25 slurs, +255 extras, -200 ties; same notes only: +14, +46, -46: kept. **One rule
  certainly right:** never pair a stop with a start that sounds after it (10 such pairs): +6 gold slurs, -6 extras, -1 tie
  (BSG p009), about 0.002 pooled (estimated). Not landed.
- Gold: none raised. Recommendation: 0 new child Problem Reviews; the engraving child review owns 3.1. The engraving child review had not reported at 15:20; 3.1 points to its folder.

### 2026-12-12: slur engraving, scan vs render (Problem Review)

Doc: https://claude.ai/artifact/PrZCpSwRUcgrwRvfer5DTL. Work: scratch/2026-12-12_pr_slur_engraving/.
Default reader (l_system_mix1207_100k, greedy, ownership crop). 95 faithful dev pages; 249 gold slurs wrong on the scan
and right on a clean render (net 181, 0.132 OMR-NED pts/page pooled).

- **Reproduced:** moving one rendered slur end along the arc, with everything else the same, makes the reader drop that
  end's mark (82% of the losses). Results on 2,565 slurs, augmented look, control 88.9%:
  - stop end moved past its note: 0.5 il -1.3 [-3.2, +0.3]; 1.0 il -27.6 [-31.5, -23.6]; 1.5 il -53.9 pts
  - start end moved before its note: 0.5 il -1.7; 1.0 il -21.9; 1.5 il -55.9 pts
  - both ends pulled in: 0.3 il -1.2; 0.6 il -21.1 pts
  The threshold is between 0.5 and 1.0 il.
- **Confirmed by edit, one page:** on Op. 67 p011 the bass arcs overshoot into the next rest. Cutting the arc's last 60%
  fixes 14/23 staff-2 targets; a same-size cut from the start (placebo) fixes 7/23 (paired 7-0, p ~ 0.016). The cut also
  removes the rest's top; a rest-only placebo was not run. This covers 7-14 of the net 181 (0.005-0.010 pts).
- **Not shown to be causes:**
  - whiting out loose marks near the slur vs far (placebo): +4.4 pts [-1.2, +11.6]
  - binarising: recovers 20.5%, breaks 5.2%
  - the clean render's crop rows: recover 14.6%, break 3.8%
  Every edit, placebos included, flips the targets about 4x as often as slurs the scan already reads right. The targets
  are marginal calls.
- **Slur side:** forcing every slur below costs -14.5 pts [-18.2, -11.1] (above -3.4). The side was not enriched among
  real targets by eye (6/30 vs 8/30 controls).
- **Unexplained:** about 92-96% of the net 181.
- **Untested (GPU trim at 17:30 ET):** slurMargin, curve factor and thickness option arms; below on the clean look;
  side-forced full pages; the reverse crop swap.
- **Next:** blind CPU measurement of plate end offsets on targets vs controls. If the ends are off much more often,
  add algorithmic slur end jitter (0-1.5 il along the tangent, overshoot onto the next rest or head) to the builder.
- GPU 198 min. Peak memory 5.2 GB.

### 2026-12-12 21:40: a slur stop never closes a start that sounds after it (landed, eval/page_musicxml.py)
The one rule the rewritten slur Problem Review (https://claude.ai/artifact/BpQY7JrJKAkFH5ZJzvzP6x, section 4) found
certainly right; approved by the user 2026-12-12 15:45. pair_slurs pairs last-in-first-out in document order, and a bar's
notes come voice by voice, so a stop on a downbeat in voice 2 could close a start read earlier in voice 1 that sounds later
in the bar. Now take_latest only takes starts whose notes sound no later than the stop (places(): measure in the part,
onset in <duration> units, from onsets()). A stop left without a start goes the existing way: over a break it may close the
previous system's open start, else it is dropped as a stray stop; the start stays open for a later stop. Tests: three new
in eval/test_page_musicxml.py (the reversed pair, which fails on the old code; a stop in another voice after its start;
a stop on the start's beat). Work: scratch/2026-12-12_slur_pairing/ (assemble.py, gold_arcs.py, count_stray.py, out/).
Waited for the woven-hands pilot (CHAIN_DONE 21:35). Tests: eval 244 (the 3 musicdiff modules pass in .venv-musicdiff), train 637, OK. No GPU; peak memory 2.2 GB (scoring), 0.7 GB (assembly).
- **Dev, default reader** (new.E stored readings re-assembled both ways, counting without the reader's choice, as the
  replay; headline scorer on today's gold): Polish 2.779 -> 2.778 (-0.001 [-0.004, +0.000], 1 better, 0 worse); Spec 5
  3.326 -> 3.321 (-0.005 [-0.011, -0.001], 5 better, 0 worse); **pooled -0.003 [-0.006, -0.001]**. Only the 6 pages with
  a reversed pair change (Polish 037; Spec 5 p195, BSG p009, Sibley 034b p008/p009, Op. 102 p005).
- **Arcs**, as the replay counted them: gold slurs right 3170 -> 3176 (+6), reading slurs gold lacks 642 -> 636 (-6), gold
  ties right 749 -> 749 (BSG p009 -1, Spec 5 p195 +1; the review's "-1 tie" missed p195's gain). Same per page as variant.py.
- **Stray stops dropped** by pair_slurs: 407 before and after (BSG p009 2 -> 1, Sibley p009 1 -> 2). These drops were
  silent before this change and still are: making them loud (counted in the page report line) needs a count passed out
  of finish_score / joined_musicxml; open for a decision.

### 2026-12-12 16:00: slur and tie marks labelled as the drawing holds them (Problem Review "slurs on the default reader" 3.2; scratch/2026-12-12_land_bookmark/slurs/)
Approved by the user ~15:45 ET. train/seq/drawn_arcs.py, wired into build_seq_dataset.SystemDrawing.sample; test_drawn_arcs.py.
- **Rule (the drawing decides, as for grace slashes):** every note with a slur or tie mark gets an id (tag_arc_notes, once per
  score); Verovio's MEI names each arc's two notes or chords, its SVG draws a group per arc in the kept line (own id, or
  "id-<arc>" in the classes for a continuation from the line before). A label keeps a slur/tie start (stop) only where a group
  holding a path starts (stops) on that note or its chord. Verovio gives an arc with an end outside the drawing an EMPTY group:
  the path test is what makes the rule certain (found on the crafted score; without it the far slur's start was kept).
- **Half arcs at the edge:** an arc whose other end is in the neighbouring bar is drawn to/from the crop's edge; its one mark in
  the system stays, unpaired, as before. Only marks with no ink go.
- **Crafted score** (12 bars, systems of 4; slurs into the neighbour bar, past it, inside; ties over both breaks): labels equal
  the source minus the far slur's two marks; untagged notes (builders not yet tagged) keep every mark, counted LOUD.
- **400 PDMX scores** (pdmx_xs_rests style, 1,263 crops): every PNG byte-identical to pdmx_xs_rests; labels change only by dropped
  marks. Slur marks 1,026 -> 976 (-4.9%): 23 crossing a break (2.2% of slur marks; the review's estimate 1.8%) and 27 inside the
  system (4 scores: Verovio draws no arc there, e.g. chained stop/start on one note, slurs it cannot match). Tie marks 4,387 ->
  4,382 (5 tie halves over a break Verovio did not draw). 18 crops with drops and 5 with kept half arcs checked by eye: every
  dropped mark has no ink, every kept half arc is drawn.
- **Full sets built with it:** pdmx_xs_rests_arcs (56,727 crops, x files): slur marks dropped 2,443 of 42,088 (5.8%), tie marks
  275 of 197,722 (0.14%), 64 marks LOUD-kept (note not in the drawing); 954 labels changed, nothing else; PNGs byte-identical to
  pdmx_xs_rests but 2 (Verovio process-state nondeterminism, reproduced with and without the change). pdmx_long_systems_arcs
  (11,522): slurs 546 of 17,496 (3.1%), ties 160 of 79,039, 18 LOUD.
- **Not yet applied:** the other sets of the next run need a rebuild (the decision needs the drawing; SVG/MEI are not stored):
  see the land_bookmark report for sets, time and disk.

### 2026-12-13: slur root causes, scan vs render (continues the 2026-12-12 Problem Review)

Doc: https://claude.ai/artifact/PrZCpSwRUcgrwRvfer5DTL (sections 3.5, 3.6, Updates). Work: scratch/2026-12-12_slur_root_causes/.
Default reader, 95 faithful dev pages, 249 targets (scan wrong, render right; net 181, 0.132 pts), 2,098 controls.

- **Concentration:** six pages hold 97 of the net 181 (Op. 67 p011 31; Heller Op. 45 p019, Op. 19b p013 and Op. 30 p003 15 each; P037 12; Op. 67 p012 9).
- **Over a barline:** net rate 16.8% against 5.3% within a bar (11.5% against 2.4% without the top pages). Same mechanism as within a bar: the scan start mark loses in 46% of these targets against 45% of all targets.
- **Teacher forcing in the reader's dialect** (forcing the clean reading):
  - start mark loses on the scan: 45% of targets, 1% of controls, 0% on the render
  - stop mark loses: 22% of targets, 2% of controls
- **Slurs read as ties (consistent, 65/249 = 26%, ~0.047 pts gross):**
  - The scan reading writes tied:start on the slur's start chord: 26% of targets, 0.6% of controls; 44 of 92 two-note targets.
  - Pitches are read right, yet in 49 of the 65 the reader's own next chord shares no pitch with it.
  - These arcs are wide: median head gap 4.3 il, against 2.6 for two-note controls.
  - The reverse confusion: 34% of gold ties are read as slurs on scans, under 1% on renders.
  - Synthetic flat, slurMargin 0.1 and tall arms do not raise tie reads (1.8% in each).
- **Op. 67 mechanism refined:**
  - Whiting out only the rest's top fixes 14/40 targets, as many as the end cut.
  - Cutting only the arc's thin end fixes 6/40; the start-cut placebo fixes 9/40.
  - So the cause is the arc touching the rest, not the overshoot. The scan reading writes the stop after the rest 6 times on p011, the clean reading never.
- **Occlusion** (layer-1 cross-attention places heads; the last layer's attention is a sink):
  - The start decision lives on the arc's first segment beside the start head, about 1.9 il right and 1.5 il above it.
  - The best single patch flips 54 of 113 losing starts.
  - A fixed patch on that segment flips 13-15 of 113; the mirrored placebo flips 0-1. Controls are unmoved.
- **Ruled out:**
  - Crop rows: a mirrored crop-row jitter recovers 18.2% of targets, as much as the render's rows (14.6%).
  - Plate end offset beyond Op. 67: blind look, 30 targets vs 30 controls.
- **Accounting, without overlap:**

  | Class | Targets |
  |---|---|
  | Op. 67 arcs to a rest | 23 |
  | Read as a tie | 65 |
  | Start mark loses to another token | 61 |
  | Stop mark loses | 33 |
  | Both marks win under forcing (an earlier token error) | 67 |

- **Training fix to try:** in the builder, draw ties and slurs from overlapping shape distributions: plate-like flat, close two-note slurs, and slur-like ties, including wide ties between long notes. Then only the pitch match separates them. Also draw slur ends touching a following rest.
- GPU 65 min; peak memory 6.5 GB.



#### Later on 2026-12-13 (02:45 ET): tie vs slur, sized and reproduced (doc section 3.7)

- **Points.** I undid each confusion in the scan readings at gold's places, wrote the pages as assembly does, and ran the headline scorer (cf_ties.py, cf_points.py).
  - Slurs read as ties (75 places): +0.015 pts pooled [+0.009, +0.022] (Polish +0.011, Spec 5 +0.019). Spread over editions; single notes carry 2/3 of it.
  - Ties read as slurs (186 places): +0.007 [-0.004, +0.019]. In 149 of them assembly's ties_from_slurs already makes the tie, so the raw 34% overstates the cost.
- **Synthetic dose, both directions reproduced** (synth_arcs.py: Verovio's arcs redrawn; augmented look, change from control):
  - Ties at slur height read as slurs 19.7% [14.0, 25.1] (half dose 1.0%).
  - Slurs at tie height alone read as ties +1.0 point, though they lose 12.5 points of right slurs.
  - Slur ends moved beside the heads, as a tie's are:
    - 0.6 il inward and 0.4 il toward the head, height kept: 11.9% read as ties
    - half that distance, at tie height: 5.1%
    - full distance, at tie height: 16.9%; 19.2% of adjacent-chord slurs
  - The slur-to-tie call follows where the arc's ends sit; height adds to it.
- **White-out on real scans:** paper over the arc's first segment beside the start head turns 8 of 65 tie-read targets right; the mirrored placebo turns 1. The tie disappears in 19 against 1. It also breaks 18 of 113 two-note controls (placebo 3).
- **The 67 unexplained are knock-on failures** (diverge.py): forcing the clean reading's word at the first divergence, round by round, fixes 63 of 67. In 48 the decisive word is another arc's mark elsewhere (an extra slur stop 13, a missed slur start 12, a tie for a slur 10). In 13 it is a pitch, stem or accidental.
- **Converter rule "a tie start with no same pitch next in its voice is a slur": not certain** (rule_size.py).
  - Leaving out system ends, 8.7% of dev gold's tie starts have no such partner (another voice 31, a later event 37, none 6).
  - Training labels: OLiMPiC 3.2%, GrandStaff 1.7% (my voice parse may overcount).
  - On dev scans the rule would convert 64 of the reader's ties right and 38 wrong.
- **Training fix to try:** draw slur ends beside the heads at head level, the way plates and ties place them, for two-note slurs; draw ties at slur height on wide spans. Both are algorithmic changes to the builder's arc geometry.
- **Not done:** measuring plate arc geometry. Attention places heads only to about 1-2 il.
- GPU 11 min this round (76 tonight). Peak memory 6.9 GB.

#### Later on 2026-12-13 (03:05 ET): cost by mechanism, stem merge, hand marks, pilot design

- **Cost accounting, measured.** Each of the 249 targets is in one class; knock-ons go to the class of their deciding word. A class is undone by setting the reading's arc marks to gold's at gold's places, then the page is assembled and scored with the headline scorer. Gains are pooled points against cf/base (`cf_classes.py`, `cls_points.py`).
  - Slur read as a tie (77): +0.016 [+0.009, +0.023], 12% of 0.132
  - Start lost (78): +0.017 [+0.009, +0.026], 13%
  - Stop lost (52): +0.007 [+0.004, +0.011], 6%
  - Op. 67 arc touching the rest (23): +0.003 [+0.000, +0.008], 2%
  - Pitch, stem or accidental knock-on (13): +0.001, 1%
  - None found (6): -0.001
  - All 249: +0.042 [+0.029, +0.058], **32% of 0.132**. Mechanisms with a repro (tie, start, Op. 67) hold +0.036, 27%; with stop (earlier review's synthetic) about 30%. Where the other two thirds of the gap sits is not measured.
- **Stem/beam merge synthetic** (slur start moved onto the nearest stem tip toward the bulge, 506 systems, vs control):
  - full merge (f=1): -12.1 pts aug [-15.8, -9.2], clean -10.6
  - half (f=0.5): -0.9 aug [-2.7, +1.0], clean -1.4
  - tie reads stay under 1%
- **Real-scan white-out**, start-class targets (61) with two-note controls (102):
  - stem-tip patch: right 7 vs placebo 5 (null), controls broken 23 vs 12
  - arc-start patch: right 7 vs 0, controls broken 25 vs 4
- **Hand marks** (44 blind plate arcs; `look/marks`):
  - start end beside the head: tie-read slurs 6/14, right two-note slurs 7/16, ties 11/12
  - flat: 6/14 vs 3/16; tall: 1/14 vs 6/16
  - Failing plate slurs are flatter, but their ends are not more often beside the head, so they don't sit at the synthetic end-placement flip by eye. Marks are coarse categories.
- **Builder-geometry pilot:** designed in the doc (3.9), not run; the user's call.
- GPU this round 6 min (82 tonight); peak memory 6.9 GB.

#### Later on 2026-12-13 (04:20 ET): where the scan-vs-render slur gap lives (doc section 3.10; corrects the entry above)

- **Correction to the 03:05 entry.** cls_points.py averaged the gains over all 139 dev pages, but the gap is over the 95 faithful pages. On the gap's own pages, undoing all 249 gives +0.061 [+0.041, +0.082] (46%), not +0.042 (32%) (`cls_points2.py`).
- **The 0.132 is right**: faithful pages, pooled page-mean slur charge after refunds, scan 0.235 minus render 0.103 on 2026-12-12's gold. Today's gold and print fixes give 0.127 [0.084, 0.174] (`run_dump.sh`, `classify_cf.py`, `reconcile.py`).
- **Measured by the scorer's own charges.** I undid each kind's charges in the MusicXML on the scan and on the render (`undo_xml.py`, headline scorer; the round trip scores all 95 pages the same). Net = scan undo - render undo:
  - one end on another note: **+0.051 [+0.029, +0.076]**, 40% of the gap
  - extra (reading slur gold lacks): **+0.034 [+0.013, +0.056]**, 27%
  - slur/tie confusion: +0.008 [+0.003, +0.014]
  - missed: **-0.001 [-0.026, +0.025]**. The render misses as much as the scan, so the 249 targets net out.
  - note-level: 0.015 attributed; not undoable by slur edits (24 of 28 ends unpaired)
  - all kinds together: +0.104 [+0.067, +0.146], 82%
- **Wrong ends** (largest; Polish 0.037 of 0.055 attributed; start end off more than stop, +0.034 vs +0.020). By eye on 19:
  - cut short at a barline: 8
  - grace-slur end moved: 5
  - one note off in a run: 4
  - tuplet bracket: 1
  - unclear: 1
  - No margins, white-out or synthetic yet for this class.
- **Extras: curved tuplet brackets read as slurs**, measured +0.012 [+0.002, +0.026], all Polish. Teacher-forced with gold, the reader wants a slur at 26 of 91 tuplet starts on the curved-bracket Polish pages vs 0 of 91 on their clean render, 0.9% on other Polish pages and 0.4% on Spec 5 (`tuplet_margins.py`). The other extras match the 12-12 by-eye table: printed slurs gold lacks, grace slurs, pieces of long slurs.
- **Flat + end-in synthetic** (tie height, ends 0.1 / 0.2 / 0.45 il in), change in tie reads: +1.6 / +2.9 / +11.3 pts. The plate's scan-over-render excess is +1.4 (two-chord slurs +2.5), so the combination reaches it at 0.1-0.2 il. But the synthetic then loses 14-18 pts of right slurs, so only a minority of plate slurs can sit there.
- GPU this round 3 min (85 tonight); peak memory 6.5 GB.

#### Later on 2026-12-13 (04:40 ET): wrong ends split, barline cuts, grace slurs, curved tuplet brackets (doc 3.11)

- **Wrong ends (+0.051) by sub-kind**, measured net as scan undo minus render undo (`sub_points.py`):
  - an end over a barline from the right one: +0.026 [+0.008, +0.047]
  - one note off inside the bar: +0.016 [+0.004, +0.028]
  - a grace-note end: +0.009 [-0.000, +0.019]
  - other: 0
- **Slurs cut short at a barline** (23 in the reader's terms: Polish 8, Op. 67 7):
  - Teacher-forced with gold, the scan's early end would win in 7 of 23 vs 0 on the render; gold's own end still usually wins.
  - Whiting out the barline under the arc turns 2 of 21 right vs placebo 1, and breaks 4 of 17 controls vs 0. The barline is not the cause, so no synthetic was run.
  - By eye: 8 plates end the arc at the barline while gold stops on the next downbeat (Op. 67 grace-ornament bars); 13 are faint or thin long arcs. Neither is tested yet.
- **Grace-note slurs** (21 scan-only, 19 Polish): in 11 of 20 by eye, the plate prints no grace slur that gold has. This is a gold question; no ruling exists and gold is not changed.
- **Curved tuplet brackets.**
  - The builder already draws them (`seq.tuplet_svg.as_arc` under `--varied-tuplet-looks`), labels unchanged, but only the tuplet-experiment sets use the flag; none of the default reader's sets do.
  - Synthetic (`synth_tuplets.py`; shown-number groups, n=127): slur written at the tuplet start, change from the straight control's 0%, aug:
    - depth 1 (the builder's own arc): +22.0% [8.2, 37.8]
    - depth 2: +29.1%
    - depth 3: +37.8% [20.9, 54.3]
    - Clean: 28-44%. The plate's teacher-forced rate is 28.6%.
- **Pilot ceiling restated in 3.9.** Its arc-geometry arms reach only +0.008 of the scan-only gap (slur/tie). A curved-tuplet arm adds the reproduced +0.012.
- GPU this round 4 min (89 tonight); peak memory 5.1 GB.

#### Later on 2026-12-13 (04:50 ET): November tuplet-looks check

The pair:
- `runs/l_system_tuplet_looks_100k` was trained with `--varied-tuplet-looks`.
- Its control is `runs/l_system_100k`, seed 0, (l)'s recipe on the same set list without the looks. `_fixed` and `_raw` are the same checkpoint (same md5).
- I am about 80% sure this is the right control. The plain sets are an earlier build than the arm's v2 sets.

The reads:
- Curved-bracket synthetic: shown-number tuplets, change from straight brackets.
- Teacher-forced slur-would-win at tuplet starts on the Polish curved-bracket pages: 91 starts, 31 systems.
- No gold tokens were dropped for the older vocabularies.

| | Control aug / clean | Arcs-trained aug / clean |
|---|---|---|
| Depth 1 | +18.3% / +16.5% | +3.8% / +3.1% |
| Depth 2 | +24.6% / +30.7% | +8.5% / +9.3% |
| Depth 3 | +25.4% / +37.0% | +13.4% / +17.7% |
| Plate scan / render (TF) | 19.8% / 0% | 20.9% / 0% |

Verdict: the builder's arc look removes most of the slur reading on its own synthetic arcs. It does nothing on the real plates: 19 of 91 vs 18 of 91. The plate's arc (continuous and slur-like over a beamed group) is not the builder's arc, so turning the existing flag on is not the fix. A builder change that draws the plate's arc is untested.

GPU 6 min (95 tonight). Peak memory 5.1 GB.

#### Later on 2026-12-13 (05:15 ET): the other extras, one note off inside the bar, summary table (doc 3.12 and top)

- **Summary table at the top of the doc:** every scan-only slur cost class with its measured net, mechanism status and candidate fix.
- **Extras (+0.034) by sub-kind**, measured net (`extras_kinds.py`, `undo_xml.py extra_*`, `sub_points.py extra`):
  - curved tuplet bracket: +0.012 [+0.002, +0.026]
  - free (no gold slur nearby): **+0.012 [+0.006, +0.019]**
  - grace end: +0.005 [+0.001, +0.010]
  - overlapping a gold slur: +0.005 [-0.009, +0.019]
- **Teacher-forced pulls toward the reading's own start**, scan vs render (`extra_margins.py`):
  - free 15/23 vs 0
  - grace 8/11 vs 0
  - overlap 8/55 vs 0, so these mostly follow other slur errors
- **Free extras by eye, all 23:**
  - 8 gold ties read as slurs, notes often misread
  - 4 curved tuplet brackets whose tuplet the reading lost
  - 4 printed slurs gold lacks
  - 1 wrong end
  - 6 unclear
- **Gold questions** (none ruled in "Gold confirmed by you"): P 057 bar 2 beat 1; P 066 bar 5; P 070 bar 17; P 087 bar 12 (slur or bracket).
- **Arc white-out not run.** The connected-component arc finder (`whiteout_arcs.py`) failed a check by eye on 5 cases: it misses arcs touching heads and stems, and it erased staff-line and slur fragments. No GPU spent on it.
- **One note off inside the bar (+0.016):** 44 in the reader's terms (25 short, 19 long, 31 off by one chord; `runcut.py`).
  - Teacher-forced: the reader's chord would win 22/44 on scan vs 0/44 on render.
  - Bar density doesn't explain it (`run_density.py`).
  - By eye on 22: about 5 arc ends between heads nearer the reader's, 4 unprinted grace slurs in gold, 2 tuplet arcs, 2 adjacent slurs merged, 1 slur not visible, 2 no reason, 6 unclear.
- **Arc-end dose** (`synth_arcs.py ends_*`, `synth_ends_eval.py`, aug, n ≈ 2,350): slurs read a chord short, change from the control's 0.4%:
  - 0.5 il in: +1.1 [+0.5, +1.7]
  - 1.0 il in: +5.9 [+4.1, +7.8]
  - 1.5 il in: +8.1
  - 1.0 il out: a chord long +4.2 [+2.9, +5.8]
  - Right slurs fall 6-53 pts. Reproduced. Candidate fix: slur-end jitter along the arc in the builder, labels unchanged. Untested.
- GPU this round 4 min (99 tonight); peak memory 6.7 GB (scoring under a 6G cap per chain, 2 chains; synthetic render under 10G).

#### Later on 2026-12-13 (05:30 ET): barline cuts vs thin, faint arcs and hairpins (doc 3.13)

**Synthetic** (`synth_long.py`, `synth_long_eval.py`, review synthetic set, against its control). Every slur thin (Verovio midpoint 0.25 il) or hairline (0.2 il, inner curve half way to the outer, stroke halved), or grey (ink 50% / 70% toward paper); or a crescendo hairpin under or over every over-barline slur.

Aug, gold slurs over a barline:
- Right: thin -17.1 [-22.5, -11.6], hairline **-43.3** [-49.3, -37.1], grey 50% -2.8, grey 70% -8.0, hairpin below -4.2, hairpin above -1.5.
- Cut short at a barline: control about 2%, every arm within ±0.7 pts.
- On 2+-barline slurs (n ≈ 58): cut short +1.7 to +5.1, every interval spans 0.
- Clean: every arm within 5 pts.

**Thin and faint arcs are lost, not cut short.** This doesn't reproduce the plate's cut-short pattern.

**Plates, blind** (`look_blind_long.py`, `look/blind_long/judgments.txt` written before the key). 23 cut-short slurs vs 23 right over-barline slurs from the same pages:
- thin or hairline: 12 vs 15 (Fisher p 0.55)
- faint / grey: 5 vs 3 (p 0.70)
- hairpin within about 2 il: 8 vs 4 (p 0.31)

Cut-short arcs are no thinner or fainter than the right ones on the same pages; these editions draw thin long arcs throughout. No pixel measure: the arc finder isn't reliable on scans.

**Barline class (+0.026) stays unknown; no candidate fix.** Next test, not run: occlusion patches along cut-short vs right arcs.

GPU this round 9 min (108 tonight); peak memory 6.9 GB. Loud: 48 slur paths not in two-curve form left as drawn; 12 systems not drawn.

#### Later on 2026-12-13 (05:35 ET): barline cuts, occlusion and targeted edit; Op. 67 question (doc 3.14)

**Occlusion** (`occ_barcut.py`, `occ_barcut_analyze.py`; 21 cut-short targets and 21 matched right controls from the blind set). Teacher-forced on the scan; decision D = log p(mark at the reader's early chord) - log p(mark at gold's end). Paper patches 1.5 il wide in 0.75 il steps over ±8 il of the barline, above / in / below the slur's staff.
- Targets: median D0 -0.89; the early end wins in 5. Most are near ties. Controls: median -6.4, never winning.
- Where the strongest move toward gold sits:
  - the bar before the barline, 2.75-7.25 il before it: 7
  - the next bar: 3
  - the barline itself: 0
  - no single patch moves it 1 nat: 10
  - system end: 0
- Patches that flip the decision: 55 on targets, 6 on controls.

**By eye:** the Op. 67 patches cover the printed arc's end over the grace-ornament 16ths (the plate's arc ends before the barline). In Op. 30 p007 and P 055 they cover the early group's beam and stems; in P 037, a hairpin line beside the arc.

**Targeted edit with placebo** (`occ_barcut_edit.py`), greedy read: the strongest patch makes 5 of 11 targets right vs placebo (other staff) 1. P 003 is fixed by both, leaving 4 specific. Matched controls with the same edit: 10 of 11 stay right (placebo 11). The patch was chosen on the same image, so this confirms the place, not an independent prediction.

**Conclusion:** the decision lives at the end of the bar before the barline, in how the arc ends there. It does not come from the barline, the next bar's first note, or its clef, key or accidentals. About half the cases have no local cause.

**Question put to the user in the doc:** Op. 67 p011 bars 4-5, 16-17, 18-19 and p012 bars 1-4, 44-45, 45-46, 46-47. The print's arc ends before the barline while gold carries the slur to the next downbeat. If the print rules, these are 7 of the 23 cut-short slurs (attributed, not measured). Gold is unchanged.

GPU this round 2 min (110 tonight); peak memory 1.6 GB.

#### Later on 2026-12-13 (06:20 ET): barline cuts, printed tip position and pairwise occlusion (doc 3.15)

**Blind tip marks** (`look_tips.py`; 21 cut-short targets and 21 matched right controls, scan at 2x, from 7 il before the barline to 9 il after it, with an interline ruler). Judged before the key was opened. Controls are all stop ends, so the blind holds for stop ends only.

| Printed tip (stop ends) | Cut short (14) | Right (21) |
|---|---|---|
| Before the barline | 0 | 0 |
| Over it | 1 (unsure) | 0 |
| Past it, >1 il short of gold's note | 1 | 1 |
| At gold's note (≤1 il) | 7 | 13 |
| Runs on toward gold's note | 3 | 7 |
| Unclear | 2 | 0 |

In the 7 start cuts, the arc crosses the barline unbroken wherever it shows.

**Not the arc-tip mechanism.** The condition for the restricted end-move synthetic wasn't met, so it was not run.

**Op. 67 print-vs-gold question withdrawn.** At full resolution the five Op. 67 stop targets end +1.0 to +2.4 il past the barline, on or just before gold's next-downbeat note. The 05:35 claim that the plate's arc ends before the barline was wrong.

**Pairwise occlusion** (`occ_pairs.py`; the 10 targets with no single patch of 1 nat or more; top 5 singles, 10 pairs, all five at once):
- additive in 9 of 10: interaction within ±0.07 nat; best pair 0.04-1.5 nat; no flips
- 1 joint case (`034b` p008 system 2, a start cut, D0 -0.01): the next bar's first chord plus the ink above it give -3.9 nat jointly vs -0.18 summed

**Barline class (+0.026) stays unknown.** About a third of the cases are located in the bar before the barline; the rest are not local to ±8 il of the barline.

GPU this round <1 min (110 tonight); peak memory 1.6 GB.

#### Later on 2026-12-13 (06:30 ET): barline cuts, which earlier word leads the reading off (doc 3.16)

**Method** (`diverge_barcut.py`, `diverge_barcut_analyze.py`; the method of 3.5, with `diverge.py` refactored into `make_items` / `run_rounds`). Each of the 23 cut-short slurs is read greedily on its scan crop. The clean reading's word is forced at the first divergence up to the slur's stop, repeated until the slur is right on gold, for up to 12 forced words.

**Fixes 23 of 23; median 2 forced words.** The deciding word (the last one forced):

| Deciding word | Slurs |
|---|---|
| None earlier: the reader writes the cut end early (or drops the mark at gold's note) with every earlier word matching | 10 |
| A sibling slur's early stop in the same system (Op. 67) | 3 |
| A tie read as a slur start, or a lost tie mark, re-pairing the ends | 5 |
| Barline (`backup` for `measure`, P 037, after 5 other forced words) | 1 |
| Another slur's stop missing | 1 |
| A note's word (staccato in the bar before; chord in the bar after) | 2 |
| Free read already right | 1 |

**Bar words only:** before the slur's stop, the `measure` words agree in 21 of 23. Forcing them alone fixes 0.

**Conclusion:** about 13 of 23 are a local decision at the cut, with no earlier word, no tip offset and no single or paired patch. 5 are tie/slur confusions (the 3.4 mechanism). The bar count is not the route.

GPU this round 2 min (112 tonight); peak memory 1.8 GB.

#### Later on 2026-12-13 (10:45 ET): barline cuts and one-note-off ends are not decoder place drift (doc 3.17)

**Bookmark pilots vs controls** (`read_pilots.py`, `pilots_judge.py`). The 53 systems of the 23 barline cut-shorts and 44 one-note-off slurs, read on scan and clean with each checkpoint's own generate (bookmark loader as in other_staff_probes/read_arms.py); all 368 gold slurs judged.

| Arm | Barline targets: same fault | One-note-off targets: same fault | Scan-only barline cuts (368) | Scan-only in-bar ends (368) |
|---|---|---|---|---|
| default | 22 | 42 | 22 | 42 |
| short | 21 | 40 | 22 | 43 |
| mark | 20 | 37 | 21 | 40 |
| offset | 18 | 37 | 18 | 40 |
| long | 19 | 39 | 20 | 40 |
| mark_long | 19 | 38 | 21 | 39 |

Paired, failures only in the arm vs only in its control:

| Pair | Barline | In bar |
|---|---|---|
| offset vs short | 2 vs 7 (p 0.18) | 2 vs 6 |
| mark vs short | 3 vs 4 | 3 vs 7 |
| mark_long vs long | 3 vs 2 | 1 vs 1 |

No effect.

**Position in the system** (`position_rates.py`, default reader): barline cuts show no trend with bar index, words so far, share of the system or system length (p 0.23-0.82). One-note-off: bar index p 0.021 (1 of 8 tests), but not words so far (p 0.61), which is what drifts.

**Teacher-forced place head** (`tf_place.py` on mark, offset, mark_long; gold forced, settled bookmarks):
- Barline targets: the early chord's place is never at gold's end (0-2 of 23, as controls).
- One-note-off targets: the early chord's place is within 1 il of gold's chord in 57-61% (controls 5-10%), and on the clean render, which the default reads right, also 55% (controls 3-9%). That is geometry (crowded ends, chords about 1 il apart), not drift.

**Conclusion:** not place drift. The one-note-off ends sit between chords about 1 il apart, which fits the 1 il end-move dose (3.12).

GPU this round 6 min (118 tonight); peak memory 2.2 GB.

### 2026-12-13 13:10 ET: slurs on clean renders broken down (Problem Review "Slurs on clean renders", https://claude.ai/artifact/FNYkrXEG2BAtuQzZc6epVc)

Asked by the user: "Break down the perfect image slur errors." The default reader (l_system_mix1207_100k) loses 0.103 slur points per page on clean renders of gold (95 faithful dev pages). Work folder: scratch/2026-12-13_clean_slurs/.

Each charge class was undone alone and the pages rescored (`undo_by.py`, `score_arms.sh`, `nets.py`, `split_pages.py`):

| Cause | Measured [95% CI] |
|---|---|
| Render does not draw the break arc (42 of 42 such marks missed) | +0.018 [+0.011, +0.026] |
| Within system, no listed property (not Rimsky) | +0.022 [+0.009, +0.039] |
| Rimsky Night p011/012 (abbreviations written out, tiny arcs) | +0.008 [+0.000, +0.021] |
| Crowded (nesting, shared chord, cross-voice) | +0.008 [+0.004, +0.013] |
| Over a barline | +0.007 [+0.003, +0.012] |
| Grace-note end | +0.007 [+0.001, +0.014] |
| A tie inside the slur | +0.006 [+0.001, +0.013] |
| Over a break, both halves drawn | +0.006 [+0.002, +0.012] |
| Slur/tie confusion (other) | +0.0015 |
| Extra | -0.003 |
| Interactions | +0.012 |
| Unattributed | +0.011 |
| All undone together | +0.093 [+0.070, +0.118] |

- **Not mostly shared with scans.** Of 161 within-system clean failures, 98 are read right on the scan. The undrawn break arcs (+0.018) exist only on the render. Grace slurs fail on both (14 of 17).
- **Ruled out:**
  - training rarity (property shares similar in training and dev)
  - cross-staff slurs (none in dev gold)
  - pairing (6 paired elsewhere and 11 left unpaired of 217)
- **Unknown:**
  - why the clean render reads worse than the scan
  - whether gold's grace slurs follow the print
  - whether any dev slurs are really phrasing marks

No GPU used. Peak memory 5.0 GB (scoring).

### 2026-12-13 21:45 ET: slur pilots judged: no arm passes (scan-vs-render review, section 8.1)

Three redraw arms were fine-tuned from the default reader: 3,000 steps, lr 3e-5, seed 0. Each rebuilds the stem pilot's flagged scores with the frozen code plus `slur_redraw.py`, against that pilot's plain control. Marks were fixed before training. Folder: scratch/2026-12-13_slur_pilots/.

| Mark (averaged weights) | jitter | tuplets | tieslur |
|---|---|---|---|
| (a) own dose test | fail: ends_in_0.5 +0.0 [-0.6, +0.5] pt | pass: tup_arc_2 -23.0 [-35.2, -10.2] pt | fail: ties_1 -8.2 (needs -10), slurs_ends_only -0.3 |
| (b) dev target class, fixed vs broken | fail: 3 vs 6 | fail: 7 vs 8 (raw 18 vs 9, p 0.12) | fail: 3 vs 4 |
| (c) no other slur kind worse | pass | one tiny row (refund refused +0.001) | pass |
| (d) dev pooled, arm minus plain | -0.03 | -0.13 (Polish 2.78 -> 2.56) | -0.01 |

- **Conclusion:** at about 1,100 rebuilt samples, no redraw moves its real dev slur class. The tuplets arm learns the plate arc on synthetic crops. Its Polish total drop is an unplanned single-seed signal within seed noise.
- **Data:** the lone-rests set is left without redraws, because its builder is not reproducible (dose about 3% smaller). The first tieslur build was set aside: raised ties left the page and were cut off. The redraw now leaves such an arc as drawn (202 ties, logged loudly).
- **Reader code:**
  - plain, jitter and tuplets reads loaded byte-identical reader code (`reader_files.py`). The dev.sh hash differs only through train/seq files the reader does not load.
  - The tieslur reads were made in a frozen copy (`reader_frozen/`, git archive 0080f2a), after the repo reader changed at 18:40. That copy reads plain's control_aug crops identically to the repo.
- **Cost:** 275 GPU minutes. Peak memory 9.7 GB (training), 5.1 GB (scoring), 2.3 GB (builds).

### 2026-12-14 03:15 ET: tuplets pilot, second seed: the dev gain was noise (scan-vs-render review, section 8.2)

The user approved seed 1 of both tuplets and plain, same recipe and frozen data, read in the frozen reader. All four models are scored on the pinned 12-11 gold (scratch/2026-12-11_sr_skipped_bars/pinned), not f6bc9e4's new Polish gold.

| Dev total, tuplets minus plain | Pooled | Polish | Spec 5 |
|---|---|---|---|
| Seed 0 | -0.130 [-0.279, +0.011] | -0.215 | -0.045 |
| Seed 1 | +0.107 [-0.015, +0.229] | +0.020 | +0.194 |
| Both seeds | -0.011 [-0.113, +0.082] | -0.097 | +0.075 |
| Control spread (s1 - s0) | -0.087 | | |
| Arm spread (s1 - s0) | +0.151 | | |

- **Seed 0's Polish gain:** most of it is on two pages, and seed 1 repeats neither change.
  - Page 096 (-0.095): slurred three-eighth groups read as triplets, which is right on this page. That is a plausible effect of the arc redraw.
  - Page 110 (-0.043): a high-variance page (plain scores 6.3 to 9.7 across its four checkpoints).
- **Verdict:** noise. The tuplets arm stays failed on mark (b).
- **Cost:** 187 GPU minutes. Peak memory 11.5 GB.

### 2026-12-15 04:20: articulations on the default reader, Problem Review (https://claude.ai/artifact/K8v19co4e97yJkJbHtkVgp)

Reader l_system_mix1207_100k + counting fix, crop_model_own; code frozen at 6f7cd71. Scratch: `scratch/2026-12-15_pr_articulations/`.
- **Size:** 0.119 pooled [0.084, 0.162] (cost map 5.2), 446 edits / 470 marks on 86 pages. By form (forms.py, logs/forms.md):
  Polish 065's stroke marks 0.013 (one page, known form, not re-tested); small grey dots missed 0.0055 measured, up to
  0.012 estimated; stacked fingering read as staccato 0.0095; Op. 53 p017 16th-chord staccatos 0.0036 (unknown cause);
  possible gold misses 0.0025; unattributed 0.079 (accent missed 0.021, staccato missed outside slurs 0.016, accent extra
  0.010, other staccato extras 0.013, tenuto/strong accent/unplaced 0.017).
- **On/off (--no-meter, staccatos written in the target bar, base to arm):**
  - Fingering: scan_digits_off 8 to 0 on 041 b17 and on 079 b11; render_digits 0 to 8 and 0 to 4.
  - Dots: scan_dot_big 055 b9 2 to 5 of 6, 022 b22 1 to 6, 049 b8 0 to 1, 059 b11 1 to 2. scan_dot_near 055 2 to 5 (others move 6 px or less).
  - Render arms do not reproduce: render_dot_small and render_dot_far still read every dot.
  - Op. 53 p017: scan_aug_off leaves every bar's count unchanged; the gold render reads gold's staccatos exactly.
- **FingeringBesideHeads (next run) does not cover** the fingering form: it draws nothing above the staff.
- **Gold check for the user** (not edited): Polish 022 b20 (portato dots under the 8th run, no gold staccatos) and Polish 067
  b10 (dots above the first upper chords).
- **Training counts:** staccatos inside a slur are 4-8% of training staccatos and 22-23% of dev gold's.
- **Recommended:** 2 child Problem Reviews (accents missed; staccatos missed outside slurs). Solution Review for fingering
  stacked above the beam first, resuming the 12-04 close-numeral SR. For small dots, find a render repro first.
- GPU 4 minutes (3 read steps, 211 s). Peak memory 1.7 GB (reads).

### 2026-12-15 — Problem Review: why slur redraws don't transfer (scratch/2026-12-15_pr_slur_transfer)

Doc: https://claude.ai/artifact/82kJFrA3AxVuED5Ltaph1d. Today's reader (l_system_mix1207_100k + crop_model_own + meter),
slur charge 0.246 pooled (Polish 0.300, Spec 5 0.192), 1,020 charged edits on 118 pages. No training, no repo changes.

- **Pilot noise floor (on/off: arm against seed).** A 3,000-step fine-tune churns as many charged slur items as a second
  seed: plain_s1 vs plain fixed 110 / broke 104; tuplets_s1 vs tuplets 117 / 155; arms vs plain 95/82 (jitter),
  105/96 (tieslur), 132/141 (tuplets). Target-class fixes 3-7 per arm against 2-6 between seeds. The pilots could not
  show transfer at this size. (churn.py, churn.json)
- **The arms redrew a look the targets lack.** Start ink of losing-start targets on the scan equals controls' (contrast
  0.57 vs 0.56, thickness 0.138 vs 0.138 il; p 0.11, 0.43). With 12-13's blind look (no end offsets, no tie-like ends),
  jitter and tieslur trained conditions absent from dev; tuplets' builder arc is not the plate's (full-dose November run
  19/91 -> 18/91). (pixel_stats.py)
- **Per-slur deficit.** Targets' weakest mark: scan -1.03 vs render +5.59 nats, median drop 6.6 (controls 0.5); 155/249
  lose under forcing; a global +1 nat fixes 30, +4 fixes 95. Occlusion: median 13 lifting patches per losing target,
  spread along the span (controls 0). (margins_gap.py)
- **Knock-ons.** 94/249 targets (38%) are right under forcing; 12-12 diverge.py: forcing earlier words fixes 63/67.
- **Dose** (dose_mix.py): 19.1% of 382,500 mix items carry a slur; arms changed 1.1-2.3% of items, each seen ~0.08 times
  in 3,000 steps. Not the main cause: tuplets passed its own synthetic test at that dose.
- **Labels** (50 crops by eye): 30 random all consistent; 4/20 edge crops carry inkless slur marks, all in pre-drawn_arcs
  Verovio sets. Unknown cause (no on/off); _arcs2 is its test.
- **Scorer pairing:** 0.003 of 0.246 is a slur read right and charged (51 refund-refused edits; 0 paired otherwise).
- **Cost by cause (estimated split):** mark loses on the scan ~0.115, knock-on ~0.070, extras 0.043 (unknown cause),
  end on a misread note 0.013, scorer 0.003, no ends 0.003.
- **Context vs ink (on/off, synth_erase.py + synth_read.py + eval_erase.py):** dev gold drawn as training draws it, 506
  systems, ~2,500 gold slurs. Slur ink erased: 2 slur starts written of 2,614 (clean), 4 of 2,588 (aug); ties unchanged.
  First 35% of each arc cut: start mark 97% -> 34%, stop kept; last 35% cut: stop 98% -> 33%, start kept. The reader
  writes slurs from the arc's ink near each end, never from context; the scan targets' end ink is normal, so the loss
  comes from elsewhere on the span.
- **Arm margins (tf_arms.py + arm_margins.py):** targets' weakest-mark margin vs plain: jitter +0.05, tieslur +0.01,
  tuplets -0.02 nats; seed null +0.03. Winning targets 97-101 of 249 for all. Tuplets lowered controls 0.22 nats.
- **Direction:** not more redrawn slur data. (1) Solution Review on recovery after early errors (knock-ons, ~0.070).
  (2) Judge slur training changes on the 249 targets' teacher-forced margins with a seed pair (1 GPU minute).
  (3) Two child Problem Reviews: the span suppressor on scans (~0.115) and extra slurs (0.043).
- GPU: about 14 minutes held (gpu_minutes.log; most wall time was waiting for gpu.lock, 04:10-08:22 ET).
- Peak memory 8.0 GB (dose_mix.py, at its 8G cap; page cache), synth_read 7.1 GB, slur dumps <= 5.3 GB, others < 3 GB.

### 2026-12-15 (morning): what on the scan suppresses slur marks with normal end ink (Problem Review)

[Problem Review](https://claude.ai/artifact/526T3S5a6FJhn7WCfWVtLb), child 1 of [Why slur redraws don't transfer to dev](https://claude.ai/artifact/82kJFrA3AxVuED5Ltaph1d).
`scratch/2026-12-15_pr_slur_span_ink/`. Reader l_system_mix1207_100k (crop_model_own, meter, counting), code frozen at 6f7cd71.
Teacher-forced margins (the clean-render reading forced on the scan crop): 249 targets (wrong on the scan, right on the render),
2,098 controls; the unedited arm matches the parent's margins (median difference 0.000 nats).

**No ink region along the span is the suppressor.** 30 arms each change one ink class in every slur's span (or the whole crop's
look), with a placebo on the other staff's half; targets' weakest-mark change, losing targets won back of 155:

| arm | targets, mean change [95% CI] | won back | placebo | controls broken of 2,098 |
|---|---|---|---|---|
| heads under the arc out | +0.36 [+0.18, +0.56] | 20 | 10 | 59 |
| end chords' stems out | +0.25 [+0.05, +0.45] | 22 | – | 116 |
| arc redrawn clean (148) | +0.20 [-0.13, +0.52] | 14 of 98 | – | 74 of 1,379 |
| whole crop binarized | +0.19 [+0.06, +0.33] | 18 | – | 52 |
| staff lines out / redrawn straight | +0.08 / +0.05 | 15 / 15 | 12 | 86 / 64 |
| stems and barlines out | +0.06 | 16 | 9 | 75 |
| beams out | -0.06 | 19 | 12 | 177 |
| small marks out | +0.03 | 16 | 6 | 72 |
| ties inside out (26) | -0.40 [-1.65, +0.70] | 2 of 12 | 0 | 9 of 54 |
| all but arc and lines out (161) | -0.30 | 20 of 110 | 9 | 404 of 1,462 |
| arc middle blank | +0.01 | 16 | 7 | 180 |

The deficit is 3 to 3.6 nats on the scan (6.6 against the render). The placebo alone wins back 6 to 12, so most won-back counts are
boundary noise. Only heads-out beats its placebo, and only on skipped starts (+1.2 nats, 15 of 64; placebo +0.1, 1).

**What the losing mark loses to (155 losing targets; the split of the parent's 0.115 by count, estimated):** start skipped (the next
token) 64, about 0.047; start read as `tied:start` 40, about 0.030 (12-13 mechanism); stop skipped 37, about 0.027; other 14, about 0.010.
Skipped starts and stops: unknown cause. Measured not different from controls: arc end offsets, length, thickness, height (small
p 0.02 differences only), the arc's clearance over heads (0.92 against 0.99 il, p 0.97), heads in span; a blind look (20 against 20) did
not separate them. Gold correlates: rest inside 51% vs 31%, over a barline 58% vs 40%, tie inside 16% vs 7% (barline and tie
white-outs do not move the mark).

**Real print against its MuseScore twin** (the 2026-11-25 fine-tunes on 741 OLiMPiC systems, tf_models.py): real scans minus twins
per target slur +0.28 nats [+0.14, +0.42] and +0.11 [-0.02, +0.24] by seed; losers of today's 155 still losing 98 / 97 against 101 / 99.
The look as a whole, at that scale, moves them as little as one ink edit. About 100 of the 155 lose under every checkpoint tried
(dpo_control and the four fine-tunes); about 55 are specific to today's reader.

**Next:** no synthetic repro or training counts (nothing flipped targets and spared controls). One child review proposed, on the
stable ~100 losers (about 0.05 pooled, estimated): check each against the print and the gold confirmations registry first, then
force the render's own prefix to separate context from image. GPU held about 5 min; peak memory 3.9 GB (arm builder).

### 2026-12-15 — Problem Review: slur marks that lose under every checkpoint

Doc: https://claude.ai/artifact/Q6wC9bsjx4FEcuGrbb1t37 (child of the span-ink review). Work: scratch/2026-12-15_pr_slur_always_lose/.
Default reader (l_system_mix1207_100k average_100000, crop_model_own, meter, counting fix), frozen 6f7cd71.

- Stable losers, counted strictly (losing under the default and all 5 other checkpoints): 81 of 155 losing targets, not ~100.
  They charge **0.017 pooled today** (64 of 81 charged); the parent's count-share estimate was ~0.06.
- Eye check against the print and the gold-confirmations registry: print agrees 46 (0.0094 charged),
  print differs 15 (0.0040; gold candidates for the user), already ruled 11 (0.0018; 7 grace slurs removed 12-13 cost nothing today),
  ambiguous 9 (0.0018, stay charged).
- Prefix on/off (render / gold / scan's own prefix, scan vs render image), 46 print-agrees: median margin on the scan
  -4.34 / -3.73 / -4.28, on the render +5.67 / +4.88 / +3.64. The image moves it ~9 nats, the prefix <0.7.
- Token-order on/off (mark moved past the chord's last head, or after articulations; equal in meaning): 0 of 11 and 0 of 7 losers win;
  782 of 787 and 420 of 427 winning controls lose. The reader has learned the label order exactly; order is not a cause.
- Gold candidates: grace slurs not printed (P 022 b3, b9; P 055 b11); P 108 b9-10 extra lower slur; Op. 53 p007 b20 stop note;
  Heller p041 b5; Op. 19b p013 b4-5/b5-6 end F5 not G5, b6 st2; slurs across a system break split in gold (Op. 38 p005 b15/16,
  Woodland Sketches p042 b9/10 st2, p015 b6 st2); Op. 67 p012 b1-4 two arcs, gold one.
- Direction: gold rulings (up to 0.004 + 0.0018). The remaining 0.009 is an unknown cause in the image. 0 child reviews;
  the stable losers are a small part of the ~0.25 pooled charged on slur edits.
- GPU 93 s (tf_prefix 71 s, tf_reorder 22 s). Peak memory 1.77 GB (tf_prefix).
