# Plan

Status labels used below:
- `[APPROVED]` — methodological choice now agreed and to be implemented.
- `[AWAITING AUDIT]` — dataset fact supplied or expected but not yet verified in the CSV.
- `[VERIFIED]` — observed from the project tree only: the dataset file exists and `src/00_pseudonymize.py` is unchanged; no dataset contents have been inspected.
- `[EXTERNAL CHECK, TO VERIFY LOCALLY]` — an independent check of the supplied original reported 21 inconsistent cumulative-count rows; this must be reproduced locally.

Deliverable: Business Analytics, proposal 5, "Analyst on demand".
Deadline: 6 December 2026 `[AWAITING AUDIT]`.
Every number in the final write-up will cite both a saved file under `results/execution/<run_id>/` and the numbered script in `src/` that produced it.

## Research question

Does the proportion of the previous five points won improve prediction of the current set winner beyond the scoring situation, server and prior within-match performance?

Scope and dataset `[AWAITING AUDIT / VERIFIED]`:
- Quantitative analysis only. Text-derived variables are outside the current scope.
- Dataset: `data/raw/tennis_points_pseudonymized.csv` `[VERIFIED: file exists; contents unverified]`.
- Expected dimensions to verify through a reproducible audit: 7,284 points, 31 matches and 117 sets `[AWAITING AUDIT]`.
- Each row is one **prediction occasion at the START of a point**, not a completed-point prediction. The target is the eventual winner of the set containing that point, expressed from a consistent player1 perspective.
- The file `src/00_pseudonymize.py` remains unchanged `[VERIFIED]`.

### Perspective and leakage rule `[APPROVED]`

- Outcome codes `1` and `2` refer to **player slots** (player1 slot and player2 slot), not to the pseudonym strings in the `player1`/`player2` columns. The mapping must never be inferred from those strings.
- Player codes and `match_id` are never predictors. `match_id` is used only for ordering, lagging, grouping and fold assignment.
- Only information available at the start of the point may be used: point/game/set scores at that moment, server, set number, and counts from strictly earlier points.
- The current point's `point_victor`, the raw `set_victor` as a predictor, `game_victor`, `match_victor`, technical statistics and any later-point information are excluded.

## Theory and expected result

Theory `[APPROVED]`: the previous five points may summarise temporary form, momentum, fatigue or match dynamics that are not fully captured by the score, the server and cumulative within-match point-win share. A short rolling window could therefore add predictive signal about the set winner.

Expected result `[APPROVED, NOT ASSUMED]`: M1 will show a small lower out-of-fold Brier score than M0. The expected effect is modest because cumulative point-win share may already absorb most stable player-strength information, and a five-point window is noisy.

The comparison is predictive only. No causal interpretation will be made.

## Result that would contradict the theory

Define the primary comparison as:

`Delta = Brier(M1) - Brier(M0)`

using the pooled out-of-fold Brier scores defined below `[APPROVED]`.

Interpretation `[APPROVED]`:
- `Delta < 0` favours M1.
- A nonnegative estimate means **no observed improvement in that evaluation**.
- An uncertainty interval spanning zero means the comparison is **inconclusive**; it is not a stronger contradiction.
- An interval entirely below zero supports improvement, subject to the exploratory uncertainty method's limitations.
- An interval entirely above zero supports worse performance, subject to the same limitations.

The theory is not supported if the primary estimate of `Delta` is nonnegative. This is a predictive result only; it is not evidence about causal effects of recent form.

## Planned analysis and tests

### 1. Reproducible audit and documentation before model fitting — `src/01_audit_data.py` `[APPROVED]`

The audit runs first and no model is fitted until its outputs and documentation are saved.

All run-specific audit outputs go to `results/execution/<run_id>/audit/`. A run-specific copy of the audit documentation goes to `results/execution/<run_id>/audit/data_README.md`. The project-level `data/README.md` remains shared documentation assembled from the approved guided audit; autonomous and fresh-session runs never overwrite it.

The audit will:
- Read only `data/raw/tennis_points_pseudonymized.csv`; never access the original dataset outside the project folder.
- Save the file SHA-256, row count, column count and column names to `results/execution/<run_id>/audit/`.
- Check the expected 7,284 points, 31 matches and 117 sets, and report any deviation `[AWAITING AUDIT]`.
- Identify the actual columns for match, set, game and point order, point score, tie-break score, `point_victor`, `set_victor`, `server` and stored cumulative-count columns.
- Check key uniqueness on `(match_id, set_no, game_no, point_no)`, missing values, code domains and sortable point order.
- Validate raw set labels as specified in section 2.
- Reconstruct cumulative counts **including the current point** and compare them with stored cumulative columns, as specified in section 3.
- Validate tie-break rules as specified in section 4.
- Confirm that tie-break games can be identified and that at least one tie-break exists.
- Print the number of rows before and after every filter or drop, with the reason, to `results/execution/<run_id>/audit/row_counts.csv`.

