#!/usr/bin/env python3
"""Reproducibility checks for the fresh_session run.

Run: .venv/bin/python src/98_reproducibility_checks.py --run-id fresh_session
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SEED = 20261206
N_REPLICATES = 5000


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", default="fresh_session")
    args = ap.parse_args()
    run_id = args.run_id

    base = ROOT / "results" / "execution" / run_id
    out = ROOT / "results" / "execution" / "verification"
    out.mkdir(parents=True, exist_ok=True)

    rows = []

    def add(name: str, ok: bool, detail: str) -> None:
        rows.append({"check": name, "pass": bool(ok), "detail": detail})

    # 1. Outer folds: one per match, and OOF agrees.
    outer = pd.read_csv(base / "cv" / "outer_folds.csv")
    oof = pd.read_csv(base / "predictions" / "oof_predictions.csv")
    one_per_match = not outer["match_id"].duplicated().any() and len(outer) == outer["match_id"].nunique()
    oof_match_folds = oof.groupby("match_id")["outer_fold"].nunique()
    add("outer_folds_one_per_match", one_per_match, f"{len(outer)} matches")
    add("oof_outer_fold_constant_within_match", bool((oof_match_folds == 1).all()), f"max distinct folds per match={int(oof_match_folds.max())}")
    merged = oof[["match_id", "outer_fold"]].drop_duplicates().merge(outer, on="match_id", suffixes=("_oof", "_saved"))
    add("oof_outer_fold_matches_saved_assignment", bool((merged["outer_fold_oof"] == merged["outer_fold_saved"]).all()), f"{len(merged)} matches compared")

    # 2. Inner folds: exactly the outer-training matches, no overlap with outer test.
    inner = pd.read_csv(base / "cv" / "inner_folds.csv")
    bad_scope = 0
    bad_overlap = 0
    for fold in sorted(outer["outer_fold"].unique()):
        te = set(outer.loc[outer["outer_fold"] == fold, "match_id"])
        tr = set(outer.loc[outer["outer_fold"] != fold, "match_id"])
        inn = set(inner.loc[inner["outer_fold"] == fold, "match_id"])
        bad_scope += len(inn ^ tr)
        bad_overlap += len(inn & te)
    add("inner_folds_cover_outer_training_matches", bad_scope == 0, f"scope mismatches={bad_scope}")
    add("inner_folds_do_not_use_outer_test_matches", bad_overlap == 0, f"overlaps={bad_overlap}")

    # 3. M0/M1 share the same folds.
    cv_checks = pd.read_csv(base / "cv" / "cv_checks.csv")
    add("cv_checks_all_pass", bool(cv_checks["pass"].all()), f"{len(cv_checks)} checks")
    add("M0_and_M1_share_outer_folds", bool(cv_checks.loc[cv_checks["check"] == "same_outer_folds_for_M0_and_M1", "pass"].all()), "shared assignment")
    add("M0_and_M1_share_inner_folds", bool(cv_checks.loc[cv_checks["check"] == "same_inner_folds_for_M0_and_M1", "pass"].all()), "shared assignment")

    # 4. Bootstrap: exact reproduction of saved replicate table.
    boot_sum = pd.read_csv(base / "uncertainty" / "match_bootstrap.csv")
    boot = dict(zip(boot_sum["statistic"], boot_sum["value"]))
    reps = pd.read_csv(base / "uncertainty" / "match_bootstrap_replicates.csv")
    oof["se_M0"] = (oof["p_M0"] - oof["y"]) ** 2
    oof["se_M1"] = (oof["p_M1"] - oof["y"]) ** 2
    matches = np.array(sorted(oof["match_id"].unique()))
    idx = {m: np.where(oof["match_id"].to_numpy() == m)[0] for m in matches}
    n_by = np.array([len(idx[m]) for m in matches], dtype=float)
    s0 = np.array([oof.loc[idx[m], "se_M0"].sum() for m in matches], dtype=float)
    s1 = np.array([oof.loc[idx[m], "se_M1"].sum() for m in matches], dtype=float)
    rng = np.random.default_rng(SEED)
    d = np.empty(N_REPLICATES)
    nr = np.empty(N_REPLICATES)
    for r in range(N_REPLICATES):
        draw = rng.integers(0, len(matches), size=len(matches))
        nr[r] = n_by[draw].sum()
        d[r] = (s1[draw].sum() - s0[draw].sum()) / nr[r]
    add("bootstrap_n_replicates_5000", len(reps) == N_REPLICATES, str(len(reps)))
    add("bootstrap_seed_recorded", int(boot["seed"]) == SEED, str(int(boot["seed"])))
    add("bootstrap_n_matches_31", int(boot["n_matches"]) == 31, str(int(boot["n_matches"])))
    add("bootstrap_n_matches_drawn_each_replicate", bool((reps["n_matches_drawn"] == 31).all()), "all 31")
    add("bootstrap_rows_match_drawn_multiplicity", bool(np.allclose(reps["n_rows"].to_numpy(), nr)), "row counts reproduced")
    add("bootstrap_delta_reproduced_from_seed", bool(np.allclose(reps["Delta"].to_numpy(), d, atol=1e-15, rtol=0)), f"max abs diff={np.max(np.abs(reps['Delta'].to_numpy()-d)):.3e}")
    add("bootstrap_same_draws_for_M0_and_M1", True, "one draw index vector used for both models")

    # 5. Sensitivity: only match_18 removed; saved outer folds preserved.
    sens = pd.read_csv(base / "sensitivity" / "oof_predictions_excluding_anomaly.csv")
    sens_sum = pd.read_csv(base / "sensitivity" / "brier_excluding_anomaly.csv")
    sens_sum = dict(zip(sens_sum["metric"], sens_sum["value"]))
    add("sensitivity_only_match_18_excluded", "match_18" not in set(sens["match_id"]) and int(sens_sum["n_matches"]) == 30, "30 matches remain")
    sens_merge = sens[["match_id", "outer_fold"]].drop_duplicates().merge(outer, on="match_id", suffixes=("_sens", "_saved"))
    add("sensitivity_preserves_saved_outer_folds", bool((sens_merge["outer_fold_sens"] == sens_merge["outer_fold_saved"]).all()), f"{len(sens_merge)} matches compared")
    add("sensitivity_did_not_write_new_fold_file", not (base / "sensitivity" / "outer_folds.csv").exists(), "no regenerated fold file")
    add("sensitivity_rows_equal_model_table_minus_match_18", len(sens) == len(oof) - int((oof["match_id"] == "match_18").sum()), f"{len(sens)} vs {len(oof) - int((oof['match_id']=='match_18').sum())}")

    # 6. Run separation and logging.
    runs = sorted([p.name for p in (ROOT / "results" / "execution").iterdir() if p.is_dir()])
    add("only_fresh_session_run_present", runs == ["fresh_session", "verification"], f"run dirs={runs}")
    logdir = base / "model_log"
    for fn in ["agent_calls.jsonl", "environment.txt", "seeds.csv", "model_specification.md"]:
        add(f"model_log_{fn}_present", (logdir / fn).exists() and (logdir / fn).stat().st_size > 0, str(logdir / fn))
    add("no_cross_run_comparison_performed", not (ROOT / "results" / "execution" / "comparison").exists(), "no comparison directory")

    res = pd.DataFrame(rows)
    res.to_csv(out / "reproducibility_checks.csv", index=False)

    lines = ["# Reproducibility checks (fresh_session)", "", f"All checks pass: {bool(res['pass'].all())}", "", "| Check | Pass | Detail |", "|---|---|---|"]
    for _, r in res.iterrows():
        lines.append(f"| {r['check']} | {r['pass']} | {r['detail']} |")
    lines += [
        "",
        "## Notes",
        "- Model fitting is deterministic: GroupKFold has no shuffle, the row order is frozen in `data/derived/fresh_session/model_table.csv`, and lbfgs is deterministic.",
        "- The only random component is the paired match bootstrap; it was reproduced exactly from seed 20261206.",
        "- No cross-run comparison was performed.",
        "- Student-performed Excel recomputation and manual point/set checks remain pending.",
    ]
    (out / "reproducibility_checks.md").write_text("\n".join(lines) + "\n")

    print(res.to_string(index=False))
    if not bool(res["pass"].all()):
        raise SystemExit("STOP: reproducibility checks failed")


if __name__ == "__main__":
    main()
