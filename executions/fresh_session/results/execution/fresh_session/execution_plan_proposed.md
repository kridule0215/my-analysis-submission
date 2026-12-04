# Preserved proposed execution plan (fresh_session)

Status: preserved before implementation on 2026-11-30. This is the plan proposed in Plan mode.
`plan.md` takes precedence wherever this record differs from it. No methodology in `plan.md` was changed.

## Pre-flight (read-only; to be re-established by `01_audit_data.py`)

Preliminary facts from read-only inspection:

| Check | Result |
|---|---|
| Shape | 7,284 rows × 46 columns |
| Matches / sets | 31 / 117 |
| Key uniqueness | 0 duplicates on `(match_id, set_no, game_no, point_no)` |
| Set labels | exactly one nonzero `set_victor` in every set (117/117) |
| Stored cumulative counts | inclusive of current point; 21 mismatches, all in `match_18`, set 1 |
| Tie-breaks | 31, all at 6–6 / game 13; 375 tie-break rows |
| Set endings | 86 regular + 31 tie-break; 7 five-set matches; 1 two-set match (`match_19`) |
| Set winners | player1 64, player2 53 |
| Missing values | none in predictors/target; only technical columns |
| Games/sets columns | consistent with game/set winners |
| Slot coding | confirmed via ace/break-point vs server |
| Set-point rule | `g >= 5` and `g - g_opp >= 1`, plus game point; owner = set winner at all 117 set endings |
| Tie-break formats | 30/31 consistent with T=7 (sets 1–4) / T=10 (set 5); 1 exception: `match_06`, set 4 ended 11–9 |
| Tournament field | absent; cannot confirm one tournament |

## Execution steps

### 1. Audit and target construction — `src/01_audit_data.py --run-id fresh_session`

Outputs to `results/execution/fresh_session/audit/`:

- `file_fingerprint.csv` — SHA-256, row/column counts, column names.
- `columns.csv` — actual columns for match/set/game/point order, point score, `point_victor`, `set_victor`, `server`, stored cumulative counts.
- `row_counts.csv` — raw 7,284; no drops at audit; every later filter appended with reason.
- `set_label_failures.csv` — expected empty; zero or multiple nonzero `set_victor` rows would be reported here and modelling would stop.
- `cumulative_count_check.csv` — inclusive `cumsum(point_victor == 1/2)` vs `p1_points_won`/`p2_points_won`; expected 21 mismatches, all `match_18` set 1; row identifiers saved.
- `tiebreak_rule_checks.csv` — the four synthetic cases in plan section 4.
- `observed_tiebreak_formats.csv` — discretionary addition: observed final tie-break scores vs assumed T.
- `integrity_checks.csv` — discretionary additions: games/sets columns vs game/set winners; server slot coding via ace/break-point columns; set-ending validation of the set-point rule; tie-break identification; retirement/2-set match; absence of a tournament column.
- `data_README.md` — run-specific column semantics, verified facts, anomalies, exact definitions.

Target construction: derive one `set_winner` per `(match_id, set_no)` from the single nonzero `set_victor`; assign to every row; define `y_set_p1 = 1` if `set_winner == 1`, else 0; verify constancy within set. Raw zeros are placeholders, not missing.

**Gate:** no model fitting until all audit outputs are saved. Hard failures stop the pipeline. Known anomalies are reported, not silently dropped.

### 2. Feature construction — `src/02_build_model_table.py --run-id fresh_session`

