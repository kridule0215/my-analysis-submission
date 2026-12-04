#!/usr/bin/env python3
"""Phase 10: independent verification of the comparison workspace.

Order of operations (post-run verification improvements):
  1. Pre-rerun source snapshot against the preserved before-manifest.
  2. Independent headline metric recomputation from source OOF files.
  3. Strict ``pass``-column validation (explicit booleans only).
  4. Guided archive exclusion checks.
  5. Re-run scripts 01-09 and compare every output hash.
  6. Repeat the source-integrity check *after* the reruns.
  7. Regenerate the after-manifest *after* the reruns and compare it with
     the preserved before-manifest.
  8. Hash every expected comparison output.

The before-manifest is never overwritten.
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
    artifact,
    sha256_file,
    write_csv,
)

ARCHIVE_VALUES = [
    "0.2153973641475521",
    "0.21541132190406148",
    "1.3957756509391794e-05",
]
EXCLUDE_PARTS = {".venv", ".git", "__pycache__", ".DS_Store"}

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


def scan_sources() -> pd.DataFrame:
    rows = []
    for project, spec in RUNS.items():
        root = spec["project"]
        for path in sorted(root.rglob("*")):
            if not path.is_file():
                continue
            if any(part in EXCLUDE_PARTS for part in path.parts):
                continue
            rows.append({
                "project": project,
                "relpath": path.relative_to(root).as_posix(),
                "size_bytes": path.stat().st_size,
                "sha256": sha256_file(path),
            })
    return pd.DataFrame(rows).sort_values(["project", "relpath"]).reset_index(drop=True)


def diff_sources(before: pd.DataFrame, current: pd.DataFrame) -> tuple[pd.DataFrame, str]:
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
    per_project = current.groupby("project").size().to_dict()
    detail = (
        f"before={len(before)} current={len(current)} "
        f"missing={len(missing)} added={len(added)} changed={len(changed)}; "
        f"per project: {per_project}"
    )
    rows = (
        [{"kind": "missing", **r} for r in missing.to_dict("records")]
        + [{"kind": "added", **r} for r in added.to_dict("records")]
        + [{"kind": "changed", **r} for r in changed.to_dict("records")]
    )
    return pd.DataFrame(rows), detail


def main() -> None:
    checks: list[dict] = []

    def add(name: str, ok: bool, detail: str) -> None:
        checks.append({"check": name, "pass": bool(ok), "detail": detail})

    before = pd.read_csv(MANIFESTS / "before_manifest.csv")

    # ------------------------------------------------------------------
    # 1. Pre-rerun source snapshot.
    # ------------------------------------------------------------------
    pre_diff, pre_detail = diff_sources(before, scan_sources())
    add("source_files_unchanged_before_reruns", len(pre_diff) == 0, pre_detail)

    # ------------------------------------------------------------------
    # 2. Independent headline recomputation from source OOF files.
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
    # 3. Strict pass-column validation.
    #    Only explicit boolean representations are accepted. Missing,
    #    empty or unrecognised values are rejected, never coerced to True.
    # ------------------------------------------------------------------
    true_tokens = {"true", "1", "1.0"}
    false_tokens = {"false", "0", "0.0"}
    pass_failures = []
    pass_values = 0
    not_true_total = 0
    unrecognised_total = 0
    for path in sorted(OUT.glob("*.csv")):
        df = pd.read_csv(path, dtype=str, keep_default_na=False)
        pass_cols = [c for c in df.columns if c == "pass" or c.startswith("pass_")]
        for col in pass_cols:
            raw = df[col].astype(str).str.strip()
            lowered = raw.str.lower()
            recognised = lowered.isin(true_tokens | false_tokens)
            is_true = lowered.isin(true_tokens)
            not_true = ~is_true
            unrecognised = ~recognised
            pass_values += len(df)
            not_true_total += int(not_true.sum())
            unrecognised_total += int(unrecognised.sum())
            if not_true.any():
                pass_failures.append({
                    "file": path.name,
                    "column": col,
                    "n_not_true": int(not_true.sum()),
                    "n_unrecognised": int(unrecognised.sum()),
                    "examples": "; ".join(raw[not_true].head(3).tolist()),
                })
    write_csv(
        pd.DataFrame(pass_failures) if pass_failures
        else pd.DataFrame([{"file": "none", "column": "none", "n_not_true": 0, "n_unrecognised": 0, "examples": ""}]),
        "verification/pass_column_failures.csv",
    )
    add(
        "all_pass_columns_explicitly_true",
        len(pass_failures) == 0 and pass_values > 0,
        f"{pass_values} pass values checked; {not_true_total} not true; "
        f"{unrecognised_total} missing/unrecognised; {len(pass_failures)} failing file-column pairs",
    )

    # ------------------------------------------------------------------
    # 4. Guided archive exclusion.
    # ------------------------------------------------------------------
    src_dir = Path(__file__).resolve().parent
    referencing = []
    for path in sorted(src_dir.glob("*.py")):
        if "archive/20261124T223843743600Z" in path.read_text(encoding="utf-8"):
            referencing.append(path.name)
    import common as common_module
    archive_in_registry = "archive" in "".join(
        str(v) for run in common_module.ARTIFACTS.values() for v in run.values() if v
    )
    allowed_refs = {
        "01_inputs_eligibility.py", "07_choices_errors.py",
        "09_report.py", "99_verify_comparison.py",
    }
    add(
        "archive_not_used_as_analysis_input",
        (not archive_in_registry) and set(referencing) <= allowed_refs,
        f"in_artifact_registry={archive_in_registry}; references: {referencing}",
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
        f"{len(archive_hits)} occurrences; outside exclusion/gate: {len(bad_hits)}",
    )
    write_csv(
        pd.DataFrame(archive_hits) if archive_hits
        else pd.DataFrame([{"file": "none", "value": "none"}]),
        "verification/archive_value_hits.csv",
    )

    # ------------------------------------------------------------------
    # 5. Determinism: re-run scripts 01-09 and compare output hashes.
    # ------------------------------------------------------------------
    def output_hashes() -> dict[str, str]:
        result = {}
        for path in sorted(OUT.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(OUT).as_posix()
            if rel.startswith("verification/") or rel.startswith("manifests/after_"):
                continue
            if any(part.startswith(".") or part == "__pycache__" for part in Path(rel).parts):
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
    # 6. Repeat source integrity after the reruns.
    # ------------------------------------------------------------------
    post_diff, post_detail = diff_sources(before, scan_sources())
    add("source_files_unchanged_after_reruns", len(post_diff) == 0, post_detail)
    write_csv(
        post_diff if len(post_diff)
        else pd.DataFrame([{"kind": "none", "detail": "all source files byte-identical"}]),
        "verification/source_differences.csv",
    )

    # ------------------------------------------------------------------
    # 7. Regenerate the after-manifest after the reruns and compare.
    #    The before-manifest is not touched.
    # ------------------------------------------------------------------
    before_manifest_hash = sha256_file(MANIFESTS / "before_manifest.csv")
    subprocess.run(
        [sys.executable, "src/00_freeze_manifest.py", "--tag", "after"],
        cwd=Path(__file__).resolve().parents[1],
        check=True,
        capture_output=True,
    )
    after = pd.read_csv(MANIFESTS / "after_manifest.csv")
    add(
        "after_manifest_regenerated_after_reruns_and_equals_before",
        before.shape == after.shape and before.equals(after),
        f"before={before.shape} after={after.shape}; before-manifest unchanged="
        f"{sha256_file(MANIFESTS / 'before_manifest.csv') == before_manifest_hash}",
    )

    # ------------------------------------------------------------------
    # 8. Output manifest and completeness.
    # ------------------------------------------------------------------
    rows = []
    missing_outputs = []
    for rel in EXPECTED_OUTPUTS:
        path = OUT / rel
        if not path.exists():
            missing_outputs.append(rel)
            continue
        rows.append({"path": rel, "size_bytes": path.stat().st_size, "sha256": sha256_file(path)})
    add(
        "all_expected_outputs_present",
        len(missing_outputs) == 0,
        f"{len(EXPECTED_OUTPUTS) - len(missing_outputs)}/{len(EXPECTED_OUTPUTS)} present; "
        f"missing={missing_outputs}",
    )
    write_csv(pd.DataFrame(rows), "verification/output_manifest.csv")

    check_df = pd.DataFrame(checks)
    write_csv(check_df, "verification/comparison_recheck.csv")
    print(check_df.to_string(index=False))
    print(f"\nAll verification checks pass: {bool(check_df['pass'].all())}")
    if not check_df["pass"].all():
        sys.exit(1)


if __name__ == "__main__":
    main()
