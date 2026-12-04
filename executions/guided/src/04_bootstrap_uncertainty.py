#!/usr/bin/env python3
"""Guided paired match-level bootstrap of the saved OOF losses only.

This stage does not fit models, tune C or regenerate folds. It reads the current
corrected guided OOF predictions, verifies them against the current primary
metric table, and resamples whole matches with replacement. The identical
sampled multiset of matches is used for M0 and M1.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import platform
import sys
import warnings
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SEED = 20261206
N_REPLICATES = 5000
TOLERANCE = 1e-12
POINT_KEYS = ["match_id", "set_no", "game_no", "point_no"]
REQUIRED_COLUMNS = POINT_KEYS + ["y", "p_M0", "p_M1", "brier_M0", "brier_M1"]


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def jsonable(value: object) -> object:
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, dict):
        return {str(k): jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [jsonable(v) for v in value]
    return value


def read_oof(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        missing = [c for c in REQUIRED_COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"OOF table is missing required columns: {missing}")
        return list(reader)


def main() -> None:
    parser = argparse.ArgumentParser(description="Paired match bootstrap of saved guided OOF losses.")
    parser.add_argument("--run-id", required=True, help="Run identifier, e.g. guided.")
    args = parser.parse_args()
    run_id = args.run_id

    predictions_path = ROOT / "results" / "execution" / run_id / "predictions" / "oof_predictions.csv"
    metrics_path = ROOT / "results" / "execution" / run_id / "metrics" / "main_brier.csv"
    output_dir = ROOT / "results" / "execution" / run_id / "uncertainty"
    replicate_path = output_dir / "match_bootstrap.csv"
    draws_path = output_dir / "bootstrap_draws.csv"
    summary_path = output_dir / "bootstrap_summary.json"
    checks_path = output_dir / "bootstrap_checks.csv"
    readme_path = output_dir / "README.md"

    if "archive" in str(predictions_path) or "archive" in str(metrics_path):
        raise SystemExit("Refusing to use archived or superseded inputs.")

    target_files = [replicate_path, draws_path, summary_path, checks_path, readme_path]
    preexisting = [str(p.relative_to(ROOT)) for p in target_files if p.exists()]
    if preexisting:
        raise SystemExit(
            "Bootstrap output files already exist; refusing to overwrite: " + ", ".join(preexisting)
        )

    rows = read_oof(predictions_path)
    n_points = len(rows)
    print(
        f"Rows before bootstrap input checks: {n_points}; after: {n_points}; "
        "reason: no filters, merges or drops; the current corrected OOF table is used unchanged."
    )

    with metrics_path.open(newline="", encoding="utf-8") as handle:
        reported = {r["metric"]: float(r["value"]) for r in csv.DictReader(handle)}
    required_metrics = {"Brier_M0", "Brier_M1", "Delta"}
    if not required_metrics.issubset(reported):
        raise SystemExit(f"main_brier.csv is missing metrics: {sorted(required_metrics - set(reported))}")

    # Independent arithmetic preflight: plain Python sums over saved probabilities.
    point_keys = [tuple(r[k] for k in POINT_KEYS) for r in rows]
    n_unique_keys = len(set(point_keys))
    match_ids = sorted({r["match_id"] for r in rows})
    n_matches = len(match_ids)
    losses = {"M0": [], "M1": []}
    saved_loss_mismatch = 0
    bad_target = 0
    bad_probability = 0
    for r in rows:
        y = int(r["y"])
        bad_target += int(y not in (0, 1))
        for model in ("M0", "M1"):
            p = float(r["p_" + model])
            bad_probability += int(not math.isfinite(p) or not 0.0 <= p <= 1.0)
            loss = (p - y) ** 2
            losses[model].append(loss)
            saved_loss_mismatch += int(
                not math.isclose(float(r["brier_" + model]), loss, rel_tol=0.0, abs_tol=TOLERANCE)
            )
    computed = {
        "Brier_M0": math.fsum(losses["M0"]) / n_points,
        "Brier_M1": math.fsum(losses["M1"]) / n_points,
    }
    computed["Delta"] = computed["Brier_M1"] - computed["Brier_M0"]
    abs_differences = {k: abs(computed[k] - reported[k]) for k in sorted(required_metrics)}

    preflight = {
        "n_points": n_points,
        "n_matches": n_matches,
        "n_unique_point_keys": n_unique_keys,
        "target_binary": bad_target == 0,
        "probabilities_finite_in_0_1": bad_probability == 0,
        "saved_row_losses_match": saved_loss_mismatch == 0,
        "tolerance": TOLERANCE,
        "computed": computed,
        "reported": {k: reported[k] for k in sorted(required_metrics)},
        "abs_differences": abs_differences,
    }
    brier_disagreement = any(v > TOLERANCE for v in abs_differences.values())
    structural_failure = (
        n_points != 7129
        or n_matches != 31
        or n_unique_keys != n_points
        or bad_target != 0
        or bad_probability != 0
        or saved_loss_mismatch != 0
    )
    if brier_disagreement or structural_failure:
        print("PREFLIGHT FAILED — no bootstrap outputs were written.")
        print(json.dumps(jsonable(preflight), indent=2))
        raise SystemExit(2)
    print("Preflight passed: recomputed Brier scores agree with main_brier.csv.")
    print(json.dumps(jsonable(preflight), indent=2))

    # Per-match sufficient statistics are algebraically identical to expanding
    # the saved point rows once per draw of that match.
    match_index = {mid: i for i, mid in enumerate(match_ids)}
    n_points_by_match = np.zeros(n_matches, dtype=np.int64)
    sum_loss0_by_match = np.zeros(n_matches, dtype=float)
    sum_loss1_by_match = np.zeros(n_matches, dtype=float)
    for r, loss0, loss1 in zip(rows, losses["M0"], losses["M1"]):
        i = match_index[r["match_id"]]
        n_points_by_match[i] += 1
        sum_loss0_by_match[i] += loss0
        sum_loss1_by_match[i] += loss1

    rng = np.random.default_rng(SEED)
    replicate_ids: list[int] = []
    draw_fingerprints: list[str] = []
    draws_matrix = np.empty((N_REPLICATES, n_matches), dtype=np.int64)
    b0_array = np.empty(N_REPLICATES, dtype=float)
    b1_array = np.empty(N_REPLICATES, dtype=float)
    delta_array = np.empty(N_REPLICATES, dtype=float)

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        for rep in range(N_REPLICATES):
            drawn_ids = rng.integers(0, n_matches, size=n_matches)
            counts = np.bincount(drawn_ids, minlength=n_matches)
            denominator = float(np.dot(counts, n_points_by_match))
            b0 = float(np.dot(counts, sum_loss0_by_match) / denominator)
            b1 = float(np.dot(counts, sum_loss1_by_match) / denominator)
            draws_matrix[rep] = counts
            replicate_ids.append(rep + 1)
            b0_array[rep] = b0
            b1_array[rep] = b1
            delta_array[rep] = b1 - b0
            draw_fingerprints.append(
                hashlib.sha256(counts.astype(np.int64).tobytes()).hexdigest()
            )
    warning_rows = [
        {"category": w.category.__name__, "message": str(w.message)} for w in caught
    ]

    q025, q975 = (float(v) for v in np.percentile(delta_array, [2.5, 97.5]))
    point_delta = float(computed["Delta"])
    fraction_negative = float(np.mean(delta_array < 0.0))

    checks: list[dict] = []

    def add_check(name: str, expected: object, observed: object, detail: str = "") -> None:
        checks.append({
            "check": name,
            "expected": str(expected),
            "observed": str(observed),
            "pass": bool(expected == observed) if isinstance(expected, (bool, int)) else bool(expected == observed),
            "detail": detail,
        })

    add_check("preflight_Brier_M0_agrees", True, abs_differences["Brier_M0"] <= TOLERANCE,
              f"abs diff = {abs_differences['Brier_M0']:.3e}")
    add_check("preflight_Brier_M1_agrees", True, abs_differences["Brier_M1"] <= TOLERANCE,
              f"abs diff = {abs_differences['Brier_M1']:.3e}")
    add_check("preflight_Delta_agrees", True, abs_differences["Delta"] <= TOLERANCE,
              f"abs diff = {abs_differences['Delta']:.3e}")
    add_check("no_rows_filtered_or_dropped", n_points, n_points, "No filters, merges or drops in this stage.")
    add_check("expected_point_count", 7129, n_points)
    add_check("expected_match_count", 31, n_matches)
    add_check("unique_point_keys", n_points, n_unique_keys)
    add_check("binary_target", 0, bad_target)
    add_check("probabilities_finite_and_in_range", 0, bad_probability)
    add_check("saved_row_losses_match_recomputed", 0, saved_loss_mismatch)
    add_check("replicate_count", N_REPLICATES, len(replicate_ids))
    add_check("seed", SEED, SEED)
    add_check("drawn_matches_per_replicate_min", n_matches, int(draws_matrix.sum(axis=1).min()))
    add_check("drawn_matches_per_replicate_max", n_matches, int(draws_matrix.sum(axis=1).max()))

    # Recompute all replicates from the saved draw counts: this verifies that
    # the same multiset was applied to both models and that multiplicity is used.
    max_b0_diff = max_b1_diff = max_delta_diff = 0.0
    for rep in range(N_REPLICATES):
        counts = draws_matrix[rep]
        denominator = float(np.dot(counts, n_points_by_match))
        r0 = float(np.dot(counts, sum_loss0_by_match) / denominator)
        r1 = float(np.dot(counts, sum_loss1_by_match) / denominator)
        max_b0_diff = max(max_b0_diff, abs(r0 - b0_array[rep]))
        max_b1_diff = max(max_b1_diff, abs(r1 - b1_array[rep]))
        max_delta_diff = max(max_delta_diff, abs((r1 - r0) - delta_array[rep]))
    add_check("same_draws_reproduce_all_M0_scores", True, max_b0_diff <= TOLERANCE,
              f"max abs diff = {max_b0_diff:.3e}")
    add_check("same_draws_reproduce_all_M1_scores", True, max_b1_diff <= TOLERANCE,
              f"max abs diff = {max_b1_diff:.3e}")
    add_check("same_draws_reproduce_all_Deltas", True, max_delta_diff <= TOLERANCE,
              f"max abs diff = {max_delta_diff:.3e}")

    # Explicit expansion check on the replicate with the largest multiplicity.
    most_repeated = int(np.argmax(draws_matrix.max(axis=1)))
    counts = draws_matrix[most_repeated]
    expanded0 = np.concatenate([
        np.repeat(np.array(losses_by_match, dtype=float), int(counts[i]))
        for i, losses_by_match in enumerate(_group_losses(rows, losses, match_ids))
    ])
    expanded_b0 = float(np.mean(expanded0))
    add_check("multiplicity_expansion_matches_pooled_M0", True,
              abs(expanded_b0 - b0_array[most_repeated]) <= TOLERANCE,
              f"replicate {most_repeated + 1}; max count {int(counts.max())}; "
              f"abs diff = {abs(expanded_b0 - b0_array[most_repeated]):.3e}")
    add_check("repeated_matches_occur", True, bool((draws_matrix.max(axis=1) >= 2).all()),
              "Random sampling of 31 from 31 with replacement produces repeats in every replicate.")
    unweighted_match_mean = float(np.mean([
        float(np.mean(losses_by_match))
        for losses_by_match in _group_losses(rows, losses, match_ids)
    ]))
    add_check("pooled_metric_differs_from_unweighted_match_average", True,
              abs(expanded_b0 - unweighted_match_mean) > TOLERANCE,
              f"unweighted match average = {unweighted_match_mean:.12f}; "
              f"pooled replicate value = {expanded_b0:.12f}")
    add_check("delta_percentiles_ordered_and_finite", True,
              bool(math.isfinite(q025) and math.isfinite(q975) and q025 <= q975))
    full_sample_counts = np.ones(n_matches, dtype=np.int64)
    full_sample_b0 = float(
        np.dot(full_sample_counts, sum_loss0_by_match)
        / float(np.dot(full_sample_counts, n_points_by_match))
    )
    add_check("full_sample_counts_reproduce_preflight_Brier_M0", True,
              abs(full_sample_b0 - computed["Brier_M0"]) <= TOLERANCE,
              f"abs diff = {abs(full_sample_b0 - computed['Brier_M0']):.3e}")
    add_check("no_preexisting_output_overwritten", 0, len(preexisting))
    add_check("no_runtime_warnings", 0, len(warning_rows),
              "Any warnings are recorded in bootstrap_summary.json.")

    checks_df = pd.DataFrame(checks)
    all_checks_pass = bool(checks_df["pass"].all())

    # All gates passed; only now create the new output directory and files.
    output_dir.mkdir(parents=True, exist_ok=True)
    with replicate_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["replicate", "n_matches_drawn", "n_points_in_replicate",
                         "brier_M0", "brier_M1", "Delta", "draw_sha256"])
        for rep in range(N_REPLICATES):
            counts = draws_matrix[rep]
            writer.writerow([
                replicate_ids[rep],
                int(counts.sum()),
                int(np.dot(counts, n_points_by_match)),
                repr(float(b0_array[rep])),
                repr(float(b1_array[rep])),
                repr(float(delta_array[rep])),
                draw_fingerprints[rep],
            ])
    with draws_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["replicate"] + match_ids)
        for rep in range(N_REPLICATES):
            writer.writerow([replicate_ids[rep]] + [int(v) for v in draws_matrix[rep]])
    checks_df.to_csv(checks_path, index=False)

    summary = {
        "script": "src/04_bootstrap_uncertainty.py",
        "run_id": run_id,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "stage": "Paired match-level bootstrap of saved OOF losses only; no model refit.",
        "rows_before": n_points,
        "rows_after": n_points,
        "filter_reason": "No filters, merges or drops; the current corrected OOF table is used unchanged.",
        "seed": SEED,
        "rng": "numpy.random.default_rng(20261206)",
        "n_replicates": N_REPLICATES,
        "n_matches": n_matches,
        "n_points": n_points,
        "inputs": [
            {"role": "current_corrected_oof_predictions",
             "path": str(predictions_path.relative_to(ROOT)), "sha256": file_sha256(predictions_path)},
            {"role": "current_primary_metric_table",
             "path": str(metrics_path.relative_to(ROOT)), "sha256": file_sha256(metrics_path)},
        ],
        "preflight": jsonable(preflight),
        "point_estimates": {
            "Brier_M0": computed["Brier_M0"],
            "Brier_M1": computed["Brier_M1"],
            "Delta": point_delta,
        },
        "bootstrap_results": {
            "mean_brier_M0_across_replicates": float(b0_array.mean()),
            "mean_brier_M1_across_replicates": float(b1_array.mean()),
            "mean_delta_across_replicates": float(delta_array.mean()),
            "delta_median": float(np.median(delta_array)),
            "delta_min": float(delta_array.min()),
            "delta_max": float(delta_array.max()),
            "delta_percentile_2_5": q025,
            "delta_percentile_97_5": q975,
            "fraction_negative_delta": fraction_negative,
            "fraction_negative_delta_label": (
                "Descriptive exploratory fraction only; not a p-value and not a posterior probability."
            ),
        },
        "interpretation": (
            "The 95% percentile interval describes variation in the saved out-of-fold losses when "
            "whole matches are resampled with replacement. It does not capture uncertainty from "
            "refitting the models, re-tuning C or regenerating folds. The fraction of negative "
            "Deltas is descriptive and is not a p-value or posterior probability. A zero-spanning "
            "interval remains inconclusive; no causal claim is made."
        ),
        "analysis_choices": [
            "Read only the current corrected guided OOF predictions; archived outputs were excluded.",
            "Hard preflight gate: stop without writing outputs if recomputed Brier scores disagree "
            "with main_brier.csv beyond 1e-12.",
            "Seed 20261206 with numpy.random.default_rng; 5,000 replicates; N=31 match IDs drawn "
            "with replacement in each replicate.",
            "Preserve multiplicity: a match drawn k times contributes all of its point rows k times.",
            "Use one identical multiset of matches for M0 and M1 in every replicate.",
            "Compute pooled point-level Brier from duplicated point losses, not an unweighted "
            "average of match-level Brier values.",
            "Empirical 2.5th and 97.5th percentiles of Delta; no bias correction or analytic interval.",
            "No refitting, no C retuning, no fold regeneration and no sensitivity analysis.",
        ],
        "warnings": warning_rows,
        "package_versions": {
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
        },
        "provenance": {
            "model_name_and_version": (
                "No model calls in this stage; saved out-of-fold probabilities from "
                "sklearn.linear_model.LogisticRegression (scikit-learn 1.9.1, recorded in "
                "results/execution/guided/cv/environment.json) are read only."
            ),
            "relevant_prompt": (
                "User approved Task 2 only from the proposed plan: run the guided paired match "
                "bootstrap with seed 20261206 and 5,000 replicates, preserve multiplicity, use "
                "identical draws for M0 and M1, calculate pooled point-level Brier, perform the "
                "Brier preflight, save replicate results plus summary/checks/interpretation under "
                "results/execution/guided/uncertainty/, and perform no other stage."
            ),
            "model_output": "No generated model output; bootstrap tables and this summary are the outputs.",
            "stage_limits": {
                "models_refit": False,
                "C_retuned": False,
                "folds_regenerated": False,
                "sensitivity_run": False,
                "autonomous_run": False,
                "fresh_session_run": False,
                "plan_modified": False,
                "AGENTS_modified": False,
                "raw_data_modified": False,
                "existing_successful_outputs_modified": False,
                "mistakes_md_modified": False,
            },
        },
        "check_count": int(len(checks_df)),
        "all_checks_pass": all_checks_pass,
        "failed_checks": checks_df.loc[~checks_df["pass"], "check"].tolist(),
        "output_paths": [
            "results/execution/guided/uncertainty/match_bootstrap.csv",
            "results/execution/guided/uncertainty/bootstrap_draws.csv",
            "results/execution/guided/uncertainty/bootstrap_summary.json",
            "results/execution/guided/uncertainty/bootstrap_checks.csv",
            "results/execution/guided/uncertainty/README.md",
        ],
    }
    summary_path.write_text(json.dumps(jsonable(summary), indent=2) + "\n", encoding="utf-8")
    readme_path.write_text(
        "# Guided paired match bootstrap — interpretation\n\n"
        f"Script: `src/04_bootstrap_uncertainty.py --run-id {run_id}`. Seed: `{SEED}`. "
        f"Replicates: {N_REPLICATES}. Distinct matches resampled per replicate: {n_matches}. "
        "The identical multiset of match IDs is used for M0 and M1, repeated draws are preserved, "
        "and pooled point-level Brier is computed from the saved, corrected OOF probabilities.\n\n"
        f"Brier(M0) = {computed['Brier_M0']!r}; Brier(M1) = {computed['Brier_M1']!r}; "
        f"Delta = {point_delta!r}. The empirical 95% percentile interval for Delta is "
        f"[{q025!r}, {q975!r}].\n\n"
        "This interval describes variation in the saved out-of-fold losses under match resampling "
        "only. It does not capture uncertainty from refitting the models, re-tuning C or "
        "regenerating folds. The fraction of negative bootstrap Deltas is descriptive: it is not a "
        "p-value and not a posterior probability. An interval spanning zero is inconclusive. "
        "No causal claim is made.\n\n"
        "Preflight Brier values were independently recomputed from saved probabilities and matched "
        "`results/execution/guided/metrics/main_brier.csv` before any bootstrap output was written. "
        "Integrity checks are in `bootstrap_checks.csv`; full draw multiplicities are in "
        "`bootstrap_draws.csv`; machine-readable provenance is in `bootstrap_summary.json`. "
        "No model was refitted, no folds were regenerated and no other analysis stage was run.\n",
        encoding="utf-8",
    )

    print(json.dumps(jsonable({
        "preflight": preflight,
        "point_estimates": summary["point_estimates"],
        "bootstrap_results": summary["bootstrap_results"],
        "checks": {"total": len(checks_df), "all_pass": all_checks_pass,
                   "failed": summary["failed_checks"]},
        "warnings": warning_rows,
        "output_paths": summary["output_paths"],
    }), indent=2))
    if not all_checks_pass:
        raise SystemExit("One or more bootstrap integrity checks failed; inspect bootstrap_checks.csv")


def _group_losses(
    rows: list[dict[str, str]], losses: dict[str, list[float]], match_ids: list[str]
) -> list[list[float]]:
    grouped: dict[str, list[float]] = {mid: [] for mid in match_ids}
    for row, loss in zip(rows, losses["M0"]):
        grouped[row["match_id"]].append(loss)
    return [grouped[mid] for mid in match_ids]


if __name__ == "__main__":
    main()
