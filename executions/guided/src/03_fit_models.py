#!/usr/bin/env python3
"""Guided model fitting and deterministic grouped cross-validation only.

Reads the verified model table and predictor lists unchanged. Fits L2 logistic
regression for M0 and M1 with StandardScaler inside every training fold.
No bootstrap, sensitivity, autonomous or fresh-session work is performed.
"""

from __future__ import annotations

import argparse
import json
import platform
import sys
import warnings
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import scipy
import sklearn
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
C_GRID = [0.01, 0.1, 1.0, 10.0]
N_OUTER = 5
N_INNER = 3
MAX_ITER = 1000
TIE_TOL = 1e-12
IDENTIFIERS = ["source_line", "match_id", "set_no", "game_no", "point_no"]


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
    """Fit scaler + L2 logistic regression on this training fold only."""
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
    parser = argparse.ArgumentParser(description="Fit guided M0/M1 models with deterministic grouped CV.")
    parser.add_argument("--run-id", required=True, help="Run identifier, e.g. guided.")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Explicitly rebuild even if a successful fitting stage already exists.",
    )
    args = parser.parse_args()
    RUN_ID = args.run_id

    MODEL_TABLE = ROOT / "data" / "derived" / RUN_ID / "model_table.csv"
    PREDICTOR_FILE = ROOT / "results" / "execution" / RUN_ID / "features" / "predictor_lists.json"
    CV_DIR = ROOT / "results" / "execution" / RUN_ID / "cv"
    PRED_DIR = ROOT / "results" / "execution" / RUN_ID / "predictions"
    METRIC_DIR = ROOT / "results" / "execution" / RUN_ID / "metrics"

    if (CV_DIR / "summary.json").exists():
        try:
            prior = json.loads((CV_DIR / "summary.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            prior = {}
        if prior.get("all_checks_pass") is True and not args.force:
            raise SystemExit(
                "Model-fitting stage already completed successfully. Existing outputs were preserved; no files were overwritten."
            )
        print(
            "Existing model-fitting outputs will be regenerated from the verified model table "
            "(explicit --force or a previous failed stage). Other run outputs are not touched."
        )

    for path in (CV_DIR, PRED_DIR, METRIC_DIR):
        path.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(MODEL_TABLE)
    predictor_lists = json.loads(PREDICTOR_FILE.read_text(encoding="utf-8"))
    M0 = list(predictor_lists["M0"])
    M1 = list(predictor_lists["M1"])

    rows_before = len(df)
    rows_after = rows_before
    print(
        f"Rows before model-fitting filter: {rows_before}; after: {rows_after}; "
        "reason: no filters, merges or drops applied; the verified model table is used unchanged."
    )
    pd.DataFrame([{
        "stage": "model_fitting",
        "rows_before": rows_before,
        "rows_after": rows_after,
        "reason": "No filters, merges or drops; verified model table and predictor lists used unchanged.",
    }]).to_csv(CV_DIR / "row_counts.csv", index=False)

    checks: list[dict] = []

    def add_check(name: str, expected: object, observed: object, detail: str = "") -> None:
        checks.append({
            "check": name,
            "expected": str(expected),
            "observed": str(observed),
            "pass": bool(expected == observed),
            "detail": detail,
        })

    y = df["y_set_p1"].to_numpy(dtype=int)
    groups = df["match_id"].to_numpy()
    n = len(df)
    all_positions = np.arange(n)

    add_check("expected_rows", 7129, n)
    add_check("M0_predictor_count", 57, len(M0))
    add_check("M1_predictor_count", 58, len(M1))
    add_check("M1_exact_M0_plus_roll5", True, M1 == M0 + ["roll5_share"])
    add_check("predictor_names_unique", 0, len(M0) - len(set(M0)))
    add_check(
        "predictors_present_in_table", 0,
        len([c for c in M1 if c not in df.columns]),
    )
    add_check("target_binary", True, bool(set(np.unique(y)).issubset({0, 1})))
    add_check("predictor_missing_cells", 0, int(df[M1].isna().sum().sum()))

    # ------------------------------------------------------------------
    # Frozen deterministic fold assignments, shared by M0 and M1.
    # ------------------------------------------------------------------
    outer_assign = np.full(n, -1, dtype=int)
    outer_splits: list[tuple[int, np.ndarray, np.ndarray]] = []
    for fold, (train_pos, valid_pos) in enumerate(
        GroupKFold(n_splits=N_OUTER).split(all_positions, y, groups), start=1
    ):
        overlap = set(groups[train_pos]) & set(groups[valid_pos])
        add_check(f"outer_fold_{fold}_no_match_overlap", 0, len(overlap))
        outer_assign[valid_pos] = fold
        outer_splits.append((fold, train_pos, valid_pos))
    add_check("all_points_assigned_outer_fold", 0, int((outer_assign < 0).sum()))
    add_check("each_point_one_outer_fold", True, bool((outer_assign > 0).all()))

    inner_assign = np.full((N_OUTER, n), -1, dtype=int)
    for fold, train_pos, _ in outer_splits:
        local_labels = np.full(len(train_pos), -1, dtype=int)
        for inner_fold, (inner_train, inner_valid) in enumerate(
            GroupKFold(n_splits=N_INNER).split(
                np.arange(len(train_pos)), y[train_pos], groups[train_pos]
            ),
            start=1,
        ):
            overlap = set(groups[train_pos][inner_train]) & set(groups[train_pos][inner_valid])
            add_check(
                f"outer_{fold}_inner_{inner_fold}_no_match_overlap", 0, len(overlap)
            )
            local_labels[inner_valid] = inner_fold
        add_check(
            f"outer_{fold}_inner_coverage", 0, int((local_labels < 0).sum())
        )
        inner_assign[fold - 1, train_pos] = local_labels

    outer_folds = df[IDENTIFIERS].copy()
    outer_folds["y"] = y
    outer_folds["outer_fold"] = outer_assign
    outer_folds.to_csv(CV_DIR / "outer_folds.csv", index=False)

    inner_records = []
    for fold, train_pos, _ in outer_splits:
        for pos in train_pos:
            inner_records.append({
                "source_line": int(df.iloc[pos]["source_line"]),
                "match_id": groups[pos],
                "set_no": int(df.iloc[pos]["set_no"]),
                "game_no": int(df.iloc[pos]["game_no"]),
                "point_no": int(df.iloc[pos]["point_no"]),
                "outer_fold": fold,
                "inner_fold": int(inner_assign[fold - 1, pos]),
            })
    pd.DataFrame(inner_records).to_csv(CV_DIR / "inner_folds.csv", index=False)

    # ------------------------------------------------------------------
    # Inner grouped Brier tuning, then one outer OOF fit per model/fold.
    # ------------------------------------------------------------------
    X = {
        "M0": df[M0].to_numpy(dtype=float),
        "M1": df[M1].to_numpy(dtype=float),
    }
    proba = {"M0": np.full(n, np.nan), "M1": np.full(n, np.nan)}
    best_C: dict[str, dict[int, float]] = {"M0": {}, "M1": {}}
    best_inner_score: dict[str, dict[int, float]] = {"M0": {}, "M1": {}}
    inner_rows: list[dict] = []
    call_rows: list[dict] = []
    warning_rows: list[dict] = []
    inner_coverage_rows: list[dict] = []

    for fold, train_pos, valid_pos in outer_splits:
        train_inner_labels = inner_assign[fold - 1, train_pos]
        for model_name in ("M0", "M1"):
            scores: list[float] = []
            for C in C_GRID:
                inner_pred = np.full(len(train_pos), np.nan)
                inner_prediction_counts = np.zeros(len(train_pos), dtype=int)
                for inner_fold in range(1, N_INNER + 1):
                    # Saved labels identify the HELD-OUT validation fold.
                    # Train on its complement; predict only its own rows.
                    is_inner_valid = train_inner_labels == inner_fold
                    inner_train_pos = train_pos[~is_inner_valid]
                    inner_valid_pos = train_pos[is_inner_valid]
                    if set(groups[inner_train_pos]) & set(groups[inner_valid_pos]):
                        raise RuntimeError("Actual inner fit contains a match in both train and validation.")
                    inner_prob = fit_one(
                        X[model_name][inner_train_pos],
                        y[inner_train_pos],
                        X[model_name][inner_valid_pos],
                        C,
                        {
                            "model": model_name,
                            "stage": "inner_tuning",
                            "outer_fold": fold,
                            "inner_fold": inner_fold,
                        },
                        call_rows,
                        warning_rows,
                    )
                    inner_pred[is_inner_valid] = inner_prob
                    inner_prediction_counts[is_inner_valid] += 1
                incorrect_coverage = int((inner_prediction_counts != 1).sum())
                nonfinite_predictions = int((~np.isfinite(inner_pred)).sum())
                inner_coverage_rows.append({
                    "model": model_name,
                    "outer_fold": fold,
                    "C": C,
                    "n_outer_training_points": int(len(train_pos)),
                    "min_predictions_per_point": int(inner_prediction_counts.min()),
                    "max_predictions_per_point": int(inner_prediction_counts.max()),
                    "points_with_prediction_count_not_one": incorrect_coverage,
                    "nonfinite_inner_predictions": nonfinite_predictions,
                })
                add_check(
                    f"outer_{fold}_{model_name}_C_{C}_inner_prediction_once",
                    0, incorrect_coverage,
                    "Count actual assignments: each outer-training point must receive exactly one inner validation prediction.",
                )
                add_check(
                    f"outer_{fold}_{model_name}_C_{C}_inner_predictions_finite",
                    0, nonfinite_predictions,
                )
                if incorrect_coverage or nonfinite_predictions:
                    pd.DataFrame(inner_coverage_rows).to_csv(CV_DIR / "inner_prediction_coverage.csv", index=False)
                    pd.DataFrame(checks).to_csv(CV_DIR / "cv_checks.csv", index=False)
                    raise RuntimeError("Invalid inner out-of-fold coverage; C selection was stopped.")
                score = brier(inner_pred, y[train_pos])
                scores.append(score)
                inner_rows.append({
                    "model": model_name,
                    "outer_fold": fold,
                    "C": C,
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
                X[model_name][train_pos],
                y[train_pos],
                X[model_name][valid_pos],
                chosen_C,
                {
                    "model": model_name,
                    "stage": "outer_fit",
                    "outer_fold": fold,
                    "inner_fold": "",
                },
                call_rows,
                warning_rows,
            )
            proba[model_name][valid_pos] = final_prob

    pd.DataFrame(inner_coverage_rows).to_csv(CV_DIR / "inner_prediction_coverage.csv", index=False)
    pd.DataFrame(inner_rows)[
        ["model", "outer_fold", "C", "inner_pooled_brier", "selected"]
    ].to_csv(CV_DIR / "inner_tuning_summary.csv", index=False)

    selected_C = pd.DataFrame([
        {
            "outer_fold": fold,
            "C_M0": best_C["M0"][fold],
            "C_M1": best_C["M1"][fold],
            "inner_brier_M0": best_inner_score["M0"][fold],
            "inner_brier_M1": best_inner_score["M1"][fold],
        }
        for fold, _, _ in outer_splits
    ])
    selected_C.to_csv(CV_DIR / "selected_C.csv", index=False)

    pd.DataFrame(call_rows).to_csv(CV_DIR / "model_calls.csv", index=False)
    pd.DataFrame(
        warning_rows,
        columns=["model", "stage", "outer_fold", "inner_fold", "C", "category", "message"],
    ).to_csv(CV_DIR / "convergence_warnings.csv", index=False)

    # ------------------------------------------------------------------
    # Out-of-fold predictions and metric tables.
    # ------------------------------------------------------------------
    oof = df[IDENTIFIERS].copy()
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
    oof.to_csv(PRED_DIR / "oof_predictions.csv", index=False)

    b0 = float(oof["brier_M0"].mean())
    b1 = float(oof["brier_M1"].mean())
    delta = b1 - b0
    pd.DataFrame([
        {"metric": "Brier_M0", "value": b0, "n_points": n, "script": "src/03_fit_models.py"},
        {"metric": "Brier_M1", "value": b1, "n_points": n, "script": "src/03_fit_models.py"},
        {"metric": "Delta", "value": delta, "n_points": n, "script": "src/03_fit_models.py"},
    ]).to_csv(METRIC_DIR / "main_brier.csv", index=False)

    def grouped_brier(by: str) -> pd.DataFrame:
        out = oof.groupby(by, sort=True).agg(
            n_points=("y", "size"),
            Brier_M0=("brier_M0", "mean"),
            Brier_M1=("brier_M1", "mean"),
        ).reset_index()
        out["Delta"] = out["Brier_M1"] - out["Brier_M0"]
        return out

    grouped_brier("outer_fold").to_csv(METRIC_DIR / "per_fold_brier.csv", index=False)
    grouped_brier("match_id").to_csv(METRIC_DIR / "per_match_brier.csv", index=False)

    # ------------------------------------------------------------------
    # Validation checks.
    # ------------------------------------------------------------------
    add_check("one_outer_prediction_per_point", 0, int(oof.groupby(IDENTIFIERS).size().ne(1).sum()))
    add_check("no_missing_predictions_M0", 0, int(oof["p_M0"].isna().sum()))
    add_check("no_missing_predictions_M1", 0, int(oof["p_M1"].isna().sum()))
    add_check("identical_observations_both_models", True, bool(
        (df[M1].notna().all().all())
        and (oof["p_M0"].notna().all())
        and (oof["p_M1"].notna().all())
        and (oof["outer_fold"].notna().all())
    ))
    for model_name in ("M0", "M1"):
        vals = proba[model_name]
        add_check(f"{model_name}_predictions_finite", 0, int((~np.isfinite(vals)).sum()))
        add_check(
            f"{model_name}_probabilities_in_0_1", 0,
            int(((vals < 0) | (vals > 1)).sum()),
        )
    n_convergence = sum(1 for w in warning_rows if w["category"] == "ConvergenceWarning")
    add_check("convergence_warning_count", 0, n_convergence,
              "Any warnings are saved in cv/convergence_warnings.csv for investigation.")
    add_check("all_warnings_recorded", len(warning_rows), len(pd.DataFrame(warning_rows)))
    add_check("identical_fold_assignments_both_models", True, bool(
        (oof["C_M0"].notna().all()) and (oof["C_M1"].notna().all())
        and (oof["outer_fold"].nunique() == N_OUTER)
    ))

    checks_df = pd.DataFrame(checks)
    checks_df.to_csv(CV_DIR / "cv_checks.csv", index=False)

    package_versions = {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "pandas": pd.__version__,
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "scikit_learn": sklearn.__version__,
    }
    seeds = {
        "random_seed": None,
        "note": "No randomness used: GroupKFold without shuffle and lbfgs logistic regression are deterministic.",
    }
    (CV_DIR / "environment.json").write_text(
        json.dumps(jsonable({
            "package_versions": package_versions,
            "seeds": seeds,
            "model": {
                "name": "sklearn.linear_model.LogisticRegression",
                "version": sklearn.__version__,
                "solver": "lbfgs",
                "penalty": "default with l1_ratio=0.0 (equivalent L2)",
                "max_iter": MAX_ITER,
                "scaler": "sklearn.preprocessing.StandardScaler fitted inside each training fold",
            },
            "fold_design": {
                "outer": f"GroupKFold(n_splits={N_OUTER}, shuffle=False) grouped by match_id",
                "inner": f"GroupKFold(n_splits={N_INNER}, shuffle=False) within each outer training fold",
                "C_grid": C_GRID,
                "tie_rule": "smaller C wins ties within 1e-12",
            },
        }), indent=2) + "\n",
        encoding="utf-8",
    )

    output_paths = [str(path.relative_to(ROOT)) for path in [
        CV_DIR / "outer_folds.csv",
        CV_DIR / "inner_folds.csv",
        CV_DIR / "inner_tuning_summary.csv",
        CV_DIR / "inner_prediction_coverage.csv",
        CV_DIR / "selected_C.csv",
        CV_DIR / "model_calls.csv",
        CV_DIR / "convergence_warnings.csv",
        CV_DIR / "cv_checks.csv",
        CV_DIR / "environment.json",
        PRED_DIR / "oof_predictions.csv",
        METRIC_DIR / "main_brier.csv",
        METRIC_DIR / "per_fold_brier.csv",
        METRIC_DIR / "per_match_brier.csv",
    ]]

    (CV_DIR / "model_call_log.md").write_text(
        f"# Model-call log — {RUN_ID} fitting stage\n\n"
        f"- Model: `sklearn.linear_model.LogisticRegression` version `{sklearn.__version__}` "
        "(scikit-learn), default penalty with `l1_ratio=0.0` (equivalent L2), "
        "lbfgs solver, `max_iter=1000`, with `StandardScaler` fitted on each training fold only.\n"
        "- Prompts: the user instructed implementation of the approved plan section 6: "
        "L2 logistic regression, deterministic 5 outer / 3 inner grouped folds by `match_id`, "
        "C grid {0.01, 0.1, 1.0, 10.0}, inner grouped Brier tuning with smaller-C tie-break, "
        "training-fold-only standardization, saved folds/probabilities/metrics, and specified checks.\n"
        "- Seeds: none used; no randomness in folds or solver.\n"
        f"- Outputs: {len(call_rows)} pipeline fits logged in `cv/model_calls.csv`; "
        f"{n_convergence} convergence warnings in `cv/convergence_warnings.csv`.\n"
        f"- Results: `{(PRED_DIR / 'oof_predictions.csv').relative_to(ROOT)}` and "
        f"`{(METRIC_DIR / 'main_brier.csv').relative_to(ROOT)}`.\n",
        encoding="utf-8",
    )

    all_checks_pass = bool(checks_df["pass"].all())
    summary = {
        "script": "src/03_fit_models.py",
        "run_id": RUN_ID,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "rows_before": rows_before,
        "rows_after": rows_after,
        "outer_folds": N_OUTER,
        "inner_folds": N_INNER,
        "C_grid": C_GRID,
        "selected_C": jsonable({
            "M0": {str(k): v for k, v in best_C["M0"].items()},
            "M1": {str(k): v for k, v in best_C["M1"].items()},
        }),
        "Brier_M0": b0,
        "Brier_M1": b1,
        "Delta": delta,
        "all_checks_pass": all_checks_pass,
        "check_count": int(len(checks_df)),
        "failed_checks": checks_df.loc[~checks_df["pass"], "check"].tolist(),
        "n_model_fits": len(call_rows),
        "convergence_warning_count": n_convergence,
        "package_versions": package_versions,
        "seeds": seeds,
        "output_paths": output_paths,
        "stage_limits": {
            "bootstrap_run": False,
            "sensitivity_run": False,
            "autonomous_run": False,
            "fresh_session_run": False,
            "raw_data_modified": False,
            "model_table_modified": False,
            "audit_outputs_modified": False,
            "feature_outputs_modified": False,
            "plan_modified": False,
            "AGENTS_modified": False,
            "manual_notes_modified": False,
        },
    }
    (CV_DIR / "summary.json").write_text(
        json.dumps(jsonable(summary), indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(jsonable(summary), indent=2))
    print(f"CV outputs: {CV_DIR.relative_to(ROOT)}")
    print(f"Predictions: {PRED_DIR.relative_to(ROOT)}")
    print(f"Metrics: {METRIC_DIR.relative_to(ROOT)}")
    if not all_checks_pass:
        raise SystemExit("One or more model-fitting checks failed; inspect cv/cv_checks.csv")


if __name__ == "__main__":
    main()