### 2. Raw set labels and target construction `[APPROVED]`

The supplied dataset has `set_victor = 0` on ordinary points and `1` or `2` on the terminal point of a set `[AWAITING AUDIT]`:

- Outcome code `1` means the player1 slot; outcome code `2` means the player2 slot. These are slot codes, not pseudonym strings.
- Raw zeros are expected placeholders on non-terminal points. They are **not** missing values and are **not** invalid set outcomes.
- For each `(match_id, set_no)`, count rows where `set_victor` is nonzero. A complete, valid set must have **exactly one** nonzero terminal winner indicator.
- Derive one `set_winner` value from that single nonzero row and assign it to **every** row in the same `(match_id, set_no)`.
- Define `y_set_p1 = 1` if the derived `set_winner == 1` and `0` if `set_winner == 2`.
- Check that the **derived target** `y_set_p1` is constant within `(match_id, set_no)`. The original raw `set_victor` is not expected to be constant because it contains zeros; it is not the target.
- If a set has zero or multiple nonzero `set_victor` rows, report the affected match/set and row identifiers to `results/execution/<run_id>/audit/set_label_failures.csv` before any modelling. Do **not** silently drop the set and do **not** quietly convert zeros to missing. Any handling decision is made only after the issue is reported.

### 3. Cumulative counts: audit calculation versus prediction features `[APPROVED]`

Two calculations are kept explicitly separate.

1. **Audit calculation, including the current point**
   - In point order within each match:
     - `cum_p1_wins_incl = cumsum(point_victor == 1)`
     - `cum_p2_wins_incl = cumsum(point_victor == 2)`
     - `cum_points_incl = cumsum(point_victor in {1, 2})`
   - Compare `cum_p1_wins_incl` with the stored player1 cumulative-win column and `cum_p2_wins_incl` with the stored player2 cumulative-win column, using the actual column names identified by the audit. Also compare `cum_points_incl` with any stored total-points column.
   - Reproduce locally the independent finding of 21 inconsistent rows `[EXTERNAL CHECK, TO VERIFY LOCALLY]`. Report the exact local count and row identifiers to `results/execution/<run_id>/audit/cumulative_count_check.csv`. If the local count differs from 21, report and investigate before modelling.

2. **Prediction-feature calculation, strictly earlier points only**
   - `prior_p1_wins = cum_p1_wins_incl - 1(point_victor == 1 on the current row)`
   - `prior_p2_wins = cum_p2_wins_incl - 1(point_victor == 2 on the current row)`
   - `prior_points = prior_p1_wins + prior_p2_wins`
   - `prior_share = prior_p1_wins / prior_points` for points with at least one prior point.
   - `roll5_share` uses the previous five completed point outcomes in the same match, coded `1` for `point_victor == 1` and `0` for `point_victor == 2`, excluding the current point.
   - Both features are checked against the current row's `point_victor` before fitting.

The first-five-points exclusion applies to **both M0 and M1**, so both models use exactly the same observations.

### 4. Tie-break rules and pre-fit checks `[APPROVED RULE; AWAITING AUDIT CONFIRMATION]`

For this men's best-of-five dataset:

- The tie-break target is `T = 7` in sets 1–4 and `T = 10` in set 5.
- Both formats require a two-point winning margin.
- The deciding-set indicator is derived from `set_no == 5`. Do **not** infer the deciding set from the last observed set of a match: a match ending in set 3 still uses a seven-point tie-break in that set.
- Player1 tie-break set point: `tb_p1_points >= T - 1` **and** `tb_p1_points - tb_p2_points >= 1`.
- Player2 tie-break set point: `tb_p2_points >= T - 1` **and** `tb_p2_points - tb_p1_points >= 1`.

Before fitting, the audit computes the following checks and saves them to `results/execution/<run_id>/audit/tiebreak_rule_checks.csv`:

