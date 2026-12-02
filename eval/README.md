# eval/

## Crop-edge gold (system crops)

How well a rule or model cuts a piano system's crop out of a dev page, judged by the crop alone.

- `crop_edge_labels.jsonl`: the source labels. One line per *gap* (the strip between two neighbouring systems on a
  dev page, or between a page's first or last system and the page edge): for each mark in the gap (connected ink at
  `seq_pages.INK`, numbered as cv2 numbers the gap's components) whose owner differs from the nearness rule's first
  guess, its owner (`upper`, `lower`, `furniture`, `noise`, `unscored`) and a reason, the page image's SHA-1, and the
  reviewer. Every gap of the covered pages (Polish dev without its song pages, and Spec 5) was reviewed by eye on a
  marked-up sheet; marks the sheet left right are not listed.
- `crop_edge_labels.py`: builds everything from those labels. `sheets` draws the marked-up sheets a reviewer checks
  (each mark tinted by its owner and numbered), `zoom` shows chosen marks at full resolution, and `export` writes the
  edge gold below. Its docstring gives the ownership conventions (slurs go with their notes, page numbers and
  publisher lines are furniture, and so on).
- `crop_edges_gold.jsonl`: the edge gold, `crop_edge_labels.py export` output. One line per crop edge (a system's top
  or bottom): own and foreign ink per page row beyond the outer staff line, the tight row, the overlap flag, the
  count of unscored marks, the reasons, the gap it came from and the labeller.
- `crop_edges.py`: scores crop rows (`{set/page/system: [top, bottom]}`) against the edge gold: own ink kept, foreign
  ink taken, clean share and signed row error, per set, with 95% intervals from a bootstrap over pages, and with
  `--paired` the difference of each option from the first.

- `dev_crop_rows.py learned|emptiest OUT.json`: either crop's rows on the dev pages, for `crop_edges.py`.

The crop itself: `crop_rows.py` (the old emptiest-row crop, `seq_pages.py --crop emptiest`) and `learned_crop.py`
(the default since 2026-12-01: the learned crop model, `train/crop_net.py`, trained by `scripts/train_crop.sh`).

Rebuild: `python crop_edge_labels.py export crop_edges_gold.jsonl` (refuses to overwrite; write to a new name and
compare).
