# Analysis choices — data audit

- Read only the raw CSV and the provenance manifest.
- No filters, merges, drops, repairs or feature creation were applied.
- Point order was checked as contiguous point_no within each match plus nondecreasing set_no/game_no; point_no is not assumed to reset within games.
- Cumulative audit reconstruction includes the current point and compares both player slots with stored cumulative columns.
- Set_victor=0 is treated as a non-terminal placeholder; set winners are derived only for audit reporting, not saved as modelling features.
- Tie-break rows are identified by game_no=13 with p1_games=p2_games=6; T=7 for sets 1-4 and T=10 for set 5.
- The deciding set is set_no=5 and is never inferred from the last observed set of a match.
- No statistical model or random number generator is used in this audit stage; no seed is required.
- No analytical model API call is made by this script; agent-level prompt/output logging is handled outside the script.
