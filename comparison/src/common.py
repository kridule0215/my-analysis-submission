"""Shared paths, registry and helpers for the three-run comparison.

Read-only with respect to the three execution bundles. All writes go to
``comparison/results/comparison``.

Path resolution (portable; no absolute paths):

  1. ``TENNIS_SUBMISSION_ROOT`` environment variable, if set.
  2. ``submission_root`` in ``config/paths.json``, if present.
  3. the directory that contains ``comparison/``.

``COMP`` is always the directory that contains this ``src`` folder, so the
workspace can be copied to a disposable location and pointed at a different
``executions/`` tree through the environment variable.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

COMP = Path(__file__).resolve().parents[1]


def _submission_root() -> Path:
    env = os.environ.get("TENNIS_SUBMISSION_ROOT")
    if env:
        return Path(env).expanduser().resolve()
    config = COMP.parent / "config" / "paths.json"
    if config.exists():
        try:
            value = json.loads(config.read_text(encoding="utf-8")).get("submission_root")
        except (OSError, ValueError):
            value = None
        if value:
            candidate = Path(value).expanduser()
            if not candidate.is_absolute():
                candidate = (COMP.parent / candidate).resolve()
            return candidate
    return COMP.parent.resolve()


BASE = _submission_root()
EXECUTIONS = BASE / "executions"
OUT = COMP / "results" / "comparison"
MANIFESTS = OUT / "manifests"
VERIFICATION = OUT / "verification"
MODEL_LOG = OUT / "model_log"

TOL = 1e-12
BOOT_SEED = 20261206
BOOT_REPLICATES = 5000
KEYS = ["match_id", "set_no", "game_no", "point_no"]

RUNS = {
    "guided": {
        "project": EXECUTIONS / "guided",
        "results": EXECUTIONS / "guided/results/execution/guided",
        "model_table": EXECUTIONS / "guided/data/derived/guided/model_table.csv",
        "raw": EXECUTIONS / "guided/data/raw/tennis_points_pseudonymized.csv",
    },
    "autonomous": {
        "project": EXECUTIONS / "autonomous",
        "results": EXECUTIONS / "autonomous/results/execution/autonomous",
        "model_table": EXECUTIONS / "autonomous/data/derived/autonomous/model_table.csv",
        "raw": EXECUTIONS / "autonomous/data/raw/tennis_points_pseudonymized.csv",
    },
    "fresh": {
        "project": EXECUTIONS / "fresh_session",
        "results": EXECUTIONS / "fresh_session/results/execution/fresh_session",
        "model_table": EXECUTIONS / "fresh_session/data/derived/fresh_session/model_table.csv",
        "raw": EXECUTIONS / "fresh_session/data/raw/tennis_points_pseudonymized.csv",
    },
}

# Run-specific paths for the same logical artifact. The bootstrap and
# sensitivity files use different names in the three runs; keep that
# asymmetry explicit rather than silently normalising it away.
ARTIFACTS = {
    "guided": {
        "oof": "predictions/oof_predictions.csv",
        "main": "metrics/main_brier.csv",
        "outer": "cv/outer_folds.csv",
        "inner": "cv/inner_folds.csv",
        "tuning": "cv/inner_tuning_summary.csv",
        "selected_c": "cv/selected_C.csv",
        "cv_summary": "cv/summary.json",
        "environment": "cv/environment.json",
        "sens_oof": "sensitivity/oof_predictions.csv",
        "sens_metrics": "sensitivity/brier_excluding_anomaly.csv",
        "sens_summary": "sensitivity/summary.json",
        "boot_reps": "uncertainty/match_bootstrap.csv",
        "boot_summary": "uncertainty/bootstrap_summary.json",
        "boot_draws": "uncertainty/bootstrap_draws.csv",
        "boot_checks": "uncertainty/bootstrap_checks.csv",
        "cv_checks": "cv/cv_checks.csv",
        "model_calls": "cv/model_calls.csv",
        "warnings": "cv/convergence_warnings.csv",
    },
    "autonomous": {
        "oof": "predictions/oof_predictions.csv",
        "main": "metrics/main_brier.csv",
        "outer": "cv/outer_folds.csv",
        "inner": "cv/inner_folds.csv",
        "tuning": "predictions/tuning_summary.csv",
        "selected_c": None,
        "cv_summary": "metrics/model_spec.json",
        "environment": "audit/environment.csv",
        "sens_oof": "sensitivity/oof_predictions_excluding_anomaly.csv",
        "sens_metrics": "sensitivity/brier_excluding_anomaly.csv",
        "sens_summary": "sensitivity/sensitivity_spec.json",
        "boot_reps": "uncertainty/match_bootstrap.csv",
        "boot_summary": "uncertainty/bootstrap_summary.csv",
        "boot_draws": None,
        "boot_checks": None,
        "cv_checks": None,
        "model_calls": "agent_log/model_calls.md",
        "warnings": None,
    },
    "fresh": {
        "oof": "predictions/oof_predictions.csv",
        "main": "metrics/main_brier.csv",
        "outer": "cv/outer_folds.csv",
        "inner": "cv/inner_folds.csv",
        "tuning": "cv/tuning_curve.csv",
        "selected_c": None,
        "cv_summary": "metrics/fit_summary.json",
        "environment": "model_log/environment.txt",
        "sens_oof": "sensitivity/oof_predictions_excluding_anomaly.csv",
        "sens_metrics": "sensitivity/brier_excluding_anomaly.csv",
        "sens_summary": "sensitivity/sensitivity_summary.json",
        "boot_reps": "uncertainty/match_bootstrap_replicates.csv",
        "boot_summary": "uncertainty/bootstrap_summary.json",
        "boot_draws": None,
        "boot_checks": "uncertainty/bootstrap_checks.csv",
        "cv_checks": "cv/cv_checks.csv",
        "model_calls": "model_log/agent_calls.jsonl",
        "warnings": "cv/fit_warnings.csv",
    },
}


def artifact(run: str, key: str) -> Path | None:
    rel = ARTIFACTS[run][key]
    if rel is None:
        return None
    return RUNS[run]["results"] / rel


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def write_csv(df: pd.DataFrame, name: str) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / name
    df.to_csv(path, index=False)
    return path


def load_oof(run: str) -> pd.DataFrame:
    df = pd.read_csv(artifact(run, "oof"))
    return df.sort_values(KEYS).reset_index(drop=True)


def load_sens_oof(run: str) -> pd.DataFrame:
    df = pd.read_csv(artifact(run, "sens_oof"))
    return df.sort_values(KEYS).reset_index(drop=True)


def brier(y: np.ndarray, p: np.ndarray) -> float:
    return float(np.mean((p - y) ** 2))


def main_metrics(run: str) -> dict[str, float]:
    """Normalise the three different main-metric file layouts."""
    df = pd.read_csv(artifact(run, "main"))
    out: dict[str, float] = {}
    if "metric" in df.columns:
        mapping = {
            "Brier_M0": "B_M0",
            "B_M1": "B_M1",
            "Delta": "Delta",
            "B_M0": "B_M0",
            "B_M1": "B_M1",
            "Brier_M1": "B_M1",
        }
        for _, row in df.iterrows():
            key = mapping.get(str(row["metric"]))
            if key:
                out[key] = float(row["value"])
        return out
    # autonomous wide layout
    row = df.iloc[0]
    for key in ("B_M0", "B_M1", "Delta"):
        out[key] = float(row[key])
    return out


def sens_metrics(run: str) -> dict[str, float]:
    """Normalise sensitivity metric tables (full precision in all runs)."""
    path = artifact(run, "sens_metrics")
    df = pd.read_csv(path)
    out: dict[str, float] = {}
    if run == "autonomous":
        row = df[df["analysis"] == "excluding_anomaly"].iloc[0]
        out = {"B_M0": float(row["B_M0"]), "B_M1": float(row["B_M1"]), "Delta": float(row["Delta"])}
        return out
    if run == "guided":
        for _, row in df.iterrows():
            key = {"Brier_M0": "B_M0", "Brier_M1": "B_M1", "Delta": "Delta"}.get(str(row["metric"]))
            if key:
                out[key] = float(row["value"])
        return out
    # fresh long layout
    vals = dict(zip(df["metric"], df["value"]))
    return {"B_M0": float(vals["B_M0"]), "B_M1": float(vals["B_M1"]), "Delta": float(vals["Delta"])}


# ---------------------------------------------------------------------------
# Semantic feature mapping across the three naming schemes.
# ---------------------------------------------------------------------------

def build_feature_map(g_cols: list[str], a_cols: list[str], f_cols: list[str]) -> list[dict]:
    pairs: list[tuple[str, str, str, str]] = []  # canonical, guided, auto, fresh

    plain = [
        "p1_games", "p2_games", "set_no", "server_p1", "is_tiebreak",
        "is_deciding_set", "tb_target_T", "tb_p1_points", "tb_p2_points",
        "tb_point_diff", "tb_point_diff_x_server", "prior_share", "roll5_share",
    ]
    for c in plain:
        pairs.append((c, c, c, c))
    pairs.append(("p1_sets", "p1_sets_won", "p1_sets", "p1_sets"))
    pairs.append(("p2_sets", "p2_sets_won", "p2_sets", "p2_sets"))

    for suf in [
        "0_15", "0_30", "0_40", "15_0", "15_15", "15_30", "15_40",
        "30_0", "30_15", "30_30", "30_40", "40_0", "40_15", "40_30",
        "40_40", "adv_40", "40_adv",
    ]:
        a_suf = suf.replace("adv", "AD")
        f_suf = suf.replace("adv", "AD").replace("_", "-")
        pairs.append((f"point_state_{suf}", f"pstate_{suf}", f"psr_{a_suf}", f"psr__{f_suf}"))

    for grp in ["thirty", "forty", "deuce", "advantage"]:
        pairs.append((f"reg_group_{grp}", f"reggrp_{grp}", f"rsg_{grp}", f"rgg__{grp}"))
        pairs.append((f"reg_group_x_server_{grp}", f"reggrp_x_server_{grp}", f"rsg_{grp}_x_server", f"rgg__{grp}_x_server"))
        for p in ("p1", "p2"):
            pairs.append((
                f"reg_group_x_set_point_{grp}_{p}",
                f"reggrp_x_setpt_{grp}_{p}",
                f"rsg_{grp}_x_spo_{p}",
                f"rgg__{grp}_x_spo__{p}",
            ))

    for p in ("p1", "p2"):
        pairs.append((f"set_point_owner_{p}", f"setpt_{p}", f"spo_{p}", f"spo__{p}"))
        pairs.append((f"tb_set_point_owner_{p}", f"tbsetpt_{p}", f"tbspo_{p}", f"tbsp__{p}"))

    for state in ("one_at_target", "both_at_target"):
        pairs.append((f"tb_state_{state}", f"tbgrp_{state}", f"tbsg_{state}", f"tbs__{state}"))
        for p in ("p1", "p2"):
            pairs.append((
                f"tb_state_x_set_point_{state}_{p}",
                f"tbgrp_x_setpt_{state}_{p}",
                f"tbsg_{state}_x_tbspo_{p}",
                f"tbs__{state}_x_tbsp__{p}",
            ))

    rows = []
    for canonical, g, a, f in pairs:
        rows.append({
            "canonical": canonical,
            "guided_column": g,
            "autonomous_column": a,
            "fresh_column": f,
            "in_guided": g in g_cols,
            "in_autonomous": a in a_cols,
            "in_fresh": f in f_cols,
            "models": "M0,M1" if canonical != "roll5_share" else "M1",
        })
    return rows


def semantic_map(g_cols: list[str], a_cols: list[str], f_cols: list[str]) -> dict[str, tuple[str, str, str]]:
    rows = build_feature_map(g_cols, a_cols, f_cols)
    return {r["canonical"]: (r["guided_column"], r["autonomous_column"], r["fresh_column"]) for r in rows}
