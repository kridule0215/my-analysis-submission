# Analysis choices - run `autonomous`

These are implementation choices consistent with `plan.md`. No approved
methodological choice was changed silently.

## Inputs and scope

- Input: `data/raw/tennis_points_pseudonymized.csv` (read-only).
- SHA-256: `534318d27751adc1579d420c7fe30dbce878151fa9d53620872a56ee870379b0`.
- Rows: 7284; columns: 46.
- Run ID: `autonomous`. Run-specific outputs: `results/execution/autonomous/`; derived table: `data/derived/autonomous/`.
- No access to the previous project. No cross-execution comparison.
- `src/00_pseudonymize.py` is absent by design in this workspace; its
  absence is not counted as an error and it was not retrieved.

## Target and row exclusion

- Target: for each `(match_id, set_no)`, the single nonzero `set_victor`
  row defines the set winner; `y_set_p1 = 1` if the winner is slot 1,
  else 0. The target is assigned to every row in the set.
- Raw `set_victor = 0` on ordinary points is a placeholder, not missing.
- No set was dropped; all 117 sets had exactly one nonzero terminal row.
- The first five points of every match are excluded from both models:
  7,284 -> 7,129 rows (155 dropped).

## Feature rules and column-name mappings

- `point_state_reg`: 18-level regular-game score state; reference `0-0`;
  tie-break rows all zero.
- `reg_state_group`: collapsed group; reference `early`;
  `early = {0-0, 0-15, 15-0, 15-15}`; `thirty` has 30 with no 40/AD;
  `forty` has one side 40 and the other below 40; `deuce = 40-40`;
  `advantage = AD-40 or 40-AD`; tie-break rows all zero.
- `set_point_owner`: regular games only. `p1` if `p1_games >= 5`,
  `p1_games > p2_games`, and player 1 has a game point (`AD-40`, or `40`
  against `0/15/30`); `p2` analogously; otherwise `none`; tie-break rows
  `none`.
- `is_tiebreak`: `p1_games == 6 and p2_games == 6`. All such rows were
  `game_no == 13`.
- `is_deciding_set`: `set_no == 5`; preserved on every row.
- `tb_target_T`: 7 for sets 1-4, 10 for set 5; preserved on every row.
- `tb_p1_points`, `tb_p2_points`, `tb_point_diff`: numeric tie-break
  points and difference; zero outside tie-breaks.
- `tb_state_group`: reference `tb_early`; `tb_one_at_target` if exactly
  one player has `>= T-1`; `tb_both_at_target` if both do; non-tie-break
  rows all zero.
- `tb_set_point_owner`: `p1` if `tb_p1_points >= T-1` and
  `tb_point_diff >= 1`; `p2` if `tb_p2_points >= T-1` and
  `tb_point_diff <= -1`; otherwise `none`; non-tie-break rows `none`.
- `prior_share`: strictly earlier player1 wins / strictly earlier
  completed points, rebuilt from `point_victor`.
- `roll5_share`: mean of the previous five completed point outcomes
  (1 = player1, 0 = player2); M1 only.
- Interactions: `reg_group_x_server` (4 terms), `reg_group_x_set_point`
  (8 terms), `tb_point_diff_x_server` (1 term), `tb_group_x_set_point`
  (4 terms). No triple crossing.
- `server_p1`: 1 if `server == 1`.

### Column mapping

