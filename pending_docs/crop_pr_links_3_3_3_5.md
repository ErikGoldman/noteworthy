# Links to add to the Problem Review "the learned crop E still crops 27% of edges wrong"

Target doc: https://claude.ai/artifact/8ZF24z9u9GsobAAYh216Kb (local copy docs/LEARNED_CROP_PROBLEM_REVIEW.md, left unchanged).
Written 2026-12-02 while Claude Code had no artifact access. Each line goes at the end of its cause's section (3.x), as a
new "Solution reviews:" line (none exists yet), after the section's figure caption. Nothing else in the Problem Review
changes.

**Under 3.3 Neighbour's notes, slurs and text given to the system** (after the Czerny p059 caption):

Solution reviews: Solution Review: the neighbour's notes, slurs and text given to the system (pending_docs/crop_sr_3_3.md; link once published)

**Under 3.5 Own fingering and dots given to the neighbour** (after the Czerny p064 caption):

Solution reviews: Solution Review: the system's own fingering and dots given to the neighbour (pending_docs/crop_sr_3_5.md; link once published)

**Problem Review Updates log, newest first:**

- 2026-12-02 10:20 ET: Linked the Solution Reviews for 3.3 and 3.5. Both causes are ownership by distance and need retraining: the owner's own network pass agrees with the wrong owner on most marks. A gap-squeeze fine-tune fixes 3.3 ownership on 35 of 57 edges (control 18). Fingering class moves keep own ink on 11 of 38 3.5 edges (control 3). With gold owners plus the 3.1/3.2 review's give-back, 402 of the 408 edges come out clean. Suggested wording change for section 4's grouping (left to the user): the row-search fixes need E to stop giving away its own far marks (3.5, 3.6's reverse), not to see small dots near the staff.
