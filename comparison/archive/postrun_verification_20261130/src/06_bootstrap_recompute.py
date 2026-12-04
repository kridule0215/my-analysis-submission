#!/usr/bin/env python3
"""Phase 6: reconstruct bootstrap draws and recompute intervals.

Where seed, RNG, match ordering and sampling algorithm are recorded, the
draws are regenerated from scratch and compared with the saved replicate
table. Guided additionally saved a draw-count table, which is checked
directly. No model is refitted.
"""
from __future__ import annotations

import hashlib

import numpy as np
import pandas as pd

from common import BOOT_REPLICATES, BOOT_SEED, TOL, artifact, load_oof, read_json, write_csv

RUN_NAMES = ["guided", "autonomous", "fresh"]


def per_match_stats(df: pd.DataFrame):
    matches = np.array(sorted(df["match_id"].unique()))
    idx = {m: np.where(df["match_id"].to_numpy() == m)[0] for m in matches}
    n = np.array([len(idx[m]) for m in matches], dtype=float)
    y = df["y"].to_numpy(dtype=float)
    p0 = df["p_M0"].to_numpy(dtype=float)
    p1 = df["p_M1"].to_numpy(dtype=float)
    s0 = np.array([np.sum((p0[idx[m]] - y[idx[m]]) ** 2) for m in matches], dtype=float)
    s1 = np.array([np.sum((p1[idx[m]] - y[idx[m]]) ** 2) for m in matches], dtype=float)
    return matches, idx, n, s0, s1, y, p0, p1


def normalise_replicates(run: str) -> pd.DataFrame:
    df = pd.read_csv(artifact(run, "boot_reps"))
    mapping = {
        "brier_M0": "B_M0",
        "brier_M1": "B_M1",
        "B_M0": "B_M0",
        "B_M1": "B_M1",
        "delta": "Delta",
        "Delta": "Delta",
        "n_points_in_replicate": "n_points",
        "n_points": "n_points",
        "n_rows": "n_points",
    }
    out = df.rename(columns=mapping)
    keep = ["replicate", "B_M0", "B_M1", "Delta", "n_points"]
    if "n_unique_matches" in out.columns:
        keep.append("n_unique_matches")
    return out[keep].copy()


def reported_interval(run: str) -> dict:
    if run == "guided":
        d = read_json(artifact(run, "boot_summary"))["bootstrap_results"]
        return {
            "q025": float(d["delta_percentile_2_5"]),
            "q975": float(d["delta_percentile_97_5"]),
            "mean": float(d["mean_delta_across_replicates"]),
            "sd": None,
            "min": float(d["delta_min"]),
            "max": float(d["delta_max"]),
            "frac_negative": float(d["fraction_negative_delta"]),
            "source": str(artifact(run, "boot_summary")),
        }
    if run == "autonomous":
        d = pd.read_csv(artifact(run, "boot_summary")).iloc[0].to_dict()
        return {
            "q025": float(d["delta_q025"]),
            "q975": float(d["delta_q975"]),
            "mean": float(d["delta_mean"]),
            "sd": float(d["delta_sd"]),
            "min": None,
            "max": None,
            "frac_negative": float(d["frac_negative"]),
            "source": str(artifact(run, "boot_summary")),
        }
    d = read_json(artifact(run, "boot_summary"))
    return {
        "q025": float(d["delta_p2_5"]),
        "q975": float(d["delta_p97_5"]),
        "mean": None,
        "sd": None,
        "min": None,
        "max": None,
        "frac_negative": None,
        "source": str(artifact(run, "boot_summary")),
    }


