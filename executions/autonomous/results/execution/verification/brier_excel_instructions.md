# Excel recomputation instructions (student-performed)

This workbook is **not** created by the autonomous run. The run only
prepared `brier_excel_input.csv`.

Input: `results/execution/verification/brier_excel_input.csv`
(7129 rows, one per eligible out-of-fold point).

Suggested steps:

1. Open the CSV in Excel.
2. In column I, compute `=(G2-F2)^2` (squared error for M0).
3. In column J, compute `=(H2-F2)^2` (squared error for M1).
4. Fill both formulas down to the last row.
5. Compute the pooled Brier scores with `=AVERAGE(I2:I7130)`
   and `=AVERAGE(J2:J7130)`.
6. Compute `Delta = Brier(M1) - Brier(M0)` in a separate cell.
7. Record the formulas and save the workbook as
   `results/execution/verification/brier_excel.xlsx`.

For comparison only, the autonomous run reported:

- `B_M0` = 0.216792887303
- `B_M1` = 0.216686262207
- `Delta` = -0.000106625096

Status: **PENDING STUDENT VERIFICATION**.
