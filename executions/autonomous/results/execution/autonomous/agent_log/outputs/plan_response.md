# Plan response (Call 1 output)

This file records the execution plan returned in response to the plan
request. It was delivered in two messages because of an output-length
limit; both parts are combined here.

## Execution plan - run ID `autonomous`

### Scope and guardrails

- Input: `data/raw/tennis_points_pseudonymized.csv`, read-only.
- Outputs: `results/execution/autonomous/` and
  `data/derived/autonomous/`; verification under
  `results/execution/verification/`.
- No access to the previous `my-analysis` project.
- No model fitting until the audit and feature checks pass.
- No changes to `plan.md`; choices in `choices.md`; errors in
  `mistakes.md`.
- Predictive analysis only; no causal claims.

### Read-only pre-check (not the formal audit)

- 7,284 rows, 46 columns, 31 matches, 117 sets.
- One nonzero `set_victor` per set, always on the last row.
- 18 regular score states; no missing values; no duplicate keys.
- 31 tie-break sets; all 6-6 rows are game 13.
- 21 cumulative mismatches, all in `match_18` set 1 points 21-41;
  resynchronise at point 42.
- 7,129 eligible rows after the first-five exclusion.
- `match_19` has 2 sets; no tournament column; no
  `src/00_pseudonymize.py`.
- Python 3.14.6; pandas/numpy/scikit-learn not installed; pip and
  network available.

### 1. Data audit and target construction - `src/01_audit_data.py`

- Save SHA-256, shape, columns, domains, key uniqueness, missingness,
  sortable order.
- Validate one nonzero `set_victor` per set; derive `y_set_p1` and
  assign it to every row in the set.
- Reconstruct cumulative counts including the current point and compare
  with stored columns; report the exact mismatch rows.
- Validate tie-break rules and inventory.
- Save row counts and a run-specific `audit/data_README.md`.
- Hard stops: set-label failure; mismatch count not 21 or more than one
  match; failed tie-break rule check; unexpected counts; duplicate keys;
  missing required fields.

### 2. Feature construction - `src/02_build_model_table.py`

- Order by `match_id`, `set_no`, `game_no`, `point_no`, with a stable
  tie-breaker; lags within `match_id`.
- Features: `point_state_reg`, `reg_state_group`, `p1_games`,
  `p2_games`, `p1_sets`, `p2_sets`, `set_no`, `server_p1`,
  `set_point_owner`, `reg_group_x_server`, `reg_group_x_set_point`,
  `is_tiebreak`, `is_deciding_set`, `tb_target_T`, `tb_p1_points`,
  `tb_p2_points`, `tb_point_diff`, `tb_state_group`,
  `tb_set_point_owner`, `tb_point_diff_x_server`,
  `tb_group_x_set_point`, `prior_share`, `roll5_share` (M1 only).
- First-five-point exclusion for both models: 7,284 -> 7,129.
- Save `model_table.csv`, `feature_dictionary.csv`,
  `feature_checks.csv`, `row_counts.csv`.

### 3. M0/M1 fitting and nested grouped CV - `src/03_fit_models.py`

- L2 logistic regression; C grid `{0.01, 0.1, 1.0, 10.0}`; `lbfgs`.
- Selective standardisation of continuous numerics inside training
  folds; one-hot/binary/interactions unscaled.
- Outer `GroupKFold(5)`, inner `GroupKFold(3)`, grouped by `match_id`,
  no shuffle.
- Select C by best inner Brier; ties to smaller C.
- Save outer/inner folds, tuning summary, OOF predictions, main and
  per-fold/per-match Brier.

### 4. Paired match bootstrap - `src/04_bootstrap_uncertainty.py`

- 5,000 replicates; seed 20261206; N = 31 matches with replacement.
- Preserve multiplicity; same draws for M0 and M1; no refit.
- Report 2.5th and 97.5th percentiles of `Delta`; do not interpret the
  fraction of negative differences as a p-value.

### 5. Sensitivity - `src/05_sensitivity.py`

- Exclude the unique cumulative-anomaly match (`match_18`).
- Preserve saved outer and inner fold assignments; do not regenerate.
- Same features, C grid, preprocessing and tuning.
- Save `sensitivity/brier_excluding_anomaly.csv`.
- Do not broaden the exclusion without approval.

### 6. Computational verification - `src/99_verify_brier.py`

- Read only saved OOF predictions; recompute `B_M0`, `B_M1`, `Delta`
  and per-fold values; compare with `main_brier.csv`.
- Tolerance 1e-12; write
  `results/execution/verification/brier_recheck.csv`; no refit.

### 7. Automated versus student checks

- Automated: audit, feature, fold, fitting, bootstrap, sensitivity and
  computational Brier checks.
- Student: Excel recomputation and manual point/set checks; prepared
  inputs only; conclusions marked pending.

### 8. Reproducibility and logging

- `run_manifest.json`, `choices.md`, `results_index.md`, `agent_log/`.
- Seeds: 20261206; `PYTHONHASHSEED=0`; deterministic folds and solver.
- `mistakes.md` separates source-data problems from agent mistakes.

### 9. Ambiguities and proposed handling

- `match_19` has 2 sets: keep; document; no optional sensitivity unless
  approved.
- `src/00_pseudonymize.py` absent: record; do not retrieve.
- `set_point_owner` exact rule: regular game, `games >= 5` and a
  one-game lead, plus a game point.
- Tie-break detection: games 6-6.
- Environment: project-local `.venv`.
- No tournament column: record as unverifiable.
- No cross-execution comparison.
- Shared verification path: include `run_id` and preserve existing rows.

### 10. Execution order

1. Environment.
2. Audit; stop on hard failure.
3. Features; stop on failure.
4. Fit M0/M1.
5. Bootstrap.
6. Sensitivity.
7. Computational verification.
8. Student-check inputs (pending).
9. Documentation and manifest.
