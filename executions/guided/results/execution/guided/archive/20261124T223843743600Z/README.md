# Superseded pre-correction guided model outputs

Archive created: 2026-11-24T22:38:43.743600+00:00.
Archive path: `results/execution/guided/archive/20261124T223843743600Z/`.

This archive preserves the complete state of the guided model-fitting stage before
the inner-CV correction was applied. It contains:

- `src/03_fit_models.py` as `src/03_fit_models.py` inside this archive.
- The full `results/execution/guided/cv/` folder.
- The full `results/execution/guided/predictions/` folder.
- The full `results/execution/guided/metrics/` folder.
- `manifest.json` with SHA-256 hashes and byte sizes for the 16 preserved original files; it was generated before this README and does not list itself or this README.

**Status: superseded.** These pre-correction model outputs must not be used in the
final model comparison, interpretation, bootstrap or sensitivity analysis. Manual
inspection of the saved fitting script identified that the inner validation-fold
mask was used as the training mask, giving each point two inner predictions with one
overwritten. The final corrected script was then prepared by ChatGPT from a manual
draft (see `mistakes.md`, section 8). The corrected guided run replaces these outputs in the live
`cv/`, `predictions/` and `metrics/` folders. This archive is retained only for
audit and comparison of fold assignments.
