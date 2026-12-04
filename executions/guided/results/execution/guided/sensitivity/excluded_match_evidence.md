# Exclusion evidence — match_18

`results/execution/guided/audit/cumulative_count_summary.csv` records 21 distinct affected rows, `affected_match_codes = ['match_18']` and point numbers 21–41.

`results/execution/guided/audit/cumulative_count_by_match.csv` records mismatch cells only for `match_18` (18 in `p1`, 21 in `p2`, 21 distinct rows); the other 30 matches have zero mismatch cells.

Decision: exclude all 269 eligible rows of the whole match, not only the 21 inconsistent raw rows. No other match is excluded.
