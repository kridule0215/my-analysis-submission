#!/usr/bin/env python3
"""Read-only assembly checks for the submission layout.

This script is new for the submission. It does not re-run the analysis and it
does not write into ``results/comparison`` outside its own ``assembly/`` folder.

Checks:
  1. every file listed in ``manifests/assembly_manifest.csv`` still matches its
     recorded SHA-256, and no file on disk is missing from the manifest;
  2. all four run roots resolve, and the three raw copies are identical;
  3. the core comparison outputs are present;
  4. the historical before/after manifests are intact and equal to each other;
  5. no Python source contains an absolute home-directory path;
  6. absolute paths appear only in the six documented saved CSVs.

Usage: 98_verify_assembly.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

from common import BASE, COMP, OUT, RUNS, sha256_file

MANIFEST = BASE / "manifests" / "assembly_manifest.csv"
ASSEMBLY_DIR = OUT / "verification" / "assembly"

CORE_OUTPUTS = [
    "eligibility.csv",
    "metrics_summary.csv",
    "metrics_recomputed.csv",
    "bootstrap_intervals.csv",
    "bootstrap_checks.csv",
    "prediction_agreement.csv",
    "settings.csv",
    "selected_c.csv",
    "errors.csv",
    "report.md",
]

EXPECTED_ABSOLUTE_PATH_FILES = {
    "provenance.csv",
    "guided_archive_exclusion.csv",
    "manual_verification_status.csv",
    "excel_brier_evidence.csv",
    "bootstrap_intervals.csv",
    "metrics_recomputed.csv",
}

RAW_SHA256 = "534318d27751adc1579d420c7fe30dbce878151fa9d53620872a56ee870379b0"


def main() -> None:
    checks: list[dict] = []

    def add(name: str, ok: bool, detail: str) -> None:
        checks.append({"check": name, "pass": bool(ok), "detail": detail})

    # 1. Manifest integrity.
    if not MANIFEST.exists():
        add("assembly_manifest_present", False, f"missing: {MANIFEST}")
    else:
        manifest = pd.read_csv(MANIFEST)
        listed = {r.dest: r.sha256 for r in manifest.itertuples()}
        on_disk = set()
        for p in COMP.parent.rglob("*"):
            if not p.is_file():
                continue
            rel = p.relative_to(COMP.parent).as_posix()
            if "__pycache__" in rel or rel.endswith(".pyc") or rel.endswith(".DS_Store"):
                continue
            if rel == "manifests/assembly_manifest.csv":
                continue  # cannot list its own hash
            on_disk.add(rel)
        # The manifest does not cover its own verification output.
        own_prefix = (ASSEMBLY_DIR.relative_to(COMP.parent)).as_posix() + "/"
        on_disk = {p for p in on_disk if not p.startswith(own_prefix)}
        missing = sorted(set(listed) - on_disk)
        unlisted = sorted(on_disk - set(listed))
        mismatched = [
            dest for dest, digest in listed.items()
            if dest in on_disk and sha256_file(COMP.parent / dest) != digest
        ]
        add(
            "assembly_manifest_matches_disk",
            not missing and not unlisted and not mismatched,
            f"{len(listed)} listed; missing={len(missing)} unlisted={len(unlisted)} "
            f"hash_mismatch={len(mismatched)}"
            + (f"; first unlisted={unlisted[:3]}" if unlisted else "")
            + (f"; first mismatch={mismatched[:3]}" if mismatched else ""),
        )

    # 2. Run roots and raw identity.
    roots_ok = True
    details = []
    for name, spec in RUNS.items():
        ok = all(Path(spec[k]).exists() for k in ("project", "results", "model_table", "raw"))
        roots_ok &= ok
        details.append(f"{name}={ok}")
    add("run_roots_resolve", roots_ok, "; ".join(details))

    raw_hashes = {name: sha256_file(Path(spec["raw"])) for name, spec in RUNS.items()}
    add(
        "raw_copies_identical_and_unmodified",
        len(set(raw_hashes.values())) == 1 and next(iter(raw_hashes.values())) == RAW_SHA256,
        "; ".join(f"{k}={v[:12]}" for k, v in raw_hashes.items()),
    )

    # 3. Core outputs.
    missing_outputs = [rel for rel in CORE_OUTPUTS if not (OUT / rel).exists()]
    add(
        "core_comparison_outputs_present",
        not missing_outputs,
        f"{len(CORE_OUTPUTS) - len(missing_outputs)}/{len(CORE_OUTPUTS)} present"
        + (f"; missing={missing_outputs}" if missing_outputs else ""),
    )

    # 4. Historical manifests intact.
    before = OUT / "manifests" / "before_manifest.csv"
    after = OUT / "manifests" / "after_manifest.csv"
    if before.exists() and after.exists():
        b = pd.read_csv(before)
        a = pd.read_csv(after)
        add(
            "historical_manifests_intact_and_equal",
            len(b) == 265 and len(a) == 265 and b.equals(a),
            f"before={len(b)} after={len(a)} equal={b.equals(a)}",
        )
    else:
        add("historical_manifests_intact_and_equal", False, "manifest files missing")

    # 5. No absolute paths in code.
    needle = "/" + "Users" + "/"
    offenders = []
    for pattern in ("comparison/src/*.py", "executions/*/src/*.py"):
        for path in sorted(COMP.parent.glob(pattern)):
            if needle in path.read_text(encoding="utf-8", errors="replace"):
                offenders.append(str(path.relative_to(COMP.parent)))
    add("no_absolute_paths_in_python_source", not offenders, f"offenders={offenders}")

    # 6. Absolute paths only in the documented saved CSVs.
    hits = sorted(
        p.name for p in OUT.glob("*.csv")
        if needle in p.read_text(encoding="utf-8", errors="replace")
    )
    add(
        "absolute_paths_only_in_documented_outputs",
        set(hits) == EXPECTED_ABSOLUTE_PATH_FILES,
        f"{len(hits)} file(s): {hits}",
    )

    df = pd.DataFrame(checks)
    ASSEMBLY_DIR.mkdir(parents=True, exist_ok=True)
    df.to_csv(ASSEMBLY_DIR / "assembly_checks.csv", index=False)
    print(df.to_string(index=False))
    print(f"\nAll assembly checks pass: {bool(df['pass'].all())}")
    if not df["pass"].all():
        sys.exit(1)


if __name__ == "__main__":
    main()
