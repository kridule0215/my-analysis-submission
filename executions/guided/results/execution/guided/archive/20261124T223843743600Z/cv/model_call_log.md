# Model-call log — guided fitting stage

- Model: `sklearn.linear_model.LogisticRegression` version `1.9.1` (scikit-learn), default penalty with `l1_ratio=0.0` (equivalent L2), lbfgs solver, `max_iter=1000`, with `StandardScaler` fitted on each training fold only.
- Prompts: the user instructed implementation of the approved plan section 6: L2 logistic regression, deterministic 5 outer / 3 inner grouped folds by `match_id`, C grid {0.01, 0.1, 1.0, 10.0}, inner grouped Brier tuning with smaller-C tie-break, training-fold-only standardization, saved folds/probabilities/metrics, and specified checks.
- Seeds: none used; no randomness in folds or solver.
- Outputs: 130 pipeline fits logged in `cv/model_calls.csv`; 0 convergence warnings in `cv/convergence_warnings.csv`.
- Results: `results/execution/guided/predictions/oof_predictions.csv` and `results/execution/guided/metrics/main_brier.csv`.
