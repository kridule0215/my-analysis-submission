# Recorded environment — fresh session execution

Recorded by the run itself, not reconstructed at assembly.

Source: `executions/fresh_session/results/execution/fresh_session/model_log/environment.txt`
(written during the fresh session, alongside `agent_calls.jsonl` and `seeds.csv`).

| Item | Value |
|---|---|
| Python | 3.14.6 (main, Jun 10 2026, 10:03:53) [Clang 21.0.0 (clang-2100.0.123.102)] |
| Platform | macOS-26.6.2-arm64-arm-64bit-Mach-O |
| Machine | arm64 |
| pandas | 3.1.2 |
| NumPy | 2.5.5 |
| SciPy | 1.18.1 |
| scikit-learn | 1.9.1 |

Differences from the guided execution, as recorded rather than inferred:

- pandas 3.1.2 instead of 3.1.1.
- `max_iter=5000` instead of 1000.
- `penalty="l2"` was replaced with `l1_ratio=0` to avoid 130 deprecation
  warnings; the run records that the resulting metrics were bit-identical.

Seeds for the fresh session are recorded in
`executions/fresh_session/results/execution/fresh_session/model_log/seeds.csv`.
