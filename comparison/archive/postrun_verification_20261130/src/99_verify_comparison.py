#!/usr/bin/env python3
"""Phase 10: independent verification of the comparison workspace.

Checks performed:
  1. Every source file is byte-identical to the before-manifest.
  2. The after-manifest matches the before-manifest row for row.
  3. Headline metrics are recomputed from the source OOF files, without
     using any comparison table, and compared at 1e-12.
  4. Every ``pass`` column in every comparison table is True.
  5. The guided archive is referenced only by the gate/exclusion script and
     no archive value appears in any comparison table.
  6. Re-running scripts 01-09 reproduces every output byte for byte.
  7. Every expected output file exists and is hashed into a manifest.
"""
from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from common import (
    MANIFESTS,
    OUT,
    RUNS,
    TOL,
    VERIFICATION,
    artifact,
    sha256_file,
    write_csv,
)

ARCHIVE = RUNS["guided"]["results"] / "archive/20261124T223843743600Z"
ARCHIVE_VALUES = [
    "0.2153973641475521",
    "0.21541132190406148",
    "1.3957756509391794e-05",
]

EXPECTED_OUTPUTS = [
    "input_hashes.csv",
    "eligibility.csv",
    "guided_correction_gate.csv",
    "guided_archive_exclusion.csv",
    "feature_mapping.csv",
    "predictor_lists.csv",
    "definition_checks.csv",
    "feature_value_checks.csv",
    "settings.csv",
    "fold_checks.csv",
    "tuning_checks.csv",
    "selected_c.csv",
    "fold_brier.csv",
    "appendix_per_match_brier.csv",
    "prediction_agreement.csv",
    "provenance.csv",
    "metrics_recomputed.csv",
    "metrics_summary.csv",
    "bootstrap_recomputed.csv",
    "bootstrap_checks.csv",
    "bootstrap_intervals.csv",
    "choices.csv",
    "errors.csv",
    "planning_stage_errors.csv",
    "correction_evidence.csv",
    "excel_brier_evidence.csv",
    "excel_brier_row_check.csv",
    "excel_manual_check_contents.csv",
    "manual_verification_status.csv",
    "missing_evidence.csv",
    "report.md",
    "manifests/before_manifest.csv",
    "manifests/before_manifest_meta.json",
    "manifests/after_manifest.csv",
    "manifests/after_manifest_meta.json",
]


