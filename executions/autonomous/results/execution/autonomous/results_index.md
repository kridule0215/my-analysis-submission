# Results index - run `autonomous`

Every number in the write-up should cite one of these files and the
script that produced it.

| Quantity | Value | File | Script |
|---|---|---|---|
| Raw rows | 7,284 | `results/execution/autonomous/audit/audit_summary.csv` | `src/01_audit_data.py` |
| Matches | 31 | `results/execution/autonomous/audit/audit_summary.csv` | `src/01_audit_data.py` |
| Sets | 117 | `results/execution/autonomous/audit/audit_summary.csv` | `src/01_audit_data.py` |
| Cumulative mismatch rows | 21 (all `match_18`) | `results/execution/autonomous/audit/cumulative_count_check.csv` | `src/01_audit_data.py` |
| Tie-break sets | 31 | `results/execution/autonomous/audit/tiebreak_inventory.csv` | `src/01_audit_data.py` |
| Eligible model rows | 7,129 | `results/execution/autonomous/audit/row_counts.csv` | `src/02_build_model_table.py` |
| Features (M0 / M1) | 57 / 58 | `results/execution/autonomous/metrics/model_spec.json` | `src/03_fit_models.py` |
| `B_M0` | 0.216792887303 | `results/execution/autonomous/metrics/main_brier.csv` | `src/03_fit_models.py` |
| `B_M1` | 0.216686262207 | `results/execution/autonomous/metrics/main_brier.csv` | `src/03_fit_models.py` |
| `Delta` | -0.000106625096 | `results/execution/autonomous/metrics/main_brier.csv` | `src/03_fit_models.py` |
| Per-fold Brier | see file | `results/execution/autonomous/metrics/brier_by_fold.csv` | `src/03_fit_models.py` |
| Per-match Brier | see file | `results/execution/autonomous/metrics/brier_by_match.csv` | `src/03_fit_models.py` |
| Bootstrap 95% interval | [-0.000720135, 0.000516095] | `results/execution/autonomous/uncertainty/bootstrap_summary.csv` | `src/04_bootstrap_uncertainty.py` |
| Sensitivity `Delta` | -0.000134084381 | `results/execution/autonomous/sensitivity/brier_excluding_anomaly.csv` | `src/05_sensitivity.py` |
| Computational recheck | all pass: True | `results/execution/verification/brier_recheck.csv` | `src/99_verify_brier.py` |
| Excel check | PENDING STUDENT | `results/execution/verification/brier_excel_instructions.md` | `src/98_prepare_student_checks.py` |
| Manual checks | PENDING STUDENT | `results/execution/verification/manual_checks.md` | `src/98_prepare_student_checks.py` |

## Primary interpretation

`Delta = B_M1 - B_M0 = -0.000106625096`. The bootstrap interval
`[-0.000720135, 0.000516095]` spans zero, so the
comparison is inconclusive under the approved interpretation rules. The
point estimate is slightly negative (M1 marginally lower Brier), but the
interval does not exclude no difference. This is a predictive result
only; no causal claim is made.