def reconstruct(run: str) -> tuple[pd.DataFrame, pd.DataFrame | None]:
    df = load_oof(run)
    matches, idx, n, s0, s1, y, p0, p1 = per_match_stats(df)
    n_matches = len(matches)
    rng = np.random.default_rng(BOOT_SEED)
    rows = []
    draw_rows = []
    for rep in range(1, BOOT_REPLICATES + 1):
        if run == "autonomous":
            drawn = rng.choice(matches.tolist(), size=n_matches, replace=True)
            chosen = np.concatenate([idx[m] for m in drawn])
            yy, pp0, pp1 = y[chosen], p0[chosen], p1[chosen]
            b0 = float(np.mean((pp0 - yy) ** 2))
            b1 = float(np.mean((pp1 - yy) ** 2))
            n_points = int(len(chosen))
            n_unique = int(len(set(drawn)))
            rows.append({"replicate": rep, "B_M0": b0, "B_M1": b1, "Delta": b1 - b0, "n_points": n_points, "n_unique_matches": n_unique})
        else:
            drawn = rng.integers(0, n_matches, size=n_matches)
            counts = np.bincount(drawn, minlength=n_matches)
            denom = float(np.dot(counts, n))
            b0 = float(np.dot(counts, s0) / denom)
            b1 = float(np.dot(counts, s1) / denom)
            rows.append({"replicate": rep, "B_M0": b0, "B_M1": b1, "Delta": b1 - b0, "n_points": int(denom)})
            draw_rows.append({"replicate": rep, **{f"match_{i + 1:02d}": int(counts[i]) for i in range(n_matches)}})
    reps = pd.DataFrame(rows)
    draws = pd.DataFrame(draw_rows) if draw_rows else None
    return reps, draws


