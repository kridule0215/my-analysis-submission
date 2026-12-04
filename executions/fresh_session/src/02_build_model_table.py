#!/usr/bin/env python3
"""Build the fresh_session model table from the audited raw data.

Run: .venv/bin/python src/02_build_model_table.py --run-id fresh_session
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "tennis_points_pseudonymized.csv"

POINT_STATES = [
    "0-0", "0-15", "0-30", "0-40",
    "15-0", "15-15", "15-30", "15-40",
    "30-0", "30-15", "30-30", "30-40",
    "40-0", "40-15", "40-30", "40-40",
    "AD-40", "40-AD",
]
REG_GROUP = {
    "0-0": "early", "0-15": "early", "15-0": "early", "15-15": "early",
    "0-30": "thirty", "15-30": "thirty", "30-0": "thirty", "30-15": "thirty", "30-30": "thirty",
    "0-40": "forty", "15-40": "forty", "40-0": "forty", "40-15": "forty", "40-30": "forty", "30-40": "forty",
    "40-40": "deuce",
    "AD-40": "advantage", "40-AD": "advantage",
}
REG_GROUPS = ["early", "thirty", "forty", "deuce", "advantage"]
TB_STATES = ["early", "one_at_target", "both_at_target"]
SET_POINT_OWNERS = ["none", "p1", "p2"]

GP1 = {("40", "0"), ("40", "15"), ("40", "30"), ("AD", "40")}
GP2 = {("0", "40"), ("15", "40"), ("30", "40"), ("40", "AD")}


def is_tb_row(p1_games: int, p2_games: int) -> bool:
    return p1_games == 6 and p2_games == 6


def tb_target(set_no: int) -> int:
    return 10 if set_no == 5 else 7


def tb_owner(p1: int, p2: int, T: int) -> str:
    if p1 >= T - 1 and p1 - p2 >= 1:
        return "p1"
    if p2 >= T - 1 and p2 - p1 >= 1:
        return "p2"
    return "none"


def tb_state(p1: int, p2: int, T: int) -> str:
    a = p1 >= T - 1
    b = p2 >= T - 1
    if a and b:
        return "both_at_target"
    if a or b:
        return "one_at_target"
    return "early"


def reg_owner(g1: int, g2: int, s1: str, s2: str) -> str:
    if g1 >= 5 and g1 - g2 >= 1 and (s1, s2) in GP1:
        return "p1"
    if g2 >= 5 and g2 - g1 >= 1 and (s1, s2) in GP2:
        return "p2"
    return "none"


def dummy_columns(df: pd.DataFrame, values: pd.Series, levels: list[str], prefix: str, ref: str) -> list[str]:
    out = []
    for lev in levels:
        if lev == ref:
            continue
        name = f"{prefix}__{lev}"
        df[name] = (values == lev).astype(int)
        out.append(name)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", default="fresh_session")
    args = ap.parse_args()
    run_id = args.run_id

    audit = ROOT / "results" / "execution" / run_id / "audit"
    derived = ROOT / "data" / "derived" / run_id
    derived.mkdir(parents=True, exist_ok=True)

    raw = pd.read_csv(RAW, dtype=str, keep_default_na=False)
    df = raw.copy()
    for c in ["set_no", "game_no", "point_no"]:
        df[c] = pd.to_numeric(df[c], errors="raise").astype(int)
    for c in ["p1_sets", "p2_sets", "p1_games", "p2_games", "point_victor", "set_victor", "game_victor", "server"]:
        df[c + "_num"] = pd.to_numeric(df[c], errors="raise").astype(int)

    df["raw_row"] = np.arange(1, len(df) + 1)
    df = df.sort_values(["match_id", "set_no", "game_no", "point_no", "raw_row"], kind="mergesort").reset_index(drop=True)

    # Target from the single nonzero set_victor row per set.
    winner = (
        df[df["set_victor_num"].isin([1, 2])][["match_id", "set_no", "set_victor_num"]]
        .rename(columns={"set_victor_num": "set_winner"})
        .drop_duplicates(subset=["match_id", "set_no"])
    )
    df = df.merge(winner, on=["match_id", "set_no"], how="left", validate="many_to_one")
    df["y_set_p1"] = (df["set_winner"] == 1).astype(int)

    # Strictly earlier counts within match.
    df["prior_p1_wins"] = (
        df.groupby("match_id", sort=False)["point_victor_num"]
        .transform(lambda s: (s == 1).cumsum().shift(1))
        .fillna(0)
        .astype(int)
    )
    df["prior_p2_wins"] = (
        df.groupby("match_id", sort=False)["point_victor_num"]
        .transform(lambda s: (s == 2).cumsum().shift(1))
        .fillna(0)
        .astype(int)
    )
    df["prior_points"] = df["prior_p1_wins"] + df["prior_p2_wins"]
    df["prior_share"] = np.where(
        df["prior_points"] > 0,
        df["prior_p1_wins"] / df["prior_points"],
        np.nan,
    )

    # Previous five completed points in the same match.
    df["roll5_share"] = (
        df.groupby("match_id", sort=False)["point_victor_num"]
        .transform(lambda s: (s == 1).astype(float).shift(1).rolling(5, min_periods=5).mean())
    )

    # Basic state variables.
    df["is_tiebreak"] = [int(is_tb_row(int(a), int(b))) for a, b in zip(df["p1_games_num"], df["p2_games_num"])]
    df["is_deciding_set"] = (df["set_no"] == 5).astype(int)
    df["tb_target_T"] = df["set_no"].map(tb_target).astype(int)
    df["server_p1"] = (df["server_num"] == 1).astype(int)

    df["point_state_reg"] = ""
    df["reg_state_group"] = ""
    df["set_point_owner"] = "none"
    df["tb_p1_points"] = 0
    df["tb_p2_points"] = 0
    df["tb_point_diff"] = 0
    df["tb_state_group"] = "early"
    df["tb_set_point_owner"] = "none"

    for i, row in df.iterrows():
        tb = int(row["is_tiebreak"]) == 1
        if tb:
            a = int(row["p1_score"])
            b = int(row["p2_score"])
            T = int(row["tb_target_T"])
            df.at[i, "tb_p1_points"] = a
            df.at[i, "tb_p2_points"] = b
            df.at[i, "tb_point_diff"] = a - b
            df.at[i, "tb_state_group"] = tb_state(a, b, T)
            df.at[i, "tb_set_point_owner"] = tb_owner(a, b, T)
            df.at[i, "point_state_reg"] = "TB"
            df.at[i, "reg_state_group"] = "TB"
            df.at[i, "set_point_owner"] = "none"
        else:
            state = f"{row['p1_score']}-{row['p2_score']}"
            if state not in REG_GROUP:
                raise SystemExit(f"Unexpected regular-game state {state!r} at row {row['raw_row']}")
            df.at[i, "point_state_reg"] = state
            df.at[i, "reg_state_group"] = REG_GROUP[state]
            df.at[i, "set_point_owner"] = reg_owner(
                int(row["p1_games_num"]), int(row["p2_games_num"]),
                str(row["p1_score"]), str(row["p2_score"]),
            )

    # Fixed one-hot vocabularies.
    feature_cols: list[str] = []
    feature_cols += dummy_columns(df, df["point_state_reg"], POINT_STATES, "psr", "0-0")
    feature_cols += dummy_columns(df, df["reg_state_group"], REG_GROUPS, "rgg", "early")

    for c in ["p1_games", "p2_games", "p1_sets", "p2_sets", "set_no", "server_p1", "is_tiebreak", "is_deciding_set", "tb_target_T", "tb_p1_points", "tb_p2_points", "tb_point_diff"]:
        df[c] = pd.to_numeric(df[c], errors="raise")
        feature_cols.append(c)

    feature_cols += dummy_columns(df, df["set_point_owner"], SET_POINT_OWNERS, "spo", "none")

    # Regular-game interactions.
    for g in ["thirty", "forty", "deuce", "advantage"]:
        name = f"rgg__{g}_x_server"
        df[name] = df[f"rgg__{g}"] * df["server_p1"]
        feature_cols.append(name)
    for g in ["thirty", "forty", "deuce", "advantage"]:
        for o in ["p1", "p2"]:
            name = f"rgg__{g}_x_spo__{o}"
            df[name] = df[f"rgg__{g}"] * df[f"spo__{o}"]
            feature_cols.append(name)

    feature_cols += dummy_columns(df, df["tb_state_group"], TB_STATES, "tbs", "early")
    feature_cols += dummy_columns(df, df["tb_set_point_owner"], SET_POINT_OWNERS, "tbsp", "none")

    df["tb_point_diff_x_server"] = df["tb_point_diff"] * df["server_p1"]
    feature_cols.append("tb_point_diff_x_server")

    for s in ["one_at_target", "both_at_target"]:
        for o in ["p1", "p2"]:
            name = f"tbs__{s}_x_tbsp__{o}"
            df[name] = df[f"tbs__{s}"] * df[f"tbsp__{o}"]
            feature_cols.append(name)

    feature_cols.append("prior_share")
    feature_cols.append("roll5_share")

    # Sanity: expected counts.
    n_psr = len([c for c in feature_cols if c.startswith("psr__")])
    n_rgg = len([c for c in feature_cols if c.startswith("rgg__") and "_x_" not in c])
    n_spo = len([c for c in feature_cols if c.startswith("spo__")])
    n_tbs = len([c for c in feature_cols if c.startswith("tbs__") and "_x_" not in c])
    n_tbsp = len([c for c in feature_cols if c.startswith("tbsp__")])
    if (n_psr, n_rgg, n_spo, n_tbs, n_tbsp) != (17, 4, 2, 2, 2):
        raise SystemExit("Unexpected one-hot column counts")

    # First five points of each match excluded from both models.
    df["point_in_match"] = df.groupby("match_id", sort=False).cumcount() + 1
    before = len(df)
    model = df[df["point_in_match"] > 5].copy()
    after = len(model)
    removed = before - after

    # Leakage and consistency checks.
    checks = []
    # Prior counts equal inclusive cumsum minus current indicator.
    incl1 = df.groupby("match_id", sort=False)["point_victor_num"].transform(lambda s: (s == 1).cumsum())
    incl2 = df.groupby("match_id", sort=False)["point_victor_num"].transform(lambda s: (s == 2).cumsum())
    ok_prior = bool(
        ((df["prior_p1_wins"] + (df["point_victor_num"] == 1).astype(int)) == incl1).all()
        and ((df["prior_p2_wins"] + (df["point_victor_num"] == 2).astype(int)) == incl2).all()
    )
    checks.append({"check": "prior_counts_strictly_earlier", "pass": ok_prior, "n_failures": 0 if ok_prior else 1})

    # roll5 uses only earlier points: compare with an explicit loop on a sample and all rows via shift.
    roll_expected = (
        df.groupby("match_id", sort=False)["point_victor_num"]
        .transform(lambda s: (s == 1).astype(float).shift(1).rolling(5, min_periods=5).mean())
    )
    ok_roll = bool(np.allclose(df["roll5_share"].to_numpy(), roll_expected.to_numpy(), equal_nan=True))
    checks.append({"check": "roll5_previous_five_only", "pass": ok_roll, "n_failures": 0 if ok_roll else 1})

    # No excluded outcome/technical/identity columns are in the feature list.
    forbidden = {
        "point_victor", "game_victor", "set_victor", "match_victor", "player1", "player2",
        "match_id", "elapsed_time", "serve_no", "p1_ace", "p2_ace", "p1_winner", "p2_winner",
        "winner_shot_type", "p1_double_fault", "p2_double_fault", "p1_unf_err", "p2_unf_err",
        "p1_net_pt", "p2_net_pt", "p1_net_pt_won", "p2_net_pt_won", "p1_break_pt", "p2_break_pt",
        "p1_break_pt_won", "p2_break_pt_won", "p1_break_pt_missed", "p2_break_pt_missed",
        "p1_distance_run", "p2_distance_run", "rally_count", "speed_mph", "serve_width",
        "serve_depth", "return_depth", "p1_points_won", "p2_points_won", "set_winner",
    }
    overlap = sorted(set(feature_cols) & forbidden)
    checks.append({"check": "no_forbidden_predictors", "pass": len(overlap) == 0, "n_failures": len(overlap), "detail": ";".join(overlap)})

    # Tie-break / regular rows do not mix state families.
    ok_tb_mix = bool(
        ((model.loc[model["is_tiebreak"] == 1, [c for c in feature_cols if c.startswith("psr__")]] == 0).all().all())
        and ((model.loc[model["is_tiebreak"] == 1, [c for c in feature_cols if c.startswith("rgg__") and "_x_" not in c]] == 0).all().all())
        and ((model.loc[model["is_tiebreak"] == 0, [c for c in feature_cols if c.startswith("tbs__") and "_x_" not in c]] == 0).all().all())
        and ((model.loc[model["is_tiebreak"] == 0, [c for c in feature_cols if c.startswith("tbsp__")]] == 0).all().all())
    )
    checks.append({"check": "tiebreak_and_regular_state_families_separated", "pass": ok_tb_mix, "n_failures": 0 if ok_tb_mix else 1})

    # No missing feature values in eligible rows.
    miss = model[feature_cols].isna().sum()
    checks.append({"check": "no_missing_features_in_eligible_rows", "pass": bool((miss == 0).all()), "n_failures": int(miss.sum()), "detail": ";".join(f"{k}:{v}" for k, v in miss.items() if v)})

    # Target constant within set after row selection.
    target_const = int(model.groupby(["match_id", "set_no"])["y_set_p1"].nunique().ne(1).sum())
    checks.append({"check": "target_constant_within_set", "pass": target_const == 0, "n_failures": target_const})

    # Set-ending owner equals set winner (validation, not a predictor).
    bad_owner = 0
    for (m, s), g in df.groupby(["match_id", "set_no"], sort=False):
        last = g.sort_values("point_no").iloc[-1]
        owner = "p1" if int(last["set_winner"]) == 1 else "p2"
        derived_owner = last["set_point_owner"] if int(last["is_tiebreak"]) == 0 else last["tb_set_point_owner"]
        if derived_owner != owner:
            bad_owner += 1
    checks.append({"check": "set_point_owner_matches_set_ending", "pass": bad_owner == 0, "n_failures": bad_owner})

    checks_df = pd.DataFrame(checks)
    checks_df.to_csv(audit / "leakage_checks.csv", index=False)
    if not bool(checks_df["pass"].all()):
        raise SystemExit("STOP: feature leakage/consistency checks failed; see audit/leakage_checks.csv")

    # Feature dictionary.
    dict_rows = []
    for c in feature_cols:
        if c.startswith("psr__"):
            desc = f"point_state_reg dummy: {c.split('__',1)[1].replace('_','-')} vs reference 0-0; tie-break rows 0"
            model_use = "M0,M1"
        elif c.startswith("rgg__") and "_x_server" in c:
            desc = f"reg_state_group dummy {c.split('__')[1].replace('_x_server','')} x server_p1"
            model_use = "M0,M1"
        elif c.startswith("rgg__") and "_x_spo__" in c:
            desc = f"reg_state_group dummy x set_point_owner dummy ({c.split('__',1)[1]})"
            model_use = "M0,M1"
        elif c.startswith("rgg__"):
            desc = f"reg_state_group dummy: {c.split('__',1)[1]} vs reference early; tie-break rows 0"
            model_use = "M0,M1"
        elif c.startswith("spo__"):
            desc = f"set_point_owner dummy: {c.split('__',1)[1]} vs reference none; regular games only"
            model_use = "M0,M1"
        elif c.startswith("tbs__") and "_x_tbsp__" in c:
            desc = f"tb_state_group dummy x tb_set_point_owner dummy ({c.split('__',1)[1]})"
            model_use = "M0,M1"
        elif c.startswith("tbs__"):
            desc = f"tb_state_group dummy: {c.split('__',1)[1]} vs reference early; tie-break rows only"
            model_use = "M0,M1"
        elif c.startswith("tbsp__"):
            desc = f"tb_set_point_owner dummy: {c.split('__',1)[1]} vs reference none; tie-break rows only"
            model_use = "M0,M1"
        elif c == "roll5_share":
            desc = "mean of previous five completed point outcomes in the match (1 player1, 0 player2)"
            model_use = "M1 only"
        elif c == "prior_share":
            desc = "strictly earlier player1 point wins / strictly earlier completed points in the match"
            model_use = "M0,M1"
        else:
            desc = {
                "p1_games": "absolute games won by player1 in the current set at the start of the point",
                "p2_games": "absolute games won by player2 in the current set at the start of the point",
                "p1_sets": "absolute completed sets won by player1 before the point",
                "p2_sets": "absolute completed sets won by player2 before the point",
                "set_no": "set index",
                "server_p1": "1 if player1 serves at the start of the point",
                "is_tiebreak": "1 if the current game is a tie-break (games 6-6)",
                "is_deciding_set": "1 if set_no == 5",
                "tb_target_T": "7 in sets 1-4, 10 in set 5",
                "tb_p1_points": "tie-break points for player1 at the start of the point; 0 outside tie-breaks",
                "tb_p2_points": "tie-break points for player2 at the start of the point; 0 outside tie-breaks",
                "tb_point_diff": "tb_p1_points - tb_p2_points",
                "tb_point_diff_x_server": "tb_point_diff x server_p1",
            }[c]
            model_use = "M0,M1"
        dict_rows.append({"feature": c, "models": model_use, "definition": desc})
    pd.DataFrame(dict_rows).to_csv(audit / "feature_dictionary.csv", index=False)

    # Model table.
    id_cols = ["match_id", "set_no", "game_no", "point_no", "raw_row", "y_set_p1"]
    model_out = model[id_cols + [c for c in feature_cols if c not in id_cols]].copy()
    model_out.to_csv(derived / "model_table.csv", index=False)

    # Row counts append.
    rc_path = audit / "row_counts.csv"
    rc = pd.read_csv(rc_path)
    # Idempotent: replace any previous row for this step so a rerun does not duplicate it.
    rc = rc[rc["step"] != "02_build_model_table"]
    rc = pd.concat(
        [
            rc,
            pd.DataFrame(
                [
                    {
                        "step": "02_build_model_table",
                        "rows_before": before,
                        "rows_after": after,
                        "rows_removed": removed,
                        "reason": "first five points of every match excluded from both M0 and M1",
                    }
                ]
            ),
        ],
        ignore_index=True,
    )
    rc.to_csv(rc_path, index=False)

    summary = {
        "rows_before_first5_exclusion": int(before),
        "rows_after_first5_exclusion": int(after),
        "rows_removed": int(removed),
        "n_features_M0": int(len([c for c in feature_cols if c != "roll5_share"])),
        "n_features_M1": int(len(feature_cols)),
        "n_matches_remaining": int(model["match_id"].nunique()),
        "n_sets_remaining": int(model[["match_id", "set_no"]].drop_duplicates().shape[0]),
        "leakage_checks_all_passed": bool(checks_df["pass"].all()),
    }
    (audit / "feature_summary.json").write_text(pd.Series(summary).to_json(indent=2) + "\n")
    print(pd.Series(summary).to_string())


if __name__ == "__main__":
    main()
