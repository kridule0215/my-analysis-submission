#!/usr/bin/env python3
"""02_build_model_table.py - construct the approved feature table.

Run:
    .venv/bin/python src/02_build_model_table.py --run-id autonomous
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "tennis_points_pseudonymized.csv"

NUMERIC_FIELDS = [
    "set_no", "game_no", "point_no", "p1_sets", "p2_sets",
    "p1_games", "p2_games", "server", "point_victor", "set_victor",
    "p1_points_won", "p2_points_won",
]

POINT_STATES = [
    "0-0", "0-15", "0-30", "0-40", "15-0", "15-15", "15-30", "15-40",
    "30-0", "30-15", "30-30", "30-40", "40-0", "40-15", "40-30",
    "40-40", "AD-40", "40-AD",
]
POINT_STATE_REF = "0-0"

REG_GROUPS = {
    "early": {"0-0", "0-15", "15-0", "15-15"},
    "thirty": {"30-0", "0-30", "30-15", "15-30", "30-30"},
    "forty": {"40-0", "0-40", "40-15", "15-40", "40-30", "30-40"},
    "deuce": {"40-40"},
    "advantage": {"AD-40", "40-AD"},
}
REG_GROUP_REF = "early"
REG_GROUP_LEVELS = ["thirty", "forty", "deuce", "advantage"]

SPO_LEVELS = ["p1", "p2"]
TB_STATE_LEVELS = ["one_at_target", "both_at_target"]
TB_SPO_LEVELS = ["p1", "p2"]


def safe_state(s: str) -> str:
    return s.replace("-", "_").replace(" ", "_")


def write_csv(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", default="autonomous")
    args = ap.parse_args()

    run = args.run_id
    audit = ROOT / "results" / "execution" / run / "audit"
    derived = ROOT / "data" / "derived" / run
    derived.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(RAW, dtype=str, keep_default_na=False)
    df["source_row"] = np.arange(len(df), dtype=int)
    for c in NUMERIC_FIELDS:
        df[c] = pd.to_numeric(df[c], errors="coerce")

    df = df.sort_values(
        ["match_id", "set_no", "game_no", "point_no", "source_row"],
        kind="mergesort",
    ).reset_index(drop=True)

    # ---- target ---------------------------------------------------------
    winners = {}
    for (m, s), g in df.groupby(["match_id", "set_no"], sort=False):
        nz = g.loc[g["set_victor"] != 0, "set_victor"]
        if len(nz) != 1:
            raise SystemExit(f"STOP: set label failure at {m} set {s}")
        winners[(m, s)] = int(nz.iloc[0])
    df["set_winner"] = [winners[(m, s)] for m, s in zip(df["match_id"], df["set_no"])]
    df["y_set_p1"] = (df["set_winner"] == 1).astype(int)

    # ---- tie-break flag and score features ------------------------------
    is_tb = ((df["p1_games"] == 6) & (df["p2_games"] == 6))
    df["is_tiebreak"] = is_tb.astype(int)
    df["is_deciding_set"] = (df["set_no"] == 5).astype(int)
    df["tb_target_T"] = np.where(df["set_no"] == 5, 10, 7).astype(int)

    tb_p1 = pd.to_numeric(df["p1_score"], errors="coerce")
    tb_p2 = pd.to_numeric(df["p2_score"], errors="coerce")
    df["tb_p1_points"] = np.where(is_tb, tb_p1, 0).astype(int)
    df["tb_p2_points"] = np.where(is_tb, tb_p2, 0).astype(int)
    df["tb_point_diff"] = df["tb_p1_points"] - df["tb_p2_points"]

    # ---- regular point state -------------------------------------------
    df["point_state_reg"] = np.where(
        is_tb, "TB", df["p1_score"].astype(str) + "-" + df["p2_score"].astype(str)
    )
    observed = set(df.loc[~is_tb, "point_state_reg"].unique())
    unknown = observed - set(POINT_STATES)
    if unknown:
        raise SystemExit(f"STOP: unknown regular score states: {sorted(unknown)}")

    reg_group = pd.Series("TB", index=df.index)
    for name, members in REG_GROUPS.items():
        reg_group.loc[df["point_state_reg"].isin(members)] = name
    df["reg_state_group"] = reg_group

    # ---- set-point owner (regular games) --------------------------------
    p1_score = df["p1_score"].astype(str)
    p2_score = df["p2_score"].astype(str)
    p1_game_point = (p1_score == "AD") | (
        (p1_score == "40") & p2_score.isin(["0", "15", "30"])
    )
    p2_game_point = (p2_score == "AD") | (
        (p2_score == "40") & p1_score.isin(["0", "15", "30"])
    )
    p1_set_point = (
        (~is_tb) & p1_game_point
        & (df["p1_games"] >= 5) & (df["p1_games"] > df["p2_games"])
    )
    p2_set_point = (
        (~is_tb) & p2_game_point
        & (df["p2_games"] >= 5) & (df["p2_games"] > df["p1_games"])
    )
    df["set_point_owner"] = np.select(
        [p1_set_point, p2_set_point], ["p1", "p2"], default="none"
    )

    # ---- tie-break state groups ----------------------------------------
    T = df["tb_target_T"]
    p1_at = df["tb_p1_points"] >= (T - 1)
    p2_at = df["tb_p2_points"] >= (T - 1)
    df["tb_state_group"] = np.select(
        [is_tb & p1_at & p2_at, is_tb & (p1_at ^ p2_at)],
        ["tb_both_at_target", "tb_one_at_target"],
        default="tb_early",
    )
    tb_p1_sp = is_tb & (df["tb_p1_points"] >= (T - 1)) & (df["tb_point_diff"] >= 1)
    tb_p2_sp = is_tb & (df["tb_p2_points"] >= (T - 1)) & (df["tb_point_diff"] <= -1)
    df["tb_set_point_owner"] = np.select(
        [tb_p1_sp, tb_p2_sp], ["p1", "p2"], default="none"
    )

    # ---- prior and rolling shares --------------------------------------
    df["pv_code"] = (df["point_victor"] == 1).astype(int)
    df["pv_code2"] = (df["point_victor"] == 2).astype(int)
    df["cum_p1"] = df.groupby("match_id")["pv_code"].cumsum()
    df["cum_p2"] = df.groupby("match_id")["pv_code2"].cumsum()
    df["prior_p1_wins"] = df["cum_p1"] - df["pv_code"]
    df["prior_p2_wins"] = df["cum_p2"] - df["pv_code2"]
    df["prior_points"] = df["prior_p1_wins"] + df["prior_p2_wins"]
    df["prior_share"] = np.where(
        df["prior_points"] > 0,
        df["prior_p1_wins"] / df["prior_points"].replace(0, np.nan),
        np.nan,
    )
    df["roll5_share"] = df.groupby("match_id")["pv_code"].transform(
        lambda s: s.shift(1).rolling(5, min_periods=5).mean()
    )

    # ---- one-hot columns ------------------------------------------------
    feature_cols = []

    for state in POINT_STATES:
        if state == POINT_STATE_REF:
            continue
        col = "psr_" + safe_state(state)
        df[col] = ((df["point_state_reg"] == state) & (~is_tb)).astype(int)
        feature_cols.append(col)

    for level in REG_GROUP_LEVELS:
        col = "rsg_" + level
        df[col] = (df["reg_state_group"] == level).astype(int)
        feature_cols.append(col)

    for level in SPO_LEVELS:
        col = "spo_" + level
        df[col] = (df["set_point_owner"] == level).astype(int)
        feature_cols.append(col)

    for level in TB_STATE_LEVELS:
        col = "tbsg_" + level
        df[col] = (df["tb_state_group"] == "tb_" + level).astype(int)
        feature_cols.append(col)

    for level in TB_SPO_LEVELS:
        col = "tbspo_" + level
        df[col] = (df["tb_set_point_owner"] == level).astype(int)
        feature_cols.append(col)

    # ---- interactions ---------------------------------------------------
    df["server_p1"] = (df["server"] == 1).astype(int)

    for level in REG_GROUP_LEVELS:
        col = f"rsg_{level}_x_server"
        df[col] = df[f"rsg_{level}"] * df["server_p1"]
        feature_cols.append(col)

    for level in REG_GROUP_LEVELS:
        for spo in SPO_LEVELS:
            col = f"rsg_{level}_x_spo_{spo}"
            df[col] = df[f"rsg_{level}"] * df[f"spo_{spo}"]
            feature_cols.append(col)

    df["tb_point_diff_x_server"] = df["tb_point_diff"] * df["server_p1"]
    feature_cols.append("tb_point_diff_x_server")

    for level in TB_STATE_LEVELS:
        for spo in TB_SPO_LEVELS:
            col = f"tbsg_{level}_x_tbspo_{spo}"
            df[col] = df[f"tbsg_{level}"] * df[f"tbspo_{spo}"]
            feature_cols.append(col)

    # numeric main effects
    numeric_cols = [
        "p1_games", "p2_games", "p1_sets", "p2_sets", "set_no",
        "server_p1", "is_tiebreak", "is_deciding_set", "tb_target_T",
        "tb_p1_points", "tb_p2_points", "tb_point_diff",
        "prior_share", "roll5_share",
    ]
    feature_cols = numeric_cols + feature_cols

    # ---- first-five-point exclusion ------------------------------------
    df["match_point_index"] = df.groupby("match_id").cumcount()
    n_before = len(df)
    model = df.loc[df["match_point_index"] >= 5].copy()
    n_after = len(model)
    print(f"rows before first-five exclusion: {n_before}")
    print(f"rows after first-five exclusion:  {n_after}")
    print(f"dropped: {n_before - n_after} (first five points of every match)")

    # ---- save model table ----------------------------------------------
    id_cols = [
        "source_row", "match_id", "game_no", "point_no",
        "set_winner", "y_set_p1",
    ]
    out_cols = id_cols + feature_cols
    model_out = model[out_cols].copy()
    write_csv(model_out, derived / "model_table.csv")

    # ---- feature checks -------------------------------------------------
    checks = []

    def add(check, n_rows, n_fail, details=""):
        checks.append({
            "check": check, "n_rows": int(n_rows), "n_fail": int(n_fail),
            "pass": bool(n_fail == 0), "details": details,
        })

    model_features = model[feature_cols]
    add("no_missing_model_features", len(model), int(model_features.isna().sum().sum()))
    add("prior_share_in_0_1", len(model),
        int(((model["prior_share"] < 0) | (model["prior_share"] > 1)).sum()))
    add("roll5_share_in_0_1", len(model),
        int(((model["roll5_share"] < 0) | (model["roll5_share"] > 1)).sum()))

    # y constant within set
    ybad = int((model.groupby(["match_id", "set_no"])["y_set_p1"].nunique() != 1).sum())
    add("target_constant_within_set", model.groupby(["match_id", "set_no"]).ngroups, ybad)

    # tie-break zeroing, but preserve tb_target_T and is_deciding_set
    tb = model["is_tiebreak"] == 1
    psr_cols = [c for c in feature_cols if c.startswith("psr_")]
    rsg_cols = [c for c in feature_cols if c.startswith("rsg_") and "_x_" not in c]
    add("tiebreak_regular_score_dummies_zero", int(tb.sum()),
        int(model.loc[tb, psr_cols].sum().sum()))
    add("tiebreak_regular_group_dummies_zero", int(tb.sum()),
        int(model.loc[tb, rsg_cols].sum().sum()))
    add("tiebreak_regular_setpoint_dummies_zero", int(tb.sum()),
        int(model.loc[tb, ["spo_p1", "spo_p2"]].sum().sum()))
    add("tiebreak_target_T_preserved", len(model),
        int((model["tb_target_T"] != np.where(model["set_no"] == 5, 10, 7)).sum()))
    add("deciding_set_preserved", len(model),
        int((model["is_deciding_set"] != (model["set_no"] == 5).astype(int)).sum()))

    # non-tie-break rows: tie-break features zero / none
    non_tb = ~tb
    add("non_tiebreak_tb_points_zero", int(non_tb.sum()),
        int(model.loc[non_tb, ["tb_p1_points", "tb_p2_points", "tb_point_diff"]].abs().sum().sum()))
    add("non_tiebreak_tb_state_dummies_zero", int(non_tb.sum()),
        int(model.loc[non_tb, ["tbsg_one_at_target", "tbsg_both_at_target"]].sum().sum()))
    add("non_tiebreak_tb_setpoint_dummies_zero", int(non_tb.sum()),
        int(model.loc[non_tb, ["tbspo_p1", "tbspo_p2"]].sum().sum()))

    # one-hot sums
    for group, cols in [
        ("point_state_reg", psr_cols),
        ("reg_state_group", rsg_cols),
        ("set_point_owner", ["spo_p1", "spo_p2"]),
        ("tb_state_group", ["tbsg_one_at_target", "tbsg_both_at_target"]),
        ("tb_set_point_owner", ["tbspo_p1", "tbspo_p2"]),
    ]:
        s = model[cols].sum(axis=1)
        add(f"onehot_{group}_sum_le_1", len(model), int((s > 1).sum()))

    # recompute shares on a fixed sample
    rng = np.random.default_rng(20261206)
    sample_idx = rng.choice(model.index.to_numpy(), size=min(300, len(model)), replace=False)
    bad_prior = bad_roll = 0
    for idx in sample_idx:
        row = df.loc[idx]
        prior = df[(df["match_id"] == row["match_id"]) & (df.index < idx)]
        p1w = int((prior["point_victor"] == 1).sum())
        p2w = int((prior["point_victor"] == 2).sum())
        if p1w + p2w > 0:
            if abs(p1w / (p1w + p2w) - row["prior_share"]) > 1e-12:
                bad_prior += 1
        last5 = prior["point_victor"].tail(5)
        if len(last5) == 5:
            val = float((last5 == 1).mean())
            if abs(val - row["roll5_share"]) > 1e-12:
                bad_roll += 1
    add("prior_share_recompute_sample", len(sample_idx), bad_prior)
    add("roll5_share_recompute_sample", len(sample_idx), bad_roll)

    # current point never used
    add("prior_share_uses_prior_only", len(model),
        int((model["prior_points"] < 5).sum()))
    add("roll5_share_uses_prior_only", len(model),
        int(model["roll5_share"].isna().sum()))

    checks_df = pd.DataFrame(checks)
    write_csv(checks_df, audit / "feature_checks.csv")
    print("\nFeature checks:")
    print(checks_df.to_string(index=False))

    # ---- feature dictionary --------------------------------------------
    defs = {
        "p1_games": ("numeric", "Absolute games won by player1 in the current set at the start of the point.", "M0,M1", ""),
        "p2_games": ("numeric", "Absolute games won by player2 in the current set at the start of the point.", "M0,M1", ""),
        "p1_sets": ("numeric", "Completed sets won by player1 before the point.", "M0,M1", ""),
        "p2_sets": ("numeric", "Completed sets won by player2 before the point.", "M0,M1", ""),
        "set_no": ("numeric", "Set index.", "M0,M1", ""),
        "server_p1": ("binary", "1 if player1 serves at the start of the point.", "M0,M1", ""),
        "is_tiebreak": ("binary", "1 if games are 6-6 (tie-break game).", "M0,M1", ""),
        "is_deciding_set": ("binary", "1 if set_no == 5.", "M0,M1", ""),
        "tb_target_T": ("numeric", "7 for sets 1-4, 10 for set 5; preserved for all rows.", "M0,M1", ""),
        "tb_p1_points": ("numeric", "Numeric tie-break points for player1; 0 outside tie-breaks.", "M0,M1", ""),
        "tb_p2_points": ("numeric", "Numeric tie-break points for player2; 0 outside tie-breaks.", "M0,M1", ""),
        "tb_point_diff": ("numeric", "tb_p1_points - tb_p2_points.", "M0,M1", ""),
        "prior_share": ("numeric", "Strictly earlier player1 point wins / strictly earlier completed points in the match.", "M0,M1", ""),
        "roll5_share": ("numeric", "Mean of the previous five completed point outcomes (1=player1, 0=player2).", "M1", ""),
        "tb_point_diff_x_server": ("interaction", "tb_point_diff x server_p1.", "M0,M1", ""),
    }
    dict_rows = []
    for c in feature_cols:
        if c in defs:
            typ, d, models, ref = defs[c]
        elif c.startswith("psr_"):
            typ, d, models, ref = "one-hot", "Regular-game point-state dummy.", "M0,M1", POINT_STATE_REF
        elif c.startswith("rsg_") and "_x_spo_" in c:
            typ, d, models, ref = "interaction", "reg_state_group dummy x set_point_owner dummy.", "M0,M1", ""
        elif c.startswith("rsg_") and c.endswith("_x_server"):
            typ, d, models, ref = "interaction", "reg_state_group dummy x server_p1.", "M0,M1", ""
        elif c.startswith("rsg_"):
            typ, d, models, ref = "one-hot", "Collapsed regular-game state group dummy.", "M0,M1", REG_GROUP_REF
        elif c.startswith("spo_"):
            typ, d, models, ref = "one-hot", "Regular-game set-point owner dummy.", "M0,M1", "none"
        elif c.startswith("tbsg_") and "_x_tbspo_" in c:
            typ, d, models, ref = "interaction", "tb_state_group dummy x tb_set_point_owner dummy.", "M0,M1", ""
        elif c.startswith("tbsg_"):
            typ, d, models, ref = "one-hot", "Tie-break state group dummy.", "M0,M1", "tb_early"
        elif c.startswith("tbspo_"):
            typ, d, models, ref = "one-hot", "Tie-break set-point owner dummy.", "M0,M1", "none"
        else:
            typ, d, models, ref = "other", "", "M0,M1", ""
        dict_rows.append({"column": c, "type": typ, "definition": d,
                          "models": models, "reference": ref})
    write_csv(pd.DataFrame(dict_rows), audit / "feature_dictionary.csv")

    # ---- row counts -----------------------------------------------------
    rc_path = audit / "row_counts.csv"
    rc = pd.read_csv(rc_path) if rc_path.exists() else pd.DataFrame()
    if len(rc):
        rc = rc[~(
            (rc.get("script") == "02_build_model_table.py")
            & (rc.get("stage") == "first_five_points_exclusion")
        )]
    new = pd.DataFrame([{
        "stage": "first_five_points_exclusion",
        "n_before": n_before, "n_after": n_after,
        "n_dropped": n_before - n_after,
        "reason": "both M0 and M1 require five prior completed points for roll5_share and a comparable sample",
        "script": "02_build_model_table.py",
    }])
    rc = pd.concat([rc, new], ignore_index=True) if len(rc) else new
    write_csv(rc, rc_path)

    # ---- console summary ------------------------------------------------
    print(f"\nmodel rows: {len(model)}; matches: {model['match_id'].nunique()}")
    print(f"features: {len(feature_cols)} (M0: {len(feature_cols)-1}, M1: {len(feature_cols)})")
    print(f"saved: {derived / 'model_table.csv'}")

    if not checks_df["pass"].all():
        print("\nSTOP: feature check failure; no model will be fitted.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
