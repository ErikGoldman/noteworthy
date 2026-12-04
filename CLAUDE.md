# Working files

Keep working files in `scratch/` at the repo root, which git ignores. Never use `/tmp` or the session scratchpad.

A machine restart clears `/tmp`. On 2026-12-04 one wiped trained pilot models (hours of GPU), dev reads, a gold landing script and every backup of repo files from the two days before.

- Each task gets its own dated folder: `scratch/<YYYY-MM-DD>_<task>/`. Put its scripts, data, logs, reads, scores and checkpoints there.
- Before changing a repo file, back it up to `scratch/backups/<YYYY-MM-DD>/<task>/`.
- The GPU lock is `scratch/gpu.lock`. Wrap every GPU command as `flock scratch/gpu.lock <cmd>`, using its absolute path.
- Lasting results still go where they always did: `runs/` for models and analysis, and the logs (EXPERIMENTS.md, MARKS.md, MULTI_VOICE.md, SEGMENTER.md).
