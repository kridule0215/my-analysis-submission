# Recorded environment — guided execution

Recorded by the run itself, not reconstructed at assembly.

Source: `executions/guided/results/execution/guided/cv/environment.json`
(script `executions/guided/src/03_fit_models.py`).

| Item | Value |
|---|---|
| Python | 3.14.6 |
| Platform | macOS-26.6.2-arm64-arm-64bit-Mach-O |
| pandas | 3.1.1 |
| NumPy | 2.5.4 |
| SciPy | 1.18.1 |
| scikit-learn | 1.9.1 |
| Model | `sklearn.linear_model.LogisticRegression`, solver `lbfgs` |
| Penalty | default with `l1_ratio=0.0` (equivalent L2) |
| `max_iter` | 1000 |
| Scaler | `StandardScaler` fitted inside each training fold |
| Outer folds | `GroupKFold(n_splits=5, shuffle=False)` grouped by `match_id` |
| Inner folds | `GroupKFold(n_splits=3, shuffle=False)` within each outer training fold |
| C grid | 0.01, 0.1, 1.0, 10.0 |
| Tie rule | smaller C wins ties within 1e-12 |
| Randomness | none used; the recorded note states that no seed applies because folds and solver are deterministic |

The `seeds.random_seed` field is `null` by design, with the reason recorded in
the same file. It is not a missing value.
