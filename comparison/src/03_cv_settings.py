#!/usr/bin/env python3
"""Phase 3: preprocessing, folds, tuning and solver settings (no refit)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from common import KEYS, OUT, RUNS, artifact, load_oof, write_csv

RUN_NAMES = ["guided", "autonomous", "fresh"]


def match_fold_map(run: str, which: str) -> dict[str, int]:
    df = pd.read_csv(artifact(run, which))
    if which == "outer":
        if "match_id" in df.columns and df["match_id"].duplicated().any():
            return df.groupby("match_id")["outer_fold"].first().astype(int).to_dict()
        return dict(zip(df["match_id"], df["outer_fold"].astype(int)))
    return df


def outer_map(run: str) -> dict[str, int]:
    df = pd.read_csv(artifact(run, "outer"))
    if "match_id" in df.columns and df["match_id"].duplicated().any():
        return df.groupby("match_id")["outer_fold"].first().astype(int).to_dict()
    return dict(zip(df["match_id"], df["outer_fold"].astype(int)))


def inner_map(run: str) -> dict[tuple[int, str], int]:
    df = pd.read_csv(artifact(run, "inner"))
    return {
        (int(r.outer_fold), str(r.match_id)): int(r.inner_fold)
        for r in df.itertuples(index=False)
    }


def normalise_tuning(run: str) -> pd.DataFrame:
    df = pd.read_csv(artifact(run, "tuning"))
    rename = {
        "inner_pooled_brier": "inner_brier",
        "inner_brier": "inner_brier",
    }
    df = df.rename(columns=rename)
    out = pd.DataFrame({
        "run": run,
        "outer_fold": df["outer_fold"].astype(int),
        "model": df["model"],
        "C": df["C"].astype(float),
        "inner_brier": df["inner_brier"].astype(float),
    })
    out["selected_declared"] = df["selected"].astype(bool) if "selected" in df.columns else pd.NA
    return out


def select_c(group: pd.DataFrame, tie_tol: float) -> float:
    best_c = None
    best = None
    for _, row in group.sort_values("C").iterrows():
        value = float(row["inner_brier"])
        if best is None or value < best - tie_tol:
            best = value
            best_c = float(row["C"])
    return best_c


def main() -> None:
    # ------------------------------------------------------------------
    # Declared settings (extracted from code, logs and summaries).
    # ------------------------------------------------------------------
    settings = [
        ("Estimator", "L2 logistic regression", "L2 logistic regression", "L2 logistic regression", "declared"),
        ("scikit-learn version", "1.9.1", "1.9.1", "1.9.1", "metadata"),
        ("Solver", "lbfgs", "lbfgs", "lbfgs", "declared"),
        ("L2 specification", "default penalty, l1_ratio=0.0", 'penalty="l2"', "l1_ratio=0", "declared"),
        ("max_iter", "1000", "20000", "5000", "declared"),
        ("tol", "scikit-learn default (1e-4)", "1e-8", "scikit-learn default (1e-4)", "declared"),
        ("fit_intercept", "True", "True", "True", "declared"),
        ("class_weight", "None (default)", "None (default)", "None (default)", "declared"),
        (
            "Scaler scope",
            "StandardScaler on all predictor columns",
            "StandardScaler on 11 continuous columns only; dummies and interactions unscaled",
            "StandardScaler on all predictor columns",
            "declared",
        ),
        ("C grid", "0.01, 0.1, 1.0, 10.0", "0.01, 0.1, 1.0, 10.0", "0.01, 0.1, 1.0, 10.0", "declared"),
        ("Outer CV", "GroupKFold(5), grouped by match_id, no shuffle", "GroupKFold(5), grouped by match_id, no shuffle", "GroupKFold(5), grouped by match_id, no shuffle", "declared"),
        ("Inner CV", "GroupKFold(3) within each outer training fold", "GroupKFold(3) within each outer training fold", "GroupKFold(3) within each outer training fold", "declared"),
        (
            "Tuning metric and tie rule",
            "Pooled inner-validation Brier; smaller C wins within 1e-12",
            "Pooled inner-validation Brier; exact smaller C wins",
            "Pooled inner-validation Brier; exact smaller C wins",
            "declared",
        ),
        ("M0 / M1 predictors", "57 / 58", "57 / 58", "57 / 58", "computed"),
        ("Primary metric", "Pooled point-level Brier over 7,129 OOF points", "Pooled point-level Brier over 7,129 OOF points", "Pooled point-level Brier over 7,129 OOF points", "declared+computed"),
        ("Delta definition", "B_M1 - B_M0", "B_M1 - B_M0", "B_M1 - B_M0", "declared+computed"),
        ("Bootstrap replicates / seed", "5,000 / 20261206", "5,000 / 20261206", "5,000 / 20261206", "declared+computed"),
        (
            "Bootstrap sampling call",
            "rng.integers(0, n_matches, size=n_matches); counts via bincount",
            "rng.choice(match_ids, size=n_matches, replace=True); rows expanded",
            "rng.integers(0, n_matches, size=n_matches); weighted sums",
            "declared+computed",
        ),
        ("Bootstrap multiplicity", "Preserved (match drawn k times enters k times)", "Preserved (match drawn k times enters k times)", "Preserved (match drawn k times enters k times)", "declared+computed"),
        ("Bootstrap interval", "2.5th and 97.5th percentiles of Delta", "2.5th and 97.5th percentiles of Delta", "2.5th and 97.5th percentiles of Delta", "declared+computed"),
        ("Sensitivity exclusion", "Whole match_18", "Whole match_18", "Whole match_18", "declared+computed"),
        ("Randomness in fitting", "None; deterministic folds and lbfgs", "None; deterministic folds and lbfgs", "None; deterministic folds and lbfgs", "declared"),
    ]
    write_csv(
        pd.DataFrame(settings, columns=["setting", "guided", "autonomous", "fresh", "evidence"]),
        "settings.csv",
    )

    # ------------------------------------------------------------------
    # Fold checks.
    # ------------------------------------------------------------------
    outer = {r: outer_map(r) for r in RUN_NAMES}
    inner = {r: inner_map(r) for r in RUN_NAMES}
    oofs = {r: load_oof(r) for r in RUN_NAMES}

    checks = []

    def add(check: str, values: dict, pass_: bool, detail: str = "", evidence: str = "computed") -> None:
        row = {"check": check, **values, "pass": bool(pass_), "evidence": evidence, "detail": detail}
        checks.append(row)

    same_outer = outer["guided"] == outer["autonomous"] == outer["fresh"]
    add("outer_fold_assignment_identical", {r: len(outer[r]) for r in RUN_NAMES}, same_outer, "match_id -> outer_fold")

    same_inner = inner["guided"] == inner["autonomous"] == inner["fresh"]
    add("inner_fold_assignment_identical", {r: len(inner[r]) for r in RUN_NAMES}, same_inner, "(outer_fold, match_id) -> inner_fold")

    one_fold = {}
    for r in RUN_NAMES:
        df = pd.read_csv(artifact(r, "outer"))
        if df["match_id"].duplicated().any():
            one_fold[r] = bool((df.groupby("match_id")["outer_fold"].nunique() == 1).all())
        else:
            one_fold[r] = bool(not df["match_id"].duplicated().any())
    add("one_outer_fold_per_match", one_fold, all(one_fold.values()), "each match assigned to exactly one fold")

    oof_consistent = {}
    for r in RUN_NAMES:
        distinct = oofs[r].groupby("match_id")["outer_fold"].nunique()
        oof_consistent[r] = bool((distinct == 1).all())
    add("oof_outer_fold_constant_within_match", oof_consistent, all(oof_consistent.values()), "max distinct folds per match = 1")

    scope_ok = {}
    overlap_ok = {}
    for r in RUN_NAMES:
        scope_bad = 0
        overlap_bad = 0
        for fold in sorted(set(outer[r].values())):
            test_matches = {m for m, f in outer[r].items() if f == fold}
            train_matches = {m for m, f in outer[r].items() if f != fold}
            inner_matches = {m for (of, m) in inner[r] if of == fold}
            scope_bad += len(inner_matches ^ train_matches)
            overlap_bad += len(inner_matches & test_matches)
        scope_ok[r] = scope_bad == 0
        overlap_ok[r] = overlap_bad == 0
    add("inner_folds_cover_outer_training_matches", scope_ok, all(scope_ok.values()), "symmetric difference = 0")
    add("inner_folds_exclude_outer_test_matches", overlap_ok, all(overlap_ok.values()), "intersection = 0")

    shared = {}
    for r in RUN_NAMES:
        df = oofs[r]
        shared[r] = bool(df.groupby("match_id")["outer_fold"].nunique().eq(1).all())
    add("M0_and_M1_share_outer_folds", shared, all(shared.values()), "one prediction row per point carries both models")

    # Saved run-level check files, where present.
    for r in RUN_NAMES:
        p = artifact(r, "cv_checks")
        if p is not None and p.exists():
            df = pd.read_csv(p)
            add(f"{r}_saved_cv_checks_all_pass", {r: len(df)}, bool(df["pass"].all()), f"{len(df)} saved checks")

    fold_df = pd.DataFrame(checks)
    write_csv(fold_df, "fold_checks.csv")

    # ------------------------------------------------------------------
    # Tuning curves and selected C.
    # ------------------------------------------------------------------
    tie_tol = {"guided": 1e-12, "autonomous": 0.0, "fresh": 0.0}
    tuning_rows = []
    selected_rows = []
    for r in RUN_NAMES:
        t = normalise_tuning(r)
        for (fold, model), group in t.groupby(["outer_fold", "model"]):
            chosen = select_c(group, tie_tol[r])
            declared = group["selected_declared"].dropna()
            declared_c = float(group.loc[group["selected_declared"] == True, "C"].iloc[0]) if len(declared) else None
            for _, row in group.sort_values("C").iterrows():
                tuning_rows.append({
                    "run": r,
                    "outer_fold": int(fold),
                    "model": model,
                    "C": float(row["C"]),
                    "inner_brier": float(row["inner_brier"]),
                    "selected_recomputed": bool(float(row["C"]) == chosen),
                    "selected_declared": bool(row["selected_declared"]) if len(declared) else pd.NA,
                })
            selected_rows.append({
                "run": r,
                "outer_fold": int(fold),
                "model": model,
                "selected_C": chosen,
                "selected_C_declared": declared_c,
                "tie_tolerance": tie_tol[r],
                "agrees": (declared_c is None) or (abs(chosen - declared_c) < 1e-12),
            })
    write_csv(pd.DataFrame(tuning_rows), "tuning_checks.csv")
    sel_df = pd.DataFrame(selected_rows)
    write_csv(sel_df, "selected_c.csv")

    # ------------------------------------------------------------------
    # Per-fold and per-match Brier (supporting tables).
    # ------------------------------------------------------------------
    fold_rows = []
    match_rows = []
    agree_rows = []
    for r in RUN_NAMES:
        df = oofs[r]
        for fold, grp in df.groupby("outer_fold"):
            b0 = float(np.mean((grp["p_M0"] - grp["y"]) ** 2))
            b1 = float(np.mean((grp["p_M1"] - grp["y"]) ** 2))
            fold_rows.append({
                "run": r,
                "outer_fold": int(fold),
                "n_points": len(grp),
                "B_M0": b0,
                "B_M1": b1,
                "Delta": b1 - b0,
                "weight": len(grp) / len(df),
                "weighted_Delta": (len(grp) / len(df)) * (b1 - b0),
            })
        for mid, grp in df.groupby("match_id"):
            b0 = float(np.mean((grp["p_M0"] - grp["y"]) ** 2))
            b1 = float(np.mean((grp["p_M1"] - grp["y"]) ** 2))
            match_rows.append({
                "run": r,
                "match_id": mid,
                "outer_fold": int(grp["outer_fold"].iloc[0]),
                "n_points": len(grp),
                "B_M0": b0,
                "B_M1": b1,
                "Delta": b1 - b0,
            })
    write_csv(pd.DataFrame(fold_rows), "fold_brier.csv")
    write_csv(pd.DataFrame(match_rows), "appendix_per_match_brier.csv")

    for left, right in [("guided", "autonomous"), ("guided", "fresh"), ("autonomous", "fresh")]:
        for fold in sorted(oofs["guided"]["outer_fold"].unique()):
            mask = oofs[left]["outer_fold"] == fold
            for model in ("M0", "M1"):
                d = (oofs[left].loc[mask, f"p_{model}"] - oofs[right].loc[mask, f"p_{model}"]).to_numpy()
                agree_rows.append({
                    "run_a": left,
                    "run_b": right,
                    "outer_fold": int(fold),
                    "model": model,
                    "n_points": int(mask.sum()),
                    "mean_abs_diff": float(np.mean(np.abs(d))),
                    "max_abs_diff": float(np.max(np.abs(d))),
                })
    write_csv(pd.DataFrame(agree_rows), "prediction_agreement.csv")

    print(fold_df.to_string(index=False))
    print("\nSelected C:")
    print(sel_df.to_string(index=False))
    print("\nAll fold checks pass:", bool(fold_df["pass"].all()))
    print("All selected C agree with declarations:", bool(sel_df["agrees"].all()))


if __name__ == "__main__":
    main()
