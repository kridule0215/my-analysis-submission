#!/usr/bin/env python3
"""Guided sensitivity analysis: exclude match_18 and refit with preserved folds.

Reads the current guided model table, predictor lists and saved outer/inner fold
assignments. The whole anomalous match is excluded; fold assignments for all
remaining points are preserved, never regenerated. M0/M1 are refitted and C is
retuned using the corrected inner-CV logic. No bootstrap or other stage is run.
"""

from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import json
import platform
import subprocess
import sys
import warnings
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import scipy
import sklearn
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
EXCLUDED_MATCH = "match_18"
C_GRID = [0.01, 0.1, 1.0, 10.0]
N_OUTER = 5
N_INNER = 3
MAX_ITER = 1000
TIE_TOL = 1e-12
IDENTIFIERS = ["source_line", "match_id", "set_no", "game_no", "point_no"]
RECALC_SCRIPT = (
    ROOT / "results" / "execution" / "verification" / "tennis_cv_correction"
    / "review_evidence" / "recalculate_brier.py"
)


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
    if isinstance(value, (list, tuple, set)):
        return [jsonable(v) for v in value]
    return value


def brier(pred: np.ndarray, y: np.ndarray) -> float:
    return float(np.mean((np.asarray(pred, dtype=float) - np.asarray(y, dtype=float)) ** 2))


def fit_one(
    X_train: np.ndarray,
    y_train: np.ndarray,
    X_predict: np.ndarray,
    C: float,
    context: dict,
    call_rows: list,
    warning_rows: list,
) -> np.ndarray:
    """Copy of the corrected fitting logic: scaler and estimator trained locally."""
    model = make_pipeline(
        StandardScaler(),
        LogisticRegression(
            C=C,
            l1_ratio=0.0,
            solver="lbfgs",
            max_iter=MAX_ITER,
            random_state=None,
        ),
    )
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        model.fit(X_train, y_train)
        proba = model.predict_proba(X_predict)[:, 1]
    n_iter = int(np.max(np.atleast_1d(model.named_steps["logisticregression"].n_iter_)))
    n_convergence = sum(1 for w in caught if w.category.__name__ == "ConvergenceWarning")
    call_rows.append({
        **context,
        "model_name": "sklearn.linear_model.LogisticRegression",
        "sklearn_version": sklearn.__version__,
        "solver": "lbfgs",
        "penalty": "default with l1_ratio=0.0 (equivalent L2)",
        "max_iter": MAX_ITER,
        "C": C,
        "n_train": int(len(y_train)),
        "n_predict": int(len(X_predict)),
        "n_iter": n_iter,
        "convergence_warning_count": n_convergence,
        "probability_min": float(np.min(proba)),
        "probability_max": float(np.max(proba)),
    })
    for item in caught:
        warning_rows.append({
            **context,
            "category": item.category.__name__,
            "message": str(item.message),
        })
    return proba


