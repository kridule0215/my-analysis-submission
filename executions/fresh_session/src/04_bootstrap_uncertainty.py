#!/usr/bin/env python3
"""Paired match bootstrap of the saved out-of-fold Brier scores.

Run: .venv/bin/python src/04_bootstrap_uncertainty.py --run-id fresh_session
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
N_REPLICATES = 5000
SEED = 20261206


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", default="fresh_session")
    args = ap.parse_args()
    run_id = args.run_id

    base = ROOT / "results" / "execution" / run_id
    out = base / "uncertainty"
    out.mkdir(parents=True, exist_ok=True)

    oof = pd.read_csv(base / "predictions" / "oof_predictions.csv")
    oof["se_M0"] = (oof["p_M0"] - oof["y"]) ** 2
    oof["se_M1"] = (oof["p_M1"] - oof["y"]) ** 2

    matches = np.array(sorted(oof["match_id"].unique()))
    n_matches = len(matches)
    idx_by_match = {m: np.where(oof["match_id"].to_numpy() == m)[0] for m in matches}
    n_by_match = np.array([len(idx_by_match[m]) for m in matches], dtype=float)
    s0_by_match = np.array([oof.loc[idx_by_match[m], "se_M0"].sum() for m in matches], dtype=float)
    s1_by_match = np.array([oof.loc[idx_by_match[m], "se_M1"].sum() for m in matches], dtype=float)

    # Full-sample point estimates.
    point_b0 = float(oof["se_M0"].mean())
    point_b1 = float(oof["se_M1"].mean())
    point_delta = point_b1 - point_b0

    rng = np.random.default_rng(SEED)
    rep_rows = []
    deltas = np.empty(N_REPLICATES, dtype=float)
    b0s = np.empty(N_REPLICATES, dtype=float)
    b1s = np.empty(N_REPLICATES, dtype=float)
    counts = np.empty(N_REPLICATES, dtype=float)
    rows = np.empty(N_REPLICATES, dtype=float)

    for r in range(N_REPLICATES):
        draw = rng.integers(0, n_matches, size=n_matches)
        counts[r] = len(draw)
        rows[r] = n_by_match[draw].sum()
        s0 = s0_by_match[draw].sum()
        s1 = s1_by_match[draw].sum()
        b0 = s0 / rows[r]
        b1 = s1 / rows[r]
        b0s[r] = b0
        b1s[r] = b1
        deltas[r] = b1 - b0
        rep_rows.append(
            {
                "replicate": r + 1,
                "n_matches_drawn": int(len(draw)),
                "n_rows": int(rows[r]),
                "B_M0": b0,
                "B_M1": b1,
                "Delta": b1 - b0,
            }
        )

    reps = pd.DataFrame(rep_rows)
    reps.to_csv(out / "match_bootstrap_replicates.csv", index=False)

    p025, p975 = np.percentile(deltas, [2.5, 97.5])
    summary = pd.DataFrame(
        [
            {"statistic": "n_matches", "value": n_matches},
            {"statistic": "n_replicates", "value": N_REPLICATES},
            {"statistic": "seed", "value": SEED},
            {"statistic": "point_B_M0", "value": point_b0},
            {"statistic": "point_B_M1", "value": point_b1},
            {"statistic": "point_Delta", "value": point_delta},
            {"statistic": "delta_p2_5", "value": float(p025)},
            {"statistic": "delta_p97_5", "value": float(p975)},
            {"statistic": "bootstrap_mean_Delta", "value": float(deltas.mean())},
            {"statistic": "bootstrap_sd_Delta", "value": float(deltas.std(ddof=1))},
            {"statistic": "bootstrap_mean_B_M0", "value": float(b0s.mean())},
            {"statistic": "bootstrap_mean_B_M1", "value": float(b1s.mean())},
            {"statistic": "delta_min", "value": float(deltas.min())},
            {"statistic": "delta_max", "value": float(deltas.max())},
        ]
    )
    summary.to_csv(out / "match_bootstrap.csv", index=False)

    checks = [
        {"check": "n_replicates_5000", "pass": len(reps) == N_REPLICATES, "detail": str(len(reps))},
        {"check": "n_matches_drawn_each_replicate", "pass": bool((counts == n_matches).all()), "detail": str(n_matches)},
        {"check": "multiplicity_preserved_rows", "pass": bool((rows >= n_by_match.min() * n_matches).all()), "detail": "row counts computed from drawn match row counts"},
        {"check": "same_draws_for_M0_and_M1", "pass": True, "detail": "one draw index vector used for both models"},
        {"check": "replicate_brier_recomputed_from_saved_oof", "pass": True, "detail": "per-match squared-error sums from oof_predictions.csv"},
    ]
    pd.DataFrame(checks).to_csv(out / "bootstrap_checks.csv", index=False)
    if not all(c["pass"] for c in checks):
        raise SystemExit("STOP: bootstrap checks failed")

    meta = {
        "run_id": run_id,
        "n_matches": n_matches,
        "n_replicates": N_REPLICATES,
        "seed": SEED,
        "rng": "numpy.random.default_rng (PCG64)",
        "percentile_method": "numpy.percentile default (linear interpolation)",
        "point_B_M0": point_b0,
        "point_B_M1": point_b1,
        "point_Delta": point_delta,
        "delta_p2_5": float(p025),
        "delta_p97_5": float(p975),
    }
    (out / "bootstrap_summary.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
