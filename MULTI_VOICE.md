# Multiple voices on a staff: what we know

Every multi-voice result: the summary sections at the top, gathered on 2026-11-24 from EXPERIMENTS.md (each result
names the section it came from), and from then on **the log for all multi-voice work** ("Log", at the end: dated
sections, newest last). Multi-voice results go here, not in EXPERIMENTS.md; the summary sections are kept current as
results land. Read it as the state of the root-cause hunt: what is measured, what is ruled out, what is open.

Terms. A *multi-voice bar* is a bar where one staff holds two or more voices. In LMX a staff's voices are written one
after another: the first voice through the bar, then `backup` to the bar's start (or partway), then the next voice,
whose late entry is a `forward` (or a hidden rest) of the gap's length. A *lane* is one such stretch between backups.
"Fed" means teacher-forced: the label is given up to a point and the model's next choice is read.

## The picture so far

- **It is the largest cost.** Multi-voice bars carry about 45% of the best recipe's OMR-NED cost (Polish 34%, Spec 5
  47%), against roughly a quarter to a third of the bars. Two-voice bars without any tuplet are read right 71-73% of the
  time on clean renders against 95-96% for one voice.
- **The labels are not the explanation on the dev sets.** Polish and Spec 5 gold are checked against the print; voice
  assignment as such is 0.2% of the cost; the forward-against-hidden-rest convention costs nothing.
- **The model sees the second voice.** Fed the right history, it opens the voice (`backup`) 86% of the time for voices
  it drops on its own, its attention goes back to where the voice begins equally in bars it reads right and wrong, and
  its first choice is the right note for 81% of the notes it loses reading freely.
- **The losses happen in free reading, inside the bar.** Failing bars are rarely saved by feeding the label from the
  bar's start (5-8%), so the error is not carried in from earlier bars; but within the bar, what the model wrote
  before a note is what loses it.
- **Placing a voice's entry is hard as such.** Fed the right history, the gap that opens a later voice is wrong 11% of
  the time, ten times a note's length. Writing gaps one way (canonical gaps) moved voice-entry errors from 303 to 101
  voices but did not improve pages over three seeds.
- **Busy music hurts, visual crowding does not.** Notes per quarter raises cost per note (1.8x per doubling); heads
  per interline of width lowers it (0.51x). The busier the other voice, the worse.
- **Two specific textures are data gaps**: tuplets inside a voice (66% of the multi-voice cost on the dev sets; five
  times rarer in training) and interlocking voices (35% of the remaining multi-voice cost; 0.05% of training bars).
  A targeted set fixed one of them (split-staff triplets); the other's set did not resemble the real texture.
  Interlocking voices split in two (Log 2026-12-01, 2026-12-02):
  - **Same staff (Czerny p046):** a data gap that figure renders close.
  - **Across the hands (Op. 53 p017):** a visual gap the reader knows on renders. Its scan beats it with a fused
    heavy beam, scan-toned ink and spacing tighter than any render. A scan-look fine-tune fixes the renders but
    not the scan, and costs both dev sets.
- **Every change to the label form or training recipe aimed at voices has failed**: voice counts, scheduled sampling,
  two-voice data weighted 4x, the meter, clock tokens, onset tokens, time-ordered (interleaved) labels. Only decoding
  and selection help: beam search's largest gain is in multi-voice bars, and the referee adds to it.

- **On clean two-voice renders, a second voice costs a few points per note at equal density, mostly in how notes are
  grouped into voices** (Log 2026-11-24, the rerun). With grouping charged, as the metric (`--voicing`) charges it,
  errors earlier in the bar (mostly grouping: notes in the other voice, two voices merged into a chord or swapped) are
  the larger part for later voices; finding where a late voice comes in (a forward left out) is the next. Density
  hurts one-voice staves as much. The probe's matching is still to be aligned with `--voicing`; scans and tuplet bars
  are running.

## How big, and where

**Share of cost** (EXPERIMENTS.md "Five checks from saved readings", 2026-11-23; best recipe = referee over dpo_control
at beam 4 and four greedy readers, keep_filled, count_fill):

| error type | Polish | Spec 5 | pooled |
|---|---|---|---|
| lost or added, multi-voice bars | 21.3% | 25.4% | 24.7% |
| timing, multi-voice bars | 12.8% | 21.6% | 19.9% |
| tuplet-only bars | 7.8% | 28.2% | 24.5% |
| lost or added, plain bars | 9.6% | 3.9% | 5.0% |
| timing, plain bars | 12.1% | 3.1% | 4.8% |

Earlier measures agree. 2026-11-15, (`l_system_150k`, Polish): note-level causes on two-voice staves were 36.5% of the
cost on 38% of the notes, 1.8x per note; notes went missing there at four times the single-voice rate. On the
voice-aware measure (2026-11-17), whole voices missing or invented were 13.2% of the cost.

**Bars read right on clean held-out renders** (seed 0; "Two voices without a tuplet", 2026-11-23):

| bar kind | numbers drawn | numbers hidden |
|---|---|---|
| one voice, no tuplet | 96.3% (511) | 95.3% |
| two voices, no tuplet | **70.9%** [61.9, 80.6] (158) | **72.7%** |
| one-voice tuplet | 92.3% (366) | 50.3% (dpo_control 76.0%) |
| tuplet inside a voice | **44.6%** (130) | 28.1% (dpo_control 38.0%) |

Polyphony costs 25 points by itself; a tuplet inside it costs 26 more, against 4 in one voice. The hidden-number
fine-tune (dpo_control) closes most of the hiding penalty for lone tuplets and none of the polyphony penalty: tuplets
inside a voice stay at 44.6% with the numbers drawn.

**OLiMPiC dev scans**: two-voice bars without a tuplet 63.8% right (1,764 bars). Older (l)-family runs: bars with a
two-voice staff 59-63% against 85-89% without (spec 4 class, "Spec 4 on OLiMPiC", 2026-11-18).

## What goes wrong in the failing bars

**By eye, 40 failing OLiMPiC two-voice bars against the images** ("Two-voice failures by kind", 2026-11-24): 25 real
reading errors, 7 OLiMPiC label errors (a dot the print does not draw, a wrong pitch, an undrawn duplicate note), 7
convention only, 1 neither. The real ones: a short inner voice dropped (7: stem-down figures of 1-3 notes entering
mid-bar under a melody or chords), a voice entering at the wrong onset (5), chord against voice confusions, a length,
a restructured passage.

**By kind of difference** (OLiMPiC dev, seed 0, 639 wrong two-voice bars without a tuplet): pitches differ 38%,
onsets differ 28%, the reading has fewer voices 20%, same onsets but other lengths 18%, written another way with the
same music 10%, a voice merged into chords 3%. Scored with OMR-NED, about half of the "written another way" and "other
lengths" bars cost nothing: the rhythm test overstates two-voice failure.

**What becomes of a dropped voice** ("Polyphony: three experiments", 2026-11-15): of the 8.5% of later voices the
greedy reading drops, 36% are merged (all notes written in the other voice), 22% partly, 42% lost. What predicts a drop:
entering after a silence (20% dropped against 5%), being short (one note 12%, four or more 2%). With canonical gaps
(p): dropped 7.1% against 8.6%, and of those lost outright 26% against 42%.

**Earlier symptom lists** (2026-11-15, Polish and OLiMPiC): of notes and rests lost on two-voice staves, 61% are in the
second voice, 46% are rests, 70% after the first beat; an inner voice's entry placed an eighth early (Polish 096 bar 4:
a half rest then D-flat 4 read as a one-beat gap, every later note shifted); a low second voice below the staff dropped
whole (012 bars 20-21); oom-pah bass merged into one voice (022 bars 12-14).

**Where the dev sets' multi-voice cost sits** ("What predicts their cost", "Multi-voice cost outside tuplet bars",
2026-11-23; 2,500 staff-bars with 2+ voices, Poisson fit, ratio of cost per gold note with the feature):
- A tuplet inside a voice: 25% of the bars, **66% of the cost**, 4.4x [2.4, 8.5]. In training 4.5% of multi-voice
  bars (hidden number 1.5%), five times rarer than in dev.
- 3+ voices: 3.4x, but 2% of bars, 6% of cost.
- Notes per quarter: 1.8x per doubling. **Visual density (heads per interline): 0.51x**: denser engraving costs less
  per note. Busy music, not crowding.
- No effect distinguishable from none: a voice entering late, rests in an inner voice, shared heads, ties and held
  notes, chords in the inner voice, grace notes, far pitches.
- Outside tuplet bars: half the cost on 8 pages; Op. 53 p017 21%, Czerny Op. 821 p046 9%, p049 5%, one texture:
  **interlocking voices** (a sixteenth figure alternating between two voices, each full of hidden rests).

**Tuplets inside a voice, by kind** ("Why tuplets inside multi-voice bars fail", 2026-11-23): in Spec 5's costliest
bars the ratio and notes are both wrong (75% of their cost), a voice is dropped in 53 of 84, and the group holds a
hidden rest (a note drawn on the other staff) in 57. By eye 14 of 15 print no 3: triplets split across the staves (7)
or opening with a rest (7). Not a group of 3, 5 or 6 equal notes, so neither the model nor the page rules see a group.
Failure rate does not depend on whether the tuplet is in the first voice or a later one (Spec 5 54% / 51%).

## Hypotheses, tested

| hypothesis | test | result | where |
|---|---|---|---|
| The model doesn't see the second voice | fed, probability of the `backup` that opens a voice it drops freely | chosen for 86% (median p 0.90); 98% of kept ones | Polyphony: three experiments, 2026-11-15 |
| Attention doesn't go back to the voice's start | cross-attention peak at a later voice's first event | lands within 0.15 bar 91% in bars read right, 92% in bars read wrong | Two voices on a staff, 2026-11-15 |
| Lost notes are unknown to the model | fed up to each note lost freely | first choice right 80.9%, top 4 94.0% (OLiMPiC, 1,122 notes) | Multi-voice bars, the teacher-forced probe, 2026-11-23 |
| Errors are carried in from earlier bars | failing bars, fed the label from the bar's start | read right only 4.8-8.0%: made inside the bar | Two voices without a tuplet, 2026-11-23 |
| The entry gap is hard arithmetic | fed, first choice at each duration | notes 99.2%, forwards inside a voice 92.2%, the forward opening a later voice 89.0% (109) | Polyphony: three experiments, 2026-11-15 |
| Second-voice rests treated as optional (OLiMPiC hides them) | rests kept per engraving source | kept 93-99% everywhere; only Polish drops them, where the gold was wrong (192 rests fixed) | Two voices on a staff, 2026-11-15 |
| Real engraving lays voices out differently | the same 615 OLiMPiC systems drawn by Verovio | two-voice bars 66.0% against 65.3% on MuseScore scans: as hard on clean renders | Polyphony: three experiments, 2026-11-15 |
| Polish's textures are rare in training | texture mix per source | training has Polish's mix (held, late, together, independent); only the amount differs (28% of staff-bars against 14-20%) | Polyphony: three experiments, 2026-11-15 |
| Visual crowding | Poisson fit on dev cost | heads per interline 0.51x: no | What predicts their cost, 2026-11-23 |
| The gap convention (forward against hidden rest) | best recipe's pages with every forward as a hidden rest | Polish +0.00, Spec 5 -0.00 | Two voices without a tuplet, 2026-11-23 |

## Changes tried

| change | result | where |
|---|---|---|
| (n) scheduled sampling, a quarter of its own readings | drops more voices (9.7% against 8.6%); Polish worse | (m) and (n), 2026-11-15 |
| (o) `voices:N` per staff after each `measure` | drops as many (8.3%); Polish mixed | (o) and (p), 2026-11-15 |
| (p) canonical gaps (`backup:bar`, gaps spelled one way) | voices dropped 8.6 -> 7.1%, entry misplacements 303 -> 101 voices; one seed Polish -0.33; **three seeds -0.13 [-0.62, +0.36], not adopted** | (o) and (p), 2026-11-15; "Step 2: (l) and (p) over three seeds", 2026-11-17 |
| 3b: two-voice systems repeated 4x in the mix | Polish 5.97 against 6.20, under the 0.50 needed; no class effect over three seeds | Where the run-to-run noise comes from, 2026-11-19 |
| The meter as context (m) | Polish worse (7.63 against 7.18) | (m) and (n), 2026-11-15 |
| Clock tokens (quarter reached) | starts the model counting (3-4x refusals of overfull bars) but no reading gain; OLiMPiC pages worse | Clock tokens, 2026-11-20 |
| Onset tokens (`beat:N sub:P/Q` before each event) | seed 0's gain was noise; not adopted | Onsets, seed 1, 2026-11-20 |
| Interleaved labels (voices in time order) | 10k fine-tune Polish +2.97; from scratch +0.85 n.s., two-voice bars down (50.7 against 55.0 spec 4); dropped 2026-11-22 | Interleaving and the position head, 2026-11-22 |
| Beam search (width 4) | largest gain in multi-voice bars: lost or added 1,780 -> 1,179 (Polish), 9,253 -> 7,189 (Spec 5) | Five checks from saved readings, 2026-11-23 |
| Timing-only beam | no better than the full beam | The timing-only beam on crops, 2026-11-23 |
| Referee over several readers | covers some bars; 45% / 30% of failing multi-voice bars have a right reading among eight readers, 7-9% count-selectable: **mostly a knowledge gap, not selection** | Multi-voice bars: covered by any reading?, 2026-11-23 |
| Learned chooser | likelihood AUC 0.65-0.67, no rule helps both sets | The learned chooser's first checks, 2026-11-23 |
| Inner-tuplet specialist (fine-tune on tuplets inside a voice) | real second reader (-0.29 / -0.50), no kind of tuplet bar improves on both sets | The inner-voice tuplet specialist, 2026-11-24 |
| Split-staff triplet specialist | **its target bars improve on both sets, two seeds** (Polish -34 / -43%, Spec 5 -18 / -22%); other tuplet bars worse; sixth reader pooled -0.12 / -0.07, just short | Split-triplet specialist, 2026-11-24 |
| Interlocking-voice specialist | much worse alone (pooled +3.52); worse on Op. 53 p017 itself | Interlocking-voice specialist, 2026-11-24 |

## Measurement notes

- **The metric is OMR-NED with `--voicing`** (the user, 2026-11-24; EXPERIMENTS.md): wrong grouping into voices is
  charged (voice numbers are not), and a wrong length once rather than for every note it shifts. Every cost share in
  this file before 2026-11-24 is the authors' default and is to be measured again.
- **Dev gold is checked.** Polish: whole-page review (2026-11-17), 192 unprinted rests on split staves hidden
  (2026-11-15), 85 print fixes. Spec 5: retranscribed and audited, about 0.8% of staff-bars wrong; 284 print fixes.
- **OLiMPiC labels are not**: 7 of 40 failing two-voice bars were label errors. Crop-level OLiMPiC measures carry that
  noise; held-out renders (exact labels) are the clean check.
- **The rhythm test (`eval/cause_bars.py`) compares rhythm only**, and counts voice order and gap spelling against a
  reading that OMR-NED would not charge: it overstates two-voice failure.
- **Voice assignment** ("right note, wrong voice") is 0.2% of the best recipe's cost; OMR-NED pairs voices in the
  cheapest order.
- **Seeds vary**: spec 4's two-voice class has signal/noise about 3 between 60k and 100k; three seeds spread about 2.5
  points on it.

## Open questions and next experiments

1. **What the wrong gaps are.** From the probe's switch rows: for later voices whose gap the model gets wrong, the
   chosen against the true onset; whether it lands on an onset of the other voice, a beat off, or the bar's start; by
   whether a tuplet is in the bar. Cheap: one more pass writing the chosen gap.
2. **What derails a later voice.** For later lanes lost free but exact under switch: the free reading's first
   departure in the bar, by token kind and lane (a wrong length in the first voice? an extra or missing backup?), and
   whether beam search already recovers these.
3. **One voice against two at equal density.** Run the probe on a set with dense one-voice staves (Polish or Spec 5
   dev crops, or one-voice renders) so the busyness comparison has both sides.
4. **Sparse two-voice staves** (1-4 notes, 85-89% exact; lost and other-voice): check 30 by eye on renders, where the
   labels are exact.
5. **Late voices after many other-voice notes on scans** (68% and 44% exact at 5-8 and 9+; lost 11-18% even when told
   where the voice starts): the one place the model seems not to see the notes. Look at them by eye; if real, a
   notehead-count check per bar from the segmenter or position head as a referee rule.
6. Targeted data where the texture is rare and can be rendered faithfully (split triplets worked; short inner voices
   entering mid-bar are the next candidate, after measuring how rare they are and checking the renders by eye).

## Log

Dated sections, newest last. Each also updates the summary above where it changes the picture.

### 2026-11-24: the voice-entry probe (dpo_control)

**Withdrawn: a bug.** LMX writes `staff:` and `voice:` only where they change and at a lane's first note; the probe
read each note's own tokens and defaulted to 1, so most notes counted as staff 1. Piano bars with one voice a staff
counted as multi-voice (hence the near-absence of one-voice staves), the left hand's voice counted as a "later lane",
and the busyness features mixed the two staves. The tables below are kept as they were; the rerun with staves carried
forward is the next section.

`runs/analysis_2026-11-23/voice_entry_probe/` (`probe.py`, `tally.py`; rows in `dpo_control.jsonl`, tables in
`dpo_control.tally.txt`). dpo_control greedy, on OLiMPiC dev v2 scans (1,421 crops; labels not checked) and the two
held-out rendered tuplet sets (278 with numbers drawn, 271 hidden; labels exact). Every note of every bar is matched
against the reading by staff, pitch and onset: *exact*; *other voice* (exact but in another voice); *misplaced* (right
pitch, other onset); *misread* (other pitch at its onset); *lost*. Each later lane of a multi-voice bar is also read
fed: *switch*, the label up to the lane's backup (the model writes the backup, the gap and the notes); *entry*, the
label up to the lane's first note (it is told where the voice starts). Free minus switch is derailment by the bar's
earlier tokens; switch to entry is placing the entry; what entry still loses is seeing (lost) or timing inside the
voice (misplaced). 11-16 crops per set were left out where the reading's lanes or bars did not pair with the label's.

**By the lane's place** (notes of the fed lane and later lanes; % exact, then misplaced / lost):

| set | first lane, free | later from bar start: free / switch / entry | later, comes in late: free / switch / entry |
|---|---|---|---|
| OLiMPiC scans | 89.3 (9.8 / 0.4) | 89.9 / 95.7 / 96.7 | **81.0 / 85.5 / 95.1** (lost 5.5 / 5.5 / 1.4) |
| renders, drawn | 98.1 (1.5 / 0.1) | 94.7 / 96.2 / 97.0 | **84.1 / 88.1 / 93.9** (lost 4.7 / 7.0 / 2.2) |
| renders, hidden | 95.9 (3.8 / 0.2) | 90.1 / 95.3 / 96.1 | **76.7 / 84.9 / 88.7** (misplaced 18.8 / 9.1 / 8.5) |

- A voice that comes in late is the weak spot on all three sets (about 1,000-4,800 notes per cell).
- For late voices, derailment (free to switch) is worth 4.5 / 4.0 / 8.2 points and placing (switch to entry) 9.6 /
  5.8 / 3.8. Both matter; placing is the larger on scans, derailment on hidden tuplets. Lost notes are mostly a gap
  problem: on OLiMPiC 5.5% lost under switch, 1.4% under entry.
- For later voices from the bar's start, derailment is most of it (5.8 / 1.5 / 5.2) and placing about 1 point.
- Told where the voice starts, little is lost (1.0-2.2%): the notes are seen. On hidden tuplets 8.5% stays misplaced:
  timing inside the voice, the tuplet problem, not the entry.
- The model rarely invents notes: 0.2-0.7% added in multi-voice bars.
- Caveat: one wrong length misplaces every later note of its lane, so *misplaced* counts notes, not decisions. OLiMPiC's
  first lanes at 9.8% misplaced against 1.5-3.8% on renders is the scan gap plus unchecked labels.

**Busyness, one lane against two** (free, bars without a tuplet, % exact per note by the staff's notes in the bar):

| staff's notes | OLiMPiC: one lane / 2+ | drawn: one / 2+ | hidden: one / 2+ |
|---|---|---|---|
| 1-4 | 94.8 / **85.4** | 94.8 / **88.2** | 95.7 / **88.7** |
| 5-8 | 94.0 / 94.4 | 100 / 98.1 | 100 / 99.2 |
| 9-12 | 72.6 (292 notes) / 93.3 | 100 / 96.4 | 100 / 97.6 |
| 13-16 | - / 92.6 | - / 96.1 | - / 97.7 |
| 17-24 | 100 (36) / 85.3 | - / 97.6 | - / 97.4 |
| 25+ | - / 82.4 | - / 94.3 | - / 96.3 |

- On renders two-lane staves do not get worse with density (96-98% from 5 to 24 notes). The decline on OLiMPiC (94 to
  82%, mostly misplaced) is scan-specific.
- At 5-12 notes two lanes cost 1-4 points against one on renders; above 12 these sets have no one-lane staves, so the
  equal-density comparison is not answered (next experiment 3).
- Sparse two-lane staves (1-4 notes) are the worst per note on every set: other voice 2.3-5.3%, lost 2.9-5.2%.

**The other voice's activity** (2+ lane staves, no tuplet; by the other lanes' onsets since the note's own lane's last
note; OLiMPiC, the renders have too few cases above 2):

| other onsets since | mid-lane, free | lane opens, free | lane opens, entry |
|---|---|---|---|
| 0 | 86.5 | 95.1 | 94.4 |
| 1 | 89.5 | 86.0 | 93.0 |
| 2 | 91.4 | 82.3 | 88.1 |
| 3-4 | 94.5 | 90.6 | 93.8 |
| 5-8 | 92.4 | **68.2** (lost 20.9) | 82.1 (lost 11.3) |
| 9+ | - | **43.8** (lost 37.5; 32 notes) | 79.5 (lost 18.2; 44 notes) |

- Notes in the middle of a voice are not hurt by the other voice's notes in between (0 is the worst bucket: long
  runs of one voice on dense scans).
- The opening note of a voice is hurt, and badly after five or more of the other voice's onsets, mostly lost. Told
  where the voice starts it still loses 11-18% of them: the one place the model seems not to see notes. Small counts
  on unchecked labels; to check by eye (next experiment 5). On renders the openings stay at 90-99%.

**What it says.** The "busy music" result narrows: on clean renders density itself does not hurt two-voice staves;
what hurts is a voice that comes in after the bar's start, split about evenly between choosing its gap and being
thrown off by the bar's earlier tokens; the notes are seen. The next measures are what the wrong gaps are and what
the first departure is in derailed bars.

### 2026-11-24: the voice-entry probe, rerun with staves carried forward (two-voice renders)

