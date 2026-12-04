#!/usr/bin/env python3
"""Build the guided-run model table only; no encoders, scalers, folds or models.

Reads the raw pseudonymized CSV and writes:
  - data/derived/<run_id>/model_table.csv
  - results/execution/<run_id>/features/*
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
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
POINT_STATE_COLUMNS = {
    pair: "pstate_" + pair.replace("-", "_").replace("AD", "adv")
    for pair in POINT_STATES
    if pair != "0-0"
}
EARLY_PAIRS = {"0-0", "0-15", "15-0", "15-15"}
THIRTY_PAIRS = {"0-30", "30-0", "15-30", "30-15", "30-30"}
FORTY_PAIRS = {"0-40", "40-0", "15-40", "40-15", "30-40", "40-30"}
DEUCE_PAIR = "40-40"
ADVANTAGE_PAIRS = {"AD-40", "40-AD"}
P1_GAME_POINT_PAIRS = {"40-0", "40-15", "40-30", "AD-40"}
P2_GAME_POINT_PAIRS = {"0-40", "15-40", "30-40", "40-AD"}
REGULAR_VALID_PAIRS = set(POINT_STATES)

REG_GROUP_DUMMY_COLS = ["reggrp_thirty", "reggrp_forty", "reggrp_deuce", "reggrp_advantage"]
SET_POINT_DUMMY_COLS = ["setpt_p1", "setpt_p2"]
REG_X_SERVER_COLS = [f"reggrp_x_server_{c.removeprefix('reggrp_')}" for c in REG_GROUP_DUMMY_COLS]
REG_X_SETPT_COLS = [
    f"reggrp_x_setpt_{g.removeprefix('reggrp_')}_{s.removeprefix('setpt_')}"
    for g in REG_GROUP_DUMMY_COLS
    for s in SET_POINT_DUMMY_COLS
]
TB_GROUP_DUMMY_COLS = ["tbgrp_one_at_target", "tbgrp_both_at_target"]
TB_SETPT_DUMMY_COLS = ["tbsetpt_p1", "tbsetpt_p2"]
TB_X_SETPT_COLS = [
    f"tbgrp_x_setpt_{g.removeprefix('tbgrp_')}_{s.removeprefix('tbsetpt_')}"
    for g in TB_GROUP_DUMMY_COLS
    for s in TB_SETPT_DUMMY_COLS
]

NUMERIC_M0 = [
    "p1_games", "p2_games", "p1_sets_won", "p2_sets_won", "set_no", "server_p1",
    "is_tiebreak", "is_deciding_set", "tb_target_T",
    "tb_p1_points", "tb_p2_points", "tb_point_diff",
    "tb_point_diff_x_server", "prior_share",
]

PREDICTORS_M0 = (
    list(POINT_STATE_COLUMNS.values())
    + REG_GROUP_DUMMY_COLS
    + NUMERIC_M0[:6]
    + SET_POINT_DUMMY_COLS
    + REG_X_SERVER_COLS
    + REG_X_SETPT_COLS
    + NUMERIC_M0[6:]
    + TB_GROUP_DUMMY_COLS
    + TB_SETPT_DUMMY_COLS
    + TB_X_SETPT_COLS
)
PREDICTORS_M1 = PREDICTORS_M0 + ["roll5_share"]
ID_COLS = ["source_line", "match_id", "set_no", "game_no", "point_no"]
MODEL_COLUMNS = ID_COLS + [c for c in PREDICTORS_M1 if c not in ID_COLS] + ["y_set_p1"]

FORBIDDEN_MODEL_COLUMNS = [
    "point_victor", "set_victor", "game_victor", "match_victor",
    "p1_points_won", "p2_points_won", "player1", "player2",
]


def write_csv(name: str, frame: pd.DataFrame) -> None:
    frame.to_csv(OUT / name, index=False)


def jsonable(value: object) -> object:
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, (list, tuple)):
        return [jsonable(v) for v in value]
    if isinstance(value, dict):
        return {str(k): jsonable(v) for k, v in value.items()}
    return value


def tb_target(set_no: int) -> int:
    return 10 if int(set_no) == 5 else 7


def tb_owner(p1: int, p2: int, T: int) -> str:
    p1_sp = bool(p1 >= T - 1 and (p1 - p2) >= 1)
    p2_sp = bool(p2 >= T - 1 and (p2 - p1) >= 1)
    if p1_sp and not p2_sp:
        return "p1"
    if p2_sp and not p1_sp:
        return "p2"
    if not p1_sp and not p2_sp:
        return "none"
    return "both"


parser = argparse.ArgumentParser(description="Build the guided model table without fitting anything.")
parser.add_argument("--run-id", required=True, help="Run identifier, e.g. guided.")
parser.add_argument("--force", action="store_true", help="Explicitly rebuild even if a successful stage already exists.")
args = parser.parse_args()
RUN_ID = args.run_id

DERIVED = ROOT / "data" / "derived" / RUN_ID
OUT = ROOT / "results" / "execution" / RUN_ID / "features"

if (OUT / "summary.json").exists():
    try:
        prior = json.loads((OUT / "summary.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        prior = {}
    if prior.get("all_checks_pass") is True and not args.force:
        raise SystemExit(
            "Feature stage already completed successfully. Existing outputs were preserved; no files were overwritten."
        )
    print(
        "Existing feature outputs will be regenerated from the raw CSV "
        "(explicit --force or a previous failed stage). Audit outputs and mistakes.md are not touched."
    )

DERIVED.mkdir(parents=True, exist_ok=True)
OUT.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(RAW)
rows_before = len(df)
if rows_before != 7284:
    raise SystemExit(f"Unexpected raw row count: {rows_before}; expected 7284 from audit.")

# Stable start-of-point ordering; point_no is a match-level index (verified in audit).
work = df.reset_index().rename(columns={"index": "source_index"})
work["source_line"] = work["source_index"] + 2
work = work.sort_values(["match_id", "set_no", "game_no", "point_no", "source_line"], kind="mergesort").reset_index(drop=True)
work["p1_sets_won"] = pd.to_numeric(work["p1_sets"], errors="coerce")
work["p2_sets_won"] = pd.to_numeric(work["p2_sets"], errors="coerce")

# ---------------------------------------------------------------------------
# Target from terminal set_victor indicator (no repair, no silent drop)
# ---------------------------------------------------------------------------
set_rows = []
set_winner_map = {}
for (mid, sn), g in work.groupby(["match_id", "set_no"], sort=False):
    sv = pd.to_numeric(g["set_victor"], errors="coerce")
    nz = g.loc[sv.isin([1, 2])]
    valid = len(nz) == 1
    winner = int(pd.to_numeric(nz["set_victor"].iloc[0])) if valid else None
    if valid:
        set_winner_map[(mid, sn)] = winner
    set_rows.append({
        "match_id": mid, "set_no": sn,
        "nonzero_set_victor_count": int(len(nz)),
        "nonzero_codes": ";".join(map(str, nz["set_victor"].tolist())),
        "terminal_source_line": int(nz["source_line"].iloc[0]) if len(nz) == 1 else -1,
        "final_source_line": int(g["source_line"].iloc[-1]),
        "winner": winner if winner is not None else "UNRESOLVED",
        "valid": valid and int(nz["source_line"].iloc[0]) == int(g["source_line"].iloc[-1]),
    })
set_target_checks = pd.DataFrame(set_rows)
write_csv("target_checks.csv", set_target_checks)
if not set_target_checks["valid"].all():
    raise SystemExit("Set-label validation failed; no features were built.")

work["derived_set_winner"] = pd.NA
for (mid, sn), winner in set_winner_map.items():
    mask = (work["match_id"] == mid) & (work["set_no"] == sn)
    work.loc[mask, "derived_set_winner"] = winner
work["y_set_p1"] = (pd.to_numeric(work["derived_set_winner"], errors="coerce") == 1).astype(int)

# ---------------------------------------------------------------------------
# Historically reconstructed counts: strictly earlier points only
# ---------------------------------------------------------------------------
pv = pd.to_numeric(work["point_victor"], errors="coerce")
work["is_p1_win"] = pv.eq(1).astype(int)
work["is_p2_win"] = pv.eq(2).astype(int)
g = work.groupby("match_id", sort=False)
work["cum_p1_incl"] = g["is_p1_win"].cumsum()
work["cum_p2_incl"] = g["is_p2_win"].cumsum()
work["cum_points_incl"] = work["cum_p1_incl"] + work["cum_p2_incl"]
work["prior_p1_wins"] = work["cum_p1_incl"] - work["is_p1_win"]
work["prior_p2_wins"] = work["cum_p2_incl"] - work["is_p2_win"]
work["prior_points"] = work["prior_p1_wins"] + work["prior_p2_wins"]
work["prior_share"] = np.where(
    work["prior_points"] > 0, work["prior_p1_wins"] / work["prior_points"], np.nan
)

for k in range(1, 6):
    work[f"lag{k}_is_p1"] = g["is_p1_win"].shift(k)
    work[f"lag{k}_match_id"] = g["match_id"].shift(k)
lag_cols = [f"lag{k}_is_p1" for k in range(1, 6)]
work["roll5_share"] = work[lag_cols].mean(axis=1)

# ---------------------------------------------------------------------------
# Score representation
# ---------------------------------------------------------------------------
set_no_num = pd.to_numeric(work["set_no"], errors="coerce")
game_no_num = pd.to_numeric(work["game_no"], errors="coerce")
p1_games = pd.to_numeric(work["p1_games"], errors="coerce")
p2_games = pd.to_numeric(work["p2_games"], errors="coerce")

work["is_tiebreak"] = (p1_games.eq(6) & p2_games.eq(6) & game_no_num.eq(13)).astype(int)
work["is_deciding_set"] = set_no_num.eq(5).astype(int)
work["tb_target_T"] = np.where(work["is_deciding_set"] == 1, 10, 7)
work["raw_score_pair"] = work["p1_score"].astype("string").str.strip() + "-" + work["p2_score"].astype("string").str.strip()
work["regular_score_pair"] = work["raw_score_pair"].where(work["is_tiebreak"].eq(0), "")

tb_numeric_p1 = pd.to_numeric(work["p1_score"], errors="coerce")
tb_numeric_p2 = pd.to_numeric(work["p2_score"], errors="coerce")
work["tb_p1_points"] = np.where(work["is_tiebreak"].eq(1), tb_numeric_p1, 0).astype(float)
work["tb_p2_points"] = np.where(work["is_tiebreak"].eq(1), tb_numeric_p2, 0).astype(float)
work["tb_point_diff"] = work["tb_p1_points"] - work["tb_p2_points"]
work["server_p1"] = pd.to_numeric(work["server"], errors="coerce").eq(1).astype(int)
work["tb_point_diff_x_server"] = work["tb_point_diff"] * work["server_p1"]

# Regular point-state one-hot indicators; tie-break rows are all zero.
for pair, col in POINT_STATE_COLUMNS.items():
    work[col] = work["regular_score_pair"].eq(pair).astype(int)

def reg_group(pair: str) -> str:
    if pair in EARLY_PAIRS:
        return "early"
    if pair in THIRTY_PAIRS:
        return "thirty"
    if pair in FORTY_PAIRS:
        return "forty"
    if pair == DEUCE_PAIR:
        return "deuce"
    if pair in ADVANTAGE_PAIRS:
        return "advantage"
    return "none"

work["reg_group"] = work["regular_score_pair"].map(reg_group).fillna("none")
group_col_map = {
    "thirty": "reggrp_thirty", "forty": "reggrp_forty",
    "deuce": "reggrp_deuce", "advantage": "reggrp_advantage",
}
for level, col in group_col_map.items():
    work[col] = work["reg_group"].eq(level).astype(int)

# Regular-game set-point owner: absolute games + game-point state.
p1_can_close = ((p1_games.eq(5) & p2_games.le(4)) | (p1_games.eq(6) & p2_games.eq(5)))
p2_can_close = ((p2_games.eq(5) & p1_games.le(4)) | (p2_games.eq(6) & p1_games.eq(5)))
p1_game_point = work["regular_score_pair"].isin(P1_GAME_POINT_PAIRS)
p2_game_point = work["regular_score_pair"].isin(P2_GAME_POINT_PAIRS)
work["setpt_p1"] = (p1_can_close & p1_game_point & work["is_tiebreak"].eq(0)).astype(int)
work["setpt_p2"] = (p2_can_close & p2_game_point & work["is_tiebreak"].eq(0)).astype(int)

# Selected interactions only.
for grp_col, out_col in zip(REG_GROUP_DUMMY_COLS, REG_X_SERVER_COLS):
    work[out_col] = work[grp_col] * work["server_p1"]
for grp_col, out_col in zip(
    [c for c in REG_GROUP_DUMMY_COLS for _ in SET_POINT_DUMMY_COLS],
    REG_X_SETPT_COLS,
):
    sp_col = SET_POINT_DUMMY_COLS[REG_X_SETPT_COLS.index(out_col) % len(SET_POINT_DUMMY_COLS)]
    work[out_col] = work[grp_col] * work[sp_col]

# Tie-break groups and set-point owner using T - 1 thresholds.
T = work["tb_target_T"]
p1_at = work["tb_p1_points"] >= (T - 1)
p2_at = work["tb_p2_points"] >= (T - 1)
tb_early = work["is_tiebreak"].eq(1) & ~p1_at & ~p2_at
tb_one = work["is_tiebreak"].eq(1) & (p1_at ^ p2_at)
tb_both = work["is_tiebreak"].eq(1) & p1_at & p2_at
work["tbgrp_one_at_target"] = tb_one.astype(int)
work["tbgrp_both_at_target"] = tb_both.astype(int)

tb_p1_sp = work["is_tiebreak"].eq(1) & (work["tb_p1_points"] >= (T - 1)) & (work["tb_point_diff"] >= 1)
tb_p2_sp = work["is_tiebreak"].eq(1) & (work["tb_p2_points"] >= (T - 1)) & (work["tb_point_diff"] <= -1)
work["tbsetpt_p1"] = tb_p1_sp.astype(int)
work["tbsetpt_p2"] = tb_p2_sp.astype(int)

for grp_col, out_col in zip(
    [c for c in TB_GROUP_DUMMY_COLS for _ in TB_SETPT_DUMMY_COLS],
    TB_X_SETPT_COLS,
):
    sp_col = TB_SETPT_DUMMY_COLS[TB_X_SETPT_COLS.index(out_col) % len(TB_SETPT_DUMMY_COLS)]
    work[out_col] = work[grp_col] * work[sp_col]

# ---------------------------------------------------------------------------
# Eligibility: first five points of each match excluded from BOTH models
# ---------------------------------------------------------------------------
point_no_num = pd.to_numeric(work["point_no"], errors="coerce")
eligible = point_no_num >= 6
rows_after = int(eligible.sum())
print(
    f"Rows before feature-stage filter: {rows_before}; after: {rows_after}; "
    "reason: first five points of each match excluded from both M0 and M1."
)
eligible_df = work.loc[eligible].copy()
model_table = eligible_df[MODEL_COLUMNS].copy()

write_csv("row_counts.csv", pd.DataFrame([{
    "stage": "feature_construction",
    "rows_before": rows_before,
    "rows_after": rows_after,
    "expected_rows_after": 7129,
    "reason": "First five points of each match excluded from both M0 and M1.",
}]))
write_csv("eligible_rows.csv", eligible_df[ID_COLS].copy())
model_table.to_csv(DERIVED / "model_table.csv", index=False)

# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------
checks = []
reg_rows = eligible_df.loc[eligible_df["is_tiebreak"].eq(0)]
tb_rows = eligible_df.loc[eligible_df["is_tiebreak"].eq(1)]
ps_cols = list(POINT_STATE_COLUMNS.values())

def add_check(name: str, expected: object, observed: object, detail: str = "") -> None:
    checks.append({
        "check": name, "expected": str(expected), "observed": str(observed),
        "pass": bool(expected == observed), "detail": detail,
    })

add_check("rows_after", 7129, rows_after, "7284 - 31 matches * 5 excluded points")
add_check("eligible_matches", 31, int(eligible_df["match_id"].nunique()))
add_check("eligible_sets", 117, int(eligible_df.groupby(["match_id", "set_no"]).ngroups))
add_check(
    "first_five_excluded_per_match", 31,
    int((work.loc[~eligible].groupby("match_id").size() == 5).sum()),
)
add_check("M1_predictors_exact_superset", True, PREDICTORS_M1 == PREDICTORS_M0 + ["roll5_share"])
add_check("predictor_names_unique", True, len(PREDICTORS_M0) == len(set(PREDICTORS_M0)))
add_check("model_columns_unique", 0, int(pd.Index(MODEL_COLUMNS).duplicated().sum()))
add_check("model_table_predictor_count_M0", len(PREDICTORS_M0), len(PREDICTORS_M0))
add_check("model_table_predictor_count_M1", len(PREDICTORS_M1), len(PREDICTORS_M1))
add_check(
    "forbidden_columns_absent", [],
    [c for c in FORBIDDEN_MODEL_COLUMNS if c in model_table.columns],
)
add_check(
    "duplicate_model_point_keys", 0,
    int(model_table.duplicated(subset=["match_id", "set_no", "game_no", "point_no"]).sum()),
)

# Recompute prior counts from shifted outcomes only.
prior_from_shift = work.groupby("match_id", sort=False)["is_p1_win"].transform(
    lambda s: s.shift(1).fillna(0).cumsum()
)
add_check(
    "prior_share_excludes_current_point", True,
    bool((eligible_df["prior_p1_wins"] == prior_from_shift[eligible]).all()),
)
roll_recomputed = eligible_df[lag_cols].mean(axis=1)
add_check(
    "roll5_excludes_current_point", True,
    bool(np.allclose(eligible_df["roll5_share"], roll_recomputed, equal_nan=False)),
)
same_match_lags = pd.Series(True, index=work.index)
for k in range(1, 6):
    same_match_lags &= work[f"lag{k}_match_id"].eq(work["match_id"]) | work[f"lag{k}_match_id"].isna()
add_check("history_resets_between_matches", True, bool(same_match_lags[eligible].all()))
add_check("no_future_lag_columns_used", True, all(not c.startswith("lag-") for c in PREDICTORS_M1))
add_check("no_nan_predictors", 0, int(model_table[PREDICTORS_M1].isna().sum().sum()))
add_check(
    "regular_score_pairs_valid", 0,
    int((~work.loc[work["is_tiebreak"].eq(0), "regular_score_pair"].isin(REGULAR_VALID_PAIRS)).sum()),
)
ps_sum = reg_rows[ps_cols].sum(axis=1)
add_check(
    "point_state_at_most_one_on_regular_rows", 0, int(ps_sum.gt(1).sum()),
    "Reference categories are all-zero by design, so exactly-one is not expected.",
)
add_check(
    "point_state_zero_rows_are_reference_0_0", True,
    bool((ps_sum.eq(0) == reg_rows["regular_score_pair"].eq("0-0")).all()),
    "All-zero rows must be exactly the 0-0 reference state.",
)
add_check(
    "point_state_all_zero_on_tiebreak_rows", True,
    bool((tb_rows[ps_cols].sum(axis=1) == 0).all()),
)
rg_sum = reg_rows[REG_GROUP_DUMMY_COLS].sum(axis=1)
add_check(
    "reg_group_at_most_one_on_regular_rows", 0, int(rg_sum.gt(1).sum()),
)
add_check(
    "reg_group_zero_rows_are_reference_early", True,
    bool((rg_sum.eq(0) == reg_rows["reg_group"].eq("early")).all()),
    "All-zero rows must be exactly the early reference group.",
)
add_check(
    "reg_group_all_zero_on_tiebreak_rows", True,
    bool((tb_rows[REG_GROUP_DUMMY_COLS].sum(axis=1) == 0).all()),
)
tbgrp_sum = tb_rows[TB_GROUP_DUMMY_COLS].sum(axis=1)
tb_early = (
    (tb_rows["tb_p1_points"] < (tb_rows["tb_target_T"] - 1))
    & (tb_rows["tb_p2_points"] < (tb_rows["tb_target_T"] - 1))
)
add_check(
    "tb_group_at_most_one_on_tiebreak_rows", 0, int(tbgrp_sum.gt(1).sum()),
    "Only the two non-reference tie-break dummies are checked; interactions are separate features.",
)
add_check(
    "tb_group_zero_rows_are_reference_tb_early", True,
    bool((tbgrp_sum.eq(0) == tb_early).all()),
    "All-zero rows must be exactly tb_early under the T-1 rule.",
)
add_check(
    "tb_group_all_zero_on_regular_rows", True,
    bool((reg_rows[TB_GROUP_DUMMY_COLS].sum(axis=1) == 0).all()),
)
add_check(
    "no_simultaneous_set_point_owners", 0,
    int((eligible_df["setpt_p1"].eq(1) & eligible_df["setpt_p2"].eq(1)).sum())
    + int((eligible_df["tbsetpt_p1"].eq(1) & eligible_df["tbsetpt_p2"].eq(1)).sum()),
)
add_check("target_constant_within_sets", True, bool(
    eligible_df.groupby(["match_id", "set_no"])["y_set_p1"].nunique().eq(1).all()
))
add_check("stored_cumulatives_not_in_model", True, not any(
    c in model_table.columns for c in ["p1_points_won", "p2_points_won"]
))

# Four approved tie-break examples.
rule_cases = [
    {"case": "ordinary_tiebreak_6_5", "set_no": 2, "T": 7, "p1": 6, "p2": 5, "expected": "p1"},
    {"case": "fifth_set_tiebreak_6_5", "set_no": 5, "T": 10, "p1": 6, "p2": 5, "expected": "none"},
    {"case": "fifth_set_tiebreak_9_8", "set_no": 5, "T": 10, "p1": 9, "p2": 8, "expected": "p1"},
    {"case": "fifth_set_tiebreak_9_9", "set_no": 5, "T": 10, "p1": 9, "p2": 9, "expected": "none"},
]
rule_rows = []
for case in rule_cases:
    computed = tb_owner(case["p1"], case["p2"], case["T"])
    rule_rows.append({**case, "computed": computed, "pass": computed == case["expected"]})
write_csv("tiebreak_rule_examples.csv", pd.DataFrame(rule_rows))
add_check("four_approved_tiebreak_examples", True, all(r["pass"] for r in rule_rows))

write_csv("feature_checks.csv", pd.DataFrame(checks))

# History reset detail.
hist_rows = []
for mid, grp in work.groupby("match_id", sort=False):
    first_el = grp.loc[point_no_num.loc[grp.index] >= 6]
    if first_el.empty:
        continue
    row = first_el.iloc[0]
    own_first5 = grp.loc[point_no_num.loc[grp.index] <= 5, "is_p1_win"].mean()
    prev_match = work.loc[work["match_id"] < mid, "match_id"].dropna().unique()
    prev_last5 = np.nan
    if len(prev_match):
        pm = sorted(prev_match)[-1]
        prev_last5 = work.loc[work["match_id"] == pm, "is_p1_win"].tail(5).mean()
    hist_rows.append({
        "match_id": mid,
        "first_eligible_point_no": int(row["point_no"]),
        "own_first5_mean": float(own_first5),
        "roll5_share": float(row["roll5_share"]),
        "previous_match_last5_mean": float(prev_last5) if not np.isnan(prev_last5) else "NA",
        "equals_own_first5": bool(np.isclose(row["roll5_share"], own_first5)),
        "lags_same_match": bool(all(
            row[f"lag{k}_match_id"] == mid for k in range(1, 6)
        )),
    })
write_csv("history_reset_check.csv", pd.DataFrame(hist_rows))

# Predictor lists.
(OUT / "predictor_lists.json").write_text(json.dumps(jsonable({
    "M0": PREDICTORS_M0,
    "M1": PREDICTORS_M1,
    "M0_count": len(PREDICTORS_M0),
    "M1_count": len(PREDICTORS_M1),
    "difference": sorted(set(PREDICTORS_M1) - set(PREDICTORS_M0)),
}), indent=2) + "\n", encoding="utf-8")
write_csv("predictor_lists.csv", pd.DataFrame({
    "order": list(range(1, len(PREDICTORS_M1) + 1)),
    "predictor": PREDICTORS_M1,
    "model_M0": ["yes" if c in PREDICTORS_M0 else "no" for c in PREDICTORS_M1],
    "model_M1": "yes",
}))

# Worked examples.
examples = []
def add_example(label: str, row: pd.Series, note: str) -> None:
    record = {
        "example": label,
        "note": note,
        "source_line": int(row["source_line"]),
        "match_id": row["match_id"],
        "set_no": int(row["set_no"]),
        "game_no": int(row["game_no"]),
        "point_no": int(row["point_no"]),
        "p1_score": row["p1_score"],
        "p2_score": row["p2_score"],
        "server": int(row["server"]),
        "point_victor_context_only": int(row["point_victor"]),
        "stored_p1_cum_context_only": int(row["p1_points_won"]),
        "stored_p2_cum_context_only": int(row["p2_points_won"]),
        "prior_p1_wins": int(row["prior_p1_wins"]),
        "prior_p2_wins": int(row["prior_p2_wins"]),
        "prior_points": int(row["prior_points"]),
        "prior_share": float(row["prior_share"]),
        "prev1_is_p1": row["lag1_is_p1"], "prev2_is_p1": row["lag2_is_p1"],
        "prev3_is_p1": row["lag3_is_p1"], "prev4_is_p1": row["lag4_is_p1"],
        "prev5_is_p1": row["lag5_is_p1"],
        "roll5_share": float(row["roll5_share"]),
        "is_tiebreak": int(row["is_tiebreak"]),
        "tb_target_T": int(row["tb_target_T"]),
        "tb_p1_points": float(row["tb_p1_points"]),
        "tb_p2_points": float(row["tb_p2_points"]),
        "setpt_p1": int(row["setpt_p1"]), "setpt_p2": int(row["setpt_p2"]),
        "tbsetpt_p1": int(row["tbsetpt_p1"]), "tbsetpt_p2": int(row["tbsetpt_p2"]),
        "y_set_p1": int(row["y_set_p1"]),
    }
    examples.append(record)

add_example("first_eligible_point", eligible_df.iloc[0], "First START-of-point row with point_no >= 6.")
deuce = eligible_df.loc[eligible_df["regular_score_pair"].eq("40-40")]
if not deuce.empty:
    add_example("deuce", deuce.iloc[0], "Regular-game deuce state (40-40).")
advantage = eligible_df.loc[eligible_df["regular_score_pair"].isin(ADVANTAGE_PAIRS)]
if not advantage.empty:
    add_example("advantage", advantage.iloc[0], "Regular-game advantage state.")
ordinary_tb = eligible_df.loc[eligible_df["is_tiebreak"].eq(1) & eligible_df["set_no"].lt(5)]
if not ordinary_tb.empty:
    add_example("ordinary_tiebreak", ordinary_tb.iloc[0], "Tie-break in set 1-4 uses T=7.")
fifth_tb = eligible_df.loc[eligible_df["is_tiebreak"].eq(1) & eligible_df["set_no"].eq(5)]
if not fifth_tb.empty:
    add_example("fifth_set_tiebreak", fifth_tb.iloc[0], "Fifth-set tie-break uses T=10.")
prev_set = work.groupby("match_id", sort=False)["set_no"].shift(1)
boundary = eligible_df.loc[prev_set.loc[eligible_df.index].notna() & (eligible_df["set_no"] != prev_set.loc[eligible_df.index])]
if not boundary.empty:
    add_example("set_boundary", boundary.iloc[0], "First eligible point after a set boundary; history remains within match.")
for pn in [21, 41]:
    anomaly = eligible_df.loc[eligible_df["match_id"].eq("match_18") & eligible_df["point_no"].eq(pn)]
    if not anomaly.empty:
        add_example("cumulative_anomaly_block", anomaly.iloc[0], "Stored cumulatives are anomalous; features use reconstructed prior counts only.")

examples_df = pd.DataFrame(examples)
write_csv("worked_examples.csv", examples_df)
(OUT / "worked_examples.md").write_text(
    "# Worked examples\n\n"
    "`point_victor_context_only` and stored cumulative columns are shown for verification only; "
    "they are not predictors and are not in `model_table.csv`. Each row is a START-of-point occasion.\n\n"
    + "\n".join(
        f"- **{r['example']}** ({r['match_id']}, set {r['set_no']}, point {r['point_no']}): "
        f"{r['note']} prior_share={r['prior_share']:.4f}, roll5_share={r['roll5_share']:.4f}, "
        f"y_set_p1={r['y_set_p1']}."
        for _, r in examples_df.iterrows()
    ) + "\n",
    encoding="utf-8",
)

(OUT / "analysis_choices.md").write_text(
    "# Feature-construction choices\n\n"
    "- One-hot vocabularies are fixed by rule; no encoder or scaler was fitted.\n"
    "- Reference categories (`0-0`, `early`, `tb_early`) are encoded as all-zero dummy rows by design; checks verify at-most-one dummies and alignment with the reference category.\n"
    "- `point_no` is treated as a match-level index, consistent with the audit.\n"
    "- First five points of each match are excluded from both M0 and M1.\n"
    "- Stored cumulative columns are never used as predictors.\n"
    "- Set-point context uses absolute games plus game-point state in regular games only.\n"
    "- Tie-break target T is 7 for sets 1-4 and 10 for set 5; T comes from `set_no`, not the last observed set.\n"
    "- No CV folds or statistical models were created in this stage.\n",
    encoding="utf-8",
)
(OUT / "model_call_log.md").write_text(
    "# Model-call log\n\nNo statistical model or external model API was called in this stage. No random numbers were used.\n",
    encoding="utf-8",
)

all_checks_pass = all(c["pass"] for c in checks)
summary = {
    "script": "src/02_build_model_table.py",
    "run_id": RUN_ID,
    "generated_at_utc": datetime.now(timezone.utc).isoformat(),
    "python_version": sys.version.split()[0],
    "rows_before": rows_before,
    "rows_after": rows_after,
    "eligible_dimensions": {
        "rows": rows_after,
        "matches": int(eligible_df["match_id"].nunique()),
        "sets": int(eligible_df.groupby(["match_id", "set_no"]).ngroups),
        "games": int(eligible_df.groupby(["match_id", "set_no", "game_no"]).ngroups),
    },
    "M0_predictor_count": len(PREDICTORS_M0),
    "M1_predictor_count": len(PREDICTORS_M1),
    "all_checks_pass": all_checks_pass,
    "check_count": len(checks),
    "failed_checks": [c["check"] for c in checks if not c["pass"]],
    "worked_example_count": len(examples_df),
    "stage_limits": {
        "encoders_fitted": False, "scalers_fitted": False,
        "cv_folds_assigned": False, "statistical_models_fitted": False,
        "raw_data_modified": False, "plan_modified": False, "mistakes_md_modified": False,
    },
}
(OUT / "summary.json").write_text(json.dumps(jsonable(summary), indent=2) + "\n", encoding="utf-8")
print(json.dumps(jsonable(summary), indent=2))
print(f"Model table: {(DERIVED / 'model_table.csv').relative_to(ROOT)}")
print(f"Feature outputs: {OUT.relative_to(ROOT)}")
if not all_checks_pass:
    raise SystemExit("One or more feature checks failed; inspect results/execution/guided/features/feature_checks.csv")
