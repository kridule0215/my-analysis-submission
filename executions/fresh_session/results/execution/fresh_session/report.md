# Fresh-session execution report (`fresh_session`)

Business Analytics, proposal 5, "Analyst on demand". Run ID: `fresh_session`.
This report describes the completed pipeline. Every number below is taken from a saved file under
`results/execution/fresh_session/` or `results/execution/verification/` and names the script in `src/`
that produced it. No cross-run comparison was performed.

## 1. Status

- Pipeline stages completed: audit, target construction, feature construction, M0/M1 nested grouped
  cross-validation, paired match bootstrap, `match_18` sensitivity, computational verification and
  reproducibility checks.
- No earlier attempt had left outputs in the workspace; the pipeline started from the audit.
- The proposed execution plan was preserved before implementation
  (`results/execution/fresh_session/execution_plan_proposed.md`) and is unchanged as a record.
  One planning claim was corrected; see `results/execution/fresh_session/execution_plan_corrections.md`.
- Student-performed Excel recomputation and manual point/set checks remain **pending** (section 10).
- `data/raw/tennis_points_pseudonymized.csv` was never modified.

## 2. Data audit findings

Source: `src/01_audit_data.py`; outputs in `results/execution/fresh_session/audit/`.

| Finding | Value | Saved evidence |
|---|---|---|
| Raw shape | 7,284 rows × 46 columns | `audit/file_fingerprint.csv`, `audit/audit_summary.json` |
| Matches / sets | 31 / 117 | `audit/audit_summary.json` |
| SHA-256 of raw file | `534318d27751adc1579d420c7fe30dbce878151fa9d53620872a56ee870379b0` | `audit/file_fingerprint.csv` |
| Duplicate keys on `(match_id, set_no, game_no, point_no)` | 0 | `audit/audit_summary.json` |
| Missing values in analysis columns | 0 | `audit/audit_summary.json` |
| Sets with a nonzero `set_victor` count other than one | 0 | `audit/set_label_failures.csv` (empty) |
| Sets with a non-constant derived target | 0 | `audit/audit_summary.json` |
| Cumulative-count mismatches vs stored columns | 21, all in `match_18` set 1 | `audit/cumulative_count_check.csv` |
| Tie-break games / sets / rows | 31 / 31 / 375 | `audit/audit_summary.json` |
| Synthetic tie-break rule checks | 4 of 4 pass | `audit/tiebreak_rule_checks.csv` |
| Observed tie-break final scores valid under assumed T | 31 of 31 | `audit/observed_tiebreak_formats.csv` |
| Integrity checks | 11 of 11 pass | `audit/integrity_checks.csv` |

Details:

- **Cumulative counts.** Reconstructing counts including the current point reproduces the independent
  finding of 21 inconsistent rows. `p1_points_won` freezes at 12 and `p2_points_won` is undercounted
  in `match_18`, set 1. The stored columns are never used as predictors; prediction features are
  rebuilt from `point_victor` using strictly earlier points. `match_18` is the approved sensitivity
  exclusion.
- **Tie-breaks.** The longest tie-break observed is 20 points, in `match_06`, set 4, ending 11-9
  (`audit/observed_tiebreak_formats.csv`). This is a valid seven-point tie-break, not a format
  exception. The approved rule (T=7 in sets 1-4, T=10 in set 5, win by two) is retained.
- **Set-point rule.** The derived set-point owner matches the actual set winner at all 117 set-ending
  rows (`audit/integrity_checks.csv`, `set_point_rule_vs_set_ending_rows`).
- **Two-set match.** `match_19` has 2 sets. It is retained because the target is the set winner, not
  the match winner (`audit/integrity_checks.csv`).
- **Tournament field.** No tournament column exists, so "one tournament" cannot be confirmed
  (`audit/integrity_checks.csv`, `audit/columns.csv`).
- **Pseudonymisation script.** `src/00_pseudonymize.py` is absent from this workspace, as supplied.
  It was not created or retrieved.

## 3. Model table

Source: `src/02_build_model_table.py`; output `data/derived/fresh_session/model_table.csv`.

- Rows before the first-five-points exclusion: 7,284; after: 7,129; removed: 155 (5 per match × 31
  matches). Reason: the first five points of every match are excluded from both M0 and M1
  (`audit/row_counts.csv`, `audit/feature_summary.json`).
- Predictors: 57 for M0 and 58 for M1; M1 is exactly M0 plus `roll5_share`
  (`audit/feature_summary.json`, `audit/feature_dictionary.csv`).
- All 7 feature leakage/consistency checks pass (`audit/leakage_checks.csv`), including strictly
  earlier prior counts, a five-point rolling window that uses only earlier points, no forbidden
  predictors, and separation of regular-game and tie-break state families.
