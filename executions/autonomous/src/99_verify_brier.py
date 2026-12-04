#!/usr/bin/env python3
"""99_verify_brier.py - independent recomputation of saved Brier metrics.

Reads only saved out-of-fold predictions. Does not refit any model.

Run:
    .venv/bin/python src/99_verify_brier.py --run-id autonomous
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TOL = 1e-12


def write_csv(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)


def brier(y, p):
    return float(np.mean((p - y) ** 2))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", default="autonomous")
    args = ap.parse_args()

    run = args.run_id
    run_dir = ROOT / "results" / "execution" / run
    pred = pd.read_csv(run_dir / "predictions" / "oof_predictions.csv")
    main = pd.read_csv(run_dir / "metrics" / "main_brier.csv")
    folds = pd.read_csv(run_dir / "metrics" / "brier_by_fold.csv")

    y = pred["y"].to_numpy(dtype=float)
    b0 = brier(y, pred["p_M0"].to_numpy(dtype=float))
    b1 = brier(y, pred["p_M1"].to_numpy(dtype=float))
    delta = b1 - b0

    reported = dict(zip(main["metric"], main["value"]))
    rows = []
    for metric, rec in [("B_M0", b0), ("B_M1", b1), ("Delta", delta)]:
        rep = float(reported[metric])
        rows.append({
            "run_id": run, "metric": metric, "reported": rep,
            "recomputed": rec, "abs_diff": abs(rep - rec),
            "tolerance": TOL, "pass": bool(abs(rep - rec) <= TOL),
        })

    for _, row in folds.iterrows():
        k = int(row["outer_fold"])
        g = pred[pred["outer_fold"] == k]
        yy = g["y"].to_numpy(dtype=float)
        for metric, col in [("B_M0", "B_M0"), ("B_M1", "B_M1"), ("Delta", "Delta")]:
            if metric == "Delta":
                rec = brier(yy, g["p_M1"].to_numpy(dtype=float)) - brier(
                    yy, g["p_M0"].to_numpy(dtype=float)
                )
            else:
                rec = brier(yy, g["p_" + metric.replace("B_", "")].to_numpy(dtype=float))
            rep = float(row[col])
            rows.append({
                "run_id": run, "metric": f"{metric}_fold{k}", "reported": rep,
                "recomputed": rec, "abs_diff": abs(rep - rec),
                "tolerance": TOL, "pass": bool(abs(rep - rec) <= TOL),
            })

    # structural checks
    n_points = int(main.loc[main["metric"] == "B_M0", "n_points"].iloc[0])
    n_matches = int(main.loc[main["metric"] == "B_M0", "n_matches"].iloc[0])
    rows.append({
        "run_id": run, "metric": "n_points", "reported": n_points,
        "recomputed": len(pred), "abs_diff": abs(n_points - len(pred)),
        "tolerance": 0, "pass": len(pred) == n_points,
    })
    rows.append({
        "run_id": run, "metric": "n_matches", "reported": n_matches,
        "recomputed": int(pred["match_id"].nunique()),
        "abs_diff": abs(n_matches - pred["match_id"].nunique()),
        "tolerance": 0, "pass": pred["match_id"].nunique() == n_matches,
    })

    out = pd.DataFrame(rows)
    shared = ROOT / "results" / "execution" / "verification" / "brier_recheck.csv"
    if shared.exists():
        old = pd.read_csv(shared)
        old = old[old["run_id"] != run] if "run_id" in old.columns else old.iloc[0:0]
        out = pd.concat([old, out], ignore_index=True)
    write_csv(out, shared)
    write_csv(out[out["run_id"] == run], run_dir / "verification" / "brier_recheck.csv")

    print(out[out["run_id"] == run].to_string(index=False))
    print(f"\nsaved: {shared}")
    if not out.loc[out["run_id"] == run, "pass"].all():
        print("\nSTOP: verification failure.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
