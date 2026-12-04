# Data README — pseudonymized tennis points CSV

This README documents only the pseudonymized CSV inside this project. It does not access, inspect or verify the original dataset. The provenance manifest states a source file name, but the tournament and year cannot be verified from pseudonymized identifiers alone.

## Status labels

- `Observed`: read directly from the CSV or provenance manifest during this audit.
- `Documented`: stated in `data/data_provenance.json`.
- `Unverified interpretation`: inferred from a column name or convention; not independently confirmed.

## Audit metadata

- Audit script: `src/01_audit_data.py`
- Run ID: `guided`
- Raw file: `data/raw/tennis_points_pseudonymized.csv`
- Raw SHA-256: `534318d27751adc1579d420c7fe30dbce878151fa9d53620872a56ee870379b0`
- Manifest hash matches raw file: `True`

## Documented provenance facts (from manifest)

- `method`: `Stable codes from sorted unique player names and match IDs; same player code across matches.`
- `scope`: `Pseudonymization only. No numerical cleaning, imputation, filtering, or modelling.`
- `changed_columns`: `['match_id', 'player1', 'player2']`
- `row_order_preserved`: `True`
- `all_other_cells_preserved`: `True`
- `original_modified`: `False`
- `identifier_mapping_written_to_disk`: `False`
- `source_file_name`: `2024_Wimbledon_featured_matches.csv`
- `transformation_version`: `1.0`

The manifest's `source_file_name` is a documented string, not an independently verified tournament/year.

## Observed facts

| Item | Observed | Expected | Status |
| --- | ---: | ---: | --- |
| Rows | 7284 | 7284 | match |
| Columns | 46 | 46 | match |
| Matches | 31 | 31 | match |
| Sets | 117 | 117 | match |
| Games | 1188 | 1188 | match |
| Distinct player codes | 32 | 32 | match |

## Column dictionary

