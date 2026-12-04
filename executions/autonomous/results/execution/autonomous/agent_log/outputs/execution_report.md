# Execution report - run `autonomous`

Business Analytics proposal 5, "Analyst on demand". Predictive comparison
of M1 (scoring situation, server, prior within-match performance **plus**
recent within-match form) against M0 (the same without recent form) for
set-winner prediction.

Run ID: `autonomous`. All outputs are inside this workspace. No access to
the previous `my-analysis` project; no cross-execution comparison.

## 1. Analysis choices

Full detail and the column mapping are in
`results/execution/autonomous/choices.md`.

- **Input**: `data/raw/tennis_points_pseudonymized.csv`, read-only,
  SHA-256 `534318d27751adc1579d420c7fe30dbce878151fa9d53620872a56ee870379b0`,
  7,284 rows x 46 columns.
- **Target**: per `(match_id, set_no)` the single nonzero `set_victor` row
  defines the set winner; `y_set_p1 = 1` if the winner is slot 1, else 0.
  Assigned to every row in the set. `set_victor = 0` is a placeholder, not
  missing.
- **Row exclusion**: first five points of every match, for both models:
  7,284 -> 7,129 rows (155 dropped).
- **Features**: 58 constructed features (M0 uses 57, M1 uses 58).
  - Regular-game score state (18 levels, reference `0-0`), collapsed
    regular-game group (`early` reference, plus `thirty`, `forty`,
    `deuce`, `advantage`).
  - Regular-game set-point owner: `games >= 5`, a one-game lead, and a
    game point (`AD-40`, or `40` against `0/15/30`).
  - Tie-break detection: `p1_games == 6 and p2_games == 6`; all such rows
    are `game_no == 13`.
  - `is_deciding_set = (set_no == 5)` and `tb_target_T = 7` for sets 1-4,
    `10` for set 5, **preserved on every row** (not zeroed outside
    tie-breaks).
  - Tie-break points, difference, state group (`tb_early` reference) and
    tie-break set-point owner.
  - Interactions: group x server (4), group x set point (8), tie-break
    difference x server (1), tie-break group x tie-break set point (4).
  - `prior_share` (strictly earlier player-1 wins / strictly earlier
    completed points) and `roll5_share` (mean of the previous five
    completed points; **M1 only**).
- **Selective standardisation**: continuous numerics only
  (`p1_games, p2_games, p1_sets, p2_sets, set_no, tb_target_T,
  tb_p1_points, tb_p2_points, tb_point_diff, prior_share, roll5_share`),
  fitted inside each training fold. One-hot, binary and interaction
  columns are unscaled. Identical for M0/M1 and primary/sensitivity.
- **Solver**: `LogisticRegression(penalty='l2', solver='lbfgs',
  C in [0.01, 0.1, 1.0, 10.0], max_iter=20000, tol=1e-8,
  fit_intercept=True, class_weight=None)`.
- **Cross-validation**: outer `GroupKFold(5)`, inner `GroupKFold(3)`,
  both grouped by `match_id`, no shuffle. Same saved folds for M0 and M1.
  `C` chosen by best pooled inner out-of-fold Brier; ties to smaller `C`.
- **Primary metric**: pooled point-level Brier over all 7,129
  out-of-fold points; `Delta = B_M1 - B_M0`.
- **Bootstrap**: 5,000 paired match replicates, seed `20261206`, N = 31
  matches drawn with replacement, multiplicity preserved, same draws for
  M0 and M1, no refit.
- **Sensitivity**: exclude `match_18` (the unique cumulative-count
  anomaly match), preserving the saved outer and inner fold assignments.
- **Environment**: project-local `.venv` (`uv` was unavailable). Python
  3.14.6, numpy 2.5.5, pandas 3.1.1, scipy 1.18.1, scikit-learn 1.9.1.
  No global environment modified.

## 2. Deviations from plan

No approved methodological change was made. The following are
clarifications the user approved before execution, recorded here for
completeness:

1. `match_19` (2 sets) is kept in the primary analysis. The two-set
   structure is documented without inferring its cause. No optional
   sensitivity excluding it was run.
2. `src/00_pseudonymize.py` is absent by design. Its absence is not
   counted as an error and it was not retrieved.
3. The regular-game set-point rule and the games-6-6 tie-break detection
   were confirmed against the audit checks (all passed).
4. Missing-value hard stops apply only to required analysis fields and
   constructed predictors. No required field was missing; no imputation
   was performed.
