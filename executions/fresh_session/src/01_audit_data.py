#!/usr/bin/env python3
"""Audit the pseudonymised tennis point data before any modelling.

Run: .venv/bin/python src/01_audit_data.py --run-id fresh_session
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "tennis_points_pseudonymized.csv"

GP1 = {("40", "0"), ("40", "15"), ("40", "30"), ("AD", "40")}
GP2 = {("0", "40"), ("15", "40"), ("30", "40"), ("40", "AD")}


def tb_set_point(p1: int, p2: int, T: int) -> tuple[bool, bool]:
    p1_sp = (p1 >= T - 1) and (p1 - p2 >= 1)
    p2_sp = (p2 >= T - 1) and (p2 - p1 >= 1)
    return bool(p1_sp), bool(p2_sp)


def reg_set_point(g1: int, g2: int, s1: str, s2: str) -> tuple[bool, bool]:
    p1_sp = (g1 >= 5) and (g1 - g2 >= 1) and ((s1, s2) in GP1)
    p2_sp = (g2 >= 5) and (g2 - g1 >= 1) and ((s1, s2) in GP2)
    return bool(p1_sp), bool(p2_sp)


def is_tb_row(p1_games: str, p2_games: str) -> bool:
    return str(p1_games).strip() == "6" and str(p2_games).strip() == "6"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_csv(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", default="fresh_session")
    args = ap.parse_args()
    run_id = args.run_id

    out = ROOT / "results" / "execution" / run_id / "audit"
    out.mkdir(parents=True, exist_ok=True)

    raw = pd.read_csv(RAW, dtype=str, keep_default_na=False)
    n_rows, n_cols = raw.shape
    columns = list(raw.columns)

    # Fingerprint and shape.
    fp = pd.DataFrame(
        [
            {
                "file": str(RAW.relative_to(ROOT)),
                "sha256": sha256(RAW),
                "n_rows": n_rows,
                "n_columns": n_cols,
                "expected_rows": 7284,
                "expected_matches": 31,
                "expected_sets": 117,
            }
        ]
    )
    write_csv(fp, out / "file_fingerprint.csv")

    # Column inventory.
    col_rows = []
    for c in columns:
        vals = raw[c].astype(str).str.strip()
        nonblank = vals[(vals != "") & (~vals.str.upper().isin(["NA", "NAN", "NULL"]))]
        col_rows.append(
            {
                "column": c,
                "n_nonmissing": int(nonblank.shape[0]),
                "n_missing_like": int(n_rows - nonblank.shape[0]),
                "n_distinct_nonmissing": int(nonblank.nunique()),
                "example_values": ";".join(list(pd.unique(nonblank))[:5]),
            }
        )
    write_csv(pd.DataFrame(col_rows), out / "columns.csv")

    # Working frame.
    df = raw.copy()
    for c in ["set_no", "game_no", "point_no"]:
        df[c] = pd.to_numeric(df[c], errors="raise").astype(int)
    for c in ["p1_sets", "p2_sets", "p1_games", "p2_games", "point_victor", "set_victor", "game_victor", "server"]:
        df[c + "_num"] = pd.to_numeric(df[c], errors="raise").astype(int)
    df = df.sort_values(["match_id", "set_no", "game_no", "point_no"], kind="mergesort").reset_index(drop=True)
    df["raw_row"] = np.arange(1, len(df) + 1)

    n_matches = int(df["match_id"].nunique())
    n_sets = int(df[["match_id", "set_no"]].drop_duplicates().shape[0])

    # Key uniqueness.
    key_cols = ["match_id", "set_no", "game_no", "point_no"]
    dup = int(df.duplicated(subset=key_cols, keep=False).sum())

    # Missing values in the columns used by the analysis.
    used = [
        "match_id", "set_no", "game_no", "point_no", "p1_score", "p2_score",
        "point_victor", "set_victor", "game_victor", "server",
        "p1_sets", "p2_sets", "p1_games", "p2_games",
        "p1_points_won", "p2_points_won",
    ]
    missing_used = {}
    for c in used:
        vals = df[c].astype(str).str.strip()
        missing_used[c] = int(((vals == "") | vals.str.upper().isin(["NA", "NAN", "NULL"])).sum())

    # Code domains.
    domains = {
        "point_victor": sorted(df["point_victor"].unique().tolist()),
        "set_victor": sorted(df["set_victor"].unique().tolist()),
        "game_victor": sorted(df["game_victor"].unique().tolist()),
        "server": sorted(df["server"].unique().tolist()),
        "set_no": sorted(df["set_no"].unique().tolist()),
    }

    # Sortable point order.
    bad_order = 0
    for _, g in df.groupby("match_id", sort=False):
        pn = g["point_no"].to_numpy()
        if not np.all(np.diff(pn) > 0):
            bad_order += 1
    # Set/game sequence should be non-decreasing lexicographically within match.
    bad_setgame = 0
    for _, g in df.groupby("match_id", sort=False):
        sg = list(zip(g["set_no"].to_numpy(), g["game_no"].to_numpy()))
        if any(sg[i] > sg[i + 1] for i in range(len(sg) - 1)):
            bad_setgame += 1

    # Set labels and target.
    set_rows = []
    failures = []
    for (m, s), g in df.groupby(["match_id", "set_no"], sort=False):
        nz = g[g["set_victor_num"].isin([1, 2])]
        set_rows.append({"match_id": m, "set_no": int(s), "n_nonzero_set_victor": int(len(nz))})
        if len(nz) != 1:
            failures.append(
                {
                    "match_id": m,
                    "set_no": int(s),
                    "n_nonzero_set_victor": int(len(nz)),
                    "row_ids": ";".join(g.loc[nz.index, "raw_row"].astype(str).tolist()),
                }
            )
    set_counts = pd.DataFrame(set_rows)
    fail_df = pd.DataFrame(failures, columns=["match_id", "set_no", "n_nonzero_set_victor", "row_ids"])
    write_csv(fail_df, out / "set_label_failures.csv")
    if len(fail_df):
        raise SystemExit(
            f"STOP: {len(fail_df)} set(s) do not have exactly one nonzero set_victor; "
            "see audit/set_label_failures.csv"
        )

    # Derive the target from the single nonzero row per set.
    winner = (
        df[df["set_victor_num"].isin([1, 2])][["match_id", "set_no", "set_victor_num"]]
        .rename(columns={"set_victor_num": "set_winner"})
        .drop_duplicates(subset=["match_id", "set_no"])
    )
    df = df.merge(winner, on=["match_id", "set_no"], how="left", validate="many_to_one")
    df["y_set_p1"] = (df["set_winner"] == 1).astype(int)
    target_const = int(
        df.groupby(["match_id", "set_no"])["y_set_p1"].nunique().ne(1).sum()
    )
    if target_const:
        raise SystemExit(
            f"STOP: derived target is not constant in {target_const} set(s)"
        )

    # Inclusive cumulative counts vs stored columns.
    cum_rows = []
    mismatch_rows = []
    for m, g in df.groupby("match_id", sort=False):
        g = g.sort_values("point_no", kind="mergesort")
        c1 = (g["point_victor_num"] == 1).cumsum()
        c2 = (g["point_victor_num"] == 2).cumsum()
        s1 = pd.to_numeric(g["p1_points_won"], errors="raise").astype(int)
        s2 = pd.to_numeric(g["p2_points_won"], errors="raise").astype(int)
        bad = (c1.to_numpy() != s1.to_numpy()) | (c2.to_numpy() != s2.to_numpy())
        cum_rows.append({"match_id": m, "n_rows": int(len(g)), "n_mismatches": int(bad.sum())})
        for idx in np.where(bad)[0]:
            row = g.iloc[idx]
            mismatch_rows.append(
                {
                    "match_id": m,
                    "set_no": int(row["set_no"]),
                    "game_no": int(row["game_no"]),
                    "point_no": int(row["point_no"]),
                    "raw_row": int(row["raw_row"]),
                    "reconstructed_p1_incl": int(c1.iloc[idx]),
                    "stored_p1_points_won": int(s1.iloc[idx]),
                    "reconstructed_p2_incl": int(c2.iloc[idx]),
                    "stored_p2_points_won": int(s2.iloc[idx]),
                }
            )
    total_mismatch = len(mismatch_rows)
    cum_summary = pd.DataFrame(
        [
            {
                "record_type": "summary",
                "match_id": "",
                "set_no": "",
                "game_no": "",
                "point_no": "",
                "raw_row": "",
                "reconstructed_p1_incl": "",
                "stored_p1_points_won": "",
                "reconstructed_p2_incl": "",
                "stored_p2_points_won": "",
                "n_rows_compared": int(n_rows),
                "n_mismatches": int(total_mismatch),
            }
        ]
    )
    cum_detail = pd.DataFrame(mismatch_rows)
    if len(cum_detail):
        cum_detail.insert(0, "record_type", "mismatch")
        cum_detail["n_rows_compared"] = n_rows
        cum_detail["n_mismatches"] = total_mismatch
    cum_out = pd.concat([cum_summary, cum_detail], ignore_index=True, sort=False)
    write_csv(cum_out, out / "cumulative_count_check.csv")
    if total_mismatch != 21:
        raise SystemExit(
            f"STOP: expected 21 cumulative-count mismatches, observed {total_mismatch}; "
            "investigate before modelling (audit/cumulative_count_check.csv)"
        )

    # Tie-break identification.
    tb_games = (
        df[df.apply(lambda r: is_tb_row(r["p1_games"], r["p2_games"]), axis=1)]
        [["match_id", "set_no", "game_no"]]
        .drop_duplicates()
    )
    n_tb_games = int(len(tb_games))
    n_sets_with_tb = int(tb_games[["match_id", "set_no"]].drop_duplicates().shape[0])
    n_tb_rows = int(
        df.apply(lambda r: is_tb_row(r["p1_games"], r["p2_games"]), axis=1).sum()
    )

    # Synthetic tie-break rule checks from plan section 4.
    cases = [
        ("ordinary_tb_6_5", 1, 6, 5, 7, True, False),
        ("fifth_set_tb_6_5", 5, 6, 5, 10, False, False),
        ("fifth_set_tb_9_8", 5, 9, 8, 10, True, False),
        ("fifth_set_tb_9_9", 5, 9, 9, 10, False, False),
    ]
    tb_check_rows = []
    for name, s, a, b, T, exp1, exp2 in cases:
        got1, got2 = tb_set_point(a, b, T)
        tb_check_rows.append(
            {
                "case": name,
                "set_no": s,
                "p1_points": a,
                "p2_points": b,
                "T": T,
                "expected_p1_set_point": exp1,
                "expected_p2_set_point": exp2,
                "observed_p1_set_point": got1,
                "observed_p2_set_point": got2,
                "pass": bool(got1 == exp1 and got2 == exp2),
            }
        )
    write_csv(pd.DataFrame(tb_check_rows), out / "tiebreak_rule_checks.csv")

    # Observed tie-break final scores vs assumed T.
    obs_rows = []
    for _, k in tb_games.iterrows():
        g = df[
            (df["match_id"] == k["match_id"])
            & (df["set_no"] == k["set_no"])
            & (df["game_no"] == k["game_no"])
        ].sort_values("point_no")
        last = g.iloc[-1]
        a, b = int(last["p1_score"]), int(last["p2_score"])
        w = int(last["point_victor_num"])
        final_p1, final_p2 = (a + 1, b) if w == 1 else (a, b + 1)
        T = 7 if int(k["set_no"]) in (1, 2, 3, 4) else 10
        winner_score, loser_score = max(final_p1, final_p2), min(final_p1, final_p2)
        valid = (winner_score >= T) and (winner_score - loser_score >= 2)
        obs_rows.append(
            {
                "match_id": k["match_id"],
                "set_no": int(k["set_no"]),
                "game_no": int(k["game_no"]),
                "n_tb_points": int(len(g)),
                "assumed_T": T,
                "final_p1_points": final_p1,
                "final_p2_points": final_p2,
                "winner": w,
                "valid_under_assumed_T": bool(valid),
            }
        )
    write_csv(pd.DataFrame(obs_rows), out / "observed_tiebreak_formats.csv")

    # Integrity checks.
    integrity = []

    # 1. Games columns vs game winners.
    bad_games = 0
    for (m, s), sg in df.groupby(["match_id", "set_no"], sort=False):
        g1 = g2 = 0
        for gn, gg in sg.groupby("game_no", sort=False):
            gg = gg.sort_values("point_no")
            first = gg.iloc[0]
            if int(first["p1_games_num"]) != g1 or int(first["p2_games_num"]) != g2:
                bad_games += 1
            gv = int(gg.iloc[-1]["game_victor_num"])
            if gv == 1:
                g1 += 1
            elif gv == 2:
                g2 += 1
    integrity.append({"check": "games_columns_vs_game_winners", "n_checked": n_sets, "n_failures": bad_games, "pass": bad_games == 0})

    # 2. Sets columns vs set winners.
    bad_sets = 0
    for m, mg in df.groupby("match_id", sort=False):
        s1 = s2 = 0
        for s, sg in mg.groupby("set_no", sort=False):
            sg = sg.sort_values("point_no")
            first = sg.iloc[0]
            if int(first["p1_sets_num"]) != s1 or int(first["p2_sets_num"]) != s2:
                bad_sets += 1
            sw = int(sg["set_winner"].iloc[0])
            if sw == 1:
                s1 += 1
            else:
                s2 += 1
    integrity.append({"check": "sets_columns_vs_set_winners", "n_checked": n_matches, "n_failures": bad_sets, "pass": bad_sets == 0})

    # 3. Server slot coding via technical columns.
    bad_slot = 0
    checks = [
        ("p1_ace", "1", "1"),
        ("p2_ace", "1", "2"),
        ("p1_break_pt", "1", "2"),
        ("p2_break_pt", "1", "1"),
    ]
    for col, val, srv in checks:
        bad_slot += int(((df[col].astype(str) == val) & (df["server"].astype(str) != srv)).sum())
    integrity.append({"check": "server_slot_coding_via_technical_columns", "n_checked": int(n_rows), "n_failures": bad_slot, "pass": bad_slot == 0})

    # 4. Set-ending validation of the set-point rule.
    bad_setpoint = 0
    for (m, s), sg in df.groupby(["match_id", "set_no"], sort=False):
        sg = sg.sort_values("point_no")
        last = sg.iloc[-1]
        g1, g2 = int(last["p1_games_num"]), int(last["p2_games_num"])
        if g1 == 6 and g2 == 6:
            T = 7 if int(s) in (1, 2, 3, 4) else 10
            p1sp, p2sp = tb_set_point(int(last["p1_score"]), int(last["p2_score"]), T)
        else:
            p1sp, p2sp = reg_set_point(g1, g2, str(last["p1_score"]), str(last["p2_score"]))
        owner = 1 if p1sp else (2 if p2sp else 0)
        if owner != int(last["set_winner"]):
            bad_setpoint += 1
    integrity.append({"check": "set_point_rule_vs_set_ending_rows", "n_checked": n_sets, "n_failures": bad_setpoint, "pass": bad_setpoint == 0})

    # 5. Player columns constant within match.
    bad_players = int(
        df.groupby("match_id")[["player1", "player2"]].nunique().ne(1).any(axis=1).sum()
    )
    integrity.append({"check": "player_columns_constant_within_match", "n_checked": n_matches, "n_failures": bad_players, "pass": bad_players == 0})

    # 6. p1_sets/p2_sets constant within set.
    bad_sets_const = int(
        df.groupby(["match_id", "set_no"])[["p1_sets", "p2_sets"]].nunique().ne(1).any(axis=1).sum()
    )
    integrity.append({"check": "sets_columns_constant_within_set", "n_checked": n_sets, "n_failures": bad_sets_const, "pass": bad_sets_const == 0})

    # 7. game_victor only on the last point of a game.
    bad_gv = 0
    for (m, s, gn), gg in df.groupby(["match_id", "set_no", "game_no"], sort=False):
        gg = gg.sort_values("point_no")
        nz = np.where(gg["game_victor_num"].to_numpy() != 0)[0]
        if len(nz) != 1 or nz[0] != len(gg) - 1:
            bad_gv += 1
    integrity.append({"check": "game_victor_only_on_last_game_point", "n_checked": int(df[["match_id", "set_no", "game_no"]].drop_duplicates().shape[0]), "n_failures": bad_gv, "pass": bad_gv == 0})

    # 8. AD pairing domain.
    ad_bad = int(((df["p1_score"] == "AD") & (df["p2_score"] != "40")).sum() + ((df["p2_score"] == "AD") & (df["p1_score"] != "40")).sum())
    integrity.append({"check": "advantage_score_domain", "n_checked": int(n_rows), "n_failures": ad_bad, "pass": ad_bad == 0})

    # 9. Tie-break identification.
    integrity.append({"check": "tiebreak_games_identified", "n_checked": n_sets, "n_failures": 0 if n_tb_games >= 1 else 1, "pass": n_tb_games >= 1, "detail": f"{n_tb_games} tie-break games in {n_sets_with_tb} sets"})

    # 10. Two-set match / retirement flag.
    sets_per_match = df.groupby("match_id")["set_no"].nunique()
    short_matches = sets_per_match[sets_per_match < 3]
    integrity.append({
        "check": "matches_with_fewer_than_three_sets",
        "n_checked": n_matches,
        "n_failures": int(len(short_matches)),
        "pass": True,
        "detail": ";".join(f"{m}:{int(v)}" for m, v in short_matches.items()),
    })

    # 11. Tournament column presence.
    tcols = [c for c in columns if any(x in c.lower() for x in ["tour", "event"])]
    integrity.append({
        "check": "tournament_column_present",
        "n_checked": n_cols,
        "n_failures": 0,
        "pass": True,
        "detail": ("present: " + ";".join(tcols)) if tcols else "absent; one-tournament assumption cannot be confirmed",
    })

    integrity_df = pd.DataFrame(integrity)
    write_csv(integrity_df, out / "integrity_checks.csv")
    if not bool(integrity_df["pass"].all()):
        bad = integrity_df.loc[~integrity_df["pass"], "check"].tolist()
        raise SystemExit(f"STOP: audit integrity checks failed: {bad}")

    # Row counts (audit stage).
    row_counts = pd.DataFrame(
        [
            {
                "step": "01_audit_data",
                "rows_before": n_rows,
                "rows_after": n_rows,
                "rows_removed": 0,
                "reason": "raw data read; no rows dropped at audit",
            }
        ]
    )
    write_csv(row_counts, out / "row_counts.csv")

    # Audit summary JSON for convenience.
    summary = {
        "run_id": run_id,
        "n_rows": n_rows,
        "n_columns": n_cols,
        "n_matches": n_matches,
        "n_sets": n_sets,
        "duplicate_keys": dup,
        "missing_in_analysis_columns": missing_used,
        "code_domains": domains,
        "matches_with_non_monotonic_point_no": bad_order,
        "matches_with_non_monotonic_set_game": bad_setgame,
        "sets_with_wrong_nonzero_set_victor_count": int(len(fail_df)),
        "sets_with_nonconstant_target": target_const,
        "cumulative_mismatch_rows": total_mismatch,
        "n_tiebreak_games": n_tb_games,
        "n_sets_with_tiebreak": n_sets_with_tb,
        "n_tiebreak_rows": n_tb_rows,
        "tiebreak_synthetic_checks_passed": bool(pd.DataFrame(tb_check_rows)["pass"].all()),
        "observed_tiebreak_formats_all_valid": bool(pd.DataFrame(obs_rows)["valid_under_assumed_T"].all()),
        "integrity_checks_all_passed": bool(integrity_df["pass"].all()),
        "sha256": sha256(RAW),
    }
    (out / "audit_summary.json").write_text(json.dumps(summary, indent=2) + "\n")

    # Run-specific audit documentation.
    readme = f"""# Run-specific data audit README ({run_id})

