# Meter model parameters

One folder per reader, as `scripts/fit_meter.sh` writes them beside the reader's checkpoint
(`$NW_RUNS/$NW_SEQ_RUN/meter`, where `eval/seq_pages.py` looks by default; `--meter DIR` points elsewhere).
The files are described in `train/seq/meter_model/params.py`.

- `l_system_mix1207_100k/`: the published default reader (`runs/l_system_mix1207_100k/average_100000.pt`).
  It was fitted on 2026-12-13 on that reader's readings of 4,446 held-out render systems, each read clean and
  augmented, from 521 unseen PDMX piano scores. Copy it to `runs/l_system_mix1207_100k/meter` to read with it.

`fit_meter.sh` regenerates a folder from a fresh clone: the renders, the reads and the fit are all seeded.
The reads run in bf16 on the GPU, and bf16 arithmetic can differ between GPU models and driver or library
versions. On another GPU a reading can differ in a token, and the fitted numbers can move with it. On the same
GPU and software stack the parameters come out the same.
