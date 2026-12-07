# Working files

Keep working files in `scratch/` at the repo root, which git ignores. Never use `/tmp` or the session scratchpad.

A machine restart clears `/tmp`. On 2026-12-04 one wiped trained pilot models (hours of GPU), dev reads, a gold landing script and every backup of repo files from the two days before.

- Each task gets its own dated folder: `scratch/<YYYY-MM-DD>_<task>/`. Put its scripts, data, logs, reads, scores and checkpoints there.
- Before changing a repo file, back it up to `scratch/backups/<YYYY-MM-DD>/<task>/`.
- The GPU lock is `scratch/gpu.lock`. Wrap every GPU command as `flock scratch/gpu.lock <cmd>`, using its absolute path.
- Lasting results still go where they always did: `runs/` for models and analysis, and the logs (EXPERIMENTS.md, MARKS.md, MULTI_VOICE.md, SEGMENTER.md).

# Memory

On 2026-12-04 at 04:01, all of WSL died because it ran out of memory. Two Python jobs held about 40 GB of WSL's 46 GB, the 12 GB swap was full, and the out-of-memory killer then killed WSL's init. Running jobs, agents and the session were lost.

- Run every heavy job (model inference or training on CPU, dataset builds, scoring with many jobs) under a memory cap, so that only that job dies if it runs away:
  `systemd-run --user --scope -q -p MemoryMax=12G -p MemorySwapMax=0 -- <cmd>`
  The cap needs the user systemd manager, which lingering keeps running (`loginctl enable-linger erikg`, set 2026-12-04).
- Budget: the caps of all heavy jobs running at once must add up to no more than about 34 GB, which leaves room for the system and the Claude sessions. Check `free -g` first, and don't start a heavy job when less than 15 GB is available.
- Run at most one heavy CPU model job at a time. Model inference belongs on the GPU, under `scratch/gpu.lock`.
- Keep scoring to about 8 parallel jobs (`--jobs 8`). Builders should use at most about 8 workers.
- Report the peak memory of any heavy step.