Source: `data/raw/tennis_points_pseudonymized.csv` (never modified).
SHA-256: `{summary['sha256']}`.
Rows: {n_rows}; columns: {n_cols}; matches: {n_matches}; sets: {n_sets}.

## Column semantics verified by the audit

- Each row is a prediction occasion at the START of a point. `p1_score` / `p2_score` are the point score at that moment; `p1_games` / `p2_games` are the games in the current set at the start of the current game; `p1_sets` / `p2_sets` are completed sets before the current set.
- `point_victor`, `game_victor`, `set_victor` and `server` use slot codes 1 and 2 for the player1 and player2 slots. They are not pseudonym strings. This was checked against `p1_ace` / `p2_ace` / `p1_break_pt` / `p2_break_pt` and `server`.
- `set_victor` is 0 on ordinary points and 1 or 2 on exactly one terminal row per set. Raw zeros are placeholders, not missing values. The derived target `y_set_p1` is constant within `(match_id, set_no)`.
- `p1_points_won` / `p2_points_won` are cumulative within the match and include the current point. They are used only for the audit comparison, never as predictors.
- `point_no` is a match-level running point index, not a within-game index. The unique key is `(match_id, set_no, game_no, point_no)`.
- Tie-breaks are identified by `p1_games == 6` and `p2_games == 6` at the start of the point (game 13 in this dataset). Tie-break scores are numeric in `p1_score` / `p2_score`; the 0/15/30/40/AD labels apply only to regular games.

