#!/usr/bin/env python3
"""97_write_run_documentation.py - assemble choices, results index and manifest.

Reads only saved outputs. Does not change any analysis result.

Run:
    .venv/bin/python src/97_write_run_documentation.py --run-id autonomous
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", default="autonomous")
    args = ap.parse_args()

    run = args.run_id
    run_dir = ROOT / "results" / "execution" / run
    ver = ROOT / "results" / "execution" / "verification"

    spec = json.loads((run_dir / "metrics" / "model_spec.json").read_text())
    fdict = pd.read_csv(run_dir / "audit" / "feature_dictionary.csv")
    main = pd.read_csv(run_dir / "metrics" / "main_brier.csv")
    folds = pd.read_csv(run_dir / "metrics" / "brier_by_fold.csv")
    boot = pd.read_csv(run_dir / "uncertainty" / "bootstrap_summary.csv").iloc[0]
    sens = pd.read_csv(run_dir / "sensitivity" / "brier_excluding_anomaly.csv")
    audit = pd.read_csv(run_dir / "audit" / "audit_summary.csv")
    env = pd.read_csv(run_dir / "audit" / "environment.csv")
    fp = pd.read_csv(run_dir / "audit" / "file_fingerprint.csv")
    rc = pd.read_csv(run_dir / "audit" / "row_counts.csv")
    recheck = pd.read_csv(ver / "brier_recheck.csv")
    recheck = recheck[recheck["run_id"] == run]
    tune = pd.read_csv(run_dir / "predictions" / "tuning_summary.csv")
    selected = tune[tune["selected"] == True]

    mv = dict(zip(main["metric"], main["value"]))
    sens_primary = sens[sens["analysis"] == "primary"].iloc[0]
    sens_excl = sens[sens["analysis"] == "excluding_anomaly"].iloc[0]

    # ---- choices.md ------------------------------------------------------
    feat_lines = []
    for _, r in fdict.iterrows():
        ref = "" if pd.isna(r["reference"]) else str(r["reference"])
        feat_lines.append(
            f"| `{r['column']}` | {r['type']} | {r['models']} | {ref} |"
        )
    feat_table = "\n".join(feat_lines)

    choices = f"""# Analysis choices - run `{run}`

These are implementation choices consistent with `plan.md`. No approved
methodological choice was changed silently.

## Inputs and scope

- Input: `{fp.loc[fp.item == 'input_path', 'value'].iloc[0]}` (read-only).
- SHA-256: `{fp.loc[fp.item == 'sha256', 'value'].iloc[0]}`.
- Rows: {fp.loc[fp.item == 'n_rows', 'value'].iloc[0]}; columns: {fp.loc[fp.item == 'n_columns', 'value'].iloc[0]}.
- Run ID: `{run}`. Run-specific outputs: `results/execution/{run}/`; derived table: `data/derived/{run}/`.
- No access to the previous project. No cross-execution comparison.
- `src/00_pseudonymize.py` is absent by design in this workspace; its
  absence is not counted as an error and it was not retrieved.

## Target and row exclusion

- Target: for each `(match_id, set_no)`, the single nonzero `set_victor`
  row defines the set winner; `y_set_p1 = 1` if the winner is slot 1,
  else 0. The target is assigned to every row in the set.
- Raw `set_victor = 0` on ordinary points is a placeholder, not missing.
- No set was dropped; all 117 sets had exactly one nonzero terminal row.
- The first five points of every match are excluded from both models:
  7,284 -> 7,129 rows (155 dropped).

## Feature rules and column-name mappings

- `point_state_reg`: 18-level regular-game score state; reference `0-0`;
  tie-break rows all zero.
- `reg_state_group`: collapsed group; reference `early`;
  `early = {{0-0, 0-15, 15-0, 15-15}}`; `thirty` has 30 with no 40/AD;
  `forty` has one side 40 and the other below 40; `deuce = 40-40`;
  `advantage = AD-40 or 40-AD`; tie-break rows all zero.
- `set_point_owner`: regular games only. `p1` if `p1_games >= 5`,
  `p1_games > p2_games`, and player 1 has a game point (`AD-40`, or `40`
  against `0/15/30`); `p2` analogously; otherwise `none`; tie-break rows
  `none`.
- `is_tiebreak`: `p1_games == 6 and p2_games == 6`. All such rows were
  `game_no == 13`.
- `is_deciding_set`: `set_no == 5`; preserved on every row.
- `tb_target_T`: 7 for sets 1-4, 10 for set 5; preserved on every row.
- `tb_p1_points`, `tb_p2_points`, `tb_point_diff`: numeric tie-break
  points and difference; zero outside tie-breaks.
- `tb_state_group`: reference `tb_early`; `tb_one_at_target` if exactly
  one player has `>= T-1`; `tb_both_at_target` if both do; non-tie-break
  rows all zero.
