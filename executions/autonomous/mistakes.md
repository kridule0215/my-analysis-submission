# Mistakes, checks and corrections

This file distinguishes source-data problems from agent mistakes. Only
actual events are recorded. No entry is invented.

## Source-data problems

### S1. Stale cumulative counts in `match_18`

- Observation: 21 rows in `match_18`, set 1, points 21-41 have stored
  `p1_points_won`/`p2_points_won` frozen at 12/8 while the reconstructed
  counts including the current point continue to increase. The stored
  values resynchronise at point 42 (21/21).
- Detected by: `src/01_audit_data.py`, `audit/cumulative_count_check.csv`.
  Local count: 21 rows; affected matches: `match_18` only.
- Handling: the stored cumulative columns are not used as predictors.
  `prior_share` and `roll5_share` are rebuilt from `point_victor`. Per
  `plan.md`, the sensitivity analysis excludes `match_18`. No rows were
  dropped from the primary analysis.
- Classification: source-data problem, not an agent mistake.

### S2. Two-set match

- Observation: `match_19` has 2 sets; all other matches have 3-5 sets.
  It has no tie-break. Its cause is not inferred.
- Detected by: `src/01_audit_data.py` set inventory and
  `audit/dimension_checks.csv`.
- Handling: kept in the primary analysis as instructed; no optional
  sensitivity excluding it was run; documented as a limitation.
- Classification: source-data structure, not an agent mistake.

### S3. No tournament column

- Observation: the CSV has no tournament field.
- Detected by: `src/01_audit_data.py`,
  `audit/dimension_checks.csv` (`tournament_column_present = False`).
- Handling: the one-tournament expectation is recorded as unverifiable
  from the CSV; the limitation is retained with that caveat.
- Classification: source-data limitation, not an agent mistake.

## Agent mistakes and corrections

### A1. Tie-break inventory used the whole set

- What happened: the first version of `src/01_audit_data.py` computed
  tie-break maximum scores from the whole set, so it tried to cast `AD`
  to `int` and stopped with
  `ValueError: invalid literal for int() with base 10: 'AD'`.
- Detected by: script failure during the first audit run.
- Correction: filter to rows with `p1_games == 6 and p2_games == 6`
  before computing tie-break scores; reran the audit.
- Effect: the failed run wrote no audit summary; the rerun wrote the
  correct files.

### A2. Tie-break state dummies were all zero

- What happened: `src/02_build_model_table.py` compared the values
  `one_at_target`/`both_at_target` with
  `tb_one_at_target`/`tb_both_at_target`, so both dummies were zero.
- Detected by: post-build distribution check. Both dummies summed to 0
  although 55 rows had exactly one player at target and 22 had both.
- Correction: compare with `"tb_" + level`; reran. The dummies now sum
  to 55 and 22.
- Effect: the first model table was overwritten; no model had been
  fitted before the fix.

### A3. Duplicate `set_no` column

- What happened: `set_no` was included both as an identifier and as a
  feature, producing `set_no.1` in the model table.
- Detected by: inspecting the model-table columns.
- Correction: removed `set_no` from the identifier list; the feature
  column `set_no` is retained. Reran.
- Effect: no duplicate columns; the model table has 64 columns.

### A4. Verification column names (caught before execution)

- What happened: the first draft of `src/99_verify_brier.py` referenced
  `p_B_M0`/`p_B_M1`.
- Detected by: code review before running.
- Correction: use `p_M0`/`p_M1`.
- Effect: no output affected.

### A5. `server_p1` referenced before creation (caught before execution)

- What happened: the first draft of the interaction block in
  `src/02_build_model_table.py` referenced `server_p1` before it was
  created.
- Detected by: code review before running.
- Correction: create `server_p1` before the interaction block.
- Effect: no output affected.

### A6. Set-boundary candidate selection (caught before execution)

- What happened: the first draft of
  `src/98_prepare_student_checks.py` selected the set-boundary candidate
  with `point_no == 1`, but `point_no` is continuous within a match, not
  within a set.
- Detected by: code review before running.
- Correction: group by `(match_id, set_no)` and take the first row.
- Effect: no output affected.

### A7. Manifest recorded the pandas version as the scikit-learn version

- What happened: the first draft of
  `src/97_write_run_documentation.py` filled
  `statistical_model.library_version` from the pandas row of the
  environment table.
- Detected by: inspecting `run_manifest.json`.
- Correction: added scikit-learn and scipy to `audit/environment.csv`
  in `src/01_audit_data.py`; used the scikit-learn row in the manifest;
  reran the full pipeline.
- Effect: the manifest now records scikit-learn 1.9.1. Primary metrics,
  bootstrap and sensitivity values were identical after the rerun.

## Checks that detected the above

- `src/01_audit_data.py`: audit summary, dimension, domain, key,
  set-label, cumulative-count, tie-break and extra checks.
- `src/02_build_model_table.py`: feature checks and post-build
  distribution inspection.
- `src/03_fit_models.py`: reproducibility checks.
- `src/05_sensitivity.py`: fold-preservation and reproducibility checks.
- `src/99_verify_brier.py`: independent Brier recheck.

## Corrections applied

- The full pipeline was rerun after A1-A3 and after A7. The primary
  metrics, bootstrap interval and sensitivity values were unchanged
  across the rerun.
- No approved methodological choice was changed. The only methodological
  decision recorded here is the user-approved retention of `match_19`.