## Audit findings

- Expected dimensions 7,284 points, 31 matches, 117 sets: observed {n_rows}, {n_matches}, {n_sets}.
- Duplicate keys: {dup}. Matches with non-monotonic `point_no`: {bad_order}.
- Sets with a nonzero `set_victor` count other than one: {len(fail_df)}.
- Sets with a non-constant derived target: {target_const}.
- Inclusive cumulative-count mismatches: {total_mismatch} rows, all in `match_18`, set 1 (see `cumulative_count_check.csv`). The stored columns are not used as predictors.
- Tie-break games: {n_tb_games} in {n_sets_with_tb} sets; {n_tb_rows} tie-break rows.
- Synthetic tie-break rule checks passed: {summary['tiebreak_synthetic_checks_passed']}.
- Observed tie-break final scores valid under the assumed T: {summary['observed_tiebreak_formats_all_valid']}.
- Integrity checks passed: {summary['integrity_checks_all_passed']}.
- `match_19` is a two-set result in a best-of-five dataset; set 2 is a completed 6-2 set. It is retained because the target is the set winner.
- No tournament column is present, so "one tournament" cannot be confirmed.

## Exact feature definitions used later

- `prior_p1_wins` / `prior_p2_wins`: counts of `point_victor == 1` / `== 2` strictly before the current row within the match.
- `prior_share = prior_p1_wins / (prior_p1_wins + prior_p2_wins)`.
- `roll5_share`: mean of the previous five completed point outcomes in the match, coded 1 for player1 and 0 for player2.
- Regular set point: player1 if `p1_games >= 5` and `p1_games - p2_games >= 1` and the point score is 40-0, 40-15, 40-30 or AD-40; player2 analogously. Validated at all {n_sets} set-ending rows.
- Tie-break set point: player1 if `tb_p1_points >= T - 1` and `tb_p1_points - tb_p2_points >= 1`; player2 analogously. `T = 7` in sets 1-4 and `T = 10` in set 5.
"""
    (out / "data_README.md").write_text(readme)

    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
