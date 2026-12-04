# Comparison workspace

Read-only with respect to the three execution bundles. All writes go to
`comparison/results/comparison/`.

---

## 1. What it does

| Script | Purpose |
|---|---|
| `00_freeze_manifest.py` | SHA-256 manifest of the execution bundles |
| `01_inputs_eligibility.py` | input hashes, row counts, guided archive exclusion |
| `02_definitions.py` | target and predictor definitions, feature checks |
| `03_cv_settings.py` | fold integrity, tuning checks, selected C |
| `04_provenance.py` | package versions and recorded model provenance |
| `05_metrics_recompute.py` | headline and sensitivity Brier scores from saved OOF files |
| `06_bootstrap_recompute.py` | bootstrap draw reconstruction and interval checks |
| `07_choices_errors.py` | normalised choices, errors and correction evidence |
| `08_excel_evidence.py` | read-only inspection of the guided Excel workbooks |
| `09_report.py` | generates `results/comparison/report.md` |
| `98_verify_assembly.py` | read-only checks for the submission layout |
| `99_verify_comparison.py` | historical verification harness for the original layout |
| `common.py` | path registry and helpers |

---

## 2. Two verification scripts, deliberately

`99_verify_comparison.py` is the harness that produced the saved verification
evidence. It re-runs scripts 01–09, regenerates the after-manifest, and asserts
that the three source projects are byte-identical to the preserved
before-manifest. It assumes the original four-sibling-project layout and it
writes into `results/`.

It is preserved **verbatim**. Running it here would overwrite the saved results
and would fail the manifest comparison, because the submission layout differs.
It is included because it is part of the evidence, not as an entry point.

`98_verify_assembly.py` is the read-only check for this layout. It does not
modify results and does not re-run the analysis.

---

## 3. Paths

`common.py` resolves the root in this order:

1. `TENNIS_SUBMISSION_ROOT`
2. `submission_root` in `../config/paths.json`
3. the directory above `comparison/`

`COMP` is always local to the file, so the workspace can be copied elsewhere and
pointed at a different `executions/` tree.

---

## 4. Recorded paths inside saved outputs

Six saved CSVs contain absolute paths from the original workspace:
`provenance.csv`, `guided_archive_exclusion.csv`, `manual_verification_status.csv`,
`excel_brier_evidence.csv`, `bootstrap_intervals.csv`, `metrics_recomputed.csv`.

They were not rewritten. They are saved evidence, and editing them would break
the hash checks that validate them. The mapping to submission paths is in
`../docs/path_adaptations.md` §3.

---

## 5. Archive

`archive/postrun_verification_20261130/` holds the pre-change scripts, report and
verification outputs from before the post-run verification improvements. It is
retained so that the improvements can be checked against what they replaced.