5. `tb_target_T` and `is_deciding_set` keep their approved definitions
   outside tie-breaks.
6. Selective standardisation, solver settings and column mappings are
   recorded in `choices.md` and are identical across M0/M1 and
   primary/sensitivity.

## 3. Errors and corrections

Recorded in full in `mistakes.md`. Source-data problems and agent
mistakes are kept separate.

**Source-data problems (not agent errors)**

- **S1**: 21 stale cumulative-count rows in `match_18`, set 1, points
  21-41 (stored `p1_points_won`/`p2_points_won` frozen at 12/8;
  resynchronise at point 42). The stored columns are not used as
  predictors; features are rebuilt from `point_victor`. Primary keeps
  all rows; sensitivity excludes `match_18` per plan.
- **S2**: `match_19` has 2 sets. Kept as instructed; cause not inferred.
- **S3**: no tournament column, so the one-tournament expectation cannot
  be verified from the CSV.

**Agent mistakes (all corrected)**

- **A1**: the first tie-break inventory used the whole set and failed
  casting `AD` to `int`. Fixed by filtering to the 6-6 segment; audit
  rerun passed.
- **A2**: tie-break state dummies compared the wrong string labels and
  were all zero. Fixed to compare `"tb_" + level`; dummies now sum to
  55 (`one_at_target`) and 22 (`both_at_target`).
- **A3**: `set_no` appeared twice, producing `set_no.1`. Fixed by
  removing it from the identifier list; no duplicate columns remain.
- **A4**: verification script referenced `p_B_M0`/`p_B_M1`. Fixed to
  `p_M0`/`p_M1` before execution.
- **A5**: `server_p1` was referenced before creation in the interaction
  block. Fixed before execution.
- **A6**: set-boundary candidate used `point_no == 1`, but `point_no` is
  continuous within a match. Fixed by grouping on
  `(match_id, set_no)` before execution.
- **A7**: the manifest recorded the pandas version as the scikit-learn
  version. Fixed by adding scipy/scikit-learn to `environment.csv` and
  using the scikit-learn row; full pipeline rerun. Primary metrics,
  bootstrap and sensitivity values were identical after the rerun.

No methodological decision was changed as a result of these errors.

## 4. Checks

**Automated and passed**

- Audit (`src/01_audit_data.py`): 7,284 rows, 31 matches, 117 sets; no
  duplicate keys; no missing required fields; 117/117 sets with exactly
  one nonzero `set_victor`; 21 cumulative mismatches in exactly one match
  (`match_18`); 31 tie-break sets; 4/4 tie-break rule checks; 4/4 extra
  checks (set starts at 0-0, sets-won matches prior winners, all 6-6 rows
  are game 13, all regular score states known).
- Features (`src/02_build_model_table.py`): all feature checks passed,
  including no missing model features, target constant within set,
  tie-break regular dummies zero, `tb_target_T` and `is_deciding_set`
  preserved, non-tie-break tie-break features zero, one-hot sums <= 1,
  and sample recomputation of `prior_share` and `roll5_share`.
- Fitting (`src/03_fit_models.py`): every row predicted once, all
  probabilities in [0, 1], all `C` in the grid, each match in exactly one
  outer fold, M1 = M0 + `roll5_share`, and **0 non-converged fits**.
- Sensitivity (`src/05_sensitivity.py`): anomaly match unique and
  present, outer folds preserved, every row predicted once, 0
  non-converged fits, same C grid and features.
- Computational recheck (`src/99_verify_brier.py`): pooled and per-fold
  Brier recomputed from saved predictions only; all 20 comparisons
  passed at tolerance `1e-12`; no refit.

**Student-performed, still pending**

- Excel recomputation: inputs and instructions prepared in
  `results/execution/verification/brier_excel_instructions.md` and
  `brier_excel_input.csv`. **PENDING STUDENT VERIFICATION.**
- Manual point/set checks: 5 candidates and raw evidence prepared in
  `manual_check_candidates.csv`, `manual_check_evidence.csv` and
  `manual_checks.md`. **PENDING STUDENT VERIFICATION.**

These are not claimed as completed.

## 5. Results

**Primary (all 31 matches, 7,129 out-of-fold points)**

| Metric | Value |
|---|---|
| `B_M0` | 0.216792887303 |
| `B_M1` | 0.216686262207 |
| `Delta = B_M1 - B_M0` | **-0.000106625096** |

Source: `results/execution/autonomous/metrics/main_brier.csv`
(`src/03_fit_models.py`).

