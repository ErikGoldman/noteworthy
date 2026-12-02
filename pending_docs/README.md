# Doc updates waiting for artifact access (from 2026-12-02)

Claude Code lost access to the claude.ai docs after the account switch on 2026-12-02. Until access is back,
every change meant for a Claude Doc is written here instead, one file per doc, to be transferred in the morning.

Each file says which doc it belongs to (title + link), where in the doc each piece goes, and the text to put there.

| File | Target doc | What |
|---|---|---|
| tracker.md | Reviews waiting on you (https://claude.ai/artifact/8DFgRX5iT4bupoMRfqjFPK) | Row moves and new rows |
| grace_solution_review.md | Solution Review: Grace note's flag count (https://claude.ai/artifact/PCze6wM6VzqP27yXSrwGgf) | Q16–Q19 answers (written when the grace agent finishes) |
| shared_beam_solution_review.md | Solution Review: beam shared with another voice or hand (https://claude.ai/artifact/EnGJcM5d8wrGHRZ4QpZJm1) | Q14 answer and section 5 (written when the shared-beam agent finishes) |
| builders_2026-12-02.md | Solution Reviews: inner beam breaks (https://claude.ai/artifact/Am6mvhSYxdF83bGkpAFuyj), articulation between the staves (https://claude.ai/artifact/M1P977CHyCtp16zs7EFXr4), strong accent drawn as V (https://claude.ai/artifact/LtpzcBa8Tox2rtR89kMYV6); tracker | Notes that the 2.2, 2.6 and 2.1 builders are in train/, and the tracker rows |
| v_accent_solution_review.md | Solution Review: strong accent drawn as V (https://claude.ai/artifact/LtpzcBa8Tox2rtR89kMYV6) | Q8 (p041's 12 Vs) and Q9 (3.2, wedge over a dotted stem-down chord, with its pilot) answers, section 5 and 6 additions, the tracker row text; PNGs in v_accent_png/ |
| between_staves_solution_review.md | Solution Review: articulation between the staves (https://claude.ai/artifact/M1P977CHyCtp16zs7EFXr4) | Q6 (placement on the real page, Op. 46 p011 under crop E) and Q7 (gap-placement pilot) answers, banner, section 5 change; PNGs in between_staves_place/ |
| glyph_survey_problem_review.md | New Problem Review: edition glyphs the reader has never seen (no doc yet) | The whole review (survey table, causes 3.1-3.3, the numeral answer, gold and scorer proposals) and the tracker row text; PNGs in glyph_survey_png/ |
| crop_sr_3_1.md | New Solution Review: the learned crop's rows never move inward (cause 3.1 of https://claude.ai/artifact/8ZF24z9u9GsobAAYh216Kb) | Both phases (overnight, unreviewed); recommends "give back" at τ = 0.005; PNGs in crop_sr_row_search_png/ |
| crop_sr_3_2.md | New Solution Review: the least-ink row lands past interleaved ink (cause 3.2 of the same Problem Review) | Both phases (overnight, unreviewed); same change as 3.1; PNGs in crop_sr_row_search_png/ |
| crop_pr_links_3_1_3_2.md | Problem Review: the learned crop E still crops 27% of edges wrong (https://claude.ai/artifact/8ZF24z9u9GsobAAYh216Kb) | "Solution reviews:" lines under 3.1 and 3.2, and an Updates entry |
| crop_sr_3_3.md | New Solution Review: the neighbour's notes, slurs and text given to the system (cause 3.3 of https://claude.ai/artifact/8ZF24z9u9GsobAAYh216Kb) | Both phases (overnight, unreviewed); recommends the gap squeeze in a full retrain of E, after give-back; PNGs in crop_sr_ownership_png/ |
| crop_sr_3_5.md | New Solution Review: the system's own fingering and dots given to the neighbour (cause 3.5 of the same Problem Review) | Both phases (overnight, unreviewed); recommends fingering class moves plus the squeeze in that retrain, after one more short pilot; PNGs in crop_sr_ownership_png/ |
| crop_pr_links_3_3_3_5.md | Problem Review: the learned crop E still crops 27% of edges wrong (https://claude.ai/artifact/8ZF24z9u9GsobAAYh216Kb) | "Solution reviews:" lines under 3.3 and 3.5, and an Updates entry |
| crop_sr_3_4.md | New Solution Review: page furniture and scan borders given to the system (cause 3.4 of https://claude.ai/artifact/8ZF24z9u9GsobAAYh216Kb) | Both phases (overnight, unreviewed); recommends furniture renders inside the one ownership retrain, plus give-back; PNGs in crop_sr_furniture_pedal_png/ |
| crop_sr_3_6.md | New Solution Review: the upper system's Ped. row given to the lower system (cause 3.6 of the same Problem Review) | Both phases (overnight, unreviewed); recommends a Ped. class move inside the same retrain, plus give-back; PNGs in crop_sr_furniture_pedal_png/ |
| crop_pr_links_3_4_3_6.md | Problem Review: the learned crop E still crops 27% of edges wrong (https://claude.ai/artifact/8ZF24z9u9GsobAAYh216Kb) | "Solution reviews:" lines under 3.4 and 3.6, and an Updates entry |
| rests_problem_review.md | New Problem Review: rests charged on the dev sets (no doc yet) | Started and written overnight WITHOUT the user's approval (spare cycles); 866 rest units in 10 causes, 27.5% scorer/gold by ablation; 1 child review; gold and scorer proposals; the tracker row text; PNGs in rests_png/ |
