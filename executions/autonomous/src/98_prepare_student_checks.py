#!/usr/bin/env python3
"""98_prepare_student_checks.py - inputs for the two student-performed checks.

This script does NOT perform the Excel recomputation or the manual
inspection. It only prepares the inputs and an evidence sheet. The
conclusions in manual_checks.md remain pending student verification.

Run:
    .venv/bin/python src/98_prepare_student_checks.py --run-id autonomous
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "tennis_points_pseudonymized.csv"


def write_csv(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", default="autonomous")
    args = ap.parse_args()

    run = args.run_id
    run_dir = ROOT / "results" / "execution" / run
    ver = ROOT / "results" / "execution" / "verification"
    ver.mkdir(parents=True, exist_ok=True)

    pred = pd.read_csv(run_dir / "predictions" / "oof_predictions.csv")
    model = pd.read_csv(ROOT / "data" / "derived" / run / "model_table.csv")
    raw = pd.read_csv(RAW, dtype=str, keep_default_na=False)
    raw["source_row"] = np.arange(len(raw), dtype=int)

    # ---- Excel input -----------------------------------------------------
    excel = pred[["source_row", "match_id", "set_no", "game_no", "point_no",
                  "y", "p_M0", "p_M1"]].copy()
    write_csv(excel, ver / "brier_excel_input.csv")

    main = pd.read_csv(run_dir / "metrics" / "main_brier.csv")
    mv = dict(zip(main["metric"], main["value"]))
    (ver / "brier_excel_instructions.md").write_text(
        f"""# Excel recomputation instructions (student-performed)

This workbook is **not** created by the autonomous run. The run only
prepared `brier_excel_input.csv`.

Input: `results/execution/verification/brier_excel_input.csv`
({len(excel)} rows, one per eligible out-of-fold point).

Suggested steps:

1. Open the CSV in Excel.
2. In column I, compute `=(G2-F2)^2` (squared error for M0).
3. In column J, compute `=(H2-F2)^2` (squared error for M1).
4. Fill both formulas down to the last row.
5. Compute the pooled Brier scores with `=AVERAGE(I2:I{len(excel)+1})`
   and `=AVERAGE(J2:J{len(excel)+1})`.
6. Compute `Delta = Brier(M1) - Brier(M0)` in a separate cell.
7. Record the formulas and save the workbook as
   `results/execution/verification/brier_excel.xlsx`.

For comparison only, the autonomous run reported:

- `B_M0` = {mv['B_M0']:.12f}
- `B_M1` = {mv['B_M1']:.12f}
- `Delta` = {mv['Delta']:.12f}

