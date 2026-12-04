# Tool calls and key outputs

This log records the commands run during the autonomous execution and
the key outputs. Full result files are under `results/execution/`.

## Environment

- `uv` was not available. A project-local `.venv` was created with
  `python3 -m venv .venv`.
- Installed and pinned: numpy 2.5.5, pandas 3.1.1, scipy 1.18.1,
  scikit-learn 1.9.1. No global environment was modified.
- Python 3.14.6 on macOS arm64.

## Read-only pre-check

- Read `AGENTS.md`, `plan.md` and `data/raw/tennis_points_pseudonymized.csv`.
- Confirmed 7,284 rows, 46 columns, 31 matches, 117 sets.
- Confirmed one nonzero `set_victor` per set, 18 regular score states,
  31 tie-break sets, 21 cumulative mismatches in `match_18`, and
  7,129 eligible rows after the first-five exclusion.
- Noted `match_19` has 2 sets and no tournament column is present.

## `src/01_audit_data.py`

- First run failed with `ValueError: invalid literal for int() with base
  10: 'AD'` in the tie-break inventory. Cause: the whole set was used
  instead of the 6-6 segment. Corrected and reran.
- Rerun passed. Key outputs:
  - 7,284 rows; 31 matches; 117 sets.
  - 21 cumulative mismatches, all in `match_18`.
  - 31 tie-break sets; all four tie-break rule checks passed.
  - No set-label failures; no missing required fields; no duplicate keys.

## `src/02_build_model_table.py`

- First run produced all-zero `tbsg_one_at_target`/`tbsg_both_at_target`
  and a duplicate `set_no.1` column. Both were corrected and the script
  was rerun.
- Rerun passed all feature checks.
- Output: 7,129 rows, 58 features (M0: 57; M1: 58); 155 rows dropped
  for the first-five exclusion.

## `src/03_fit_models.py`

- Outer `GroupKFold(5)` and inner `GroupKFold(3)` saved; 124 inner
  fold rows; no outer-test match leaked into inner tuning.
- Selected C: fold 1 = 10.0 for M0 and M1; folds 2-5 = 0.01 for M0 and
  M1.
- All fits converged; all reproducibility checks passed.
- Primary metrics: `B_M0 = 0.216792887303`, `B_M1 = 0.216686262207`,
  `Delta = -0.000106625096`.

## `src/04_bootstrap_uncertainty.py`

- 5,000 paired match replicates; seed 20261206; N = 31.
- 95% interval for `Delta`: `[-0.000720135, 0.000516095]`.
- Interval spans zero; comparison is inconclusive.

## `src/05_sensitivity.py`

- Excluded `match_18` (the unique cumulative-anomaly match).
- Rows: 7,129 -> 6,860; matches: 31 -> 30.
- Saved folds preserved; no regeneration; all checks passed.
- Sensitivity: `B_M0 = 0.214836805483`, `B_M1 = 0.214702721102`,
  `Delta = -0.000134084381`.

## `src/99_verify_brier.py`

- Recomputed pooled and per-fold Brier from saved predictions only.
- All comparisons passed at tolerance `1e-12`; no refit.

## `src/98_prepare_student_checks.py`

- Prepared `brier_excel_input.csv` (7,129 rows),
  `brier_excel_instructions.md`, `manual_check_candidates.csv`
  (5 candidates), `manual_check_evidence.csv` and a
  `manual_checks.md` template.
- The Excel and manual checks remain **pending student verification**.

## `src/97_write_run_documentation.py`

- Wrote `choices.md`, `results_index.md` and `run_manifest.json`.
- After fixing the manifest's library-version field, the full pipeline
  was rerun. Primary metrics, bootstrap and sensitivity values were
  identical across the rerun.
