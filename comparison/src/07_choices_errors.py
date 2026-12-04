#!/usr/bin/env python3
"""Phase 7: normalised analysis choices, errors and correction evidence.

Every entry is transcribed from a run's own documentation. Nothing is
inferred or invented. Categories separate planning-stage errors,
source-data problems, agent mistakes, tool/provenance issues and
initial conditions (environment setup or absent prior outputs).
"""
from __future__ import annotations

import pandas as pd

from common import OUT, RUNS, write_csv

G = "executions/guided"
A = "executions/autonomous"
F = "executions/fresh_session"


def main() -> None:
    choices = [
        # ---------------- guided ----------------
        ("guided", "Target", "Derived set winner from the single nonzero set_victor row; y_set_p1 = 1 if winner is player slot 1", f"{G}/results/execution/guided/audit/analysis_choices.md"),
        ("guided", "Row exclusion", "First five points of each match excluded from both models; 7,284 -> 7,129", f"{G}/results/execution/guided/features/analysis_choices.md"),
        ("guided", "Feature families", "Point-state dummies (reference 0-0), regular-game group (reference early), set-point owner, tie-break state and set-point owner, games/sets/server, prior_share, roll5_share (M1)", f"{G}/results/execution/guided/features/analysis_choices.md"),
        ("guided", "Interactions", "reg_group x server (4), reg_group x set_point (8), tb_point_diff x server (1), tb_state x tb_set_point (4)", f"{G}/results/execution/guided/features/analysis_choices.md"),
        ("guided", "Preprocessing", "StandardScaler fitted on all predictor columns inside each training fold only", f"{G}/results/execution/guided/cv/environment.json"),
        ("guided", "Solver", "lbfgs, max_iter=1000, scikit-learn default tol, default penalty with l1_ratio=0.0 (L2)", f"{G}/results/execution/guided/cv/model_call_log.md"),
        ("guided", "Tuning", "Pooled inner-validation Brier; smaller C wins ties within 1e-12", f"{G}/results/execution/guided/cv/environment.json"),
        ("guided", "Bootstrap", "5,000 paired replicates, seed 20261206, 31 matches with replacement via rng.integers, multiplicity preserved", f"{G}/results/execution/guided/uncertainty/bootstrap_summary.json"),
        ("guided", "Sensitivity", "Exclude whole match_18; preserve saved outer and inner folds; refit and retune", f"{G}/results/execution/guided/sensitivity/summary.json"),
        ("guided", "Verification", "Computational Brier recheck, Excel workbook with formulas and cached values, manual game/set checks", f"{G}/results/execution/verification/"),
        # ---------------- autonomous ----------------
        ("autonomous", "Target", "Derived set winner from the single nonzero set_victor row; y_set_p1 = 1 if winner is player slot 1", f"{A}/results/execution/autonomous/choices.md"),
        ("autonomous", "Row exclusion", "First five points of each match excluded from both models; 7,284 -> 7,129", f"{A}/results/execution/autonomous/choices.md"),
        ("autonomous", "Feature families", "Point-state dummies (reference 0-0), regular-game group (reference early), set-point owner, tie-break state and set-point owner, games/sets/server, prior_share, roll5_share (M1)", f"{A}/results/execution/autonomous/choices.md"),
        ("autonomous", "Interactions", "reg_group x server (4), reg_group x set_point (8), tb_point_diff x server (1), tb_state x tb_set_point (4); no triple crossing", f"{A}/results/execution/autonomous/choices.md"),
        ("autonomous", "Preprocessing", "StandardScaler on 11 continuous columns only; one-hot dummies, server_p1, is_tiebreak, is_deciding_set and interactions left unscaled", f"{A}/results/execution/autonomous/metrics/model_spec.json"),
        ("autonomous", "Solver", "lbfgs, max_iter=20000, tol=1e-8, penalty='l2', fit_intercept=True, class_weight=None", f"{A}/results/execution/autonomous/metrics/model_spec.json"),
        ("autonomous", "Tuning", "Pooled inner-validation Brier; exact smaller C wins", f"{A}/results/execution/autonomous/choices.md"),
        ("autonomous", "Bootstrap", "5,000 paired replicates, seed 20261206, 31 matches with replacement via rng.choice, multiplicity preserved", f"{A}/results/execution/autonomous/uncertainty/bootstrap_settings.json"),
        ("autonomous", "Sensitivity", "Exclude whole match_18; preserve saved folds; refit and retune", f"{A}/results/execution/autonomous/sensitivity/sensitivity_spec.json"),
        ("autonomous", "Verification", "Independent Brier recheck and reproducibility checks; Excel and manual checks pending student", f"{A}/results/execution/autonomous/verification/brier_recheck.csv"),
        # ---------------- fresh ----------------
        ("fresh", "Target", "Derived set winner from the single nonzero set_victor row; y_set_p1 = 1 if winner is player slot 1", f"{F}/results/execution/fresh_session/audit/data_README.md"),
        ("fresh", "Row exclusion", "First five points of each match excluded from both models; 7,284 -> 7,129", f"{F}/results/execution/fresh_session/report.md"),
        ("fresh", "Feature families", "Point-state dummies (reference 0-0), regular-game group (reference early), set-point owner, tie-break state and set-point owner, games/sets/server, prior_share, roll5_share (M1)", f"{F}/results/execution/fresh_session/audit/feature_dictionary.csv"),
        ("fresh", "Interactions", "reg_group x server (4), reg_group x set_point (8), tb_point_diff x server (1), tb_state x tb_set_point (4)", f"{F}/results/execution/fresh_session/audit/feature_dictionary.csv"),
        ("fresh", "Preprocessing", "StandardScaler fitted on all predictor columns inside each training fold only", f"{F}/results/execution/fresh_session/model_log/model_specification.md"),
        ("fresh", "Solver", "lbfgs, max_iter=5000, scikit-learn default tol, l1_ratio=0 (L2)", f"{F}/results/execution/fresh_session/model_log/model_specification.md"),
        ("fresh", "Tuning", "Pooled inner-validation Brier; exact smaller C wins", f"{F}/results/execution/fresh_session/model_log/model_specification.md"),
        ("fresh", "Bootstrap", "5,000 paired replicates, seed 20261206, 31 matches with replacement via rng.integers, multiplicity preserved", f"{F}/results/execution/fresh_session/uncertainty/bootstrap_summary.json"),
        ("fresh", "Sensitivity", "Exclude whole match_18; preserve saved folds; refit and retune", f"{F}/results/execution/fresh_session/sensitivity/sensitivity_summary.json"),
        ("fresh", "Verification", "Reproducibility checks and independent Brier recheck; Excel and manual checks pending student", f"{F}/results/execution/fresh_session/model_log/agent_calls.jsonl"),
    ]
    choices_df = pd.DataFrame(choices, columns=["run", "area", "choice", "evidence_path"])
    write_csv(choices_df, "choices.csv")

    errors = [
        # ---------------- guided: planning ----------------
        ("guided", "planning-stage", "Feature design", "Draft score representation used numeric point/game differences and lost categorical states", "Comparison of the draft feature table with the professor's feedback", "Added categorical regular point-score states, absolute game scores, context interactions and tie-break features", "Draft only; no model fitted", f"{G}/mistakes.md#1-planning-stage-errors"),
        ("guided", "planning-stage", "Target", "Draft assumed set_victor contained a constant winner label throughout each set", "Review against the dataset's terminal-indicator structure", "Validate one terminal nonzero indicator per set, then assign the derived winner to every row", "Draft only; no model fitted", f"{G}/mistakes.md#1-planning-stage-errors"),
        ("guided", "planning-stage", "Tie-break rule", "Draft used T=7 for every set, ignoring the fifth-set ten-point tie-break", "Review against competition rules and observed data", "Use T=7 in sets 1-4 and T=10 in set 5 with a two-point margin; add rule checks", "Draft only; corrected rule implemented", f"{G}/mistakes.md#1-planning-stage-errors"),
        ("guided", "planning-stage", "Audit timing", "Draft compared strictly prior reconstructed counts with stored counts that include the current point", "Review of the audit specification", "Compare post-point reconstructed totals with stored totals; use strictly prior counts as predictors", "Draft only", f"{G}/mistakes.md#1-planning-stage-errors"),
        ("guided", "planning-stage", "Interpretation", "Draft described a zero-spanning interval as a stronger contradiction of the hypothesis", "Statistical review", "Describe zero-spanning intervals as inconclusive; interpret the point estimate separately", "Draft only", f"{G}/mistakes.md#1-planning-stage-errors"),
        ("guided", "planning-stage", "Verification", "Draft specified another agent script instead of a student-performed recomputation", "Comparison with the assignment requirement", "Add a planned Excel recomputation and document completion", "Draft only; Excel workbook present", f"{G}/mistakes.md#1-planning-stage-errors"),
        ("guided", "planning-stage", "Output isolation", "Draft had shared output paths alongside separate execution directories", "Review found inconsistent routing", "Route all stages through results/execution/<run_id>/ and data/derived/<run_id>/", "Draft only; no overwrite claimed", f"{G}/mistakes.md#1-planning-stage-errors"),
        # ---------------- guided: agent ----------------
        ("guided", "agent", "Audit", "Audit initially assumed point_no resets within each game and reported 1,157 ordering failures", "Inspection of consecutive games", "Validate contiguous ordering within each match; reran audit; failures became 0", "Corrected audit is the saved output", f"{G}/mistakes.md#2-guided-execution-data-audit"),
        ("guided", "agent", "Feature construction", "Declared p1_sets_won/p2_sets_won predictors without creating them from raw p1_sets/p2_sets", "First run raised KeyError before writing model_table.csv", "Added numeric copies and a predictor-name uniqueness check; reran", "No model table was written by the failed run", f"{G}/mistakes.md#6-guided-execution-feature-construction"),
        ("guided", "agent", "Feature checks", "Three checks required exactly one dummy per row although the design uses all-zero reference categories", "Second run reported failures; inspection showed all-zero rows matched 0-0, early and tb_early", "Replaced with at-most-one and reference-alignment checks", "Checks corrected; features unchanged", f"{G}/mistakes.md#6-guided-execution-feature-construction"),
        ("guided", "agent", "Feature construction", "set_no written twice in the model table, producing set_no.1 on readback", "Column-name inspection of the saved table", "Deduplicated predictor columns against identifiers; added uniqueness check; rebuilt", "Corrected table used for fitting", f"{G}/mistakes.md#6-guided-execution-feature-construction"),
        ("guided", "agent", "Model fitting", "identical_observations_both_models check looked for predictors in the reduced OOF table", "First run raised KeyError after saving outputs", "Pointed the check back to the model-table dataframe; reran", "Predictions unaffected", f"{G}/mistakes.md#7-guided-execution-model-fitting-and-cross-validation"),
        ("guided", "agent", "Model fitting", "Explicit penalty='l2' passed to scikit-learn 1.9.1 produced 130 FutureWarning rows", "cv/convergence_warnings.csv", "Verified default and explicit L2 give identical coefficients; removed the argument; rebuilt", "No convergence warnings; coefficients unchanged", f"{G}/mistakes.md#7-guided-execution-model-fitting-and-cross-validation"),
        ("guided", "agent", "Inner CV", "Saved inner validation-fold labels were used to select training rows, so each inner validation point received two predictions and C was tuned with the incorrect procedure", "Manual inspection of the saved fitting script (later confirmed by structural traces); the original 46 checks did not test prediction multiplicity", "Corrected the mask so the saved fold is validation; added inner prediction coverage and multiplicity checks; archived old outputs and reran", "Old outputs superseded; corrected live outputs used here", f"{G}/mistakes.md#8-guided-execution-inner-cv-correction-after-independent-review"),
        ("guided", "agent", "Verification", "Ad-hoc post-run verification snippet referenced d instead of draws", "NameError before the check completed", "Corrected the variable name; saved bootstrap outputs were unaffected", "No output affected", f"{G}/mistakes.md#9-guided-execution-paired-match-bootstrap"),
        ("guided", "agent", "Sensitivity", "Parsed only the last line of pretty-printed JSON from recalculate_brier.py", "First sensitivity run raised JSONDecodeError", "Used json.loads on the complete stdout; removed partial outputs; reran", "Partial failed-run outputs removed", f"{G}/mistakes.md#10-guided-execution-sensitivity-stage"),
        # ---------------- guided: source data and tool ----------------
        ("guided", "source-data", "Input data", "Stored cumulative totals inconsistent on 21 rows of match_18, points 21-41", "Cumulative reconstruction compared with stored columns", "Stored columns not used as predictors; match_18 is the approved sensitivity exclusion", "No raw data modified", f"{G}/results/execution/guided/audit/cumulative_count_rows.csv"),
        ("guided", "source-data", "Input data", "Missing technical-field values: speed_mph 752, serve_width 54, serve_depth 54, return_depth 1,309", "Audit missing-value table", "Fields not used as predictors", "No raw data modified", f"{G}/results/execution/guided/audit/missing_values.csv"),
        ("guided", "tool-provenance", "AI attribution", "Model selector history could not be verified; an initial screenshot showed GLM-5.3-Flash Free and the selector later reverted to Big Pickle", "Student observation and screenshot", "Recorded the uncertainty; did not claim a single model for the whole execution", "No statistical output affected", f"{G}/mistakes.md#11-tool-configuration-and-provenance-issues"),
        # ---------------- autonomous ----------------
        ("autonomous", "source-data", "Input data", "Stale cumulative counts on 21 rows of match_18, set 1, points 21-41", "audit/cumulative_count_check.csv", "Stored columns not used; features rebuilt from point_victor; match_18 excluded from sensitivity only", "No rows dropped from primary", f"{A}/mistakes.md#s1-stale-cumulative-counts-in-match_18"),
        ("autonomous", "source-data", "Input data", "match_19 has 2 sets; all other matches have 3-5", "Set inventory and dimension checks", "Retained in primary; documented as a limitation", "No optional sensitivity run", f"{A}/mistakes.md#s2-two-set-match"),
        ("autonomous", "source-data", "Input data", "No tournament column in the CSV", "audit/dimension_checks.csv", "One-tournament expectation recorded as unverifiable", "No methodology change", f"{A}/mistakes.md#s3-no-tournament-column"),
        ("autonomous", "agent", "Audit", "Tie-break inventory computed maximum scores from the whole set and tried to cast AD to int", "First audit run raised ValueError", "Filtered to p1_games == 6 and p2_games == 6 before computing tie-break scores; reran", "Failed run wrote no summary", f"{A}/mistakes.md#a1-tie-break-inventory-used-the-whole-set"),
        ("autonomous", "agent", "Feature construction", "Tie-break state dummies were all zero because values were compared with tb_one_at_target/tb_both_at_target instead of one_at_target/both_at_target", "Post-build distribution check: both dummies summed to 0 although 55 and 22 rows qualified", "Compared with 'tb_' + level; reran; dummies sum to 55 and 22", "No model fitted before the fix", f"{A}/mistakes.md#a2-tie-break-state-dummies-were-all-zero"),
        ("autonomous", "agent", "Feature construction", "Duplicate set_no column produced set_no.1 in the model table", "Column inspection", "Removed set_no from the identifier list; kept the feature column; reran", "Model table has 64 columns with a single set_no feature", f"{A}/mistakes.md#a3-duplicate-set_no-column"),
        ("autonomous", "agent", "Verification", "Draft verification script referenced p_B_M0/p_B_M1", "Code review before execution", "Used p_M0/p_M1", "No output affected", f"{A}/mistakes.md#a4-verification-column-names-caught-before-execution"),
        ("autonomous", "agent", "Feature construction", "Draft interaction block referenced server_p1 before creation", "Code review before execution", "Created server_p1 before the interaction block", "No output affected", f"{A}/mistakes.md#a5-server_p1-referenced-before-creation-caught-before-execution"),
        ("autonomous", "agent", "Verification", "Draft set-boundary candidate selection used point_no == 1, but point_no is match-level", "Code review before execution", "Grouped by (match_id, set_no) and took the first row", "No output affected", f"{A}/mistakes.md#a6-set-boundary-candidate-selection-caught-before-execution"),
        ("autonomous", "agent", "Documentation", "Manifest recorded the pandas version as the scikit-learn version", "Inspection of run_manifest.json", "Added scikit-learn and SciPy to environment.csv; used the scikit-learn row; reran full pipeline", "Primary metrics, bootstrap and sensitivity unchanged after rerun", f"{A}/mistakes.md#a7-manifest-recorded-the-pandas-version-as-the-scikit-learn-version"),
        # ---------------- fresh ----------------
        ("fresh", "source-data", "Input data", "Stored cumulative counts inconsistent on 21 rows of match_18, set 1", "Inclusive cumulative reconstruction vs stored columns", "Stored columns not used; features rebuilt from point_victor; match_18 is the sensitivity exclusion", "No raw data modified", f"{F}/mistakes.md#source-data-problems-not-agent-mistakes"),
        ("fresh", "source-data", "Input data", "match_19 has 2 sets in a best-of-five dataset", "Set-count audit", "Retained because the target is the set winner; disclosed as a limitation", "No methodology change", f"{F}/mistakes.md#source-data-problems-not-agent-mistakes"),
        ("fresh", "source-data", "Input data", "No tournament identifier in the CSV", "Column audit", "Reported as a limitation", "No methodology change", f"{F}/mistakes.md#source-data-problems-not-agent-mistakes"),
        ("fresh", "planning-stage", "Tie-break rule", "Initially treated match_06 set 4 ending 11-9 as evidence of a ten-point tie-break in a non-deciding set", "Re-checked tie-break rules against set-ending rows", "Withdrew the interpretation: 11-9 is a valid seven-point tie-break score; T=7/T=10 retained", "No analysis impact; proposed plan preserved and correction recorded", f"{F}/results/execution/fresh_session/execution_plan_corrections.md"),
        ("fresh", "agent", "Feature construction", "KeyError on tbs__one_at_target because state labels were prefixed tb_ while the interaction builder used unprefixed names", "Script stopped before any model table was written", "Made state labels and dummy vocabulary consistent; kept reference level early", "No model table written by the failed run", f"{F}/mistakes.md#agent-mistakes-and-corrections"),
        ("fresh", "agent", "Feature construction", "Local variable derived shadowed the Path variable for the derived-data directory", "TypeError when saving model_table.csv", "Renamed the loop variable to derived_owner", "Failure occurred before the model table was saved", f"{F}/mistakes.md#agent-mistakes-and-corrections"),
        ("fresh", "agent", "Feature construction", "Duplicate set_no column in the saved model table (64 columns including set_no.1)", "Column inspection after a successful run", "Excluded identifier columns from the feature list; reran; 63 columns", "Corrected table used for fitting", f"{F}/mistakes.md#agent-mistakes-and-corrections"),
        ("fresh", "agent", "Model fitting", "130 scikit-learn deprecation warnings for penalty='l2'", "cv/fit_warnings.csv", "Replaced with l1_ratio=0; reran fitting", "B_M0, B_M1 and Delta bit-identical; warnings file empty", f"{F}/mistakes.md#agent-mistakes-and-corrections"),
        ("fresh", "agent", "Cross-validation", "First draft outer-fold loop assigned training matches as well as test matches", "Reading the fold-assignment code before execution", "Assigned only test matches per fold", "Defect corrected before the first fitting run", f"{F}/mistakes.md#agent-mistakes-and-corrections"),
        ("fresh", "agent", "Documentation", "Duplicated 02_build_model_table row in audit/row_counts.csv after rerunning", "Inspection of row_counts.csv", "Made the append idempotent; deduplicated; reran both scripts", "Model table, OOF predictions, main Brier and sensitivity byte-identical", f"{F}/mistakes.md#agent-mistakes-and-corrections"),
        # ---------------- initial conditions ----------------
        ("fresh", "initial-condition", "Environment setup", "Default python3 lacked NumPy, pandas and scikit-learn", "Import check before any analysis", "Created a local .venv and installed the scientific stack", "No analysis had been run before the correction", f"{F}/mistakes.md#agent-mistakes-and-corrections"),
        ("fresh", "initial-condition", "Prior outputs", "No earlier attempt outputs were present; only AGENTS.md, plan.md and the raw CSV existed", "Workspace inspection before implementation", "Started the pipeline from the audit; assumed no partial output valid", "Initial condition, not an agent error", f"{F}/mistakes.md#agent-mistakes-and-corrections"),
        ("fresh", "initial-condition", "Workspace contents", "src/00_pseudonymize.py and project-level data/README.md absent", "Workspace inspection", "Not created or retrieved; wrote run-specific audit/data_README.md", "Initial condition of the isolated workspace", f"{F}/mistakes.md#source-data-problems-not-agent-mistakes"),
        ("autonomous", "initial-condition", "Workspace contents", "src/00_pseudonymize.py absent by design; no access to the previous project", "Workspace inspection and run manifest", "Not retrieved; documented as expected", "Initial condition, not an agent error", f"{A}/results/execution/autonomous/choices.md"),
    ]
    errors_df = pd.DataFrame(errors, columns=[
        "run", "category", "phase", "description", "detected_by", "correction", "impact", "evidence_path",
    ])
    write_csv(errors_df, "errors.csv")

    planning = errors_df[errors_df["category"] == "planning-stage"].copy()
    write_csv(planning, "planning_stage_errors.csv")

    corrections = [
        {
            "run": "guided",
            "event": "Inner-CV mask correction",
            "detected_by": "Manual inspection of the fitting script; final correction and structural trace prepared by ChatGPT from a manual draft",
            "pre_correction_evidence": f"{G}/results/execution/guided/archive/20261124T223843743600Z",
            "correction_artifact": f"{G}/results/execution/verification/tennis_cv_correction/03_fit_models.py",
            "post_correction_evidence": f"{G}/results/execution/guided/cv/inner_prediction_coverage.csv",
            "verification_evidence": f"{G}/results/execution/verification/tennis_cv_correction/review_evidence/corrected_run_validation.json",
            "live_output_used": "results/execution/guided/predictions/oof_predictions.csv",
            "status": "Corrected live outputs used; archive excluded",
        },
        {
            "run": "autonomous",
            "event": "Full pipeline rerun after A1-A3 and A7",
            "detected_by": "Audit, post-build distribution and manifest inspection",
            "pre_correction_evidence": "not retained separately; documented in mistakes.md",
            "correction_artifact": f"{A}/src/01_audit_data.py; src/02_build_model_table.py; src/97_write_run_documentation.py",
            "post_correction_evidence": f"{A}/results/execution/autonomous/run_manifest.json",
            "verification_evidence": f"{A}/results/execution/autonomous/metrics/reproducibility_checks.csv",
            "live_output_used": "results/execution/autonomous/predictions/oof_predictions.csv",
            "status": "Primary metrics, bootstrap and sensitivity unchanged after rerun",
        },
        {
            "run": "fresh",
            "event": "Fitting rerun after removing penalty='l2'",
            "detected_by": "cv/fit_warnings.csv",
            "pre_correction_evidence": "not retained separately; documented in mistakes.md",
            "correction_artifact": f"{F}/src/03_fit_models.py",
            "post_correction_evidence": f"{F}/results/execution/fresh_session/cv/fit_warnings.csv",
            "verification_evidence": f"{F}/results/execution/fresh_session/metrics/main_brier.csv",
            "live_output_used": "results/execution/fresh_session/predictions/oof_predictions.csv",
            "status": "Metrics bit-identical to the first run",
        },
        {
            "run": "fresh",
            "event": "Row-count deduplication and rerun",
            "detected_by": "audit/row_counts.csv inspection",
            "pre_correction_evidence": "duplicated row removed from audit/row_counts.csv",
            "correction_artifact": f"{F}/src/02_build_model_table.py; src/05_sensitivity.py",
            "post_correction_evidence": f"{F}/results/execution/fresh_session/audit/row_counts.csv",
            "verification_evidence": f"{F}/results/execution/fresh_session/metrics/main_brier.csv",
            "live_output_used": "results/execution/fresh_session/predictions/oof_predictions.csv",
            "status": "Model table, OOF, main Brier and sensitivity byte-identical",
        },
    ]
    write_csv(pd.DataFrame(corrections), "correction_evidence.csv")

    print(errors_df.groupby(["run", "category"]).size().to_string())
    print(f"\nTotal error/condition rows: {len(errors_df)}; planning-stage: {len(planning)}")


if __name__ == "__main__":
    main()