def main() -> None:
    checks: list[dict] = []

    def add(name: str, ok: bool, detail: str) -> None:
        checks.append({"check": name, "pass": bool(ok), "detail": detail})

    # ------------------------------------------------------------------
    # 1. Source integrity against the before-manifest.
    # ------------------------------------------------------------------
    before = pd.read_csv(MANIFESTS / "before_manifest.csv")
    current_rows = []
    for project, spec in RUNS.items():
        root = spec["project"]
        for path in sorted(root.rglob("*")):
            if not path.is_file():
                continue
            if any(part in {".venv", ".git", "__pycache__", ".DS_Store"} for part in path.parts):
                continue
            current_rows.append({
                "project": project,
                "relpath": path.relative_to(root).as_posix(),
                "size_bytes": path.stat().st_size,
                "sha256": sha256_file(path),
            })
    current = pd.DataFrame(current_rows).sort_values(["project", "relpath"]).reset_index(drop=True)

    merged = before.merge(
        current,
        on=["project", "relpath"],
        how="outer",
        suffixes=("_before", "_after"),
        indicator=True,
    )
    missing = merged[merged["_merge"] == "left_only"]
    added = merged[merged["_merge"] == "right_only"]
    changed = merged[
        (merged["_merge"] == "both")
        & (
            (merged["sha256_before"] != merged["sha256_after"])
            | (merged["size_bytes_before"] != merged["size_bytes_after"])
        )
    ]
    add(
        "source_files_unchanged",
        len(missing) == 0 and len(added) == 0 and len(changed) == 0,
        f"before={len(before)} current={len(current)} missing={len(missing)} "
        f"added={len(added)} changed={len(changed)}",
    )
    write_csv(
        pd.DataFrame(
            [{"kind": "missing", **r} for r in missing.to_dict("records")]
            + [{"kind": "added", **r} for r in added.to_dict("records")]
            + [{"kind": "changed", **r} for r in changed.to_dict("records")]
        ) if (len(missing) + len(added) + len(changed)) else pd.DataFrame(
            [{"kind": "none", "detail": "all source files byte-identical"}]
        ),
        "verification/source_differences.csv",
    )

    # ------------------------------------------------------------------
    # 2. After-manifest.
    # ------------------------------------------------------------------
    subprocess.run(
        [sys.executable, "src/00_freeze_manifest.py", "--tag", "after"],
        cwd=Path(__file__).resolve().parents[1],
        check=True,
        capture_output=True,
    )
    after = pd.read_csv(MANIFESTS / "after_manifest.csv")
    same_shape = before.shape == after.shape
    same_content = same_shape and before.equals(after)
    add(
        "after_manifest_equals_before_manifest",
        bool(same_content),
        f"before={before.shape} after={after.shape}",
    )

    # ------------------------------------------------------------------
    # 3. Independent headline recomputation from source OOF files.
    # ------------------------------------------------------------------
    metric_rows = []
    summary = pd.read_csv(OUT / "metrics_summary.csv")
    for run in RUNS:
        oof = pd.read_csv(artifact(run, "oof"))
        y = oof["y"].to_numpy(dtype=float)
        p0 = oof["p_M0"].to_numpy(dtype=float)
        p1 = oof["p_M1"].to_numpy(dtype=float)
        b0 = float(np.mean((p0 - y) ** 2))
        b1 = float(np.mean((p1 - y) ** 2))
        delta = b1 - b0
        for metric, value in (("B_M0", b0), ("B_M1", b1), ("Delta", delta)):
            row = summary[(summary["run"] == run) & (summary["stage"] == "primary")].iloc[0]
            stored = float(row[f"{metric}_recomputed"])
            metric_rows.append({
                "run": run,
                "metric": metric,
                "independent_value": value,
                "stored_value": stored,
                "abs_diff": abs(value - stored),
                "pass": abs(value - stored) <= TOL,
            })
    metric_df = pd.DataFrame(metric_rows)
    write_csv(metric_df, "verification/independent_metric_recheck.csv")
    add(
        "independent_headline_recompute",
        bool(metric_df["pass"].all()),
        f"max_abs_diff={metric_df['abs_diff'].max():.3g}",
    )

    # ------------------------------------------------------------------
    # 4. Every pass column is True.
    # ------------------------------------------------------------------
    pass_failures = []
    pass_total = 0
    for path in sorted(OUT.glob("*.csv")):
        df = pd.read_csv(path)
        for col in [c for c in df.columns if c == "pass" or c.startswith("pass_")]:
            if df[col].dtype == object:
                values = df[col].astype(str).str.lower()
                bad = ~values.isin(["true", "1"])
            else:
                bad = ~df[col].astype(bool)
            pass_total += len(df)
            if bad.any():
                pass_failures.append({"file": path.name, "column": col, "n_failed": int(bad.sum())})
    write_csv(
        pd.DataFrame(pass_failures) if pass_failures else pd.DataFrame([{"file": "none", "column": "none", "n_failed": 0}]),
        "verification/pass_column_failures.csv",
    )
    add("all_pass_columns_true", len(pass_failures) == 0, f"{pass_total} pass values checked, {len(pass_failures)} failing files")

    # ------------------------------------------------------------------
    # 5. Archive exclusion.
    # ------------------------------------------------------------------
    src_dir = Path(__file__).resolve().parent
    referencing = []
    for path in sorted(src_dir.glob("*.py")):
        text = path.read_text(encoding="utf-8")
        if "archive/20261124T223843743600Z" in text:
            referencing.append(path.name)
    import common as common_module
    archive_in_registry = "archive" in "".join(
        str(v) for run in common_module.ARTIFACTS.values() for v in run.values() if v
    )
    allowed_refs = {"01_inputs_eligibility.py", "07_choices_errors.py", "09_report.py", "99_verify_comparison.py"}
    add(
        "archive_not_used_as_analysis_input",
        (not archive_in_registry) and set(referencing) <= allowed_refs,
        f"in_artifact_registry={archive_in_registry}; references only in gate, exclusion record and report text: {referencing}",
    )
    exclusion = pd.read_csv(OUT / "guided_archive_exclusion.csv")
    add(
        "archive_exclusion_record_marks_unused",
        bool((exclusion["used_in_comparison"] == False).all()),
        f"{len(exclusion)} exclusion row(s); used_in_comparison all False",
    )

    archive_hits = []
    for path in sorted(OUT.glob("*.csv")):
        text = path.read_text(encoding="utf-8")
        for value in ARCHIVE_VALUES:
            if value in text:
                archive_hits.append({"file": path.name, "value": value})
    allowed_value_files = {"guided_archive_exclusion.csv", "guided_correction_gate.csv"}
    bad_hits = [h for h in archive_hits if h["file"] not in allowed_value_files]
    add(
        "archive_values_only_in_exclusion_records",
        len(bad_hits) == 0,
        f"{len(archive_hits)} occurrences, all in exclusion record or gate detail; outside those: {len(bad_hits)}",
    )
    write_csv(
        pd.DataFrame(archive_hits) if archive_hits else pd.DataFrame([{"file": "none", "value": "none"}]),
        "verification/archive_value_hits.csv",
    )

    # ------------------------------------------------------------------
    # 6. Determinism: re-run scripts 01-09 and compare hashes.
    # ------------------------------------------------------------------
    def output_hashes() -> dict[str, str]:
        result = {}
        for path in sorted(OUT.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(OUT).as_posix()
            if rel.startswith("verification/") or rel.startswith("manifests/after_"):
                continue
            result[rel] = sha256_file(path)
        return result

    before_hashes = output_hashes()
    scripts = [
        "01_inputs_eligibility.py", "02_definitions.py", "03_cv_settings.py",
        "04_provenance.py", "05_metrics_recompute.py", "06_bootstrap_recompute.py",
        "07_choices_errors.py", "08_excel_evidence.py", "09_report.py",
    ]
    rerun_error = None
    for script in scripts:
        proc = subprocess.run(
            [sys.executable, script],
            cwd=src_dir,
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            rerun_error = f"{script}: {proc.stderr.strip().splitlines()[-1]}"
            break
    after_hashes = output_hashes()
    changed_outputs = sorted(
        set(before_hashes) ^ set(after_hashes)
        | {k for k in before_hashes if k in after_hashes and before_hashes[k] != after_hashes[k]}
    )
    add(
        "scripts_01_to_09_reproduce_outputs",
        rerun_error is None and len(changed_outputs) == 0,
        rerun_error or f"{len(before_hashes)} outputs compared, {len(changed_outputs)} changed",
    )

    # ------------------------------------------------------------------
    # 7. Output manifest and completeness.
    # ------------------------------------------------------------------
    rows = []
    missing_outputs = []
    for rel in EXPECTED_OUTPUTS:
        path = OUT / rel
        if not path.exists():
            missing_outputs.append(rel)
            continue
        rows.append({
            "path": rel,
            "size_bytes": path.stat().st_size,
            "sha256": sha256_file(path),
        })
    add(
        "all_expected_outputs_present",
        len(missing_outputs) == 0,
        f"{len(EXPECTED_OUTPUTS) - len(missing_outputs)}/{len(EXPECTED_OUTPUTS)} present; missing={missing_outputs}",
    )
    write_csv(pd.DataFrame(rows), "verification/output_manifest.csv")

    # ------------------------------------------------------------------
    check_df = pd.DataFrame(checks)
    write_csv(check_df, "verification/comparison_recheck.csv")
    print(check_df.to_string(index=False))
    print(f"\nAll verification checks pass: {bool(check_df['pass'].all())}")
    if not check_df["pass"].all():
        sys.exit(1)


if __name__ == "__main__":
    main()
