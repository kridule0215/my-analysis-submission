#!/usr/bin/env python3
"""01_audit_data.py - reproducible audit of the raw tennis point dataset.

Reads only data/raw/tennis_points_pseudonymized.csv. Writes run-specific
audit outputs to results/execution/<run_id>/audit/.

Run:
    .venv/bin/python src/01_audit_data.py --run-id autonomous
"""
from __future__ import annotations

import argparse
import hashlib
import platform
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import __version__ as scipy_version
from sklearn import __version__ as sklearn_version

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "tennis_points_pseudonymized.csv"

EXPECTED_ROWS = 7284
EXPECTED_MATCHES = 31
EXPECTED_SETS = 117

REQUIRED_FIELDS = [
    "match_id", "set_no", "game_no", "point_no",
    "p1_sets", "p2_sets", "p1_games", "p2_games",
    "p1_score", "p2_score", "server", "point_victor",
    "set_victor", "p1_points_won", "p2_points_won",
]

NUMERIC_FIELDS = [
    "set_no", "game_no", "point_no", "p1_sets", "p2_sets",
    "p1_games", "p2_games", "server", "point_victor", "set_victor",
    "p1_points_won", "p2_points_won",
]

SCORE_LABELS = ["0", "15", "30", "40", "AD"]
REGULAR_STATES = [
    "0-0", "0-15", "0-30", "0-40", "15-0", "15-15", "15-30", "15-40",
    "30-0", "30-15", "30-30", "30-40", "40-0", "40-15", "40-30",
    "40-40", "AD-40", "40-AD",
]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_csv(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)