| Column | Type | Models | Reference |
|---|---|---|---|
| `p1_games` | numeric | M0,M1 |  |
| `p2_games` | numeric | M0,M1 |  |
| `p1_sets` | numeric | M0,M1 |  |
| `p2_sets` | numeric | M0,M1 |  |
| `set_no` | numeric | M0,M1 |  |
| `server_p1` | binary | M0,M1 |  |
| `is_tiebreak` | binary | M0,M1 |  |
| `is_deciding_set` | binary | M0,M1 |  |
| `tb_target_T` | numeric | M0,M1 |  |
| `tb_p1_points` | numeric | M0,M1 |  |
| `tb_p2_points` | numeric | M0,M1 |  |
| `tb_point_diff` | numeric | M0,M1 |  |
| `prior_share` | numeric | M0,M1 |  |
| `roll5_share` | numeric | M1 |  |
| `psr_0_15` | one-hot | M0,M1 | 0-0 |
| `psr_0_30` | one-hot | M0,M1 | 0-0 |
| `psr_0_40` | one-hot | M0,M1 | 0-0 |
| `psr_15_0` | one-hot | M0,M1 | 0-0 |
| `psr_15_15` | one-hot | M0,M1 | 0-0 |
| `psr_15_30` | one-hot | M0,M1 | 0-0 |
| `psr_15_40` | one-hot | M0,M1 | 0-0 |
| `psr_30_0` | one-hot | M0,M1 | 0-0 |
| `psr_30_15` | one-hot | M0,M1 | 0-0 |
| `psr_30_30` | one-hot | M0,M1 | 0-0 |
| `psr_30_40` | one-hot | M0,M1 | 0-0 |
| `psr_40_0` | one-hot | M0,M1 | 0-0 |
| `psr_40_15` | one-hot | M0,M1 | 0-0 |
| `psr_40_30` | one-hot | M0,M1 | 0-0 |
| `psr_40_40` | one-hot | M0,M1 | 0-0 |
| `psr_AD_40` | one-hot | M0,M1 | 0-0 |
| `psr_40_AD` | one-hot | M0,M1 | 0-0 |
| `rsg_thirty` | one-hot | M0,M1 | early |
| `rsg_forty` | one-hot | M0,M1 | early |
| `rsg_deuce` | one-hot | M0,M1 | early |
| `rsg_advantage` | one-hot | M0,M1 | early |
| `spo_p1` | one-hot | M0,M1 | none |
| `spo_p2` | one-hot | M0,M1 | none |
| `tbsg_one_at_target` | one-hot | M0,M1 | tb_early |
| `tbsg_both_at_target` | one-hot | M0,M1 | tb_early |
| `tbspo_p1` | one-hot | M0,M1 | none |
| `tbspo_p2` | one-hot | M0,M1 | none |
| `rsg_thirty_x_server` | interaction | M0,M1 |  |
| `rsg_forty_x_server` | interaction | M0,M1 |  |
| `rsg_deuce_x_server` | interaction | M0,M1 |  |
| `rsg_advantage_x_server` | interaction | M0,M1 |  |
| `rsg_thirty_x_spo_p1` | interaction | M0,M1 |  |
| `rsg_thirty_x_spo_p2` | interaction | M0,M1 |  |
| `rsg_forty_x_spo_p1` | interaction | M0,M1 |  |
| `rsg_forty_x_spo_p2` | interaction | M0,M1 |  |
| `rsg_deuce_x_spo_p1` | interaction | M0,M1 |  |
| `rsg_deuce_x_spo_p2` | interaction | M0,M1 |  |
| `rsg_advantage_x_spo_p1` | interaction | M0,M1 |  |
| `rsg_advantage_x_spo_p2` | interaction | M0,M1 |  |
| `tb_point_diff_x_server` | interaction | M0,M1 |  |
| `tbsg_one_at_target_x_tbspo_p1` | interaction | M0,M1 |  |
| `tbsg_one_at_target_x_tbspo_p2` | interaction | M0,M1 |  |
| `tbsg_both_at_target_x_tbspo_p1` | interaction | M0,M1 |  |
| `tbsg_both_at_target_x_tbspo_p2` | interaction | M0,M1 |  |

## Selective standardisation

Continuous numeric columns standardised inside each training fold:
`p1_games, p2_games, p1_sets, p2_sets, set_no, tb_target_T, tb_p1_points, tb_p2_points, tb_point_diff, prior_share, roll5_share`.

Unscaled: one-hot dummies, `server_p1`, `is_tiebreak`,
`is_deciding_set`, and all interaction columns. The same rule is used
for M0 and M1 and for the primary and sensitivity analyses.

## Solver settings

- `LogisticRegression(penalty='l2', solver='lbfgs', C in [0.01, 0.1, 1.0, 10.0],
  max_iter=20000, tol=1e-08, fit_intercept=True,
  class_weight=None)`.
- No class weighting; no multinomial option; deterministic `lbfgs`.
- Non-converged fits: 0.

## Cross-validation and tuning

- Outer: `GroupKFold(n_splits=5)`, grouped by `match_id`, no shuffle.
- Inner: `GroupKFold(n_splits=3)` within each outer training fold,
  grouped by `match_id`, no shuffle.
- Same saved folds for M0 and M1.
- `C` selected by the best pooled inner out-of-fold Brier; ties broken
  by the smaller `C`.
- M1 = M0 + `roll5_share`; M0 has 57 features, M1 has 58.

## Primary metric and bootstrap

- Primary: pooled point-level Brier over all 7,129 out-of-fold points;
  `Delta = B_M1 - B_M0`.
- Bootstrap: 5,000 paired replicates; seed 20261206; N = 31 matches
  drawn with replacement per replicate; multiplicity preserved; same
  draws for M0 and M1; no refit, no re-tune, no fold regeneration.
- Interval: 2.5th and 97.5th percentiles of `Delta`. The fraction of
  negative differences is reported but not interpreted as a p-value.

## Sensitivity

- Excluded match: `match_18` (the unique match with
  the verified cumulative-count anomaly).
- Outer and inner fold assignments preserved for the remaining matches;
  folds were not regenerated.
- Same features, C grid, standardisation and tuning procedure.
- Rows: 7,129 -> 6,860; matches: 31 -> 30.

## Verification

- Computational recheck: `src/99_verify_brier.py`; tolerance 1e-12;
  no refit. All checks passed: True.
- Excel recomputation and manual point/set checks are student-performed
  and remain **pending**. They are not claimed as completed.

## Notes and known redundancies

- `tb_target_T`, `is_deciding_set` and `set_no` are deterministic
  functions of one another; L2 handles the collinearity.
- `tb_p1_points`, `tb_p2_points` and `tb_point_diff` are linearly
  dependent; L2 handles the collinearity.
- `point_state_reg` and `reg_state_group` are nested encodings; L2
  handles the collinearity.
- `rsg_thirty_x_spo_p1`, `rsg_thirty_x_spo_p2`, `rsg_deuce_x_spo_p1`
  and `rsg_deuce_x_spo_p2` are zero by construction under the approved
  set-point rule (a set point cannot occur in the `thirty` or `deuce`
  group). This is not a bug.
- `match_19` has 2 sets; it is kept in the primary analysis. Its cause
  is not inferred. No optional sensitivity excluding it was run.
- No tournament column is present, so the one-tournament expectation
  cannot be verified from the CSV.
