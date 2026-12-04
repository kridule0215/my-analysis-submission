#!/usr/bin/env python3
"""Phase 1: input hashes, eligibility and the guided correction gate."""
from __future__ import annotations

import pandas as pd

from common import (
    KEYS,
    OUT,
    RUNS,
    artifact,
    load_oof,
    read_json,
    sha256_file,
    write_csv,
)

GUIDED_OOF_HASH = "ace5371adac25ec4eb5b7033b9282fc6d9d8337b152204fe2e6ba355346d4f05"
GUIDED_MAIN_HASH = "054463ea91b150e021ac59aea7f60b75a300ea3dd768ca3baf4ee5f962c715b5"
GUIDED_ARCHIVE = RUNS["guided"]["results"] / "archive/20261124T223843743600Z"


def main() -> None:
    hashes = []
    eligibility = []

    for run, spec in RUNS.items():
        raw = pd.read_csv(spec["raw"])
        table = pd.read_csv(spec["model_table"])
        oof = load_oof(run)
        sens = pd.read_csv(artifact(run, "sens_oof"))

        hashes.append({
            "run": run,
            "raw_sha256": sha256_file(spec["raw"]),
            "raw_rows": len(raw),
            "raw_columns": raw.shape[1],
            "plan_sha256": sha256_file(spec["project"] / "plan.md"),
            "agents_sha256": sha256_file(spec["project"] / "AGENTS.md"),
            "model_table_sha256": sha256_file(spec["model_table"]),
            "model_table_rows": len(table),
            "model_table_columns": table.shape[1],
            "oof_sha256": sha256_file(artifact(run, "oof")),
            "oof_rows": len(oof),
            "oof_matches": int(oof["match_id"].nunique()),
            "oof_sets": int(oof[["match_id", "set_no"]].drop_duplicates().shape[0]),
            "sensitivity_rows": len(sens),
            "sensitivity_matches": int(sens["match_id"].nunique()),
            "sensitivity_sha256": sha256_file(artifact(run, "sens_oof")),
        })

        dup_keys = int(oof.duplicated(subset=KEYS).sum())
        eligibility.append({
            "run": run,
            "raw_rows": len(raw),
            "eligible_rows": len(oof),
            "rows_removed": len(raw) - len(oof),
            "removal_reason": "First five points of each match excluded from both models",
            "matches": int(oof["match_id"].nunique()),
            "sets": int(oof[["match_id", "set_no"]].drop_duplicates().shape[0]),
            "duplicate_point_keys": dup_keys,
            "unique_point_keys": int(len(oof.drop_duplicates(subset=KEYS))),
            "sensitivity_rows": len(sens),
            "sensitivity_rows_removed": len(oof) - len(sens),
            "sensitivity_matches": int(sens["match_id"].nunique()),
            "sensitivity_excluded_match": (
                "match_18" if "match_18" not in set(sens["match_id"]) else "not match_18"
            ),
        })

    write_csv(pd.DataFrame(hashes), "input_hashes.csv")
    write_csv(pd.DataFrame(eligibility), "eligibility.csv")

    # ------------------------------------------------------------------
    # Guided correction gate: live outputs must be the corrected ones.
    # ------------------------------------------------------------------
    gate = []

    def add(check: str, expected: object, observed: object, pass_: bool, detail: str = "") -> None:
        gate.append({
            "check": check,
            "expected": str(expected),
            "observed": str(observed),
            "pass": bool(pass_),
            "detail": detail,
        })

    live_oof = sha256_file(artifact("guided", "oof"))
    live_main = sha256_file(artifact("guided", "main"))
    add("live_oof_sha256_is_corrected", GUIDED_OOF_HASH, live_oof, live_oof == GUIDED_OOF_HASH)
    add("live_main_brier_sha256_is_corrected", GUIDED_MAIN_HASH, live_main, live_main == GUIDED_MAIN_HASH)

    cv_checks = pd.read_csv(artifact("guided", "cv_checks"))
    add("guided_cv_checks_rows", 126, len(cv_checks), len(cv_checks) == 126)
    add("guided_cv_checks_all_pass", True, bool(cv_checks["pass"].all()), bool(cv_checks["pass"].all()))

    coverage = pd.read_csv(RUNS["guided"]["results"] / "cv/inner_prediction_coverage.csv")
    add("guided_inner_coverage_rows", 40, len(coverage), len(coverage) == 40)
    min_col = "min_predictions_per_point" if "min_predictions_per_point" in coverage.columns else coverage.columns[-2]
    max_col = "max_predictions_per_point" if "max_predictions_per_point" in coverage.columns else coverage.columns[-1]
    add(
        "guided_inner_coverage_exactly_one",
        "min=max=1",
        f"min={int(coverage[min_col].min())},max={int(coverage[max_col].max())}",
        bool((coverage[min_col] == 1).all() and (coverage[max_col] == 1).all()),
        f"columns {min_col}/{max_col}",
    )

    summary = read_json(artifact("guided", "cv_summary"))
    archive_summary = read_json(GUIDED_ARCHIVE / "cv/summary.json")
    add(
        "live_cv_summary_after_archive",
        "> archive generated_at_utc",
        f"{summary['generated_at_utc']} > {archive_summary['generated_at_utc']}",
        summary["generated_at_utc"] > archive_summary["generated_at_utc"],
    )

    archive_main = pd.read_csv(GUIDED_ARCHIVE / "metrics/main_brier.csv")
    archive_vals = dict(zip(archive_main["metric"], archive_main["value"]))
    live_main_vals = dict(zip(pd.read_csv(artifact("guided", "main"))["metric"], pd.read_csv(artifact("guided", "main"))["value"]))
    add(
        "archive_values_differ_from_live",
        "different",
        f"archive M0={archive_vals['Brier_M0']!r}, live M0={live_main_vals['Brier_M0']!r}",
        float(archive_vals["Brier_M0"]) != float(live_main_vals["Brier_M0"]),
        "Archive is superseded and excluded from all computations",
    )

    gate_df = pd.DataFrame(gate)
    write_csv(gate_df, "guided_correction_gate.csv")

    # Explicit exclusion record.
    exclusion = pd.DataFrame([{
        "excluded_path": str(GUIDED_ARCHIVE),
        "reason": "Superseded pre-correction guided outputs",
        "archive_oof_sha256": sha256_file(GUIDED_ARCHIVE / "predictions/oof_predictions.csv"),
        "archive_B_M0": archive_vals["Brier_M0"],
        "archive_B_M1": archive_vals["Brier_M1"],
        "archive_Delta": archive_vals["Delta"],
        "used_in_comparison": False,
    }])
    write_csv(exclusion, "guided_archive_exclusion.csv")

    print(gate_df.to_string(index=False))
    print(f"\nGate passed: {bool(gate_df['pass'].all())}")


if __name__ == "__main__":
    main()
