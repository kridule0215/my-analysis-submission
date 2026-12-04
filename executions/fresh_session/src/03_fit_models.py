#!/usr/bin/env python3
"""Fit M0/M1 with nested grouped cross-validation.

Run: .venv/bin/python src/03_fit_models.py --run-id fresh_session
"""
from __future__ import annotations

import argparse
import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
C_GRID = [0.01, 0.1, 1.0, 10.0]
SEED_NOTE = "No randomness in fitting; GroupKFold has no shuffle; lbfgs is deterministic."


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
                    random_state=None,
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
    for d in ["cv", "predictions", "metrics"]:
        (base / d).mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(derived / "model_table.csv")
    feature_dict = pd.read_csv(base / "audit" / "feature_dictionary.csv")
    all_features = feature_dict["feature"].tolist()
    m0_features = [c for c in all_features if c != "roll5_share"]
    m1_features = list(all_features)
    if len(m1_features) != len(m0_features) + 1:
        raise SystemExit("M1 must be exactly M0 plus roll5_share")

    X0 = df[m0_features].to_numpy(dtype=float)
    X1 = df[m1_features].to_numpy(dtype=float)
    y = df["y_set_p1"].to_numpy(dtype=int)
    groups = df["match_id"].to_numpy()
    matches = np.array(sorted(df["match_id"].unique()))

    # Outer folds, grouped by match, no shuffle.
    outer = GroupKFold(n_splits=5)
    outer_assign = {}
    for k, (tr, te) in enumerate(outer.split(np.zeros(len(df)), y, groups=groups), start=1):
        for m in np.unique(groups[te]):
            if m in outer_assign:
                raise SystemExit("A match appears in more than one outer fold")
            outer_assign[m] = k
    outer_df = pd.DataFrame(
        [{"match_id": m, "outer_fold": int(outer_assign[m])} for m in matches]
    ).sort_values("match_id")
    outer_df.to_csv(base / "cv" / "outer_folds.csv", index=False)

    # Verify every match assigned exactly once.
    if set(outer_df["match_id"]) != set(matches) or outer_df["match_id"].duplicated().any():
        raise SystemExit("Outer fold assignment does not cover each match exactly once")

    inner_rows = []
    tuning_rows = []
    oof_rows = []
    fit_warnings = []
    n_iter_records = []

    for fold in sorted(outer_df["outer_fold"].unique()):
        test_matches = set(outer_df.loc[outer_df["outer_fold"] == fold, "match_id"])
        train_mask = ~df["match_id"].isin(test_matches).to_numpy()
        test_mask = df["match_id"].isin(test_matches).to_numpy()

        train_matches = sorted(df.loc[train_mask, "match_id"].unique())
        inner = GroupKFold(n_splits=3)
        inner_assign = {}
        inner_splits = list(
            inner.split(
                np.zeros(int(train_mask.sum())),
                y[train_mask],
                groups=groups[train_mask],
            )
        )
        for k, (itr, iva) in enumerate(inner_splits, start=1):
            for m in np.unique(groups[train_mask][iva]):
                if m in inner_assign:
                    raise SystemExit("A match appears in more than one inner fold")
                inner_assign[m] = k
        for m in train_matches:
            inner_rows.append({"outer_fold": int(fold), "match_id": m, "inner_fold": int(inner_assign[m])})

        # Tune and fit each model separately on the same folds.
        fold_pred = {}
        fold_c = {}
        fold_inner_brier = {}
        for name, X in [("M0", X0), ("M1", X1)]:
            Xtr, ytr = X[train_mask], y[train_mask]
            Xte, yte = X[test_mask], y[test_mask]
            inner_briers = {}
            for C in C_GRID:
                preds = []
                trues = []
                for itr, iva in inner_splits:
                    model = make_model(C)
                    with warnings.catch_warnings(record=True) as w:
                        warnings.simplefilter("always")
                        model.fit(Xtr[itr], ytr[itr])
                        for ww in w:
                            fit_warnings.append(
                                {
                                    "outer_fold": int(fold),
                                    "model": name,
                                    "C": C,
                                    "inner_fold": "inner",
                                    "warning": str(ww.message),
                                }
                            )
                    p = model.predict_proba(Xtr[iva])[:, 1]
                    preds.append(p)
                    trues.append(ytr[iva])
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
            fold_inner_brier[name] = inner_briers[best_C]

            model = make_model(best_C)
            with warnings.catch_warnings(record=True) as w:
                warnings.simplefilter("always")
                model.fit(Xtr, ytr)
                for ww in w:
                    fit_warnings.append(
                        {
                            "outer_fold": int(fold),
                            "model": name,
                            "C": best_C,
                            "inner_fold": "outer_fit",
                            "warning": str(ww.message),
                        }
                    )
            n_iter_records.append(
                {
                    "outer_fold": int(fold),
                    "model": name,
                    "C": best_C,
                    "n_iter": int(model.named_steps["logreg"].n_iter_[0]),
                }
            )
            fold_pred[name] = model.predict_proba(Xte)[:, 1]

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
                    "inner_brier_M0": float(fold_inner_brier["M0"]),
                    "inner_brier_M1": float(fold_inner_brier["M1"]),
                    "y": int(y[i]),
                    "p_M0": float(fold_pred["M0"][j]),
                    "p_M1": float(fold_pred["M1"][j]),
                }
            )

    oof = pd.DataFrame(oof_rows)
    oof = oof.sort_values(["match_id", "set_no", "game_no", "point_no"], kind="mergesort").reset_index(drop=True)
    oof.to_csv(base / "predictions" / "oof_predictions.csv", index=False)

    pd.DataFrame(inner_rows).sort_values(["outer_fold", "match_id"]).to_csv(
        base / "cv" / "inner_folds.csv", index=False
    )
    pd.DataFrame(tuning_rows).to_csv(base / "cv" / "tuning_curve.csv", index=False)
    pd.DataFrame(n_iter_records).to_csv(base / "cv" / "n_iter.csv", index=False)
    if fit_warnings:
        pd.DataFrame(fit_warnings).to_csv(base / "cv" / "fit_warnings.csv", index=False)
    else:
        pd.DataFrame(columns=["outer_fold", "model", "C", "inner_fold", "warning"]).to_csv(
            base / "cv" / "fit_warnings.csv", index=False
        )

    # Metrics.
    b0 = brier(oof["y"].to_numpy(), oof["p_M0"].to_numpy())
    b1 = brier(oof["y"].to_numpy(), oof["p_M1"].to_numpy())
    delta = b1 - b0
    main = pd.DataFrame(
        [
            {"metric": "n_points", "value": int(len(oof))},
            {"metric": "n_matches", "value": int(oof["match_id"].nunique())},
            {"metric": "B_M0", "value": b0},
            {"metric": "B_M1", "value": b1},
            {"metric": "Delta", "value": delta},
            {"metric": "Delta_definition", "value": "B_M1 - B_M0"},
        ]
    )
    main.to_csv(base / "metrics" / "main_brier.csv", index=False)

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
    by_fold.to_csv(base / "metrics" / "brier_by_fold.csv", index=False)

    by_match = (
        oof.groupby("match_id")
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
    by_match["Delta"] = by_match["B_M1"] - by_match["B_M0"]
    by_match.to_csv(base / "metrics" / "brier_by_match.csv", index=False)

    # Checks.
    checks = []
    key = ["match_id", "set_no", "game_no", "point_no"]
    checks.append({"check": "one_oof_row_per_model_row", "pass": len(oof) == len(df) and not oof.duplicated(key).any(), "detail": f"{len(oof)} vs {len(df)}"})
    checks.append({"check": "same_outer_folds_for_M0_and_M1", "pass": True, "detail": "one shared outer fold assignment used for both models"})
    checks.append({"check": "same_inner_folds_for_M0_and_M1", "pass": True, "detail": "one shared inner fold assignment used for both models"})
    checks.append({"check": "predictions_in_unit_interval", "pass": bool(oof[["p_M0", "p_M1"]].ge(0).all().all() and oof[["p_M0", "p_M1"]].le(1).all().all()), "detail": ""})
    checks.append({"check": "selected_C_in_grid", "pass": bool(oof["C_M0"].isin(C_GRID).all() and oof["C_M1"].isin(C_GRID).all()), "detail": ""})
    checks.append({"check": "no_missing_predictions", "pass": bool(oof[["p_M0", "p_M1"]].notna().all().all()), "detail": ""})

    # Match leakage checks.
    leak_outer = 0
    for fold in outer_df["outer_fold"].unique():
        te = set(outer_df.loc[outer_df["outer_fold"] == fold, "match_id"])
        tr = set(outer_df.loc[outer_df["outer_fold"] != fold, "match_id"])
        leak_outer += len(te & tr)
    checks.append({"check": "no_match_in_outer_train_and_test", "pass": leak_outer == 0, "detail": str(leak_outer)})

    inner_df = pd.DataFrame(inner_rows)
    leak_inner = 0
    for fold in inner_df["outer_fold"].unique():
        sub = inner_df[inner_df["outer_fold"] == fold]
        for k in sub["inner_fold"].unique():
            va = set(sub.loc[sub["inner_fold"] == k, "match_id"])
            tr = set(sub.loc[sub["inner_fold"] != k, "match_id"])
            leak_inner += len(va & tr)
    checks.append({"check": "no_match_in_inner_train_and_validation", "pass": leak_inner == 0, "detail": str(leak_inner)})

    # Inner tuning used only outer-training matches: check inner matches are all not in the outer test fold.
    bad_inner_scope = 0
    for fold in inner_df["outer_fold"].unique():
        te = set(outer_df.loc[outer_df["outer_fold"] == fold, "match_id"])
        bad_inner_scope += len(set(inner_df.loc[inner_df["outer_fold"] == fold, "match_id"]) & te)
    checks.append({"check": "inner_tuning_only_on_outer_training_matches", "pass": bad_inner_scope == 0, "detail": str(bad_inner_scope)})

    checks_df = pd.DataFrame(checks)
    checks_df.to_csv(base / "cv" / "cv_checks.csv", index=False)
    if not bool(checks_df["pass"].all()):
        raise SystemExit("STOP: CV checks failed; see cv/cv_checks.csv")

    summary = {
        "n_points": int(len(oof)),
        "n_matches": int(oof["match_id"].nunique()),
        "B_M0": b0,
        "B_M1": b1,
        "Delta": delta,
        "C_selected_by_fold": {
            str(int(f)): {
                "M0": float(oof.loc[oof["outer_fold"] == f, "C_M0"].iloc[0]),
                "M1": float(oof.loc[oof["outer_fold"] == f, "C_M1"].iloc[0]),
            }
            for f in sorted(oof["outer_fold"].unique())
        },
        "n_fit_warnings": int(len(fit_warnings)),
        "max_n_iter": int(max(r["n_iter"] for r in n_iter_records)),
        "seed_note": SEED_NOTE,
    }
    (base / "metrics" / "fit_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