def tb_set_point_owner(p1: int, p2: int, target: int) -> str:
    if p1 >= target - 1 and p1 - p2 >= 1:
        return "p1"
    if p2 >= target - 1 and p2 - p1 >= 1:
        return "p2"
    return "none"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", default="autonomous")
    args = ap.parse_args()

    out = ROOT / "results" / "execution" / args.run_id / "audit"
    out.mkdir(parents=True, exist_ok=True)

    if not RAW.exists():
        print(f"STOP: missing input {RAW}")
        return 2

    # Read raw as strings to preserve labels and detect empty cells.
    df = pd.read_csv(RAW, dtype=str, keep_default_na=False)
    n_rows, n_cols = df.shape
    print(f"raw rows: {n_rows}, columns: {n_cols}")

    # ---- fingerprint -----------------------------------------------------
    fp = pd.DataFrame([
        {"item": "input_path", "value": str(RAW.relative_to(ROOT))},
        {"item": "sha256", "value": sha256(RAW)},
        {"item": "n_rows", "value": n_rows},
        {"item": "n_columns", "value": n_cols},
    ])
    write_csv(fp, out / "file_fingerprint.csv")

    env = pd.DataFrame([
        {"item": "python", "value": sys.version.replace("\n", " ")},
        {"item": "platform", "value": platform.platform()},
        {"item": "pandas", "value": pd.__version__},
        {"item": "numpy", "value": np.__version__},
        {"item": "scipy", "value": scipy_version},
        {"item": "scikit-learn", "value": sklearn_version},
    ])
    write_csv(env, out / "environment.csv")

    # ---- columns and missingness ----------------------------------------
    col_rows = []
    for c in df.columns:
        empty = int((df[c] == "").sum())
        col_rows.append({
            "column": c,
            "n_missing": empty,
            "n_unique": int(df[c].nunique(dropna=False)),
            "example": df[c].iloc[0] if n_rows else "",
            "required": c in REQUIRED_FIELDS,
        })
    cols = pd.DataFrame(col_rows)
    write_csv(cols, out / "columns.csv")

    required_missing = cols.loc[cols["required"] & (cols["n_missing"] > 0), "column"].tolist()
    write_csv(
        cols.loc[cols["n_missing"] > 0, ["column", "n_missing", "required"]],
        out / "missing_values.csv",
    )
    print(f"required fields with missing values: {required_missing}")

    # ---- numeric parsing -------------------------------------------------
    for c in NUMERIC_FIELDS:
        df[c] = pd.to_numeric(df[c], errors="coerce")

    bad_numeric = sorted(
        set(c for c in NUMERIC_FIELDS if df[c].isna().any())
        - set(required_missing)
    )
    print(f"numeric fields with non-numeric values: {bad_numeric}")

    # ---- key and ordering checks ----------------------------------------
    key_cols = ["match_id", "set_no", "game_no", "point_no"]
    dup = int(df.duplicated(subset=key_cols).sum())
    key_checks = pd.DataFrame([
        {"check": "key_unique_match_set_game_point", "n_rows": n_rows,
         "n_unique": int(df[key_cols].drop_duplicates().shape[0]),
         "n_duplicates": dup, "pass": dup == 0},
    ])
    write_csv(key_checks, out / "key_checks.csv")

    df = df.sort_values(
        ["match_id", "set_no", "game_no", "point_no"], kind="mergesort"
    ).reset_index(drop=True)

    order_ok = True
    for _, g in df.groupby("match_id", sort=False):
        pn = g["point_no"].tolist()
        if pn != list(range(1, len(pn) + 1)):
            order_ok = False
            break
    game_order_ok = True
    for _, g in df.groupby(["match_id", "set_no"], sort=False):
        gn = sorted(g["game_no"].unique().tolist())
        if gn != list(range(1, len(gn) + 1)):
            game_order_ok = False
            break

    # ---- domain checks ---------------------------------------------------
    domain_rows = [
        {"column": "server", "observed": sorted(df["server"].dropna().unique().tolist()),
         "expected": [1, 2]},
        {"column": "point_victor", "observed": sorted(df["point_victor"].dropna().unique().tolist()),
         "expected": [1, 2]},
        {"column": "set_victor", "observed": sorted(df["set_victor"].dropna().unique().tolist()),
         "expected": [0, 1, 2]},
        {"column": "set_no", "observed": sorted(df["set_no"].dropna().unique().tolist()),
         "expected": [1, 2, 3, 4, 5]},
        {"column": "p1_score", "observed": sorted(df["p1_score"].unique().tolist()),
         "expected": "regular labels plus numeric tie-break points"},
        {"column": "p2_score", "observed": sorted(df["p2_score"].unique().tolist()),
         "expected": "regular labels plus numeric tie-break points"},
    ]
    dom = pd.DataFrame(domain_rows)
    dom["pass"] = dom.apply(
        lambda r: (r["observed"] == r["expected"])
        if isinstance(r["expected"], list) else True,
        axis=1,
    )
    write_csv(dom, out / "domain_checks.csv")

    # ---- expected dimensions --------------------------------------------
    n_matches = int(df["match_id"].nunique())
    n_sets = int(df.groupby(["match_id", "set_no"]).ngroups)
    dims = pd.DataFrame([
        {"check": "rows", "expected": EXPECTED_ROWS, "observed": n_rows,
         "pass": n_rows == EXPECTED_ROWS},
        {"check": "matches", "expected": EXPECTED_MATCHES, "observed": n_matches,
         "pass": n_matches == EXPECTED_MATCHES},
        {"check": "sets", "expected": EXPECTED_SETS, "observed": n_sets,
         "pass": n_sets == EXPECTED_SETS},
        {"check": "point_order_1_to_n_within_match", "expected": True,
         "observed": order_ok, "pass": order_ok},
        {"check": "game_order_1_to_max_within_set", "expected": True,
         "observed": game_order_ok, "pass": game_order_ok},
        {"check": "tournament_column_present", "expected": False,
         "observed": any("tour" in c.lower() for c in df.columns), "pass": True},
    ])
    write_csv(dims, out / "dimension_checks.csv")

    # ---- raw set labels and target --------------------------------------
    failure_rows = []
    target_rows = []
    for (m, s), g in df.groupby(["match_id", "set_no"], sort=True):
        nz = g.index[g["set_victor"] != 0].tolist()
        if len(nz) != 1:
            failure_rows.append({
                "match_id": m, "set_no": int(s), "n_nonzero": len(nz),
                "row_ids": "|".join(str(i) for i in nz),
                "reason": "expected exactly one nonzero set_victor",
            })
            continue
        row = g.loc[nz[0]]
        winner = int(row["set_victor"])
        y = 1 if winner == 1 else 0
        target_rows.append({
            "match_id": m, "set_no": int(s), "n_rows": len(g),
            "terminal_row_index": int(nz[0]),
            "terminal_point_no": int(row["point_no"]),
            "set_winner": winner,
            "y_set_p1": y,
            "target_constant": bool(g["set_victor"].replace(0, np.nan).nunique(dropna=True) == 1),
            "nonzero_is_last_row": bool(nz[0] == g.index[-1]),
        })

    fail_df = pd.DataFrame(failure_rows, columns=[
        "match_id", "set_no", "n_nonzero", "row_ids", "reason"
    ])
    write_csv(fail_df, out / "set_label_failures.csv")
    tgt = pd.DataFrame(target_rows)
    write_csv(tgt, out / "set_target_summary.csv")
    print(f"sets with set-label failures: {len(fail_df)}")

    # ---- cumulative counts including current point ----------------------
    df["cum_p1_incl"] = df.groupby("match_id")["point_victor"].transform(
        lambda s: (s == 1).cumsum()
    )
    df["cum_p2_incl"] = df.groupby("match_id")["point_victor"].transform(
        lambda s: (s == 2).cumsum()
    )
    df["cum_total_incl"] = df["cum_p1_incl"] + df["cum_p2_incl"]

    mism = df[
        (df["cum_p1_incl"] != df["p1_points_won"])
        | (df["cum_p2_incl"] != df["p2_points_won"])
    ].copy()
    mism["mismatch_p1"] = mism["cum_p1_incl"] - mism["p1_points_won"]
    mism["mismatch_p2"] = mism["cum_p2_incl"] - mism["p2_points_won"]
    mism["sum_vs_point_no"] = mism["cum_total_incl"] - mism["point_no"]
    mism_out = mism[[
        "match_id", "set_no", "game_no", "point_no",
        "cum_p1_incl", "cum_p2_incl", "p1_points_won", "p2_points_won",
        "mismatch_p1", "mismatch_p2", "sum_vs_point_no",
    ]]
    write_csv(mism_out, out / "cumulative_count_check.csv")
    anomaly_matches = sorted(mism["match_id"].unique().tolist())
    print(f"cumulative mismatches: {len(mism)} rows; matches: {anomaly_matches}")

    # ---- tie-break inventory -------------------------------------------
    tb_rows = []
    for (m, s), g in df.groupby(["match_id", "set_no"], sort=True):
        tb = g[(g["p1_games"] == 6) & (g["p2_games"] == 6)]
        if tb.empty:
            continue
        last = tb.iloc[-1]
        pv = int(last["point_victor"])
        final_p1 = int(last["p1_score"]) + (1 if pv == 1 else 0)
        final_p2 = int(last["p2_score"]) + (1 if pv == 2 else 0)
        T = 10 if int(s) == 5 else 7
        tb_rows.append({
            "match_id": m, "set_no": int(s), "game_no": int(last["game_no"]),
            "n_points": len(tb),
            "max_p1": int(tb["p1_score"].astype(int).max()),
            "max_p2": int(tb["p2_score"].astype(int).max()),
            "set_winner": int(last["set_victor"]),
            "final_tb_p1": final_p1, "final_tb_p2": final_p2,
            "target_T": T,
        })
    tb_inv = pd.DataFrame(tb_rows)
    write_csv(tb_inv, out / "tiebreak_inventory.csv")
    print(f"tie-break sets: {len(tb_inv)}")

    rule_cases = [
        ("ordinary_tb_6_5", 1, 6, 5, 7, "p1"),
        ("fifth_set_6_5", 5, 6, 5, 10, "none"),
        ("fifth_set_9_8", 5, 9, 8, 10, "p1"),
        ("fifth_set_9_9", 5, 9, 9, 10, "none"),
    ]
    rule_rows = []
    for name, s, p1, p2, T, expected in rule_cases:
        observed = tb_set_point_owner(p1, p2, T)
        rule_rows.append({
            "case": name, "set_no": s, "tb_p1": p1, "tb_p2": p2, "T": T,
            "expected": expected, "observed": observed,
            "pass": observed == expected,
        })
    rules = pd.DataFrame(rule_rows)
    write_csv(rules, out / "tiebreak_rule_checks.csv")

    # ---- extra consistency checks ---------------------------------------
    extra_rows = []
    # games 0-0 at set start
    bad_start = 0
    for _, g in df.groupby(["match_id", "set_no"], sort=False):
        first = g.iloc[0]
        if int(first["p1_games"]) != 0 or int(first["p2_games"]) != 0:
            bad_start += 1
    extra_rows.append({"check": "set_start_games_0_0", "n_fail": bad_start,
                       "pass": bad_start == 0})

    # p1_sets/p2_sets equal prior completed set winners
    bad_sets = 0
    for m, g in df.groupby("match_id", sort=True):
        c1 = c2 = 0
        for s, gs in g.groupby("set_no", sort=True):
            if (gs["p1_sets"] != c1).any() or (gs["p2_sets"] != c2).any():
                bad_sets += 1
            w = int(gs.loc[gs["set_victor"] != 0, "set_victor"].iloc[0])
            if w == 1:
                c1 += 1
            else:
                c2 += 1
    extra_rows.append({"check": "sets_won_match_prior_winners", "n_fail": bad_sets,
                       "pass": bad_sets == 0})

    # all 6-6 rows are game 13
    tb_bad = int(((df["p1_games"] == 6) & (df["p2_games"] == 6)
                  & (df["game_no"] != 13)).sum())
    extra_rows.append({"check": "tiebreak_rows_game_13", "n_fail": tb_bad,
                       "pass": tb_bad == 0})

    # regular score states are within the approved 18
    reg = df[~((df["p1_games"] == 6) & (df["p2_games"] == 6))].copy()
    reg["state"] = reg["p1_score"].astype(str) + "-" + reg["p2_score"].astype(str)
    unknown = sorted(set(reg["state"].unique()) - set(REGULAR_STATES))
    extra_rows.append({"check": "regular_score_states_known", "n_fail": len(unknown),
                       "pass": len(unknown) == 0})

    extra = pd.DataFrame(extra_rows)
    write_csv(extra, out / "extra_checks.csv")

    # ---- audit summary ---------------------------------------------------
    summary = pd.DataFrame([
        {"check": "expected_rows", "value": n_rows, "pass": n_rows == EXPECTED_ROWS},
        {"check": "expected_matches", "value": n_matches, "pass": n_matches == EXPECTED_MATCHES},
        {"check": "expected_sets", "value": n_sets, "pass": n_sets == EXPECTED_SETS},
        {"check": "key_duplicates", "value": dup, "pass": dup == 0},
        {"check": "required_fields_missing", "value": len(required_missing),
         "pass": len(required_missing) == 0},
        {"check": "set_label_failures", "value": len(fail_df), "pass": len(fail_df) == 0},
        {"check": "cumulative_mismatch_rows", "value": len(mism),
         "pass": len(mism) == 21},
        {"check": "cumulative_mismatch_matches", "value": len(anomaly_matches),
         "pass": len(anomaly_matches) == 1},
        {"check": "tiebreak_sets", "value": len(tb_inv), "pass": len(tb_inv) >= 1},
        {"check": "tiebreak_rule_checks", "value": int(rules["pass"].sum()),
         "pass": bool(rules["pass"].all())},
        {"check": "extra_checks", "value": int(extra["pass"].sum()),
         "pass": bool(extra["pass"].all())},
    ])
    write_csv(summary, out / "audit_summary.csv")

    # ---- row counts ------------------------------------------------------
    rc = pd.DataFrame([{
        "stage": "raw_read", "n_before": n_rows, "n_after": n_rows,
        "n_dropped": 0, "reason": "no filter in audit", "script": "01_audit_data.py",
    }])
    write_csv(rc, out / "row_counts.csv")

    # ---- run-specific README --------------------------------------------
    readme = f"""# Data audit README (run `{args.run_id}`)

This file is a run-specific copy of the audit documentation. It does not
replace the shared `data/README.md`.

## Input

- Path: `data/raw/tennis_points_pseudonymized.csv`
- SHA-256: `{sha256(RAW)}`
- Rows: {n_rows}; columns: {n_cols}
- Matches: {n_matches}; sets: {n_sets}

## Structure observed

- Each row is one prediction occasion at the start of a point.
- `p1_score`/`p2_score` are the score at the start of the point. In
  regular games they use `0/15/30/40/AD`; in tie-break games they are
  numeric point counts. Tie-breaks are identified by games 6-6 (all such
  rows are `game_no == 13`).
- `set_victor` is 0 on ordinary points and 1 or 2 on exactly one row per
  set, always the last row of the set.
- `p1_sets`/`p2_sets` count completed sets before the current point.
- `p1_points_won`/`p2_points_won` are cumulative counts including the
  current point.
- `point_no` is continuous within a match, not within a set.

## Known issues

- Cumulative-count anomaly: {len(mism)} rows, all in
  {', '.join(anomaly_matches) if anomaly_matches else 'none'}. The stored
  counts are stale in a segment and resynchronise later. The stored
  columns are not used as predictors; prediction features are rebuilt
  from `point_victor`.
- Two-set match: `match_19` has only 2 sets. Its cause is not inferred
  here. It has no tie-break, so the tie-break target rule is unaffected.
- No tournament column is present, so the one-tournament expectation
  cannot be verified from the CSV.

## Checks

See `audit_summary.csv`, `dimension_checks.csv`, `domain_checks.csv`,
`key_checks.csv`, `set_label_failures.csv`, `set_target_summary.csv`,
`cumulative_count_check.csv`, `tiebreak_inventory.csv`,
`tiebreak_rule_checks.csv`, `extra_checks.csv` and `row_counts.csv`.

## Hard-stop status

- Required-field missing values: {len(required_missing)}
- Set-label failures: {len(fail_df)}
- Cumulative mismatches: {len(mism)} rows in {len(anomaly_matches)} match(es)
- Tie-break rule checks passed: {bool(rules['pass'].all())}
- Extra checks passed: {bool(extra['pass'].all())}
"""
    (out / "data_README.md").write_text(readme, encoding="utf-8")

    # ---- console summary -------------------------------------------------
    print("\nAudit summary:")
    print(summary.to_string(index=False))
    print("\nExtra checks:")
    print(extra.to_string(index=False))

    hard_fail = (
        len(required_missing) > 0
        or len(fail_df) > 0
        or len(mism) != 21
        or len(anomaly_matches) != 1
        or not bool(rules["pass"].all())
        or not bool(extra["pass"].all())
        or n_rows != EXPECTED_ROWS
        or n_matches != EXPECTED_MATCHES
        or n_sets != EXPECTED_SETS
        or dup != 0
    )
    if hard_fail:
        print("\nSTOP: audit hard-stop condition met; no model will be fitted.")
        return 1
    print("\nAudit passed; outputs saved to", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
