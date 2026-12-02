# Links to add to the Problem Review "the learned crop E still crops 27% of edges wrong"

Target doc: https://claude.ai/artifact/8ZF24z9u9GsobAAYh216Kb (local copy docs/LEARNED_CROP_PROBLEM_REVIEW.md, left unchanged).
Written 2026-12-02 while Claude Code had no artifact access. Each line goes at the end of its cause's section (3.x),
as a new "Solution reviews:" line (none exists yet). Nothing else in the Problem Review changes.

**Under 3.1 Rows never move inward** (after its "Examples:" line):

Solution reviews: Solution Review: the learned crop's rows never move inward (pending_docs/crop_sr_3_1.md; link once published)

**Under 3.2 Least-ink row lands past interleaved ink** (after its figure caption):

Solution reviews: Solution Review: the least-ink row lands past interleaved ink (pending_docs/crop_sr_3_2.md; link once published)

**Problem Review Updates log, newest first:**

- 2026-12-02 09:10 ET: Linked the Solution Reviews for 3.1 and 3.2 (one change for both: give back ink the network is sure is foreign, τ = 0.005: 52 edges cleaned, no own ink lost). Their Q1 corrects 3.1/3.2's "Why are we sure" bullets and section 4: the own ink the row-search ablations cut is given-away own marks (the 3.5/3.6 mechanism), marks past E's 1-interline NEAR chain, and long own slurs E's width test calls borders; small dots and marks beside the staff are at most 2 edges. Suggested wording for those bullets is in the reviews' Q1; left to the user.