def main() -> None:
    parser = argparse.ArgumentParser(description="Guided sensitivity analysis excluding match_18.")
    parser.add_argument("--run-id", required=True, help="Run identifier, e.g. guided.")
    args = parser.parse_args()
    run_id = args.run_id

    model_table_path = ROOT / "data" / "derived" / run_id / "model_table.csv"
    predictor_path = ROOT / "results" / "execution" / run_id / "features" / "predictor_lists.json"
    cv_dir = ROOT / "results" / "execution" / run_id / "cv"
    metrics_dir = ROOT / "results" / "execution" / run_id / "metrics"
    out_dir = ROOT / "results" / "execution" / run_id / "sensitivity"

    output_names = [
        "row_counts.csv", "excluded_match_evidence.md", "outer_folds_preserved.csv",
        "inner_folds_preserved.csv", "inner_tuning_summary.csv",
        "inner_prediction_coverage.csv", "selected_C.csv", "model_calls.csv",
        "convergence_warnings.csv", "oof_predictions.csv", "per_fold_brier.csv",
        "per_match_brier.csv", "brier_excluding_anomaly.csv", "comparison_with_main.csv",
        "independent_brier.csv", "independent_brier_summary.json",
        "sensitivity_checks.csv", "summary.json", "README.md", "model_call_log.md",
        "fold_usability_failure.json",
    ]
    preexisting = [str((out_dir / name).relative_to(ROOT)) for name in output_names if (out_dir / name).exists()]
    if preexisting:
        raise SystemExit("Refusing to overwrite existing sensitivity outputs: " + ", ".join(preexisting))

    df = pd.read_csv(model_table_path)
    predictor_lists = json.loads(predictor_path.read_text(encoding="utf-8"))
    M0 = list(predictor_lists["M0"])
    M1 = list(predictor_lists["M1"])
    outer_saved = pd.read_csv(cv_dir / "outer_folds.csv")
    inner_saved = pd.read_csv(cv_dir / "inner_folds.csv")

    audit_dir = ROOT / "results" / "execution" / run_id / "audit"
    with (audit_dir / "cumulative_count_summary.csv").open(newline="", encoding="utf-8") as handle:
        audit_summary = next(csv.DictReader(handle))
    affected_matches = ast.literal_eval(audit_summary["affected_match_codes"])
    audit_by_match = pd.read_csv(audit_dir / "cumulative_count_by_match.csv")
    mismatch_matches = audit_by_match.loc[
        audit_by_match["total_mismatch_cells"] > 0, "match_id"
    ].unique().tolist()

    checks: list[dict] = []

    def add_check(name: str, expected: object, observed: object, detail: str = "") -> None:
        checks.append({
            "check": name,
            "expected": str(expected),
            "observed": str(observed),
            "pass": bool(expected == observed),
            "detail": detail,
        })

    rows_before = len(df)
    has_excluded = bool((df["match_id"] == EXCLUDED_MATCH).any())
    add_check("expected_input_rows", 7129, rows_before)
    add_check("M0_predictor_count", 57, len(M0))
    add_check("M1_predictor_count", 58, len(M1))
    add_check("M1_exact_M0_plus_roll5", True, M1 == M0 + ["roll5_share"])
    add_check("predictors_present_in_table", 0, len([c for c in M1 if c not in df.columns]))
    add_check("predictor_missing_cells", 0, int(df[M1].isna().sum().sum()))
    add_check("target_binary", True, bool(set(np.unique(df["y_set_p1"])).issubset({0, 1})))
    add_check("audit_affected_match_is_match_18", [EXCLUDED_MATCH], affected_matches)
    add_check("audit_distinct_affected_rows", 21, int(audit_summary["distinct_affected_rows"]))
    add_check("audit_local_count_matches_external", True,
              audit_summary["external_check_matches_local_count"].strip().lower() == "true")
    add_check("audit_only_match_18_has_mismatch_cells", [EXCLUDED_MATCH], mismatch_matches)
    if affected_matches != [EXCLUDED_MATCH] or mismatch_matches != [EXCLUDED_MATCH]:
        print("STOP: audit evidence does not uniquely identify match_18; no exclusion was applied.")
        raise SystemExit(5)
    add_check("verified_anomaly_match_present", True, has_excluded)
    if not has_excluded:
        print(f"STOP: {EXCLUDED_MATCH} is absent from the model table; no substitute match was used.")
        raise SystemExit(3)

    table_keys = list(df[IDENTIFIERS].apply(tuple, axis=1))
    add_check("model_table_point_keys_unique", len(table_keys), len(set(table_keys)))
    outer_keys = list(outer_saved[IDENTIFIERS].apply(tuple, axis=1))
    add_check("saved_outer_keys_unique", len(outer_keys), len(set(outer_keys)))
    add_check("saved_outer_covers_model_table", True, set(outer_keys) == set(table_keys))
    outer_y_map = dict(zip(outer_keys, outer_saved["y"].tolist()))
    y_mismatch = sum(
        1 for key, target in zip(table_keys, df["y_set_p1"]) if outer_y_map.get(key) != target
    )
    add_check("saved_outer_y_matches_model_table", 0, y_mismatch)

    inner_context_keys = list(inner_saved[IDENTIFIERS + ["outer_fold"]].apply(tuple, axis=1))
    add_check("saved_inner_context_keys_unique", len(inner_context_keys), len(set(inner_context_keys)))
    contexts_per_point = inner_saved.groupby(IDENTIFIERS).size()
    add_check("saved_inner_contexts_per_point_all_four", True,
              bool(set(contexts_per_point.unique().tolist()) == {N_OUTER - 1}),
              "A point is an outer-training point in four of five outer folds.")

    excluded_mask = df["match_id"] == EXCLUDED_MATCH
    n_excluded_points = int(excluded_mask.sum())
    n_excluded_matches = int(df.loc[excluded_mask, "match_id"].nunique())
    df_s = df.loc[~excluded_mask].reset_index(drop=True)
    rows_after = len(df_s)
    print(
        f"Rows before sensitivity exclusion: {rows_before}; after: {rows_after}; "
        f"reason: exclude the entire verified anomaly match {EXCLUDED_MATCH} "
        f"({n_excluded_points} eligible rows, {n_excluded_matches} match), not only its 21 inconsistent rows."
    )
    add_check("exclusion_removes_entire_match", n_excluded_matches, 1)
    add_check("remaining_rows_arithmetic", rows_before - n_excluded_points, rows_after)
    add_check("remaining_match_count", 30, int(df_s["match_id"].nunique()))

    outer_remaining = outer_saved.loc[outer_saved["match_id"] != EXCLUDED_MATCH].copy()
    inner_remaining = inner_saved.loc[inner_saved["match_id"] != EXCLUDED_MATCH].copy()
    add_check("excluded_match_absent_from_saved_outer", 0,
              int((outer_remaining["match_id"] == EXCLUDED_MATCH).sum()))
    add_check("excluded_match_absent_from_saved_inner", 0,
              int((inner_remaining["match_id"] == EXCLUDED_MATCH).sum()))

    remaining_keys = list(df_s[IDENTIFIERS].apply(tuple, axis=1))
    add_check("saved_outer_remaining_coverage", True,
              set(outer_remaining[IDENTIFIERS].apply(tuple, axis=1)) == set(remaining_keys))
    outer_map = dict(zip(
        outer_remaining[IDENTIFIERS].apply(tuple, axis=1), outer_remaining["outer_fold"].tolist()
    ))
    outer_assign = np.array([outer_map[key] for key in remaining_keys], dtype=int)
    add_check("outer_fold_values_1_to_5", set(range(1, N_OUTER + 1)), set(np.unique(outer_assign).tolist()))
    add_check("one_saved_outer_fold_per_point", 0,
              int(outer_remaining[IDENTIFIERS].apply(tuple, axis=1).duplicated().sum()))

    # Per-outer-fold context: a point legitimately appears in several outer
    # training contexts, so validate the inner join separately for each fold.
    inner_maps: dict[int, dict] = {}
    for fold in range(1, N_OUTER + 1):
        subset = inner_remaining.loc[inner_remaining["outer_fold"] == fold].copy()
        context_keys = list(subset[IDENTIFIERS].apply(tuple, axis=1))
        add_check(f"outer_{fold}_inner_context_keys_unique", 0,
                  int(subset[IDENTIFIERS].apply(tuple, axis=1).duplicated().sum()))
        expected_training_keys = {
            key for key, assignment in zip(remaining_keys, outer_assign) if assignment != fold
        }
        add_check(f"outer_{fold}_inner_context_covers_training", True,
                  set(context_keys) == expected_training_keys,
                  "Join uses outer-fold context plus point keys; no global one-to-one join is required.")
        label_values = set(subset["inner_fold"].unique().tolist())
        add_check(f"outer_{fold}_inner_labels_1_to_3", {1, 2, 3}, label_values)
        inner_maps[fold] = dict(zip(context_keys, subset["inner_fold"].tolist()))

    y = df_s["y_set_p1"].to_numpy(dtype=int)
    groups = df_s["match_id"].to_numpy()
    splits: dict[int, tuple[np.ndarray, np.ndarray, np.ndarray]] = {}
    issues: list[dict] = []
    for fold in range(1, N_OUTER + 1):
        train_pos = np.where(outer_assign != fold)[0]
        valid_pos = np.where(outer_assign == fold)[0]
        train_classes = sorted(np.unique(y[train_pos]).tolist())
        train_matches = set(groups[train_pos].tolist())
        valid_matches = set(groups[valid_pos].tolist())
        if len(train_pos) == 0 or len(valid_pos) == 0:
            issues.append({"outer_fold": fold, "issue": "empty_outer_split",
                           "n_train": len(train_pos), "n_valid": len(valid_pos)})
        if train_matches & valid_matches:
            issues.append({"outer_fold": fold, "issue": "outer_match_overlap",
                           "matches": sorted(train_matches & valid_matches)})
        if train_classes != [0, 1]:
            issues.append({"outer_fold": fold, "issue": "outer_training_single_class",
                           "classes": train_classes})
        labels = np.array([inner_maps[fold][remaining_keys[i]] for i in train_pos], dtype=int)
        if not set(labels.tolist()).issubset({1, 2, 3}):
            issues.append({"outer_fold": fold, "issue": "invalid_inner_label",
                           "labels": sorted(set(labels.tolist()))})
        for inner_fold in range(1, N_INNER + 1):
            is_valid = labels == inner_fold
            inner_train_pos = train_pos[~is_valid]
            inner_valid_pos = train_pos[is_valid]
            if len(inner_train_pos) == 0 or len(inner_valid_pos) == 0:
                issues.append({"outer_fold": fold, "inner_fold": inner_fold,
                               "issue": "empty_inner_split",
                               "n_train": len(inner_train_pos), "n_valid": len(inner_valid_pos)})
                continue
            inner_classes = sorted(np.unique(y[inner_train_pos]).tolist())
            if inner_classes != [0, 1]:
                issues.append({"outer_fold": fold, "inner_fold": inner_fold,
                               "issue": "inner_training_single_class", "classes": inner_classes})
            if set(groups[inner_train_pos].tolist()) & set(groups[inner_valid_pos].tolist()):
                issues.append({"outer_fold": fold, "inner_fold": inner_fold,
                               "issue": "inner_match_overlap"})
        splits[fold] = (train_pos, valid_pos, labels)

    out_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([{
        "stage": "sensitivity_excluding_match_18",
        "rows_before": rows_before,
        "rows_after": rows_after,
        "matches_before": int(df["match_id"].nunique()),
        "matches_after": int(df_s["match_id"].nunique()),
        "rows_excluded": n_excluded_points,
        "reason": (
            f"Exclude all eligible rows of {EXCLUDED_MATCH} because the guided audit localises "
            "the cumulative-count anomaly to that whole match; only that match is excluded."
        ),
    }]).to_csv(out_dir / "row_counts.csv", index=False)
    (out_dir / "excluded_match_evidence.md").write_text(
        f"# Exclusion evidence — {EXCLUDED_MATCH}\n\n"
        "`results/execution/guided/audit/cumulative_count_summary.csv` records 21 distinct "
        "affected rows, `affected_match_codes = ['match_18']` and point numbers 21–41.\n\n"
        "`results/execution/guided/audit/cumulative_count_by_match.csv` records mismatch cells "
        "only for `match_18` (18 in `p1`, 21 in `p2`, 21 distinct rows); the other 30 matches "
        "have zero mismatch cells.\n\n"
        f"Decision: exclude all {n_excluded_points} eligible rows of the whole match, not only "
        "the 21 inconsistent raw rows. No other match is excluded.\n",
        encoding="utf-8",
    )
    if issues:
        (out_dir / "fold_usability_failure.json").write_text(
            json.dumps(jsonable({
                "status": "stopped_before_fitting",
                "reason": "A preserved fold was unusable; folds were not changed.",
                "excluded_match": EXCLUDED_MATCH,
                "rows_before": rows_before,
                "rows_after": rows_after,
                "issues": issues,
            }), indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(jsonable(issues), indent=2))
        raise SystemExit(4)

    add_check("actual_outer_train_valid_match_separation", True, True,
              "Checked for every outer fold before fitting.")
    add_check("actual_inner_train_valid_match_separation", True, True,
              "Checked for every outer fold and inner fold before fitting.")
    add_check("both_classes_in_every_outer_training_set", True, True)
    add_check("both_classes_in_every_inner_training_set", True, True)

    outer_remaining.to_csv(out_dir / "outer_folds_preserved.csv", index=False)
    inner_remaining.to_csv(out_dir / "inner_folds_preserved.csv", index=False)

    X = {
        "M0": df_s[M0].to_numpy(dtype=float),
        "M1": df_s[M1].to_numpy(dtype=float),
    }
    proba = {"M0": np.full(rows_after, np.nan), "M1": np.full(rows_after, np.nan)}
    best_C: dict[str, dict[int, float]] = {"M0": {}, "M1": {}}
    best_inner_score: dict[str, dict[int, float]] = {"M0": {}, "M1": {}}
    inner_rows: list[dict] = []
    coverage_rows: list[dict] = []
    call_rows: list[dict] = []
    warning_rows: list[dict] = []

    for fold in range(1, N_OUTER + 1):
        train_pos, valid_pos, train_inner_labels = splits[fold]
        outer_train_matches = set(groups[train_pos].tolist())
        outer_valid_matches = set(groups[valid_pos].tolist())
        add_check(f"outer_{fold}_no_match_overlap_actual", 0,
                  len(outer_train_matches & outer_valid_matches))
        add_check(f"outer_{fold}_training_has_both_classes", True,
                  set(np.unique(y[train_pos]).tolist()) == {0, 1})
        for model_name in ("M0", "M1"):
            scores: list[float] = []
            for C in C_GRID:
                inner_pred = np.full(len(train_pos), np.nan)
                inner_counts = np.zeros(len(train_pos), dtype=int)
                for inner_fold in range(1, N_INNER + 1):
                    is_valid = train_inner_labels == inner_fold
                    inner_train_pos = train_pos[~is_valid]
                    inner_valid_pos = train_pos[is_valid]
                    add_check(
                        f"outer_{fold}_{model_name}_C_{C}_inner_{inner_fold}_no_overlap", 0,
                        len(set(groups[inner_train_pos].tolist()) & set(groups[inner_valid_pos].tolist()))
                    )
                    add_check(
                        f"outer_{fold}_{model_name}_C_{C}_inner_{inner_fold}_train_two_classes", True,
                        set(np.unique(y[inner_train_pos]).tolist()) == {0, 1}
                    )
                    inner_prob = fit_one(
                        X[model_name][inner_train_pos], y[inner_train_pos],
                        X[model_name][inner_valid_pos], C,
                        {"model": model_name, "stage": "inner_tuning", "outer_fold": fold,
                         "inner_fold": inner_fold},
                        call_rows, warning_rows,
                    )
                    inner_pred[is_valid] = inner_prob
                    inner_counts[is_valid] += 1
                bad_counts = int((inner_counts != 1).sum())
                nonfinite = int((~np.isfinite(inner_pred)).sum())
                coverage_rows.append({
                    "model": model_name, "outer_fold": fold, "C": C,
                    "n_outer_training_points": int(len(train_pos)),
                    "min_predictions_per_point": int(inner_counts.min()),
                    "max_predictions_per_point": int(inner_counts.max()),
                    "points_with_prediction_count_not_one": bad_counts,
                    "nonfinite_inner_predictions": nonfinite,
                })
                add_check(f"outer_{fold}_{model_name}_C_{C}_inner_prediction_once", 0, bad_counts)
                add_check(f"outer_{fold}_{model_name}_C_{C}_inner_predictions_finite", 0, nonfinite)
                if bad_counts or nonfinite:
                    raise RuntimeError("Invalid inner OOF coverage; sensitivity tuning was stopped.")
                score = brier(inner_pred, y[train_pos])
                scores.append(score)
                inner_rows.append({
                    "model": model_name, "outer_fold": fold, "C": C,
                    "inner_pooled_brier": score,
                })
            best_idx = 0
            for idx in range(1, len(C_GRID)):
                if scores[idx] < scores[best_idx] - TIE_TOL:
                    best_idx = idx
            chosen_C = C_GRID[best_idx]
            best_C[model_name][fold] = chosen_C
            best_inner_score[model_name][fold] = scores[best_idx]
            for row in inner_rows:
                if row["model"] == model_name and row["outer_fold"] == fold:
                    row["selected"] = bool(row["C"] == chosen_C)
            final_prob = fit_one(
                X[model_name][train_pos], y[train_pos], X[model_name][valid_pos], chosen_C,
                {"model": model_name, "stage": "outer_fit", "outer_fold": fold, "inner_fold": ""},
                call_rows, warning_rows,
            )
            proba[model_name][valid_pos] = final_prob

    pd.DataFrame(inner_rows)[["model", "outer_fold", "C", "inner_pooled_brier", "selected"]].to_csv(
        out_dir / "inner_tuning_summary.csv", index=False
    )
    pd.DataFrame(coverage_rows).to_csv(out_dir / "inner_prediction_coverage.csv", index=False)
    pd.DataFrame([{
        "outer_fold": fold,
        "C_M0": best_C["M0"][fold],
        "C_M1": best_C["M1"][fold],
        "inner_brier_M0": best_inner_score["M0"][fold],
        "inner_brier_M1": best_inner_score["M1"][fold],
    } for fold in range(1, N_OUTER + 1)]).to_csv(out_dir / "selected_C.csv", index=False)
    pd.DataFrame(call_rows).to_csv(out_dir / "model_calls.csv", index=False)
    pd.DataFrame(warning_rows, columns=[
        "model", "stage", "outer_fold", "inner_fold", "C", "category", "message"
    ]).to_csv(out_dir / "convergence_warnings.csv", index=False)

    oof = df_s[IDENTIFIERS].copy()
    oof["y"] = y
    oof["outer_fold"] = outer_assign
    oof["C_M0"] = [best_C["M0"][int(f)] for f in outer_assign]
    oof["C_M1"] = [best_C["M1"][int(f)] for f in outer_assign]
    oof["inner_brier_M0"] = [best_inner_score["M0"][int(f)] for f in outer_assign]
    oof["inner_brier_M1"] = [best_inner_score["M1"][int(f)] for f in outer_assign]
    oof["p_M0"] = proba["M0"]
    oof["p_M1"] = proba["M1"]
    oof["brier_M0"] = (oof["p_M0"] - oof["y"]) ** 2
    oof["brier_M1"] = (oof["p_M1"] - oof["y"]) ** 2
    oof.to_csv(out_dir / "oof_predictions.csv", index=False)

    computed = {
        "Brier_M0": float(oof["brier_M0"].mean()),
        "Brier_M1": float(oof["brier_M1"].mean()),
    }
    computed["Delta"] = computed["Brier_M1"] - computed["Brier_M0"]
    pd.DataFrame([
        {"metric": name, "value": value, "n_points": rows_after, "script": "src/05_sensitivity.py"}
        for name, value in computed.items()
    ]).to_csv(out_dir / "brier_excluding_anomaly.csv", index=False)

    def grouped_brier(by: str) -> pd.DataFrame:
        out = oof.groupby(by, sort=True).agg(
            n_points=("y", "size"), Brier_M0=("brier_M0", "mean"), Brier_M1=("brier_M1", "mean")
        ).reset_index()
        out["Delta"] = out["Brier_M1"] - out["Brier_M0"]
        return out

    grouped_brier("outer_fold").to_csv(out_dir / "per_fold_brier.csv", index=False)
    grouped_brier("match_id").to_csv(out_dir / "per_match_brier.csv", index=False)

    with (metrics_dir / "main_brier.csv").open(newline="", encoding="utf-8") as handle:
        main_metrics = {r["metric"]: float(r["value"]) for r in csv.DictReader(handle)}
    pd.DataFrame([
        {
            "metric": name,
            "main_value": main_metrics[name],
            "sensitivity_value": computed[name],
            "difference_sensitivity_minus_main": computed[name] - main_metrics[name],
            "main_path": "results/execution/guided/metrics/main_brier.csv",
            "main_script": "src/03_fit_models.py",
            "sensitivity_path": "results/execution/guided/sensitivity/brier_excluding_anomaly.csv",
            "sensitivity_script": "src/05_sensitivity.py",
        }
        for name in ("Brier_M0", "Brier_M1", "Delta")
    ]).to_csv(out_dir / "comparison_with_main.csv", index=False)

    # Independent arithmetic recomputation from the saved sensitivity predictions.
    recalc = subprocess.run(
        [sys.executable, str(RECALC_SCRIPT),
         "--predictions", str(out_dir / "oof_predictions.csv"),
         "--metrics", str(out_dir / "brier_excluding_anomaly.csv"),
         "--output-dir", str(out_dir)],
        capture_output=True, text=True,
    )
    if recalc.returncode != 0:
        raise RuntimeError(f"Independent Brier recomputation failed: {recalc.stderr or recalc.stdout}")
    recalc_result = json.loads(recalc.stdout.strip())
    add_check("independent_brier_all_integrity_checks", True, bool(recalc_result["all_checks_pass"]))
    add_check("independent_brier_matches_sensitivity_metrics", True,
              all(abs(recalc_result["computed"][name] - computed[name]) <= 1e-12 for name in computed))

    add_check("one_outer_prediction_per_point", 0,
              int(oof.groupby(IDENTIFIERS).size().ne(1).sum()))
    add_check("no_missing_predictions_M0", 0, int(oof["p_M0"].isna().sum()))
    add_check("no_missing_predictions_M1", 0, int(oof["p_M1"].isna().sum()))
    for model_name in ("M0", "M1"):
        vals = proba[model_name]
        add_check(f"{model_name}_predictions_finite", 0, int((~np.isfinite(vals)).sum()))
        add_check(f"{model_name}_probabilities_in_0_1", 0,
                  int(((vals < 0) | (vals > 1)).sum()))
    add_check("identical_fold_assignments_both_models", True,
              bool(oof["C_M0"].notna().all() and oof["C_M1"].notna().all()
                   and oof["outer_fold"].nunique() == N_OUTER))
    n_convergence = sum(1 for w in warning_rows if w["category"] == "ConvergenceWarning")
    add_check("convergence_warning_count", 0, n_convergence)
    add_check("all_warnings_recorded", len(warning_rows), len(pd.DataFrame(warning_rows)))

    checks_df = pd.DataFrame(checks)
    checks_df.to_csv(out_dir / "sensitivity_checks.csv", index=False)
    all_checks_pass = bool(checks_df["pass"].all())

    package_versions = {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "pandas": pd.__version__,
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "scikit_learn": sklearn.__version__,
    }
    assistant_metadata = {
        "name": "Big Pickle",
        "provider_id": "opencode",
        "model_id": "big-pickle",
        "version": "not available in this session",
        "role": "AI assistant implementing this approved stage; not a statistical estimator",
    }
    statistical_estimator = {
        "name": "sklearn.linear_model.LogisticRegression",
        "version": sklearn.__version__,
        "penalty": "default with l1_ratio=0.0 (equivalent L2)",
        "solver": "lbfgs",
        "max_iter": MAX_ITER,
        "preprocessing": "sklearn.preprocessing.StandardScaler fitted inside each training fold",
        "pipeline": "sklearn.pipeline.Pipeline(StandardScaler, LogisticRegression)",
    }
    seeds = {"random_seed": None,
             "note": "No randomness used; saved folds and lbfgs solver are deterministic."}
    output_paths = [str((out_dir / name).relative_to(ROOT)) for name in output_names
                    if name != "fold_usability_failure.json"]

    (out_dir / "model_call_log.md").write_text(
        f"# Model-call log — {run_id} sensitivity stage\n\n"
        f"- Statistical estimator: `{statistical_estimator['name']}` version "
        f"`{sklearn.__version__}` (scikit-learn), default penalty with `l1_ratio=0.0` "
        "(equivalent L2), lbfgs solver, `max_iter=1000`, `StandardScaler` fitted inside "
        "each training fold.\n"
        "- Relevant prompt: implement the approved guided sensitivity analysis: exclude the whole "
        "verified anomaly match `match_18`, preserve saved outer and inner fold assignments, "
        "validate per-outer-fold inner joins and both target classes in every training set, refit "
        "and retune M0/M1 with the corrected inner-CV logic, save predictions/C/checks/warnings "
        "separately, recompute Brier independently and compare with the corrected main results.\n"
        f"- AI assistant metadata: {assistant_metadata['name']} "
        f"(provider `{assistant_metadata['provider_id']}`, model `{assistant_metadata['model_id']}`, "
        f"version {assistant_metadata['version']}). No statistical model is supplied by this assistant.\n"
        f"- Seeds: {seeds['note']}\n"
        f"- Outputs: {len(call_rows)} estimator fits logged in `model_calls.csv`; "
        f"{n_convergence} convergence warnings in `convergence_warnings.csv`.\n",
        encoding="utf-8",
    )
    summary = {
        "script": "src/05_sensitivity.py",
        "run_id": run_id,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "stage": "Guided sensitivity analysis excluding match_18 with preserved folds.",
        "excluded_match": EXCLUDED_MATCH,
        "rows_before": rows_before,
        "rows_after": rows_after,
        "rows_excluded": n_excluded_points,
        "matches_before": int(df["match_id"].nunique()),
        "matches_after": int(df_s["match_id"].nunique()),
        "exclusion_reason": "Whole verified anomaly match excluded; only match_18.",
        "selected_C": jsonable({name: {str(k): v for k, v in best_C[name].items()}
                                for name in ("M0", "M1")}),
        "computed": computed,
        "comparison_with_main": {name: {
            "main": main_metrics[name],
            "sensitivity": computed[name],
            "difference": computed[name] - main_metrics[name],
        } for name in ("Brier_M0", "Brier_M1", "Delta")},
        "independent_brier": {
            "computed": recalc_result["computed"],
            "checks": recalc_result["checks"],
            "all_checks_pass": recalc_result["all_checks_pass"],
        },
        "all_checks_pass": all_checks_pass,
        "check_count": int(len(checks_df)),
        "failed_checks": checks_df.loc[~checks_df["pass"], "check"].tolist(),
        "n_estimator_fits": len(call_rows),
        "convergence_warning_count": n_convergence,
        "package_versions": package_versions,
        "seeds": seeds,
        "provenance": {
            "ai_assistant": assistant_metadata,
            "statistical_estimator": statistical_estimator,
            "relevant_prompt": (
                "Implement the guided sensitivity stage only: exclude the whole verified anomaly "
                "match, preserve saved folds, validate per-context joins and training classes, "
                "refit/retune using corrected inner-CV logic, recompute Brier independently, "
                "compare with main results, and run no bootstrap/autonomous/fresh-session stage."
            ),
            "estimator_outputs": {
                "fit_log": "results/execution/guided/sensitivity/model_calls.csv",
                "probabilities": "results/execution/guided/sensitivity/oof_predictions.csv",
                "metrics": "results/execution/guided/sensitivity/brier_excluding_anomaly.csv",
            },
        },
        "analysis_choices": [
            "Excluded all eligible rows of match_18, not only its 21 inconsistent rows; no other exclusion.",
            "Preserved saved outer and inner assignments; no GroupKFold regeneration.",
            "Joined inner folds per outer-fold context using outer-fold plus point keys; complete context coverage required.",
            "Required both target classes in every actual outer and inner training set; validation sets may be single-class.",
            "Refitted and retuned M0/M1 with unchanged features, C grid, tie rule and corrected inner-CV mask logic.",
            "Used pooled point-level Brier as the primary sensitivity metric.",
            "Interpreted differences as dependence on including match_18; no causal claim about the stored-count anomaly.",
            "No sensitivity bootstrap, autonomous run or fresh-session run.",
        ],
        "stage_limits": {
            "bootstrap_run": False,
            "autonomous_run": False,
            "fresh_session_run": False,
            "folds_regenerated": False,
            "raw_data_modified": False,
            "model_table_modified": False,
            "predictor_lists_modified": False,
            "audit_or_feature_outputs_modified": False,
            "main_fitting_outputs_modified": False,
            "plan_modified": False,
            "AGENTS_modified": False,
            "mistakes_md_modified": False,
        },
        "input_sha256": {
            "model_table": file_sha256(model_table_path),
            "predictor_lists": file_sha256(predictor_path),
            "outer_folds": file_sha256(cv_dir / "outer_folds.csv"),
            "inner_folds": file_sha256(cv_dir / "inner_folds.csv"),
            "main_brier": file_sha256(metrics_dir / "main_brier.csv"),
        },
        "output_paths": output_paths,
    }
    (out_dir / "summary.json").write_text(json.dumps(jsonable(summary), indent=2) + "\n", encoding="utf-8")
    (out_dir / "README.md").write_text(
        "# Guided sensitivity analysis — exclude match_18\n\n"
        f"Script: `src/05_sensitivity.py --run-id {run_id}`. Rows before exclusion: {rows_before}; "
        f"after: {rows_after}; excluded: {n_excluded_points} eligible rows of the whole "
        f"`{EXCLUDED_MATCH}` match. Fold assignments were read from the saved guided `cv/` files "
        "and preserved; no folds were regenerated.\n\n"
        f"Brier(M0) = {computed['Brier_M0']!r}; Brier(M1) = {computed['Brier_M1']!r}; "
        f"Delta = {computed['Delta']!r}. See `comparison_with_main.csv` for differences from the "
        "corrected main analysis.\n\n"
        "This is a check of dependence on the inclusion of `match_18`. It does not establish that "
        "the stored-count anomaly caused any change in predictive performance. No causal claim is "
        "made; where uncertainty remains, I am not sure.\n\n"
        "Independent arithmetic recomputation from the saved predictions is in "
        "`independent_brier.csv` and `independent_brier_summary.json`. Integrity checks are in "
        "`sensitivity_checks.csv`; selected C values are in `selected_C.csv`. No bootstrap, "
        "autonomous or fresh-session analysis was run.\n",
        encoding="utf-8",
    )

    print(json.dumps(jsonable({
        "exclusion": {"match": EXCLUDED_MATCH, "rows_before": rows_before,
                      "rows_after": rows_after, "rows_excluded": n_excluded_points,
                      "matches_after": int(df_s["match_id"].nunique())},
        "checks": {"total": len(checks_df), "all_pass": all_checks_pass,
                   "failed": summary["failed_checks"]},
        "selected_C": summary["selected_C"],
        "computed": computed,
        "comparison_with_main": summary["comparison_with_main"],
        "independent_brier": summary["independent_brier"],
        "convergence_warnings": n_convergence,
        "output_paths": output_paths,
    }), indent=2))
    if not all_checks_pass:
        raise SystemExit("One or more sensitivity checks failed; inspect sensitivity/sensitivity_checks.csv")


if __name__ == "__main__":
    main()
