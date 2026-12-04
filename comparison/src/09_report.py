#!/usr/bin/env python3
"""Phase 9: assemble the comparison report from the saved comparison tables."""
from __future__ import annotations

import numpy as np
import pandas as pd

from common import OUT, artifact, load_oof, main_metrics, sens_metrics, write_csv

RUNS3 = ["guided", "autonomous", "fresh"]


def f(x) -> str:
    return repr(float(x))


def pct_table(df: pd.DataFrame, cols: list[str], floatfmt: str = ".10g") -> str:
    d = df[cols].copy()
    for c in d.columns:
        if pd.api.types.is_float_dtype(d[c]):
            d[c] = d[c].map(lambda v: "" if pd.isna(v) else f"{v:{floatfmt}}")
        else:
            d[c] = d[c].map(lambda v: "" if pd.isna(v) else v)
    return d.to_markdown(index=False)


def main() -> None:
    inputs = pd.read_csv(OUT / "input_hashes.csv")
    elig = pd.read_csv(OUT / "eligibility.csv")
    gate = pd.read_csv(OUT / "guided_correction_gate.csv")
    defs = pd.read_csv(OUT / "definition_checks.csv")
    fvals = pd.read_csv(OUT / "feature_value_checks.csv")
    folds = pd.read_csv(OUT / "fold_checks.csv")
    settings = pd.read_csv(OUT / "settings.csv")
    selected = pd.read_csv(OUT / "selected_c.csv")
    fold_brier = pd.read_csv(OUT / "fold_brier.csv")
    per_match = pd.read_csv(OUT / "appendix_per_match_brier.csv")
    agreement = pd.read_csv(OUT / "prediction_agreement.csv")
    prov = pd.read_csv(OUT / "provenance.csv")
    metrics = pd.read_csv(OUT / "metrics_summary.csv")
    boot_int = pd.read_csv(OUT / "bootstrap_intervals.csv")
    boot_checks = pd.read_csv(OUT / "bootstrap_checks.csv")
    errors = pd.read_csv(OUT / "errors.csv")
    excel = pd.read_csv(OUT / "excel_brier_evidence.csv").iloc[0]
    manual = pd.read_csv(OUT / "manual_verification_status.csv")

    # ------------------------------------------------------------------
    # Missing evidence register (explicit, not inferred).
    # ------------------------------------------------------------------
    missing = [
        ("guided", "Full prompt texts", "Only stage summaries in model_call_log.md; no complete prompt archive", "unavailable"),
        ("guided", "Exact AI-model attribution for every stage", "Selector history unverified; Big Pickle declared only in later-stage logs", "unavailable"),
        ("guided", "Consolidated run report", "Stage-level logs exist; no single end-to-end report", "unavailable"),
        ("guided", "Performer of the Excel and manual-check workbooks", "Workbook does not record who entered or verified it", "unavailable"),
        ("autonomous", "Excel Brier workbook", "Only input CSV and instructions are present", "unavailable"),
        ("autonomous", "Student sign-off on manual checks", "Candidates and evidence prepared; conclusions pending", "pending"),
        ("autonomous", "Bootstrap draw table", "Not saved; draws reconstructed from seed and rng.choice and matched exactly", "reconstructed"),
        ("autonomous", "Bootstrap checks file", "Not saved; comparison recomputed interval and replicate consistency", "unavailable"),
        ("autonomous", "Per-fit n_iter log", "Not saved", "unavailable"),
        ("fresh", "Full prompt texts", "Only prompt summaries in agent_calls.jsonl", "unavailable"),
        ("fresh", "Bootstrap draw table", "Not saved; draws reconstructed from seed and rng.integers and matched exactly", "reconstructed"),
        ("fresh", "Excel Brier recomputation", "Not performed", "pending"),
        ("fresh", "Manual point/set checks", "Not performed", "pending"),
        ("fresh", "Inner prediction coverage file", "Not saved as a separate file; cv_checks has 9 rows", "unavailable"),
        ("all", "Original non-pseudonymised dataset", "Not present in any workspace; not required by the assignment", "not required"),
        ("all", "External validation cohort", "No external dataset used or required", "not required"),
        ("all", "Tournament field", "Absent from the CSV; one-tournament expectation unverifiable", "unavailable"),
    ]
    missing_df = pd.DataFrame(missing, columns=["run", "item", "detail", "status"])
    write_csv(missing_df, "missing_evidence.csv")

    # ------------------------------------------------------------------
    # Derived comparison facts.
    # ------------------------------------------------------------------
    m = {r: main_metrics(r) for r in RUNS3}
    s = {r: sens_metrics(r) for r in RUNS3}
    b0_diff_auto = m["autonomous"]["B_M0"] - m["guided"]["B_M0"]
    b1_diff_auto = m["autonomous"]["B_M1"] - m["guided"]["B_M1"]
    d_diff_auto = m["autonomous"]["Delta"] - m["guided"]["Delta"]
    b0_diff_fresh = m["fresh"]["B_M0"] - m["guided"]["B_M0"]
    b1_diff_fresh = m["fresh"]["B_M1"] - m["guided"]["B_M1"]
    d_diff_fresh = m["fresh"]["Delta"] - m["guided"]["Delta"]

    rep_sd = {}
    for r in RUNS3:
        from common import artifact as art
        d = pd.read_csv(art(r, "boot_reps"))
        col = "Delta" if "Delta" in d.columns else "delta"
        rep_sd[r] = float(d[col].std(ddof=1))

    g = load_oof("guided")
    a = load_oof("autonomous")
    fr = load_oof("fresh")
    overall = {}
    for left, right in [("guided", "autonomous"), ("guided", "fresh"), ("autonomous", "fresh")]:
        for model in ("M0", "M1"):
            d = (load_oof(left)[f"p_{model}"] - load_oof(right)[f"p_{model}"]).to_numpy()
            overall[(left, right, model)] = (float(np.mean(np.abs(d))), float(np.max(np.abs(d))))

    fold1 = fold_brier[(fold_brier["run"] == "guided")].set_index("outer_fold")
    auto_fold1 = fold_brier[(fold_brier["run"] == "autonomous")].set_index("outer_fold")
    fresh_fold1 = fold_brier[(fold_brier["run"] == "fresh")].set_index("outer_fold")

    lines: list[str] = []
    add = lines.append

    add("# Comparison of the corrected guided, autonomous and fresh-session runs")
    add("")
    add("Generated by `src/09_report.py` from the tables in `results/comparison/`.")
    add("No model was refitted, retuned, or re-folded. The three source projects were read only.")
    add("")
    add("## 1. Scope and source of truth")
    add("")
    add("| Run | Live results root | Model table |")
    add("|---|---|---|")
    add("| Guided (corrected) | `executions/guided/results/execution/guided` | `executions/guided/data/derived/guided/model_table.csv` |")
    add("| Autonomous | `executions/autonomous/results/execution/autonomous` | `executions/autonomous/data/derived/autonomous/model_table.csv` |")
    add("| Fresh | `executions/fresh_session/results/execution/fresh_session` | `executions/fresh_session/data/derived/fresh_session/model_table.csv` |")
    add("")
    add("The guided archive `results/execution/guided/archive/20261124T223843743600Z/` is superseded and is excluded from every computation.")
    add("")
    add("Evidence labels used in the saved tables: **computed** (independently recalculated here), **declared** (stated in a run's code or logs), **metadata** (hashes, versions, paths, timestamps, presence).")
    add(f"Arithmetic tolerance is `{1e-12:g}` for full-precision sources. Excel cached values are compared with a rounding-aware check at the same tolerance and are reported separately.")
    add("Post-run verification improvements are documented in section 9. They concern validation strictness and reporting wording, not the statistical results.")
    add("")
    add("## 2. Inputs and eligible observations")
    add("")
    add("All three runs use the same raw file, `plan.md` and `AGENTS.md`:")
    add("")
    add(f"- Raw SHA-256: `{inputs.loc[0, 'raw_sha256']}`")
    add(f"- plan.md SHA-256: `{inputs.loc[0, 'plan_sha256']}`")
    add(f"- AGENTS.md SHA-256: `{inputs.loc[0, 'agents_sha256']}`")
    add("")
    add(pct_table(elig, ["run", "raw_rows", "eligible_rows", "rows_removed", "matches", "sets", "duplicate_point_keys", "sensitivity_rows", "sensitivity_matches"], ".0f"))
    add("")
    add("The 155 removed rows are the first five points of each of the 31 matches. The sensitivity analysis removes the whole of `match_18` (269 rows), leaving 6,860 rows and 30 matches. No duplicate point keys occur.")
    add("")
    add("### Guided correction gate")
    add("")
    add(pct_table(gate, ["check", "observed", "pass"], ".10g"))
    add("")
    add(f"Gate passed: **{bool(gate['pass'].all())}**. The live OOF and main-Brier hashes are the corrected ones, and the archive values differ.")
    add("")
    add("## 3. Target and feature definitions")
    add("")
    sem = defs[defs["classification"] == "semantic"]
    add(f"{int(sem['match'].sum())} of {len(sem)} semantic definition checks match across all three runs. All {len(fvals)} canonical predictor values match after row alignment at `1e-12` (largest absolute difference `{fvals[['max_abs_diff_guided_autonomous', 'max_abs_diff_guided_fresh']].to_numpy().max():.3g}`).")
    add("")
    add(pct_table(sem, ["item", "guided", "autonomous", "fresh", "match"], ".10g"))
    add("")
    meta = defs[defs["classification"] == "metadata"]
    add("Two metadata differences are expected and are not semantic mismatches:")
    add("")
    add(pct_table(meta, ["item", "guided", "autonomous", "fresh", "match"], ".10g"))
    add("")
    add("The three runs use different column names and column order, and the autonomous model table keeps an extra `set_winner` identifier column. That column is not in the autonomous predictor list, so it is not used as a predictor.")
    add("")
    add("## 4. Preprocessing, folds, tuning and solver")
    add("")
    add(pct_table(settings, ["setting", "guided", "autonomous", "fresh", "evidence"], ".10g"))
    add("")
    add("### Fold integrity")
    add("")
    add(pct_table(folds, ["check", "guided", "autonomous", "fresh", "pass", "evidence"], ".10g"))
    add("")
    add(f"Outer and inner fold assignments are identical across the three runs: **{bool(folds.loc[folds['check'] == 'outer_fold_assignment_identical', 'pass'].iloc[0])}** for outer and **{bool(folds.loc[folds['check'] == 'inner_fold_assignment_identical', 'pass'].iloc[0])}** for inner.")
    add("")
    add("### Selected C")
    add("")
    sel_disp = selected.copy()
    sel_disp["tie_tolerance"] = sel_disp["tie_tolerance"].map(lambda v: "exact" if float(v) == 0.0 else f"{float(v):g}")
    add(pct_table(sel_disp, ["run", "outer_fold", "model", "selected_C", "selected_C_declared", "tie_tolerance", "agrees"], ".10g"))
    add("")
    add("Guided and fresh select `C=0.1` in outer fold 1 and `C=0.01` elsewhere. Autonomous selects `C=10.0` in outer fold 1 and `C=0.01` elsewhere. Every recomputed selection agrees with the run's own declaration.")
    add("")
    add("## 5. Package and recorded AI-model provenance")
    add("")
    pkg_items = ["Python version", "Platform", "pandas version", "NumPy version", "SciPy version", "scikit-learn version"]
    add(pct_table(prov[prov["item"].isin(pkg_items)], ["item", "guided", "autonomous", "fresh", "evidence_class"], ".10g"))
    add("")
    add("The package versions differ in two places: pandas 3.1.1 vs 3.1.2, and NumPy 2.5.4 vs 2.5.5. scikit-learn, SciPy, Python and the platform are identical.")
    add("")
    ai = prov[prov["item"].isin([
        "Declared AI assistant name", "Declared provider / model ID", "AI assistant version / build",
        "Historical per-message AI attribution verified", "Full prompt texts preserved",
    ])]
    add(pct_table(ai, ["item", "guided", "autonomous", "fresh", "evidence_class"], ".10g"))
    add("")
    add("These are **declarations**, not verified metadata. The guided run records `Big Pickle` only in later-stage logs, and `mistakes.md` records that the selector showed `GLM-5.3-Flash Free` at one point and later reverted. This report therefore does **not** treat Big Pickle as established attribution for the entire guided execution. The autonomous and fresh runs declare `DeepSeek V4.1 Flash Free` from harness session metadata; no independent build metadata is available.")
    add("")
    add("## 6. Primary metrics (computed)")
    add("")
    add(pct_table(metrics[metrics["stage"] == "primary"], ["run", "n_points", "B_M0_recomputed", "B_M1_recomputed", "Delta_recomputed", "max_abs_diff", "pass"], ".17g"))
    add("")
    add("Exact headline values:")
    add("")
    for r in RUNS3:
        add(f"- **{r}**: `B_M0 = {f(m[r]['B_M0'])}`, `B_M1 = {f(m[r]['B_M1'])}`, `Delta = {f(m[r]['Delta'])}`")
    add("")
    add(f"Guided minus fresh: `B_M0` difference `{f(b0_diff_fresh)}`, `B_M1` difference `{f(b1_diff_fresh)}`, `Delta` difference `{f(d_diff_fresh)}`. The two runs are numerically indistinguishable at this precision.")
    add("")
    add(f"Autonomous minus guided: `B_M0` difference `{f(b0_diff_auto)}`, `B_M1` difference `{f(b1_diff_auto)}`, `Delta` difference `{f(d_diff_auto)}`.")
    add("")
    add("### Per-fold Brier")
    add("")
    add(pct_table(fold_brier, ["run", "outer_fold", "n_points", "B_M0", "B_M1", "Delta", "weighted_Delta"], ".10g"))
    add("")
    add("### Cross-run prediction agreement")
    add("")
    add("Overall mean and maximum absolute differences in saved OOF probabilities:")
    add("")
    add("| Pair | Model | Mean abs diff | Max abs diff |")
    add("|---|---|---|---|")
    for (left, right, model), (mean_d, max_d) in overall.items():
        add(f"| {left} vs {right} | {model} | {mean_d:.3e} | {max_d:.3e} |")
    add("")
    gf_m0_mean, gf_m0_max = overall[("guided", "fresh", "M0")]
    gf_m1_mean, gf_m1_max = overall[("guided", "fresh", "M1")]
    add(
        f"Guided and fresh differ by a mean absolute probability difference of `{gf_m0_mean:.3e}` (M0) "
        f"and `{gf_m1_mean:.3e}` (M1), with maxima `{gf_m0_max:.3e}` and `{gf_m1_max:.3e}`. "
        f"Both maxima are below the `1e-12` tolerance used for the saved metrics. "
        "Autonomous differs by about `0.025` on average."
    )
    add("")
    add("Per-fold agreement for guided vs autonomous:")
    add("")
    ga = agreement[(agreement["run_a"] == "guided") & (agreement["run_b"] == "autonomous")]
    add(pct_table(ga, ["outer_fold", "model", "mean_abs_diff", "max_abs_diff"], ".6g"))
    add("")
    add("Outer fold 1 is the only fold where the selected C differs, yet it has the *smallest* guided-vs-autonomous prediction difference. The larger differences occur in folds 2-5, where the same C is used. The selected-C difference alone therefore cannot explain the differences in folds 2-5. No main cause is isolated.")
    add("")
    add("## 7. Bootstrap intervals and draw reconstruction")
    add("")
    add(pct_table(boot_int, ["run", "reported_q025", "q025_from_reconstruction", "reported_q975", "q975_from_reconstruction", "abs_diff_q025_recon", "abs_diff_q975_recon", "pass"], ".17g"))
    add("")
    add("Replicate-level checks:")
    add("")
    add(pct_table(boot_checks, ["run", "check", "n", "max_abs_diff", "tolerance", "pass"], ".6g"))
    add("")
    add("All draws were regenerated from seed `20261206` using each run's recorded sampling call. Guided also saved a draw-count table and per-replicate SHA-256 fingerprints; all 5,000 counts and all 5,000 fingerprints reproduce exactly. Autonomous uses `rng.choice` over the sorted match-ID list, not `rng.integers`; using the wrong call would not reproduce its table. Fresh uses `rng.integers` like guided, and its replicate table also reproduces.")
    add("")
    add("Bootstrap SD of `Delta`: " + ", ".join(f"{r} `{rep_sd[r]:.6g}`" for r in RUNS3) + ".")
    add("")
    add("All three percentile intervals span zero:")
    add("")
    for r in RUNS3:
        row = boot_int[boot_int["run"] == r].iloc[0]
        width = float(row["reported_q975"]) - float(row["reported_q025"])
        add(f"- **{r}**: `[{f(row['reported_q025'])}, {f(row['reported_q975'])}]`, width `{width:.6g}`")
    add("")
    add("Guided and fresh intervals are nearly identical because they use the same integer draw sequence and nearly identical OOF probabilities. The autonomous interval is wider. Its OOF predictions and its draw sequence both differ, but no decomposition was performed and the width is not attributed to a particular implementation difference. The interval describes variation in saved OOF losses only; it does not include refitting, retuning or fold-generation uncertainty.")
    add("")
    add("## 8. Sensitivity analysis")
    add("")
    add(pct_table(metrics[metrics["stage"] == "sensitivity"], ["run", "n_points", "n_matches", "B_M0_recomputed", "B_M1_recomputed", "Delta_recomputed", "max_abs_diff", "pass"], ".17g"))
    add("")
    add("Exact sensitivity values:")
    add("")
    for r in RUNS3:
        add(f"- **{r}**: `B_M0 = {f(s[r]['B_M0'])}`, `B_M1 = {f(s[r]['B_M1'])}`, `Delta = {f(s[r]['Delta'])}`")
    add("")
    add("All three sensitivity tables are full-precision float64, so they were checked at `1e-12`. The guided and fresh sensitivity values agree to about `1e-16`. The autonomous sensitivity Delta remains negative.")
    add("")
    add("## 9. Choices, errors and corrections")
    add("")
    add("The full normalised tables are `choices.csv`, `errors.csv`, `planning_stage_errors.csv` and `correction_evidence.csv`.")
    add("")
    add(pd.crosstab(errors["run"], errors["category"]).to_markdown())
    add("")
    add("Planning-stage errors are included, especially the withdrawn tie-break interpretation in the fresh run: an 11-9 set score was initially read as a ten-point tie-break in a non-deciding set, then correctly recognised as a valid seven-point tie-break. The approved T=7 / T=10 rule was retained and no analysis changed.")
    add("")
    add("Environment setup (missing scientific packages) and the absence of earlier outputs are classified as **initial conditions**, not agent errors.")
    add("")
    add("The guided inner-CV mask error is the only error that changed a saved headline result. The archived pre-correction outputs are excluded; the live corrected outputs are used. The autonomous full-pipeline rerun and the fresh fitting rerun left their headline metrics unchanged, as documented by those runs.")
    add("")
    add("### Post-run verification improvements")
    add("")
    add("Three verification and reporting improvements were made after the initial comparison had run. They tighten validation and wording only; they are not observed failures of any statistical result, and no headline metric, interval or sensitivity value was recomputed or changed.")
    add("")
    add("1. Bootstrap reconstruction now requires exactly 5,000 unique replicate IDs in both the saved and reconstructed tables, requires the two ID sets to be identical, rejects duplicates or missing IDs, and merges one-to-one. Guided draw records are aligned by replicate ID before comparison.")
    add("2. `pass` columns are validated strictly: only explicit boolean representations are accepted, and missing or unrecognised values are rejected rather than coerced to true.")
    add("3. The source-integrity check is repeated after all comparison scripts finish, and the after-manifest is regenerated at that point, so the final state of all three original projects is confirmed after the reruns.")
    add("")
    add("")
    add("## 10. Excel and manual-check evidence (guided)")
    add("")
    add(f"The guided `Brier_Excel.xlsx` contains **{int(excel['formula_cells'])} formula cells**: squared-loss formulas in columns P and Q for {int(excel['data_rows'])} rows, plus five summary formulas (two AVERAGE, one difference, two COUNT). Cached summary values are `B_M0 = {excel['cached_B_M0']}`, `B_M1 = {excel['cached_B_M1']}`, `Delta = {excel['cached_Delta']}`.")
    add("")
    add(f"Compared with the Python metrics, the largest cached difference is `{max(excel['abs_diff_cached_vs_python_B_M0'], excel['abs_diff_cached_vs_python_B_M1'], excel['abs_diff_cached_vs_python_Delta']):.3e}`. That is within `1e-12` but not bitwise identical, consistent with Excel double-precision arithmetic. The rounding-aware check passes: **{bool(excel['agrees_with_python_at_1e_12'])}**.")
    add("")
    add("The workbook does not record who entered or verified it. The separate `manual_checks.md` documents one student-performed check (`prior_share` and `roll5_share` equal 0.6 for `point_no = 6`). The `raw_manual_checks.xlsx` contains completed game-scoring and set-reconstruction sheets, but no performer name.")
    add("")
    add(pct_table(manual, ["run", "check", "status", "performer_recorded"], ".10g"))
    add("")
    add("These workbooks are inspected as evidence, not treated as new assignment requirements. The absence of an Excel workbook for the autonomous and fresh runs is not counted as a failure.")
    add("")
    add("## 11. Interpretation and limitations")
    add("")
    add("- Inputs, targets, features, folds and the C grid are identical across the three runs. The remaining sources of numerical difference are implementation choices: preprocessing scope, solver settings, package versions, column ordering and the resulting C selection.")
    add("- Guided and fresh are effectively the same numerical analysis. Their near-identical probabilities are consistent with the pandas/NumPy patch versions, the `max_iter` difference and the different column order not materially changing the fitted probabilities here; this is an observation from one dataset, not a general guarantee.")
    add("- Autonomous differs materially. Its distinguishing implementation choices are: standardising only 11 continuous columns while leaving dummies unscaled, `tol=1e-8` with `max_iter=20000`, and selecting `C=10.0` in outer fold 1. The selected-C difference alone cannot explain the differences in folds 2-5, where C is identical; fold 1, the only fold with a different C, has the smallest difference. **No main cause is isolated**, and no diagnostic refit was performed.")
    add("- All three point estimates of `Delta` are small relative to their bootstrap intervals, and all three intervals span zero. The intervals describe only resampling variation in the saved OOF losses.")
    add("- No ranking of runs is intended, and no run is preferred because of its result. The comparison is descriptive.")
    add("- No causal claim is made. In particular, the differences are **not** attributed to agent autonomy: the runs also differ in preprocessing and numerical settings, and the guided and fresh runs are both near-identical and differently configured.")
    add("- The fraction of negative bootstrap replicates is descriptive and is not a p-value or posterior probability.")
    add("")
    add("## 12. Missing evidence")
    add("")
    add(pct_table(missing_df, ["run", "item", "detail", "status"], ".10g"))
    add("")
    add("## 13. Saved outputs")
    add("")
    add("All tables are in `results/comparison/`. Each is produced by the numbered script named here:")
    add("")
    add("| Output | Script |")
    add("|---|---|")
    for name, script in [
        ("manifests/before_manifest.csv", "00_freeze_manifest.py"),
        ("input_hashes.csv, eligibility.csv, guided_correction_gate.csv, guided_archive_exclusion.csv", "01_inputs_eligibility.py"),
        ("feature_mapping.csv, predictor_lists.csv, definition_checks.csv, feature_value_checks.csv", "02_definitions.py"),
        ("settings.csv, fold_checks.csv, tuning_checks.csv, selected_c.csv, fold_brier.csv, appendix_per_match_brier.csv, prediction_agreement.csv", "03_cv_settings.py"),
        ("provenance.csv", "04_provenance.py"),
        ("metrics_recomputed.csv, metrics_summary.csv", "05_metrics_recompute.py"),
        ("bootstrap_recomputed.csv, bootstrap_checks.csv, bootstrap_intervals.csv", "06_bootstrap_recompute.py"),
        ("choices.csv, errors.csv, planning_stage_errors.csv, correction_evidence.csv", "07_choices_errors.py"),
        ("excel_brier_evidence.csv, excel_brier_row_check.csv, excel_manual_check_contents.csv, manual_verification_status.csv", "08_excel_evidence.py"),
        ("report.md, missing_evidence.csv", "09_report.py"),
        ("manifests/after_manifest.csv", "99_verify_comparison.py (via 00_freeze_manifest.py --tag after)"),
        ("verification/comparison_recheck.csv, verification/source_differences.csv, verification/independent_metric_recheck.csv, verification/pass_column_failures.csv, verification/archive_value_hits.csv, verification/output_manifest.csv", "99_verify_comparison.py"),
    ]:
        add(f"| {name} | `src/{script}` |")
    add("")
    add("## Appendix A. Per-match Brier scores")
    add("")
    add("Long table saved as `appendix_per_match_brier.csv`. Rows are aligned by `match_id`, and `Delta = B_M1 - B_M0` is computed within each run. No paired inferential test was performed; the table is descriptive.")
    add("")
    wide = (
        per_match.pivot_table(index=["match_id", "outer_fold"], columns="run", values="Delta")
        .reindex(columns=["guided", "autonomous", "fresh"])
        .reset_index()
    )
    wide.columns = ["match_id", "outer_fold", "Delta_guided", "Delta_autonomous", "Delta_fresh"]
    add(wide.to_markdown(index=False, floatfmt=".6g"))
    add("")
    add("## Appendix B. Full error register")
    add("")
    add(errors[["run", "category", "phase", "description", "correction", "impact"]].to_markdown(index=False))
    add("")

    path = OUT / "report.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {path} ({len(lines)} lines)")
    print(f"Missing-evidence rows: {len(missing_df)}")
    print(f"Errors: {len(errors)}")


if __name__ == "__main__":
    main()