| Case | Set | Tie-break score | Expected outcome |
| --- | --- | --- | --- |
| Ordinary tie-break | Set 1–4, `T = 7` | 6–5 | Player1 has a set point |
| Fifth-set tie-break | Set 5, `T = 10` | 6–5 | Neither player has a set point |
| Fifth-set tie-break | Set 5, `T = 10` | 9–8 | Player1 has a set point |
| Fifth-set tie-break | Set 5, `T = 10` | 9–9 | Neither player has a set point |

Any failed check is reported before model fitting.

### 5. Model table and revised feature representation — `src/02_build_model_table.py` `[APPROVED]`

All rows are ordered by `match_id`, `set_no`, `game_no`, `point_no` with a stable tie-breaker. Lags are computed within `match_id` only.

The run-specific transformed dataset is saved to `data/derived/<run_id>/model_table.csv`.

Regular-game point-score states are encoded as genuine categorical variables. Tie-break scores are handled separately with their actual numeric scores and the win-by-two rules in section 4; the 0/15/30/40/AD mapping is never applied to tie-break points. Absolute game scores are retained as `p1_games` and `p2_games`, not replaced by a single difference. Interactions use collapsed groups, so there is no full crossing of every category with every other category.

| Feature | Representation | Definition / rule | Model |
| --- | --- | --- | --- |
| `point_state_reg` | One-hot categorical, 18 levels, reference `0-0` | Regular-game point score at the start of the point from raw labels: `0-0`, `0-15`, `0-30`, `0-40`, `15-0`, `15-15`, `15-30`, `15-40`, `30-0`, `30-15`, `30-30`, `30-40`, `40-0`, `40-15`, `40-30`, `40-40`, `AD-40`, `40-AD`. Tie-break rows are encoded as all zeros; `is_tiebreak` marks them. | M0, M1 |
| `reg_state_group` | One-hot categorical, 5 levels, reference `early` | Collapsed from `point_state_reg` for interactions only. `early` is **exactly** `0-0`, `0-15`, `15-0`, `15-15` (not a literal `max points <= 1` rule on raw labels). `thirty` has 30 with no 40/AD; `forty` has one side 40 and the other below 40; `deuce` is `40-40`; `advantage` is `AD-40` or `40-AD`. Tie-break rows all zeros. | M0, M1 |
| `p1_games`, `p2_games` | Numeric | Absolute games in the current set at the start of the point. Retains absolute game-score information. | M0, M1 |
| `p1_sets_won`, `p2_sets_won` | Numeric | Absolute completed sets before the point. | M0, M1 |
| `set_no` | Numeric | Set index. | M0, M1 |
| `server_p1` | Binary | 1 if player1 slot serves at the start of the point, else 0. | M0, M1 |
| `set_point_owner` | One-hot categorical, 3 levels, reference `none` | Regular games only. `p1` if player1 can win the set by winning this game, using absolute game scores (for example 5-0 to 5-4 or 6-5) **and** a game-point state (40-0/40-15/40-30/AD). Analogous for `p2`. Otherwise `none`. Tie-break rows forced to `none`. Exact game-score condition to be confirmed against audited format. | M0, M1 |
| `reg_group_x_server` | Interaction terms | Non-reference `reg_state_group` dummies × `server_p1`. Chosen because point-score pressure differs by server. | M0, M1 |
| `reg_group_x_set_point` | Interaction terms | Non-reference `reg_state_group` dummies × non-reference `set_point_owner` dummies. Chosen because the same score means something different near set end. No triple crossing. | M0, M1 |
| `is_tiebreak` | Binary | 1 if the current game is a tie-break, detected from audited 6-6 game score/game number or an explicit flag if present. | M0, M1 |
| `is_deciding_set` | Binary | 1 if `set_no == 5` in this best-of-five dataset. Determines the tie-break target; never inferred from the last observed set of a match. | M0, M1 |
| `tb_target_T` | Numeric | 7 if `set_no` in {1, 2, 3, 4}; 10 if `set_no == 5`. Known at the start of the point. | M0, M1 |
| `tb_p1_points`, `tb_p2_points` | Numeric | Actual numeric tie-break points at the start of the point, e.g. 0, 1, 2, … . No 0/15/30/40/AD mapping. Non-tie-break rows set to 0. | M0, M1 |
| `tb_point_diff` | Numeric | `tb_p1_points - tb_p2_points`. | M0, M1 |
| `tb_state_group` | One-hot categorical, 3 levels, reference `tb_early` | Thresholds use `T - 1` from `tb_target_T`. `tb_early`: both `tb_p1_points < T - 1` and `tb_p2_points < T - 1`. `tb_one_at_target`: exactly one player has `>= T - 1`. `tb_both_at_target`: both players have `>= T - 1`. Works for both `T = 7` and `T = 10`. Non-tie-break rows all zeros. | M0, M1 |
| `tb_set_point_owner` | One-hot categorical, 3 levels, reference `none` | `p1` if `tb_p1_points >= T - 1` and `tb_point_diff >= 1`; `p2` if `tb_p2_points >= T - 1` and `tb_point_diff <= -1`; otherwise `none`. This encodes the required two-point margin. | M0, M1 |
| `tb_point_diff_x_server` | Interaction | `tb_point_diff × server_p1`. Chosen because tie-break serving pressure depends on score. | M0, M1 |
| `tb_group_x_set_point` | Interaction terms | Non-reference `tb_state_group` dummies × non-reference `tb_set_point_owner` dummies, tie-break rows only. Limited to these small groups. | M0, M1 |
| `prior_share` | Numeric | Strictly earlier player1-slot point wins / strictly earlier completed points in the same match, reconstructed excluding the current point. | M0, M1 |
| `roll5_share` | Numeric | Mean of the previous five completed point outcomes in the same match, coded 1 for `point_victor == 1` and 0 for `point_victor == 2`. Window may cross set boundaries. | M1 only |