**Bootstrap 95% interval for `Delta`**

`[-0.000720135, 0.000516095]` (5,000 replicates, seed 20261206, N = 31).
The interval spans zero. Source:
`results/execution/autonomous/uncertainty/bootstrap_summary.csv`
(`src/04_bootstrap_uncertainty.py`).

**Interpretation**: the comparison is **inconclusive** under the
approved rule. The point estimate slightly favours M1 (lower Brier by
about 0.00011), but the interval does not exclude no difference. This is
a predictive result only; no causal claim is made.

**Per-fold `Delta`** (source
`results/execution/autonomous/metrics/brier_by_fold.csv`): fold 1
-0.000004, fold 2 +0.000205, fold 3 -0.001334, fold 4 +0.000619, fold 5
-0.000038. The sign is not stable across folds.

**Selected `C`**: outer fold 1 = 10.0 for M0 and M1; outer folds 2-5 =
0.01 for M0 and M1.

**Sensitivity (excluding `match_18`: 30 matches, 6,860 points)**

| Analysis | `B_M0` | `B_M1` | `Delta` |
|---|---|---|---|
| Primary | 0.216792887303 | 0.216686262207 | -0.000106625096 |
| Excluding `match_18` | 0.214836805483 | 0.214702721102 | **-0.000134084381** |

Source: `results/execution/autonomous/sensitivity/brier_excluding_anomaly.csv`
(`src/05_sensitivity.py`). The sensitivity result has the same sign and
the same qualitative conclusion (inconclusive). No bootstrap was run for
the sensitivity analysis, so no interval is reported for it.

## 6. Saved paths

- Audit: `results/execution/autonomous/audit/`
  (`audit_summary.csv`, `row_counts.csv`, `cumulative_count_check.csv`,
  `tiebreak_inventory.csv`, `tiebreak_rule_checks.csv`,
  `feature_checks.csv`, `feature_dictionary.csv`, `environment.csv`,
  `file_fingerprint.csv`, `data_README.md`, and others).
- Derived model table: `data/derived/autonomous/model_table.csv`.
- Cross-validation folds: `results/execution/autonomous/cv/`
  (`outer_folds.csv`, `inner_folds.csv`).
- Predictions and tuning:
  `results/execution/autonomous/predictions/`
  (`oof_predictions.csv`, `tuning_summary.csv`).
- Metrics: `results/execution/autonomous/metrics/`
  (`main_brier.csv`, `brier_by_fold.csv`, `brier_by_match.csv`,
  `model_spec.json`, `reproducibility_checks.csv`).
- Bootstrap: `results/execution/autonomous/uncertainty/`
  (`match_bootstrap.csv`, `bootstrap_summary.csv`,
  `bootstrap_settings.json`).
- Sensitivity: `results/execution/autonomous/sensitivity/`
  (`brier_excluding_anomaly.csv`, `oof_predictions_excluding_anomaly.csv`,
  `tuning_summary_excluding_anomaly.csv`, `sensitivity_spec.json`,
  `reproducibility_checks.csv`).
- Verification: `results/execution/verification/`
  (`brier_recheck.csv`, `brier_excel_input.csv`,
  `brier_excel_instructions.md`, `manual_check_candidates.csv`,
  `manual_check_evidence.csv`, `manual_checks.md`).
- Documentation: `results/execution/autonomous/choices.md`,
  `results_index.md`, `run_manifest.json`; project-level `mistakes.md`;
  agent log under `results/execution/autonomous/agent_log/`.
- Scripts: `src/01_audit_data.py`, `02_build_model_table.py`,
  `03_fit_models.py`, `04_bootstrap_uncertainty.py`, `05_sensitivity.py`,
  `97_write_run_documentation.py`, `98_prepare_student_checks.py`,
  `99_verify_brier.py`.

## 7. Model provenance

- Agent model: DeepSeek V4.1 Flash Free, provider `opencode`, model ID
  `deepseek-v4.1-flash-free`. No additional version or build metadata was
  available; nothing was invented.
- Statistical model: scikit-learn 1.9.1 L2 logistic regression, `lbfgs`.
- Seeds: bootstrap and manual-check random point `20261206`;
  `PYTHONHASHSEED=0`; deterministic folds and solver.

## 8. Status

- Audit, features, fits, bootstrap, sensitivity and computational
  verification: complete and passing.
- Student Excel and manual checks: **pending**.
- Cross-execution comparison: not run.
