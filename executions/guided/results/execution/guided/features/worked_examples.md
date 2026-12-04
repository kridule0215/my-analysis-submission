# Worked examples

`point_victor_context_only` and stored cumulative columns are shown for verification only; they are not predictors and are not in `model_table.csv`. Each row is a START-of-point occasion.

- **first_eligible_point** (match_01, set 1, point 6): First START-of-point row with point_no >= 6. prior_share=0.6000, roll5_share=0.6000, y_set_p1=1.
- **deuce** (match_01, set 1, point 7): Regular-game deuce state (40-40). prior_share=0.5000, roll5_share=0.6000, y_set_p1=1.
- **advantage** (match_01, set 1, point 8): Regular-game advantage state. prior_share=0.5714, roll5_share=0.6000, y_set_p1=1.
- **ordinary_tiebreak** (match_01, set 2, point 142): Tie-break in set 1-4 uses T=7. prior_share=0.5106, roll5_share=0.8000, y_set_p1=0.
- **fifth_set_tiebreak** (match_04, set 5, point 320): Fifth-set tie-break uses T=10. prior_share=0.5047, roll5_share=0.2000, y_set_p1=0.
- **set_boundary** (match_01, set 2, point 64): First eligible point after a set boundary; history remains within match. prior_share=0.5397, roll5_share=0.6000, y_set_p1=0.
- **cumulative_anomaly_block** (match_18, set 1, point 21): Stored cumulatives are anomalous; features use reconstructed prior counts only. prior_share=0.6000, roll5_share=0.8000, y_set_p1=1.
- **cumulative_anomaly_block** (match_18, set 1, point 41): Stored cumulatives are anomalous; features use reconstructed prior counts only. prior_share=0.5000, roll5_share=0.4000, y_set_p1=1.