| Column | Observed dtype | Observed non-null / unique | Meaning | Units | Status |
| --- | --- | ---: | --- | --- | --- |
| `match_id` | str | 7284 / 31 | Pseudonymized match code; stable code from the original match ID. | identifier | Documented in provenance; observed as strings. |
| `player1` | str | 7284 / 19 | Pseudonymized code for the first-listed player slot in the match. | identifier | Observed codes; slot meaning is an unverified interpretation. |
| `player2` | str | 7284 / 22 | Pseudonymized code for the second-listed player slot in the match. | identifier | Observed codes; slot meaning is an unverified interpretation. |
| `elapsed_time` | str | 7284 / 5639 | Elapsed-time string associated with the point. | H:MM:SS format observed; exact meaning unverified | Observed format only. |
| `set_no` | int64 | 7284 / 5 | Set number within the match. | set index | Observed integer domain. |
| `game_no` | int64 | 7284 / 13 | Game number within the set. | game index | Observed integer domain. |
| `point_no` | int64 | 7284 / 337 | Point index within the match; observed as a contiguous 1..N sequence per match. | point index | Observed ordering; the within-game meaning was not assumed. |
| `p1_sets` | int64 | 7284 / 3 | Completed sets for player1 slot at the point. | count | Interpretation from column name; not independently verified. |
| `p2_sets` | int64 | 7284 / 3 | Completed sets for player2 slot at the point. | count | Interpretation from column name; not independently verified. |
| `p1_games` | int64 | 7284 / 7 | Games for player1 slot in the current set at the point. | count | Interpretation from column name; not independently verified. |
| `p2_games` | int64 | 7284 / 7 | Games for player2 slot in the current set at the point. | count | Interpretation from column name; not independently verified. |
| `p1_score` | str | 7284 / 14 | Point score for player1 slot in the current game at the point. | tennis score label or tie-break number | Observed mixed regular labels and numeric tie-break labels; interpretation unverified. |
| `p2_score` | str | 7284 / 15 | Point score for player2 slot in the current game at the point. | tennis score label or tie-break number | Observed mixed regular labels and numeric tie-break labels; interpretation unverified. |
| `server` | int64 | 7284 / 2 | Server slot code for the point. | slot code 1 or 2 | Observed domain; slot meaning follows project rule. |
| `serve_no` | int64 | 7284 / 2 | Serve number within the point. | count | Interpretation from column name; not independently verified. |
| `point_victor` | int64 | 7284 / 2 | Winner slot code for the point. | slot code 1 or 2 | Observed domain; slot meaning follows project rule. |
| `p1_points_won` | int64 | 7284 / 177 | Stored cumulative points won by player1 slot, apparently including the current point. | count | Inclusion of current point is to be verified by this audit. |
| `p2_points_won` | int64 | 7284 / 169 | Stored cumulative points won by player2 slot, apparently including the current point. | count | Inclusion of current point is to be verified by this audit. |
| `game_victor` | int64 | 7284 / 3 | Winner slot code for the game; 0 appears on non-terminal points. | slot code 0/1/2 | Observed domain; terminal coding to be verified by this audit. |
| `set_victor` | int64 | 7284 / 3 | Winner slot code for the set; 0 appears on non-terminal points. | slot code 0/1/2 | Observed domain; terminal coding checked by this audit. |
| `p1_ace` | int64 | 7284 / 2 | Aces by player1 slot associated with the point. | count/flag | Interpretation from column name; not independently verified. |
| `p2_ace` | int64 | 7284 / 2 | Aces by player2 slot associated with the point. | count/flag | Interpretation from column name; not independently verified. |
| `p1_winner` | int64 | 7284 / 2 | Winners hit by player1 slot associated with the point. | count/flag | Interpretation from column name; not independently verified. |
| `p2_winner` | int64 | 7284 / 2 | Winners hit by player2 slot associated with the point. | count/flag | Interpretation from column name; not independently verified. |
| `winner_shot_type` | str | 7284 / 3 | Categorical code describing a winner shot type. | categorical code | Code meanings not verified. |
| `p1_double_fault` | int64 | 7284 / 2 | Double faults by player1 slot associated with the point. | count/flag | Interpretation from column name; not independently verified. |
| `p2_double_fault` | int64 | 7284 / 2 | Double faults by player2 slot associated with the point. | count/flag | Interpretation from column name; not independently verified. |
| `p1_unf_err` | int64 | 7284 / 2 | Unforced errors by player1 slot associated with the point. | count/flag | Interpretation from column name; not independently verified. |
| `p2_unf_err` | int64 | 7284 / 2 | Unforced errors by player2 slot associated with the point. | count/flag | Interpretation from column name; not independently verified. |
| `p1_net_pt` | int64 | 7284 / 2 | Net points for player1 slot associated with the point. | count/flag | Interpretation from column name; not independently verified. |
| `p2_net_pt` | int64 | 7284 / 2 | Net points for player2 slot associated with the point. | count/flag | Interpretation from column name; not independently verified. |
| `p1_net_pt_won` | int64 | 7284 / 2 | Net points won by player1 slot associated with the point. | count/flag | Interpretation from column name; not independently verified. |
| `p2_net_pt_won` | int64 | 7284 / 2 | Net points won by player2 slot associated with the point. | count/flag | Interpretation from column name; not independently verified. |
| `p1_break_pt` | int64 | 7284 / 2 | Break points for player1 slot associated with the point. | count/flag | Interpretation from column name; not independently verified. |
| `p2_break_pt` | int64 | 7284 / 2 | Break points for player2 slot associated with the point. | count/flag | Interpretation from column name; not independently verified. |
| `p1_break_pt_won` | int64 | 7284 / 2 | Break points won by player1 slot associated with the point. | count/flag | Interpretation from column name; not independently verified. |
| `p2_break_pt_won` | int64 | 7284 / 2 | Break points won by player2 slot associated with the point. | count/flag | Interpretation from column name; not independently verified. |
| `p1_break_pt_missed` | int64 | 7284 / 2 | Break points missed by player1 slot associated with the point. | count/flag | Interpretation from column name; not independently verified. |
| `p2_break_pt_missed` | int64 | 7284 / 2 | Break points missed by player2 slot associated with the point. | count/flag | Interpretation from column name; not independently verified. |
| `p1_distance_run` | float64 | 7284 / 6349 | Distance run by player1 slot associated with the point. | unit not verified | Do not assume metres without external confirmation. |
| `p2_distance_run` | float64 | 7284 / 6291 | Distance run by player2 slot associated with the point. | unit not verified | Do not assume metres without external confirmation. |
| `rally_count` | int64 | 7284 / 31 | Rally length associated with the point. | count | Interpretation from column name; not independently verified. |
| `speed_mph` | float64 | 6532 / 66 | Speed value associated with the point. | miles per hour implied by column name | Unit is implied by the column name but not independently verified. |
| `serve_width` | str | 7230 / 5 | Categorical serve-width code. | categorical code | Code meanings not verified. |
| `serve_depth` | str | 7230 / 2 | Categorical serve-depth code. | categorical code | Code meanings not verified. |
| `return_depth` | str | 5975 / 2 | Categorical return-depth code. | categorical code | Code meanings not verified. |

## Outcome-code domains observed

| Column | Observed values |
| --- | --- |
| `server` | 1, 2 |
| `point_victor` | 2, 1 |
| `game_victor` | 0, 1, 2 |
| `set_victor` | 0, 1, 2 |

## Unverified interpretations

- Tournament and year are not verified by pseudonymized identifiers.
- Units for distance and the meanings of categorical shot-placement codes are not verified.
- Score-label meanings are interpreted from tennis convention and checked structurally by the audit; they are not independently documented by the manifest.
- Stored cumulative-count discrepancies are reported as source-data findings; their cause is not inferred here.

## Scope

This audit creates no modelling features, folds or models and makes no repairs to the raw data.
