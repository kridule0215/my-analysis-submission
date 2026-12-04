#!/usr/bin/env python3
"""Independent computational verification of the primary Brier metrics.

Reads only saved out-of-fold predictions and saved metric tables. No model is refit.

Run: .venv/bin/python src/99_verify_brier.py --run-id fresh_session
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TOL = 1e-12


def brier(y: np.ndarray, p: np.ndarray) -> float:
    return float(np.mean((p - y) ** 2))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", default="fresh_session")
    args = ap.parse_args()
    run_id = args.run_id

    base = ROOT / "results" / "execution" / run_id
    out = ROOT / "results" / "execution" / "verification"
    out.mkdir(parents=True, exist_ok=True)

    oof = pd.read_csv(base / "predictions" / "oof_predictions.csv")
    main = pd.read_csv(base / "metrics" / "main_brier.csv")
    saved = dict(zip(main["metric"], main["value"]))

    rows = []

    def add(scope: str, key: str, metric: str, saved_value: float, recomputed: float) -> None:
        diff = abs(float(saved_value) - float(recomputed))
        rows.append(
            {
                "run_id": run_id,
                "scope": scope,
                "key": key,
                "metric": metric,
                "saved_value": float(saved_value),
                "recomputed_value": float(recomputed),
                "abs_diff": diff,
                "tolerance": TOL,
                "pass": bool(diff <= TOL),
            }
        )

    b0 = brier(oof["y"].to_numpy(), oof["p_M0"].to_numpy())
    b1 = brier(oof["y"].to_numpy(), oof["p_M1"].to_numpy())
    add("pooled", "all", "B_M0", saved["B_M0"], b0)
    add("pooled", "all", "B_M1", saved["B_M1"], b1)
    add("pooled", "all", "Delta", saved["Delta"], b1 - b0)
    add("pooled", "all", "n_points", saved["n_points"], len(oof))
    add("pooled", "all", "n_matches", saved["n_matches"], oof["match_id"].nunique())

    by_fold = pd.read_csv(base / "metrics" / "brier_by_fold.csv")
    for _, r in by_fold.iterrows():
        g = oof[oof["outer_fold"] == r["outer_fold"]]
        add("per_fold", str(int(r["outer_fold"])), "n_points", r["n_points"], len(g))
        add("per_fold", str(int(r["outer_fold"])), "B_M0", r["B_M0"], brier(g["y"].to_numpy(), g["p_M0"].to_numpy()))
        add("per_fold", str(int(r["outer_fold"])), "B_M1", r["B_M1"], brier(g["y"].to_numpy(), g["p_M1"].to_numpy()))
        add("per_fold", str(int(r["outer_fold"])), "Delta", r["Delta"], brier(g["y"].to_numpy(), g["p_M1"].to_numpy()) - brier(g["y"].to_numpy(), g["p_M0"].to_numpy()))

    by_match = pd.read_csv(base / "metrics" / "brier_by_match.csv")
    for _, r in by_match.iterrows():
        g = oof[oof["match_id"] == r["match_id"]]
        add("per_match", str(r["match_id"]), "n_points", r["n_points"], len(g))
        add("per_match", str(r["match_id"]), "B_M0", r["B_M0"], brier(g["y"].to_numpy(), g["p_M0"].to_numpy()))
        add("per_match", str(r["match_id"]), "B_M1", r["B_M1"], brier(g["y"].to_numpy(), g["p_M1"].to_numpy()))
        add("per_match", str(r["match_id"]), "Delta", r["Delta"], brier(g["y"].to_numpy(), g["p_M1"].to_numpy()) - brier(g["y"].to_numpy(), g["p_M0"].to_numpy()))

    res = pd.DataFrame(rows)
    res.to_csv(out / "brier_recheck.csv", index=False)

    print(f"recomputed B_M0={b0:.15f}")
    print(f"recomputed B_M1={b1:.15f}")
    print(f"recomputed Delta={b1-b0:.15f}")
    print(f"rows checked={len(res)}; all pass={bool(res['pass'].all())}; max abs diff={res['abs_diff'].max():.3e}")
    if not bool(res["pass"].all()):
        raise SystemExit("STOP: verification mismatch; see results/execution/verification/brier_recheck.csv")


if __name__ == "__main__":
    main()