Fixed probe (`staff:`/`voice:` carried through each lane, a clef's own `staff:` skipped); dpo_control greedy on spec
4's two-voice render set (`data/cause_sets/held_out_2026-11-19c/two_voices`, clean; 1,437 systems from unseen PDMX
scores, labels exact; 21 left out where lanes or bars did not pair). Rows `dpo_control_fixed.jsonl`, tables
`two_voices.tally.txt` and `two_voices.gaps.txt` (`gap_and_departure.py`: where switch puts a voice's first note, and
the free reading's first departure from the label in derailed lanes). The tuplet renders and OLiMPiC are rerunning
(`dpo_control_fixed_rest.jsonl`). The chords set was dropped: the two-voice set already holds 37k notes on one-voice
staves at every density.

**Scored as the default scorer scores** (superseded the same day: the metric is now `--voicing`, which does charge grouping; see the note after this entry). OMR-NED (the authors' default) pools a bar's notes and pairs them by pitch and onset,
so a note in the wrong voice costs nothing (`eval/omr_ned.py`, `--voicing` is the diagnostic that charges it). Below,
*right* = exact or exact in another voice; *exact* also needs the voice.

| % of notes | first lane | later, from bar start: free / switch / entry | later, comes in late: free / switch / entry |
|---|---|---|---|
| right (any voice) | 95.8 | 95.2 / 97.7 / 98.4 | 93.8 / 94.6 / 97.4 |
| exact (voice too) | 94.4 | 91.1 / 97.0 / 97.7 | 89.6 / 93.8 / 97.3 |
| notes | 14,017 | 24,438 / 24,719 / 24,718 | 7,471 / 7,525 / 7,530 |

- Counting voices, "derailment" (free to switch) looks like 6 points; scored, it is 2.5 for voices from the bar's start
  and 0.8 for late voices. The rest is notes landing in another voice: free, 4.1-4.2% of later-lane notes.
- Placing a late voice (switch to entry) is 2.8 points scored, mostly notes lost (3.7% under switch, 1.4% under entry).
  For voices from the bar's start it is 0.7.
- Over all later-lane notes: earlier tokens 2.1 points, placing 1.2, what is still wrong when told where the voice
  starts 1.6-2.6 (misplaced 0.8-0.9, lost 0.7-1.4). The first lane itself loses 4.2 (misplaced 3.7).

**One voice against two at equal density** (free, bars without a tuplet, % right in any voice; exact in brackets):

| staff's notes | one lane | 2+ lanes |
|---|---|---|
| 1-4 | 99.1 (98.6) | 97.9 (93.2) |
| 5-8 | 97.9 (97.3) | 97.5 (93.0) |
| 9-12 | 97.6 (97.3) | 95.4 (90.7) |
| 13-16 | 94.8 (94.5) | 94.4 (88.9) |
| 17-24 | 89.0 (89.0) | 86.0 (81.1) |
| 25+ | 80.1 (80.1) | 80.2 (69.6) |

Density costs both alike (98 to 80 from the sparsest to the densest); a second voice costs 0.4-3 points on top, scored.
Notes counted, 6,807-16,963 per one-lane bin and 2,210-11,816 per two-lane bin up to 16 notes; 312-4,574 above.

**Where switch puts a late voice's first note** (1,943 late lanes without a tuplet): right 93.3%; voice not written
2.0%; at the bar's start 1.5%; on the other staff 1.5%; on another lane's onset 1.0%; elsewhere 0.6%. Wrong offsets
are mostly early (-2, -1, -1/2 quarters: 64%). The common spelling: the gap's `forward` left out (`backup quarter
forward half` read `backup quarter`). With a tuplet in the bar (113 lanes): right 85.0%, voice not written 8.8%.
Voices from the bar's start: right 98.1% (4,857 lanes).

**What derails a later voice** (420 lanes free not all exact, switch all exact; counted with voices, so it includes
voice-only errors): the first departure is in an earlier lane 89%, the lane's own gap 6%, its own notes 5%. Token
kinds: pitch for pitch 27% (often two voices' notes written in the other order or merged into one chord), a forward
read as a note 15%, a length 12%, a hidden triplet the model adds to a short bar (`staff:1 -> 3in2`) 8%, a voice
number 8% (`voice:7 -> voice:6`).

**The other voice's activity**: notes opening a lane after 5-8 of the other lane's onsets are 77% right free and
76% when told where the lane starts (75 and 116 notes), against 98% after none: few such notes, but the one place
being told the entry does not help. Middle-of-lane notes do not drop until 5-8 others (72%, 32 notes).

**What it says, so far (clean renders).** Once voice assignment is left out, as the scorer leaves it out, a second
voice costs a few points per note at equal density and density hurts one-voice staves as much. The multi-voice share
of cost comes largely from multi-voice bars being denser, plus: late voices whose forward is left out, earlier lanes'
errors (wrong lengths, gaps read as notes) carrying into later lanes, and tuplet bars. To check: the same on scans and
tuplet bars (running); and per bar with OMR-NED itself, not per note.

**Correction, same day: the metric is `--voicing`.** The paragraphs above read "a note in the wrong voice is free" as
the scorer's view; that is the authors' default, which is no longer our metric. Under `--voicing` grouping is charged
(voice numbers are not), so the probe's *exact* column is the nearer view, apart from voice numbers: voice-number-only
differences (`voice:7 -> voice:6`, 5% of derailed lanes) count against *exact* but not against the metric. The probe is
to match lanes the way `--voicing` pairs voices (least cost, numbers ignored) before its split is read as the metric's.
On *exact*: earlier tokens are 6 points for later voices from the bar's start and 4 for late ones, placing 0.7 and 3.5,
and a second voice costs 4-11 points per note at equal density (one lane against 2+: 98.6/93.2, 97.3/93.0, 97.3/90.7,
94.5/88.9, 89.0/81.1, 80.1/69.6).

### 2026-11-25: the voice-entry probe on OLiMPiC scans and the tuplet renders; the same music drawn four ways

**The probe, finished** (`runs/analysis_2026-11-23/voice_entry_probe/dpo_control_fixed_rest.jsonl`, the same rows as the
tail of `dpo_control_fixed.jsonl`; `tally.py`, `gap_and_departure.py`). Counted with voices (exact = same staff, pitch,
onset and voice), so these are the probe's own measure, not Voicing's lane ranks.

| % of notes exact | first lane, free | later from bar start: free / switch / entry | later, late: free / switch / entry |
|---|---|---|---|
| OLiMPiC dev v2 scans (1,421 crops) | 88.6 | 82.9 / 91.5 / 92.6 | 71.6 / 82.2 / 94.3 |
| renders, tuplet numbers drawn (278) | 92.7 | 81.4 / 89.3 / 90.5 | 79.1 / 87.1 / 93.3 |
| renders, tuplet numbers hidden (271) | 92.8 | 78.5 / 89.6 / 91.0 | 72.7 / 83.4 / 88.4 |

- On scans a late voice loses the most to *where it comes in*: told the entry, its notes go from 82.2% (switch) to 94.3%.
  A late voice's first note is placed right 79.9% of the time (761 lanes), against 96.7% for voices from the bar's start; the
  wrong ones are early by half a beat or a beat (49%) or put at the bar's start (8.1%). Common spelling: `backup quarter rest
  voice:6 eighth staff:2 rest 32nd` read `backup quarter` (a hidden rest's gap left out).
- Derailed later voices (free not all exact, switch all exact; 422 on scans): the first departure is in an *earlier* lane 86%
  (renders 85-87%): a later voice is mostly lost to errors made before it starts.
- One lane against two, bars without a tuplet, scans: 2+ lanes lose 3-12 points against one lane at the same density
  up to 16 notes; above that the one-lane bars are as bad (17-24 notes: 68.5% one lane, 77.2% 2+ lanes).

**The same music drawn four ways** (`runs/analysis_2026-11-25/arc_pairs/voice_bars.py`; OLiMPiC dev systems read by dpo_control
as Verovio renders, MuseScore renders, MuseScore degraded and real scans; a bar right when every note has its staff, pitch and
onset, and its voice by rank on the staff as Voicing ranks them; bars where every reading's bar count agrees; intervals over songs):

| | multi-voice bars (2,004), notes right | in their voices | one-voice bars (3,223), right |
|---|---|---|---|
| Verovio | 72.5% | 68.2% [62.8, 73.6] | |
| MuseScore | 74.5% | 68.7% [63.0, 74.2] | 87.9% [83.5, 91.8] |
| MuseScore, degraded | 74.2% | 68.4% [62.6, 74.0] | |
| real scan | 67.6% | 62.2% [56.7, 67.4] | 84.3% [79.9, 88.1] |

**Multi-voice is mostly the music, not the print**: on clean renders 31% of multi-voice bars are wrong in their voices against
12% of one-voice bars; the scan adds 6.5 points to the first and 3.5 to the second. Engraver and synthetic degradation add
nothing (as for arcs). So the multi-voice root causes stay those found on clean renders: density, where a late voice comes in,
and errors in earlier lanes that carry into later ones. The print's own share (6.5 points) is not taken apart yet.

**The print's share taken apart** (`voice_scan_gap.py`): bars right in their voices on the MuseScore twin and wrong on the scan,
by the first kind of error that applies. Multi-voice bars (2,011): 248 (12.3 points); pitch wrong at a right onset 46%, a note at a
wrong onset 25%, notes missing 13%, added 7%, **notes right but in the wrong voice 6% (0.7 points)**. One-voice bars (3,223): 259
(8.0 points), the same mix (47 / 36 / 11 / 6%, voice 1%). The scan's extra cost on multi-voice bars is the same pitch and timing
reading the scan costs everywhere, on bars that hold more notes; it is not voice structure. Voice structure fails on the music,
clean or scanned.

### 2026-11-25 (night): which music, and why: unprinted gaps

`runs/analysis_2026-11-25/arc_pairs/voice_bars.py`, `voice_gap/decompose.py`; dpo_control greedy; a multi-voice bar right when every
note has its staff, pitch, onset and voice by rank.

**Same renderer, different music**: our two-voice test renders (PDMX music, Verovio) 85.7% [80.6, 90.3] of multi-voice bars right (chord
set 83.3%), OLiMPiC music in Verovio 68.2%: the music costs 17.5 points, against the real print's 6.5. Not density (median 9 notes on the
busiest staff in both; 17% and 23% at 13+).

**The probe's situations do not explain it** (notes on multi-voice staves, renders against OLiMPiC scans): OLiMPiC's mix of first and later
lanes, late entries, density, tuplets and lane counts at the renders' rates gives 90.6%, the renders' own 90.5%: the gap is within each
situation (late voices 89.2% to 71.1%, from the bar's start 89.7 to 81.3, first lanes 93.4 to 87.1), mostly notes at a wrong onset
(misplaced 3.9% to 9.3%).

**Unprinted gaps** (a bar where a voice's gap is a hidden rest or a forward, against bars whose rests are all printed):

| | gap unprinted: share, right | all rests printed: right |
|---|---|---|
| our two-voice renders | 11%, 42.4% | 91.1% |
| OLiMPiC, Verovio | 32%, 49.7% | 76.4% |
| OLiMPiC, MuseScore | 32%, 51.2% | 76.3% |
| OLiMPiC, scan | 32%, 46.7% | 69.4% |

A bar with an unprinted voice gap is right about half the time in every set; OLiMPiC has three times as many. At the renders' rates
OLiMPiC's mix would read 75.5%: **the share of unprinted gaps explains about 10 of the 17.5 points the music costs**; bars with every rest
printed lose another 15 points (91 to 76) for reasons not yet named. This fits the probe: a late voice's entry misplaced, its
common spelling a hidden rest's gap left out. Next: what in the all-printed OLiMPiC bars differs, and a set of training bars with
unprinted gaps (the dropped-inner-voice and late-entry kinds) against a control.

### 2026-11-26 (night): the all-printed bars, and beam search on derailment

`runs/analysis_2026-11-25/arc_pairs/printed_bars.py`, `derail_beam.py`; dpo_control, Verovio renders of OLiMPiC's music against our two-voice renders.

**Textures do not explain the all-printed gap** (91.1% right on our renders, 76.4% on OLiMPiC's music): OLiMPiC is about 15 points worse in every
feature group (chords in a voice, dots, ties, accidentals, clef changes, density, sixteenths), and at our renders' rates OLiMPiC's mix of six features
would read 93.8%, against its own 78.5%. **What the failing bars are** (by the first that applies; points of all all-printed multi-voice bars):

| | our renders (1,118 bars) | OLiMPiC music (1,389) |
|---|---|---|
| wrong | 8.9% | 23.6% |
| the reader adds tuplets the label does not have | 1.7 | **7.6** |
| notes right, voices in another order | 2.5 | 2.6 |
| notes right, grouped differently | 1.0 | 1.0 |
| the label has tuplets the reader drops | 0.2 | 0.7 |
| other (pitch, onset) | 3.6 | 11.4 |

- **Invented tuplets: about 6 of the 15 points.** dpo_control (tuned on hidden-number tuplets) reads plain groups in OLiMPiC's music as hidden
  triplets (one looked at: six plain eighths in 3/4 written 3in2). A cost of the hidden-tuplet tuning on music it was not tuned for, to weigh on the dev sets.
- Voice order is not an OLiMPiC label quirk: the same 2.5 points on our renders.
- About 8 points (pitch and onset) are not yet taken apart.

**Beam 4 and derailment** (500 paired scans, Voicing ranks): of the multi-voice bars greedy gets wrong in the first voice and a later one (129), beam 4
gets 5 right; where only a later voice is wrong, 15 of 58; only the first, 8 of 30; it breaks 11 of the 399 greedy gets right. **Derailment persists
past beam search**: the first voice has to be read right, search does not undo it.

**Hidden voice gaps in training: no gain** (`runs/analysis_2026-11-25/hidden_gaps/`). PDMX systems whose later voices' rests are hidden with probability
0.6 (2,739 of 11,327 systems hold one) against the same systems with every rest printed; long fine-tunes of dpo_control (8,000 steps at 1.5e-4, with the
OLiMPiC written v2 training set). Multi-voice bars right in their voices, hidden against printed, paired over songs:

| | gap unprinted | all printed |
|---|---|---|
| OLiMPiC, Verovio | 56.0 to 56.6%, +0.6 [-2.1, +3.2] | 80.9 to 82.8%, +1.9 [-0.4, +5.1] |
| OLiMPiC, scans | 52.4 to 53.9%, +1.5 [-0.9, +3.8] | 74.1 to 74.6%, +0.5 [-1.3, +2.2] |

One-voice bars on scans 86.0 to 86.7%. Against dpo_control both arms gain about 6 points on both kinds of bar: the fine-tune itself, not the hidden
rests. **More examples of unprinted gaps do not teach the reader to place voices across them**; the cause named on 2026-11-25 stands, the data fix does
not. Its seed-1 runs were dropped (nothing to confirm); the dev-set reads of both arms go on.

**The rest of the all-printed gap is timing, around rests and voice switches** (same bars, tuplets alike in label and reading): pitch or onset errors are
11.4 points on OLiMPiC's music against 3.6 on our renders; in 65% of OLiMPiC's such bars a note has the right pitch at a wrong onset (pitch
misreads: a step 8%, a third or more 22%, octaves 1%). Where those timing errors start (the first token that differs; 102 bars): a note written as a rest
24%, the label's backup read as a note (the voice runs on past its switch) 20%, a printed rest dropped 12%, a length 7%. On our renders a length
leads (5 of 20). So even with every rest printed, OLiMPiC's music trips the reader on **where a voice is silent and where it hands over**: the same family
as the unprinted gaps (2026-11-25), which a hidden-rest data set did not fix. Taken together, for multi-voice bars on OLiMPiC's music against ours:
unprinted gaps about 10 of the 17.5 points; in the printed bars, tuplets the reader invents about 6 of 15 and rests and voice switches about 7.
Not yet known: why OLiMPiC's rests and switches are harder (its art-song textures, MuseScore's voice conventions such as a lower-staff voice on
the upper staff, `voice:5 staff:1`, seen once in the examples).

**Hidden gaps on the dev sets** (greedy readings of both arms, Voicing; `hidden_gaps/dev_*.edits.jsonl`): Polish -0.240 [-0.543, +0.062], Spec 5 -0.122
[-0.431, +0.186], pooled -0.163 [-0.393, +0.065]. Not adopted (the interval reaches zero), in line with OLiMPiC. Spec 5's voice edits move (voices added
-165, notes dropped -171, notes added +174): voices change but do not get better on balance.

**The invented tuplets come from the hidden-tuplet tuning** (`arc_pairs/invented_tuplets.py`; l_system_100k, the model before it, read on the same Verovio
renders of OLiMPiC's music): all-printed bars in which the reader writes more tuplet ratios than the label, multi-voice / one-voice: dpo_control
7.7 / 8.6%, l_system 0.3 / 1.6% (on our own two-voice renders dpo_control 1.7 / 1.5%). Bars wrong: dpo_control 23.6 / 10.8%, l_system 17.7 / 4.8%;
all multi-voice bars right in their voices 67.9% against 73.6% [68.2, 78.9]. **dpo_control's tuning on hidden-number tuplets makes it read plain
groups as hidden triplets in music like OLiMPiC's art songs**: about 6 points of multi-voice bars and as many of one-voice bars, on both kinds alike, so a
tuplet cost, not a voice cost. It was chosen for what it gains on Polish and Spec 5 (hidden tuplets); the trade is music-dependent. What to weigh:
how often such music is in what the reader will meet, and whether a reader can keep the hidden-tuplet gain without the false triplets (the best
recipe already refers dpo_control's reading against the l_system readers, which may hide part of this cost on the dev sets).

**On scans too** (the same comparison, OLiMPiC scans): tuplets added in all-printed bars, multi-voice / one-voice, dpo_control 6.8 / 8.1%, l_system 0.7 / 1.3%;
multi-voice bars right in their voices 62.3% against 67.3% [61.9, 72.2]. The hidden-tuplet tuning's cost holds on real print.

### 2026-11-26 (night): assembly by search, from perfect symbols (the user's test bed)

`runs/analysis_2026-11-26/assembly/` (`drawn.py`, `render_x.py`, `assemble.py`). OLiMPiC dev's 1,413 systems drawn by Verovio as training crops are;
the assembler is given only what is drawn: each chord's and rest's x (Verovio's layout, `seq.note_x.head_x`), pitches, drawn length (type, dots, a
tuplet's ratio only where its number is printed), stem, beam group, rest height; no voices, no onsets, nothing undrawn (hidden rests, forwards). Truth:
voices and onsets from the same MusicXML; scored as Voicing ranks them (each staff's voices by order; ours upper first).

Rules (first version, no learning): **times first, then voices.** Events of both staves grouped into columns by x; a column's time is where the earliest
event still sounding ends; a staff whose events never share an x is one voice laid end to end; otherwise voices are seated in time order (an event takes a
voice that has ended by its onset, preferring its beam group, then its stem). Where two neighbouring columns are within 0.02 of the width (one moment
possibly drawn apart), both groupings are tried and the one whose voices fit the bar best is kept.

| bars (with every drawn head placed; 671 bars with a drawn head unplaced left out) | right in their voices | right, any voice |
|---|---|---|
| one-voice, no hidden tuplet (2,965) | **100.0%** | 100.0% |
| multi-voice, no hidden tuplet (1,587) | **70.1%** | 81.6% |
| with a hidden tuplet (154) | 0% (not tried yet) | |

For reference, the end-to-end reader on the same renders: 67.9% of multi-voice bars right in their voices (all bars, tuplets included).

What the first versions showed:
- A stem says nothing about the voice of a one-voice staff (a voice turns its stems with the pitch): splitting by stem first cost one-voice bars 28 points.
- Given columns grouped right, the time rule is right in 98.8% of multi-voice bars; the drawn lengths are always the true ones. **The bottleneck is
  which notes stand together**: 19% of multi-voice bars have a same-moment pair drawn apart (an accidental pushing a head, a rest beside a long note;
  4.3% of same-onset pairs lie more than 0.003 of the width apart, while different-onset pairs almost never come that close), and no single tolerance
  separates them. Taking x from the notehead glyph rather than the first glyph changed nothing: the offsets are Verovio's layout.
- Unprinted gaps: 50% right (412 bars) against 75% for all-printed bars (1,175).

Next for the test bed: x as soft evidence weighed against durations (a joint search over grouping and voices, not a tolerance); hidden-rest hypotheses
where a voice enters late; tuplet hypotheses where a voice overfills; the 671 unplaced bars (a head Verovio drew that `head_x` did not match).

**A learned grouping model** (the user's direction, 2026-11-26: context and attention for which notes sound together; `assembly/grouping_data.py`,
`grouping_model.py`, `assemble_model3.py`). A transformer encoder (4 layers, width 128) over all drawn events of a bar, both staves (x, gaps to the
neighbours, staff, rest, drawn length, dots, printed tuplet, chord size, pitch range, accidentals, stem, beam, bar length); heads: for every pair
P(same moment) and P(same voice), for every event its onset (classes of 1/24 quarter). Trained on OLiMPiC's training systems drawn by Verovio (15,014
systems, 52,077 bars, songs disjoint from dev; 16 epochs, a few minutes on the local GPU).

Grouping alone (dev, bars whose grouping is exact): x within 0.003 of the width 90.8% (multi-voice 80.9%); the model **98.5% (multi-voice 96.9%)**.
Through the assembler (columns from the model; times from the rule where every staff is one voice not overfilling the bar and the model sees one voice,
else from the onset head; voices by seating guided by P(same voice)):

| dev bars | rules only (night's first version) | with the model | the reader, same renders |
|---|---|---|---|
| one-voice, no hidden tuplet (2,964) | 100.0% | 98.8% | |
| **multi-voice, no hidden tuplet (1,587)** | 70.1% (any voice 81.6%) | **79.4% (any voice 91.4%)** | 67.9% (all bars) |
| one-voice / multi-voice with a hidden tuplet (114 / 40) | 0% | 34.2% / 37.5% | |

Of the multi-voice bars still wrong (seating version of the same day): times 8.4%, notes grouped into other voices 8.8%, voices right but in another order
than MuseScore's numbering 5.4% (a convention the scorer charges). From perfect symbols, the assembly already beats the end-to-end reader on multi-voice
bars by about 11 points. Next tonight: a larger model trained longer with jittered positions; noise on the symbols (how good a detector must be);
another engraver's layout (MuseScore's, from the same files).

**The grouping model, larger and trained on jittered positions** (`grouper3.pt`: 6 layers, width 192, 30 epochs; each bar's positions moved by
noise of 0, 0.0005, 0.001 or 0.002 of the width in training): grouping exact in 99.1% of dev bars (multi-voice 98.0%). Through the assembler, voices
ordered by first onset (MuseScore's numbering: of the multi-voice bars wrong only in voice order, ordering by first onset matches 77 of 95, by height 2):

| dev bars | rules only | first model | **larger, jittered** | the reader |
|---|---|---|---|---|
| multi-voice, no hidden tuplet (1,587) | 70.1% (81.6%) | 79.4% (91.4%) | **84.0% (any voice 95.3%)** | 67.9% |
| one-voice, no hidden tuplet (2,964) | 100% | 98.8% | **99.0%** | |
| with a hidden tuplet, multi / one-voice (40 / 114) | 0% | 37.5 / 34.2% | **50.0 / 48.2%** | |

Multi-voice bars still wrong (before the order rule): voices grouped otherwise 6.2%, times 4.7%, order 6.0%.

**Noise on the symbols** (`noise.py`; dev no-hidden-tuplet bars; multi-voice right in their voices, any voice in brackets; one-voice):

| noise | first model | larger, jittered |
|---|---|---|
| none | 79.4 (91.4) / 98.8 | 83.1 (95.3) / 99.0 |
| x moved, sd 0.0005 / 0.001 / 0.002 / 0.004 of the width | 74.4 / 74.7 / 73.4 / 64.0 | 78.0 / 78.3 / 77.7 / 73.0 |
| 1% / 3% of symbols dropped | 72.8 / 58.7 | 76.1 / 61.6 (one-voice 90.6 / 75.9) |
| 5% of stems flipped | 71.0 (90.7) | 77.6 (94.8) |
| x 0.001 + 1% dropped + 5% stems | 57.5 (80.1) | 63.5 (84.9) / 89.6 |

(A dropped symbol always costs its bar, its note then missing: those rows measure how many symbols a detector may miss.) What a detector must
deliver for the assembly to keep its lead over the reader: positions within about 0.2% of the system's width, under about 1% of symbols missed.

**Another engraver** (`musescore_x.py`: MuseScore's layout of the same files, notes only, so bars without rests): the Verovio-trained first model
groups MuseScore's layout as well as Verovio's (multi-voice bars grouped exactly 97.9% against 97.3%; one-voice 99.7 / 99.8%); full assembly lower
(72.7% against 79.3% of multi-voice bars), so the voice and time heads carry more of Verovio's layout than the grouping does.

**Two more checks** (same night). *Seating by search* over the model's pairwise voice probabilities (`assemble_model3.py --search`: a seating costs
-log P for pairs seated together and -log(1-P) for pairs apart, beam 16) does no better than the greedy seating (multi-voice 83.7% against 84.0%): the
voice errors are in the model's probabilities, not in how they are used. *Engravers on the same bars* (`engravers.py`; 709 multi-voice and 1,668
one-voice dev bars without rests, which both layouts place): the larger jittered model, trained on Verovio only, reads Verovio's layout 83.4% (any
voice 95.2%) / 99.4% and MuseScore's 81.0% (94.9%) / 99.2%: training on jittered positions made it nearly engraver-independent.
Running: the same model trained on two Verovio renderings of every training system (different random engraving options; `grouper4.pt`).

**The bar's rules in a search** (the user's idea: a voice cannot overfill the bar; it may underfill, since unprinted gaps are common). Of the larger model's
wrong bars, the share that breaks a rule (a voice overfilling, or two of its events overlapping): multi-voice 7.6% of bars (of 16.0% wrong), hidden-tuplet
bars 27-33%. `assemble_model3.py --checked`: each column's 3 likeliest onsets, the 16 likeliest rising timings, each seated and checked, the likeliest
that breaks no rule kept: multi-voice 84.0 to **84.4%** (any voice 95.3 to 95.8%), one-voice unchanged (99.0%), hidden-tuplet bars unchanged. Varying the
seating as well in the search reached 84.7% (96.2%) but cost one-voice bars 0.9 points (98.1%), and its plumbing was not worth keeping: reverted. The
rules catch the errors they can see, about half; but the timings and seatings the model offers rarely include the right one for those, so the gain is
under a point. The remaining errors are mostly consistent with the rules (a wrong but legal reading), the model's ranking of alternatives being the
limit. Hidden tuplets need ratio hypotheses (not tried).

**Two renderings of every training system** (`grouper4.pt`: the same model, 20 epochs on 104,154 bars: each training system drawn twice with different
random engraving options; jittered positions). Grouping exact 99.3% of dev bars (multi-voice 98.5%). Through the assembler (no checked search):
multi-voice, no hidden tuplet **84.9% (any voice 96.7%)**; one-voice 99.2%; hidden-tuplet bars multi / one 50.0 / 49.1%. Engravers on the same bars:
Verovio 83.9% (96.3%), **MuseScore 82.2% (96.1%)**. Noise: positions moved by 0.001 of the width 78.1% (94.2%), by 0.004 73.4% (86.5%); 5% of stems
flipped 79.5% (96.2%). The second rendering adds about a point everywhere and closes most of the gap between engravers (1.7 points from 2.4).

**Where the night leaves the assembly test bed** (OLiMPiC dev, Verovio renders, perfect symbols): one-voice bars 99%, multi-voice bars 85% in their
voices and 97% in any voice, against the end-to-end reader's 68% on the same renders. What is left: voices grouped otherwise and the order of voices
(most of the 12 points between any voice and their voices), hidden tuplets (about half right), and a detector to supply the symbols (positions within
about 0.1-0.2% of the system's width, under 1% of symbols missed, keep most of the lead).

**Beam-group features** (`grouper5.pt`: the same model with three more features per event: its beam group's size, its place in the group, whether the
group's drawn lengths are all equal; trained the same way): multi-voice, no hidden tuplet **86.1% (any voice 97.5%)**; one-voice **99.9%**; hidden-tuplet
bars multi / one **52.5 / 53.5%** (from 50.0 / 49.1); engravers on the same bars Verovio 85.0% (97.9%), MuseScore 84.2% (97.5%). Running: a rank head
(each event's voice's place among its staff's voices as the file numbers them) to order voices, in place of "first to start, then higher".

**A rank head for voice order** (`grouper6.pt`: the beam-group model plus a head giving each event's voice's place among its staff's voices, as the file
numbers them; voices ordered by the mean expected place of their events). Same model, ordered by the rank head against "first to start, then higher":
all dev multi-voice, no hidden tuplet 86.3 against 85.4%; with a hidden tuplet 65.0 against 52.5% (one-voice 57.0%); the same bars on Verovio's layout
89.1 against 85.6%, on MuseScore's 82.5 against 82.7%. The rank head learns the numbering on the layout it was trained on and is neutral on another.
Against the beam-group model the run itself grouped slightly worse (multi-voice bars grouped exactly 97.5 against 98.4%; any voice 96.8 against 97.5%):
whether that is the head or the run is being checked with a second seed of the same model.

**The rank-head model's second seed** (`grouper6_s1.pt`, the same data and settings, seed 1): grouping exact 99.5% (multi-voice 98.8%; seed 0 97.5%);
multi-voice, no hidden tuplet **88.0% (any voice 98.2%)** (seed 0 86.3%, 96.8%); hidden-tuplet bars multi / one 62.5 / 53.5% (seed 0 65.0 / 57.0%);
one-voice 99.8%; same bars Verovio 90.1%, MuseScore 83.4% (seed 0 89.1 / 82.5%). Seeds differ by about 1.5 points on multi-voice bars, so the
differences between tonight's model variants (about a point each) are within run-to-run spread; the rank head's own effect, measured within one model
(above), stands. Best tonight: multi-voice 86-88%, one-voice 99.8%, hidden-tuplet bars 53-65%; the end-to-end reader 67.9% on the same renders.

**Hidden-tuplet bars, the time rule's mistake** (`grouper6_s1.pt`). Of the hidden-tuplet bars still wrong: 21% used the time rule where it does not
hold (a voice whose hidden triplets do not overfill the bar looks like plain notes laid end to end), 21% had a later onset wrong in the model's own
timing (the early triplet notes exact, one later note a beat off), the rest nearly all right. The rule is now used only where the model finds its
timing about as likely as the model's own best (`rule_agrees`, within 8 of summed log-probability; margins 1 to 8 alike): one-voice hidden-tuplet
bars **53.5 to 63.2%**, plain one-voice 99.7 to 99.6% (3 bars), multi-voice unchanged (88.0%; hidden-tuplet 62.5%).

**Timings explained by durations** (`explained_timing`, default bonus 6): a beam over rising timings (each column's 3 likeliest onsets) with a bonus for
every column whose time is where an earlier event ends at its drawn length or two thirds of it (an unprinted triplet). With `grouper6_s1.pt`, bonus 0 /
1 / 3 / 6: multi-voice, no hidden tuplet 88.0 / 88.2 / 88.3 / **88.3%** (any voice 98.2 to 98.6%); hidden-tuplet multi 62.5 to **65.0%**, one-voice 63.2
to **66.7%**; plain one-voice 99.6 to **99.8%**. Small gains everywhere, none lost.

**Where the assembly test bed stands at the end of the night** (dev, Verovio renders of OLiMPiC's music, perfect symbols; `assemble_model3.py`
with `grouper6_s1.pt`): one-voice bars 99.8%; multi-voice bars **88.3% in their voices (98.6% any voice)**; bars with a hidden tuplet 65-67%. The
end-to-end reader on the same renders: 67.9% of multi-voice bars.

**MuseScore's layout in training too** (`grouper7.pt`: the rank-head model, seed 1, trained on the two Verovio renderings plus OLiMPiC's training files
in MuseScore's own layout, bars without rests, since MuseScore gives rests no position). Against `grouper6_s1.pt` (Verovio only, same seed), on the
same 709 multi-voice dev bars: **MuseScore's layout 90.0% against 84.3%** (any voice 99.3 against 98.9%), Verovio's 90.7 against 90.6%. On all dev
(Verovio): multi-voice 88.1% (any voice 98.5%), hidden-tuplet bars multi / one **67.5 / 74.6%** (from 65.0 / 66.7), one-voice 99.8%. A second engraver
in training closes the engraver gap without cost to the first: the more layouts it learns, the less it depends on one.

**Hidden-tuplet bars repeated in training** (`grouper8.pt`: `grouper7.pt`'s set-up with the 3,069 training bars that hold a hidden tuplet four times
each): hidden-tuplet bars multi / one-voice 72.5 / 70.2% (`grouper7` 67.5 / 74.6%: 40 and 114 bars, so a few bars either way); multi-voice, no hidden
tuplet 88.2% (88.1%); one-voice 99.7% (99.8%); engravers on the same bars 90.4 / 90.4% (90.7 / 90.0%). No clear change: within the spread between seeds
and the few hidden-tuplet bars dev holds. Not adopted; `grouper7.pt` stays the best.

**Other music: spec 4's two-voice renders** (unseen PDMX scores; `assembly/pdmx_test.py`: labels turned into MusicXML by the page assembly's own
delinearizer, drawn by Verovio for positions; 1,437 systems). `grouper7.pt` was trained on OLiMPiC's music only. Multi-voice bars, no hidden tuplet (2,824):
rules only 60.0% in their voices (any voice 85.9%); **the assembler 80.0% (any voice 95.6%)**; the end-to-end reader on these renders (2026-11-25,
counted the same way though over its own bars) 85.7% (90.9%). One-voice bars: rules 99.9%, the assembler 98.4%. Of the assembler's multi-voice bars:
times or notes wrong 4.4%, voices grouped otherwise 8.6%, voices right in another order 7.0%. **It reads time better than the reader on music it has
not seen (95.6 against 90.9% any voice), and voices worse**: part ordering (PDMX labels number voices by their own convention, which the model
did not learn), part grouping. Training on PDMX music too (renders with positions are cheap to make) is the obvious next step.

**PDMX music in training too** (`grouper9.pt`: `grouper7.pt`'s data plus 15,000 PDMX training systems, 52,872 bars, delinearized and drawn by Verovio with
positions; `pdmx_render_many.py`; seed 1). The PDMX two-voice test (unseen scores): multi-voice **89.2% in their voices (any voice 97.9%)**, from 80.0%
(95.6%), against the end-to-end reader's 85.7% (90.9%); one-voice 99.6% (98.4%). OLiMPiC dev, no cost: multi-voice **89.2% (98.6%)** (88.1%), hidden-tuplet
bars multi / one 82.5 / 67.5% (67.5 / 74.6%: 40 and 114 bars), one-voice 99.9%; engravers on the same bars Verovio 90.4%, MuseScore 89.6%.

**The night's result** (perfect symbols): one assembler, trained on OLiMPiC and PDMX music and two engravers' layouts, gets **89% of multi-voice bars
right in their voices on both kinds of music** (OLiMPiC 89.2%, PDMX 89.2%), 98-99% right in any voice, and 99.6-99.9% of one-voice bars. The end-to-end
reader on the same renders: 67.9% (OLiMPiC), 85.7% (PDMX). Best model `grouper9.pt` with `assemble_model3.py` (defaults: the time rule only where the
model agrees, timings explained by durations, voices seated by the model's voice odds and ordered by its rank head).

**Hidden triplets as a rule: why it fails** (2026-11-26, `assembly/tuplet_hypothesis.py`). On dev's 171 hidden-tuplet bars the beams are clean: 760 of
773 beam groups holding hidden-triplet notes are wholly triplet notes of one length (430 of 3, 169 of 2, 133 of 6). Rule "where a voice overfills,
read the fewest beam groups of 3/6/2 equal notes as triplets", on the true voices: 86 of 244 voices right (48 of 171 bars). The rest: 88 voices do
not overfill as drawn, because the same voice also has an unprinted gap (its true length is short of the bar), so the two hidden things cancel;
66 have a rest inside the triplet (beamed pair plus a rest; the rule only took beamed notes). Nor is the beam pattern alone certain: in OLiMPiC's
training files in x/4 and x/2 meters, of beam groups of 3 equal notes 806 are hidden triplets and 553 plain (off-beat eighths, sixteenths after a
rest); of groups of 6, 80 and 188. A triplet is decided by where the group sits against the beat, which is the timing being solved for: hypotheses
scored by the model (as `explained_timing` does with its two-thirds ends), not a rule.

**One-voice hidden-tuplet failures, root causes** (`grouper9.pt`, `assembly/one_voice_tuplets.py`; 114 dev bars, 77 right, 37 wrong). **A test-bed
bug first:** OLiMPiC's system files carry no time signature after a piece's first system (1,248 of dev's 1,413 systems) and `drawn.py` then assumes
4/4; in 3,281 of the 4,752 bars of those systems the music does not fill a 4/4 bar. The truth scored against is unaffected; the bar length the
assembler is given (the time rule, the overfill trigger, the model's bar-length feature) is wrong in most of dev, and in training too. The 37:
- 22: the bar length given is wrong (songs in 2/4 and others told 4/4; e.g. 6801790, 12 of 12 bars wrong);
- 14: a whole bar of continuous triplet eighths on both staves (12 notes in beamed threes, one song, 6474359), read as plain eighths running to
  5 1/2 beats in a 4-beat bar. The bug makes this unlearnable: in OLiMPiC's training files, a staff of beamed threes that overfills a supposed
  4-beat bar is hidden triplets 371 times and plain (a 12/8 or 6/4 bar given 4/4) 344 times;
- 1: a model slip (a quarter after nine triplets placed at 10/3 instead of 3; the truth in its top 3).
The rule check of the evening (`tuplet_hypothesis.py`: "88 voices do not overfill because of an unprinted gap") used the same bar lengths and
is suspect for the same reason. Fix: carry the time signature from the song's earlier systems (a reader of the page sees it at the piece's
start), rebuild training and dev features, retrain, and rerun every test-bed number.

**The meter fix** (2026-11-26 morning). `drawn.py` now starts each system in the meter in force (`meter_at_start`): OLiMPiC systems take the
last time signature of the song's earlier systems; PDMX systems a `<stem>.meter` file written by `pdmx_meters.py` (the first bar's time signature,
else what the bars before the first one add up to; not `seq.meter.bar_of`, which takes the first time signature anywhere in the label). Bars whose
music fills the bar: OLiMPiC dev 98.6% (from 38%), PDMX test 98.7% (from 72%), PDMX train 98.0% (from 74%); the rest are pickups, bars split at
repeats, MuseScore's rounding of tuplet durations (17 bars short by 1/160 of a beat) and irregular bars. Systems still given 4/4: 15 of dev's 1,413
(printed in every report). **Every test-bed number above this entry was measured with wrong bar lengths in most of dev and of training.**
- Rules only, right bar lengths: multi-voice 73.5% (from 70.1%), one-voice 100%.
- `grouper9.pt` (trained on wrong lengths) given right ones: no change (one-voice hidden-tuplet bars 67.5%): it had learned to ignore the length.
- **`grouper10.pt`** (features rebuilt with right meters, `rebuild_meters.sh`, else as grouper9): OLiMPiC multi-voice 89.5% (any voice 99.2%),
  hidden-tuplet bars multi / one **87.5 / 87.7%** (from 82.5 / 67.5%), one-voice 99.8%; PDMX multi-voice 89.1% (98.1%); same 709 bars Verovio 91.8%,
  MuseScore 89.7%. Grouping exact 99.7% of bars (multi-voice 99.3%).

**Counting, done right.** The earlier bar check (`--checked`, `breaks_a_rule`, since removed) measured notes at their drawn length, so hidden triplets (drawn
eighths a third of a beat apart) looked like overlaps: the right answers were rejected (no gain, again, with right lengths). A check that a voice
tiles the bar (each moment lasts its drawn length or two thirds of it, the last ending at the bar line; `--tiled`) gained 2 bars only: in all 12
one-voice hidden-tuplet failures left, the truth tiles and the columns are right, but at some moment the true onset is not among the model's
3 likeliest, so the search never offers it. **`counted_timing`** (now the default; `--no-counted` turns it off): where the model sees every staff
as one voice, code builds the times by counting (a column starts where its staves' previous moments end; each moment lasts its drawn length or two
thirds of it; every staff must end at the bar line) and the onset head only ranks the timings that count out; none count out (an unprinted gap,
another tuplet) and the model's own times stand. With `grouper10.pt`: **one-voice hidden-tuplet bars 114 of 114 (100%)**, from 87.7%; plain
one-voice 99.9%; multi-voice 89.4% and hidden-tuplet multi-voice 87.5% (unchanged; it applies to one-voice staves only); PDMX unchanged (89.1%);
engravers 91.7 / 89.7%. The model proposes, code counts.

**One-voice pickups and irregular bars** (`grouper10.pt`, counted timings). Of 66 one-voice bars whose music does not fill the bar (OLiMPiC dev
49, PDMX test 17), 57 were already right: counting finds no timing, and the model's own times place pickups correctly. The 9 wrong: 6 have
staves ending at different times (OLiMPiC 6218728, a cadenza-like bar, 12 against 8 beats; 5 PDMX bars with one staff overfull, 4 1/4 to 5
beats against 4: errors in the scores); OLiMPiC 6218737, a 6 1/2-beat cadenza with an unprinted gap in the left hand; PDMX 006425 s3, where
`pdmx_meters.py`'s estimate took a 1 1/2-beat first-bar fragment for the meter (the true timing was among the candidates; given 1 1/2 beats, the
model preferred triplets). Accepting counted timings whose staves end together, short of the bar or past it, recovered none: reverted.

**A simulated probabilistic detector, durations only** (`assembly/detector_sim.py`, `grouper10.pt`, OLiMPiC dev). Each drawn note or rest is
read with a calibrated confidence (Beta, mean 1 - rate; right with that probability); the alternative is a plausible confusion (half, double, a dot
added or lost). Locked-in: the top choice is fact. Lattice (`--lattice`): the counting search branches over both readings, adding the detector's
log-probability to the model's. Counting now runs before the time rule (the rule accepted underfilling misreads before the lattice was asked;
clean results unchanged). One-voice bars, no hidden tuplet (clean 99.9%):

| durations misread | locked-in | lattice, rule first | **lattice, counting first** | share of the loss recovered |
|---|---|---|---|---|
| 2% | 95.5% | 97.1% | **98.4%** | 66% |
| 5% | 89.9% | 94.0% | **96.4%** | 65% |
| 10% | 81.4% | 88.5% | **91.8%** | 56% |

One-voice hidden-tuplet bars: 89.5 to 87.7% at 2%, 78.1 to 77.2% at 5%, 65.8 to 76.3% at 10% (a misread length and an unprinted triplet can
explain the same bar). Multi-voice bars unchanged at every rate: counting does not reach multi-voice staves yet. Not yet tried: the model given
the detector's confidences as features and trained on noisy symbols; misses, spurious symbols, pitch.

**The simulated detector's existence noise** (`detector_sim.with_existence_noise`, `grouper10.pt`, OLiMPiC dev). A share `rate` of true symbols
is faint (P(exists) uniform in 0.1-0.9), and as many spurious single notes or rests (a common length, in a gap between two drawn neighbours) are
added with P(exists) in the same range. Locked-in: the detector's threshold (0.5) decides. Lattice: in counting, each doubtful event (below 0.95)
is there or not, scored log p or log(1 - p), up to 3 branching per moment; whether a staff is one voice is judged on the confident events only (a
spurious event made the model see two voices in 96 of the 140 bars the first version lost at 2%); where counting cannot run, the bar is read
again without the events below 0.5 (the first version let the model see them, and multi-voice bars fell below locked-in). Clean unchanged.

| faint + spurious | one-voice, locked-in | **one-voice, lattice** | loss recovered | one-voice hidden-tuplet, locked / lattice | multi-voice, locked / lattice |
|---|---|---|---|---|---|
| 2% | 86.4% | **97.5%** | 82% | 75.4 / **91.2%** | 74.0 / 74.0% |
| 5% | 71.2% | **95.1%** | 86% | 50.9 / **86.8%** | 57.5 / 57.7% |
| 10% | 53.9% | **89.6%** | 78% | 25.4 / **76.3%** | 38.2 / 38.4% |

Existence errors cost far more than misread durations (2% of symbols faint or spurious: one-voice 86.4% locked-in, against 95.5% for 2% of
durations misread), and counting with keep-or-drop recovers most of it in one-voice staves. Multi-voice staves get nothing yet: counting per
voice after seating is the next step for them, and the detector's P(exists) as a model feature (trained on noisy symbols) the one after.

**Counting in each voice** (`counting_lanes`, now the default; `--no-count-voices` turns it off). Where a staff holds more than one voice,
counting runs over voices (the model's same-voice groups among the confident events; a doubtful event joins the group it most likely shares
a voice with): each voice's moments must tile the bar, and a column shared by voices starts where all of their previous moments end. Clean:
OLiMPiC multi-voice 89.4% (unchanged), PDMX 89.2% (89.1%). It now covers 1,022 of 1,627 multi-voice dev bars: where every voice fills the bar,
954 of 986 right (96.8%); the 605 it cannot count are nearly all bars where a voice has an unprinted gap (483 of 592 right, 81.6%, on the
model's own times). Under the simulated detector: existence noise 5%, multi-voice **57.7 to 73.0%** (hidden-tuplet multi-voice 45 to 80%);
duration noise 5%, 82.4 to 82.9%. **Gaps allowed in counting** (`--gap-penalty`: a voice's moment may start after its previous one ends, or a
voice end early, at a fixed cost per gap; the column may then also start at the onset head's 3 likeliest times): penalties 2, 5, 10 leave
multi-voice at 89.4% and cost one-voice hidden-tuplet bars (100% to 89.5-96.5%: gapped readings crowd triplet ones out of the beam). Off.

**The grouping model trained on noisy symbols** (`grouper11.pt`: grouper10's data with the simulated detector applied per bar at 0, 2, 5 or 10%
existence and duration noise, `grouping_data.py --noise`; P(exists) as a 22nd input feature, `FEATURES` now only grows at its end and
`load_grouper` reads a checkpoint's own width; spurious events get no targets; seed 1, else as grouper10). Both with the lattice and the
current defaults (counting in each voice), OLiMPiC dev, bars without a hidden tuplet, in their voices:

| | one-voice, grouper10 | **one-voice, grouper11** | multi-voice, grouper10 | **multi-voice, grouper11** |
|---|---|---|---|---|
| clean | 99.9% | 99.8% | 89.4% | 89.0% |
| existence noise 2% | 97.5% | **99.7%** | 82.1% | 82.4% |
| existence noise 5% | 95.1% | **99.6%** | 73.0% | 75.6% |
| existence noise 10% | 89.6% | **98.9%** | 61.0% | 67.2% |
| durations misread 5% | 96.4% | **99.5%** | 82.9% | **88.3%** |
| durations misread 10% | 91.8% | **99.0%** | 76.8% | **86.2%** |

Hidden-tuplet bars, multi / one-voice: clean 87.5 / 100% for both; existence 5% 80.0 / 86.8 to 85.0 / 96.5%; durations 5% 80.0 / 77.2 to 85.0 /
90.4%; existence 10% 67.5 / 76.3 to 80.0 / 93.0%. PDMX clean 88.9% multi-voice (grouper10 89.2%), one-voice 99.7%. **Caveat: grouper11 is tested
with the simulator it was trained on**, so these are an upper bound for a real detector, whose mistakes will look different; the clean cost
(0.4 points multi-voice) is within the seed spread. Multi-voice under existence noise is what remains weak (67% at 10%): a spurious or faint
event in a staff with voice gaps, where counting cannot run.

**The segmenter pipeline** (from 2026-11-26): the symbol detector, the bridge from detections to the assembler, and their end-to-end results are in SEGMENTER.md; the entries below are the multi-voice ones of that work.

**A leak in the test bed: file order gave away voice order** (found through the detector bridge's oracle check, `detected_bars.py --oracle`:
the true instances fed through the bridge, one-voice 99.0% against 100%, multi-voice in their voices 61.5% against 96.2% on 30 systems, every
note and time right). The assembler's events came in file order (voice 1, then voice 2, then staff 2), `features` sorts by x and keeps that
order among events at one x, and the gap features differ for the first of them: the model read voice order off it, which no image gives.
With each bar's events shuffled (`assemble_model3.py` now shuffles by default; `--file-order` gives the old numbers), OLiMPiC dev, perfect
symbols: multi-voice, no hidden tuplet, in their voices **89.4 to 69.9%** (grouper10), **88.7 to 71.6%** (grouper11); any voice unchanged
(98.3, 98.2%); one-voice 99.7-99.8%; hidden-tuplet bars multi 75.0-77.5%, one-voice 98.2-99.1%. **Every multi-voice "in their voices" number
above this entry was measured with the leak** (about 20 points); "any voice" and one-voice numbers stand. The honest multi-voice figure,
about 70-72%, is level with the end-to-end reader's 67.9% on the same renders. ("Any voice", `assemble.plain`, compares each staff's notes
and times with voices ignored altogether: it never measured voice grouping. A third measure now does: `assemble.unordered`, each staff's
voices as sets, whatever their order. grouper11, shuffled, voices ordered stems-up-first then higher (`--order-by-stems`; OLiMPiC's first
voice is the stem-up one in 94% of two-voice staves, the higher in 93%): multi-voice notes and times right 98.2%, **voices right up to order
84.6%**, in their voices 77.3% (rank head 71.6%); with the leak, 98.7 / 92.6 / 89.0%: file order leaked voice membership too. Timing is
solved; grouping notes into voices loses about 14 points and ordering them about 7.) Retraining with the leak removed from training as well (`shuffled_train.sh`: grouper11's recipe with each
bar's events in a seeded random order; `grouper12.pt`).

**grouper12: trained without the leak** (`shuffled_train.sh`: grouper11's recipe, each training bar's events in a seeded random order).
Scored shuffled (the default now), OLiMPiC dev, multi-voice no hidden tuplet: in their voices **87.0%** (grouper11 71.6%), voices right up
to order **93.8%**, notes and times 98.7%; hidden-tuplet multi 82.5 / 92.5 / 100%; one-voice 99.8%, one-voice hidden-tuplet 99.1%. PDMX:
multi-voice 85.7 / 93.9 / 97.9% (grouper11 shuffled 73.0 / 87.4 / 97.7%), one-voice 99.7%. Under the simulated detector (lattice): existence
5% multi 72.7 / 79.2 / 83.4%, one-voice 99.5%; durations 5% multi 85.5%, one-voice 99.4%, one-voice hidden-tuplet 89.5%. So the leak mostly
hurt by teaching the models to lean on it: trained without it, the model reads voices from what is drawn, and the honest multi-voice
figure is about 87% in order, 94% up to order (multi-voice is parked as its own project; single voice first).

### 2026-12-01: is the shared-beam figure learnable by a short fine-tune? (Solution Review Q13)

The Solution Review "beam shared with another voice or hand" asked Q13: can a short fine-tune learn the figure, and
how much data does it need? A revised builder, `seq.shared_beams` (`build_seq_dataset.py --shared-beams`), replaces
interlocking v3. It has two forms:
- **across** (75% of systems): one voice's odd 16ths move to the other staff under one beam, Op. 53's look.
- **same staff**: the run is split between two voices of one staff, both running to the barline, Czerny's look.

Every all-16th group is labelled with both beam levels. The sets are `{pdmx,beams,round,marks}_shared_beams` (scores
1-8,000 of render_scores.txt) and `*_shared_beams_b` (scores 8,001-16,000). That gives 10,565 training crops. The
crops of scores 7,600-8,000 are held out, and 200 of them are tested (303 figure bars, 557 other bars).

The recipe follows the review's design. The fine-tune starts from dpo_control and runs 1,500 steps of cross-entropy at
1e-5, batch 8. Each batch holds 2 figure crops, 2 of dpo_control's hidden-group crops, and 4 crops from (l)'s
rendered sets (no real scans). Code: `runs/analysis_2026-11-30/q13_shared_beams/` (`figure_ft.py`, `figure_eval.py`,
`pilot.sh`, `cause_bars.py`).

Crop measures are greedy:

| Figure crops | Figure bars right | Figure-bar SER | Other bars right | Other-bar SER | OLiMPiC dev SER |
| --- | --- | --- | --- | --- | --- |
| 0 (dpo_control) | 4.0% | 45.4% | 72.4% | 7.1% | 8.54% |
| 500 | 26.7% | 19.0% | 75.0% | 9.6% | 8.62% |
| 2,000 | 26.1% | 18.1% | 75.9% | 6.9% | 9.01% |
| 6,000 | 25.1% | 20.8% | 75.0% | 9.0% | 8.56% |

The cause's three Spec 5 pages were read at beam 4 and scored by OMR-NED (Voicing, whole page, print fixes). Each
cell is whole page / the cause's bars:

| Figure crops | Op. 53 p017 | Czerny p046 | Op. 102 p005 | 7 bars |
| --- | --- | --- | --- | --- |
| 0 | 624 / 162 | 1,314 / 61 | 95 / 33 | 256 |
| 500 | 737 / 152 | 706 / 50 | 99 / 47 | 249 |
| 2,000 | 731 / 156 | 813 / 30 | 95 / 33 | 219 |
| 6,000 | 794 / 177 | 843 / 34 | 99 / 32 | 243 |

What this shows:
- **Renders:** the figure is learnable from about 500 crops, and the curve is flat after that.
- **Czerny p046 (same staff):** the figure transfers to the scan.
- **Op. 53 p017 (across):** it does not transfer, and the page gets worse. On its second system the 2,000-crop model
  drops the D#4s that dpo_control keeps. This fits Q11: Op. 53's gap is visual, and these renders do not look like
  that scan.

Caveats: one seed per size, three dev pages read once each, and about 5 renders checked by eye, not 20. The two dev
sets were not read, so the adoption rule is untested. About 90 GPU minutes were used.

### 2026-12-02: what about the scan defeats Op. 53's cross-staff figure? (Solution Review Q14)

The question, from the Solution Review "beam shared with another voice or hand", approved by the user on 2026-12-01:
dpo_control reads Op. 53 p017's cross-staff figure on clean renders (Q11) but drops the other hand's notes on the
scan, and Q13's figure fine-tunes did not help. Why? It was answered with the root-cause recipe. Op. 102 p005 bar 20,
in the same group, was checked too.

**Result.**
- **Op. 102 p005 bar 20 is a crop cause, already fixed.** The old emptiest-row crop cut the low beam of the bass
  run. There, at crop height 2.06, the run was read as eighths. Under the learned crop E it is read as 16ths with
  both beam levels, at both heights, greedy and beam 4. On the full page under E the bar has 0 beam units (4 before).
- **Op. 53 p017's crop is unchanged by E** (identical rows on all six systems), so the crop is not its cause.
- **No single feature restores Op. 53's figure.** Nineteen edits of system 1 were tried on the real page:
  - texture: paper whitened, binarized;
  - beams: opened, filled black;
  - stems under the beams removed; the left hand's own notes removed;
  - the staff gap moved; slurs and dynamics removed;
  - one bar alone; crop edges moved.

  None brings the cross notes back inside the beam. Bar 6 never comes back, in any edit. The texture edits bring
  the D#4s back only as a separate voice at the wrong onsets.
- **The teacher-forced score points elsewhere.** The score is the summed log p of gold's 20 cross notes, in the
  reader's one-voice form: the scan −45 (height 2.06) and −37 (tight), a clean render −3.
  - Stretching the scan 1.7x sideways gives −25 and −28.
  - The occlusion map: hiding the fused beam, and the chord heads sitting on it, raises a bar's score by +5 to +7.
    Nothing above the chords or on the bass staff moves it by more than 1.3.
- **The scan is far denser than any render.** It prints 0.95 onsets per interline of width. Verovio draws the same
  bars at 0.64-0.69 even at its tightest spacing, and 0.2% of training's rendered crops are as dense.
- **Synthetic reproduction.** Op. 53's bars were written from gold in form B and drawn by training's renderer: 64
  renders. dpo_control keeps 95% of the cross notes inside the beam on bars 6-10 of the clean renders.
  - Under fused beams plus scan-toned paper and ink, with white padding (algorithmic; the figures are the crop's own
    statistics), it keeps 30%, while the other notes stay at 89%. The failure is the same: the cross note gives way
    to the right hand's chord run.
  - Neither part alone reproduces it: fused beams 96%, scan tone 75%.
- **Pilot: fails.**
  - Arm: dpo_control fine-tuned with Q13's recipe on 2,000 shared-beam figure renders under that look. No real scans.
  - Control: the matched ft_plain. Both arms were read greedy under crop E.
  - On the renders under the look, cross notes in beam rise from 33% (control) to 67% (arm).
  - On the scan: Op. 53 system 1 keeps 0 of 20 cross notes (control 6). The five cause bars are 150 units (control
    157, dpo_control 162), but the page is 697 (control 650).
  - Dev: Polish +0.509 [+0.204, +0.835], Spec 5 +0.369 [+0.122, +0.637], pooled +0.439 [+0.236, +0.656]. Not
    adopted.
  - Guardrail: Spec 5's "single beam read as two" fell from 108 to 31 units, while "two read as one" rose from 54 to
    77. Polish's other beam edits rose from 164 to 197.

**What it means.** The cross-hand figure's gap is visual and compound: the fused heavy beam under the chord heads,
scan-toned ink, and an engraving density no render reaches. A degradation that reproduces the failure on renders is
learned there and does not reach the scan. Recommendation for the review: live with the cross-hand figure (Option 6),
unless the user allows real scans with this figure in training. Czerny's same-staff figure keeps Q13's figure data.

**Caveats.**
- One seed.
- The edits were read on the CPU in fp32. Greedy reads of the real crop tip from small changes (2 against 8 cross
  notes at the two crop heights), so the teacher-forced score is the steadier measure.
- The renders use the dev page's own music. They were used as a probe only and never trained on.
- About 80 GPU minutes.

**Code.** All of it is in the scratchpad, `sr_beam_shared_q14/`:
- `probe.py`, `edits.py`, `rescore_edits.py`, `cross_notes.py`: the edits and their token scoring;
- `occlusion.py`: the teacher-forced score and the occlusion map;
- `op53_render.py`, `looks.py`, `synth.py`, `synth_tf.py`: the reproduction;
- `density.py`;
- `ft_look.py`, `gpu_b.sh`, `score_arm.sh`, `compare.py`, `beam_guard.py`: the pilot;
- `op102.py`.

Doc text waiting for transfer: `pending_docs/shared_beam_solution_review.md`.

### 2026-12-02: where the 866 rest units go (Problem Review, started WITHOUT the user's approval)

Spare-cycle work, not approved; review text waiting for transfer: `pending_docs/rests_problem_review.md`.

The glyph survey charged rests 866 OMR-NED units on the two dev sets: 168 on Polish and 698 on Spec 5, 5.7% of dev
cost. Every edit was given one cause by what the other side holds at the rest's place. The setup:
- dpo_control, beam 4, crop E, as stored;
- the headline scorer;
- each note's real onset added to the edit dump, since musicdiff's note offset is 0 under Voicing.

| Cause | Units | Share | Evidence |
|---|---|---|---|
| Whole-bar rest spelled by its length (kern 2.r against the reading's measure rest) | 160 | 18.5% | ablation: −162 units |
| Interlocking voices (Czerny p046, p049, p071; Op. 53 p017) | 180 | 20.8% | page-level; known |
| Rhythm misread around a rest (entry gaps, tuplets) | 153 | 17.7% | dump mechanism |
| Gold hides rests the print draws (Polish 069, 057, 047, 062) | 78 | 9.0% | by eye; ablation −85 |
| Cross-staff voice's rests written on the hand's staff | 76 | 8.8% | exact pairs; 2 bars by eye |
| Rest left undrawn (written `ryy`) in a voice the reader writes | 66 | 7.6% | dump; Heller p038 by eye |
| One rest for two voices, given to the other voice | 64 | 7.4% | 60 of 64: gold hides the second |
| Upbeat read as a bar of rests (Op. 45 p019) | 31 | 3.6% | one bar |
| One rest for two voices, written in both | 29 | 3.3% | 4 bars by eye |
| Rest added where the print draws none | 29 | 3.3% | 4 of 9 bars by eye |

**What it means for voices:**
- **Few rests are glyph misreads.** The reader-side rest cost is voice structure:
  - which staff a cross-staff voice's rests go on;
  - inner-voice rests written hidden where the print draws them;
  - a rest drawn once for two voices, written twice.
- **Interlocking textures** are a fifth of all rest cost.
- **Undrawn inner-voice rests** match this file's 2026-11-15 symptom list: 46% of what is lost on two-voice staves are
  rests.
- **Not tested:** no crop edits or label counts were made, and no GPU was used. A child review is proposed for
  3.5/3.6/3.9/3.10 (200 units).

**Gold and rules, proposed only:**
- **Polish 069:** the 2026-11-15 `hide_rest` overrides hide 32nd and 16th rests the print draws (bars 12-29).
- **Polish 057, 047, 062:** the move padding (`hidden_rest_like`) hides drawn rests.
- **Scorer:** a whole-bar rest rule.
- **Rule question:** who owns a shared rest.

Code: `rests_pr/` in the session scratchpad:
- `edits_with_onsets.py`, `bar_events.py`, `classify_rests.py`, `final_causes.py`: the attribution;
- `ablate.py`, `compare_ablation.py`: the ablations;
- `sheet.py`, `show_bar.py`, `figures.py`: the figures.

### 2026-12-02 19:40: the shared-beam figure sets added to the next full run's mix (Solution Review Option 7 / Q13)

The user approved Option 7's figure data for the next full training on 2026-12-02 (Solution Review "beam shared with
another voice or hand", https://claude.ai/artifact/EnGJcM5d8wrGHRZ4QpZJm1). The builder was already in train/
(`seq.shared_beams`, `build_seq_dataset.py --shared-beams`, `train/test_shared_beams.py`). This follows the
precedent of the three builders promoted the same day (MARKS.md, "2026-12-02 03:30").
- **Sets** (all 20,644 render scores, of which the builder takes 16,875; Q13's pilot styles and flags, tuplet
  numbers at the default), in `data/seq516g_data/seq2/`, with staff positions in both `staff_positions` and
  `staff_positions_v2` (no nulls). "_full" because the pilot's sets (scores 1-16,000) hold the plain names; they are untouched.

  | Set | Style | Crops |
  | --- | --- | --- |
  | `pdmx_shared_beams_full` | plain, 4 a score | 4,312 |
  | `beams_shared_beams_full` | thick beams, 2 | 2,892 |
  | `round_shared_beams_full` | thick beams, round heads, 2 | 2,866 |
  | `marks_shared_beams_full` | thick beams, marks, 2 | 2,605 |

  Together 12,675 crops, 3.9% of `train_seq.sh`'s mix at weight 1. With the five sets of 2026-12-02 03:30 (20,304)
  the next run's additions are 32,979 crops, 10.1% of the mix (325,475 crops counted by weight). About 42% of the
  crops hold a beam group on both staves (the across form, or a source's own cross-staff group); the rest are the
  same-staff form. One score timed out in three of the sets (`hung.txt`, the same PDMX file in each).
- **Mix:** `scripts/build_seq_data.sh` builds the four sets and their staff positions, and `scripts/train_seq.sh`
  trains on them, each at weight 1. No default of an existing set changed. A pod run through `staff_experiment.sh`
  takes them with `NW_EXPERIMENT_EXTRA_DATA="pdmx_shared_beams_full:train beams_shared_beams_full:train
  round_shared_beams_full:train marks_shared_beams_full:train"`.
- **Deterministic:** scores 1-400 rebuilt with 3 workers (the build used 28) gave the same files byte for byte, in
  all four sets. Against the pilot's sets (30 workers, 2026-11-30), scores 1-8,000 are identical except one crop of
  `marks` (score 4,173, s0): same label, image 2 px shorter. Today's builder draws it the same way at 1 to 6
  workers, so it is a change in the code since the pilot, not run-to-run noise.
- **By eye** (docs/TRAINING_DATA_CHECKS.md): 6 crops against their labels, each note's staff checked against the
  print. Across form, plain (3 groups of 4 crossing, both beam levels); across between two treble staves, plain;
  across under thick beams; same staff, plain (Czerny's look: stems apart, two beams each); same staff with round
  heads, the old voice's notes drawn flagged; same staff with marks (old-style quarter rests, a source quintuplet
  crossing the staves). Each label matched its print. Token counts per crop match the pilot's `pdmx` set; ties and
  slurs pair within 3.
- No code changed beyond the two scripts. GPU 0 minutes (CPU builds, 17 minutes).

### 2026-12-03 03:20: the reader's inner- and cross-staff-voice rests (Problem Review)
Child of the 866-rest review above. Doc: https://claude.ai/artifact/YPjfLefxC8vpNHyTirbJx9. Covers the parent's 3.5, 3.6,
3.9 and 3.10, 200 units (Polish 29, Spec 5 171). dpo_control beam 4, every reading on crop E (runs/crop_model/best.pt).
Root-cause recipe: real-crop white-out edits on 7 bars, occlusion maps on 2, Verovio synthetic sets with controls
(12 conditions x 16 seeds, clean and degraded), training label counts over 11 sources (4,000 systems each).
- **A, 90 units: a cross-staff voice's rests go to its home staff** (3.5's 76 plus 14 of 3.6). 82% of such rests in
  training sit on the voice's home staff (OLiMPiC 364 of 421). Op. 38 p005 b5: whiting the beat-1 bass chord makes
  the line treble voice 2 with rests right; moving the rests into the bass changes nothing (p(staff:2) 0.86 → 0.89);
  occlusion 0.79-0.93 everywhere. Synthetic: rests on the bass in 35/48 clean bars, control (busy bass) 0/48. High.
- **B, 30: an inner voice's printed rest read hidden when ink crowds it.** Heller Op. 47 p038 b6: rest moved off the
  slur → drawn (p 0.14 → 0.71). Synthetic slur through the rest: 12/48 bars wrong clean, 9/48 degraded; slur 1.6
  interlines away 0/48. Prior: OLiMPiC labels later voices' rests hidden/forward 35-67%. Medium.
- **C, 24: one printed rest written in both voices.** GrandStaff labels both layers' rests drawn in 95% of two-voice
  silences (837 of 878) while its Verovio images often merge them into one glyph (3 of 4 checked by eye). Synthetic:
  doubled in 42/48 clean, 45/48 degraded; control (both printed) 48/48 right. High on mechanism.
- **E, 23: rests that follow a dropped or merged voice** (symptom of the known dropped-voice cause). **D, 19: rest
  written where the print leaves silence blank**, root not reached (clean synthetic 0/48). **F, 4:** not probed.
- Gold and stray ink 10: Polish 051 pencilled rests (6, already ruled); proposals woodlandsketches p042 b19 and
  Polish 058 b18 (4). The 3.4 ruling moves none of these numbers.
- No child reviews. Next: GrandStaff merged-rest label fix (certain only when checked against a Verovio re-render);
  slur-near-rest augmentation for B; A follows the older cross-staff rest review's fix.
- GPU 35 minutes. Scratch: /tmp/claude-1000/-home-erikg-projects-noteworthy/4f812198-a044-467a-aa6f-b9c88d97d2e9/scratchpad/rest_voices_pr/. No repo code changed.

### 2026-12-03 04:20: notes sounding alone, which voice (Solution Review phase 2, cause 3.1)

Solution Review https://claude.ai/artifact/SpSy8T6wx83dcPqRYpJMtM; phase 1 approved by the user ~02:15. CPU only,
GPU 0 minutes. One gold throughout: Polish `gold_2026-11-23b/print`, Spec 5 `val_2026-11-22/gold`, print fixes as of
02:13 (before the rest gold changes). Stored readings on crop E (`read_dpo_control_beam4`, `b4_five.count_fill`).

- **By eye (Q1, Q8):** 33 candidate bars, 423 single-pass units (the Problem Review's 25 bars / 285 units inside).
  The print decides 10 bars: 3 for gold (65 units), 7 for the reading (117, gold errors). Of the 22 the print leaves open,
  the music decides 15 (gold 132 units, reading 48); 7 bars (58 units) are genuinely ambiguous. 1 bar is cause 3.2.
- **Signals (Q3):** our gold records no stems (0 on 18,064 Polish and 41,786 Spec 5 notes; kern could) and no rest
  heights; beams, slurs and ties exist on both sides. The open test built from them is wrong both ways (passes 8 of 22
  print-decided bars).
- **Scorer variants (Q4, Q5):** headline 3,219 / 12,364 units. 2.2 either voice -16 / -227 (pooled -0.054), but 121 of it
  is reader errors and 10 ambiguous; 2.4 -14 / -207; 2.3 convention rewrite +116 / +477 (+1,341 with --either-voices).
  Pairing-bug left in: 2.2's effect identical. 0 failed pages; cut spans counted (152 P / 96 V), 4 pages capped.
- **Habits (Q2, Q6):** no natural convention in gold (Polish 85% first sub-spine on open stretches, Czerny 51%) or in
  the labels (first voice 44-100% by source).
- **Q7:** previous model loses 294 to 2.2 against today's 243 (order holds); the Voicing number with the authors' bar
  matching moves by the same units; the authors' pooled default does not move.
- **Recommendation:** 2.1, live with it, plus 7 gold fixes read from the print (up to -117 Spec 5 units, -0.025 pooled);
  no scorer change. NEW option 2.6 (a reviewed list of open stretches) added in phase 2 for the 58 ambiguous units.
  The user's call. Loud: the Problem Review's scratch was missing and was rebuilt; 8 crops fell back to the whole system.
- No repo code changed. Scratch: /tmp/claude-1000/-home-erikg-projects-noteworthy/4f812198-a044-467a-aa6f-b9c88d97d2e9/scratchpad/lone_voice_sr/.

### 2026-12-03 04:40: voicing audit, one chord or two voices (Problem Review, voice numbering 3.2 + 3.4)

Problem Review https://claude.ai/artifact/6DCHehGUcjuhk89eRUtziJ (child of "voice numbering the print leaves open").
CPU only, GPU 0 minutes. One gold: Polish `gold_2026-11-23b/print`, Spec 5 `val_2026-11-22/gold`, print fixes as of
02:13 (before the rest gold changes). Stored readings on crop E. Reused the lone-notes SR's rescoring (`lone_voice_sr/out`).

- **Set on today's gold:** regrouping class 77 bars / 713 units single (75 / 708 voting). Cause 3.2 (chord slots differ,
  all else alike) 30 bars / 157 units (P 55, V 102), voting 30 / 160; cause 3.4 Czerny p071 b12, 23. Parent's 182 not
  reproducible (scratch lost); Sibley 034b p008 b11 and p009 b7 left the class (beams now differ too). 20 of 33 crops
  fell back to the whole system.
- **By eye, 180 single-pass units:** gold error 91 (68 on 13 Spec 5 bars with two stems drawn, plus the 23-unit 3.4
  bar); ambiguous 73 (all 55 Polish: same-rhythm octave on one stem inside a two-voice figure; Gurlitt 6; Op. 30 b36 12);
  reader error 16 (MacDowell p045 b30 whole notes split only by ties, 14; p191 b1, 2). Voting 183: same, plus Polish 056
  b19 (9), settled by the 2026-11-23 ruling, not re-raised.
- **--either-voices** forgives 149 of 157 cause-3.2 units across all labels (69 ambiguous, 64 gold error, 16 reader
  error), none of 3.4; 43 units of overreach outside the class.
- **Convention:** Polish editions merge same-rhythm voices on one stem (two stems only when lengths differ); the Spec 5
  editions draw two stems (Gurlitt inconsistent).
- **Proposed:** 14 Spec 5 gold fixes (est. -87 units; Spec 5 mean page OMR-NED 3.902 -> 3.863, pooled 3.567 -> 3.541);
  needs a `voices` print-fix kind (not built). The user's calls: the fixes, and --either-voices for the ambiguous part.
- No repo code changed. Scratch: /tmp/claude-1000/-home-erikg-projects-noteworthy/4f812198-a044-467a-aa6f-b9c88d97d2e9/scratchpad/voicing_audit/.

### 2026-12-03 05:30: rest gold changes 3.1 and 3.4 built, rescored; ready to land (gate held)
Rulings 2026-12-03 on the 866-rest review's 3.1 and 3.4. Basis: dpo_control's stored readings (beam 4,
crop E), headline scorer (Voicing, --whole-page-alignment), paired page bootstrap (5000, seed 0).
- **3.4 (Polish):** the 13 listed 069 hide_rest overrides removed; new `show_rest` override op (gold_overrides.py; stops
  loudly when the column holds no hidden rest; runs on a move's padding as the move writes it) with 7 entries for 057,
  047, 062. Units 3094 → 3004, **−90 [−242, −4]** (expected about −85); rest units 168 → 90 (−78); OMR-NED 2.738 →
  2.681, −0.057 [−0.137, −0.004].
- **3.1:** new `whole_bar_rest` print-fix kind (omr_ned.py; strict rest schema staff/onset/rest/voice, exactly one
  drawn rest at the onset, its length must equal the bar's). 20 Polish + 70 Spec 5 entries, every candidate checked by
  eye on contact sheets. Left out: 45 bars where gold hides the rest (38 P, 7 V; left_out_hidden_bars.jsonl); 18 already
  whole, 15 rests not filling the bar. Change: Polish +2 [−36, +47], Spec 5 −39 [−138, +50], pooled −37, against
  **expected −124**. Gap: readings typed whole save exactly 124 (P 21, V 103), but the reader often writes
  `<rest measure="yes"/>` with a duration and no type, which music21 types by length (dotted half in 3/4): those 34
  bars now cost +100 (P 27, V 73); zero-length readings 36 → 24. The ablation fixed both sides; a gold-only fix can't.
- **Both, dpo_control:** Polish 2.738 → 2.685 (−0.054 [−0.137, +0.013]), Spec 5 3.814 → 3.791 (−0.023 [−0.080,
  +0.026]), pooled 3.435 → 3.401 (−0.034 [−0.081, +0.006]); all units pooled 15251 → 15124 (−127), rest 866 → 752.
- **l_system_100k** (stored 2026-11-21/22 reads, pre-learned-crop): pooled 4.401 → 4.368 (−0.033 [−0.081, +0.007]),
  Polish 3.450 → 3.397, Spec 5 4.919 → 4.896; out/table_lsys.md.
- **Not landed:** agent_status.txt said "measuring: V-accent ... Don't land gold changes" through the wait. land.py
  (backs up, checks repo code unchanged, removes the 13 lines by page/line/column, appends 7 + 20 + 70) passed a dry run.
- **The user's call:** whether the scorer should type a reading's measure rest as whole (would recover about 100 units
  of 3.1); 3.4 follow-up, drawn lower-staff rests the print leaves blank at 057 lines 109/120/132/136, 047 53/63, 062 125.
- Scratch: /tmp/claude-1000/-home-erikg-projects-noteworthy/4f812198-a044-467a-aa6f-b9c88d97d2e9/scratchpad/rest_gold/ (out/, sets/, tools/, land.py). No repo code or gold changed; nothing committed.

### 2026-12-03 07:20: Problem Review, reader groups against the print (voice numbering 3.3)
Doc: https://claude.ai/artifact/FdY1Fck9y2iBYEXhx3XFWR (child of voice numbering 3.3). dpo_control beam 4, crop E
(runs/crop_model/best.pt) stored readings; headline scorer (Voicing, --whole-page-alignment, slurs by note, print fixes);
gold: Polish crop_adopt/gold_polish_print, Spec 5 val_2026-11-22/gold, before the rest gold changes.
- **Recount:** 140 units, 8 bars on 6 Spec 5 pages (parent: 125 / 8 / 5 on pre-crop-E readings; its scratch was gone,
  class rebuilt from lone_voice_sr). Crop own (runs/crop_model_own/best.pt) gives the same 8 bars and 140; voting 140.
  BSG p008 b21 left (other error on crop E); Night p012 st2 b18 moved to 3.1 (print does not decide); MacDowell p015
  b22 and Op. 38 p021 b28 joined.
- **Causes:** lone stretch at the bar start filed into voice 1 against its stems/slur 44 (Czerny p039 b1, MacDowell
  p015 b22; medium-high); grace at the bar start filed by voice order, slur unused 46 (BSG b18/22/23, Op. 38 b28, p191
  b30; high); grace group at the bar end filed with the neighbouring rest's voice 50 (Heller p038 b13; medium-low).
  Unattributed 0. Two causes (stems: a decoding prior; graces: missing data), not one.
- **Edits:** Czerny p(B3 opens voice 1) 0.39 vs hidden rest 0.32; a beat-1 eighth pasted or the first group erased
  flips it right. Erasing grace slurs never fixes BSG/p191/Op. 38; erasing the other voice always does.
- **Verovio:** lone first group stems against default joined to voice 1 in 16/48 bars clean, 19/48 degraded; at the
  default 48/48; controls (beat-1 eighth, lone last group) 0/48. Grace slurred to voice 2 at bar start: 8/50 wrong,
  control 0/48; mid-bar 13/43. Bar-end graces not reproduced (read as plain 32nds).
- **Labels (4000 systems/source):** lone opening in voice 1 48-65% (reader on dev 87-91%), its stem agrees with its
  voice 87-98%; two-voice graces 0 (GrandStaff, Smashcima) to 395 (OLiMPiC); bar-start graces with both voices
  sounding 198 in ~40k systems.
- **Proposed only (gold against stems):** Polish 096 st1 b5 (28), Czerny p071 st2 b15 (21; same figure as the voicing
  audit's b12, not overlapping). Child reviews 0; next: a graces-into-voices Solution Review; stems into 3.1's work.
- GPU about 19 min. No repo code changed. Scratch:
  /tmp/claude-1000/-home-erikg-projects-noteworthy/4f812198-a044-467a-aa6f-b9c88d97d2e9/scratchpad/reader_grouping_pr/.

### 2026-12-03 10:35: Solution Review, one notehead shared by two voices: reproduction questions Q9–Q13
Doc: https://claude.ai/artifact/B5Hw7cs4S3fDvyNXHmzk9t (child of the approved Problem Review 4KKNWsfYewKcD57vXS5kFg).
dpo_control; real crops on crop E (runs/crop_model/best.pt, ratio 2.06, CPU readings); renders need no crop. No
recommendation, no pilot (your call 2026-12-02). Gold untouched (rest gold changes still held).
- **Q9 renders:** 497 held-out Verovio systems (seq2 builder code, labels in no training set), 1,454 sites, one property
  per variant. open+filled drawn as one open head (Q4 build): p(short length) < 0.5 at 30% of sites (clean and
  degraded) against 7% as two heads and 5% for the control (short note a third up); with the stems turned, 54–55%.
  Beam 4 (77 systems, GPU): both kept 33/71 one head, 55/71 two heads, 57/71 control; new failures long in both 13
  and short dropped 16 (3.3, 3.6 shapes); stems turned 22/64. filled+filled: no worse than the control (17% vs 18%
  teacher-forced; beam 4 63/80 vs 59/70 among bars not misread), so 3.2/3.4 are not reproduced by the figure.
- **Q10 real edits (crop E):** splitting the head fixes Heller p024 b10 (margin −2.7 → +9.6, read right) and Polish 056
  b15 (−11.9 → +3.9, both kept); removing a stem or filling the head does not. Merging Polish 083 b15's two heads into
  one keeps it right (+11.8 → +8.6). Control: Heller b14, same figure with the half's stem down, reads right (+3.8).
- **Q11 occlusion (crop E):** on Heller b10, Polish 056 b14/b15 and Op. 38 p006 b1 (3.4) the biggest gain is the
  shared head (+11.5, +11.4, +5.1, +4.5); hiding the Heller beam hurts (−11.4).
- **Q12:** flags vs beams, one quarter vs a beam group, hidden tuplets move the decision by ≤ 5 points; stem direction
  matters (long note stem up worse in every variant).
- **Q13 labels (6,000 crops/set):** sites in 11.7% of OLiMPiC two-voice staff bars, 2.8–3.5% in seq2; ~75%
  filled+filled, ~22–29% open+filled (none drawn as one head); open+filled long stem down ~62%.
- **Options:** 2.1 supported with a condition; 2.2 weakened; new 2.8 (one-head renders in both stem layouts), 2.9
  (find the scan property behind filled-head failures first). Follow-ups Q14 (pilot, needs your approval), Q15, Q16.
- **Bug found and fixed in scratch:** stems_swapped flipped a voice twice when a bar held two sites; 1,557 bad files set
  aside (swap_v1_bad/), redrawn, teacher-forced rows of the bad drawings dropped.
- GPU 55 min (one beam-4 render read, stopped at 77 systems to stay in budget). No repo code changed. Scratch:
  /tmp/claude-1000/-home-erikg-projects-noteworthy/4f812198-a044-467a-aa6f-b9c88d97d2e9/scratchpad/sr_shared_head2/.

### 2026-12-03 13:30: rest gold changes 3.1 and 3.4 landed, with the measure-rest scorer fix
Correction to the 05:30 entry: its 3.4 bullet says the 069 overrides were "removed"; at 05:30 nothing had landed (the
gate held). They were removed at this landing. Landing approved by the user about 12:50 ET ("3.4 yes"; 3.1 with the
scorer fix, "yes"). Retrospective: https://claude.ai/artifact/USwqZDnECDHYTWwP431UTm.
- **Code path, confirmed:** the reader writes `<rest measure="yes"/>` with a `<duration>` and no `<type>`; music21
  sets fullMeasure and types the rest by its length (dotted half in 3/4, half in 2/4, dotted quarter in 3/8), and
  musicdiff compares duration type and dots. Gold's `2.r` was a dotted half too, so these bars matched until gold
  became whole.
- **Scorer fix** (`eval/omr_ned.py`, `parsed_reading` / `with_measure_rests_whole`, default whenever the file parses
  the scores itself): a reading's measure rest filling its bar is compared as the whole-rest glyph. One not filling
  its bar (no `<duration>` beside another voice, read as zero quarters: 22 on 6 Polish dev pages, 8 on 7 Spec 5) is
  compared as typed and named on stderr. Tests: the four meters of the 34 bars, the zero-length case, a plain rest
  left alone; 90 tests pass.
- **Landed:** land.py (backups in the scratchpad's rest_gold/backups/landing_2026-12-03/): code, 13 069 lines out
  and 7 show_rest in eval/polish_overrides.jsonl (3636 lines), 20 + 70 whole_bar_rest entries. Polish Print gold
  rebuilt in runs/analysis_2026-12-03/rest_gold/gold_polish_print (same files as the scratch build); crop_adopt/
  score.sh reads it by default (POLISH_PRINT_GOLD=<dir> overrides; old script kept beside it).
- **dpo_control, old gold and scorer → new** (crop-E stored reads): Polish 2.738 → 2.661 (−0.077 [−0.161, −0.019]),
  Spec 5 3.814 → 3.757 (−0.057 [−0.110, −0.017]), pooled 3.435 → 3.371 (−0.064 [−0.107, −0.029]); units pooled −227
  [−415, −93], rest 866 → 652. 3.4 alone −90 [−242, −4] (expected −90); 3.1 with the fix −137 [−227, −63] (expected −124).
- **l_system_100k** (stored pre-crop-E reads): pooled 4.401 → 4.337 (−0.064 [−0.107, −0.029]), units −226.
- **Follow-up proposals, not applied:** 7 lower-staff hide_rest entries (057 lines 109, 120, 132, 136; 047 53, 63;
  062 125), each bar blank in the print by eye; −20 units on dpo_control. In the tracker for the user's call.
- No GPU. Nothing committed.

### 2026-12-03 16:10: lower-staff rests hidden; a reading's measure rest always fills its bar
Landed 15:08 ET, after the 15:00 hidden-tuplet rule. Both approved by the user about 14:10 ET: "yes" to the 7 proposals,
and "can we just say 'a measure rest is the full length'?". Retrospective: https://claude.ai/artifact/USwqZDnECDHYTWwP431UTm.
- **Gold:** 7 `hide_rest` (column 0) entries in eval/polish_overrides.jsonl (3643 lines): 057 lines 109, 120, 132, 136;
  047 lines 53, 63; 062 line 125. Each bar was blank in the print by eye. Polish Print gold rebuilt in
  runs/analysis_2026-12-03/rest_gold_2/gold_polish_print. crop_adopt/score.sh reads it by default
  (POLISH_PRINT_GOLD=<dir> selects an earlier build).
- **Scorer** (`eval/omr_ned.py`, md5 78c9baa7; `with_measure_rests_full` replaces `with_measure_rests_whole`):
  - A reading's drawn `<rest measure="yes"/>` takes its bar's actual length: where the bar's last other note or rest
    ends on any staff, so a pickup bar gets its real length. It is compared as a whole rest. This holds with no
    `<duration>` and with a duration that disagrees.
  - One that shares its voice with notes is left as typed (still charged).
  - Hidden ones (the reader's blank staves) are left alone, since musicdiff skips them.
  - Every rest it changes or leaves as typed is named on stderr and counted per page in the scores JSON's
    "measure_rests_written_otherwise".
  - Tests: no length beside another voice, a pickup, a wrong length, overfill left charged, hidden left alone, the
    page count. 103 tests pass (98 before).
- **Rescore** against the post-tuplet scorer on the 13:00 gold → both changes, same stored reads, paired bootstrap:
  - dpo_control pooled 3.318 → 3.303 (−0.015 [−0.030, −0.005]), units −44 [−80, −16]. Polish −0.030
    [−0.066, −0.005]; Spec 5 −0.008 [−0.018, −0.001].
  - l_system_100k pooled 4.295 → 4.275 (−0.019 [−0.036, −0.007]), units −127 [−201, −66]. Most of its Spec 5 −99 is
    outside rests: 4-quarter measure rests in 3/4 bars no longer shift later onsets.
  - Counted: dpo 11 rests on 7 Polish pages and 44 on 14 Spec 5 pages; none beside notes.
- Backups: the scratchpad's rest_gold/backups/landing2_2026-12-03/. No GPU. Nothing committed.

### 2026-12-03 16:30 — voicing audit gold fixes
- Landed at 15:52 ET: the voicing audit's 14 Spec 5 bars, approved by the user about 15:30 ("gold changes look right
  to me"). Each is a kern edit splitting notes between up-stem and down-stem voices as drawn, on 8 pages: p204 b7 and
  b18-19, BSG p016 b4/6/14, Czerny p067 b8 and p071 b12, Op. 30 p007 b37, Op. 38 p008 b23, Op. 85 p003 b18/34/38, and
  Gurlitt p023 b13. Parsing old against new: notes, shown rests and slurs are identical apart from the p204 b19 tenuto
  and slur end, which are now on the B1 B2 chord as printed.
- Rescore with score.sh's defaults, old gold against new; paired page bootstrap, 5000 resamples:
  - dpo_control: Spec 5 3.668 → 3.630 (−0.038 [−0.072, −0.012]), −81 units [−146, −28] of about 87 expected. Pooled
    3.303 → 3.278 (−0.025 [−0.047, −0.007]).
  - l_system_100k: Spec 5 4.170 → 4.133, −78 units. Pooled 3.694 → 3.670 (−0.024 [−0.047, −0.007]).
  - No page is worse on either reader.
- Second batch: approved about 16:20 ("approve all the ones that aren't ambiguous"); built and checked, NOT landed.
  - Contents:
    - lone-notes review: 5 bars, Czerny p039 b7, Op. 19b p011 b2/b6, Heller Op. 47 p038 b5, Op. 46 p011 b22. Its
      p067 b8 and p071 b12 are the audit edits, applied once.
    - 3.3 review: Czerny p071 st2 b15, and Polish 096 st1 b5 via a replace override, with the accent override moved
      to column 1.
    - rests review: MacDowell p042 b19 (one quarter rest for two voices) and Polish 058 b18 (a hide_rest).
  - Not landed because the permission check refused the copy into the repo.
  - dpo_control with everything: Spec 5 −166 units, Polish −31, pooled 3.303 → 3.250 (−0.053 [−0.087, −0.025]).
  - l_system_100k with everything: pooled −0.039 [−0.072, −0.008]. Polish 096 costs it +28, since it grouped the bar
    as old gold did.
  - To land: run the scratchpad's voicing_gold/land2.sh. It rebuilds Polish Print gold into
    runs/analysis_2026-12-03/voicing_gold/gold_polish_print and points score.sh at it.
- Retrospective: https://claude.ai/artifact/AU3YYgw1U5G8FeT5B1w13A.
- runs/ is gitignored, so the gold edits are untracked; backups are in the scratchpad's backups_2026-12-03/voicing_gold/.
  CPU only, nothing committed.

### 2026-12-04 08:06 — voicing gold, second batch landed (8 of 9 bars)
- Rebuilt after the reboot wiped the 2026-12-03 scratchpad build and its land2.sh. Built against today's files:
  Spec 5 gold is the tracked eval/spec5_dev_gold/, and Polish gold comes from eval/polish_overrides.jsonl. Each bar
  was checked by eye on the page image.
- **Landed:**
  - Spec 5 (kern edits in eval/spec5_dev_gold/; subspines reordered, or split to the barline, with hidden-rest
    padding):
    - Czerny p039 b7: F##3 alone; beats 1-2 with D#2.
    - Czerny p071 st2 b15: the C4 16ths alone above; the chords in one voice to the barline.
    - Op. 19b p011 b2 and b6: the octaves and the low rests in one voice.
    - Heller Op. 47 p038 b5: A2 and the beat-1 rest apart from the groups beamed across.
    - Op. 46 p011 b22: the half chord with the quarter chord and the low triplet.
  - Polish (eval/polish_overrides.jsonl, 3645 lines):
    - 096 b5: a `replace` of lines 56-61 swapping the two upper voices. The line-56 accent moved from column 2 to
      column 1, so it stays on the B3 half.
    - 058 b18: `hide_rest` on line 144, column 0.
- **058 b18 verdict:** the bar's chords are drawn on the bass staff, but the existing move_down (lines 128-158)
  already handles that. The one rest drawn is the bass voice's whole rest, hung from a ledger line and centred. The
  tenor 8ths' half rest on beats 1-2 is not drawn, so the hide is right. hide_rest applies before the move, so column 0
  is gold's own column.
- **Skipped:** MacDowell p042 b19. The print draws two quarter rests in the upper staff, one high and one in the staff,
  so gold's two rests match it. The approval assumed one; this is back on the tracker for a ruling.
- **Check:** parsing old gold against new (omr_ned's parser) gives identical notes and slurs on all 7 pages. The only
  differences are the regrouped bars (only the listed ones), new hidden padding rests (p071 b15 and p038 b5), and
  058's half rest, now hidden. No shown rest changed on Spec 5. Polish Print gold rebuilt from the old overrides
  reproduces runs/analysis_2026-12-03/rest_gold_2/gold_polish_print byte for byte. The new build differs on 058 and
  096 only.
- **Rescore**, dpo_control's stored crop-E readings (crop_adopt/reads/learned) with score.sh's comparison, old gold
  against new; paired page bootstrap, 5000 resamples:
  - Polish: 2.632 → 2.609 (−0.023 [−0.066, 0.000]).
  - Spec 5: 3.594 → 3.566 (−0.029 [−0.060, −0.005]).
  - Pooled: 3.255 → 3.228 (−0.027 [−0.052, −0.007]). The 2026-12-03 build measured −0.028 with p042 included.
  - Pages moved (all better): 096 −0.95, 058 −0.18, Op. 19b p011 −0.98, p071 −0.55, p039 −0.45, Op. 46 p011 −0.35,
    p038 −0.26.
- **Landing:** Polish Print gold rebuilt into runs/analysis_2026-12-04/voicing_gold2/gold_polish_print.
  crop_adopt/score.sh reads it by default; POLISH_PRINT_GOLD=<dir> selects rest_gold_2.
- **Memory:** scoring ran under systemd-run with MemoryMax=6G. Spec 5 at --jobs 8 was OOM-killed inside its cap,
  then ran at --jobs 4 with a 4.9 GB peak. The old-gold pass ran before the cap rule, uncapped at --jobs 8.
- **Files:** scratch/2026-12-04_voicing_gold2/ (edit.py, verify.py, rescore.sh, bootstrap.py, land.sh). Backups:
  scratch/backups/2026-12-04/voicing_gold2/. CPU only; nothing committed.
- Retrospective Updates line: https://claude.ai/artifact/AU3YYgw1U5G8FeT5B1w13A.

### 2026-12-04 13:45: Solution Review, one notehead shared by two voices: Q14 pilot (2.1 vs 2.8), Q15, Q16
Doc: https://claude.ai/artifact/B5Hw7cs4S3fDvyNXHmzk9t. Approved by the user 2026-12-03 about 16:10. The 07:29 restart
wiped the scratchpad: the reproduction's builder (render_sites.py), sites.py, reader.py, the real-crop scripts and the
earlier pilots' control ft_plain were rebuilt or retrained in scratch/2026-12-04_shared_head_q14/.
- **Builder bug found and fixed (scratch):** Verovio hides the whole note group of a `notehead none` note on some crops,
  so one-head drawings lost the short note's stem (10 of 304 of Q9's held-out crops; 182 training crops). A source
  quarter written `filled="no"` also beat the appended `none`. headless.py shows the group and drops the source head.
  Q9's held-out numbers are unchanged (one head 29%, turned 53%, two heads 7%, control 5%).
- **Pilot:** dpo_control + figure_ft recipe (1,500 steps, 2 arm / 2 hidden-group / 4 ordinary, seed 0). Arm crops:
  1,145 training systems drawn as two heads (control), one head (2.1), one head plus 796 turned-stem drawings (2.8).
  Dev greedy, crop E pinned; crop_adopt/score.sh (Polish voicing_gold2, Spec 5 eval/spec5_dev_gold, omr_ned.py md5
  94a1f7a0); paired page bootstrap:
  - 2.1 vs control: Polish -0.062 [-0.289, +0.151], Spec 5 -0.169 [-0.338, -0.013], pooled -0.132 [-0.262, -0.006].
  - 2.8 vs control: Polish -0.325 [-0.609, -0.060], Spec 5 -0.160 [-0.429, +0.079], pooled -0.218 [-0.413, -0.032].
  - 2.8 vs 2.1: Polish -0.263 [-0.499, -0.039], Spec 5 +0.010, pooled -0.086 [-0.233, +0.061].
  - Held-out one-head p(short length) < 0.5: control 24.8%, 2.1 10.5%, 2.8 11.1% (two heads 5-7%); stems turned
    51.0% / 36.5% / 27.0%. Filled heads unchanged.
  - Dev open+filled sites (118 pages), both kept / long in both: Polish 44/6, 50/0, 55/1; Spec 5 93/6, 90/3, 89/1.
    Polish 056 7 of 7 kept in both arms; Heller p024 bars 10 and 12 kept only by 2.8.
- **Q15 (Op. 38 p006 b1, 3.4):** no real-crop edit brings G#3 back (p <= 0.001). On renders chord tops are kept 48/48
  clean and lost to heads 1.25x / degradation, but as much or more with no shared head (control 19/48 at 1.25x). The
  print's sextuplet grouping is read as triplet 16ths on 16/16 renders (hidden-tuplet failure). Not a shared-head
  cause; 2.2 unsupported.
- **Q16 (Polish 056 b15):** whiting out or lowering the beat-2 chord leaves the quarter lost (p 0.04 -> 0.04 / 0.10);
  renders: a leap adds ~4 points over a step. 056 is the one-head figure; both arms fix it.
- GPU about 160 min (scratch/gpu.lock; queue paused 11:27-11:40, one Spec 5 read redone). One seed per arm: a second
  seed is the open check before adopting 2.8. No repo code changed; nothing committed.

### 2026-12-05 01:40: Problem Review, lone notes voiced against their stems (CPU part; GPU part waiting)
Doc: https://claude.ai/artifact/B6egDBDNsfJhsrMf6XL71i (split out of "reader groups against the print" 3.1, widened to
every lone stretch). Preliminary, on stored readings of the default reader made before counting was on
(scratch/2026-12-04_full_run/out/mix.own: l_system_mix1202_100k average_100000, greedy, crop_model_own); omr_ned.py md5
94a1f7a0, gold voicing_gold2/gold_polish_print and eval/spec5_dev_gold, unchanged since 2026-12-04.
- 1,702 same-staff lone stretches in two-voice staff-bars on 139 dev pages; 98 voiced against their stems. Priced by
  moving each stretch into its stems' voice and re-scoring: 11 charged, 122 units (bar start 72, mid 20, end 30; lower
  staff 78, upper 44; all are notes in the staff's first voice whose stems point down); 65 where gold follows the
  reader (nothing charged); 13 no change; 9 not priceable.
- 34 of the 122 units sit on bars "Voicing the print can't decide" lists as open. Gold-error candidates: Polish 096 b3,
  b4 (the figure of the b5 fixed on 2026-12-04), proposed only.
- Labels (1,500 per mix source): print-decided lone stretches labelled against their stems 6.3% at the bar start, 3.6%
  mid, 3.2% end; 0.2-1.7% in the base sources, 9.2-10.9% in the four shared-beams-full sets. Reader on dev: 1.7% at
  the bar start.
- Synthetic set built (9 conditions x 16 seeds x 3 bars, clean and degraded), not yet read.
- Scratch: scratch/2026-12-05_lone_notes_pr/. No GPU used; peak RSS 1.7 GB (scoring, 4 jobs). No repo code changed.

### 2026-12-05 11:00: Problem Review, lone notes voiced against their stems (GPU part; final numbers)
Doc: https://claude.ai/artifact/B6egDBDNsfJhsrMf6XL71i (the docs connector refused writes after 04:00, so sections 3-5
wait in scratch/2026-12-05_lone_notes_pr/doc_sections_pending.md). Today's default readings (counting on, crop_model_own,
greedy; scratch/2026-12-05_lone_notes_pr/reads/default), same scorer and gold as the 01:40 entry.
- 99 same-staff lone stretches voiced against their stems of 1,668; 12 charged, 159 units on 9 pages (start 72, mid 20,
  end 67). Checked by eye: 63 units in 4 bars are reader errors against the print (Heller Op. 47 p024 b20, Polish 096
  b5, MacDowell p015 b22, Night p012 b2); 96 units in 8 bars are print-open (stems at pitch default). Op. 38 p007 b20
  (37) joins only with counting on.
- Cause (medium): the reader files a lone stretch by where the other voice starts and ignores the deciding stem.
  Occlusion's hot spot is the other voice's first note (3/3 bars); erasing the deciding other-voice stem changes nothing
  (Heller, MacDowell); 096 is a near tie any of three edits tips; Night is a decoding miss (teacher-forced margin +4.3).
- Synthetic: the parent's bar-start render (voice-2 run alone, stems against pitch) 0/96 (dpo_control 16-19/48); mid-bar
  8/96, bar end 12/96, bar start at pitch default 7/96; controls 0/240.
- Gold-error candidates, proposed only: Polish 096 b3, b4 (figure of the fixed b5; about 46 units if fixed). 0 child
  reviews. 26 GPU min; peak RSS 2.3 GB (reads), 1.8 GB (scoring). No repo code changed.

### 2026-12-06 00:20: shared heads 2.8 ported to the repo and built (pdmx_shared_heads)
Adopted 2026-12-05 from the shared-notehead Solution Review (https://claude.ai/artifact/B5Hw7cs4S3fDvyNXHmzk9t, Q14;
entry 2026-12-04 13:45). CPU only; nothing pushed to R2, nothing launched. Work: scratch/2026-12-05_shared_head_port/.
- **Code:** `train/seq/shared_heads.py` (the pilot's edits: one open head, stems turned, the cross-staff rule, Verovio's
  hidden head-none groups shown), `train/build_shared_head_crops.py` (every system with an open+filled head, drawn
  twice from one engraving draw: `s<k>_one_head`, `s<k>_stems_turned`; `outcome.json` per score counts what was left
  out), `Style.headless_stems_shown` in build_seq_dataset.py (off by default, no random draws).
  `train/test_shared_heads.py`: 12 tests, pass. build_seq_data.sh builds the set and its positions; train_seq.sh trains it.
- **Pilot's hand lists now rules:** `turned_identical.txt` = turned image equals one-head image (11 of 11);
  `turned_cross_staff.txt` = at a one-head place the short voice has a pitched note on the other staff in that bar.
  Together exactly the pilot's 50 left-out drawings.
- **Leak found in the pilot:** its builder skipped `is_training_score`. Of its 1,145 one-head crops, 256 came from
  PDMX scores with a licence conflict and 55 from held-out (validation) scores, not dev pages. The port takes training
  scores only, and keeps the pilot's exclusion of Q9's 5,999 probe scores.
- **Reproduction:** the port as the pilot built it gave 834 one-head + 555 turned crops, byte-identical (png, lmx,
  staves.json) to all 1,389 pilot crops of training scores; nothing missing on either side (16 vs 6 workers).
- **Fixed after the eye check:** the pilot turned the long note's stem but not the rest of its chord, so 141 of the
  555 turned crops labelled one chord with stems both ways (012855 s18: drawn one stem up, labelled F1 up, F2 down).
  stems_turned now turns the long note's whole chord. Against the pilot-as-built set: 834 one-head and 414 turned
  unchanged; 51 relabelled (the drawing already followed the head), 90 relabelled and redrawn; split chords 141 -> 0.
  The 11 Verovio-drew-no-turn cases are now drawn and left out by the cross-staff rule (30 -> 41). Pilot-as-built set
  kept in scratch (pdmx_shared_heads_as_pilot).
- **Built:** `data/seq516g_data/seq2/pdmx_shared_heads`: 1,389 crops (834 one-head, 555 turned) from 12,014 scores,
  223 MB; 109 crops had a short-note group Verovio hid (shown); 1,830 systems unlinearizable (vocabulary), logged and
  counted; no hung scores. Positions `staff_positions_v2/pdmx_shared_heads.json`, 1,389 of 1,389 (md5 7c9f2baa...).
- **By eye** (docs/TRAINING_DATA_CHECKS.md): pairs 003068 s17, 004521 s6, 012855 s18, 013386 s12, 001862 s85/s101,
  002959 s5, 003139 s7, and old-vs-fixed 012123 s4, 005060 s7: one open head with both stems, stems as labelled.
  Rare-token sheet (tremolos, 11in12, 9in8, 4in2) drawn as labelled. Old oddities: 013386 draws a missing-glyph box;
  001862 s101 is a PDMX source with hidden 32nds under a visible beam (labelled print-object:no).
- **Mix:** weight 1, as every fix set: the pilot showed each arm crop about 1.7 times (1,500 steps x 2 of 8); at
  weight 1 the 100k-step run shows each about 3.5 times. 1,769 of 361,406 items (0.49%) by train_seq.training_items.
  `--print-args` before/after differ only by this `--data` entry.
- **Before launch:** push `seq2/pdmx_shared_heads` and its positions file to R2.
- Peak memory: build 2.1 GB (6 workers, 8 GB cap), positions 0.3 GB.

### 2026-12-06 02:00: graces slurred into either voice, pilot (Solution Review "reader groups against the print", Q7, Q12)
- **Approved by the user 2026-12-05** (2.1 alone; 2.2 and Q9 dropped). Working files
  `scratch/2026-12-05_graces_q12/`. Answers in the review doc (https://claude.ai/artifact/1c57QxYhscxf6kTRiwruSG).
- **Q7 (CPU, from grace Q22's stored crop-E greedy reads):** the Q22 beamed-grace anneal moves no grace case bar. Base /
  control / graces anneal: 3.2 units 52 / 42 / 62, grace voices identical (1 of 5 right, BSG b18 not read), Heller b13
  wrong in all three. Q22's graces carry no slur and take the next note's voice, so they cannot teach the link.
- **Builder:** `slurred_graces.py` (pilot copy): a grace or pair before a head of either of a staff's first two voices
  that starts with a head of the other voice, slurred to it; half lower voice, half nearer the other voice's pitch;
  key-signature spelling, letters with an accidental at or before the onset never used (2,603 places given up,
  counted). `build_arms.py` draws each system plain and graced from the same random state: 13,056 training systems a
  pool (pdmx + beams styles, scores < 6,400), 1,258 held out. Checked by eye.
- **Pilot:** ft.py (strokes pilot recipe: 1,500 steps at 1e-5, batch 2 pool + 2 hidden-group + 4 ordinary, seed 0)
  from l_system_mix1202_100k; arm and control differ only in the pool. Greedy reads, own crop.
- **Renders (held-out, 420 systems):** lower-voice bar-start graces right base 17 / control 20 / arm 148 of 196;
  mid-bar 22 / 23 / 79 of 118; upper-voice graces filed in the lower voice 3 / 3 / 17 of 322; added graces read at all
  493 / 475 / 583 of 651; plain crops invented 0 / 1 / 0. Q5 unison crops right of 20 (start, mid, end): default
  5, 2, 3; control 4, 2, 2; arm 18, 15, 4.
- **Case bars (Spec 5):** 3.2 control 50 -> arm 30 units (BSG b22 11 -> 0 fixed; b23 13 -> 3, grace still in the wrong
  voice; b18 and Op. 38 b28 unchanged). Heller b13 51 -> 1, but the control fine-tune broke it (default reader 3), so
  that swing is fine-tune noise.
- **Dev (score_dev.sh, jobs 4):** Polish 2.797 -> 3.001, +0.203 [+0.007, +0.422]; Spec 5 3.356 -> 3.474, +0.118
  [-0.069, +0.307]; pooled +0.161 [+0.023, +0.304], arm worse. Guardrails fail: Spec 5 invented graces 33 -> 43;
  Czerny Op. 821 p023 31 -> 45 units (invented 1 -> 3, missed 1 -> 5); Polish graceedit + graceslashedit 100 -> 190
  units (pages 081, 095, 022, 017), likely the builder's grace value and slash mix (single graces eighth, half slashed;
  pairs 16th/32nd), not ablated. Beam units up on both sets (174 -> 218, 387 -> 471).
- **Conclusion:** the slur-to-voice link is learnable (renders 10% -> 76% right on the exact shape) but this fine-tune
  is not adoptable. The user's call: rebuild with training's grace value mix and pilot again, fold at a small share into
  the next full run, or live with 3.2.
- GPU 75 min (00:19-01:34 ET). Peak memory: build 2.9 GB, GPU steps 5.3 GB scope, scoring 5.5 GB.

### 2026-12-06 04:50: inner- and cross-staff-voice rests, pilot (Solution Review "inner-voice and cross-staff voice rests", Q12)
- **Approved by the user 2026-12-05.** Working files `scratch/2026-12-05_rests_q12/`. Answer in the review doc
  (https://claude.ai/artifact/VrxBfmg5MM9zdtnzaZzjmN, Q12).
- **Arms** (pilot copies, not in the repo): 2.1 `build_xs.py`, cross-staff rests moved to the neighbour's staff and kept
  only if the glyph, found by id, lands there (45% of 2,508 did; 491 PDMX pairs; 2 in 3 systems moved in the arm);
  2.5 `build_arc.py`, an arc drawn note to note through an inner voice's rest with the slur labelled (1,128 pairs, 400
  of them synthetic in_two); 2.3a `relabel_gs.py`, GrandStaff's merged pairs relabelled, the later voice's rest hidden,
  only where label and kern agree (1,836 systems, 3,671 pairs). Checked by eye.
- **Pilot:** `ft.py` from l_system_mix1202_100k, 1,500 steps at 1e-5, batch 3 fix crops (one per pool) + 5 of the
  reader's own mix (no MusiCorpus), seed 0. Every run sees the same systems at the same steps; the control takes every
  pool's unfixed twins, an arm its own pool fixed.
- **The control is broken:** the fine-tune alone loses +0.404 pooled [+0.249, +0.574] against the default reader
  (Polish 2.793 -> 3.349, Spec 5 3.657 -> 3.909), mostly tuplets (insertions +496 units). The graces Q12 control,
  whose batch kept 2 hidden-group crops, held, so the dropped hidden-tuplet slot is the likely cause (not tested).
  Lesson: from the default reader, keep the hidden-group slot.
- **Synthetic (bars wrong of 48, clean/degraded):** C sh_one control 41/44 -> 2.3a 0/4 (sh_two 0); A xs_lh control
  45/42 -> 2.1 48/45 (not fixed); B slur-through control 24/14 -> 2.5 22/10 (noise). Default reader: xs_lh 27/17,
  slur 21/13, sh_one 35/39.
- **Dev against the control:** 2.1 pooled -0.163 [-0.307, -0.027] (Polish -0.244 [-0.491, -0.017], Spec 5 -0.081
  [-0.231, +0.065]); 2.5 -0.075 [-0.218, +0.058]; 2.3a -0.075 [-0.216, +0.060]. All arms worse than the default reader
  (+0.24 to +0.33). The arm-control differences are mostly tuplet, note and voice edits; rest units 1,556 -> 1,570 /
  1,507 / 1,606.
- **Case units (control -> arm):** A 97 -> 54 with 2.1 (Op. 38 p008 b7-8 17 -> 0, Op. 102 p005 b29 18 -> 9, Op. 38
  p005 b5 17 -> 5); C 54 -> 42 with 2.3a (138300 p009 b7 38 -> 32, Night p011 b7 3 -> 0); B 27 -> 28 with 2.5. Q2's
  home-staff rests not moved by 2.1. Rests drawn by the neighbour read there 9 -> 21 with 2.1.
- **Side finding:** about 321 GrandStaff systems' rebuilt labels put a cross-staff layer's rest on the other staff
  from the image (beethoven sonata01-3 m. 3-6); a second label source of cause A, left out of 2.3a.
- **The user's call:** rerun 2.1 and 2.3a with the earlier recipe (about 2 GPU h); 2.5 dropped (B to 2.8).
- GPU 135 min (02:14-04:22 ET). Peak memory: builds 1.9 / 2.2 GB, fine-tunes 4.4 GB, reads 1.9 GB, scoring 6.1 GB.

### 2026-12-07 02:10: Polish 096 bars 3 and 4 voiced as bar 5 (user gold ruling); landed
- **Ruling** (chat, 2026-12-07 about 01:45 ET, from scratch/2026-12-07_decisions/polish096_b3_b5.png): in 096 b3 and b4
  (bars from 1 at the page start), the stems-down 8ths under the upper voice's drawn 8th rests (b3 B3 C4 D4, b4 A3
  Bb3 C4) go in the half note's voice, exactly as b5's same figure (voicing gold, 2026-12-04). Gold had them in the
  triplets' voice. This was the lone-notes Problem Review's gold-error candidate (entry 2026-12-05 11:00). 096 is dev
  (eval/polish_split.txt).
- **Edit**, b5's mechanism: two `replace` ops in eval/polish_overrides.jsonl, lines 34-39 (b3) and 45-50 (b4), each
  swapping the upper staff's two columns for the bar's second half. b4's line-45 accent moved from column 2 to column
  1, so it stays on the Db4 half (b3's half has none). Nothing else in the file changed.
- **Check:** Polish Print gold rebuilt from the old overrides reproduces runs/analysis_2026-12-05/strokes_gold/
  gold_polish_print byte for byte, so the new build keeps the strokes changes. The new build differs only in 096's
  lines 35-40 and 46-51. Parsing old against new with omr_ned's parser (voicing_gold2/verify.py): 268 notes identical
  (pitch, onset, length, ties, articulations, beams), 36 slurs identical, no rest changed. Only part 0, bars 3 and 4
  are regrouped.
- **Landing:** rebuilt into runs/analysis_2026-12-07/polish096_gold/gold_polish_print (diff -r equal to the checked
  scratch build). scripts/score_dev.sh reads it by default; POLISH_PRINT_GOLD=<dir> selects strokes_gold.
- **Rescore**, default reader's stored readings (scratch/2026-12-05_lone_notes_pr/reads/default: l_system_mix1202_100k,
  counting on, crop_model_own, greedy), score_dev.sh at --jobs 4, old gold against new; paired page bootstrap:
  - Polish: 2.793 -> 2.832 (+0.039 [0.000, +0.118]).
  - Spec 5: 3.657, unchanged (V.json byte-identical).
  - Pooled: 3.352 -> 3.366 (+0.014).
  - Only 096 moved: 9.31 -> 11.23, 271 -> 327 units charged (+56, notation size 2,912), against about 46 estimated by
    the Problem Review's pricing. The reader keeps the 8ths in the triplets' voice, as old gold did.
- **Memory:** scoring under systemd-run MemoryMax=8G, peak RSS 2.2 GB per run (two runs at once).
- **Note:** score_dev.sh's header was edited while both scoring runs were reading it. bash reads a script as it runs,
  so both runs printed a syntax error after their last set; P.json and V.json were already written and are complete.
  Never edit a shell script while a run of it is going.
- **Files:** scratch/2026-12-07_gold_landing/ (edit096.py, build/, gold_polish_new/, units096.py, score_{old,new}/,
  bootstrap.txt). Backups (polish_overrides.jsonl, score_dev.sh, MULTI_VOICE.md): scratch/backups/2026-12-07/
  gold_landing/. Logged in "Gold confirmed by you"; tracker lone-notes rows updated. CPU only; nothing committed.

### 2026-12-07 04:05: rests pilot rerun (Q12), hidden-group slot restored

- **Change:** only one. ft.py's batch is now 3 fix crops, 2 hidden-group crops (specialist_ft.chosen_crops("hidden_tuplets"),
  7,395 crops, figure_ft's PER_BATCH slot) and 3 crops of the reader's mix. Before it was 3 fix and 5 mix. Same pools,
  seed 0, 1,500 steps, matched design, fresh control. 2.5 (slur through the rest) dropped.
- **Gold:** Polish runs/analysis_2026-12-07/polish096_gold/gold_polish_print (096 b3-b4 revoiced), Spec 5
  eval/spec5_dev_gold. Every model scored on it; default reader rescored from its stored reads (Polish 2.832, Spec 5 3.657).
- **Control vs default reader:** Polish +0.326 [+0.056, +0.627], Spec 5 -0.217 [-0.442, +0.002], pooled +0.054
  [-0.120, +0.244]. The first run's +0.404 tuplet loss is gone (tuplet edits -932 units). Polish is still worse: note
  deletions +281, missing bars +179.
- **Arms vs control:**
  - 2.1 (cross-staff rests moved): Polish -0.125 [-0.361, +0.072], Spec 5 -0.047 [-0.217, +0.127], pooled -0.086
    [-0.230, +0.043].
  - 2.3a (GrandStaff merged pairs): Polish -0.139 [-0.408, +0.118], Spec 5 +0.054 [-0.110, +0.217], pooled -0.043
    [-0.198, +0.109].
  - Neither meets the bar.
- **Synthetic (wrong of 48, clean/degraded; control -> arm):**
  - A xs_lh: 45/42 -> 48/45 with 2.1. Not fixed. The default reader scores 27/17.
  - C sh_one: 45/46 -> 0/4 with 2.3a.
  - B slur: 23/13, unchanged.
  - Controls are all 0, except 2.1's degraded near-slur at 3 (bar-count failure).
- **Case units:**
  - A: 88 -> 58 with 2.1 (Op.38 p008 b7-8 17 -> 0, Op.102 p005 b29 18 -> 9, Czerny p039 b8 5 -> 0).
  - C: 30 -> 27 with 2.3a. With 2.1 it falls to 13, through voice reading.
  - A-D: 161 -> 118 (2.1) and 152 (2.3a).
  - Rest units on all dev pages: control 1,509, 2.1 1,440, 2.3a 1,679.
- **Guardrails:**
  - Q2's 8 home-staff rests are unchanged in both arms (Op.38 p006 b24 is wrong in every run).
  - 2.1 sends two more home-staff rests to the neighbour's staff (Op.46 p017 b22).
  - 2.3a's +170 rest units sit on Czerny p046 +66, Heller p038 +36 and Op.53 p006 +28. These were first read as printed rests
    left out; the eye check of the same day (entry below) showed they are not.
- **Recommendation:** fold 2.1 into the next full run; that is the user's call, since it misses the pooled bar. Hold 2.3a (it gains nothing
  on dev; see the eye check below).
- **Cost:** 87 GPU minutes. Peak memory: fine-tunes 5.5 GB, reads 2.5 GB, scoring 5.6 GB.
- **Files:** scratch/2026-12-07_rests_rerun/ (ft.py, lib.sh, run_gpu.sh, run_score.sh, out/, guard/). Backup:
  scratch/backups/2026-12-07/rests_q12_rerun/. Nothing committed.

### 2026-12-07 05:45: graces slurred into either voice, Q12 (a) rebuild with training's grace value mix (Solution Review "reader groups against the print")
- **Approved by the user** (option (a) of the 2026-12-06 entry). Working files `scratch/2026-12-07_graces_rebuild/`.
  Answer in the review doc (https://claude.ai/artifact/1c57QxYhscxf6kTRiwruSG, Q12 (a)).
- **The mix was off:** Q12's added figures against training's natural slurred graces (pdmx, beams, round, marks,
  musescore at 1, OLiMPiC written v2 at 2) and dev gold (dev pages only): single unslashed eighths 31.5% / 5.7% /
  Polish 2.2%, Spec 5 6.5%; single 16ths 16.0% / 4.4%; slashed single eighths 33.3% / 56.1%; 3-4 note figures 0% /
  13.4%. Q12's arm reads on Polish: unslashed single eighths 15 -> 54 (gold 4).
- **Rebuild:** `slurred_graces.py` draws each figure's shape from target_mix.json (training's slurred shapes, 1-4 notes,
  eighth to 32nd; `mix_table.py`); notes step into the chosen pitch; a place is spellable only when the longest figure's
  letters all are, so the losses do not depend on the shape. Built mix within 0.5 points of the target per shape.
  12,591 systems a pool, 1,220 held out, 4,455 places given up (counted). Checked by eye per shape and rare tokens;
  leak check passed (is_training_score, scores < 6,400).
- **Pilot:** Q12's ft.py and recipe (hidden-group crops kept), control and arm at seed 1. Gold: Polish
  runs/analysis_2026-12-07/polish096_gold/gold_polish_print, Spec 5 eval/spec5_dev_gold (both runs scored fresh).
- **Renders (Q12's 420 held-out systems), control -> arm:** lower-voice bar-start graces right 18 -> 148 of 196;
  mid-bar 22 -> 79 of 118; upper-voice graces filed in the lower voice 7 -> 19 of 322; added graces read 476 -> 573 of
  651; invented on plain crops 0 -> 0, on graced crops 22 -> 39. Q5 crops right (start, mid, end) 4, 3, 3 -> 17, 12, 5.
- **Case bars (Spec 5):** 3.2 55 -> 26 units (BSG b22 and b23 now right; b18 and Op. 38 b28 still wrong). Heller b13
  1 -> 53, the reverse of Q12's swing: fine-tune noise.
- **Dev:** Polish 2.777 -> 2.901, +0.125 [-0.088, +0.341]; Spec 5 3.486 -> 3.444, -0.042 [-0.241, +0.138]; pooled
  +0.041 [-0.103, +0.180]. Does not meet the adoption bar.
- **Guardrails:** invented graces Spec 5 36 -> 37, Polish 35 -> 31; Czerny p023 42 -> 35 units; beam units Polish
  163 -> 187, Spec 5 574 -> 538. Grace units Polish 346 -> 381: graceedit +26 and graceslashedit +7 on 081, 022, 017,
  091 (Q12's pages; Q12 was +90), voiceins +20 against notedel -21. Unslashed single eighths in the arm's Polish reads
  14 -> 29 (gold 4). Spec 5 346 -> 412: +50 is Heller p038 b13; no value change (graceedit 94 -> 94).
- **Separate finding:** Verovio draws no slash on beamed graces, but pdmx, beams, round and marks label such figures
  `grace:slash` on every note (204 + 103 + 103 + 100 figures; e.g. seq2/pdmx/samples/000081/s1). The rebuild draws
  beamed figures unslashed (first build, superseded_v1/, had 1.4% such figures). The natural sets are not fixed.
- **Conclusion:** the value mix explained most of Q12's guardrail failure; the rebuilt fine-tune is near neutral on dev
  with the voice link learned, and a residual drift toward unslashed single eighths on four Polish pages. Recommended:
  fold the rebuilt set into the next full run at a small share, judged on the 3.2 case bars and Polish grace value and
  slash edits; or live with 3.2. The user's call.
- **Cost:** 66 GPU minutes (03:46-04:51 ET). Peak memory: builds 2.9 GB, fine-tunes 4.3 GB, reads 2.9 GB, scoring 5.7 GB.
  Backups: scratch/backups/2026-12-07/graces_rebuild/. Nothing committed.

### 2026-12-07 06:05: rests Q12 follow-ups: 2.3a's rest units by eye, and seed 1 of the control and 2.1

- **2.3a's +170 rest units, by eye (CPU only).** These are not printed rests left out. Every charged bar was checked against
  the scan and both readings. Crop sheet: scratch/2026-12-07_rests_seed1/drops/sheet_2.3a_rests.png.
  - Czerny p046 m.4, m.6: both models read the 16th rests. 2.3a misreads inner 16ths (G4 E4 G4 E4 as G4 F4 F4 F4) and swaps the
    two treble voices. The scorer charges whole voices whose first element is a rest (voiceins +40 in one bar).
  - Heller p038 m.14-15: 2.3a reads all four bass rests. It leaves the cross-staff eighths only in the treble voice, while the
    gold has them in the bass voice.
  - Op.53 p006 m.4, m.18-21: rests are read. 2.3a writes "backup whole" in 3/4, so the counting adds no hidden triplets, and
    tuplet insertions are charged on the rests.
  - All 139 dev pages:
    - Printed rests: control 4,581, 2.3a 4,553 (-0.6%).
    - Hidden rests: 538 -> 793 (+47%, on 73 pages).
  - What over-reaches is the model, not the relabel. The relabel touched only label-and-kern-agreed pairs (3,671). The model
    learned to write print-object:no rests as voice padding far beyond merged pairs.
  - "Rest units" (any edit touching a rest) mislabels voice and tuplet changes near rests as missing rests. Check rest counts
    before calling a rest dropped.
- **Seed 1.** Control and 2.1 only, the rerun recipe at --seed 1, same gold (Polish polish096_gold, Spec 5
  eval/spec5_dev_gold).
  - Control vs default reader: Polish +0.177 [-0.102, +0.472], Spec 5 -0.045 [-0.310, +0.234], pooled +0.066
    [-0.132, +0.275]. At seed 0 Polish was +0.326 and pooled +0.054.
  - 2.1 vs control: Polish -0.018 [-0.200, +0.179], Spec 5 -0.127 [-0.285, +0.020], pooled -0.072 [-0.190, +0.050]. At seed 0
    pooled was -0.086.
  - 2.1 vs default reader: pooled -0.006 [-0.209, +0.213].
  - Case units: A 83 -> 61, the same three bars fixed as at seed 0. New: Op.38 p005 b5 3 -> 12. A-D 143 -> 134. Rest units
    1,724 -> 1,498.
  - Synthetic: A xs_lh 45/42 -> 48/45, not fixed. C sh_one 42/46 for both. Controls 0.
  - Guardrails: Q2 home-staff rests intact, no extra moves to the neighbour's staff.
- **Reading:**
  - The control's Polish loss is about half seed noise.
  - 2.1's small pooled gain (about -0.08) and its A fixes repeat across seeds; its CI never excludes 0.
  - Recommendation unchanged: 2.1 into the next full run is the user's call; hold 2.3a.
- **Cost:** 55 GPU minutes. Peak memory: fine-tunes 4.4 GB, reads 2.5 GB, scoring 6.0 GB.
- **Files:** scratch/2026-12-07_rests_seed1/ (drops/, out/, guard/). Backup: scratch/backups/2026-12-07/rests_seed1/. Nothing
  committed.

### 2026-12-07 15:45: lone notes Q5 step 2, the default reader at beam 4 on both dev sets
Doc: https://claude.ai/artifact/J3NvGrtKC6ADkrGBb63PiM (section 4, "Q5 step 2"). Default reader, the stored greedy reads'
exact seq_pages call (counting plus the reader's choice, give-back, crop_model_own, the full-run agent's layouts) plus
`--beam 4 --retry-weight 0`, which is Decoding(beam=4); `--beam 4` alone would also switch on the missed-bar retry.
- **Check:** a greedy re-read of 3 pages (Polish 003, 005; Spec 5 31761040752289__121) matched the stored reads
  (scratch/2026-12-05_rests_q12/out/base.E) byte for byte, so the comparison isolates the beam.
- **Headline** (score_dev.sh, current gold; paired page bootstrap, 5,000 resamples, seed 0):
  - Polish 2.832 -> 2.659, **-0.173 [-0.394, +0.041]**; 22 better, 11 worse.
  - Spec 5 3.657 -> 3.534, **-0.123 [-0.253, +0.006]**; 43 better, 31 worse.
  - Pooled **-0.148 [-0.276, -0.025]**: meets the adoption bar, narrowly.
- **Scorer timeouts:** in the full scoring run, 4 Spec 5 pages hit omr_ned's 900 s page timeout and were charged 100
  (Spec 5 7.852). Cause (found by the lead): the scoring was SIGSTOPped for the user's games from 14:35 to 15:21 ET,
  and the timeout counts wall-clock time, so the pages in flight timed out. Rescored alone they took 25 s with no
  errors; their scores are spliced into beam4s.E/V.json. Lesson: pausing scoring by SIGSTOP times out its pages;
  rescore any page charged 100 after a pause.
- **Target bars** (charged units in the staff-bar, greedy -> beam 4): Polish 096 b5 30 -> 14 (stretch now right);
  096 b3 29, b4 29, Heller p024 b20 24, MacDowell p015 b22 10, Night p012 b2 11 unchanged (still against). Total
  133 -> 117. Step 1 read 096 b5 wrong at beam 4 from one crop. The page path tries every crop height, which probably
  explains the difference (not checked).
- **Edit kinds:** Spec 5 tuplets inserted -254, voices deleted -105, beam edits -54; notes deleted +53, voices
  inserted +48, bars inserted +37. Polish tuplets -59, notes inserted -37, slurs -28, graces -20, voices inserted +19.
  - Largest gains: Heller Op. 45 p041 -2.71, Polish 096 -3.19, Polish 047 -2.80.
  - Largest losses: Heller Op. 47 p023 +2.58 (notes and heads), Polish 083 +2.07 (notes and voices deleted),
    Polish 062 +1.97.
- **Read time:** beam 4 took 89 GPU minutes (Polish 22.4, Spec 5 67.0) against greedy's 19 (5, 14), so 4.7x.
- **Cost:** 90 GPU minutes, about 15 over the 60-75 budget. Peak memory: reads 1.9 GB, scoring 5.0 GB,
  edits 5.6 GB.
- **Files:** scratch/2026-12-07_lone_notes_q5b/ (lib.sh, run_gpu.sh, run_score.sh, analyze.py, compare.txt,
  analyze.txt, beam4.E, beam4s.E, rescore4, repro). Backup: scratch/backups/2026-12-07/lone_notes_q5b/. No repo code
  changed. Nothing committed.

### 2026-12-07 16:00: rests 2.1 ported to the builders and built in place (*_xs_rests)
- **Approved by the user** for the next full run (cross-staff voices' rests drawn where the print would put them).
  Lead's default, user informed: in place in the base Verovio sets. CPU only. Work: scratch/2026-12-07_port_fixes/.
- **Code:** `train/seq/cross_staff_rests.py` (Q3's candidate rule; moved copy with ids; the 2-in-3 hash choice as the
  rerun's moved_or_written; glyph found by id, kept only within 3 interlines of the target staff's centre).
  `build_seq_dataset.py --cross-staff-rests` (`Style.cross_staff_rests`): where a system holds a candidate and the hash
  of `<score>/<system>` picks it, the system is drawn moved; if the moved drawing is dropped or any moved glyph lands
  off its staff, it is drawn as written from the same random state (counted, LOUD). No random draw is added, so every
  other system is drawn as without the option. build_score's drawing step became `SystemDrawing.sample` (shared with
  C1's slash rule and the slurred-graces builder). Per-score counts in `cross_staff_rests.json`.
  `train/test_cross_staff_rests.py`: 16 tests. Whole train suite 584 tests OK.
- **Sets:** pdmx, beams, round and marks. The rule is about the music, not the style, and on the candidate slice (164
  scores) it behaves alike in all four: about 45% of moved drawings land on target, and only moved systems differ. Marks
  alone drops some moved drawings (10 of 62 candidates in full; its ottava check), drawn as written. unmarked and the
  fix sets are not changed.
- **Checks** (slices/, candidate slice and a 114-score slice):
  - Option off = HEAD builder byte for byte (before C1's slash rule); after it, option off vs HEAD differs only by
    dropped `grace:slash` tokens, images identical.
  - Option on vs off: the same sample list; exactly the systems counted "drawn moved" differ, and their labels only
    in staff tokens. No knock-on change to later systems.
  - Two builds with the option on: byte-identical (all four styles).
  - By eye: eye/rests_{pdmx,beams,round,marks}_*.png, zooms eye/zoom_002290.png, eye/zoom_003099.png: the rests sit
    on the neighbour's staff among its notes, as labelled.
- **Built** (`data/seq516g_data/seq2/<style>_xs_rests`, positions `staff_positions_v2/<style>_xs_rests.json`, all found):

  | set | systems | candidate systems | drawn moved (rests) | off staff | moved drawing dropped | by the hash as written | s | peak GB |
  |---|---|---|---|---|---|---|---|---|
  | pdmx_xs_rests | 56,727 | 98 | 28 (48) | 34 | 2 | 34 | 958 | 5.5 |
  | beams_xs_rests | 29,267 | 47 | 15 (25) | 18 | 0 | 14 | 667 | 4.0 |
  | round_xs_rests | 29,266 | 47 | 16 (26) | 17 | 0 | 14 | 662 | 3.9 |
  | marks_xs_rests | 29,068 | 62 | 15 (25) | 18 | 10 | 19 | 673 | 3.7 |

  - Against the existing plain sets: same sample lists; labels differ only by staff tokens on the moved systems and
    C1's dropped slashes (481 / 251 / 251 / 239). Images differ on the moved systems plus 011003 s0 (and 003826 s0 in
    pdmx and beams), neither holding a candidate: rebuilt alone, HEAD and the new builder agree with each other and not
    with the November sets (003826), and 011003 s0 shifts a few pixels between parallel builds (C1 saw the same).
    Pre-existing, not this change.
- **The exposure is tiny:** 74 moved crops in 144,328 (0.02% of the mix's items), against the pilot's 2 in 3 of 491
  pairs seen in every batch. Base sets take 2 or 4 random systems a score, and only 251 of 16,875 scores hold a
  candidate. In place, 2.1 will likely do little in the full run; a separate set at a share (the pilot's 491 pairs)
  is the alternative the queue named. The user's call.
- **Mix:** scripts/train_seq.sh trains `*_xs_rests` in place of pdmx/beams/round/marks (same order): 154,699 items,
  40.88% (train_seq.training_items). build_seq_data.sh builds them after the plain four (kept: build_onestaff_data.sh
  reads them) and finds their positions.
- **Before launch:** push the four sets and their positions files to R2.
- Peak memory: builds 3.7-5.5 GB (12 GB cap, 8 workers, cpu_heavy lock), positions 1.3 GB, slices 1.1-1.6 GB. No GPU.
- Backups: scratch/backups/2026-12-07/port_fixes/ (build_seq_dataset.py, build_seq_data.sh, train_seq.sh,
  MULTI_VOICE.md, MARKS.md). Nothing committed.

### 2026-12-07 17:10: lone notes Q2 (training labels by cue) and Q4 pilot (2.1 vs 2.2 vs control)
Doc: https://claude.ai/artifact/J3NvGrtKC6ADkrGBb63PiM (section 4, Q2 and Q4). Approved by the user (Q4, with Q2 first).
- **Q2, labels by deciding cue** (label_cues.py, label_counts.py's 19 sources × 1,500 labels, 1/2 and 5/6 pairs):
  - A drawn rest on the other voice decides 16,147 of 25,958 lone stretches; labelled against it 0.6-7.9%.
  - The other voice's stem with no drawn rest (Q1's failing figure): rare in clean sources (239 per 6,000 Verovio base
    labels, 48 MuseScore, 50 Smashcima, 419 OLiMPiC written), common in derived sets that number it against the cue:
    21.5% in broken beams / long accents / v accents, 45.0% in shared beams full.
  - "Against" is a voice-number test; 4 eye-checked examples showed no clear label error (overlaps Q3).
  - Pool for 2.2 large enough (about 2,100 clean crops), so Q4 got a 2.2 arm.
- **Arms:**
  - 2.1 (build_lone.py, first 4,000 PDMX training scores): the other voice's drawn rests over a lone stretch hidden (label
    too), twin = same system with rests drawn, same engraving draw. "other" form (other voice's stem decides) 1,720 pairs,
    "own" form (own stems, mid/end) 715 pairs. Kept only if labels differ by the hidden-rest tokens alone and the image only
    loses ink; 2,389 dropped for layout shifts (LOUD, counted). Eye sheets and token check clean.
  - 2.2 (collect_22.py): 2,143 existing crops holding the figure labelled with the print (OLiMPiC written, pdmx, round,
    musescore, smashcima); twins ordinary crops of the same sources.
  - ft.py: rests rerun recipe, 3 fix (other, own, 2.2) + 2 hidden-group + 3 mix, seed 0, 1,500 steps, matched twins.
- **Dev (score_dev.sh, current gold; no page timed out, nothing rescored):**
  - Control vs default reader: Polish +0.013 [-0.217, +0.215], Spec 5 -0.200 [-0.441, +0.063], pooled -0.094 [-0.255, +0.072].
  - 2.1 vs control: Polish -0.138 [-0.488, +0.176], Spec 5 -0.067 [-0.302, +0.172], pooled -0.102 [-0.308, +0.094].
  - 2.2 vs control: Polish -0.100 [-0.334, +0.129], Spec 5 +0.075 [-0.059, +0.211], pooled -0.012 [-0.142, +0.123].
  - 2.1 vs default reader: pooled -0.196 [-0.410, +0.025].
- **Q1's held-out renders** (lone 16ths into the quarters' voice, of 96; default → control → 2.1 → 2.2): stem end 63 → 41 →
  3 → 32; stem + slur end 54 → 30 → 5 → 28; bass stem + slur start 13 → 30 → 3 → 20; own mid/end 22/26 → 14/19 → 0/1 →
  20/19. Stem conditions plus slur in total: 208 (control) → 14 (2.1). Drawn-rest renders 0 everywhere.
- **Six dev bars:** 2.1 reads Polish 096 b4, b5 and MacDowell p015 b22 right; Heller p024 b20, 096 b3, Night p012 b2 stay
  against. Control and 2.2: all six against. Units not priced; 096's page is still 1.61 worse than the control under 2.1.
- **Guardrails:** nothing-alone renders 0/192 (2.1: 1, a missing quarter, not a voice). Lone stretches against stems on
  all dev pages: default 100/1,775, control 113/1,801, 2.1 103/1,830, 2.2 110/1,818.
- **Recommendation:** fold 2.1 into the full run as a builder option (hide the other voice's rests over lone stretches
  in a share of two-voice systems), the user's call since it misses the pooled bar; drop 2.2.
- **Cost:** 91 GPU minutes (fine-tunes 19, render reads 12, dev reads 60). Peak memory: fine-tunes 5.1 GB, render reads
  4.5 GB, dev reads 3.7 GB, scoring 5.2 GB, arm build 4.0 GB, label counts 0.7 GB, 2.2 collect 0.6 GB.
- **Files:** scratch/2026-12-07_lone_notes_q4/ (label_cues.py, q2_*.md, build_lone.py, arms21/, collect_22.py,
  pool22.json, ft.py, lib.sh, run_gpu.sh, run_score.sh, compare.txt, synth_table.md, bars.md, out/). Backup:
  scratch/backups/2026-12-07/lone_notes_q4/MULTI_VOICE.md. Nothing committed.

### 2026-12-07 19:30: rests 2.1 also as sets of their own (pdmx/beams_cross_staff_rests at 1)
- **The user's call** (about 16:10 ET, after the in-place exposure above came out at 74 crops): keep the in-place
  *_xs_rests, and add every candidate system in a set of its own at about 0.5-1% of the mix. CPU only.
- **Code:** `train/build_cross_staff_rest_crops.py` (reuses seq.cross_staff_rests and build_seq_dataset's
  `moved_rests_sample` / `SystemDrawing`). It takes up to 8 systems a score, in print order, whose candidate rests change
  the label when moved, and draws each twice, as build_xs.py did. Each render has its own generator (score, system, r)
  and the base builder's per-system draws (meter symbols, tuplet numbers, marks in the marks style). The hash of
  `<score>/<system>/r<r>` picks 2 in 3 renders to draw moved; a moved drawing off its staff or dropped falls back to
  as written (counted). Training scores only. Systems open at an edge are drawn with their neighbours, which the
  pilot skipped.
  3 more tests in test_cross_staff_rests.py (19). Whole train suite 587 tests OK.
- **Checks:** two slice builds are byte-identical. By eye (eye/xsset_pdmx.png, xsset_marks.png, xsset_beams_full.png):
  each system's two renders, one with the rest on the neighbour's staff, one at home, labelled as drawn. Rare tokens:
  none outside the vocabulary.
- **Built** (`data/seq516g_data/seq2/<style>_cross_staff_rests`, positions all found), 577 systems taken from 16,875
  scores in each:

  | set | crops | drawn moved (rests) | off its staff | moved dropped | as written by the hash | renders not drawn | s | peak GB |
  |---|---|---|---|---|---|---|---|---|
  | pdmx | 1,087 | 294 (525) | 426 | 41 | 391 | 63 | 166 | 2.7 |
  | beams | 1,087 | 294 (525) | 426 | 41 | 391 | 63 | 164 | 2.6 |
  | round | 1,087 | 293 (524) | 427 | 41 | 391 | 63 | 161 | 2.5 |
  | marks | 824 | 235 (434) | 312 | 185 | 373 | 279 | 156 | 2.5 |

  - About 27% of each set's crops are moved; the rest are as written, since about 55% of moved drawings land off staff.
- **Mix:** the rule holds in all four styles, but pdmx, beams and round draw the same systems with the same choices, and
  each crop counts twice (two-voice repeat): all four at 1 would be 1.52%. scripts/train_seq.sh trains pdmx and beams at
  1 (the pilot's two grace styles; marks loses most moved drawings to its ottava check): 3,068 items, 0.82% of 375,888.
  round and marks are built but not trained, and build_seq_data.sh builds only the two.
- **Before launch:** push pdmx/beams_cross_staff_rests and their positions files to R2.
- Backups: scratch/backups/2026-12-07/port_fixes_followup/. Nothing committed.

### 2026-12-07 19:35: lone notes 2.1 ported to the builders (pdmx_lone_rests at 0.3, user's call ~19:00)
- **Decision:** the user folded lone-notes 2.1 into the next full run (2.2 dropped; beam 4 decided after the run).
- **Code:** train/seq/lone_rests.py and train/build_lone_rest_crops.py (G2).
  - A lone stretch whose voice only the stems name, in either form: "other", the other voice's stem against pitch; or "own", its own stems against pitch, mid-bar or bar end.
  - The other voice's rests over the stretch are hidden, in image and label alike.
  - A drawing is kept only if the label differs by the hidden-rest tokens alone and the image by removed ink alone.
  - The cue logic lives in one place (stem_cue, follows_cue).
  - Slashes follow the drawing (seq.grace_slash).
  - Training scores only; held-out lines 6,400-6,999 are left out. PDMX style only, as piloted.
- **Tests:** test_lone_rests (11). The train suite passes (598). Two slice builds are byte-identical. By-eye sheet:
  scratch/2026-12-07_lone_rests_port/eye_slice.png.
- **Built:** data/seq516g_data/seq2/pdmx_lone_rests, 9,268 crops from 16,358 scores (18,566 candidate systems).
  - 21,933 rests hidden.
  - 8,484 systems dropped because the layout moved (counted).
  - 546 systems raised.
  - 648 s, peak memory 2.7 GB. Positions found for all.
- **Mix:** `pdmx_lone_rests:train:0.3` in scripts/train_seq.sh, 2,960 items, 0.78% of 378,848; added to build_seq_data.sh.
- Backups: scratch/backups/2026-12-07/lone_rests_port/, scratch/backups/2026-12-07/wave2/. Nothing committed.

### 2026-12-08 22:10: correction: GrandStaff v2 and --staff-samples-only were not 1207 changes
- Both were already in l_system_mix1202 (its args, taken from `arm_args.py`), so they were the same in both runs.
  The voice-count review and the parent reviews listed them among the 1202 → 1207 differences; that list was
  two items too long. Found by the combined solution review "material crossing between the staves"
  (https://claude.ai/artifact/2aAxTSAQyfQjTQgtPc2pux).
- The changes that do touch these labels: the cross-staff-rests sets (+1,152 crossing-voice draws, +1,640
  cross-staff-beam draws), beamed graces (+182), shared heads (+74), OLiMPiC v2 (54 fewer crossing-voice draws).
- Same review, the user's calls: A0 (renders closer to the scans) approved; B (pilots without lone rests and
  without slurred graces) held.

### 2026-12-09 15:45: one-stem chord across the staves, A1 pilot (Solution Review "material crossing between the staves")
A0 (2026-12-08 22:20) reproduced the dropped treble heads of Polish 062 b12 on renders: a beamed, stem-down bass chord
whose top heads sit on the treble staff (0 training draws). A1 approved by the user 2026-12-08 22:30.
- **Builder:** train/seq/cross_staff_chords.py and train/build_cross_staff_chord_crops.py: a bass voice's beamed group
  under a treble clef, heads from middle C up moved to the treble staff on the chord's one stem, labelled `chord X
  staff:1`; all-or-none per chord (v1 drew chords upside down across the staves, caught by eye, rebuilt as v2). 17
  tests. Built data/seq516g_data/seq2/pdmx_cross_staff_chords_v2: 8,454 crops (29,008 heads moved); 107 + 15 LOUD
  drops. v1 (pdmx_cross_staff_chords, 9,086 crops, buggy) is left on disk, not trained; deleting it is the user's call.
  scripts/build_seq_data.sh has the v2 block (backup scratch/backups/2026-12-08/a1_chord_cross/).
- **Pilot:** 4,000-step fine-tunes of mix1207 at 100k, arm with the set at weight 0.4, control without (seed 0 both).
- **A0 renders (96 bars each):** chord across the staves, right 13 -> 64, dropped 71 -> 2 (control -> arm). Controls
  hold except chord_ctrl degraded, 6 bars duplicated in the arm. Op. 38 crossing note unchanged (right 12 -> 10);
  ledger form unchanged.
- **Dev, between-staves notes missed:** Polish 202 -> 193, Spec 5 564 -> 521 (control -> arm; start0 189 and 575).
- **Dev, headline, arm against control:** Polish +0.031 [-0.148, +0.216], Spec 5 +0.121 [-0.076, +0.331], pooled
  +0.076 [-0.059, +0.222] (positive = arm worse). Spec 5 worst: Czerny Op. 821 +5.38 over 15 pages (p055 +4.34),
  Op. 38 p006 +5.26, Op. 53 +2.28; best Op. 85 -2.33, Heller Op. 47 -1.23.
- **Noise floor** (EXPERIMENTS.md 2026-12-09 15:45): two control fine-tunes of the same recipe and seed differ by
  Polish +0.026, Spec 5 -0.057, pooled -0.015 from GPU nondeterminism alone.
- **Reading:** the form is learned (renders fixed, missed between-staves notes down 8% on Spec 5), but dev leans worse
  and is not proven either way. 93 GPU min, peak 9.4 GB. Nothing committed. Whether it goes into the next full run is
  the user's call.
- **Worst page looked at:** Czerny p055 (+4.34): the arm reads 19 measures where the control reads 20 (one
  barline missed), so every later bar shifts; not cross-staff placement. Op. 38 p006 (+5.26): the arm writes 29 more
  rests and moves 13 notes to the upper staff; not looked at by eye.

### 2026-12-09 18:50: A1 pilot, seed 1: the sign flips

Same recipe as the 15:45 pilot (A1_CHORD_WEIGHT 0.4, 4,000 steps from mix1207), seed 1 for arm and control
(scratch/2026-12-09_seed1_a1/; 83 GPU min, peak 9.5 GB training, 4.9 GB scoring).
- Seed 1, arm vs control: Polish -0.362 [-0.602, -0.137], Spec 5 -0.075 [-0.247, +0.084], pooled -0.218 [-0.366, -0.083].
- Seed 0 was pooled +0.076 [-0.059, +0.222]. Mean of the two seeds (compare_seeds.py, page bootstrap on the
  per-page mean of arm minus control): Polish -0.165 [-0.323, -0.013], Spec 5 +0.023 [-0.127, +0.174],
  pooled -0.071 [-0.183, +0.036].
- Most of the flip is the control: seed 1's control reads Polish 3.185 against seed 0's 2.909 (+0.276). Against the
  un-fine-tuned reader (start0) the arms are pooled +0.106 (seed 0) and -0.043 (seed 1).
- So A1's effect on dev is not resolved by two seeds; seed 2 is queued (scratch/2026-12-09_seed2_a1/).

### 2026-12-10 02:00: A1 pilot, seed 2: neutral on dev over three seeds

Seed 2 for arm and control (scratch/2026-12-09_seed2_a1/; the control's first try was killed at 21:15 for the user's
games and retrained from scratch; about 80 GPU min).
- Seed 2, arm vs control: Polish +0.152 [-0.080, +0.430], Spec 5 -0.088 [-0.293, +0.118], pooled +0.032.
- Three seeds (compare_seeds.py): Polish -0.059 [-0.177, +0.057], Spec 5 -0.014 [-0.132, +0.093], pooled -0.037
  [-0.120, +0.044]. Single seeds pooled +0.076, -0.218, +0.032.
- So A1 neither helps nor hurts dev within what three seeds can show; its render fix (chord renders right 13 -> 64
  of 96) stands. Including it in a full run is the user's call.

### 2026-12-15 06:05: two-voice residual Problem Review: half of it lives in the scan's bar ink

Problem Review (https://claude.ai/artifact/SFNFToUwpVafRxPUsgp8p9) of the cost map's largest unexplained chunk: notes and
voices lost, added or put in the other voice on two-voice staves, outside every reviewed form. It costs 0.189 pooled
[0.117, 0.270] over 90 staff-bars on 45 pages (default reader l_system_mix1207_100k, meter on, HEAD 6f7cd71;
scratch/2026-12-15_pr_two_voice_residual/; 37 GPU min).
- Subtracted as already reviewed: hidden-rest bars on the 44 pages the hidden-rests review could not judge (0.048) and
  the A1 chord Polish 062 b11 (0.009).
- Scan-only (the canonical render of the same gold reads them right): 0.102 [0.055, 0.161], 50 staff-bars.
  - Small graces lost or put in the other voice: 0.041.
  - One stem read as two voices: 0.032.
  - A voice's note, rest or line lost: 0.029.
- On/off edits on the render locate it in the bar's own ink:
  - The scan's look (strokes 1.5x, taller heads, grey) brings the failure back in 3 of 48 staff-bars.
  - Pasting the scan's own bar in brings it back in 27 of 32, 12 exactly as the scan reads.
  - Placebo, the neighbouring bar pasted instead: the target stays right in 26 of 30.
  - Paste damage on bars the scan reads right: 12 of 46.
- Which ink is not separated yet: unknown cause, symptom "the scan's bar ink". One child review is recommended: white
  out fingerings and text, swap noteheads, stems and beams, paste one staff at a time.
- Wrong on the render too, each small:
  - grace at a two-voice onset put in the other voice (0.005; gold follows the slur);
  - a drawn rest of the second voice dropped (0.006);
  - stemless whole-note chords split into voices (0.005; undecidable from the print, charged by rule);
  - leftovers (0.015).
- Graces on 2+-voice staves are missed 3x as often as on 1-voice staves (Polish 13.5% vs 4.3%, Spec 5 9.8% vs 2.9%).
  Training holds them as often as dev does (43.6% of graces on 2+-voice staves), so the count is not the cause.
- Gold candidate, not edited: Woodland Sketches p042 b12, lower staff. The print draws the Db4+F4 whole notes stemless
  beside a stemmed Bb3 half; gold writes one chord of halves.

### 2026-12-15 08:43: bar-ink child Problem Review: the failure is in the staff's glyphs; graces stemmed against their voice confirmed

Child Problem Review (https://claude.ai/artifact/R3oSGBv4kscGwigURL6RUt) of the two-voice residual review's scan-only
half (0.102 pooled): which ink of the scan's bar, pasted into the canonical render, makes it fail. Default reader
l_system_mix1207_100k, meter on, HEAD 6f7cd71; scratch/2026-12-15_pr_bar_ink/; 37 GPU min; peak 2.5 GB.
- 30 judged target staff-bars (the parent's 32, less Polish 065 b12 and Heller Op. 45 p022 b14, whose paste took the
  wrong bar); 252 control staff-bars on the same pages that scan, render and paste all read right.
- On/off arms, targets failing (plain paste 23/30, controls broken 69/252):
  - grey, not binarized: 24/30; controls 50/252. Binarizing is part of the paste's own damage, not the cause.
  - extras whited out (fingerings, dynamics, text, pedal, hairpins; rule plus 7 by-eye fixes): 24/30 (1 fixed).
  - only the judged staff pasted: 21/30 (3 fixed).
  - the scan's glyphs at the render's spacing: 23/30.
  - the render's glyphs at the scan's spacing: 4/30 (19 fixed, none broken); controls 22/252.
  - So the failure travels with the glyphs inside the target staff, as the edition draws them.
- Confirmed: graces stemmed against their voice. Polish 042 draws a 32nd grace pair stems-down, beams hanging into the
  lower voice, inside an up-stemmed voice; 4 failing staff-bars, 0.019.
  - Synthetic repro on clean renders (gold graces in up-stemmed voices of two-voice bars given stem down): 28 of 32
    grace staff-bars read wrong, controls 1 of 572. Graces are dropped or written into the down-stemmed voice, as on
    the scan.
  - Training: 83 of about 17,800 graces on 2+-voice staves (0.47%) are stems-down before an up-stemmed main note.
  - Dev: one edition. Of 25 checked grace staff-bars on the parent's 45 pages only Polish 042 draws it (one repeated
    figure); the other 94 dev pages were not checked.
- Unknown cause, symptom "one stem read as two voices" (0.032; judged failures 0.015): in the staff's glyphs, no single
  drawing in common (touching chord heads, dense repeated beamed chords, a dyad's stem through both heads).
- Unknown cause, symptom "a voice's note, rest or line lost" (0.029; judged failures 0.021): in the staff's glyphs.
  Clearest drawing difference Polish 005 b8: one shared F3 head with two stems, upper chords stems-down beamed below.
  Polish 067 b5 and Woodland p015 b29 fail in every arm, unexplained.
- Recommended: a Solution Review training on graces stemmed against their voice (algorithmic drawing option, label
  unchanged), 0.019 expected; and a child Problem Review of the one-stem split by glyph swap (stems, heads, beams).
- Gold: no new candidates (Polish 067 b5 checked: the render also draws two voices). Woodland p042 b12 still waits for
  the user.

### 2026-12-15 10:20: glyph-swap child Problem Review: no single glyph class flips the one-stem split or the lost-note row

Child Problem Review (https://claude.ai/artifact/7JXmG7zogNaDxQbWwbuZQi) of the bar-ink review's two unnamed symptoms:
"one stem read as two voices" (0.032) and "a voice's note, rest or line lost" (0.029). Default reader
l_system_mix1207_100k, meter on, HEAD 6f7cd71; scratch/2026-12-15_pr_glyph_swap/; 38.5 GPU min; peak 3.2 GB.
- 19 pages (the parent's, less the grace-only and unplaceable ones): 23 judged targets (one-stem 11, notes 12) and 202
  control staff-bars. Plain paste fails 9/11 and 10/12, breaks 52 controls. Render glyphs at the scan's spacing fail
  1/11 and 2/12, breaking 14 controls.
- Classes: the render's exact, from per-class SVG redraws checked equal to the render pixel for pixel. The scan's by
  rules (thin vertical stems, ledger rows, straight thick beams, head-ellipse openings), checked by eye on every target.
- One class swapped at a time, both ways (stem; notehead; beam; flags + rests + accidentals/dots + ledgers together):
  - the render's class into the scan's paste fixes at most 4 of 19 failing targets (stems: 3 of 9 one-stem targets,
    Op. 30 p006 b53 and b55, Polish 083 b15);
  - the scan's class into the render's glyphs breaks targets / controls: stems 40% / 19% (notes row 6 of 10),
    beams 30% / 15%, small classes 45% / 43%, heads 85% / 57%.
  - No class flips either row. Stems are the most specific; small classes and heads are not specific.
- By eye on the stem-sensitive bars: chord stems that barely print (Op. 30 b53, Polish 083 b15), or an up-stem with a
  down-stem broken into dots (Op. 30 b55).
- Synthetic repro on clean renders: every stem dashed (0.15 ink / 0.5 staff spaces), 9 pages. Two-voice staff-bars
  fail 38 of 197, one-voice 5 of 320. But 35 of the 38 are pitches a step off; only 1 splits a voice and 4 lose a
  note. So it is not the symptom, and stems are not confirmed.
- Training: no augmentation breaks stems (degrade never thins strokes). The image count of broken stems is unusable
  (clean OLiMPiC/MuseScore crops score 31-38%).
- Unplaced: 16 scan-only staff-bars (0.021) are all scan barline-finder miscounts (render matches gold on all 16):
  missed repeat and light barlines, thick-thin repeats counted twice, system-end courtesy changes. A better finder
  brings them in.
- Both rows stay unknown cause. No Solution Review recommended for them. The best-supported option ("chord stems that
  do not print" in training) is at most 0.012, low confidence. The confirmed direction is still the parent's graces
  (0.019).

## 2026-12-15: combined pilot, turn-taking forms and staff-gap hidden rests (5 arms, 3,000-step fine-tunes)

The two designs, from the turn-forms Solution Review (section 6) and the silent-voices Solution Review (section R): https://claude.ai/artifact/97P7u5Bpf1MKgeyVUVDT1y and https://claude.ai/artifact/6C3ekCuZX9EnjAfc8HRKTy. Approved by the user on 2026-12-14 at about 22:45 ET.
Folder: scratch/2026-12-14_pilot_turns_gaps/. The code is frozen at 6f7cd71 (`git archive`, in code/), and sha256 is checked before each arm.

**Setup**
- Every arm: init runs/l_system_mix1207_100k/average_100000.pt, 3,000 steps, lr 3e-5, warmup 400, batch 10, height 512, `--staff-samples-only`.
- Recipe: train_seq.sh's sets with the 24 `_arcs2` substitutes, plus pdmx_long_systems_arcs2:2. That weight is the bookmark landing's, about 6% of the mix; `--bookmark` is not used. Plus UnevenBeamInk 0.25 and `--fingering-beside-heads 0.25`.
- Arms:
  - control_s0 (seed 0) and control_s1 (seed 1): the recipe plus four matched plain twins.
  - turn_forms: the twins replaced by the four turn-form sets: across_flagged, beat_straddling (Czerny folded in), lone_triplet, graces_down.
  - gap4 and gap8: control_s0 plus pdmx_staff_gap_rests_arcs2 at repeat 2 (3.8% of the mix) and repeat 4 (7.3%).
- **How the twins match.** Each twin is built from the same score and system as its form set, drawn without the form. The form is tried on a copy, so the random stream is unchanged. Pairs are matched by (score, system). Within a pair, the lighter side is listed twice so item counts are equal.
- Twins are pilot-only scratch builds (build_set.py PLAIN_TWIN=1), so they are not in build_seq_data.sh.
- Turn-form dose: 5% of draws a form, 20% in all, about 1,500 draws per form. This follows the design's text; its repeat column contradicts that text.
- Read with frozen seq_pages.py, crop_model_own and `--no-meter` (the new checkpoints have no fitted meter).

**Data checks** (docs/TRAINING_DATA_CHECKS.md; 20 crops per set, logs/eye.md)
- Label mismatches: 0 of 20 in each of the five new sets.
- Builds are deterministic: on a 300-score test, the arm sets are byte-identical to the repo command's output.
- Pairs: across_flagged 2,133, beat_straddling 4,498, lone_triplet 2,426, graces_down 7,799.

**Headline** (OMR-NED Voicing, whole page; paired page bootstrap against control_s0; logs/headline.md)

| arm | Polish | Spec 5 | pooled | pooled vs control_s0 [95%] |
|---|---|---|---|---|
| control_s0 | 2.730 | 3.058 | 2.894 | – |
| control_s1 (seed floor) | 2.820 | 3.064 | 2.942 | +0.048 [−0.072, +0.184] |
| turn_forms | 2.756 | 2.826 | 2.791 | −0.103 [−0.253, +0.029] (Spec 5 −0.232 [−0.469, −0.026]; Polish +0.026 [−0.157, +0.176]) |
| gap4 | 2.873 | 3.170 | 3.022 | +0.128 [−0.001, +0.259] |
| gap8 | 2.592 | 3.105 | 2.849 | −0.045 [−0.208, +0.113] |

No pages were charged 100.

**Turn forms** (measure_turn/results.md)
- **Decision, PASS.** The pooled count of missing figure notes on scans fell from 236 to 145: −91 [−173, −16]. The seed floor is −3 [−56, +46].
  - Op.38 p005–008: 201 → 122. Lone notes: 39 → 15.
  - Czerny b0–7 scan: 25 → 16. Render: 83 → 20, which meets the stretch target.
  - Czerny b8–13 render: lone voice 24 → 15.
  - 138300 p014 grace pairs read as gold: render stems down 17 → 5 wrong; scan 10 → 8.
  - Op.38 p005–007 is 118, so its stretch target of under 80 is not met.
- **Taught:**
  - across_flagged −15.4 pt, beat_straddling −29.0, czerny_k8_v2 −24.8 and graces_down −45.5 are all taught.
  - lone_triplet −12.3 [−19.3, −6.4] falls short of 15 points.
- **Guardrails:** all hold. These are existing-form cells, shared-beam bars right, turn-taking slices and single-voice bars.

**Staff gap** (measure_gap/results.md)
- **Primary:** gap-staff notes found on the hidden copies, control_s0 45.8%.
  - gap4: +7.16 pt [+3.92, +11.03]. It misses +8.
  - gap8: +10.42 pt [+6.23, +15.35]. It passes.
  - The seed floor is +1.87 [−0.24, +4.75].
- **gap8 breaks two guardrails:**
  - undrawn silences written on the covered cell's drawn copies: +0.02 [+0.01, +0.05];
  - held-out multi-voice bars wrong: +1.11 pt [+0.50, +1.76].
- **Verdict:** no dose passes, so pdmx_staff_gap_rests_arcs2 is not added. Next is R.7's widened-2.8 label review.
- **Side effect seen by the turn-forms judge:** both gap arms lose more Op.38 figure notes. Missing rose by +107 [+54, +170] in gap4 and +115 [+43, +192] in gap8, against 201.
- Held-out natural gap bars fell (gap4 −3.7 pt, gap8 −5.8 pt; secondary). That is near this measure's seed floor of −4.0. The dev faithful-scan gains (+18 and +13 pt) are within its floor of +14.

**Seed floor** (single seed per arm)
- control_s1 − control_s0 spans about ±0.13 pooled. A pooled headline change smaller than about 0.15 is not resolved, so turn_forms' −0.103 counts as "not worse", not as a gain.
- The turn-forms decision (−91) and the gap primary (+10.4) are well outside their floors (−3 and +1.9).

**Cost**
- GPU: 5.3 h in all. Training 1.6 h (about 20 min an arm), dev reads 1.5 h, measure reads 1.5 h, validation 0.6 h.
- Peak memory: training 9.6 GB (13G cap), set builds 3.0 GB, scoring 4.7 GB, measure CPU 5.4 GB.

**Decisions the designs left open**
- These rules were fixed and frozen by hash at 2026-12-15 01:57 ET, before any arm existed (logs/decisions.md, logs/measure_freeze.txt):
  - the turn-forms pooled count and its PASS rule;
  - the gap guardrail readings;
  - the matched-twin control;
  - the dose reading.
- The shared_beams `<stem>` label fix (about 140 notes) is not in 6f7cd71. It is identical in every arm.

**Recommendation:** adopt the four turn-form sets in the next training run, and do not add the staff-gap set.

Results sections were added on 2026-12-15 at about 11:55 ET: turn-forms review section 8 (version 1797353584-a9fb) and silent-voices review R.8 (version 1797353646-d00f). Backups are in scratch/backups/2026-12-15/pilot_turns_gaps/.
