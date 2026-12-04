# Data audit README (run `autonomous`)

This file is a run-specific copy of the audit documentation. It does not
replace the shared `data/README.md`.

## Input

- Path: `data/raw/tennis_points_pseudonymized.csv`
- SHA-256: `534318d27751adc1579d420c7fe30dbce878151fa9d53620872a56ee870379b0`
- Rows: 7284; columns: 46
- Matches: 31; sets: 117

## Structure observed

- Each row is one prediction occasion at the start of a point.
- `p1_score`/`p2_score` are the score at the start of the point. In
  regular games they use `0/15/30/40/AD`; in tie-break games they are
  numeric point counts. Tie-breaks are identified by games 6-6 (all such
  rows are `game_no == 13`).
- `set_victor` is 0 on ordinary points and 1 or 2 on exactly one row per
  set, always the last row of the set.
- `p1_sets`/`p2_sets` count completed sets before the current point.
- `p1_points_won`/`p2_points_won` are cumulative counts including the
  current point.
- `point_no` is continuous within a match, not within a set.

## Known issues

- Cumulative-count anomaly: 21 rows, all in
  match_18. The stored
  counts are stale in a segment and resynchronise later. The stored
  columns are not used as predictors; prediction features are rebuilt
  from `point_victor`.
- Two-set match: `match_19` has only 2 sets. Its cause is not inferred
  here. It has no tie-break, so the tie-break target rule is unaffected.
- No tournament column is present, so the one-tournament expectation
  cannot be verified from the CSV.

## Checks

See `audit_summary.csv`, `dimension_checks.csv`, `domain_checks.csv`,
`key_checks.csv`, `set_label_failures.csv`, `set_target_summary.csv`,
`cumulative_count_check.csv`, `tiebreak_inventory.csv`,
`tiebreak_rule_checks.csv`, `extra_checks.csv` and `row_counts.csv`.

## Hard-stop status

- Required-field missing values: 0
- Set-label failures: 0
- Cumulative mismatches: 21 rows in 1 match(es)
- Tie-break rule checks passed: True
- Extra checks passed: True
