#!/usr/bin/env python3
"""04_bootstrap_uncertainty.py - paired match bootstrap of saved OOF losses.

Run:
    .venv/bin/python src/04_bootstrap_uncertainty.py --run-id autonomous
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SEED = 20261206
REPLICATES = 5000


def write_csv(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)


def brier(y: np.ndarray, p: np.ndarray) -> float:
    return float(np.mean((p - y) ** 2))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", default="autonomous")
    args = ap.parse_args()

    run = args.run_id
    run_dir = ROOT / "results" / "execution" / run
    pred = pd.read_csv(run_dir / "predictions" / "oof_predictions.csv")
    main = pd.read_csv(run_dir / "metrics" / "main_brier.csv")
    reported = dict(zip(main["metric"], main["value"]))

    y = pred["y"].to_numpy(dtype=float)
    p0 = pred["p_M0"].to_numpy(dtype=float)
    p1 = pred["p_M1"].to_numpy(dtype=float)

    b0 = brier(y, p0)
    b1 = brier(y, p1)
    delta = b1 - b0
    if not np.isclose(b0, reported["B_M0"], atol=1e-12) or not np.isclose(b1, reported["B_M1"], atol=1e-12):
        raise SystemExit("STOP: point estimates do not match saved main_brier.csv")
    if not np.isclose(delta, reported["Delta"], atol=1e-12):
        raise SystemExit("STOP: Delta does not match saved main_brier.csv")

    match_ids = sorted(pred["match_id"].unique().tolist())
    n_matches = len(match_ids)
    idx_by_match = {
        m: pred.index[pred["match_id"] == m].to_numpy() for m in match_ids
    }

    rng = np.random.default_rng(SEED)
    rows = []
    for b in range(1, REPLICATES + 1):
        drawn = rng.choice(match_ids, size=n_matches, replace=True)
        idx = np.concatenate([idx_by_match[m] for m in drawn])
        yy = y[idx]
        bb0 = brier(yy, p0[idx])
        bb1 = brier(yy, p1[idx])
        rows.append({
            "replicate": b,
            "brier_M0": bb0,
            "brier_M1": bb1,
            "delta": bb1 - bb0,
            "n_points": int(len(idx)),
            "n_unique_matches": int(len(set(drawn))),
        })

    boot = pd.DataFrame(rows)
    write_csv(boot, run_dir / "uncertainty" / "match_bootstrap.csv")

    q025, q975 = np.percentile(boot["delta"].to_numpy(), [2.5, 97.5])
    summary = pd.DataFrame([{
        "run_id": run,
        "N_matches": n_matches,
        "replicates": REPLICATES,
        "seed": SEED,
        "delta_point": delta,
        "brier_M0_point": b0,
        "brier_M1_point": b1,
        "delta_mean": float(boot["delta"].mean()),
        "delta_sd": float(boot["delta"].std(ddof=1)),
        "delta_q025": float(q025),
        "delta_q975": float(q975),
        "frac_negative": float((boot["delta"] < 0).mean()),
        "min_n_points": int(boot["n_points"].min()),
        "max_n_points": int(boot["n_points"].max()),
        "min_unique_matches": int(boot["n_unique_matches"].min()),
        "max_unique_matches": int(boot["n_unique_matches"].max()),
    }])
    write_csv(summary, run_dir / "uncertainty" / "bootstrap_summary.csv")

    settings = {
        "method": "paired match bootstrap of saved out-of-fold losses",
        "N_matches": n_matches,
        "replicates": REPLICATES,
        "seed": SEED,
        "sampling": "N match IDs with replacement per replicate",
        "multiplicity": "preserved; all saved OOF rows of a drawn match enter each time",
        "pairing": "same drawn multiset used for M0 and M1",
        "refit": False,
        "retune": False,
        "regenerate_folds": False,
        "interval": "2.5th and 97.5th percentiles of Delta",
    }
    (run_dir / "uncertainty").mkdir(parents=True, exist_ok=True)
    (run_dir / "uncertainty" / "bootstrap_settings.json").write_text(
        json.dumps(settings, indent=2), encoding="utf-8"
    )

    print(summary.to_string(index=False))
    print(f"\nBootstrap rows: {len(boot)}; saved to {run_dir / 'uncertainty'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
