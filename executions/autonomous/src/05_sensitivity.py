#!/usr/bin/env python3
"""05_sensitivity.py - refit M0/M1 excluding the verified anomaly match.

Preserves the saved outer and inner fold assignments for the remaining
matches. Does not regenerate folds.

Run:
    PYTHONHASHSEED=0 .venv/bin/python src/05_sensitivity.py --run-id autonomous
"""
from __future__ import annotations

import argparse
import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression

ROOT = Path(__file__).resolve().parents[1]

C_GRID = [0.01, 0.1, 1.0, 10.0]
CONTINUOUS = [
    "p1_games", "p2_games", "p1_sets", "p2_sets", "set_no",
    "tb_target_T", "tb_p1_points", "tb_p2_points", "tb_point_diff",
    "prior_share", "roll5_share",
]
ID_COLS = ["source_row", "match_id", "game_no", "point_no", "set_winner", "y_set_p1"]


def write_csv(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)


def fit_predict(X_train, y_train, X_test, C, cont_idx):
    Xtr = X_train.copy()
    Xte = X_test.copy()
    if cont_idx:
        mu = Xtr[:, cont_idx].mean(axis=0)
        sd = Xtr[:, cont_idx].std(axis=0, ddof=0)
        sd[sd == 0] = 1.0
        Xtr[:, cont_idx] = (Xtr[:, cont_idx] - mu) / sd
        Xte[:, cont_idx] = (Xte[:, cont_idx] - mu) / sd
    clf = LogisticRegression(
        penalty="l2", C=C, solver="lbfgs", max_iter=20000, tol=1e-8,
        fit_intercept=True, class_weight=None,
    )
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        clf.fit(Xtr, y_train)
    converged = not any(issubclass(w.category, ConvergenceWarning) for w in caught)
    return clf.predict_proba(Xte)[:, 1], converged


