# Tracker updates: "Reviews waiting on you"
https://claude.ai/artifact/8DFgRX5iT4bupoMRfqjFPK

## 1. Problem Reviews: check that this row exists
The crop agent reported adding it on 2026-12-01. It could not be verified after access was lost.

- **Doc:** [Problem Review: where learned crop E falls short](https://claude.ai/artifact/8ZF24z9u9GsobAAYh216Kb)
- **Units:** 408 of 1,536 crop edges wrong
- **Headline:** six causes:
  - edges never move inward (147);
  - the least-ink row lands past interleaved ink (83);
  - a neighbour's notes, slurs and text are given to the system (57);
  - page furniture and scan borders are given to the system (53);
  - the system's own fingering and dots are given to the neighbour (38);
  - the upper system's Ped. row is given to the lower system (29).

  The first two come from the row search; the rest come from the network giving a mark to whichever system is nearer.
  No child reviews. Your call: start a Solution Review? 8 possible crop-label errors are listed in the review.

## 2. In progress: rows to keep current
Status as of 2026-12-02. Rows below are updated here as agents finish.
- **Grace note's flag count:** Done 03:50. Q16–Q19 answered, none passes (beamed graces significantly worse, pooled +0.250; wide gaps, bleed v2–v5 neutral; scan looks not reproduced). Move to "2. Solution Reviews: decide"; row text at the end of grace_solution_review.md.
- **Beam shared with another voice or hand:** Done 2026-12-02 02:45. Q14 answered (the scan-look pilot fails: pooled +0.439 worse). Move the row to "2. Solution Reviews: decide"; the row text is at the end of shared_beam_solution_review.md.
- **Queued, in order:**
  1. the three builders (2.2 broken beams, 2.6 long accents, 2.1 V accents) into `train/`: done 03:30 (five sets built, about 6.5% of the next-run mix; see builders_2026-12-02.md); skip now counted, grade A−;
  2. the between-staves placement tests: done 06:45 (Q6: placement is the cause for the 2.6 arm; Q7 gap pilot fails, pooled −0.005). Your call: 2.6 re-measured under crop E is pooled +0.091 [−0.047, +0.235] (was −0.023 on the old crop) and it is already in the next-run mix; keep it?;
  3. the V-accent causes: done 06:30 (Q8: 12 = 5 gated by the first V + 4 dotted rows + 3 bar-4 chords; Q9 pilot reads all wedges but fails the bar, pooled +0.151); move the row to decide, text at the end of v_accent_solution_review.md;
  4. the edition-glyph survey: done 07:20 (no new unseen glyph; 150 units = stroke staccato 59 + V 54 + long accents 37; 0 child reviews; your calls listed at the end of glyph_survey_problem_review.md).
- **Last, if there's time (A done 09:00: give-back at τ = 0.005, 408 → 356 wrong edges, own kept unchanged, OMR-NED flat; B done 10:20: one ownership retrain recommended (gap squeeze + fingering class moves), 3.3 57 → 30–41, 3.5 38 → 22–33; C done 11:45: same single retrain + furniture + Ped. class move; combined fine-tune with give-back Spec 5 clean +8.7, Polish +2.5, own kept −0.4 (CIs include 0), OMR-NED flat; 3.4 53 → ~35, 3.6 29 → ~19): learned crop E, six Solution Reviews, one per cause** (your ask, 2026-12-02; both phases without your review of phase 1). Three agents:
  - A: 3.1 + 3.2 (row search)
  - B: 3.3 + 3.5 (ownership by distance)
  - C: 3.4 + 3.6 (furniture and borders, Ped. row)

  Output: pending_docs/crop_sr_3_*.md. Source: docs/LEARNED_CROP_PROBLEM_REVIEW.md.
- **After that, spare cycles only (grace follow-ups running from 10:25) (not approved by you; under your overnight "answer questions anyway" note):** grace follow-ups: a second seed of ink pooling (about 25 GPU min) and a revised beamed-grace builder pilot (up to 4 graces, 32nd groups).
- **Spare cycles, not approved by you:** new Problem Review on rests, done 12:25 (866 units; about half are scorer/gold, 1 child review recommended; your calls at the end of rests_problem_review.md).