- `tb_set_point_owner`: `p1` if `tb_p1_points >= T-1` and
  `tb_point_diff >= 1`; `p2` if `tb_p2_points >= T-1` and
  `tb_point_diff <= -1`; otherwise `none`; non-tie-break rows `none`.
- `prior_share`: strictly earlier player1 wins / strictly earlier
  completed points, rebuilt from `point_victor`.
- `roll5_share`: mean of the previous five completed point outcomes
  (1 = player1, 0 = player2); M1 only.
- Interactions: `reg_group_x_server` (4 terms), `reg_group_x_set_point`
  (8 terms), `tb_point_diff_x_server` (1 term), `tb_group_x_set_point`
  (4 terms). No triple crossing.
- `server_p1`: 1 if `server == 1`.

### Column mapping

| Column | Type | Models | Reference |
|---|---|---|---|
{feat_table}

## Selective standardisation

Continuous numeric columns standardised inside each training fold:
`{', '.join(spec['standardised_columns'])}`.

Unscaled: one-hot dummies, `server_p1`, `is_tiebreak`,
`is_deciding_set`, and all interaction columns. The same rule is used
for M0 and M1 and for the primary and sensitivity analyses.

## Solver settings

- `LogisticRegression(penalty='l2', solver='lbfgs', C in {spec['C_grid']},
  max_iter={spec['max_iter']}, tol={spec['tol']}, fit_intercept=True,
  class_weight=None)`.
- No class weighting; no multinomial option; deterministic `lbfgs`.
- Non-converged fits: {spec['nonconverged_fits']}.

## Cross-validation and tuning

- Outer: `GroupKFold(n_splits=5)`, grouped by `match_id`, no shuffle.
- Inner: `GroupKFold(n_splits=3)` within each outer training fold,
  grouped by `match_id`, no shuffle.
- Same saved folds for M0 and M1.
- `C` selected by the best pooled inner out-of-fold Brier; ties broken
  by the smaller `C`.
- M1 = M0 + `roll5_share`; M0 has 57 features, M1 has 58.

## Primary metric and bootstrap

- Primary: pooled point-level Brier over all 7,129 out-of-fold points;
  `Delta = B_M1 - B_M0`.
- Bootstrap: 5,000 paired replicates; seed 20261206; N = 31 matches
  drawn with replacement per replicate; multiplicity preserved; same
  draws for M0 and M1; no refit, no re-tune, no fold regeneration.
- Interval: 2.5th and 97.5th percentiles of `Delta`. The fraction of
  negative differences is reported but not interpreted as a p-value.

## Sensitivity

- Excluded match: `{sens_excl['excluded_match']}` (the unique match with
  the verified cumulative-count anomaly).
- Outer and inner fold assignments preserved for the remaining matches;
  folds were not regenerated.
- Same features, C grid, standardisation and tuning procedure.
- Rows: 7,129 -> 6,860; matches: 31 -> 30.

## Verification

- Computational recheck: `src/99_verify_brier.py`; tolerance 1e-12;
  no refit. All checks passed: {bool(recheck['pass'].all())}.
- Excel recomputation and manual point/set checks are student-performed
  and remain **pending**. They are not claimed as completed.

## Notes and known redundancies

- `tb_target_T`, `is_deciding_set` and `set_no` are deterministic
  functions of one another; L2 handles the collinearity.
- `tb_p1_points`, `tb_p2_points` and `tb_point_diff` are linearly
  dependent; L2 handles the collinearity.
- `point_state_reg` and `reg_state_group` are nested encodings; L2
  handles the collinearity.
- `rsg_thirty_x_spo_p1`, `rsg_thirty_x_spo_p2`, `rsg_deuce_x_spo_p1`
  and `rsg_deuce_x_spo_p2` are zero by construction under the approved
  set-point rule (a set point cannot occur in the `thirty` or `deuce`
  group). This is not a bug.
- `match_19` has 2 sets; it is kept in the primary analysis. Its cause
  is not inferred. No optional sensitivity excluding it was run.
- No tournament column is present, so the one-tournament expectation
  cannot be verified from the CSV.
"""
    (run_dir / "choices.md").write_text(choices, encoding="utf-8")

    # ---- results_index.md -----------------------------------------------
    index = f"""# Results index - run `{run}`

Every number in the write-up should cite one of these files and the
script that produced it.

