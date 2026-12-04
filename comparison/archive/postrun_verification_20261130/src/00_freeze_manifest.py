#!/usr/bin/env python3
"""Freeze a SHA-256 manifest of the three source projects.

Usage: 00_freeze_manifest.py --tag before|after

Excludes virtual environments, git internals, bytecode caches and Finder
metadata. Writes only inside the comparison workspace.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone

import pandas as pd

from common import MANIFESTS, OUT, RUNS, sha256_file

EXCLUDE_PARTS = {".venv", ".git", "__pycache__", ".DS_Store"}


def collect(project_name: str, root) -> list[dict]:
    rows = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in EXCLUDE_PARTS for part in path.parts):
            continue
        rel = path.relative_to(root).as_posix()
        stat = path.stat()
        rows.append({
            "project": project_name,
            "relpath": rel,
            "size_bytes": stat.st_size,
            "mtime_ns": stat.st_mtime_ns,
            "sha256": sha256_file(path),
        })
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", choices=["before", "after"], required=True)
    args = ap.parse_args()

    MANIFESTS.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    for name, spec in RUNS.items():
        rows.extend(collect(name, spec["project"]))

    df = pd.DataFrame(rows).sort_values(["project", "relpath"]).reset_index(drop=True)
    path = MANIFESTS / f"{args.tag}_manifest.csv"
    df.to_csv(path, index=False)

    meta = {
        "tag": args.tag,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "projects": list(RUNS),
        "files": int(len(df)),
        "files_by_project": df.groupby("project").size().to_dict(),
        "excluded": sorted(EXCLUDE_PARTS),
        "manifest_path": str(path.relative_to(OUT.parent.parent)),
    }
    (MANIFESTS / f"{args.tag}_manifest_meta.json").write_text(
        __import__("json").dumps(meta, indent=2), encoding="utf-8"
    )
    print(df.groupby("project").size().to_string())
    print(f"Wrote {path} ({len(df)} files)")


if __name__ == "__main__":
    main()
