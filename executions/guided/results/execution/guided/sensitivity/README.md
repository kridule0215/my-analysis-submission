# Guided sensitivity analysis — exclude match_18

Script: `src/05_sensitivity.py --run-id guided`. Rows before exclusion: 7129; after: 6860; excluded: 269 eligible rows of the whole `match_18` match. Fold assignments were read from the saved guided `cv/` files and preserved; no folds were regenerated.

Brier(M0) = 0.2122423401999971; Brier(M1) = 0.21225784372588336; Delta = 1.5503525886251257e-05. See `comparison_with_main.csv` for differences from the corrected main analysis.

This is a check of dependence on the inclusion of `match_18`. It does not establish that the stored-count anomaly caused any change in predictive performance. No causal claim is made; where uncertainty remains, I am not sure.

Independent arithmetic recomputation from the saved predictions is in `independent_brier.csv` and `independent_brier_summary.json`. Integrity checks are in `sensitivity_checks.csv`; selected C values are in `selected_C.csv`. No bootstrap, autonomous or fresh-session analysis was run.
