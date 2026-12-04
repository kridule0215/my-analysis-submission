#!/usr/bin/env python3
"""03_fit_models.py - fit M0/M1 with nested grouped cross-validation.

Run:
    PYTHONHASHSEED=0 .venv/bin/python src/03_fit_models.py --run-id autonomous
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
from sklearn.model_selection import GroupKFold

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


def fit_predict(
    X_train: np.ndarray,
    y_train: np.ndarray,
    X_test: np.ndarray,
    C: float,
    cont_idx: list[int],
) -> tuple[np.ndarray, bool]:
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
    p = clf.predict_proba(Xte)[:, 1]
    return p, converged


def brier(y: np.ndarray, p: np.ndarray) -> float:
    return float(np.mean((p - y) ** 2))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", default="autonomous")
    args = ap.parse_args()

    run = args.run_id
    run_dir = ROOT / "results" / "execution" / run
    table = ROOT / "data" / "derived" / run / "model_table.csv"
    df = pd.read_csv(table)

    feature_cols = [c for c in df.columns if c not in ID_COLS]
    if "roll5_share" not in feature_cols:
        raise SystemExit("STOP: roll5_share missing")
    m1_cols = feature_cols
    m0_cols = [c for c in feature_cols if c != "roll5_share"]

    y = df["y_set_p1"].to_numpy(dtype=float)
    groups = df["match_id"].to_numpy()

    # ---- outer folds -----------------------------------------------------
    outer = GroupKFold(n_splits=5)
    outer_splits = list(outer.split(df, y, groups=groups))
    outer_fold_of_row = np.full(len(df), -1, dtype=int)
    outer_rows = []
    for k, (tr, te) in enumerate(outer_splits, start=1):
        outer_fold_of_row[te] = k
        for m in sorted(df.iloc[te]["match_id"].unique()):
            outer_rows.append({
                "outer_fold": k, "match_id": m,
                "n_rows": int((df.iloc[te]["match_id"] == m).sum()),
            })
    if (outer_fold_of_row < 0).any():
        raise SystemExit("STOP: some rows have no outer fold")
    write_csv(pd.DataFrame(outer_rows), run_dir / "cv" / "outer_folds.csv")

    # ---- inner folds (same for M0 and M1) --------------------------------
    inner_rows = []
    inner_splits_by_outer = {}
    for k, (tr, te) in enumerate(outer_splits, start=1):
        tr_df = df.iloc[tr]
        inner = GroupKFold(n_splits=3)
        splits = list(inner.split(tr_df, y[tr], groups=tr_df["match_id"].to_numpy()))
        inner_splits_by_outer[k] = splits
        for j, (itr, ite) in enumerate(splits, start=1):
            for m in sorted(tr_df.iloc[ite]["match_id"].unique()):
                inner_rows.append({
                    "outer_fold": k, "inner_fold": j, "match_id": m,
                    "n_rows": int((tr_df.iloc[ite]["match_id"] == m).sum()),
                })
    write_csv(pd.DataFrame(inner_rows), run_dir / "cv" / "inner_folds.csv")

    # ---- fit -------------------------------------------------------------
    oof_rows = []
    tune_rows = []
    nonconverged = 0

    for k, (tr, te) in enumerate(outer_splits, start=1):
        tr_df = df.iloc[tr].reset_index(drop=True)
        te_df = df.iloc[te].reset_index(drop=True)
        y_tr = y[tr]
        y_te = y[te]
        splits = inner_splits_by_outer[k]

        for model_name, cols in [("M0", m0_cols), ("M1", m1_cols)]:
            cont_idx = [cols.index(c) for c in CONTINUOUS if c in cols]
            X_tr = tr_df[cols].to_numpy(dtype=float)
            X_te = te_df[cols].to_numpy(dtype=float)

            inner_brier = {}
            for C in C_GRID:
                pred = np.full(len(tr_df), np.nan)
                for itr, ite in splits:
                    p, conv = fit_predict(
                        X_tr[itr], y_tr[itr], X_tr[ite], C, cont_idx
                    )
                    if not conv:
                        nonconverged += 1
                    pred[ite] = p
                if np.isnan(pred).any():
                    raise SystemExit(f"STOP: inner predictions missing for {model_name} C={C}")
                inner_brier[C] = brier(y_tr, pred)

            best_C = min(C_GRID, key=lambda c: (inner_brier[c], c))
            for C in C_GRID:
                tune_rows.append({
                    "outer_fold": k, "model": model_name, "C": C,
                    "inner_brier": inner_brier[C],
                    "selected": bool(C == best_C),
                })

            p_te, conv = fit_predict(
                X_tr, y_tr, X_te, best_C, cont_idx
            )
            if not conv:
                nonconverged += 1

            for i, (_, row) in enumerate(te_df.iterrows()):
                oof_rows.append({
                    "source_row": int(row["source_row"]),
                    "match_id": row["match_id"],
                    "set_no": int(row["set_no"]),
                    "game_no": int(row["game_no"]),
                    "point_no": int(row["point_no"]),
                    "outer_fold": k,
                    "y": int(row["y_set_p1"]),
                    "p_" + model_name: float(p_te[i]),
                    "C_" + model_name: float(best_C),
                    "inner_brier_" + model_name: float(inner_brier[best_C]),
                })

    oof = pd.DataFrame(oof_rows)
    # merge M0/M1 rows side by side
    key = ["source_row", "match_id", "set_no", "game_no", "point_no", "outer_fold", "y"]
    m0 = oof[oof["p_M0"].notna()][key + ["p_M0", "C_M0", "inner_brier_M0"]]
    m1 = oof[oof["p_M1"].notna()][key + ["p_M1", "C_M1", "inner_brier_M1"]]
    pred = m0.merge(m1, on=key, how="inner", validate="one_to_one")
    pred = pred.sort_values("source_row").reset_index(drop=True)

    if len(pred) != len(df):
        raise SystemExit(f"STOP: prediction rows {len(pred)} != model rows {len(df)}")
    if pred["source_row"].nunique() != len(df):
        raise SystemExit("STOP: duplicate or missing source_row in predictions")
    if pred[["p_M0", "p_M1"]].isna().any().any():
        raise SystemExit("STOP: missing predictions")

    write_csv(pred, run_dir / "predictions" / "oof_predictions.csv")
    write_csv(pd.DataFrame(tune_rows), run_dir / "predictions" / "tuning_summary.csv")

    # ---- metrics ---------------------------------------------------------
    yv = pred["y"].to_numpy(dtype=float)
    b0 = brier(yv, pred["p_M0"].to_numpy(dtype=float))
    b1 = brier(yv, pred["p_M1"].to_numpy(dtype=float))
    delta = b1 - b0
    main = pd.DataFrame([
        {"metric": "B_M0", "value": b0, "n_points": len(pred),
         "n_matches": pred["match_id"].nunique(), "n_folds": pred["outer_fold"].nunique()},
        {"metric": "B_M1", "value": b1, "n_points": len(pred),
         "n_matches": pred["match_id"].nunique(), "n_folds": pred["outer_fold"].nunique()},
        {"metric": "Delta", "value": delta, "n_points": len(pred),
         "n_matches": pred["match_id"].nunique(), "n_folds": pred["outer_fold"].nunique()},
    ])
    write_csv(main, run_dir / "metrics" / "main_brier.csv")

    fold_rows = []
    for k, g in pred.groupby("outer_fold", sort=True):
        yy = g["y"].to_numpy(dtype=float)
        fold_rows.append({
            "outer_fold": int(k), "n_points": len(g),
            "n_matches": g["match_id"].nunique(),
            "B_M0": brier(yy, g["p_M0"].to_numpy(dtype=float)),
            "B_M1": brier(yy, g["p_M1"].to_numpy(dtype=float)),
        })
    fold_df = pd.DataFrame(fold_rows)
    fold_df["Delta"] = fold_df["B_M1"] - fold_df["B_M0"]
    write_csv(fold_df, run_dir / "metrics" / "brier_by_fold.csv")

    match_rows = []
    for m, g in pred.groupby("match_id", sort=True):
        yy = g["y"].to_numpy(dtype=float)
        match_rows.append({
            "match_id": m, "n_points": len(g),
            "B_M0": brier(yy, g["p_M0"].to_numpy(dtype=float)),
            "B_M1": brier(yy, g["p_M1"].to_numpy(dtype=float)),
        })
    match_df = pd.DataFrame(match_rows)
    match_df["Delta"] = match_df["B_M1"] - match_df["B_M0"]
    write_csv(match_df, run_dir / "metrics" / "brier_by_match.csv")

    spec = {
        "run_id": run,
        "model": "L2-penalised logistic regression",
        "solver": "lbfgs",
        "penalty": "l2",
        "C_grid": C_GRID,
        "max_iter": 20000,
        "tol": 1e-8,
        "fit_intercept": True,
        "class_weight": None,
        "standardised_columns": [c for c in CONTINUOUS if c in m1_cols],
        "unscaled_columns": [c for c in m1_cols if c not in CONTINUOUS],
        "M0_features": m0_cols,
        "M1_features": m1_cols,
        "M1_minus_M0": ["roll5_share"],
        "outer_folds": "GroupKFold(n_splits=5), grouped by match_id, no shuffle",
        "inner_folds": "GroupKFold(n_splits=3), grouped by match_id, no shuffle",
        "tuning_metric": "pooled inner out-of-fold Brier",
        "tie_break": "smaller C",
        "nonconverged_fits": nonconverged,
    }
    (run_dir / "metrics").mkdir(parents=True, exist_ok=True)
    (run_dir / "metrics" / "model_spec.json").write_text(
        json.dumps(spec, indent=2), encoding="utf-8"
    )

    # ---- reproducibility checks -----------------------------------------
    checks = []
    checks.append({"check": "all_rows_predicted_once", "value": len(pred),
                   "pass": len(pred) == len(df) and pred["source_row"].nunique() == len(df)})
    checks.append({"check": "probabilities_in_0_1",
                   "value": int(((pred[["p_M0", "p_M1"]] < 0) | (pred[["p_M0", "p_M1"]] > 1)).sum().sum()),
                   "pass": bool(((pred[["p_M0", "p_M1"]] >= 0) & (pred[["p_M0", "p_M1"]] <= 1)).all().all())})
    checks.append({"check": "C_in_grid",
                   "value": int((~pred["C_M0"].isin(C_GRID) | ~pred["C_M1"].isin(C_GRID)).sum()),
                   "pass": bool(pred["C_M0"].isin(C_GRID).all() and pred["C_M1"].isin(C_GRID).all())})
    # each match in exactly one outer fold
    fold_counts = pred.groupby("match_id")["outer_fold"].nunique()
    checks.append({"check": "match_in_one_outer_fold", "value": int((fold_counts != 1).sum()),
                   "pass": bool((fold_counts == 1).all())})
    # M1 columns = M0 + roll5_share
    checks.append({"check": "M1_equals_M0_plus_roll5",
                   "value": len(set(m1_cols) - set(m0_cols)),
                   "pass": set(m1_cols) - set(m0_cols) == {"roll5_share"} and set(m0_cols) <= set(m1_cols)})
    checks.append({"check": "nonconverged_fits", "value": nonconverged,
                   "pass": nonconverged == 0})
    checks_df = pd.DataFrame(checks)
    write_csv(checks_df, run_dir / "metrics" / "reproducibility_checks.csv")

    print("\nPrimary metrics:")
    print(main.to_string(index=False))
    print("\nSelected C by outer fold:")
    print(pd.DataFrame(tune_rows).query("selected == True").to_string(index=False))
    print("\nReproducibility checks:")
    print(checks_df.to_string(index=False))
    print(f"\nsaved predictions: {run_dir / 'predictions' / 'oof_predictions.csv'}")

    if not checks_df["pass"].all():
        print("\nSTOP: reproducibility check failure.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
