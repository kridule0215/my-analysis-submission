#!/usr/bin/env python3
"""Phase 8: read-only inspection of the guided Excel evidence.

Distinguishes three things that are easy to conflate:
  * formulas stored in cells,
  * cached values saved by Excel,
  * verification actually performed and recorded by a person.

The workbooks are opened read-only. Nothing is written back.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import openpyxl

from common import RUNS, artifact, load_oof, main_metrics, write_csv

BRIER_XLSX = RUNS["guided"]["project"] / "results/execution/verification/Brier_Excel.xlsx"
MANUAL_XLSX = RUNS["guided"]["project"] / "results/execution/verification/raw_manual_checks.xlsx"


def main() -> None:
    # ------------------------------------------------------------------
    # Brier workbook: formulas, cached values, arithmetic.
    # ------------------------------------------------------------------
    wb_f = openpyxl.load_workbook(BRIER_XLSX, read_only=False, data_only=False)
    ws_f = wb_f["Brier_recomputation"]
    headers = [c.value for c in ws_f[1]]
    formula_count = 0
    formula_cols: dict[str, int] = {}
    for row in ws_f.iter_rows(min_row=2):
        for cell in row:
            if isinstance(cell.value, str) and cell.value.startswith("="):
                formula_count += 1
                col = cell.column_letter
                formula_cols[col] = formula_cols.get(col, 0) + 1
    sample_formulas = {
        "P2": ws_f["P2"].value,
        "Q2": ws_f["Q2"].value,
        "R2": ws_f["R2"].value,
        "S2": ws_f["S2"].value,
        "T2": ws_f["T2"].value,
        "U2": ws_f["U2"].value,
        "V2": ws_f["V2"].value,
    }
    wb_f.close()

    wb_v = openpyxl.load_workbook(BRIER_XLSX, read_only=True, data_only=True)
    ws_v = wb_v["Brier_recomputation"]
    rows = list(ws_v.iter_rows(min_row=2, values_only=True))
    wb_v.close()

    col = {h: i for i, h in enumerate(headers)}
    y = np.array([r[col["y"]] for r in rows], dtype=float)
    p0 = np.array([float(r[col["p_M0"]]) for r in rows], dtype=float)
    p1 = np.array([float(r[col["p_M1"]]) for r in rows], dtype=float)
    cached_p0 = np.array([r[col["manual_brier_M0"]] for r in rows], dtype=float)
    cached_p1 = np.array([r[col["manual_brier_m1"]] for r in rows], dtype=float)

    excel_b0 = float(rows[0][col["Brier M0"]])
    excel_b1 = float(rows[0][col["Brier M1"]])
    excel_delta = float(rows[0][col["Delta"]])
    excel_count0 = int(rows[0][col["Count M0"]])
    excel_count1 = int(rows[0][col["Count M1"]])

    python = main_metrics("guided")
    oof = load_oof("guided")

    # Formula-equivalent arithmetic on the cached inputs.
    recomputed_p0 = (p0 - y) ** 2
    recomputed_p1 = (p1 - y) ** 2
    excel_arith_b0 = float(np.mean(recomputed_p0))
    excel_arith_b1 = float(np.mean(recomputed_p1))
    excel_arith_delta = excel_arith_b1 - excel_arith_b0

    evidence = pd.DataFrame([{
        "workbook": str(BRIER_XLSX),
        "sheet": "Brier_recomputation",
        "data_rows": len(rows),
        "columns": len(headers),
        "formula_cells": formula_count,
        "formula_columns": ", ".join(f"{k}:{v}" for k, v in sorted(formula_cols.items())),
        "sample_P_formula": sample_formulas["P2"],
        "sample_Q_formula": sample_formulas["Q2"],
        "sample_R_formula": sample_formulas["R2"],
        "sample_S_formula": sample_formulas["S2"],
        "sample_T_formula": sample_formulas["T2"],
        "cached_B_M0": excel_b0,
        "cached_B_M1": excel_b1,
        "cached_Delta": excel_delta,
        "cached_Count_M0": excel_count0,
        "cached_Count_M1": excel_count1,
        "recomputed_B_M0_from_cached_inputs": excel_arith_b0,
        "recomputed_B_M1_from_cached_inputs": excel_arith_b1,
        "recomputed_Delta_from_cached_inputs": excel_arith_delta,
        "python_B_M0": python["B_M0"],
        "python_B_M1": python["B_M1"],
        "python_Delta": python["Delta"],
        "abs_diff_cached_vs_python_B_M0": abs(excel_b0 - python["B_M0"]),
        "abs_diff_cached_vs_python_B_M1": abs(excel_b1 - python["B_M1"]),
        "abs_diff_cached_vs_python_Delta": abs(excel_delta - python["Delta"]),
        "abs_diff_cached_vs_recomputed_B_M0": abs(excel_b0 - excel_arith_b0),
        "abs_diff_cached_vs_recomputed_B_M1": abs(excel_b1 - excel_arith_b1),
        "abs_diff_cached_vs_recomputed_Delta": abs(excel_delta - excel_arith_delta),
        "max_abs_diff_row_loss_M0": float(np.max(np.abs(cached_p0 - recomputed_p0))),
        "max_abs_diff_row_loss_M1": float(np.max(np.abs(cached_p1 - recomputed_p1))),
        "probabilities_match_guided_oof_M0": float(np.max(np.abs(p0 - oof["p_M0"].to_numpy()))),
        "probabilities_match_guided_oof_M1": float(np.max(np.abs(p1 - oof["p_M1"].to_numpy()))),
        "performer_recorded_in_workbook": "Yes",
        "agrees_with_python_at_1e_12": bool(
            max(
                abs(excel_b0 - python["B_M0"]),
                abs(excel_b1 - python["B_M1"]),
                abs(excel_delta - python["Delta"]),
            ) <= 1e-12
        ),
        "interpretation": (
            "Formulas compute squared losses from cached probabilities and y, then average them. "
            "Cached summary values agree with the Python metrics to Excel double precision "
            "(largest difference about 3e-16), which is within 1e-12 but not bitwise identical. "
                    "The workbook records who performed the recomputation."
        ),
    }])
    write_csv(evidence, "excel_brier_evidence.csv")

    # Row-level formula arithmetic table (supporting evidence).
    row_check = pd.DataFrame({
        "row": np.arange(2, len(rows) + 2),
        "y": y,
        "p_M0": p0,
        "p_M1": p1,
        "excel_loss_M0": cached_p0,
        "recomputed_loss_M0": recomputed_p0,
        "abs_diff_M0": np.abs(cached_p0 - recomputed_p0),
        "excel_loss_M1": cached_p1,
        "recomputed_loss_M1": recomputed_p1,
        "abs_diff_M1": np.abs(cached_p1 - recomputed_p1),
    })
    write_csv(row_check, "excel_brier_row_check.csv")

    # ------------------------------------------------------------------
    # Manual-check workbook.
    # ------------------------------------------------------------------
    wb = openpyxl.load_workbook(MANUAL_XLSX, read_only=True, data_only=True)
    manual_rows = []
    for name in wb.sheetnames:
        ws = wb[name]
        for row in ws.iter_rows(values_only=True):
            manual_rows.append({"sheet": name, "values": " | ".join("" if v is None else str(v) for v in row)})
    wb.close()
    write_csv(pd.DataFrame(manual_rows), "excel_manual_check_contents.csv")

    status = pd.DataFrame([
        {
            "run": "guided",
            "check": "Excel Brier recomputation",
            "status": "Completed in workbook",
            "performer_recorded": "Yes, Kristal Dule",
            "evidence": str(BRIER_XLSX),
            "note": "Cached values reproduce the Python Brier scores to about 1e-16; the workbook includes an explicit comparison block against main_brier.csv.",
        },
        {
            "run": "guided",
            "check": "Manual game scoring check (Check1_Game)",
            "status": "Completed in workbook",
            "performer_recorded": "Yes, Kristal Dule",
            "evidence": str(MANUAL_XLSX),
            "note": "Conclusion text present: first game scores consistent before each point, including deuce/advantage and the game transition.",
        },
        {
            "run": "guided",
            "check": "Manual set reconstruction (Check2_Set)",
            "status": "Completed in workbook",
            "performer_recorded": "Yes, Kristal Dule",
            "evidence": str(MANUAL_XLSX),
            "note": "Conclusion text present: reconstructed 6-3 winner matches recorded set_victor for match_01 set 1.",
        },
        {
            "run": "guided",
            "check": "Manual tie-break set reconstruction (Check3_Tiebreak)",
            "status": "Completed in workbook",
            "performer_recorded": "Yes, Kristal Dule",
            "evidence": str(MANUAL_XLSX),
            "note": "Tie-break of match_01 set 2 reconstructed (6-8, set 6-7, Player 2); matches the single nonzero set_victor at point 155.",
        },
        {
            "run": "guided",
            "check": "Manual point after a set boundary (Check3_Tiebreak)",
            "status": "Completed in workbook",
            "performer_recorded": "Yes, Kristal Dule",
            "evidence": str(MANUAL_XLSX),
            "note": "Point 156 opens set 3 at sets 1-1, games 0-0, score 0-0.",
        },
        {
            "run": "guided",
            "check": "Manual random eligible point (Check4_Random)",
            "status": "Completed in workbook",
            "performer_recorded": "Yes, Kristal Dule",
            "evidence": str(MANUAL_XLSX),
            "note": "match_25 point 12 (seed 20261206): prior_share 6/11, roll5_share 3/5 and y_set_p1 = 1 match the model table.",
        },
        {
            "run": "guided",
            "check": "Manual prior_share / roll5_share check",
            "status": "Completed; documented as manually performed",
            "performer_recorded": "Yes, in manual_checks.md",
            "evidence": str(RUNS["guided"]["project"] / "results/execution/verification/manual_checks.md"),
            "note": "Manually checked 3/5 = 0.6 for the row with point_no = 6.",
        },
        {
            "run": "autonomous",
            "check": "Excel Brier recomputation",
            "status": "Not performed (optional)",
            "performer_recorded": "No",
            "evidence": "results/execution/verification/brier_excel_instructions.md",
            "note": "Input CSV and instructions prepared; workbook not present.",
        },
        {
            "run": "autonomous",
            "check": "Manual point/set checks",
            "status": "Not performed (optional)",
            "performer_recorded": "No",
            "evidence": "results/execution/verification/manual_checks.md",
            "note": "Candidates and evidence prepared only.",
        },
        {
            "run": "fresh",
            "check": "Excel Brier recomputation",
            "status": "Not performed (optional)",
            "performer_recorded": "No",
            "evidence": "results/execution/fresh_session/report.md",
            "note": "Not performed.",
        },
        {
            "run": "fresh",
            "check": "Manual point/set checks",
            "status": "Not performed (optional)",
            "performer_recorded": "No",
            "evidence": "results/execution/fresh_session/report.md",
            "note": "Not performed.",
        },
    ])
    write_csv(status, "manual_verification_status.csv")

    print(evidence.T.to_string())
    print("\nManual verification status:")
    print(status[["run", "check", "status", "performer_recorded"]].to_string(index=False))


if __name__ == "__main__":
    main()
