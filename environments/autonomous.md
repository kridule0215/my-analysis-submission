# Recorded environment — autonomous execution

Recorded by the run itself, not reconstructed at assembly.

Source: `executions/autonomous/results/execution/autonomous/audit/environment.csv`
(written by `executions/autonomous/src/01_audit_data.py`).

| Item | Value |
|---|---|
| Python | 3.14.6 (main, Jun 10 2026, 10:03:53) [Clang 21.0.0 (clang-2100.0.123.102)] |
| Platform | macOS-26.6.2-arm64-arm-64bit-Mach-O |
| pandas | 3.1.1 |
| NumPy | 2.5.5 |
| SciPy | 1.18.1 |
| scikit-learn | 1.9.1 |

Differences from the guided execution, as recorded rather than inferred:

- NumPy 2.5.5 instead of 2.5.4.
- The solver was configured with `tol=1e-8` and `max_iter=20000`.
- Only the 11 continuous columns were standardised; dummy columns were left unscaled.
- `C=10.0` was selected in outer fold 1.

The first environment record written by this run was incorrect: it filled the
model library version from the pandas row. That error is entry A7 in
`executions/autonomous/mistakes.md`. The file above is the corrected record.