- The saved table has 63 columns: 6 identifiers/target plus 57 M0 features plus `roll5_share`, with a
  single `set_no` column.

## 4. Models and cross-validation

Source: `src/03_fit_models.py`; outputs in `results/execution/fresh_session/cv/` and
`results/execution/fresh_session/metrics/`.

- L2 logistic regression, standardized inside each training fold, C grid `{0.01, 0.1, 1.0, 10.0}`.
- Outer `GroupKFold(5)` grouped by match; inner `GroupKFold(3)` within each outer training fold.
  Fold assignments are saved in `cv/outer_folds.csv` and `cv/inner_folds.csv` and are shared by M0
  and M1.
- Selected C: fold 1 used 0.1 for both models; folds 2-5 used 0.01 for both models
  (`metrics/fit_summary.json`).
- 7,129 out-of-fold rows, one per model-table row, with no match in both training and test at either
  level; all 9 CV checks pass (`cv/cv_checks.csv`).
- No fit warnings (`cv/fit_warnings.csv` is empty); maximum optimizer iterations 25
  (`metrics/fit_summary.json`, `cv/n_iter.csv`).

## 5. Primary results

Source: `src/03_fit_models.py`; file `results/execution/fresh_session/metrics/main_brier.csv`.

| Metric | Value |
|---|---|
| Eligible points | 7,129 |
| Matches | 31 |
| `B_M0` | 0.21435994713641032 |
| `B_M1` | 0.21438970588173575 |
| `Delta = B_M1 - B_M0` | +2.9758745325431102e-05 |

The point estimate of `Delta` is positive: M1 is very slightly worse than M0 on pooled out-of-fold
Brier score. Per plan section "Result that would contradict the theory", a nonnegative estimate means
no observed improvement, so the theory is **not supported** by this primary estimate.

Per-fold values (`metrics/brier_by_fold.csv`): M1 is better in folds 1, 3 and 5 and worse in folds 2
and 4. The pooled value is the single primary number; the fold values are descriptive.

## 6. Paired match bootstrap

Source: `src/04_bootstrap_uncertainty.py`; files
`results/execution/fresh_session/uncertainty/match_bootstrap.csv` and
`match_bootstrap_replicates.csv`.

- 5,000 paired replicates, seed 20261206, `numpy.random.default_rng`.
- 31 matches drawn with replacement per replicate; multiplicity preserved; the same draw used for
  M0 and M1; recomputed from saved out-of-fold predictions only.
- 95% percentile interval for `Delta`: **[-0.0002458398431449918, +0.0003091390301426797]**.
- Bootstrap mean `Delta`: 2.953318804302906e-05; bootstrap SD: 1.4131350471375092e-04;
  minimum -4.989116031793306e-04; maximum 6.132409900736213e-04
  (`uncertainty/match_bootstrap.csv`).
- The interval spans zero. Per plan, an interval spanning zero makes the comparison
  **inconclusive**; it is not a stronger contradiction. Combined with the nonnegative point estimate,
  the conclusion is that no improvement was observed and the comparison is inconclusive.
- No p-value or posterior probability is reported or implied.

## 7. Sensitivity excluding `match_18`

Source: `src/05_sensitivity.py`; file
`results/execution/fresh_session/sensitivity/brier_excluding_anomaly.csv`.

- Rows before exclusion: 7,129; after: 6,860; removed: 269. Reason: exclude `match_18`, the match
  with the verified cumulative-count anomaly in set 1 (`audit/row_counts.csv`).
- Matches remaining: 30.
- `B_M0` = 0.21224234019999716; `B_M1` = 0.21225784372588336;
  `Delta` = +1.5503525886195746e-05.
- Saved outer and inner fold assignments were reused unchanged; no folds were regenerated and no
  other match was excluded (`sensitivity/sensitivity_checks.csv`).
- The sign of `Delta` is unchanged: still positive, still tiny.

## 8. Verification and reproducibility

Computational verification: `src/99_verify_brier.py`; file
`results/execution/verification/brier_recheck.csv`.

- 149 checks (pooled, per-fold and per-match `n_points`, `B_M0`, `B_M1`, `Delta`) all pass at
  tolerance `1e-12`; maximum absolute difference 0.

Reproducibility checks: `src/98_reproducibility_checks.py`; files
`results/execution/verification/reproducibility_checks.csv` and `.md`.

- 25 checks all pass. They cover fold coverage and separation, shared folds for M0/M1, exact
  reproduction of the bootstrap from seed 20261206, preservation of saved folds in the sensitivity
  run, presence of the model log, and absence of a cross-run comparison directory.

Model log: `results/execution/fresh_session/model_log/` contains `agent_calls.jsonl`,
`environment.txt`, `seeds.csv` and `model_specification.md`.

## 9. Choices and deviations

Full list of choices is in the preserved plan and in `model_log/model_specification.md`. The choices
that mattered for the numbers:

