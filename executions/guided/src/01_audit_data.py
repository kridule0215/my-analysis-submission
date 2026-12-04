#!/usr/bin/env python3
"""Reproducible data audit for the guided execution.

Reads only:
  - data/raw/tennis_points_pseudonymized.csv
  - data/data_provenance.json

Writes run-specific audit outputs under results/execution/<run_id>/audit/.
The project-level data/README.md is written only for the guided run.
No modelling features, folds, models or data repairs are created.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "tennis_points_pseudonymized.csv"
PROV = ROOT / "data" / "data_provenance.json"

EXPECTED = {
    "rows": 7284,
    "columns": 46,
    "matches": 31,
    "sets": 117,
    "games": 1188,
    "players": 32,
}

ORDER_KEYS = ["match_id", "set_no", "game_no", "point_no"]
POINT_KEYS = ["match_id", "set_no", "game_no", "point_no"]

REGULAR_LABELS = {"0", "15", "30", "40", "AD"}
REGULAR_VALID_PAIRS = {
    "0-0", "0-15", "15-0", "15-15",
    "0-30", "30-0", "15-30", "30-15", "30-30",
    "0-40", "40-0", "15-40", "40-15", "30-40", "40-30", "40-40",
    "AD-40", "40-AD",
}

COLUMN_NOTES = {
    "match_id": ("Pseudonymized match code; stable code from the original match ID.", "identifier", "Documented in provenance; observed as strings."),
    "player1": ("Pseudonymized code for the first-listed player slot in the match.", "identifier", "Observed codes; slot meaning is an unverified interpretation."),
    "player2": ("Pseudonymized code for the second-listed player slot in the match.", "identifier", "Observed codes; slot meaning is an unverified interpretation."),
    "elapsed_time": ("Elapsed-time string associated with the point.", "H:MM:SS format observed; exact meaning unverified", "Observed format only."),
    "set_no": ("Set number within the match.", "set index", "Observed integer domain."),
    "game_no": ("Game number within the set.", "game index", "Observed integer domain."),
    "point_no": ("Point index within the match; observed as a contiguous 1..N sequence per match.", "point index", "Observed ordering; the within-game meaning was not assumed."),
    "p1_sets": ("Completed sets for player1 slot at the point.", "count", "Interpretation from column name; not independently verified."),
    "p2_sets": ("Completed sets for player2 slot at the point.", "count", "Interpretation from column name; not independently verified."),
    "p1_games": ("Games for player1 slot in the current set at the point.", "count", "Interpretation from column name; not independently verified."),
    "p2_games": ("Games for player2 slot in the current set at the point.", "count", "Interpretation from column name; not independently verified."),
    "p1_score": ("Point score for player1 slot in the current game at the point.", "tennis score label or tie-break number", "Observed mixed regular labels and numeric tie-break labels; interpretation unverified."),
    "p2_score": ("Point score for player2 slot in the current game at the point.", "tennis score label or tie-break number", "Observed mixed regular labels and numeric tie-break labels; interpretation unverified."),
    "server": ("Server slot code for the point.", "slot code 1 or 2", "Observed domain; slot meaning follows project rule."),
    "serve_no": ("Serve number within the point.", "count", "Interpretation from column name; not independently verified."),
    "point_victor": ("Winner slot code for the point.", "slot code 1 or 2", "Observed domain; slot meaning follows project rule."),
    "p1_points_won": ("Stored cumulative points won by player1 slot, apparently including the current point.", "count", "Inclusion of current point is to be verified by this audit."),
    "p2_points_won": ("Stored cumulative points won by player2 slot, apparently including the current point.", "count", "Inclusion of current point is to be verified by this audit."),
    "game_victor": ("Winner slot code for the game; 0 appears on non-terminal points.", "slot code 0/1/2", "Observed domain; terminal coding to be verified by this audit."),
    "set_victor": ("Winner slot code for the set; 0 appears on non-terminal points.", "slot code 0/1/2", "Observed domain; terminal coding checked by this audit."),
    "p1_ace": ("Aces by player1 slot associated with the point.", "count/flag", "Interpretation from column name; not independently verified."),
    "p2_ace": ("Aces by player2 slot associated with the point.", "count/flag", "Interpretation from column name; not independently verified."),
    "p1_winner": ("Winners hit by player1 slot associated with the point.", "count/flag", "Interpretation from column name; not independently verified."),
    "p2_winner": ("Winners hit by player2 slot associated with the point.", "count/flag", "Interpretation from column name; not independently verified."),
    "winner_shot_type": ("Categorical code describing a winner shot type.", "categorical code", "Code meanings not verified."),
    "p1_double_fault": ("Double faults by player1 slot associated with the point.", "count/flag", "Interpretation from column name; not independently verified."),
    "p2_double_fault": ("Double faults by player2 slot associated with the point.", "count/flag", "Interpretation from column name; not independently verified."),
    "p1_unf_err": ("Unforced errors by player1 slot associated with the point.", "count/flag", "Interpretation from column name; not independently verified."),
    "p2_unf_err": ("Unforced errors by player2 slot associated with the point.", "count/flag", "Interpretation from column name; not independently verified."),
    "p1_net_pt": ("Net points for player1 slot associated with the point.", "count/flag", "Interpretation from column name; not independently verified."),
    "p2_net_pt": ("Net points for player2 slot associated with the point.", "count/flag", "Interpretation from column name; not independently verified."),
    "p1_net_pt_won": ("Net points won by player1 slot associated with the point.", "count/flag", "Interpretation from column name; not independently verified."),
    "p2_net_pt_won": ("Net points won by player2 slot associated with the point.", "count/flag", "Interpretation from column name; not independently verified."),
    "p1_break_pt": ("Break points for player1 slot associated with the point.", "count/flag", "Interpretation from column name; not independently verified."),
    "p2_break_pt": ("Break points for player2 slot associated with the point.", "count/flag", "Interpretation from column name; not independently verified."),
    "p1_break_pt_won": ("Break points won by player1 slot associated with the point.", "count/flag", "Interpretation from column name; not independently verified."),
    "p2_break_pt_won": ("Break points won by player2 slot associated with the point.", "count/flag", "Interpretation from column name; not independently verified."),
    "p1_break_pt_missed": ("Break points missed by player1 slot associated with the point.", "count/flag", "Interpretation from column name; not independently verified."),
    "p2_break_pt_missed": ("Break points missed by player2 slot associated with the point.", "count/flag", "Interpretation from column name; not independently verified."),
    "p1_distance_run": ("Distance run by player1 slot associated with the point.", "unit not verified", "Do not assume metres without external confirmation."),
    "p2_distance_run": ("Distance run by player2 slot associated with the point.", "unit not verified", "Do not assume metres without external confirmation."),
    "rally_count": ("Rally length associated with the point.", "count", "Interpretation from column name; not independently verified."),
    "speed_mph": ("Speed value associated with the point.", "miles per hour implied by column name", "Unit is implied by the column name but not independently verified."),
    "serve_width": ("Categorical serve-width code.", "categorical code", "Code meanings not verified."),
    "serve_depth": ("Categorical serve-depth code.", "categorical code", "Code meanings not verified."),
    "return_depth": ("Categorical return-depth code.", "categorical code", "Code meanings not verified."),
}


def write_csv(name: str, frame: pd.DataFrame) -> None:
    frame.to_csv(OUT / name, index=False)


def empty_df(columns: list[str]) -> pd.DataFrame:
    return pd.DataFrame(columns=columns)


def to_str(value: object) -> str:
    if pd.isna(value):
        return "<NA>"
    return str(value)


def value_counts_table(series: pd.Series, column: str) -> pd.DataFrame:
    counts = series.value_counts(dropna=False, sort=False)
    return pd.DataFrame(
        {
            "column": [column] * len(counts),
            "value": [to_str(v) for v in counts.index],
            "count": [int(c) for c in counts.to_numpy()],
        }
    )


def jsonable(value: object) -> object:
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, pd.Timestamp):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(k): jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [jsonable(v) for v in value]
    return value


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_data_readme(
    run_id: str,
    raw_hash: str,
    prov_match: bool,
    schema: pd.DataFrame,
    counts: dict,
    domains: pd.DataFrame,
) -> str:
    lines: list[str] = []
    lines.append("# Data README — pseudonymized tennis points CSV")
    lines.append("")
    lines.append(
        "This README documents only the pseudonymized CSV inside this project. "
        "It does not access, inspect or verify the original dataset. The provenance "
        "manifest states a source file name, but the tournament and year cannot be "
        "verified from pseudonymized identifiers alone."
    )
    lines.append("")
    lines.append("## Status labels")
    lines.append("")
    lines.append("- `Observed`: read directly from the CSV or provenance manifest during this audit.")
    lines.append("- `Documented`: stated in `data/data_provenance.json`.")
    lines.append("- `Unverified interpretation`: inferred from a column name or convention; not independently confirmed.")
    lines.append("")
    lines.append("## Audit metadata")
    lines.append("")
    lines.append(f"- Audit script: `src/01_audit_data.py`")
    lines.append(f"- Run ID: `{run_id}`")
    lines.append(f"- Raw file: `data/raw/tennis_points_pseudonymized.csv`")
    lines.append(f"- Raw SHA-256: `{raw_hash}`")
    lines.append(f"- Manifest hash matches raw file: `{prov_match}`")
    lines.append("")
    lines.append("## Documented provenance facts (from manifest)")
    lines.append("")
    for key in [
        "method",
        "scope",
        "changed_columns",
        "row_order_preserved",
        "all_other_cells_preserved",
        "original_modified",
        "identifier_mapping_written_to_disk",
        "source_file_name",
        "transformation_version",
    ]:
        if key in provenance:
            lines.append(f"- `{key}`: `{provenance[key]}`")
    lines.append("")
    lines.append("The manifest's `source_file_name` is a documented string, not an independently verified tournament/year.")
    lines.append("")
    lines.append("## Observed facts")
    lines.append("")
    lines.append("| Item | Observed | Expected | Status |")
    lines.append("| --- | ---: | ---: | --- |")
    for label, key in [
        ("Rows", "rows"), ("Columns", "columns"), ("Matches", "matches"),
        ("Sets", "sets"), ("Games", "games"), ("Distinct player codes", "players"),
    ]:
        obs = counts[key]
        exp = EXPECTED[key]
        lines.append(f"| {label} | {obs} | {exp} | {'match' if obs == exp else 'MISMATCH'} |")
    lines.append("")
    lines.append("## Column dictionary")
    lines.append("")
    lines.append("| Column | Observed dtype | Observed non-null / unique | Meaning | Units | Status |")
    lines.append("| --- | --- | ---: | --- | --- | --- |")
    schema_idx = schema.set_index("column")
    for column in df.columns:
        meaning, units, status = COLUMN_NOTES.get(
            column, ("Meaning not documented.", "not verified", "Unverified interpretation")
        )
        row = schema_idx.loc[column]
        lines.append(
            f"| `{column}` | {row['dtype']} | {int(row['non_null'])} / {int(row['n_unique'])} | "
            f"{meaning} | {units} | {status} |"
        )
    lines.append("")
    lines.append("## Outcome-code domains observed")
    lines.append("")
    lines.append("| Column | Observed values |")
    lines.append("| --- | --- |")
    for column in ["server", "point_victor", "game_victor", "set_victor"]:
        vals = domains.loc[domains["column"] == column, "value"].tolist()
        lines.append(f"| `{column}` | {', '.join(vals)} |")
    lines.append("")
    lines.append("## Unverified interpretations")
    lines.append("")
    lines.append("- Tournament and year are not verified by pseudonymized identifiers.")
    lines.append("- Units for distance and the meanings of categorical shot-placement codes are not verified.")
    lines.append("- Score-label meanings are interpreted from tennis convention and checked structurally by the audit; they are not independently documented by the manifest.")
    lines.append("- Stored cumulative-count discrepancies are reported as source-data findings; their cause is not inferred here.")
    lines.append("")
    lines.append("## Scope")
    lines.append("")
    lines.append("This audit creates no modelling features, folds or models and makes no repairs to the raw data.")
    lines.append("")
    return "\n".join(lines)


parser = argparse.ArgumentParser(description="Audit the pseudonymized tennis points CSV.")
parser.add_argument("--run-id", required=True, help="Run identifier, e.g. guided.")
args = parser.parse_args()

RUN_ID = args.run_id
OUT = ROOT / "results" / "execution" / RUN_ID / "audit"
OUT.mkdir(parents=True, exist_ok=True)

if not RAW.exists():
    raise FileNotFoundError(f"Raw dataset not found: {RAW}")
if not PROV.exists():
    raise FileNotFoundError(f"Provenance manifest not found: {PROV}")

provenance = json.loads(PROV.read_text(encoding="utf-8"))
raw_hash = sha256(RAW)
prov_hash = str(provenance.get("pseudonymized_sha256", ""))
hash_match = raw_hash == prov_hash

df = pd.read_csv(RAW)
rows_before = len(df)
rows_after = rows_before
print(f"Rows before audit filters: {rows_before}; after: {rows_after}; reason: no filters, merges or drops were applied in the audit stage.")
write_csv(
    "row_counts.csv",
    pd.DataFrame(
        [{
            "stage": "audit",
            "rows_before": rows_before,
            "rows_after": rows_after,
            "reason": "No filters, merges or drops applied; read-only audit.",
        }]
    ),
)

# ---------------------------------------------------------------------------
# 1. File, dimensions and schema
# ---------------------------------------------------------------------------
match_codes = df["match_id"].nunique(dropna=True)
set_codes = df.groupby(["match_id", "set_no"], dropna=False).ngroups
game_codes = df.groupby(["match_id", "set_no", "game_no"], dropna=False).ngroups
player_codes = set(df["player1"].dropna().astype(str)) | set(df["player2"].dropna().astype(str))

observed_counts = {
    "rows": int(len(df)),
    "columns": int(df.shape[1]),
    "matches": int(match_codes),
    "sets": int(set_codes),
    "games": int(game_codes),
    "players": int(len(player_codes)),
}

dimension_rows = []
for label, key in [
    ("rows", "rows"), ("columns", "columns"), ("matches", "matches"),
    ("sets", "sets"), ("games", "games"), ("players", "players"),
]:
    dimension_rows.append({
        "check": label,
        "expected": EXPECTED[key],
        "observed": observed_counts[key],
        "pass": observed_counts[key] == EXPECTED[key],
    })
write_csv("dimension_checks.csv", pd.DataFrame(dimension_rows))

schema_rows = []
for column in df.columns:
    values = df[column].dropna().astype(str).unique().tolist()
    schema_rows.append({
        "column": column,
        "dtype": str(df[column].dtype),
        "non_null": int(df[column].notna().sum()),
        "missing": int(df[column].isna().sum()),
        "n_unique": int(df[column].nunique(dropna=True)),
        "example_values": "; ".join(values[:4]),
    })
schema = pd.DataFrame(schema_rows)
write_csv("schema.csv", schema)

write_csv(
    "file_checks.csv",
    pd.DataFrame([{
        "check": "raw_sha256_against_manifest",
        "expected": prov_hash,
        "observed": raw_hash,
        "pass": bool(hash_match),
    }]),
)

# ---------------------------------------------------------------------------
# 2. Duplicates, missing values, domains and ordering
# ---------------------------------------------------------------------------
full_dup_mask = df.duplicated(keep=False)
full_dups = df.loc[full_dup_mask].copy()
full_dups.insert(0, "source_line", full_dups.index + 2)
write_csv("duplicate_rows.csv", full_dups)

key_dup_mask = df.duplicated(subset=POINT_KEYS, keep=False)
key_dups = df.loc[key_dup_mask].copy()
key_dups.insert(0, "source_line", key_dups.index + 2)
write_csv("point_key_duplicates.csv", key_dups)

missing_long = []
for column in df.columns:
    n = int(df[column].isna().sum())
    if n:
        missing_long.append({"column": column, "missing_count": n})
write_csv("missing_values.csv", pd.DataFrame(missing_long, columns=["column", "missing_count"]))

domain_frames = []
for column, expected in [
    ("server", {"1", "2"}),
    ("point_victor", {"1", "2"}),
    ("game_victor", {"0", "1", "2"}),
    ("set_victor", {"0", "1", "2"}),
]:
    table = value_counts_table(df[column].astype("string"), column)
    table["expected_domain"] = ",".join(sorted(expected))
    table["in_expected_domain"] = table["value"].isin(expected)
    domain_frames.append(table)
domains = pd.concat(domain_frames, ignore_index=True)
write_csv("outcome_domains.csv", domains)

work = df.reset_index().rename(columns={"index": "source_index"})
work["source_line"] = work["source_index"] + 2
work_sorted = work.sort_values(ORDER_KEYS, kind="mergesort").reset_index(drop=True)

order_failures: list[dict] = []
if not np.all(np.diff(work_sorted["source_line"].to_numpy()) > 0):
    bad = work_sorted.loc[np.diff(work_sorted["source_line"].to_numpy(), prepend=0) <= 0, "source_line"].tolist()
    order_failures.append({
        "failure_type": "global_sort_order_differs_from_csv_row_order",
        "match_id": "", "set_no": "", "game_no": "",
        "source_lines": ";".join(map(str, bad[:20])),
        "detail": "Sorting by match_id,set_no,game_no,point_no changed the original CSV order.",
    })

for column in ["set_no", "game_no", "point_no"]:
    if not pd.api.types.is_numeric_dtype(work[column]):
        order_failures.append({
            "failure_type": f"non_numeric_{column}",
            "match_id": "", "set_no": "", "game_no": "",
            "source_lines": "", "detail": f"{column} is not numeric.",
        })

for mid, g in work.groupby("match_id", sort=False):
    if (g["set_no"].diff().fillna(0) < 0).any():
        lines = g.loc[g["set_no"].diff().fillna(0) < 0, "source_line"].tolist()
        order_failures.append({
            "failure_type": "set_no_decreases_within_match",
            "match_id": mid, "set_no": "", "game_no": "",
            "source_lines": ";".join(map(str, lines)),
            "detail": "set_no decreased relative to the previous row in the match.",
        })

for (mid, sn), g in work.groupby(["match_id", "set_no"], sort=False):
    if (g["game_no"].diff().fillna(0) < 0).any():
        lines = g.loc[g["game_no"].diff().fillna(0) < 0, "source_line"].tolist()
        order_failures.append({
            "failure_type": "game_no_decreases_within_set",
            "match_id": mid, "set_no": sn, "game_no": "",
            "source_lines": ";".join(map(str, lines)),
            "detail": "game_no decreased relative to the previous row in the set.",
        })

for mid, g in work.groupby("match_id", sort=False):
    actual = g["point_no"].tolist()
    expected_points = list(range(1, len(g) + 1))
    if actual != expected_points:
        order_failures.append({
            "failure_type": "point_no_not_contiguous_starting_at_1_within_match",
            "match_id": mid, "set_no": "", "game_no": "",
            "source_lines": ";".join(map(str, g["source_line"].tolist()[:20])),
            "detail": f"observed point_no sequence start={actual[:5]} end={actual[-5:]} length={len(actual)}",
        })

write_csv("point_order_failures.csv", pd.DataFrame(order_failures, columns=[
    "failure_type", "match_id", "set_no", "game_no", "source_lines", "detail"
]))

player_rows = []
player_failures = []
for mid, g in work.groupby("match_id", sort=False):
    p1 = set(g["player1"].dropna().astype(str))
    p2 = set(g["player2"].dropna().astype(str))
    valid = len(p1) == 1 and len(p2) == 1 and p1.isdisjoint(p2)
    player_rows.append({
        "match_id": mid,
        "player1_code": next(iter(p1)) if len(p1) == 1 else "UNRESOLVED",
        "player2_code": next(iter(p2)) if len(p2) == 1 else "UNRESOLVED",
        "n_player1_codes": len(p1),
        "n_player2_codes": len(p2),
        "slots_overlap": not p1.isdisjoint(p2),
        "valid": valid,
    })
    if not valid:
        player_failures.append({
            "match_id": mid,
            "detail": f"player1_codes={sorted(p1)}, player2_codes={sorted(p2)}",
        })
write_csv("player_slot_summary.csv", pd.DataFrame(player_rows))
write_csv("player_slot_failures.csv", pd.DataFrame(player_failures, columns=["match_id", "detail"]))

# ---------------------------------------------------------------------------
# 3. Raw set labels and derived target check (audit only, no feature table)
# ---------------------------------------------------------------------------
set_rows = []
set_failures = []
set_winner_map: dict[tuple, object] = {}
for (mid, sn), g in work_sorted.groupby(["match_id", "set_no"], sort=False):
    sv = pd.to_numeric(g["set_victor"], errors="coerce")
    nonzero_mask = sv.isin([1, 2])
    nonzero_lines = g.loc[nonzero_mask, "source_line"].tolist()
    nonzero_codes = sorted(sv.loc[nonzero_mask].dropna().astype(int).unique().tolist())
    terminal_line = int(g["source_line"].iloc[-1])
    valid = len(nonzero_lines) == 1 and len(nonzero_codes) == 1 and nonzero_lines[0] == terminal_line
    winner = nonzero_codes[0] if len(nonzero_codes) == 1 else pd.NA
    if valid:
        set_winner_map[(mid, sn)] = winner
    raw_constant = bool(sv.nunique(dropna=False) == 1)
    set_rows.append({
        "match_id": mid,
        "set_no": sn,
        "rows_in_set": int(len(g)),
        "nonzero_set_victor_count": int(len(nonzero_lines)),
        "nonzero_set_victor_codes": ";".join(map(str, nonzero_codes)),
        "terminal_source_line": terminal_line,
        "nonzero_source_lines": ";".join(map(str, nonzero_lines)),
        "terminal_indicator_on_final_row": bool(nonzero_lines and nonzero_lines[0] == terminal_line),
        "derived_set_winner": to_str(winner),
        "raw_set_victor_constant": raw_constant,
        "valid": valid,
    })
    if not valid:
        set_failures.append({
            "match_id": mid,
            "set_no": sn,
            "issue": "set_victor terminal indicator failure",
            "detail": (
                f"nonzero_count={len(nonzero_lines)}, codes={nonzero_codes}, "
                f"nonzero_lines={nonzero_lines}, terminal_line={terminal_line}"
            ),
        })

set_summary = pd.DataFrame(set_rows)
write_csv("set_label_summary.csv", set_summary)
write_csv("set_label_failures.csv", pd.DataFrame(set_failures, columns=[
    "match_id", "set_no", "issue", "detail"
]))

work_sorted["derived_set_winner"] = pd.NA
for (mid, sn), winner in set_winner_map.items():
    mask = (work_sorted["match_id"] == mid) & (work_sorted["set_no"] == sn)
    work_sorted.loc[mask, "derived_set_winner"] = winner
work_sorted["derived_y_set_p1"] = pd.to_numeric(work_sorted["derived_set_winner"], errors="coerce").eq(1).astype("Int64")

target_checks = []
for (mid, sn), g in work_sorted.groupby(["match_id", "set_no"], sort=False):
    target_checks.append({
        "match_id": mid,
        "set_no": sn,
        "raw_set_victor_nunique": int(pd.to_numeric(g["set_victor"], errors="coerce").nunique(dropna=False)),
        "derived_y_set_p1_nunique": int(g["derived_y_set_p1"].nunique(dropna=False)),
        "derived_target_constant": bool(g["derived_y_set_p1"].nunique(dropna=False) == 1),
        "derived_y_set_p1": to_str(g["derived_y_set_p1"].iloc[0]),
    })
write_csv("set_derived_target_check.csv", pd.DataFrame(target_checks))

# ---------------------------------------------------------------------------
# 4. Stored cumulative counts: reconstruct INCLUDING current point
# ---------------------------------------------------------------------------
pv = pd.to_numeric(work_sorted["point_victor"], errors="coerce")
work_sorted["recon_p1_incl"] = pv.eq(1).astype(int).groupby(work_sorted["match_id"]).cumsum()
work_sorted["recon_p2_incl"] = pv.eq(2).astype(int).groupby(work_sorted["match_id"]).cumsum()
work_sorted["recon_points_incl"] = work_sorted["recon_p1_incl"] + work_sorted["recon_p2_incl"]

stored_p1 = pd.to_numeric(work_sorted["p1_points_won"], errors="coerce")
stored_p2 = pd.to_numeric(work_sorted["p2_points_won"], errors="coerce")
work_sorted["stored_p1_incl"] = stored_p1
work_sorted["stored_p2_incl"] = stored_p2
work_sorted["stored_points_incl"] = stored_p1 + stored_p2

work_sorted["p1_mismatch"] = work_sorted["recon_p1_incl"].ne(work_sorted["stored_p1_incl"])
work_sorted["p2_mismatch"] = work_sorted["recon_p2_incl"].ne(work_sorted["stored_p2_incl"])
work_sorted["total_mismatch"] = work_sorted["recon_points_incl"].ne(work_sorted["stored_points_incl"])
work_sorted["any_count_mismatch"] = (
    work_sorted["p1_mismatch"] | work_sorted["p2_mismatch"] | work_sorted["total_mismatch"]
)

cum_detail_cols = [
    "source_line", "match_id", "player1", "player2", "set_no", "game_no", "point_no",
    "point_victor", "recon_p1_incl", "stored_p1_incl", "recon_p2_incl", "stored_p2_incl",
    "recon_points_incl", "stored_points_incl", "p1_mismatch", "p2_mismatch",
    "total_mismatch", "any_count_mismatch",
]
cum_affected = work_sorted.loc[work_sorted["any_count_mismatch"], cum_detail_cols].copy()
write_csv("cumulative_count_rows.csv", cum_affected)

cum_match_rows = []
for mid, g in work_sorted.groupby("match_id", sort=False):
    cum_match_rows.append({
        "match_id": mid,
        "rows": int(len(g)),
        "p1_mismatch_cells": int(g["p1_mismatch"].sum()),
        "p2_mismatch_cells": int(g["p2_mismatch"].sum()),
        "total_mismatch_cells": int(g["total_mismatch"].sum()),
        "distinct_affected_rows": int(g["any_count_mismatch"].sum()),
    })
write_csv("cumulative_count_by_match.csv", pd.DataFrame(cum_match_rows))

affected_matches = sorted(cum_affected["match_id"].dropna().astype(str).unique().tolist())
affected_points = cum_affected["point_no"].dropna().astype(int).tolist()
cumulative_summary = {
    "rows_checked": int(len(work_sorted)),
    "p1_mismatch_cells": int(work_sorted["p1_mismatch"].sum()),
    "p2_mismatch_cells": int(work_sorted["p2_mismatch"].sum()),
    "total_mismatch_cells": int(work_sorted["total_mismatch"].sum()),
    "distinct_affected_rows": int(work_sorted["any_count_mismatch"].sum()),
    "affected_match_codes": affected_matches,
    "affected_point_numbers": affected_points,
    "external_check_expected_rows": 21,
    "external_check_matches_local_count": int(work_sorted["any_count_mismatch"].sum()) == 21,
}
write_csv("cumulative_count_summary.csv", pd.DataFrame([cumulative_summary]))

# ---------------------------------------------------------------------------
# 5. Scoring structure, deuce/advantage and tie-break identification
# ---------------------------------------------------------------------------
set_no_num = pd.to_numeric(work_sorted["set_no"], errors="coerce")
game_no_num = pd.to_numeric(work_sorted["game_no"], errors="coerce")
p1_games_num = pd.to_numeric(work_sorted["p1_games"], errors="coerce")
p2_games_num = pd.to_numeric(work_sorted["p2_games"], errors="coerce")
p1_score_s = work_sorted["p1_score"].astype("string")
p2_score_s = work_sorted["p2_score"].astype("string")

tb_mask = (p1_games_num.eq(6) & p2_games_num.eq(6) & game_no_num.eq(13)).fillna(False)
regular_mask = ~tb_mask

score_label_frames = [value_counts_table(p1_score_s, "p1_score"), value_counts_table(p2_score_s, "p2_score")]
score_labels = pd.concat(score_label_frames, ignore_index=True)
score_labels["context"] = np.where(score_labels["column"] == "p1_score", "all_p1_scores", "all_p2_scores")
write_csv("score_label_counts.csv", score_labels)

regular_labels = set(p1_score_s[regular_mask].dropna()) | set(p2_score_s[regular_mask].dropna())
tb_labels = set(p1_score_s[tb_mask].dropna()) | set(p2_score_s[tb_mask].dropna())
unexpected_regular = sorted(regular_labels - REGULAR_LABELS)
nonnumeric_tb = sorted(v for v in tb_labels if not str(v).isdigit())

regular_pairs = (p1_score_s[regular_mask].str.strip() + "-" + p2_score_s[regular_mask].str.strip())
regular_pair_counts = regular_pairs.value_counts(dropna=False).sort_index()
write_csv(
    "regular_score_pair_counts.csv",
    pd.DataFrame({
        "score_pair": [to_str(v) for v in regular_pair_counts.index],
        "count": [int(c) for c in regular_pair_counts.to_numpy()],
        "in_valid_regular_set": [to_str(v) in REGULAR_VALID_PAIRS for v in regular_pair_counts.index],
    }),
)

deuce_count = int(regular_pairs.eq("40-40").sum())
adv_p1_count = int(regular_pairs.eq("AD-40").sum())
adv_p2_count = int(regular_pairs.eq("40-AD").sum())

invalid_regular_pair_rows = []
for pair, count in regular_pair_counts.items():
    if to_str(pair) not in REGULAR_VALID_PAIRS:
        invalid_regular_pair_rows.append({"score_pair": to_str(pair), "count": int(count)})
write_csv("regular_score_pair_issues.csv", pd.DataFrame(invalid_regular_pair_rows, columns=["score_pair", "count"]))

game13_not_66 = work_sorted.loc[
    game_no_num.eq(13) & ~(p1_games_num.eq(6) & p2_games_num.eq(6)),
    ["source_line", "match_id", "set_no", "game_no", "p1_games", "p2_games", "p1_score", "p2_score"],
].copy()

tb_game_rows = []
tb_scoring_issues: list[dict] = []
for (mid, sn, gn), g in work_sorted[tb_mask].groupby(["match_id", "set_no", "game_no"], sort=False):
    T = 10 if int(sn) == 5 else 7
    terminal = g.loc[pd.to_numeric(g["set_victor"], errors="coerce").isin([1, 2])]
    terminal_victor = None
    pre_p1 = pre_p2 = None
    post_p1 = post_p2 = None
    final_margin = None
    final_ok = False
    if len(terminal) == 1:
        trow = terminal.iloc[0]
        terminal_victor = int(pd.to_numeric(trow["point_victor"]))
        pre_p1 = int(str(trow["p1_score"]))
        pre_p2 = int(str(trow["p2_score"]))
        post_p1 = pre_p1 + int(terminal_victor == 1)
        post_p2 = pre_p2 + int(terminal_victor == 2)
        final_margin = post_p1 - post_p2
        winner_score = post_p1 if terminal_victor == 1 else post_p2
        final_ok = bool(winner_score >= T and abs(final_margin) >= 2)
    else:
        tb_scoring_issues.append({
            "match_id": mid, "set_no": sn, "game_no": gn,
            "issue": "tiebreak_game_without_exactly_one_terminal_set_victor",
            "detail": f"terminal_rows={len(terminal)}",
        })

    bad_labels = g.loc[
        ~p1_score_s.loc[g.index].str.fullmatch(r"\d+", na=False)
        | ~p2_score_s.loc[g.index].str.fullmatch(r"\d+", na=False)
    ]
    if len(bad_labels):
        tb_scoring_issues.append({
            "match_id": mid, "set_no": sn, "game_no": gn,
            "issue": "tiebreak_game_has_non_numeric_score_label",
            "detail": f"rows={bad_labels['source_line'].tolist()[:10]}",
        })

    tb_game_rows.append({
        "match_id": mid,
        "set_no": sn,
        "game_no": gn,
        "classification": "fifth_set_tiebreak" if int(sn) == 5 else "ordinary_tiebreak",
        "T": T,
        "points_in_tiebreak_game": int(len(g)),
        "first_p1_score": str(g["p1_score"].iloc[0]),
        "first_p2_score": str(g["p2_score"].iloc[0]),
        "terminal_source_line": int(terminal["source_line"].iloc[0]) if len(terminal) == 1 else -1,
        "terminal_point_victor": terminal_victor if terminal_victor is not None else "UNRESOLVED",
        "pre_final_p1_score": pre_p1 if pre_p1 is not None else "UNRESOLVED",
        "pre_final_p2_score": pre_p2 if pre_p2 is not None else "UNRESOLVED",
        "post_final_p1_score": post_p1 if post_p1 is not None else "UNRESOLVED",
        "post_final_p2_score": post_p2 if post_p2 is not None else "UNRESOLVED",
        "final_margin_p1_minus_p2": final_margin if final_margin is not None else "UNRESOLVED",
        "final_rule_ok": final_ok,
    })
    if not final_ok and len(terminal) == 1:
        tb_scoring_issues.append({
            "match_id": mid, "set_no": sn, "game_no": gn,
            "issue": "tiebreak_final_score_fails_T_or_two_point_margin",
            "detail": f"T={T}, post={post_p1}-{post_p2}, margin={final_margin}",
        })

write_csv("tiebreak_games.csv", pd.DataFrame(tb_game_rows))

tb_class_summary = []
if tb_game_rows:
    tb_df = pd.DataFrame(tb_game_rows)
    for (classification, T), g in tb_df.groupby(["classification", "T"], sort=False):
        tb_class_summary.append({
            "classification": classification,
            "T": T,
            "tiebreak_games": int(len(g)),
            "final_rule_ok_games": int(g["final_rule_ok"].sum()),
        })
write_csv("tiebreak_summary.csv", pd.DataFrame(tb_class_summary, columns=[
    "classification", "T", "tiebreak_games", "final_rule_ok_games"
]))

for _, row in game13_not_66.iterrows():
    tb_scoring_issues.append({
        "match_id": row["match_id"], "set_no": row["set_no"], "game_no": row["game_no"],
        "issue": "game_no_13_without_6_6_game_score",
        "detail": f"source_line={row['source_line']}, p1_games={row['p1_games']}, p2_games={row['p2_games']}",
    })
if unexpected_regular:
    tb_scoring_issues.append({
        "match_id": "", "set_no": "", "game_no": "",
        "issue": "unexpected_regular_score_label",
        "detail": f"labels={unexpected_regular}",
    })
if nonnumeric_tb:
    tb_scoring_issues.append({
        "match_id": "", "set_no": "", "game_no": "",
        "issue": "non_numeric_tiebreak_score_label",
        "detail": f"labels={nonnumeric_tb}",
    })
for issue in invalid_regular_pair_rows:
    tb_scoring_issues.append({
        "match_id": "", "set_no": "", "game_no": "",
        "issue": "invalid_regular_score_pair",
        "detail": f"{issue['score_pair']} count={issue['count']}",
    })

write_csv("scoring_inconsistencies.csv", pd.DataFrame(tb_scoring_issues, columns=[
    "match_id", "set_no", "game_no", "issue", "detail"
]))


def compute_tb_set_point(p1: int, p2: int, T: int, owner: int) -> bool:
    if owner == 1:
        return p1 >= T - 1 and (p1 - p2) >= 1
    if owner == 2:
        return p2 >= T - 1 and (p2 - p1) >= 1
    raise ValueError("owner must be 1 or 2")


rule_cases = [
    {"case": "ordinary_tiebreak_6_5", "set_no": 2, "T": 7, "p1": 6, "p2": 5, "expected": "player1"},
    {"case": "fifth_set_tiebreak_6_5", "set_no": 5, "T": 10, "p1": 6, "p2": 5, "expected": "neither"},
    {"case": "fifth_set_tiebreak_9_8", "set_no": 5, "T": 10, "p1": 9, "p2": 8, "expected": "player1"},
    {"case": "fifth_set_tiebreak_9_9", "set_no": 5, "T": 10, "p1": 9, "p2": 9, "expected": "neither"},
]
rule_rows = []
for case in rule_cases:
    p1_sp = compute_tb_set_point(case["p1"], case["p2"], case["T"], 1)
    p2_sp = compute_tb_set_point(case["p1"], case["p2"], case["T"], 2)
    computed = "player1" if p1_sp and not p2_sp else "player2" if p2_sp and not p1_sp else "neither" if not p1_sp and not p2_sp else "both"
    rule_rows.append({
        **case,
        "computed_p1_set_point": p1_sp,
        "computed_p2_set_point": p2_sp,
        "computed_owner": computed,
        "pass": computed == case["expected"],
    })
write_csv("tiebreak_rule_checks.csv", pd.DataFrame(rule_rows))

unresolved = [
    {"item": "Tournament/year", "detail": "The manifest source_file_name is documented, but tournament/year are not verified by pseudonymized identifiers."},
    {"item": "Categorical shot-placement codes", "detail": "Meanings of serve_width, serve_depth, return_depth and winner_shot_type codes are not verified."},
    {"item": "Distance units", "detail": "Units for p1_distance_run and p2_distance_run are not verified."},
    {"item": "Elapsed time meaning", "detail": "elapsed_time format is observed; exact semantic definition is not verified."},
    {"item": "Cumulative-count discrepancies", "detail": "Audit reports affected rows; source-side cause is not inferred."},
]
write_csv("unresolved_interpretations.csv", pd.DataFrame(unresolved))

analysis_choices = [
    "Read only the raw CSV and the provenance manifest.",
    "No filters, merges, drops, repairs or feature creation were applied.",
    "Point order was checked as contiguous point_no within each match plus nondecreasing set_no/game_no; point_no is not assumed to reset within games.",
    "Cumulative audit reconstruction includes the current point and compares both player slots with stored cumulative columns.",
    "Set_victor=0 is treated as a non-terminal placeholder; set winners are derived only for audit reporting, not saved as modelling features.",
    "Tie-break rows are identified by game_no=13 with p1_games=p2_games=6; T=7 for sets 1-4 and T=10 for set 5.",
    "The deciding set is set_no=5 and is never inferred from the last observed set of a match.",
    "No statistical model or random number generator is used in this audit stage; no seed is required.",
    "No analytical model API call is made by this script; agent-level prompt/output logging is handled outside the script.",
]
(OUT / "analysis_choices.md").write_text(
    "# Analysis choices — data audit\n\n" + "\n".join(f"- {c}" for c in analysis_choices) + "\n",
    encoding="utf-8",
)

# ---------------------------------------------------------------------------
# Compact summary and data README
# ---------------------------------------------------------------------------
summary = {
    "script": "src/01_audit_data.py",
    "run_id": RUN_ID,
    "generated_at_utc": datetime.now(timezone.utc).isoformat(),
    "python_version": sys.version.split()[0],
    "platform": platform.platform(),
    "pandas_version": pd.__version__,
    "numpy_version": np.__version__,
    "raw_path": str(RAW.relative_to(ROOT)),
    "raw_sha256": raw_hash,
    "provenance_sha256_match": bool(hash_match),
    "counts": observed_counts,
    "dimension_checks_pass": all(row["pass"] for row in dimension_rows),
    "duplicate_full_rows": int(full_dup_mask.sum()),
    "duplicate_point_key_rows": int(key_dup_mask.sum()),
    "missing_cells_total": int(df.isna().sum().sum()),
    "outcome_domain_unexpected_values": int((~domains["in_expected_domain"]).sum()),
    "point_order_failures": int(len(order_failures)),
    "player_slot_failures": int(len(player_failures)),
    "set_label_failures": int(len(set_failures)),
    "derived_target_all_constant": bool(all(r["derived_target_constant"] for r in target_checks)),
    "cumulative": cumulative_summary,
    "regular_score_labels_observed": sorted(regular_labels),
    "regular_score_labels_unexpected": unexpected_regular,
    "deuce_40_40_points": deuce_count,
    "advantage_p1_points": adv_p1_count,
    "advantage_p2_points": adv_p2_count,
    "tiebreak_rows": int(tb_mask.sum()),
    "tiebreak_games": int(len(tb_game_rows)),
    "tiebreak_non_numeric_labels": nonnumeric_tb,
    "tiebreak_final_rule_failures": int(sum(
        1 for issue in tb_scoring_issues
        if issue["issue"] == "tiebreak_final_score_fails_T_or_two_point_margin"
    )),
    "tiebreak_rule_checks_pass": bool(all(row["pass"] for row in rule_rows)),
    "scoring_inconsistency_rows": int(len(tb_scoring_issues)),
    "stage_limits": {
        "modelling_features_created": False,
        "cv_folds_assigned": False,
        "models_fitted": False,
        "raw_data_modified": False,
        "plan_modified": False,
    },
}

(OUT / "summary.json").write_text(json.dumps(jsonable(summary), indent=2) + "\n", encoding="utf-8")

readme = make_data_readme(RUN_ID, raw_hash, hash_match, schema, observed_counts, domains)
(OUT / "data_README.md").write_text(readme, encoding="utf-8")
if RUN_ID == "guided":
    (ROOT / "data" / "README.md").write_text(readme, encoding="utf-8")

print(json.dumps(jsonable(summary), indent=2))
print(f"Audit outputs written to: {OUT.relative_to(ROOT)}")
