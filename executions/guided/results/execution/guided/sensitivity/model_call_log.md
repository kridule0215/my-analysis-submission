# Model-call log — guided sensitivity stage

- Statistical estimator: `sklearn.linear_model.LogisticRegression` version `1.9.1` (scikit-learn), default penalty with `l1_ratio=0.0` (equivalent L2), lbfgs solver, `max_iter=1000`, `StandardScaler` fitted inside each training fold.
- Relevant prompt: implement the approved guided sensitivity analysis: exclude the whole verified anomaly match `match_18`, preserve saved outer and inner fold assignments, validate per-outer-fold inner joins and both target classes in every training set, refit and retune M0/M1 with the corrected inner-CV logic, save predictions/C/checks/warnings separately, recompute Brier independently and compare with the corrected main results.
- AI assistant metadata: Big Pickle (provider `opencode`, model `big-pickle`, version not available in this session). No statistical model is supplied by this assistant.
- Seeds: No randomness used; saved folds and lbfgs solver are deterministic.
- Outputs: 130 estimator fits logged in `model_calls.csv`; 0 convergence warnings in `convergence_warnings.csv`.