Additional rules `[APPROVED]`:
- M1 contains exactly the same predictors as M0 plus `roll5_share`.
- The first five points of every match are excluded from both models.
- One-hot vocabularies are fixed by rule where possible; any data-driven category handling and all scaling are fitted on training folds only.
- Row-exclusion counts and reasons go to `results/execution/<run_id>/audit/row_counts.csv`.

### 6. Models, deterministic cross-validation and tuning — `src/03_fit_models.py` `[APPROVED]`

M0 and M1 are compared as follows:

- Regularized logistic regression with L2 penalty and standardization fitted inside each training fold. Rationale: correlated score features are stabilized without dropping predictors.
- Small predefined grid: `C ∈ {0.01, 0.1, 1.0, 10.0}`.
- Deterministic `GroupKFold(n_splits=5)` for the outer folds, grouped by `match_id`, with no shuffle. Row order is frozen in `data/derived/<run_id>/model_table.csv`.
- Deterministic `GroupKFold(n_splits=3)` within each outer training fold for inner tuning.
- Save **both** outer and inner fold assignments:
  - `results/execution/<run_id>/cv/outer_folds.csv`
  - `results/execution/<run_id>/cv/inner_folds.csv`
- The saved fold assignments are reused unchanged for M0 and M1.
- Select `C` using the best inner grouped Brier score; break ties by the smaller `C`. Tuning uses only the outer training fold's matches.
- No `StratifiedGroupKFold` is used.
- Save out-of-fold predictions to `results/execution/<run_id>/predictions/oof_predictions.csv` with `match_id`, point identifier, outer fold, inner tuning summary, `y`, `p_M0`, `p_M1`, `C_M0` and `C_M1`. `match_id` is retained for grouping only.

### 7. Primary metric and paired match bootstrap `[APPROVED]`

Primary metric:
- Pooled point-level Brier over all eligible out-of-fold points: `B = mean((p_i - y_i)^2)`, with each eligible point appearing exactly once.
- Report `B_M0`, `B_M1` and `Delta = B_M1 - B_M0`.
- Also save per-fold and per-match Brier values, but the pooled point-level value is the single primary number.
- Main metric table: `results/execution/<run_id>/metrics/main_brier.csv`.

Exploratory paired match bootstrap:
- Use **5,000** paired replicates with seed **20261206**.
- Let `N` be the number of distinct matches present in the relevant analysis table. In each replicate, sample `N` match IDs with replacement, so the number of sampled matches always equals the number present in the analysis.
- Preserve multiplicity: if a match is drawn three times, all of its saved out-of-fold point rows enter the replicate three times. Do not use a unique-membership filter.
- Use the **same drawn multiset of matches** for M0 and M1, paired row by row.
- Recompute pooled Brier and `Delta` from the saved out-of-fold predictions only.
- This evaluates variation in the saved out-of-fold losses; it does **not** refit the models, re-tune `C`, or regenerate folds.
- Report the 2.5th and 97.5th percentiles of `Delta` and summarize intervals using the interpretation rules above.
- Do **not** interpret the fraction of negative bootstrap differences as a posterior probability or a formal p-value.
- Script: `src/04_bootstrap_uncertainty.py`; output: `results/execution/<run_id>/uncertainty/match_bootstrap.csv`.