def main() -> None:
    checks = []
    intervals = []
    all_reps = []

    for run in RUN_NAMES:
        reported = normalise_replicates(run)
        recon, recon_draws = reconstruct(run)
        merged = reported.merge(recon, on="replicate", suffixes=("_reported", "_reconstructed"))

        for model in ("B_M0", "B_M1", "Delta", "n_points"):
            diff = np.abs(merged[f"{model}_reported"].to_numpy(float) - merged[f"{model}_reconstructed"].to_numpy(float))
            max_diff = float(np.max(diff))
            checks.append({
                "run": run,
                "check": f"replicate_{model}_reproduced",
                "n": len(merged),
                "max_abs_diff": max_diff,
                "tolerance": TOL,
                "pass": bool(max_diff <= TOL),
                "detail": "draws regenerated from recorded seed and sampling algorithm",
            })
            all_reps.append(pd.DataFrame({
                "run": run,
                "replicate": merged["replicate"],
                "metric": model,
                "reported": merged[f"{model}_reported"],
                "reconstructed": merged[f"{model}_reconstructed"],
                "abs_diff": diff,
            }))

        # Delta must equal B_M1 - B_M0 in the saved table.
        delta_identity = float(np.max(np.abs(reported["Delta"] - (reported["B_M1"] - reported["B_M0"]))))
        checks.append({
            "run": run,
            "check": "reported_Delta_equals_B_M1_minus_B_M0",
            "n": len(reported),
            "max_abs_diff": delta_identity,
            "tolerance": TOL,
            "pass": bool(delta_identity <= TOL),
            "detail": "saved replicate table",
        })

        # Intervals from the saved table and from the reconstruction.
        q_rep = np.percentile(reported["Delta"].to_numpy(float), [2.5, 97.5])
        q_rec = np.percentile(recon["Delta"].to_numpy(float), [2.5, 97.5])
        rep_int = reported_interval(run)
        intervals.append({
            "run": run,
            "reported_q025": rep_int["q025"],
            "reported_q975": rep_int["q975"],
            "q025_from_saved_table": float(q_rep[0]),
            "q975_from_saved_table": float(q_rep[1]),
            "q025_from_reconstruction": float(q_rec[0]),
            "q975_from_reconstruction": float(q_rec[1]),
            "abs_diff_q025_saved": abs(float(q_rep[0]) - rep_int["q025"]),
            "abs_diff_q975_saved": abs(float(q_rep[1]) - rep_int["q975"]),
            "abs_diff_q025_recon": abs(float(q_rec[0]) - rep_int["q025"]),
            "abs_diff_q975_recon": abs(float(q_rec[1]) - rep_int["q975"]),
            "tolerance": TOL,
            "pass": bool(
                abs(float(q_rep[0]) - rep_int["q025"]) <= TOL
                and abs(float(q_rep[1]) - rep_int["q975"]) <= TOL
                and abs(float(q_rec[0]) - rep_int["q025"]) <= TOL
                and abs(float(q_rec[1]) - rep_int["q975"]) <= TOL
            ),
            "reported_source": rep_int["source"],
        })

        # Descriptive statistics.
        d = reported["Delta"].to_numpy(float)
        if rep_int["mean"] is not None:
            diff = abs(float(d.mean()) - rep_int["mean"])
            checks.append({
                "run": run, "check": "reported_mean_reproduced", "n": len(d),
                "max_abs_diff": diff, "tolerance": TOL, "pass": bool(diff <= TOL), "detail": "",
            })
        if rep_int["sd"] is not None:
            diff = abs(float(d.std(ddof=1)) - rep_int["sd"])
            checks.append({
                "run": run, "check": "reported_sd_reproduced", "n": len(d),
                "max_abs_diff": diff, "tolerance": TOL, "pass": bool(diff <= TOL), "detail": "",
            })
        if rep_int["frac_negative"] is not None:
            diff = abs(float((d < 0).mean()) - rep_int["frac_negative"])
            checks.append({
                "run": run, "check": "reported_fraction_negative_reproduced", "n": len(d),
                "max_abs_diff": diff, "tolerance": TOL, "pass": bool(diff <= TOL), "detail": "",
            })

        # Guided saved draw table: counts and SHA-256 fingerprints.
        if run == "guided":
            saved = pd.read_csv(artifact(run, "boot_draws"))
            count_cols = [c for c in saved.columns if c.startswith("match_")]
            saved_counts = saved[count_cols].to_numpy(dtype=np.int64)
            recon_counts = recon_draws[count_cols].to_numpy(dtype=np.int64)
            max_diff = float(np.max(np.abs(saved_counts - recon_counts)))
            checks.append({
                "run": run, "check": "saved_draw_counts_reproduced", "n": len(saved),
                "max_abs_diff": max_diff, "tolerance": 0.0, "pass": bool(max_diff == 0),
                "detail": "uncertainty/bootstrap_draws.csv vs regenerated counts",
            })
            rep_table = pd.read_csv(artifact(run, "boot_reps"))
            saved_hash = rep_table.sort_values("replicate")["draw_sha256"].tolist()
            recon_hash = [hashlib.sha256(row.astype(np.int64).tobytes()).hexdigest() for row in recon_counts]
            hash_match = sum(a == b for a, b in zip(saved_hash, recon_hash))
            checks.append({
                "run": run, "check": "saved_draw_sha256_reproduced", "n": len(saved),
                "max_abs_diff": len(saved) - hash_match, "tolerance": 0.0,
                "pass": bool(hash_match == len(saved)),
                "detail": f"{hash_match}/{len(saved)} fingerprints match",
            })

    check_df = pd.DataFrame(checks)
    interval_df = pd.DataFrame(intervals)
    reps_df = pd.concat(all_reps, ignore_index=True)
    write_csv(check_df, "bootstrap_checks.csv")
    write_csv(interval_df, "bootstrap_intervals.csv")
    write_csv(reps_df, "bootstrap_recomputed.csv")

    print(check_df.to_string(index=False))
    print("\nIntervals:")
    print(interval_df[[
        "run", "reported_q025", "q025_from_reconstruction",
        "reported_q975", "q975_from_reconstruction", "pass",
    ]].to_string(index=False))
    print("\nAll bootstrap checks pass:", bool(check_df["pass"].all()))


if __name__ == "__main__":
    main()
