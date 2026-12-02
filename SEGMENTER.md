# The segmenter pipeline

Symbols first, then assembly: a segmentation detector reads every symbol it can see with a probability, a bridge turns detections into
events, the grouping model and counting assemble them into bars and voices, and a writer gives MusicXML for OMR-NED. Single voice first
(the user, 2026-11-26); multi-voice is its own project (MULTI_VOICE.md). Code: `runs/analysis_2026-11-26/segmentation/` (targets, detector,
calibration) and `runs/analysis_2026-11-26/assembly/` (bridge `detected_bars.py`, pitch `read_pitch.py`, durations `stem_count.py`, barlines
`read_barlines.py`, meter and tuplets `read_meter.py`, writer `write_musicxml.py`, scoring `score_pipeline.py`, failures `e2e_failures.py`).

## Where it stands (2026-11-28, 09:30)

- **OMR-NED (Voicing, whole-page bar alignment: the headline per docs/EVALUATION_PROTOCOL.md), all 1,413 OLiMPiC dev systems:** the
  pipeline **5.84** (seg9, grouper12), the end-to-end reader **3.95**. On the 547 systems whose gold has one voice per staff: pipeline
  **4.34**, reader 2.87. The authors' bar matching, beside it: pipeline 6.15 / one-voice 4.76, reader 4.23 / 3.22. Every number below
  and in the log before 2026-11-28 is the authors' bar matching (the segmenter scripts did not pass `--whole-page-alignment`). On OLiMPiC's scans of the same
  systems (detector trained on renders only): pipeline 44.70, reader 5.41. Today's path on all of dev: 6.98 (seg9) -> 6.91 (grace by
  size) -> 6.64 (clef changes, final/double barlines) -> 6.58 (exact pruning in the counting) -> 6.57 (tuplets by beam group) -> 6.54
  (key changes) -> 6.35 (beams looked up from every stem; a group is the lines its stems run through) -> 6.34 (beam pieces joined by
  unbroken collinear ink) -> 6.29 (ties decided after assembly) -> 6.19 (arc pieces joined through
  ink) -> 6.15 (arc ends attached by heads and stem). Open: grouper13 (grid 72) gave 6.35 -> 6.28 with a retrain's spread.
- **Rule audit** (2026-11-28): every deterministic rule switched off alone (37) and in pairs (10); the ranking of least complete,
  messiest and most redundant is in the doc, https://claude.ai/artifact/8RywQkeEFWSD2Be27s8DVG. Fix first: rests joined to beam
  groups (harmful), grace notes (cost on beams), staff override (more systems worse than better).
- **Where the engraved gap is** (14:30, before the last three changes): concentrated in a few songs (5 of 81 one-voice songs carried
  61%: 6801790's unprinted sextuplet 32nds, since fixed; 4985973's nine-tuplets), then a long tail of what is not written (slurs,
  arpeggio marks, repeats, tremolos) at a median of 6 cost units a page. 6.2% of one-voice bars wrong (seg9).
- **What the pipeline still paid for on one-voice systems at 09:45** (pooled 5.82): staves split into voices when a bar does not count out, as
  notes inserted and voices deleted, 23% (a misread length, grace notes read as plain notes, a missed barline, a beam group split);
  tuplets 13.5%; bars 10%; directions, dynamics, hairpins and expressions about 25% (neither system writes them); slurs 5%; beams 4%.
- **Detector:** seg9_wide from 2026-11-30 (seg9 plus a dilated bottleneck block, `WiderReach`; recall 99.59%, precision 99.23%, duration 99.7%; log 2026-11-30 20:15). Before it seg9 (dev threshold 0.3: recall 99.59%, precision 99.22%; marks 99.4%, tuplet digits 98.5%, time digits 100%). seg10
  (grace weighted) scored worse, 7.16.
- **Bars right** (one-voice, seg6, true meter): 91.5%; superseded as a measure by OMR-NED, kept for the failure breakdown.
- **Not yet:** dynamics and directions (neither system), ottava lines and grace slashes (no detector class), arpeggio marks; tuplet 9 (needs
  the finer onset grid); unbeamed printed tuplets (brackets); scans (the detector has seen only clean renders); multi-voice voicing.

## Log

### 2026-11-26