- Sort by `match_id`, `set_no`, `game_no`, `point_no`, original row index.
- Compute `prior_p1_wins`, `prior_p2_wins`, `prior_points`, `prior_share` from strictly earlier points (shifted cumulative counts; verified against the plan's offset formula).
- Compute `roll5_share` from the previous five completed points in the same match, coded 1/0 for player1/player2.
- Build the feature table exactly as plan section 5: 18-level `point_state_reg` (reference `0-0`), 5-level `reg_state_group` (reference `early`), absolute `p1_games`/`p2_games`, `p1_sets`/`p2_sets`, `set_no`, `server_p1`, 3-level `set_point_owner` (reference `none`), the two regular-game interactions, `is_tiebreak`, `is_deciding_set`, `tb_target_T`, numeric `tb_p1_points`/`tb_p2_points`/`tb_point_diff`, 3-level `tb_state_group` (reference `tb_early`), 3-level `tb_set_point_owner` (reference `none`), `tb_point_diff_x_server`, `tb_group_x_set_point`, `prior_share`, and `roll5_share` (M1 only).
- Tie-break rows: all regular-game dummies zero, `is_tiebreak=1`; non-tie-break rows: all `tb_*` dummies zero/0.
- Set-point rule: player1 if `p1_games >= 5` and `p1_games - p2_games >= 1` and the current regular-game score is 40–0/40–15/40–30/AD–40; analogous for player2; tie-break rows forced to `none`.
- Exclude the first five points of every match: 7,284 → 7,129; print before/after; append to `row_counts.csv`. All 31 matches have at least 6 points.
- Leakage checks (`leakage_checks.csv`): prior counts equal shifted cumsum; `roll5_share` equals the mean of the previous five outcomes; no current/future outcome, technical statistic, player identity or `match_id` is a predictor.
- Save `data/derived/fresh_session/model_table.csv` (identifiers, `y_set_p1`, unstandardized features) and `audit/feature_dictionary.csv`.

### 3. M0/M1 fitting and nested grouped CV — `src/03_fit_models.py --run-id fresh_session`

- `X_M0` = all features except `roll5_share`; `X_M1` = `X_M0` plus `roll5_share`.
- Outer `GroupKFold(n_splits=5)` grouped by `match_id`, no shuffle, frozen row order; save match-level `cv/outer_folds.csv`.
- Within each outer training fold, `GroupKFold(n_splits=3)` grouped by `match_id`; save `cv/inner_folds.csv` (`outer_fold`, `match_id`, `inner_fold`).
- L2 logistic regression, C grid `{0.01, 0.1, 1.0, 10.0}`, standardization fitted on each training fold only.
- Tune C by pooled inner-validation Brier across the three inner folds; ties → smaller C. Save `cv/tuning_curve.csv`.
- Refit on the full outer training fold with the selected C; predict the outer test fold. Use the same folds for M0 and M1.
- Save `predictions/oof_predictions.csv` with `match_id`, `set_no`, `game_no`, `point_no`, `outer_fold`, `C_M0`, `C_M1`, inner Brier at the selected C, `y`, `p_M0`, `p_M1`.
- Compute pooled `B_M0`, `B_M1`, `Delta = B_M1 - B_M0`; also per-fold and per-match Brier; save `metrics/main_brier.csv`, `metrics/brier_by_fold.csv`, `metrics/brier_by_match.csv`.
- Checks (`cv/cv_checks.csv`): identical folds for M0/M1; each point exactly once in OOF; no match in both train and test; predictions in [0,1]; C in grid; inner tuning uses only outer-training matches.

### 4. Paired match bootstrap — `src/04_bootstrap_uncertainty.py --run-id fresh_session`

- Load saved OOF predictions only.
- `N` = distinct matches in the OOF table (31).
- 5,000 replicates, seed 20261206; `numpy.random.default_rng(20261206)`.
- Each replicate: draw `N` match IDs with replacement; concatenate all OOF rows for each drawn match, preserving multiplicity; use the same draws for M0 and M1; recompute pooled Brier and `Delta`.
- Save replicate-level `uncertainty/match_bootstrap_replicates.csv` and summary `uncertainty/match_bootstrap.csv`.
- No refitting, re-tuning or fold regeneration. Do not report a p-value or posterior probability.

### 5. Sensitivity — `src/05_sensitivity.py --run-id fresh_session`

- Exclude `match_18` (the verified cumulative-count anomaly match); print rows before/after and the reason.
- Reuse the saved outer and inner fold assignments, restricted to remaining matches; do not regenerate folds.
- Same features, C grid, training-only preprocessing and tuning procedure.
- Save `sensitivity/brier_excluding_anomaly.csv` with `B_M0`, `B_M1`, `Delta`, N matches, N rows, per-fold values.
- Do not add `match_06` or any other newly flagged issue to the exclusion set without approval. If `match_18` is absent, report and stop.

### 6. Computational verification — `src/99_verify_brier.py --run-id fresh_session`

- Read only `predictions/oof_predictions.csv` and `metrics/main_brier.csv`.
- Independently recompute pooled `B_M0`, `B_M1`, `Delta` and per-fold values.
- Compare with tolerance `1e-12`; write `results/execution/verification/brier_recheck.csv`.
- No model refit.
- Also write `results/execution/verification/reproducibility_checks.md`.

### 7. Documentation and reporting

- `mistakes.md` at project root: separate source-data problems from agent mistakes.
- `results/execution/fresh_session/model_log/`: `agent_calls.jsonl`, `environment.txt`, `seeds.csv`, `model_specification.md`.
- `results/execution/fresh_session/report.md`: every number cites a saved `results/` file and the numbered script; limitations; no causal claims; student checks marked pending.
- No cross-run comparison is performed.

## Discretionary implementation choices

- Composite point identifier `(match_id, set_no, game_no, point_no)`; `point_no` is match-level.
- Tie-break detection via `p1_games == 6` and `p2_games == 6`.
- Prior counts via shifted cumulative counts.
- Fixed one-hot vocabularies and reference levels as in plan section 5.
- Set-point rule as above, validated at all 117 set endings.
- Standardization of all predictors on the relevant training fold only.
- Pooled inner-validation Brier for tuning; ties → smaller C.
- Match-level fold files.
- Bootstrap RNG `default_rng(20261206)`; percentile interpolation default.
- Verification tolerance `1e-12`.
- Extra audit checks as listed above.
- No project-level `data/README.md`.

## Genuine ambiguities and feasibility problems

1. Tie-break format exception: `match_06`, set 4 ended 11–9, requiring T=10 in a non-deciding set. Approved plan keeps T=7 in sets 1–4; report and disclose, do not silently change.
2. Two-set match `match_19` (retirement/withdrawal). Include because the target is the set winner; disclose.
3. No tournament identifier; cannot confirm one tournament.
4. `src/00_pseudonymize.py` and `data/README.md` absent by design; do not create or retrieve.
5. Perfect collinearity `tb_target_T` vs `is_deciding_set`; L2 resolves predictions, coefficients not identified.
6. Inner tuning metric unspecified in plan; use pooled inner-validation Brier.
7. Comparison script cannot run without other runs; do not perform cross-run comparison.
8. Student-performed Excel and manual checks remain pending.