Status: **PENDING STUDENT VERIFICATION**.
""",
        encoding="utf-8",
    )

    # ---- manual check candidates ----------------------------------------
    selected = []
    used = set()

    def add(kind, row):
        if int(row["source_row"]) in used:
            return False
        used.add(int(row["source_row"]))
        selected.append({"candidate_type": kind, "source_row": int(row["source_row"])})
        return True

    # 1. first eligible start-of-point row
    add("first_eligible_start_of_point", model.iloc[0])

    # 2. deuce/advantage point
    deuce_cols = [c for c in ["psr_40_40", "psr_AD_40", "psr_40_AD"] if c in model.columns]
    deuce = model[model[deuce_cols].sum(axis=1) > 0]
    for _, row in deuce.iterrows():
        if add("deuce_or_advantage", row):
            break

    # 3. tie-break point
    tb = model[model["is_tiebreak"] == 1]
    for _, row in tb.iterrows():
        if add("tiebreak_point", row):
            break

    # 4. first point after a set boundary
    boundary = model[model["set_no"] > 1].groupby(
        ["match_id", "set_no"], sort=True
    ).head(1)
    if boundary.empty:
        for s in sorted(model.loc[model["set_no"] > 1, "set_no"].unique()):
            cand = model[model["set_no"] == s].iloc[0]
            if add("after_set_boundary", cand):
                break
    else:
        add("after_set_boundary", boundary.iloc[0])

    # 5. one additional random eligible point
    rng = np.random.default_rng(20261206)
    remaining = model[~model["source_row"].isin(used)]
    if len(remaining):
        idx = rng.choice(remaining.index.to_numpy(), size=1, replace=False)[0]
        add("random_eligible_point", model.loc[idx])

    cand = pd.DataFrame(selected)
    cand = cand.merge(
        model[["source_row", "match_id", "set_no", "game_no", "point_no",
               "y_set_p1", "set_winner", "p1_games", "p2_games", "p1_sets",
               "p2_sets", "is_tiebreak", "is_deciding_set", "tb_target_T",
               "tb_p1_points", "tb_p2_points", "prior_share", "roll5_share"]],
        on="source_row", how="left",
    )
    cand = cand.merge(
        pred[["source_row", "p_M0", "p_M1"]], on="source_row", how="left"
    )
    write_csv(cand, ver / "manual_check_candidates.csv")

    # ---- evidence for each candidate's set ------------------------------
    evidence = []
    for _, c in cand.iterrows():
        m, s = c["match_id"], int(c["set_no"])
        set_raw = raw[(raw["match_id"] == m) & (raw["set_no"].astype(int) == s)].copy()
        set_raw["set_no"] = set_raw["set_no"].astype(int)
        set_raw = set_raw.sort_values(["game_no", "point_no"], key=lambda x: x.astype(int))
        last = set_raw.iloc[-1]
        pv = int(last["point_victor"])
        g1, g2 = int(last["p1_games"]), int(last["p2_games"])
        tb = g1 == 6 and g2 == 6
        if tb:
            final_g1, final_g2 = (7, 6) if pv == 1 else (6, 7)
            final_tb1 = int(last["p1_score"]) + (1 if pv == 1 else 0)
            final_tb2 = int(last["p2_score"]) + (1 if pv == 2 else 0)
        else:
            final_g1 = g1 + (1 if pv == 1 else 0)
            final_g2 = g2 + (1 if pv == 2 else 0)
            final_tb1 = final_tb2 = ""
        nz = set_raw[set_raw["set_victor"] != "0"]
        evidence.append({
            "candidate_type": c["candidate_type"],
            "candidate_source_row": int(c["source_row"]),
            "match_id": m,
            "set_no": s,
            "n_nonzero_set_victor": len(nz),
            "terminal_source_row": int(last["source_row"]),
            "terminal_point_no": int(last["point_no"]),
            "terminal_set_victor": int(last["set_victor"]),
            "terminal_point_victor": pv,
            "terminal_p1_games": g1,
            "terminal_p2_games": g2,
            "terminal_p1_score": last["p1_score"],
            "terminal_p2_score": last["p2_score"],
            "is_tiebreak_set": bool(tb),
            "final_set_games_p1": final_g1,
            "final_set_games_p2": final_g2,
            "final_tb_p1": final_tb1,
            "final_tb_p2": final_tb2,
            "derived_set_winner": int(c["set_winner"]),
            "derived_y_set_p1": int(c["y_set_p1"]),
        })
    ev = pd.DataFrame(evidence)
    write_csv(ev, ver / "manual_check_evidence.csv")

    # ---- manual checks template -----------------------------------------
    lines = [
        "# Manual point and set checks (student-performed)",
        "",
        "Status: **PENDING STUDENT VERIFICATION**.",
        "",
        "The autonomous run prepared the candidates and the raw evidence only.",
        "It did not perform or certify the manual inspection. The conclusions",
        "below must be filled in and signed off by the student.",
        "",
        "Candidate file: `manual_check_candidates.csv`",
        "Evidence file: `manual_check_evidence.csv`",
        "Seed for the additional random point: 20261206.",
        "",
        "For each candidate, check the derived set target against the single",
        "nonzero `set_victor` row and the reconstructed final set score.",
        "",
        "| Candidate | Match | Set | Row | Derived winner | y | Final set score | TB set | Student conclusion |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for _, e in ev.iterrows():
        score = f"{e['final_set_games_p1']}-{e['final_set_games_p2']}"
        if e["is_tiebreak_set"]:
            score += f" (TB {e['final_tb_p1']}-{e['final_tb_p2']})"
        lines.append(
            f"| {e['candidate_type']} | {e['match_id']} | {e['set_no']} | "
            f"{e['candidate_source_row']} | {e['derived_set_winner']} | "
            f"{e['derived_y_set_p1']} | {score} | {e['is_tiebreak_set']} | PENDING |"
        )
    lines += [
        "",
        "## Student checklist",
        "",
        "- [ ] Confirm each set has exactly one nonzero `set_victor` row.",
        "- [ ] Confirm the derived set winner matches that row.",
        "- [ ] Confirm the reconstructed final set score is consistent.",
        "- [ ] Confirm at least one candidate is in a tie-break set.",
        "- [ ] Record the date, initials and any discrepancies.",
        "",
        "## Recorded conclusions",
        "",
        "PENDING STUDENT VERIFICATION.",
        "",
    ]
    (ver / "manual_checks.md").write_text("\n".join(lines), encoding="utf-8")

    print(f"Excel input rows: {len(excel)}")
    print(f"Manual candidates: {len(cand)}")
    print(cand[["candidate_type", "source_row", "match_id", "set_no", "game_no",
                "point_no", "is_tiebreak", "y_set_p1"]].to_string(index=False))
    print(f"\nsaved to {ver}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