**Phase 1, the symbol detector, first version** (`runs/analysis_2026-11-26/segmentation/`). `train/build_seq_dataset.py` gains `drawn_system`
(render_system's drawing with its SVG and the crop's place in the raster; render_system unchanged for its callers: 40 of 40 dev systems
re-rendered identically). `seg_targets.py`: every drawn element of Verovio's SVG belongs to its nearest classed group, each class to one of 13
channels (staff line, ledger line, notehead, stem, beam, flag, dot, accidental, rest, arc, barline, signature, other); a channel's mask is its
elements alone, rasterized as the crop is (every dark pixel of the crop falls in some channel); noteheads and rests are also instances, each
filled with its own colour in one raster, so that touching heads stay apart. `build_seg_data.py`: OLiMPiC dev (1,413 systems) and train (15,014),
none failed. `train_seg.py`: a U-Net (5 levels, 32-384 channels) on the crop at its own scale, 512-square patches, 20,000 steps; outputs the 13
masks and a heatmap per glyph class (black, half, whole, other head; whole/half, quarter, eighth, 16th, shorter, other rest).
`seg1.pt`, full dev: notehead recall 99.56%, rests 98.2%, precision 95.8%, glyph class 99.99%, x error 0.012% of the crop's width at the median,
0.19% at the 99th percentile (the assembler's noise budget: 0.1-0.2%); mask IoU 0.92 (ledger lines) to 0.99 (noteheads). Peaks were found in 3x3
windows, and one symbol's heat spreads wider: 3,500 of the 3,868 inventions at threshold 0.3 were a second peak on a found symbol; with
non-maximum suppression over 0.35 interline (`peaks(..., interline)`): recall 99.36%, precision 97.69%, 2.35 spurious per 100 true (from 98.83%,
95.21%, 4.97; calibrate_seg.py's global matching). Calibration (`calibrate_seg.py`): a peak of 0.5-0.6 is a real symbol 84% of the time, 0.8-0.9
97%, 0.95-1 99.6%; an isotonic map is written for the assembler. **A bug in the targets:** 365 of the 561 remaining misses had a peak 0.5-1
interline away. Two instances' colours blended at a shared edge can equal a third instance's colour exactly (all their reds are 0), so a few
stray pixels of it far away dragged its centre off (an eighth rest's by 6 pixels, a third of an interline). Fixed: each instance's centre is
its largest blob's (`largest_blob`). Data rebuilt (`seg_dev2`, `seg_train2`) and the detector retrained (`seg2.sh`).

**Single voice first** (the user's decision, 2026-11-26: prove the detector and assembler end to end on single-voice music, tuplets, arcs,
pitch, before multi-voice). **Pitch from what a detector sees** (`assembly/read_pitch.py`): per staff, the clef and key signature in force,
each head's staff position from its centre and the staff's, accidentals carried through the bar. On the true instances of dev (`seg_dev5`,
built with clefs and key accidentals as instances and each head's pitch and staff): 94.3% of heads at first; the small clef-change glyphs
(E07A, E07C) 98.7%; double sharps and flats 98.8%; each head's own staff (from the MEI: a G3 four ledger lines under the treble staff is nearer
the bass staff) and one-pixel "clefs" ignored **99.48%** (the rest: steps off by one, a few accidental carries). So the detector must give
clefs and key accidentals (new keypoint classes) and each head's staff and double accidentals (attributes): `seg4` (train_seg_attr.py).
**The bridge** (`assembly/detected_bars.py`: detections to the assembler's events; chords by staff, stem and distance, beams by the beam
mask's blobs met along the stem, P(exists) from the calibration, duration alternatives from the duration head) checked with the true
instances in place of the detector (`--oracle`), 40 dev systems, one-voice bars without a hidden tuplet: perfect symbols 100%; oracle,
true pitch 99.5%; oracle, pitch read 97.8%.

**Arcs, targets and bridge** (2026-11-26). `seg_targets.arcs`: every tie and slur drawn, its two ends from the SVG path (its first point and
its first curve's end, mapped to crop pixels by the page's scale and margin: they land on the drawn ends) and the notes it joins (the same
render's MEI @startid, @endid); arcs are too thin (about 1.2 pixels) for colour-filled instances. On 40 dev systems, an end's nearest head
is its note's chord for 66 of 66 tie ends and 339 of 357 slur ends (slur ends drawn at a stem's tip miss). The detector gets arc start and
arc end keypoints (`seg4`). The bridge (`detected_bars.arcs_of`): each arc start paired with an arc end on the same blob of the arc mask, each
end joined to its nearest head's chord, a **tie where the two chords share a pitch and nothing stands between them on the staff** (in one
voice a tie joins consecutive notes), else a slur. With the true instances (`--oracle`), 210 arcs: 92.9% join the right chords (ties 100%,
slurs 91.5%), of these 95.9% get the right kind (33 of 33 ties; 8 slurs between two adjacent notes of one pitch called ties), alike with
true and with read pitches.

**seg4, the detector with attributes, clefs, key accidentals and arc ends** (`segmentation/train_seg_attr.py`; resumed twice from its own
checkpoints, at 10,000 and 15,000 steps, onto faster loaders: windowed targets, then compact batches, 0.41 to 0.19 s a step, the GPU from
30 to 99% busy). Full dev: recall noteheads 99.84%, rests 98.8%, clefs 99.4%, key accidentals 99.7%, arc ends 98.3%; precision 95.2%; class
99.99%; attributes dots 99.9%, stem 99.9%, accidental 99.8%, grace 99.9%, beamed 97.0%, duration 95.0%, **staff 89.9%**. Calibration: a peak of
0.95 or more is real 97.3% of the time (seg1 99.6%). **Staff membership** (`segmentation/staff_errors.py`): "staff 1 or 2" is a fact about
the whole system, and a 512-pixel patch often holds one staff, so the attribute is right for only 86.7-89.7% of heads and rests inside
their own staff; the nearest staff is right for 99.75% of all, wrong only for the 221 between the staves that belong to the farther one,
and for those the attribute is right 98.6% of the time. Rule now in `read_pitch`: the nearest staff, unless the symbol is between the
staves and the attribute names the other at 0.95 or more: **99.92%**. The target should become relative ("belongs to the farther staff").
(seg4 trains at 0.41 s a step with the GPU 23% busy: its loader drew heatmaps and attribute maps for the whole crop before cutting the
512-pixel patch. `train_seg_attr.AttributeSystems` now draws them for the window alone, identical to the whole-crop maps cut, 0.039 s a
sample against 0.152 s; for the next run, seg4 itself left to finish.)

**First end to end, single voice, from pixels** (`assembly/detected_bars.py`: seg4 detects, the bridge builds the bars, grouper12 assembles;
OLiMPiC dev renders, 2,964 one-voice bars without a hidden tuplet). Pitch read from the detected clefs and keys: **77.2%** of bars right
(locked-in 76.0%); hidden-tuplet one-voice 65.8%. Arcs: 84.4% joined to the right chords (ties 91.4%, slurs 79.6%), 88.8% of those the right
kind; 25.8% of found arcs join no true pair. With true pitches (`--true-pitch`; a duplicate detection of one head shares its pitch, which
an exclusive match had not let it) 83.3%: reading pitch costs about 6 points. Of the true-pitch failures (17.2% of bars,
`assembly/e2e_failures.py`): a duration misread 5.1%, a head "invented" 6.6% (with or without a miss), assembly 1.9%, rests 1.3%, a head
missed 0.5%. **The invented heads were real half notes:** a hollow head's ring of its own colour breaks into arcs at thin strokes, and the
largest-blob centre (the fix for stray pixels) put it on one side, 0.6 interline off, past the matching radius; the detector peaked at the
visual centre. `seg_targets.own_pixels`: the largest region plus the regions of the colour within its box grown by its size; 25% of half
heads, 30% of whole heads, 16% of clefs and 12-19% of quarter and 16th rests move by more than a quarter interline (checked by eye: onto
the heads and the clefs' bodies). seg4 learned the old centres (consistent offsets for clefs and rests, half heads averaged): recalibrated
on the corrected dev it changes nothing (recall at 0.3 99.27%, precision 95.0%). Retraining on the corrected targets as `seg5`.

**Staff membership: the nearest staff** (the user's call, 2026-11-26). `read_pitch` takes each head's nearest staff and the bridge no longer
passes the detector's staff attribute (still trained in seg5, unused). True instances, dev: pitch right 99.39% (99.49% given each head's
true staff).

**End to end on the corrected dev** (seg_dev7, seg4 recalibrated on it, grouper12): one-voice bars without a hidden tuplet, pitch read 77.0%,
true pitch **86.1%** (hidden-tuplet one-voice 65.8 / 73.7%); arcs 84.4% joined right, 88.7% of those the right kind. True-pitch failures
(14.4% of bars): a duration misread 5.2%, a head counted twice at different times 2.8%, assembly 2.3%, a rest invented 1.1%, misses 0.6%.
**Reading pitch from detections** cost 9 points though the reader gets 99.4% of heads from true instances: per head 2.59% wrong, and most of
it system-wide: the key signature's accidental count wrong (982 heads) and no clef read (562). The detector finds clefs and key accidentals
as several weak peaks (a G clef spans about seven interlines and its target is a small Gaussian at its centre: peaks of 0.10, 0.43, 0.28
where one clef is drawn), each under 0.5. `detected_bars.merged_signs`: same-class peaks on one staff within an interline (clefs) or half an
interline (key accidentals) in x are one sign, P(exists) 1 - prod(1 - p): pitch read **83.4%** (from 77.0%; true pitch 86.1%).
(Reversed the same day, the user's call to keep what scores best: the override rule is back, 99.92% against 99.75% staff membership,
99.49% against 99.39% pitch from true instances.)

**Durations from the stem's far end** (`assembly/stem_count.py`). seg4's duration attribute, read at the head, is wrong for 5.2% of heads,
all of them black heads' beam or flag counts (beamed 32nds 41% wrong, beamed 16ths 8.2%, beamed eighths 4.8%, plain quarters 4.3%); rests,
halves, wholes all but perfect. The count is drawn at the stem's other end, three interlines and more away. Geometry: follow the stem in
the stem mask from beside the head to its tip, count the beam mask's runs across it near the tip (a stem stops at its outer beam's edge,
so the window runs 0.6 interline past the tip), else the flag mask's hooks beside it, else a quarter. On true masks: quarters 97.0%,
eighths 94.6%, 16ths 97.3% right, the misses mostly stems not found (inner heads of chords) and eighths read as quarters (246 of 8,054):
**beams across a barline or staff are a `<beamSpan>`, drawn as their own SVG class**, which the targets put in "other" (66 in 300 dev
systems, 26 systems), and their notes had no beam attribute. Fixed in `seg_targets` (beamSpan into the beam channel; its notes' beam from
its @plist): eighths 97.6% (read as quarters 5). In the bridge (`counted_length`, default; `--no-stem-count`): where a stem is found its
count is the top reading (0.95), the detector's the alternative. seg4, dev7: one-voice pitch read 83.4 to **83.8%**, true pitch 86.1 to
86.5%; hidden-tuplet one-voice 65.8 to **76.3%** (true pitch 73.7 to 78.1%). seg4's masks lack the beamSpans (trained before the fix).

**seg5: retrained on the corrected centres** (own_pixels; fast loader, 20,000 steps). Full dev: recall noteheads 99.93% (seg4 99.84%),
rests 99.4%, clefs 99.97%, key accidentals 99.7%, arc ends 98.4%; at 0.3, recall 99.68%, precision 96.31% (seg4 on the corrected dev 99.27%,
95.0%); attributes as seg4 (duration 95.1%). End to end (dev7, grouper12, merged signs, stem counts, lattice): one-voice pitch read **86.5%**
(seg4 83.8%), true pitch 88.7%; hidden-tuplet one-voice 78.9% (80.7%); arcs 84.8% joined right, 89.0% of those the right kind.
**Duplicate peaks from ties:** the top calibration band was real only 97.3% of the time; none of those peaks was further than half an
interline from a true symbol: they were second peaks a median 0.04 interline from the first (equal bfloat16 heights on neighbouring pixels
both pass the max-pool test; 2-4% of half heads, arc ends, clefs, eighth rests). `train_seg.peaks` now keeps the higher, then the first,
of peaks within the suppression radius: 148 duplicates in 300 dev systems to 2.
With the tie fix, seg5 recalibrated (`seg5_calibration_ties.json`): at 0.3 recall 99.67%, **precision 99.10%** (0.91 spurious per 100 true;
at 0.5 99.25%, 99.82%); peaks of 0.9 and more are real 100% of the time. End to end: one-voice pitch read **87.5%**, true pitch 89.8%;
hidden-tuplet one-voice 81.6% (83.3%); arcs unchanged (84.8% joined right, 89.0% the right kind).

**What one-voice bars still lose** (seg5 with the tie fix, stem counts, true pitch, `assembly/e2e_failures.py`): 10.4% of bars wrong (from
14.4%): a duration differing from the drawn one 4.5%, assembly with everything detected right 2.3%, heads invented or missed 3.5%, rests 0.3%.
Of the durations differing (500 dev systems, 18,390 events matched): **1,905 are printed tuplets** (the test bed's drawn length carries a
printed tuplet's ratio, triplet 16ths 1/6, and the detector reads the plain 1/4: the printed number is not read); real misreads about 600
(quarters and eighths either way 264, a half read as a quarter 50, no stem found 68), dots 101. Next detector, `seg7`: a `printed tuplet`
attribute (none, 3:2, other; from the MEI tuplet's num, numbase and num.visible), and the bridge draws a printed triplet's notes at 2/3
(`detected_bars.printed_ratio`). `train_seg_attr.load_detector` builds a checkpoint with the attributes it was trained with (attributes only
ever added at the end), so seg4-seg6 still load. In flight: seg6 (beamSpan), then seg7.

**One staff rule for chords and pitch** (`read_pitch.staff_index`, used by both `read_pitches` and the bridge's chord grouping). The
"assembly" failures with everything detected right were heads joined to the wrong staff's chord: a bass chord's Ab4 above the middle
between the staves, a treble chord's F3 on ledger lines below; the bridge grouped chords by the nearest staff while pitch used the override
rule. seg5, dev7: one-voice pitch read **89.6%** (87.5%), true pitch 91.5% (89.8%); hidden-tuplet one-voice 81.6%; arcs unchanged.

**seg6** (seg5 plus beams across barlines and staves in the beam channel, their notes beamed; seg_dev8): detection as seg5 (at 0.3 recall
99.63%, precision 99.16%; duration attribute 95.2%). End to end: one-voice pitch read **90.2%** (seg5 89.6%), true pitch 92.2%; hidden-tuplet
one-voice **84.2%** (81.6%); arcs 83.6% joined right (84.8%), 88.4% the right kind.

**What seg6's one-voice bars lose, pitch read** (`assembly/e2e_failures.py`, rewritten on the bridge's own `detected_bars.system_events`;
3,078 bars, 10.0% wrong, each by the first thing wrong): an alteration 2.9%, a printed triplet read at its plain length 1.8%, another duration
1.5%, heads invented 1.6%, assembly 0.8%, a step or octave 0.7%, a head missed 0.4%, rests 0.3%. Alterations (700 systems, 39,324 heads, 207
wrong): no accidental drawn and not tied, 89 (key or an earlier accidental); double flats read as flats 35, double sharps as flats or sharps
26 (rare in training); **a tie's end, 34** (an alteration carries across the barline with a tie). `detected_bars.carry_through_ties`: a
tie's end head with no accidental of its own takes its start head's pitch on the same line or space; the tie test compares letter and octave
(a tie's end is exactly where an alteration may have been misread). seg6: one-voice **90.9%** (90.2%); arc kinds 88.5% (88.4%).

**seg7: a printed-tuplet attribute at the head** (none, 3:2, other; seg_dev9). Detection as seg6 (at 0.3 recall 99.61%, precision 99.11%), the
attribute right for only 92.8% of heads: the printed number sits beyond the beam, out of the head's view (as beam counts were). End to end
(with tie carry): applying a triplet's 2/3 where the heads say 3:2 at 0.5, one-voice 89.8%; at 0.8 90.0%; at 0.95 90.1%; ignoring the
attribute 90.1% (hidden-tuplet one-voice 86.8% throughout; arcs 81.7% joined right). seg6 with the same bridge: **90.9%** (hidden-tuplet
84.2%). So the attribute adds nothing, and seg6 against seg7 is the spread between two trainings of one recipe (about 0.8 points; 114
hidden-tuplet bars too few to tell). seg6 stays the detector. Printed tuplets want the number detected as a keypoint and attached by
geometry to the beam group under it, as stem_count reads beams.

### 2026-11-27

**Barlines read** (`assembly/read_barlines.py`): a barline is a run of columns where the detector's barline mask covers 60% of every staff's
height; runs within an interline merge (double and final barlines); the bar edges are the barlines with events on both sides. Bar count
right for **1,406 of 1,413** dev systems (7 one too few). Now the bridge's default (`--true-bars` the old way), for bar assignment and the
pitch reader's accidental reset; a system whose bar count is wrong has all its bars scored wrong. seg6: one-voice **91.7%** (90.9% with the
true bars' extents: midpoints between events had put events near a barline in the wrong bar).
**Meter:** the bar length its own notes most often add up to is right for only 81% of systems (triplets: 2/4 read as 3/4, 4/4 as 6/4), so
the time signature has to be read. **seg8** (2026-11-27): time-signature digits (E080-E089, common and cut time) and tuplet numbers
(E880-E889) as keypoints, one instance per glyph (`seg_targets.GLYPH_INSTANCE_CLASSES`); double sharps and flats weighted 10 in the
accidental loss. Bridge (`assembly/read_meter.py`): digits on one staff within 1.5 interlines are one signature, top number above the
middle line, bottom below; systems read in song order (`reading_order`), the meter carrying from earlier systems; with none read yet in a
song, a bar's own sum (counted); a tuplet number gives its ratio (3 and 6: 2/3, 5: 4/5, 7: 4/7) to the beam blob met first above or below it
(unbeamed tuplets counted, not applied). seg7's printed-tuplet attribute is no longer used. `detected_bars.system_bars` is now the one place
a detected bar is made (the scorer and `e2e_failures.py` share it); `--true-meter` takes the file's bar lengths.

**OMR-NED, Voicing, for the pipeline** (the user, 2026-11-27: cascading errors make bars-right unsafe for root causes). `assembly/
write_musicxml.py` writes a system as MusicXML from the reading and the assembler's placements (`assembled(..., placements)`: each event's
staff, voice rank, onset): key (the first signature read), time signatures where drawn, clefs, voices with forwards and backups, chords,
sounding lengths from the next onset in the voice (2/3, 4/5, 4/7 of written: a tuplet), beams, ties and slurs from the arcs, drawn
accidentals, stems; not yet grace notes, key changes within a system, ottavas, articulations (counted). `assembly/score_pipeline.py` reads
every dev system in song order, writes OUT/pred and OLiMPiC's own MusicXML to OUT/gold, and runs eval/omr_ned.py (Voicing, its default).
First 10 systems, seg6: OMR-NED 11.81, none failed. Baseline on the very same crops: `assembly/reader_baseline.py` lays them out as a
reader dataset (OLiMPiC labels, staves from the index), dpo_control reads them (read_crops.py, greedy, given the meter prefix), its own
delinearize writes MusicXML. `detected_bars.SystemReading` replaces the bridge's growing tuple; events keep their written length and
each pitch's drawn accidental.

**First OMR-NED comparison** (Voicing; OLiMPiC dev renders, the very crops the pipeline reads; gold OLiMPiC's MusicXML). **The end-to-end
reader** (dpo_control, `assembly/reader_baseline.py`, given the meter): **4.23 over all 1,413 systems**, none failed. The pipeline, first 10
systems in song order (seg6, no meter read: bars' own sums): 11.81 (reader on the same 10: 3.79). Bars right had flattered it.
`assembly/ned_costs.py` (the authors' comparison, each edit operation's cost summed by kind) showed why, and three of the causes were the
writer's and the bridge's, not reading:
- **beams written at one level** (`editbeam`, 28): 16ths need their second line; `write_musicxml.beam_levels` now writes each level
  (begin, continue, end, or a hook);
- **16th rests split into two weak peaks**, each dropped as doubtful, leaving a gap (`noteins` of a rest plus `delspace` of the spacer the
  gap became): `detected_bars.merged_rests` merges a rest class's peaks within 0.6 interline in x and 1.5 in y, P(exists) their noisy-or;
- **a 16th's stem met its group's secondary beam first**, a blob of its own, so each note of a group got a different beam group (4, 8, 3,
  5 for one bar's 16ths), splitting groups and miscounting beams: `beam_of` now takes the outermost line of the run met along the stem
  (the primary, which the group shares); a rest between two notes of one group joins it (`rests_in_beams`); a beamed chord counted as a
  quarter (its count missed the beam) takes the detector's reading instead.
The same 10 systems: 11.81 to 9.97 to **6.25** (reader 3.79). What is left (pooled edit cost 70; reader 63): **extras not written
(dynamics, hairpins, articulations: 33; the reader is charged 52 for its own)**, beams 19, a few rests and voices.

**What OMR-NED charges the reader** (`ned_costs.py`, fixed: a tie's or slur's edit ends in its positions, so the cost is its last number;
the reader on the pipeline's own dev crops, 1,413 systems, pooled 4.33): extras it does not write, pedal and text (`extrains: direction`)
20.7% and dynamics and hairpins 11.5%; tuplets 19.6% (deleted 12.5%, edited 5.3%, inserted 1.8%); notes deleted or inserted 11.9%; bars
8.4%; voices 7.8%; slurs about 5%; pitch names 2.2%; articulations 1.4%. About a third of its cost is marks neither system writes, a floor
the two share.

**The pipeline's own costs, 40 systems** (seg6, no meter read, grace notes now written; OMR-NED 9.60, the reader 3.95 on the same 40;
pooled edit cost 1,670): spacers to delete 14.0% (gaps where a length or a bar's sum was misread), articulations missing 8.8% (not read:
the reader writes them, 1.4% of its cost), beams 8.6%, notes inserted or deleted 15.4%, voices 8.7%, tuplets missing 4.3%, time signatures
2.0% (seg8 reads both), directions, dynamics and hairpins about 15% (neither system writes them). Grace notes are written now
(`score_pipeline.grace_notes_before`: before the next main note on their staff, in its voice). **seg9** (data building; trains after seg8):
staccato, accent, tenuto, staccatissimo, strong accent, fermata as keypoints (`train_seg_attr.MARK_OF_GLYPH`, one per glyph); the bridge
joins each to the nearest event on its staff within an interline (`with_marks`), the writer writes them as articulations and fermatas.


**seg8 and the full-dev OMR-NED** (2026-11-27, 02:50-04:30 ET). `seg8` (time-signature digits, tuplet numbers, double accidentals weighted
x10; seg_train10): recall 99.62%, precision 99.18% at threshold 0.3. **Pipeline, all 1,413 dev systems** (seg8, grouper12, meter and
printed tuplets read): **OMR-NED 9.32**, the reader 4.23 on the same crops. On the 547 systems whose gold has one voice per staff: 8.44,
the reader 3.22, so the gap is not only multi-voice. Pooled costs on those 547: articulations missing 14.1% (seg9), notes inserted 12.2%
and voices deleted 8.6% (largely a staff split into several voices where counting failed), tuplets edited, inserted, deleted 19.6%, beams
11.6%, directions and dynamics about 13% (neither system writes them), pitch names 0.7%. On all of dev `noteins` is 13.3% (the reader
5.1%): on multi-voice pages, a voice the gold splits differently is charged as a whole voice inserted, so its notes count though they
are there (samples_4945954_p3-s3: 68 notes written, 69 in gold, 991 charged as notes inserted).

**Beams from the stem's tip** (`detected_bars.beam_of`). The worst one-voice page (samples_6801790_p5-s1, 59.4; the reader 1.5):
32nd sextuplets alternating A3 (two ledger lines under the treble staff) and a chord above. The beam group was the outermost beam line met
walking out from the head within BEAM_REACH (6) interlines; an A3's stem to its primary line is about 8, so it stopped at a secondary
line, a blob of its own: the A3s and the chords between them got different groups, the printed 6 went to the chords alone, and the
staff came out as three voices. Now: the stem is followed in the stem mask from the head it leaves (`stem_count.stem_column`) to its
tip, and the group is the beam line met first coming in from past the tip, the primary every note of the group shares; the old walk
only where no stem is found (counted). Full dev **9.32 -> 8.62** (one-voice systems 8.44 -> 7.70); 412 systems better, 80 worse. The
worst of the 80 (1.9 -> 32.8): an octave chord's stem, followed from its lowest head, stopped at the upper head (the mask gives those
pixels to the head, not the stem), no beam found. `stem_column` now runs on through notehead pixels (stem_count on true masks
unchanged: 97.0, 97.6, 97.3% for quarters, eighths, 16ths). Full dev **8.54** (one-voice 7.58); 459 better, 45 worse than seg8's first
run; beamed chords with no stem found 297 -> 91.

**The counting search prunes long hidden tuplets.** That same page's unnumbered sextuplets: 24 events a staff, each plain or two thirds,
and the full reading falls out of the TIMINGS (64) kept; with 2,048 kept the bar counts out as one voice a staff. Next: measure a wider
search (time and score) against choosing a beam group's ratio once.

**Tuplets written as printed** (`write_musicxml.voice_timings`, `tuplet_spans`, `tuplet_xml`; the bridge keeps each event's printed number,
`read_meter.tuplet_numbers`). The writer gave a tuplet only its <time-modification> (3:2), so music21 inferred the groups and showed every
number: a printed 6 came out as two 3s, an unprinted triplet with its 3 shown. Gold (dev, all tuplet starts): beamed printed tuplets show
their number with no bracket (968 3:2, 89 6:4, 17 9:8), unprinted ones hide it (549 3:2, 86 6:4). Now each run of tuplet notes back to back
in one beam group is cut into tuplets of `actual` notes of the chunk's shortest written length, `actual` the number printed over its beam
(6 is 6:4), else 3, 5 or 7 hidden; <tuplet> start (bracket="no", show-number="none" if unprinted) and stop. A run that does not end a
whole tuplet is closed where it ends and counted (1,621 on dev: mostly a lone note timed at two thirds, a timing error, not the writer's).
Joining unprinted runs across beams scored worse (first 200 systems 8.96 -> 9.01) and was dropped; 9 (eight ninths) is not applied: its
onsets are off the counting grid and DIVISIONS (TODO.md's finer grid). Full dev **8.54 -> 8.24** (one-voice systems 7.58 -> 7.16), 208
better, 71 worse. One-voice costs now: articulations 17.6% (seg9), notes inserted 12.7% and voices deleted 8.7%, tuplets 13.9%, beams
3.3% (from 11.6%), bars 6.3%, directions and dynamics about 14% (not written by either system).

A wider counting search (TIMINGS 512 for 64, first 200 systems): 9.17 -> 9.16, 23% slower; not taken.

**Cut time is four quarters** (`read_meter.time_signatures`: 2/2 was given a bar length of 2 quarters). Every bar of a cut-time song then
overfilled and the assembler split its staves into voices (song 5015499: four systems at about 30, the reader about 1). Full dev **8.24 ->
7.83** (one-voice systems 7.16 -> 6.71); 42 systems better, none worse. Other worst one-voice systems, by eye: a barline the detector
missed on one staff where a tie crosses it in dense chords (samples_6404150_p9-s1; the true mask covers 98% there, seg8's nothing), so two
bars read as one; three small grace notes read as eighths (samples_6007571_p3-s4: the grace attribute), overfilling the bar.

**Beams counted beside the stem** (`stem_count.beside_stem`). The worst one-voice system (samples_6801790_p3-s1) read each group's first
32nd as a 16th: at a group's end seg8's mask fills the stem's own column between beam lines, merging two, and the count joined the stem's
column with its neighbours. Each column counted alone and the most kept fixed that page but scored worse on dev (7.83 -> 7.87; 233
systems worse): at small staves (15.6-pixel interline) a two-pixel hole splits a line in one column, a 16th read as a 32nd. Now the
lines are counted in a band BESIDE (0.1 interline) wide on each side of the stem, a band's columns joined (healing holes), the stem's
column left out, the larger count kept. True masks: 16ths 97.3 -> 97.5%, the rest unchanged. Both pages read right. **A CUDA "unknown
error" at 07:19 ET** (seg9 training and this scoring run sharing the GPU) stopped both: 1,403 of 1,413 systems written, scored on the
CPU against the cut-time run's same 1,403: **7.86 -> 7.80** (one-voice 6.73 -> 6.66), 106 better, 44 worse (the worst: one 16th now read
as an eighth, its bar thrown out, 2.3 -> 20.9). seg9 resumed from its step-10,000 weights (`seg9_resume.sh`; step-10,000 dev: recall
99.61%, precision 99.50%, marks 97.3%), alone on the GPU.

**seg9: articulations and fermatas** (seg_train11; resumed at 10,000 after the GPU error, `seg9_resume.sh`). Full dev at threshold 0.3:
recall 99.59%, precision 99.22%; marks 99.36%, tuplet digits 98.5%, time digits 100%, arc ends 98.2%; duration attribute 95.0%. The
bridge joined marks by `staff_index`, which reads the detector's staff attribute: a mark's is an untrained probability vector (the
attribute is trained on heads and rests alone), and the first full run crashed on it; marks now take the nearest staff. **Pipeline,
all 1,413 dev systems: OMR-NED 6.98** (the reader 4.23); on the 547 one-voice systems **5.43** (the reader 3.22). On the 1,403 systems
both runs have: 7.80 -> 7.01, 705 better, 374 worse (median worse 0.8; the worst, samples_5001716_p1-s3 5.1 -> 33.2: a steep two-note
group of three beam lines that seg9's mask splits into two blobs, one note then a 16th, the bar thrown; detector variance on hard beams,
not marks). One-voice costs now (pooled 5.82): notes inserted 13.9% and voices deleted 9.1% (staves split into voices), directions
12.5%, dynamics, hairpins and expressions about 12% (neither system writes them), tuplets 13.5%, bars inserted or deleted 10.2% (bar
counts are wrong in 9 systems either way: musicdiff replaces a bar whose contents are far off), slurs 5.4%, beams 4.3%; articulations
under 1.2%.

**Grace heads by size** (2026-11-27, 10:30; the user's idea: size measured, decided in the assembler). On the true instances of all of
dev, a black grace head's area over the median plain black head's in its system: 0.52-0.55 for all 639; plain heads 0.92-1.02 (1st to
99th percentile; the 189 under 0.6 are target artifacts, an area near 0 where another head took the pixels). From seg9's notehead mask
(120 dev systems with grace notes, on the CPU), the head's width in its centre row over the system's median: under 0.85 for 553 of 562
grace heads (98.4%) and 27 of 5,295 plain ones (0.5%). seg9's grace attribute reads 78% of grace heads as grace. Size is a strong
likelihood for a grace reading in the counting; not a certain rule (cue notes are small too, though none occur here).

**Grace read in the counting, and seg10** (2026-11-27, 13:35). A black head's grace probability is the detector's grace odds times the
size likelihood ratio above (`detected_bars.grace_probability`); a chord at 0.95 or more is grace, one between is doubtful as plain
(its existence times 1 - p) and, if the counting leaves it out, becomes a grace note where that is likelier than its not being there
(`score_pipeline.read_as_graces`). seg10 is seg9's recipe with the grace attribute's positive class weighted 10. All 1,413 dev systems,
against seg9 as it was (6.98; one-voice 5.43):

| run | OMR-NED | one-voice (547) | better / worse |
|---|---|---|---|
| seg9 + grace in the counting | **6.91** | 5.28 | 31 / 23 |
| seg9 + the true grace flags (the ceiling) | 6.87 | 5.27 | 29 / 2 |
| seg10, its grace attribute alone | 7.16 | 5.32 | 412 / 455 |
| seg10 + grace in the counting | 7.15 | 5.28 | 418 / 447 (28 / 9 against seg10 alone) |

The counting choice takes 0.07 of the 0.11 any grace fix can gain. Its losses are one flaw: the test compares grace with "not there",
so a chord the detector is sure of and reads 0.12-0.19 grace becomes a grace note whenever the counting drops it, and the counting
does drop real plain chords (samples_6801790_p3-s2, unprinted triplets, 6 points worse). The comparison it needs is grace against plain
dropped by a counting mistake, whose rate is not measured yet. seg10 is worse overall (7.16): its grace weighting does not pay for
detector variance elsewhere (beamed chords whose stem was not found 106 -> 211, tuplets closed short 1,127 -> 1,293). seg9 stays.

**How often the counting drops a chord** (2026-11-27, 14:00; `drop_rates.py` in the session scratchpad: every detected chord on dev,
seg9, grace by size, truth-matched). A plain chord read as surely plain (grace under 0.05) is dropped 0.11% of the time (51 of 48,041
rows). A doubtful one (grace 0.05-0.95) is dropped 30% of the time (37 of 123), a doubtful grace chord 82% (41 of 50), a doubtful
detection with no true head 100% (17 of 17). Of the 95 doubtful chords dropped, 41 are grace, 37 plain, 17 nothing; and the grace
probability does not sort them: at 0.5-0.95, 23 plain and 23 grace. So writing a dropped doubtful chord as a grace note is right
more often than leaving it out (41 against 17 that are not there; a plain one costs about the same either way), and the loss in
samples_6801790_p3-s2 is the doubt itself: plain heads that read small (a song's narrow heads, against a likelihood ratio measured over
all songs) lose a third of their weight in the count. The size likelihood is overconfident there; what is left to gain is at most
0.04 (6.91 against the true flags' 6.87), on about 100 chords. Left as is.

**First real-scan measurement** (2026-11-27, 14:10; measurement only, nothing trained on scans). OLiMPiC's scanned twins of the 1,413
dev systems (`assembly/build_scan_dev.py`: staves found on the scan by seq.staves.system_staves, each scan scaled to an interline of
20 px, the middle of the detector's training range; scans run from 5 to 48 px; 1 of 1,413 with no staves found), same gold:

| | renders | scans | one-voice renders | one-voice scans |
|---|---|---|---|---|
| the pipeline (seg9, trained on renders only) | 6.91 | **44.70** | 5.28 | 42.52 |
| the reader (dpo_control, trained with scans) | 4.23 | 5.41 | 3.22 | 4.14 |

The detector does not carry to scans (beamed chords with no stem found 106 -> 8,449; bars with no time signature read 29 -> 1,887). The
user (14:00): scans wait for labelled scan positions, which is solvable; the engraved gap is what decides the architecture. The scan run
had the writer's clef and barline changes, the render run (6.91) not.

**Where the engraved gap is** (2026-11-27, 14:30; every charged edit of seg9 + grace and of the reader on all dev renders, by page).
`e2e_failures.py` with seg9: of 3,078 one-voice bars, 192 wrong (6.2%; seg6 had 14.4%): durations misread 42, alterations 30, steps
or octaves 25, heads missed and invented 24, bar count 18, printed tuplets read plain 18, assembly alone 15, heads invented 13, missed 7.
The gap to the reader is concentrated: on the 547 one-voice systems, 5 of 81 songs carry 61% of it (6801790 1,141, 4985973 923 (nine-
tuplets), 6007571 324, 6581327 289, 6389103 277) and 10 pages 41%; elsewhere the pipeline is worse on 381 pages by a median of 6 cost
units (slurs, arpeggio marks, clefs, barlines, repeats, tremolos), better on 75. On all of dev, 5 songs carry 37%. Notes inserted and
voices deleted on one-voice pages are 273 and 63 edits on 57 pages, most on those songs. Beam edits sit on the same pages (81% of
their cost), as hooks where a neighbour in the group was read longer or moved: downstream of the bar not counting out. The
"expressions" the pipeline does not write are arpeggio marks (941 of 1,139), not detected.

**Clef changes and barline styles written** (2026-11-27, 14:40). A clef goes by its staff's seated events in the bar it is drawn in:
before them at the bar's start, after them at the next bar's start (where engravers draw the next bar's clef, before the barline, and
OLiMPiC's MusicXML has it), between them at the next one's onset (`write_musicxml.clefs_by_bar`; before, every clef went at its bar's
start and a second one in a bar was lost). A first version, taking each clef to the next seated event on its staff anywhere, moved a
system's opening clef to the first bar its staff has notes in (samples_6264558_p1-s1, +4.0) and crashed on a clef read on a third staff
(now counted and left out). A barline's style from its strokes in the barline mask (`read_barlines.barline_style`): two strokes, thin
(under 0.4 interline) or thick, give light-heavy, light-light or heavy-light (true masks: a final barline's thick stroke 0.47-0.55
interlines, thin ones 0.08-0.27). **All of dev: 6.91 -> 6.64** (one-voice 5.28 -> 5.01), 385 better, 25 worse (the worst +0.7).

**The counting kept timings that could no longer fill the bar** (2026-11-27, 14:55; `assemble_model3.least_still_to_come`,
`best_per_state`). samples_6801790 (the song with the largest gap to the reader): bars of 24 unprinted sextuplet 32nds, each needing two
thirds of its drawn length. The onset head prefers the plain 32nd grid, so those timings led the beam (TIMINGS 64) until the bar
overflowed, by when the one that fills had been pruned; no timing counted out and the bar fell back to the model's own, as voices.
Now a timing is dropped once its lanes' ends plus the least their later columns must take (each later column with a sure event: two
thirds of the shortest reading) pass the bar, and of timings reaching the same state (lanes' ends, last column's time) only the
likeliest is kept; both exact. **All of dev: 6.64 -> 6.58, one-voice 5.01 -> 4.84**; 8 better (6801790 -97 in all; four systems
-16 to -31), 8 worse (at most +2.5: bars mixing triplets and plain notes, where the counting now finds a different per-note mix;
the gold makes whole beam groups triplets).

**An unprinted tuplet spans whole beam groups** (2026-11-27, 15:10; `assemble_model3.group_ratio_change`). In OLiMPiC's gold (3,000
systems), 45 of 21,565 beam groups mix notes in a tuplet with plain ones (0.21%). The counting now weighs a change of ratio between
a lane's consecutive moments in one beam group by that rate (log 0.0021), a likelihood, not a rule. **6.58 -> 6.57** (one-voice 4.84
-> 4.83), 12 better, 3 worse (the worst +3.0, samples_4985973_p2-s3, the nine-tuplet song). The search state is now a NamedTuple
(`Counting`); checked identical on the GPU over song 6801790's 24 systems (CPU and GPU readings differ by themselves: 4 of 12 systems
on another song, so equivalence checks must stay on one device).

**Key changes within a system written** (2026-11-27, 15:40; `write_musicxml.keys_by_bar`, `score_pipeline.key_fifths` now every
signature on the upper staff). Each signature by the bar it is drawn in: before the bar's first seated event, at its start (the
system's opening one, or a change after a barline); after its last, at the next bar's start; between notes or after the system's last
bar (a courtesy signature), counted and left out. **6.57 -> 6.54** (one-voice 4.83 -> 4.80), 26 better, 1 worse (+0.28). Grace
slashes and ottava lines stay unwritten: 37% of OLiMPiC's grace notes are slashed (2,198 of 5,881), so the writer cannot guess, and
the detector has no slash attribute and no ottava class (1,502 octave shifts in the gold). Both need a detector retrained, which by
seg10's run-to-run variance (6.98 -> 7.16) can cost more than these two are worth (about 0.3% of the cost); they wait for a detector
retrained for something larger (arpeggio marks 2.9%, tremolos 0.7%).

**What is left, by kind** (2026-11-27, 15:50; every charged edit of pipeline_seg9_keys at 6.54 and of the reader, cost units). All of
dev: pipeline 36,806, reader 24,093. Notes and voices (bars not counted out, heads missed or invented) 11,458 against 5,176 (one-voice
2,057 against 234: most of the gap is on multi-voice systems); directions 5,014 against 5,006; tuplets 3,460 against 4,749 (the pipeline
better); beams 3,124 against 330 (one-voice 884 against 8); slurs 2,666 against 1,220; bars 2,507 against 2,031; dynamics 1,709 and
hairpins 1,059, alike in both (neither writes them); pitch and accidentals 1,520 against 958; ties 1,400 against 394; arpeggio marks,
fermatas and ornaments 1,154 against 181; articulations 673 against 433; barlines and repeats 276, tremolos 270; grace 138 against 417.
The open questions this leaves are in TODO.md.

**What "beams wrong" means, and why** (2026-11-27, 16:30; TODO open question 3). musicdiff charges a note's beam per level (start,
continue, stop, partial). On one-voice systems (884 cost units, the reader 8): a note with only a partial (hook) at the first level, or
no beam at all, where the gold has a line, 557 (63%); a level missing or extra (the note read another length) 210 (24%); the first
level ending or starting where the gold continues 76; deeper levels 35. By true beam group (`beam_groups.py` in the session
scratchpad: each gold beam group of two or more chords on the 60 one-voice systems with the most beam cost, against the reading, by the
first thing wrong; CPU, the meter not carried between systems): 310 of 415 right; of the 105 wrong, the detector's `beamed` attribute
read a chord unbeamed, so the bridge never looked for its beam, 41; the group's chords on different blobs of the beam mask 23; its
chords in different voices 18; a stem found with no beam line near its tip 8; a chord dropped by the counting 5; two groups on one
blob 5; grouped right with a wrong beam count 5. The bridge now looks for a beam from every stemmed chord (a chord is beamed where its
stem's tip meets a beam line, `detected_bars.as_event`): 349 of 415 right, the attribute's 41 gone, no group newly joined on these
systems. On all of dev: pending (grouper12 with it, after grouper13's run, which has it too). The grid change alone (grouper12, a
printed 9 read as eight ninths, divisions 10,080): 6.54, unchanged.

**Beam groups: pieces joined through their stems** (2026-11-27, 16:55; `detected_bars.beam_groups`, the user's notion of a group).
A group's beam lines are drawn apart, so each is its own piece of the beam mask, and a note joined the piece its stem's tip met first;
where the tip was placed a line off (four close lines of 32nds, 4985973; two-line groups, steep or across staves), notes of one run
were read as several groups. Now pieces one stem runs through (BEYOND_TIP past its tip to BEAM_SPAN inside it) are one group, and every
event takes its group's id (tuplet numbers too). On the 60 systems: groups on different pieces 23 -> 14 (the rest are one line broken
in the mask where it crosses a staff line or stem, 6491377's short slanted 16ths, out of reach of this); right 349 -> 348, as the joined
groups, most in 4985973, now fail downstream (in different voices, beam count wrong): the nine-tuplet bars that do not count out on
grid 24. Both dev runs queued (grouper13, then grouper12) have this change and the beam lookup from every stem.

**The finer grid and the beam fixes on all of dev** (2026-11-27, 16:45). grouper12 with the beam looked up from every stem and the
pieces joined through stems (`pipeline_seg9_beams`): **6.54 -> 6.35**, 151 better, 20 worse; one-voice 4.80 -> 4.86 (4985973 +29.8,
its joined 32nd runs now failing to count on grid 24; 6264558 +17.7, not looked at yet); 5001716 -117. grouper13 (grid 72, grouper12's
recipe; its own dev check 99.1% of bars grouped exactly, grouper12's 99.5%) with the same (`pipeline_seg9_g13`): **6.35 -> 6.28**,
one-voice 4.86 -> 4.76, 176 better, 121 worse (6801790 -37, 4985973 -24, 5001716 +51, 6581327 +19): a gain with a retrain's spread.

**Beam lines joined by unbroken collinear ink** (`detected_bars.beam_lines_joined`, the user's heuristic). Each piece of the beam mask
as a straight band (each column's middle row fitted with a line); two pieces join where the gap between them is at most 3 interlines,
their slopes are within 3 degrees, each one's line carried across the gap meets the other's end within a quarter interline, and in
every column of the gap the page is dark (under 128) across 0.7 of the beam's thickness. On the 60 one-voice systems: 13 joins; groups
on different pieces 14 -> 4, right 348 -> 358 of 415, groups on a piece with another group's notes 6 -> 6 (none made). Dev runs queued
after the fine-tune (seg9 with grouper12 and grouper13).

**Onsets between the grid's steps** (2026-11-27, 17:15; the user's question of a variable grid, answered another way). The counting
builds onsets exactly from lengths; the grid only scored them and threw out any onset off it. Now any exact onset is kept and scored by
the onset head interpolated between the steps around it (`assemble_model3.onset_score`), and the writer takes its divisions per system,
3,360 or what the onsets need beyond it (`write_musicxml.system_divisions`). On grid 24 this admits quintuplets (fifths of a quarter)
and septuplets as well as nine-tuplets. **Song 4985973's nine-tuplets are not a grid problem**: the detector does not read their 9
(no tuplet digit found on samples_4985973_p1-s2 at any threshold; two printed). seg_train11 holds 3 printed 9s in 3 songs (3s 13,972;
6s 1,328; 5s 132); dev's 17 are all in this song. Unread, the notes stay plain 32nds that no grid fits. The ink runs queued carry this
change too (the code is read when each run starts); the two are told apart by edit kind.

**Can a fine-tune keep beams whole across staff lines?** (2026-11-27, 17:15; `segmentation/beam_finetune.sh`, `train_seg_attr.py
--init --max-lr --beam-over-staff`). The beam target is whole there (6.1% of training beam pixels are staff line too). seg9's weights,
3,000 steps at max learning rate 1e-4, beam pixels that are staff line too weighed 10 in the mask loss (about 25 minutes). On the first
300 dev systems (`beam_breaks.py`, session scratchpad): beam pixels on staff lines recovered 97.86% -> **99.63%**, all beam pixels
99.30% -> 99.63%, beam precision 99.95% -> 99.90%, **true beam lines in two or more pieces 32 of 2,740 (1.17%) -> 14 (0.51%)**.
Keypoints unchanged (full dev at 0.3: recall 99.57%, precision 99.28%; seg9 99.59 / 99.22). Feasible; the pipeline on all of dev with it
(grouper12, the ink rule and interpolation on) is next, against seg9 with the same.

**The ink rule, interpolation and the fine-tune on all of dev** (2026-11-27, 17:45). seg9 + grouper12 with the ink rule and
interpolation (`pipeline_seg9_ink_g12`) against the beam fixes alone (`pipeline_seg9_beams`): **6.35 -> 6.35**, one-voice 4.86 -> 4.85,
41 better, 51 worse; by edit kind, beams 2,391 -> 2,345 (the ink rule), tuplets 3,366 -> 3,498 (interpolation: off-grid onsets let the
counting take wrong fills, and with the 9 unread it gains nothing). **Interpolation reverted** (the counting keeps grid onsets only;
the writer's per-system divisions stay, exact and harmless); the ink rule alone queued. **The fine-tuned detector** (`seg9_beamft.pt`,
same code): 6.35 -> 6.39, one-voice 4.85 -> 4.77, 211 better, 247 worse; beams 2,345 -> 2,416, tuplets +73, notes and voices -52. The
broken lines it mends (32 -> 14 on 300 systems) do not show through a retrain's spread, as with seg10: not adopted; its recipe goes into
the next detector retrain, with synthetic crossings (the user: symbols drawn across lines, TODO open question 5).

**The ink rule alone** (2026-11-27, 18:15; seg9 + grouper12, interpolation reverted, `pipeline_seg9_inkonly`): **6.35 -> 6.34**,
one-voice 4.86 -> 4.84, 10 better, 2 worse; beams 2,391 -> 2,329, tuplets 3,366 -> 3,374. Kept. With grouper13 and interpolation
(`pipeline_seg9_ink_g13`): 6.28 -> 6.29, interpolation's tuplet cost again cancelling it. The beam work, written up with images for the
user: https://claude.ai/artifact/SDFRbxiChfYGrXR3NjzUpv

**What is going wrong with arcs** (2026-11-27, 18:40; TODO open question 4; `arc_check.py` in the session scratchpad: every true arc on
all of dev, seg9, against the bridge's arcs, by the first thing wrong). 7,630 true arcs: slurs 2,913 of 4,501 right (65%), ties 2,236 of
3,129 (71%). Wrong: **its ends on different pieces of the arc mask 1,079** (572 slurs, 507 ties; two kinds seen: an arc cut where it
crosses a barline or a stem, the ties across a barline in samples_6583512_p3-s4; and an arc whose start keypoint sits on a small
fragment broken off its thin tip, samples_6583512_p1-s3, so the commonest piece near it is not the arc's body); **right notes, wrong
kind 639** (slur read as a tie 374: 357 between chords whose own heads share a pitch and are adjacent, which geometry cannot tell
from a tie; tie read as a slur 265: 258 where another chord stands between on the staff, another voice's, which the bridge cannot
see); one end attached to another note 281; start paired with another end 169; joining a note on another system 134; an end or a
note not detected 179. Found arcs joining no true pair: 435 slurs, 18 ties. **Ties now decided after assembly**
(`write_musicxml.arc_kind`): a tie where the two share a note and the second is the next event in the first's voice, else a slur (the
bridge's guess where either is not seated); dev run pending.

**Ties decided after assembly, on all of dev** (2026-11-27, 18:55; `pipeline_seg9_ties`, seg9 + grouper12 + the ink rule): **6.34 ->
6.29**, one-voice 4.84 -> 4.84, 111 better, 43 worse (the worst +1.41, samples_6654137_p2-s1: a tie across a barline whose notes have
different voice ranks in the two bars, written as a slur). Tie cost 1,428 -> 1,285, slur cost 2,653 -> 2,538. Kept.

**Arc pieces joined through ink** (2026-11-27, 19:20; `detected_bars.arc_pieces_joined`). Each piece of the arc mask by its two tips
(the middle row of its outermost column, the slope over its last half interline); a piece's right tip runs on into another's left tip
where the gap is at most one interline, the directions turn at most 25 degrees, each tip carried across meets the other within half an
interline, the page is dark along the line between them, and no arc end or start is read within 0.6 interline of the gap (where one
arc ends and another begins over a notehead). On all of dev (`arc_check.py`): right slurs 2,913 -> 3,051, right ties 2,236 -> 2,487;
ends on different pieces 1,079 -> 558; found arcs joining no true pair 453 -> 493. Dev run pending.
On all of dev (`pipeline_seg9_arcs`): **6.29 -> 6.19**, one-voice 4.84 -> 4.77, 232 better, 41 worse (the worst +5.3,
samples_5026077_p5-s1: one extra tie, and musicdiff replaces the whole bar). Tie cost 1,285 -> 1,018, slur cost 2,538 -> 2,480. Kept.

**Arc ends attached by heads and stem** (2026-11-27, 19:50; `detected_bars.chord_reach`, `distance_to_chord`). Of the arc ends attached
to another note, the end lay a median 4.3 interlines from its true head and 3.6 from the chosen one: a slur's end sits by the stem's
tip as often as by a head. Now the nearest chord by its heads and its stem as the mask draws it. Arc check: right slurs 3,051 -> 3,183,
ties 2,487 -> 2,486, false arcs 493 -> 424. All of dev (`pipeline_seg9_attach`): **6.19 -> 6.15**, one-voice 4.77 -> 4.76, 151 better,
77 worse (the worst +12.2, samples_5098715_p4-s2, not looked at yet). Kept for now. Every model's job and every rule with its measured
effect: https://claude.ai/artifact/8RywQkeEFWSD2Be27s8DVG

### 2026-11-28

**Rule audit** (00:00-04:30; scratchpad `ablate.py`, `mess.py`, `audit.py`, `fires.py`). Each rule patched off in-process on all 1,413
dev systems (GPU, deterministic), the cost change split by edit kind into the rule's own target and everything else (musicdiff's whole-bar
swaps kept apart). Against 6.15:
- Worth most: chords at 1.4 interlines (8.03 at 1.0, 9.07 at 1.8), time signatures 8.96, beams of more than one level 8.07, marks 7.08,
  stem tip 6.85, unprinted triplets 6.65, stem count 6.63, grace notes at all 6.44, explained timings 6.37.
- Harmful: rests joined to beam groups, 6.13 without (4 systems better with it, 21 worse; 189 cost elsewhere, notes). 40 of the 90
  rests it joins are wrong.
- Messy: grace notes as written (794 elsewhere, 598 of it beams); grace by head size (180, beams +171) and by counting (183); beam gate
  (103); staff override (96, 55 systems better against 61 worse); stem count (365 better, 237 worse).
- Redundant: one beam per search state (6.15 without; worth 0.012 only with bar-fill pruning off); the bridge's tie/slur call (0.008
  once the writer decides ties, against the writer's 0.074). Low worth for how often they fire: merged clef/key peaks (322 merges,
  0.01), beam ink (16 joins, 0.009), time rule (58 uses, 0.007).
- Pairs: the beam gate, beam groups and beam ink add up (pair within 0.007 of the sum), as do the two arc rules and the two fallbacks.
  Grace by counting acts only on chords the head size puts in doubt; second lengths are worth 0.040 with the doubtful drop, 0.008
  without.
- Completeness (truth audit, 471 dev systems): beam groups whole 98.8%, black-head lengths 98.6%, printed tuplet ratio 93.9%, rests
  found 98.4%, arcs joined right 85.2%, clefs 99.0%, keys 98.5%, pitch 99.4%, grace 159/160, time signatures 61/61. The counting
  fills 1,123 of 1,881 bars; of the 758 left to the fallback, 530 are multi-voice and 165 one-voice bars that come up short.

**Scored with whole-page bar alignment from now on** (09:30, with the user; Problem Review, bar-level edits on one-voice systems:
https://claude.ai/artifact/3dzZN8WwhNcB53cC3TrzzV; Solution Review, repeated-bar mismatch: https://claude.ai/artifact/XRMEHRoR1hRXGMQZQiiF3A).
The protocol has made `--whole-page-alignment` the headline since 2026-11-18, but `score_pipeline.py` and `reader_baseline.py` never passed
it. musicdiff pins identical bars first; among repeated bars it strands a bar that differs by one unwritten dynamic, and charges it as
a whole bar deleted and inserted (samples_6264558_p6-s2: 59 units where pairing costs 1). On one-voice dev that was 1,068 units on 18
systems, 0.42 of 4.76; on all dev 2,018 units on 40 systems. musicdiff's own DP over the whole part pairs all 40 affected parts right,
never costs more on any system, and takes at most 0.7 s a part. The reader pays it too (689 units, 15 one-voice systems), so the gap to
it moves only 1.54 -> 1.47 on one-voice. Headline / authors': pipeline **5.84** / 6.15 (one-voice **4.34** / 4.76), reader 3.95 / 4.23
(2.87 / 3.22). Writing gold's own marks into our output would have removed 94% of it under the authors' matching (`bar_pairing.py
--marks`). Both scripts now score through `scoring.py` (headline `results_whole_page.json`, authors' `results.json`); the rule audit's
runs are being rescored and re-dumped on the headline.

**Rule audit restated on the headline** (10:30): all 55 ablation runs rescored with whole-page alignment and their edits re-dumped
(`all_ops.py` now pins the same alignment). No verdict changes; the largest change in a rule's worth is 0.08 (beams per level +1.92 ->
+2.00; tuplet numbers +0.14 -> +0.20). Rests joined to beam groups still harmful (5.81 without), one beam per search state still redundant.
Per problem, all its rules off: beams +7.96 (no beams at all), bars and meter +2.91, tuplets +1.13 (rules cover each other: singles add
to 0.65), marks +0.95, arcs +0.72 (singles 0.23), lengths +0.55, counting +0.39, grace +0.31, pitch context +0.26.

**Missed barlines on scans** (10:15; Solution Review https://claude.ai/artifact/RcR65tTpKgXuhUg8MsaPWc): on renders 8 of 3,962 true
barlines missed; on OLiMPiC's scans of dev 635 of 1,412 systems have fewer bars than gold. BAR_COVER 0.6 -> 0.3: dev 8 -> 4 missed, no
false; scans 774 -> 1,068 systems with the right bar count, 3 -> 6 with too many. Not changed yet.

**BAR_COVER 0.3 on scans** (12:55, the user's OK; scratchpad `scan_cover.py`, read_barlines patched in-process, code unchanged): OLiMPiC's
scans of dev at today's code, headline 44.07 -> **38.59** (one-voice 41.90 -> 36.76; 485 systems better, 19 worse; authors' matching
44.13 -> 38.65). Renders not yet rerun at 0.3 (the CPU check said 8 -> 4 missed barlines, none false). Not changed in the code yet.

**Gap to the reader by cause** (12:00; Problem Review https://claude.ai/artifact/NFSSLDCB7rGAVJ4VrRvTEk, scratchpad `gap_by_kind.py`):
one-voice headline 4.34 vs the reader's 2.87. Bars that don't count out +0.83, beam levels +0.29, arcs +0.28, arpeggios never written
+0.24 (no detector class), smaller kinds +0.21; tuplets -0.29 and grace/articulations -0.09 in our favour. Solution Review (phase 1):
https://claude.ai/artifact/SrnGJBTyiYwVsGokCXsDag. Next: oracle gains over a rules-off baseline (`oracle.py`), Problem Review
https://claude.ai/artifact/WYWTgb52f2evXYxipQP28T.

### 2026-11-28 13:58 — Shown and hidden tuplets are separate concepts
From now on, shown tuplets (number printed: the detector's job) and hidden tuplets (no number: the counting's job) are separate everywhere: in reviews, cost tables, oracles and code. Dev renders have 7,822 tuplet notes shown and 3,564 hidden. The oracle runs split them (`shown-tuplets`, `hidden-tuplets`). The all-oracles run had already used the combined one, which is the same as both together.

### 2026-11-29 09:27 — Solution Reviews for lengths, detection and bars; a new meter cause on scans
All measured against the rules-off baseline (`oracle.py`'s FIDDLY_RULES off), OMR-NED Voicing with whole-page alignment: renders
5.73 one-voice / 6.85 all-dev, OLiMPiC's scans of dev 40.68 / 43.15. Scratchpad scripts only; nothing changed in the repo code.

**Bars** (https://claude.ai/artifact/7C9C7XAiGpcJSr65ZLnwQM; `bar_candidates.py`): chosen rule = staves' mean barline cover 0.35 and
every staff 0.1. Scans 40.68 -> **33.46** (189 better, 6 worse; right bar count 774 -> 1,157 of 1,412, too many 3 -> 13), renders
5.73 -> 5.56 (5 better, 0 worse), all-dev 6.85 -> 6.74. Mean 0.4 without a floor gains 7.76 on scans but makes 14 worse; every false bar
read by eye is a stem with ~0 cover on the other staff. Ink confirmation 7.28 (8 worse), every staff 0.3 5.48. A beat-count split is
about 2 right to 1 wrong on one-voice scans (111 / 56), so not a rule.

**New cause: voice-staff time digits on piano-vocal scans** (`meter_candidates.py`): each system's crop catches the voice staff's time
digit above it, and `read_meter.time_signatures` gives it to the nearest piano staff, so 12 songs read 42, 24 or 43 quarters a bar. Ignoring
digits more than 3 interlines from every staff (certain: a time digit sits inside its staff): scans 40.68 -> 38.91 alone, 31.50 with the
chosen bar rule (215 better, 10 worse); renders unchanged. The worse systems are led by 6801790, where the piano's top "2" was missed
(read as a 0.14 "9") and the stray "4" had given 4/4 by luck.

**Lengths** (https://claude.ai/artifact/AuiZts3dbYEUx4rajZEvuW; `length_candidates.py`): on renders the learned combiner +0.92 and the
guarded beam count +0.90, but on scans every mask-trusting reading loses 0.29–1.36; the beam mask marks ink, not beam lines (the count
finds nothing on 22–66% of scan notes against 0.3% on renders). Chosen: retrain seg9's length head, keep the detector's type meanwhile.

**Detection** (https://claude.ai/artifact/9Z5mCLZhxcGdQhF2baMAjS; `detection_parts.py`, `detection_candidates.py`): family oracles rests
0.09, shown tuplets 0.06, heads 0.04, signs 0.01, marks 0. Chosen: merge split peaks (signs, rests, whole heads), +0.09 on renders
(25 better, 2 worse), with the tuplet 9s folded into the next retrain. The whole-head merge is suspect on scans (worse systems 52 -> 67),
so on scans ship the sign and rest merges without it until checked.

**Found on the way, not fixed:** `write_musicxml.system_divisions` misses some sounding lengths with 9-tuplets (worked around with 10,080
divisions in the scratchpad); the repo's TRUE_BARS / TRUE_METER / TRUE_PITCH flags are wrong or unwired.

### 2026-11-29 13:00 — Lengths split by cause; 32nds read one beam short
Problem Reviews: lengths https://claude.ai/artifact/HZYbNg8XrypiadNSDUbHfD, 32nds https://claude.ai/artifact/AHhBmPjP9Pz7zGp99V98YX.
Oracles over the rules-off baseline (scratchpad `length_types.py`: true lengths for chosen notes only), one-voice renders 5.73: by true type
32nds +0.53, 16ths +0.27, eighths and longer +0.24 (sum 1.04 of the whole 1.05). Beamed heads 1 interline or more from their group's
beam-side head +0.92 (88%). 32nds are 457 of the 902 type errors (48.6% of 941 misread), and the error rate climbs with the head's
distance from the beam (`length_reach.py`): 9% at the beam-side head, 70% one interline away, 91% at two, 209 of 209 at three; 16ths 3% to
22%. The detector's view reaches about 5 interlines (a theoretical receptive field near 200 px; estimate), short of a far 32nd's third
beam. Not training data: half of seg9's 12,013 beamed training 32nds sit as far. Two engraving patterns: broken-chord figures (a low note
on a long stem between chords at the beam: 6801790, 6598624; 0.46) and nine-tuplet runs under a flat beam hung below the staff
(4985973; 0.11). True 32nds make 4985973 p3-s4 21.2 worse: plain 32nds overfill a nine-tuplet's beat and grid 24 cannot place ninths.

### 2026-11-29 20:30 — 32nds: a wider receptive field fixes far note types
Solution Review https://claude.ai/artifact/NUnekEATsb4KFpPnZ53C1s (Problem Review https://claude.ai/artifact/AHhBmPjP9Pz7zGp99V98YX).
Rules-off baseline, OMR-NED Voicing with whole-page alignment, both sides scored with `--slurs-by-onset` (the charge the 5.73 / 6.85
baselines used; the default changed at 17:45). Scratchpad `sr32/` only; nothing changed in the repo code.

seg9 misreads far 32nds on its own training pages too (89% wrong at 3 interlines from the beam-side head, 31% of all 12,507), so it is
reach, not data. Error tracks stem length: 1 of 398 dev 32nds wrong under 4.5 interlines head to tip, 270 of 270 at 7 or more; 99% of
32nd stems are within 8.0. Off the head the type channel says 32 for every type (88% of eighths at 7/8 up the stem): no read-off.

Two 4,000-step fine-tunes from seg9 on seg_train11 (66 min GPU): **wide** (residual dilated 3x3 block, dilations 2/4/8, on the bottleneck,
zero-initialised; +448 px field) and **stem paint** (duration target painted along each true stem, read at 0.375-0.75 of the stem).
Wide: one-voice 32nds wrong 508 -> 10 of 1,153 heads (16ths 507 -> 13, eighths 616 -> 16); OMR-NED one-voice 5.73 -> **4.61**, all dev
6.85 -> **6.22**; 0.47 of the type-32 oracle's 0.53 on its 25 systems; detection 99.57% / 99.23% at 0.3 (seg9 99.59 / 99.22); bar counts
1,404 both (3 gained, 3 lost: 4985990 p4-s2 misses 4 barlines, 0.3 -> 70.1). Scans: 43.15 -> 42.27, one-voice 40.68 -> 39.66, 32nds
written 880 -> 1,219 (gold 1,792), bar counts right 774 -> 818, but 696 systems worse against 693 better. Stem paint: renders 4.90 one-voice,
scans one-voice worse (41.17): no stem found on 12% of scan heads. Chosen: the wide block, with a second seed and the barline losses read
before adopting.

Also: grid 72 (grouper13) is worse with true 32nds (one-voice 5.27 against grid 24's 5.21) and writes no 9:8 tuplets, so 3.3 stays open;
bars with misread 32nds always overflow, but in 37 of 71 tuplets hide which notes are short, and 32 is an alternative for 31% of them.

### 2026-11-30 20:15 — 32nds: the wider reach adopted (seg9_wide)
Retrospective https://claude.ai/artifact/Man22wkwE1wfAbKFZE9X3H (Solution Review https://claude.ai/artifact/NUnekEATsb4KFpPnZ53C1s).
The user adopted 2.2 before the barline check and second seed. The review's checkpoint and `sr32/` were lost in the 06:20 reboot, so
`WiderReach` (residual 3x3 convolutions dilated 2/4/8 on the bottleneck, last one zero-initialised) is now in `train_seg_attr.AttributeUNet`
by default; `load_detector` tells old checkpoints by their weights; `--init` loads seg9 into it (`fine_tune_start`). `seg9_wide.sh`:
4,000 steps from seg9 on seg_train11, one-cycle 3e-4, seed 0 (6.5 h on a shared GPU). Full dev: recall 99.59%, precision 99.23%,
duration 99.73% (seg9 95.0%), as the review's model.

Today's shipped pipeline (rules on, grouper12), today's scorer (whole-page, slurs by note, voice-pairing fix), seg9 -> seg9_wide, each
with its calibration: renders all 5.83 -> 5.91, one-voice (549, recomputed from gold) 4.44 -> 4.42; scans 44.03 -> **42.86**, one-voice
41.86 -> 40.20, bar counts right 774 -> 832. The review's render gain (5.73 -> 4.61) was rules-off: with rules on, renders already write
1,986 32nds (gold 1,928). The render cost is four systems losing barlines (+0.10; without them 5.84 -> 5.83, one-voice 4.46 -> 4.25): the
review's three again plus 5652250 p2-s3, all where one staff's barline cover drops to 0.41-0.65 under BAR_COVER 0.6; the Bars review's
mean 0.35 / every staff 0.1 rule would keep them all. Also 6801790 p3-s1 2.2 -> 30.4 (same types, the treble split into voices; not
traced). Kept, with follow-ups: the bar rule, 6801790 p3-s1, a true second seed.