- Target `y_set_p1` derived from the single nonzero `set_victor` row per set and assigned to every
  row in that set.
- Prior counts from shifted inclusive cumulative counts; `roll5_share` from the previous five
  completed points; both within match only.
- First five points of every match excluded from both models (7,284 → 7,129).
- Fixed one-hot vocabularies; reference levels `0-0` (point state), `early` (regular group and
  tie-break group) and `none` (set-point owners).
- Tie-break detection by `p1_games == 6` and `p2_games == 6`.
- Set-point rule `g >= 5` and `g - g_opp >= 1` plus a game-point score, validated at all 117
  set endings.
- Pooled inner-validation Brier for tuning; ties broken by smaller C.
- L2 implemented as `l1_ratio=0` in scikit-learn 1.9.1 to avoid a deprecated `penalty` argument;
  this is the same L2 model and reproduced identical results.
- Bootstrap RNG `default_rng(20261206)`; percentile interpolation default.

Deviations from the proposed plan, all recorded: the tie-break "exception" claim was withdrawn (the
rule was not changed), and the `row_counts.csv` append was made idempotent after a duplicated row was
found. No approved methodology was changed, and no exclusion was broadened.

## 10. Errors and corrections

Recorded in full in `mistakes.md`, separated into source-data problems and agent mistakes.
Summary of agent mistakes actually observed and corrected:

1. Misread an extended seven-point tie-break as a format exception (planning stage); corrected, rule
   unchanged.
2. Python environment lacked the scientific stack; created a local `.venv`.
3. No earlier attempt outputs existed; pipeline started from the audit.
4. `KeyError` on `tbs__one_at_target` from inconsistent tie-break level labels; labels made
   consistent.
5. `derived` variable shadowed a `Path`; renamed the loop variable.
6. Duplicate `set_no` column in the saved model table; identifier columns excluded from the feature
   list.
7. 130 deprecation warnings for `penalty="l2"`; replaced with `l1_ratio=0`, results bit-identical.
8. First draft assigned outer-fold training matches as well as test matches; caught by inspection
   before execution and corrected.
9. Duplicated `02_build_model_table` row in `row_counts.csv` after a rerun; append made idempotent,
   outputs verified byte-identical.

## 11. Interpretation and limitations

- This is a predictive comparison only. No causal claim is made about recent form, momentum or
  fatigue. I am not sure whether the five-point window carries any real signal; the data are
  consistent with no improvement and the interval is wide.
- Only 31 matches are available. Points are correlated within match, set and game. The bootstrap
  resamples matches but does not refit the pipeline, so it is exploratory.
- The point-weighted Brier score gives more weight to longer sets and matches.
- One tournament is expected but cannot be confirmed because the file has no tournament field.
- `match_19` is a two-set result in a best-of-five dataset; it is retained because the target is the
  set winner.
- Prediction occasions are at the start of points, using only information available at that moment.
- The five-point window is noisy, and the expected effect was small.

## 12. Pending student-performed checks

These are required by the plan but were not performed by the agent:

- Excel recomputation of `(p - y)^2` for both models and the pooled Brier/Delta comparison
  (planned file `results/execution/verification/brier_excel.xlsx`).
- Manual point and set checks on a seed-selected set of prediction occasions, including one
  tie-break set (planned file `results/execution/verification/manual_checks.md`).

The computational verification in section 8 is complete; it does not replace these two checks.

## 13. Saved paths

Run root: `results/execution/fresh_session/`

| Path | Contents | Produced by |
|---|---|---|
| `audit/` | fingerprint, columns, integrity, tie-break, cumulative-count and leakage checks, feature dictionary, `data_README.md` | `src/01_audit_data.py`, `src/02_build_model_table.py` |
| `cv/` | outer/inner folds, tuning curve, CV checks, fit warnings | `src/03_fit_models.py` |
| `predictions/oof_predictions.csv` | out-of-fold predictions | `src/03_fit_models.py` |
| `metrics/` | `main_brier.csv`, per-fold and per-match Brier, fit summary | `src/03_fit_models.py` |
| `uncertainty/` | bootstrap replicates, summary, checks | `src/04_bootstrap_uncertainty.py` |
| `sensitivity/` | `brier_excluding_anomaly.csv`, sensitivity predictions and checks | `src/05_sensitivity.py` |
| `model_log/` | model/version, prompts, seeds, environment | run documentation |
| `report.md` | this report | run documentation |
| `data/derived/fresh_session/model_table.csv` | 7,129-row model table | `src/02_build_model_table.py` |
| `results/execution/verification/brier_recheck.csv` | 149 computational checks | `src/99_verify_brier.py` |
| `results/execution/verification/reproducibility_checks.{csv,md}` | 25 reproducibility checks | `src/98_reproducibility_checks.py` |