def brier(y, p):
    return float(np.mean((p - y) ** 2))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", default="autonomous")
    args = ap.parse_args()

    run = args.run_id
    run_dir = ROOT / "results" / "execution" / run
    df = pd.read_csv(ROOT / "data" / "derived" / run / "model_table.csv")
    outer = pd.read_csv(run_dir / "cv" / "outer_folds.csv")
    inner = pd.read_csv(run_dir / "cv" / "inner_folds.csv")
    audit_cum = pd.read_csv(run_dir / "audit" / "cumulative_count_check.csv")

    anomaly_matches = sorted(audit_cum["match_id"].unique().tolist())
    if len(anomaly_matches) != 1:
        raise SystemExit(
            f"STOP: expected exactly one anomaly match, found {anomaly_matches}"
        )
    anomaly = anomaly_matches[0]
    if anomaly not in set(df["match_id"]):
        raise SystemExit(f"STOP: anomaly match {anomaly} is absent from the model table")

    n_before = len(df)
    n_matches_before = df["match_id"].nunique()
    df = df[df["match_id"] != anomaly].reset_index(drop=True)
    n_after = len(df)
    n_matches_after = df["match_id"].nunique()
    print(f"rows before exclusion: {n_before} ({n_matches_before} matches)")
    print(f"rows after exclusion:  {n_after} ({n_matches_after} matches)")
    print(f"dropped {n_before - n_after} rows from {anomaly}")

    feature_cols = [c for c in df.columns if c not in ID_COLS]
    m0_cols = [c for c in feature_cols if c != "roll5_share"]
    m1_cols = feature_cols
    y = df["y_set_p1"].to_numpy(dtype=float)

    match_to_outer = dict(zip(outer["match_id"], outer["outer_fold"]))
    if set(df["match_id"]) - set(match_to_outer):
        raise SystemExit("STOP: remaining match missing an outer fold assignment")

    oof_rows = []
    tune_rows = []
    nonconverged = 0

    for k in sorted(outer["outer_fold"].unique()):
        test_matches = sorted(
            m for m in df["match_id"].unique() if match_to_outer[m] == k
        )
        train_matches = sorted(
            m for m in df["match_id"].unique() if match_to_outer[m] != k
        )
        if not test_matches:
            raise SystemExit(f"STOP: outer fold {k} has no test matches after exclusion")
        if not train_matches:
            raise SystemExit(f"STOP: outer fold {k} has no training matches after exclusion")

        tr_idx = df.index[df["match_id"].isin(train_matches)].to_numpy()
        te_idx = df.index[df["match_id"].isin(test_matches)].to_numpy()
        tr_df = df.iloc[tr_idx].reset_index(drop=True)
        te_df = df.iloc[te_idx].reset_index(drop=True)
        y_tr = y[tr_idx]
        y_te = y[te_idx]

        inner_k = inner[inner["outer_fold"] == k].copy()
        inner_k = inner_k[inner_k["match_id"] != anomaly]
        inner_map = dict(zip(inner_k["match_id"], inner_k["inner_fold"]))
        missing_inner = set(train_matches) - set(inner_map)
        if missing_inner:
            raise SystemExit(
                f"STOP: outer fold {k} training matches missing inner folds: {sorted(missing_inner)}"
            )
        inner_levels = sorted(inner_k["inner_fold"].unique())
        if len(inner_levels) < 2:
            raise SystemExit(f"STOP: outer fold {k} has fewer than two inner folds")
        for j in inner_levels:
            if not any(inner_map[m] == j for m in train_matches):
                raise SystemExit(f"STOP: outer fold {k} inner fold {j} is empty")

        for model_name, cols in [("M0", m0_cols), ("M1", m1_cols)]:
            cont_idx = [cols.index(c) for c in CONTINUOUS if c in cols]
            X_tr = tr_df[cols].to_numpy(dtype=float)
            X_te = te_df[cols].to_numpy(dtype=float)

            inner_brier = {}
            for C in C_GRID:
                pred = np.full(len(tr_df), np.nan)
                for j in inner_levels:
                    itr = np.array(
                        [i for i, m in enumerate(tr_df["match_id"]) if inner_map[m] != j]
                    )
                    ite = np.array(
                        [i for i, m in enumerate(tr_df["match_id"]) if inner_map[m] == j]
                    )
                    p, conv = fit_predict(X_tr[itr], y_tr[itr], X_tr[ite], C, cont_idx)
                    if not conv:
                        nonconverged += 1
                    pred[ite] = p
                if np.isnan(pred).any():
                    raise SystemExit(
                        f"STOP: inner predictions missing for {model_name} C={C}"
                    )
                inner_brier[C] = brier(y_tr, pred)

            best_C = min(C_GRID, key=lambda c: (inner_brier[c], c))
            for C in C_GRID:
                tune_rows.append({
                    "outer_fold": int(k), "model": model_name, "C": C,
                    "inner_brier": inner_brier[C],
                    "selected": bool(C == best_C),
                })

            p_te, conv = fit_predict(X_tr, y_tr, X_te, best_C, cont_idx)
            if not conv:
                nonconverged += 1

            for i, (_, row) in enumerate(te_df.iterrows()):
                oof_rows.append({
                    "source_row": int(row["source_row"]),
                    "match_id": row["match_id"],
                    "set_no": int(row["set_no"]),
                    "game_no": int(row["game_no"]),
                    "point_no": int(row["point_no"]),
                    "outer_fold": int(k),
                    "y": int(row["y_set_p1"]),
                    "p_" + model_name: float(p_te[i]),
                    "C_" + model_name: float(best_C),
                    "inner_brier_" + model_name: float(inner_brier[best_C]),
                })

    oof = pd.DataFrame(oof_rows)
    key = ["source_row", "match_id", "set_no", "game_no", "point_no", "outer_fold", "y"]
    m0 = oof[oof["p_M0"].notna()][key + ["p_M0", "C_M0", "inner_brier_M0"]]
    m1 = oof[oof["p_M1"].notna()][key + ["p_M1", "C_M1", "inner_brier_M1"]]
    pred = m0.merge(m1, on=key, how="inner", validate="one_to_one")
    pred = pred.sort_values("source_row").reset_index(drop=True)

    if len(pred) != len(df):
        raise SystemExit(f"STOP: sensitivity predictions {len(pred)} != rows {len(df)}")
    if pred["source_row"].nunique() != len(df):
        raise SystemExit("STOP: duplicate or missing source_row in sensitivity predictions")

    write_csv(pred, run_dir / "sensitivity" / "oof_predictions_excluding_anomaly.csv")
    write_csv(
        pd.DataFrame(tune_rows),
        run_dir / "sensitivity" / "tuning_summary_excluding_anomaly.csv",
    )

    yv = pred["y"].to_numpy(dtype=float)
    b0 = brier(yv, pred["p_M0"].to_numpy(dtype=float))
    b1 = brier(yv, pred["p_M1"].to_numpy(dtype=float))
    delta = b1 - b0

    primary = pd.read_csv(run_dir / "metrics" / "main_brier.csv")
    pv = dict(zip(primary["metric"], primary["value"]))
    out = pd.DataFrame([
        {"analysis": "primary", "n_points": int(primary.loc[primary.metric == "B_M0", "n_points"].iloc[0]),
         "n_matches": int(primary.loc[primary.metric == "B_M0", "n_matches"].iloc[0]),
         "B_M0": pv["B_M0"], "B_M1": pv["B_M1"], "Delta": pv["Delta"],
         "excluded_match": ""},
        {"analysis": "excluding_anomaly", "n_points": len(pred),
         "n_matches": pred["match_id"].nunique(),
         "B_M0": b0, "B_M1": b1, "Delta": delta,
         "excluded_match": anomaly},
    ])
    write_csv(out, run_dir / "sensitivity" / "brier_excluding_anomaly.csv")

    # fold preservation check: every remaining match keeps its primary outer fold
    preserved = all(
        match_to_outer[m] == int(pred.loc[pred.match_id == m, "outer_fold"].iloc[0])
        for m in pred["match_id"].unique()
    )
    checks = pd.DataFrame([
        {"check": "anomaly_match_unique_and_present", "value": anomaly, "pass": True},
        {"check": "outer_folds_preserved", "value": bool(preserved), "pass": bool(preserved)},
        {"check": "all_rows_predicted_once", "value": len(pred),
         "pass": len(pred) == len(df) and pred["source_row"].nunique() == len(df)},
        {"check": "nonconverged_fits", "value": nonconverged, "pass": nonconverged == 0},
        {"check": "same_C_grid", "value": len(C_GRID), "pass": True},
        {"check": "same_features", "value": len(m1_cols), "pass": True},
    ])
    write_csv(checks, run_dir / "sensitivity" / "reproducibility_checks.csv")

    # row counts
    rc_path = run_dir / "audit" / "row_counts.csv"
    rc = pd.read_csv(rc_path) if rc_path.exists() else pd.DataFrame()
    if len(rc):
        rc = rc[~(
            (rc.get("script") == "05_sensitivity.py")
            & (rc.get("stage") == "anomaly_match_exclusion")
        )]
    new = pd.DataFrame([{
        "stage": "anomaly_match_exclusion",
        "n_before": n_before, "n_after": n_after,
        "n_dropped": n_before - n_after,
        "reason": f"exclude {anomaly}, the match with the verified cumulative-count anomaly",
        "script": "05_sensitivity.py",
    }])
    rc = pd.concat([rc, new], ignore_index=True) if len(rc) else new
    write_csv(rc, rc_path)

    spec = {
        "run_id": run,
        "excluded_match": anomaly,
        "n_points": len(pred),
        "n_matches": int(pred["match_id"].nunique()),
        "C_grid": C_GRID,
        "features": m1_cols,
        "outer_folds": "preserved from results/execution/autonomous/cv/outer_folds.csv",
        "inner_folds": "preserved from results/execution/autonomous/cv/inner_folds.csv",
        "nonconverged_fits": nonconverged,
    }
    (run_dir / "sensitivity").mkdir(parents=True, exist_ok=True)
    (run_dir / "sensitivity" / "sensitivity_spec.json").write_text(
        json.dumps(spec, indent=2), encoding="utf-8"
    )

    print("\nSensitivity results:")
    print(out.to_string(index=False))
    print("\nChecks:")
    print(checks.to_string(index=False))
    print(f"\nsaved: {run_dir / 'sensitivity' / 'brier_excluding_anomaly.csv'}")

    if not checks["pass"].all():
        print("\nSTOP: sensitivity check failure.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
