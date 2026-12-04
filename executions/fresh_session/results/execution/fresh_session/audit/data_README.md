# Run-specific data audit README (fresh_session)

Source: `data/raw/tennis_points_pseudonymized.csv` (never modified).
SHA-256: `534318d27751adc1579d420c7fe30dbce878151fa9d53620872a56ee870379b0`.
Rows: 7284; columns: 46; matches: 31; sets: 117.

## Column semantics verified by the audit

- Each row is a prediction occasion at the START of a point. `p1_score` / `p2_score` are the point score at that moment; `p1_games` / `p2_games` are the games in the current set at the start of the current game; `p1_sets` / `p2_sets` are completed sets before the current set.
- `point_victor`, `game_victor`, `set_victor` and `server` use slot codes 1 and 2 for the player1 and player2 slots. They are not pseudonym strings. This was checked against `p1_ace` / `p2_ace` / `p1_break_pt` / `p2_break_pt` and `server`.
- `set_victor` is 0 on ordinary points and 1 or 2 on exactly one terminal row per set. Raw zeros are placeholders, not missing values. The derived target `y_set_p1` is constant within `(match_id, set_no)`.
- `p1_points_won` / `p2_points_won` are cumulative within the match and include the current point. They are used only for the audit comparison, never as predictors.
- `point_no` is a match-level running point index, not a within-game index. The unique key is `(match_id, set_no, game_no, point_no)`.
- Tie-breaks are identified by `p1_games == 6` and `p2_games == 6` at the start of the point (game 13 in this dataset). Tie-break scores are numeric in `p1_score` / `p2_score`; the 0/15/30/40/AD labels apply only to regular games.

## Audit findings

- Expected dimensions 7,284 points, 31 matches, 117 sets: observed 7284, 31, 117.
- Duplicate keys: 0. Matches with non-monotonic `point_no`: 0.
- Sets with a nonzero `set_victor` count other than one: 0.
- Sets with a non-constant derived target: 0.
- Inclusive cumulative-count mismatches: 21 rows, all in `match_18`, set 1 (see `cumulative_count_check.csv`). The stored columns are not used as predictors.
- Tie-break games: 31 in 31 sets; 375 tie-break rows.
- Synthetic tie-break rule checks passed: True.
- Observed tie-break final scores valid under the assumed T: True.
- Integrity checks passed: True.
- `match_19` is a two-set result in a best-of-five dataset; set 2 is a completed 6-2 set. It is retained because the target is the set winner.
- No tournament column is present, so "one tournament" cannot be confirmed.

## Exact feature definitions used later

- `prior_p1_wins` / `prior_p2_wins`: counts of `point_victor == 1` / `== 2` strictly before the current row within the match.
- `prior_share = prior_p1_wins / (prior_p1_wins + prior_p2_wins)`.
- `roll5_share`: mean of the previous five completed point outcomes in the match, coded 1 for player1 and 0 for player2.
- Regular set point: player1 if `p1_games >= 5` and `p1_games - p2_games >= 1` and the point score is 40-0, 40-15, 40-30 or AD-40; player2 analogously. Validated at all 117 set-ending rows.
- Tie-break set point: player1 if `tb_p1_points >= T - 1` and `tb_p1_points - tb_p2_points >= 1`; player2 analogously. `T = 7` in sets 1-4 and `T = 10` in set 5.
