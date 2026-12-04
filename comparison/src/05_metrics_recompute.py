#!/usr/bin/env python3
"""Phase 5: independent arithmetic recomputation of primary and sensitivity Brier."""
from __future__ import annotations

import numpy as np
import pandas as pd

from common import KEYS, TOL, artifact, load_oof, load_sens_oof, main_metrics, sens_metrics, write_csv

RUN_NAMES = ["guided", "autonomous", "fresh"]


def recompute(df: pd.DataFrame) -> dict[str, float]:
    y = df["y"].to_numpy(dtype=float)
    p0 = df["p_M0"].to_numpy(dtype=float)
    p1 = df["p_M1"].to_numpy(dtype=float)
    b0 = float(np.mean((p0 - y) ** 2))
    b1 = float(np.mean((p1 - y) ** 2))
    return {"B_M0": b0, "B_M1": b1, "Delta": b1 - b0}


def main() -> None:
    rows = []
    summary = []

    for run in RUN_NAMES:
        for stage, df, reported, source in [
            ("primary", load_oof(run), main_metrics(run), str(artifact(run, "main"))),
            ("sensitivity", load_sens_oof(run), sens_metrics(run), str(artifact(run, "sens_metrics"))),
        ]:
            computed = recompute(df)
            diffs = {k: abs(computed[k] - reported[k]) for k in computed}
            for metric in ("B_M0", "B_M1", "Delta"):
                rows.append({
                    "run": run,
                    "stage": stage,
                    "metric": metric,
                    "n_points": len(df),
                    "n_matches": int(df["match_id"].nunique()),
                    "reported": reported[metric],
                    "recomputed": computed[metric],
                    "abs_diff": diffs[metric],
                    "tolerance": TOL,
                    "pass": bool(diffs[metric] <= TOL),
                    "reported_source": source,
                    "source_precision": "full float64",
                })
            summary.append({
                "run": run,
                "stage": stage,
                "n_points": len(df),
                "n_matches": int(df["match_id"].nunique()),
                "B_M0_reported": reported["B_M0"],
                "B_M0_recomputed": computed["B_M0"],
                "B_M1_reported": reported["B_M1"],
                "B_M1_recomputed": computed["B_M1"],
                "Delta_reported": reported["Delta"],
                "Delta_recomputed": computed["Delta"],
                "max_abs_diff": max(diffs.values()),
                "tolerance": TOL,
                "pass": bool(max(diffs.values()) <= TOL),
            })

            # Structural preflight on the saved prediction table.
            y = df["y"].to_numpy()
            probs = df[["p_M0", "p_M1"]].to_numpy(dtype=float)
            structural = {
                "run": run,
                "stage": stage,
                "n_rows": len(df),
                "unique_point_keys": int(len(df.drop_duplicates(subset=KEYS))),
                "binary_target": bool(np.isin(y, [0, 1]).all()),
                "probabilities_finite_in_0_1": bool(np.isfinite(probs).all() and (probs >= 0).all() and (probs <= 1).all()),
            }
            if run == "guided":
                loss_diff = float(np.max(np.abs(
                    df["brier_M0"].to_numpy() - (df["p_M0"].to_numpy() - y) ** 2
                )))
                loss_diff = max(loss_diff, float(np.max(np.abs(
                    df["brier_M1"].to_numpy() - (df["p_M1"].to_numpy() - y) ** 2
                ))))
                structural["saved_point_losses_max_abs_diff"] = loss_diff
                structural["saved_point_losses_match"] = bool(loss_diff <= TOL)
            else:
                structural["saved_point_losses_max_abs_diff"] = "not saved"
                structural["saved_point_losses_match"] = "unavailable"
            summary[-1].update(structural)

    detail = pd.DataFrame(rows)
    wide = pd.DataFrame(summary)
    write_csv(detail, "metrics_recomputed.csv")
    write_csv(wide, "metrics_summary.csv")

    print(wide[[
        "run", "stage", "n_points", "B_M0_reported", "B_M0_recomputed",
        "B_M1_reported", "B_M1_recomputed", "Delta_reported", "Delta_recomputed",
        "max_abs_diff", "pass",
    ]].to_string(index=False))
    print("\nAll arithmetic checks pass:", bool(wide["pass"].all()))


if __name__ == "__main__":
    main()
