#!/usr/bin/env python3
"""Sensitivity: refit M0/M1 excluding the verified cumulative-count anomaly match.

Run: .venv/bin/python src/05_sensitivity.py --run-id fresh_session
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
C_GRID = [0.01, 0.1, 1.0, 10.0]
ANOMALY_MATCH = "match_18"


def make_model(C: float) -> Pipeline:
    return Pipeline(
        [
            ("scaler", StandardScaler()),
            (
                "logreg",
                LogisticRegression(
                    l1_ratio=0,
                    C=C,
                    solver="lbfgs",
                    max_iter=5000,
                    fit_intercept=True,
                ),
            ),
        ]
    )


def brier(y: np.ndarray, p: np.ndarray) -> float:
    return float(np.mean((p - y) ** 2))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", default="fresh_session")
    args = ap.parse_args()
    run_id = args.run_id

    base = ROOT / "results" / "execution" / run_id
    derived = ROOT / "data" / "derived" / run_id
    out = base / "sensitivity"
    out.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(derived / "model_table.csv")
    feature_dict = pd.read_csv(base / "audit" / "feature_dictionary.csv")
    all_features = feature_dict["feature"].tolist()
    m0_features = [c for c in all_features if c != "roll5_share"]
    m1_features = list(all_features)

    outer_df = pd.read_csv(base / "cv" / "outer_folds.csv")
    inner_df = pd.read_csv(base / "cv" / "inner_folds.csv")

    if ANOMALY_MATCH not in set(df["match_id"]):
        raise SystemExit(f"STOP: anomaly match {ANOMALY_MATCH} is absent; not substituting another match")
    if ANOMALY_MATCH not in set(outer_df["match_id"]):
        raise SystemExit(f"STOP: anomaly match {ANOMALY_MATCH} has no saved outer fold assignment")

    before = len(df)
    df = df[df["match_id"] != ANOMALY_MATCH].copy()
    after = len(df)
    removed = before - after
    print(f"Sensitivity exclusion: {before} rows before, {after} rows after, {removed} removed "
          f"(reason: verified cumulative-count anomaly in {ANOMALY_MATCH}, set 1)")

    outer_df = outer_df[outer_df["match_id"] != ANOMALY_MATCH].copy()
    inner_df = inner_df[inner_df["match_id"] != ANOMALY_MATCH].copy()

    y = df["y_set_p1"].to_numpy(dtype=int)
    groups = df["match_id"].to_numpy()
    X0 = df[m0_features].to_numpy(dtype=float)
    X1 = df[m1_features].to_numpy(dtype=float)

    oof_rows = []
    tuning_rows = []
    for fold in sorted(outer_df["outer_fold"].unique()):
        test_matches = set(outer_df.loc[outer_df["outer_fold"] == fold, "match_id"])
        train_matches = set(outer_df.loc[outer_df["outer_fold"] != fold, "match_id"])
        if test_matches & train_matches:
            raise SystemExit("STOP: saved outer folds overlap after exclusion")
        test_mask = df["match_id"].isin(test_matches).to_numpy()
        train_mask = df["match_id"].isin(train_matches).to_numpy()

        sub_inner = inner_df[inner_df["outer_fold"] == fold]
        inner_folds = sorted(sub_inner["inner_fold"].unique())
        if len(inner_folds) < 2:
            raise SystemExit(f"STOP: outer fold {fold} has fewer than two nonempty inner folds after exclusion")

        fold_pred = {}
        fold_c = {}
        for name, X in [("M0", X0), ("M1", X1)]:
            Xtr, ytr = X[train_mask], y[train_mask]
            inner_briers = {}
            for C in C_GRID:
                preds, trues = [], []
                for k in inner_folds:
                    val_matches = set(sub_inner.loc[sub_inner["inner_fold"] == k, "match_id"])
                    itr = np.array([m not in val_matches for m in df.loc[train_mask, "match_id"]])
                    iva = np.array([m in val_matches for m in df.loc[train_mask, "match_id"]])
                    if not iva.any() or not itr.any():
                        continue
                    model = make_model(C)
                    model.fit(Xtr[itr], ytr[itr])
                    preds.append(model.predict_proba(Xtr[iva])[:, 1])
                    trues.append(ytr[iva])
                if not preds:
                    raise SystemExit(f"STOP: no inner validation rows in outer fold {fold}")
                preds = np.concatenate(preds)
                trues = np.concatenate(trues)
                inner_briers[C] = brier(trues, preds)
                tuning_rows.append(
                    {
                        "outer_fold": int(fold),
                        "model": name,
                        "C": C,
                        "inner_brier": inner_briers[C],
                        "n_inner_validation_rows": int(len(trues)),
                    }
                )
            best_C = min(C_GRID, key=lambda c: (inner_briers[c], c))
            fold_c[name] = best_C
            model = make_model(best_C)
            model.fit(Xtr, ytr)
            fold_pred[name] = model.predict_proba(X[test_mask])[:, 1]

        test_idx = np.where(test_mask)[0]
        for j, i in enumerate(test_idx):
            oof_rows.append(
                {
                    "match_id": df.iloc[i]["match_id"],
                    "set_no": int(df.iloc[i]["set_no"]),
                    "game_no": int(df.iloc[i]["game_no"]),
                    "point_no": int(df.iloc[i]["point_no"]),
                    "raw_row": int(df.iloc[i]["raw_row"]),
                    "outer_fold": int(fold),
                    "C_M0": float(fold_c["M0"]),
                    "C_M1": float(fold_c["M1"]),
                    "y": int(y[i]),
                    "p_M0": float(fold_pred["M0"][j]),
                    "p_M1": float(fold_pred["M1"][j]),
                }
            )

    oof = pd.DataFrame(oof_rows).sort_values(
        ["match_id", "set_no", "game_no", "point_no"], kind="mergesort"
    ).reset_index(drop=True)
    oof.to_csv(out / "oof_predictions_excluding_anomaly.csv", index=False)
    pd.DataFrame(tuning_rows).to_csv(out / "tuning_curve_excluding_anomaly.csv", index=False)

    b0 = brier(oof["y"].to_numpy(), oof["p_M0"].to_numpy())
    b1 = brier(oof["y"].to_numpy(), oof["p_M1"].to_numpy())
    delta = b1 - b0

    by_fold = (
        oof.groupby("outer_fold")
        .apply(
            lambda g: pd.Series(
                {
                    "n_points": len(g),
                    "B_M0": brier(g["y"].to_numpy(), g["p_M0"].to_numpy()),
                    "B_M1": brier(g["y"].to_numpy(), g["p_M1"].to_numpy()),
                }
            ),
            include_groups=False,
        )
        .reset_index()
    )
    by_fold["Delta"] = by_fold["B_M1"] - by_fold["B_M0"]
    by_fold.to_csv(out / "brier_by_fold_excluding_anomaly.csv", index=False)

    summary = pd.DataFrame(
        [
            {"metric": "excluded_match", "value": ANOMALY_MATCH},
            {"metric": "rows_before_exclusion", "value": before},
            {"metric": "rows_after_exclusion", "value": after},
            {"metric": "rows_removed", "value": removed},
            {"metric": "n_points", "value": len(oof)},
            {"metric": "n_matches", "value": oof["match_id"].nunique()},
            {"metric": "B_M0", "value": b0},
            {"metric": "B_M1", "value": b1},
            {"metric": "Delta", "value": delta},
        ]
    )
    summary.to_csv(out / "brier_excluding_anomaly.csv", index=False)

    # Append row count.
    rc_path = base / "audit" / "row_counts.csv"
    rc = pd.read_csv(rc_path)
    # Idempotent: replace any previous row for this step so a rerun does not duplicate it.
    rc = rc[rc["step"] != "05_sensitivity"]
    rc = pd.concat(
        [
            rc,
            pd.DataFrame(
                [
                    {
                        "step": "05_sensitivity",
                        "rows_before": before,
                        "rows_after": after,
                        "rows_removed": removed,
                        "reason": f"exclude {ANOMALY_MATCH} (verified cumulative-count anomaly, set 1)",
                    }
                ]
            ),
        ],
        ignore_index=True,
    )
    rc.to_csv(rc_path, index=False)

    checks = [
        {"check": "saved_outer_folds_reused", "pass": True, "detail": "no GroupKFold regeneration"},
        {"check": "saved_inner_folds_reused", "pass": True, "detail": "no inner GroupKFold regeneration"},
        {"check": "only_anomaly_match_excluded", "pass": set(df["match_id"]).isdisjoint({ANOMALY_MATCH}), "detail": ANOMALY_MATCH},
        {"check": "all_fold_matches_present_after_exclusion", "pass": bool(set(oof["match_id"]) == set(df["match_id"])), "detail": ""},
    ]
    pd.DataFrame(checks).to_csv(out / "sensitivity_checks.csv", index=False)
    if not all(c["pass"] for c in checks):
        raise SystemExit("STOP: sensitivity checks failed")

    meta = {
        "excluded_match": ANOMALY_MATCH,
        "rows_before": before,
        "rows_after": after,
        "rows_removed": removed,
        "n_points": len(oof),
        "n_matches": int(oof["match_id"].nunique()),
        "B_M0": b0,
        "B_M1": b1,
        "Delta": delta,
    }
    (out / "sensitivity_summary.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
