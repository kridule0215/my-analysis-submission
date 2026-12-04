# Pending student-performed checks (`fresh_session`)

These checks are required by `plan.md` under "Independent verification" but were **not** performed
by the agent. They remain pending and must be completed by the student. No results are recorded here.

## 1. Excel recomputation

- Input: `results/execution/fresh_session/predictions/oof_predictions.csv`.
- Task: compute `(p_M0 - y)^2` and `(p_M1 - y)^2` row by row, average each column, and compute
  `Delta = Brier(M1) - Brier(M0)`.
- Expected comparison values (from `results/execution/fresh_session/metrics/main_brier.csv`,
  produced by `src/03_fit_models.py`):
  - `B_M0 = 0.21435994713641032`
  - `B_M1 = 0.21438970588173575`
  - `Delta = 2.9758745325431102e-05`
- Planned evidence file: `results/execution/verification/brier_excel.xlsx`.
- Status: **pending**.

## 2. Manual point and set checks

- Task: inspect a small, seed-selected set of prediction occasions: the first eligible
  start-of-point row, a deuce/advantage point, a tie-break point, a point after a set boundary and
  one additional random eligible point.
- Task: verify the derived set target, including one tie-break set, against the single nonzero
  `set_victor` row and the final set score where available.
- Planned evidence file: `results/execution/verification/manual_checks.md`.
- Status: **pending**.

The computational verification (`src/99_verify_brier.py`,
`results/execution/verification/brier_recheck.csv`) and the reproducibility checks
(`src/98_reproducibility_checks.py`) are complete and do not replace these two student checks.
