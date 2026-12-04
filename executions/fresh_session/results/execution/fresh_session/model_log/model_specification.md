# Statistical model specification (fresh_session)

- Model family: regularized logistic regression, L2 penalty (implemented as `l1_ratio=0` in scikit-learn 1.9.1), lbfgs solver, `max_iter=5000`, intercept fitted.
- C grid: 0.01, 0.1, 1.0, 10.0.
- Standardization: `StandardScaler` fitted on the relevant training fold only.
- Outer CV: `GroupKFold(n_splits=5)`, grouped by `match_id`, no shuffle, frozen row order.
- Inner CV: `GroupKFold(n_splits=3)` within each outer training fold, grouped by `match_id`.
- Tuning: pooled inner-validation Brier across inner folds; ties broken by the smaller C.
- M0: all features except `roll5_share`.
- M1: M0 plus `roll5_share`.
- Target: `y_set_p1`, the eventual winner of the set containing the point, from the player1 slot perspective.
- No randomness in fitting. The only random component is the paired match bootstrap (seed 20261206).