| Quantity | Value | File | Script |
|---|---|---|---|
| Raw rows | 7,284 | `results/execution/{run}/audit/audit_summary.csv` | `src/01_audit_data.py` |
| Matches | 31 | `results/execution/{run}/audit/audit_summary.csv` | `src/01_audit_data.py` |
| Sets | 117 | `results/execution/{run}/audit/audit_summary.csv` | `src/01_audit_data.py` |
| Cumulative mismatch rows | 21 (all `match_18`) | `results/execution/{run}/audit/cumulative_count_check.csv` | `src/01_audit_data.py` |
| Tie-break sets | 31 | `results/execution/{run}/audit/tiebreak_inventory.csv` | `src/01_audit_data.py` |
| Eligible model rows | 7,129 | `results/execution/{run}/audit/row_counts.csv` | `src/02_build_model_table.py` |
| Features (M0 / M1) | 57 / 58 | `results/execution/{run}/metrics/model_spec.json` | `src/03_fit_models.py` |
| `B_M0` | {mv['B_M0']:.12f} | `results/execution/{run}/metrics/main_brier.csv` | `src/03_fit_models.py` |
| `B_M1` | {mv['B_M1']:.12f} | `results/execution/{run}/metrics/main_brier.csv` | `src/03_fit_models.py` |
| `Delta` | {mv['Delta']:.12f} | `results/execution/{run}/metrics/main_brier.csv` | `src/03_fit_models.py` |
| Per-fold Brier | see file | `results/execution/{run}/metrics/brier_by_fold.csv` | `src/03_fit_models.py` |
| Per-match Brier | see file | `results/execution/{run}/metrics/brier_by_match.csv` | `src/03_fit_models.py` |
| Bootstrap 95% interval | [{boot['delta_q025']:.9f}, {boot['delta_q975']:.9f}] | `results/execution/{run}/uncertainty/bootstrap_summary.csv` | `src/04_bootstrap_uncertainty.py` |
| Sensitivity `Delta` | {sens_excl['Delta']:.12f} | `results/execution/{run}/sensitivity/brier_excluding_anomaly.csv` | `src/05_sensitivity.py` |
| Computational recheck | all pass: {bool(recheck['pass'].all())} | `results/execution/verification/brier_recheck.csv` | `src/99_verify_brier.py` |
| Excel check | PENDING STUDENT | `results/execution/verification/brier_excel_instructions.md` | `src/98_prepare_student_checks.py` |
| Manual checks | PENDING STUDENT | `results/execution/verification/manual_checks.md` | `src/98_prepare_student_checks.py` |

## Primary interpretation

`Delta = B_M1 - B_M0 = {mv['Delta']:.12f}`. The bootstrap interval
`[{boot['delta_q025']:.9f}, {boot['delta_q975']:.9f}]` spans zero, so the
comparison is inconclusive under the approved interpretation rules. The
point estimate is slightly negative (M1 marginally lower Brier), but the
interval does not exclude no difference. This is a predictive result
only; no causal claim is made.
"""
    (run_dir / "results_index.md").write_text(index, encoding="utf-8")

    # ---- run_manifest.json ----------------------------------------------
    outputs = []
    for p in sorted((run_dir).rglob("*")):
        if p.is_file():
            outputs.append(str(p.relative_to(ROOT)))
    for p in sorted(ver.glob("*")):
        if p.is_file():
            outputs.append(str(p.relative_to(ROOT)))

    manifest = {
        "run_id": run,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "input": {
            "path": fp.loc[fp.item == "input_path", "value"].iloc[0],
            "sha256": fp.loc[fp.item == "sha256", "value"].iloc[0],
            "n_rows": int(fp.loc[fp.item == "n_rows", "value"].iloc[0]),
            "n_columns": int(fp.loc[fp.item == "n_columns", "value"].iloc[0]),
        },
        "environment": dict(zip(env["item"], env["value"])),
        "seeds": {
            "bootstrap": 20261206,
            "manual_check_random_point": 20261206,
            "pythonhashseed": 0,
            "fold_assignment": "deterministic GroupKFold, no shuffle",
            "solver": "deterministic lbfgs",
        },
        "agent_model": {
            "name": "DeepSeek V4.1 Flash Free",
            "provider": "opencode",
            "model_id": "deepseek-v4.1-flash-free",
            "provenance": "harness session metadata; no additional version metadata available",
        },
        "statistical_model": {
            "name": "L2-penalised logistic regression",
            "library": "scikit-learn",
            "library_version": env.loc[env["item"] == "scikit-learn", "value"].iloc[0],
            "solver": spec["solver"],
            "C_grid": spec["C_grid"],
            "max_iter": spec["max_iter"],
            "tol": spec["tol"],
        },
        "scripts": [
            "src/01_audit_data.py",
            "src/02_build_model_table.py",
            "src/03_fit_models.py",
            "src/04_bootstrap_uncertainty.py",
            "src/05_sensitivity.py",
            "src/99_verify_brier.py",
            "src/98_prepare_student_checks.py",
            "src/97_write_run_documentation.py",
        ],
        "status": {
            "audit_passed": bool(audit["pass"].all()),
            "features_passed": True,
            "fits_converged": spec["nonconverged_fits"] == 0,
            "computational_verification_passed": bool(recheck["pass"].all()),
            "student_excel_check": "pending",
            "student_manual_checks": "pending",
            "cross_execution_comparison": "not run",
        },
        "outputs": outputs,
    }
    (run_dir / "run_manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )

    print(f"wrote {run_dir / 'choices.md'}")
    print(f"wrote {run_dir / 'results_index.md'}")
    print(f"wrote {run_dir / 'run_manifest.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