### 8. Sensitivity check — `src/05_sensitivity.py` `[APPROVED]`

Re-run M0/M1 after excluding the specific match with the cumulative-count anomaly, verified locally in section 3:

- Read and preserve the saved outer **and** inner fold assignments from `results/execution/<run_id>/cv/`, keeping only rows for the remaining matches. Do not regenerate folds.
- Keep the same features, C grid, training-only preprocessing and tuning procedure.
- Print rows before and after the exclusion with the reason.
- Save results to `results/execution/<run_id>/sensitivity/brier_excluding_anomaly.csv`.
- Do **not** automatically broaden the exclusion to every newly flagged issue. If additional problems are found, report them and ask before changing the exclusion set. If the verified anomaly match is absent, report and stop rather than substituting another match.

### 9. Guided, autonomous and fresh-session executions `[APPROVED]`

- Reserved run IDs: `guided`, `autonomous`, `fresh_session`, plus `comparison` and `verification` for cross-run deliverables. Every analysis-output path resolves as `results/execution/<run_id>/...`.
- Each script accepts `--run-id`, which controls both `results/execution/<run_id>/` and `data/derived/<run_id>/`.
- Guided execution: human checkpoints after the audit and after feature construction. Outputs in `results/execution/guided/`.
- Autonomous execution: receives only the approved `plan.md`, `AGENTS.md` and dataset path. It must **not** read or use the guided session's results, notes or conclusions as instructions. Outputs in `results/execution/autonomous/`.
- Fresh-session rerun: a separate session with the same approved inputs and seeds. Outputs in `results/execution/fresh_session/`.
- Outputs are separate throughout the pipeline. Only the final comparison step reads across run directories.
- `src/06_compare_executions.py` writes `results/execution/comparison/choice_comparison.md` and a numeric output-difference table describing choices and deviations.
- Save model/version, prompts, outputs and seeds for every model call in each run's directory.
- Actual errors, checks and corrections go in `mistakes.md`, with source-data problems recorded separately from agent mistakes.

## Independent verification

Independent verification consists of three distinct checks `[APPROVED]`:

1. **Computational verification script — `src/99_verify_brier.py`**
   - Reads only saved out-of-fold predictions from `results/execution/<run_id>/predictions/`.
   - Independently recomputes `B_M0`, `B_M1`, `Delta` and per-fold values.
   - Compares them with `results/execution/<run_id>/metrics/main_brier.csv`.
   - Writes `results/execution/verification/brier_recheck.csv`.
   - No model is refitted.

2. **Student-performed Excel recomputation**
   - Using the saved predictions, compute `(p_M0 - y)^2` and `(p_M1 - y)^2` row by row in Excel.
   - Average each column to obtain the two pooled Brier scores, then compute `Delta = Brier(M1) - Brier(M0)`.
   - Save the workbook or exported sheet and the recorded formulas under `results/execution/verification/`, e.g. `results/execution/verification/brier_excel.xlsx`.
   - This is a separate human check of the primary numbers, not a model rerun.

3. **Manual point and set checks**
   - Inspect a small, seed-selected set of prediction occasions: the first eligible START-of-point row, a deuce/advantage point, a tie-break point, a point after a set boundary and one additional random eligible point.
   - Verify the derived set target, including one tie-break set, against the single nonzero `set_victor` row and final set score where available.
   - Save evidence and conclusions to `results/execution/verification/manual_checks.md`. These are additional checks, not replacements for the computational verification or Excel recomputation.

Reproducibility checks `[APPROVED]`:
- Confirm identical outer and inner fold assignments for M0 and M1.
- Confirm that bootstrap uses 5,000 replicates, seed 20261206, `N` sampled matches per replicate, preserved multiplicity and the same draws for both models.
- Confirm that sensitivity preserves saved outer and inner fold assignments for remaining matches.
- Confirm that guided, autonomous and fresh-session outputs remain separate and that the autonomous run did not consume guided results.
- Confirm that seeds, model names/versions, prompts and outputs are logged.

Limitations to state in the write-up `[AWAITING AUDIT / APPROVED]`:
- Few matches: 31 expected, verified in the audit.
- Points are correlated within match, set and game; the bootstrap resamples matches but remains exploratory and does not refit the pipeline.
- One tournament is expected; the audit should confirm this and the limitation must be updated if false.
- A five-point window is noisy and the point-weighted Brier gives more weight to longer sets/matches.
- Prediction occasions are at the START of points; this is predictive analysis only, with no causal claims. Where uncertainty remains, I will say "I am not sure".
