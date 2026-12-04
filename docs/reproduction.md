# Reproduction

Reproduction is **optional**. The saved results are the evidence; re-running is
only needed to check that the code still produces them.

Three rules:

1. Never re-run inside this directory if you want to keep the evidence intact.
   Several scripts write into `results/` in place.
2. Do not run `comparison/src/99_verify_comparison.py` here. It is the historical
   harness for the original four-project layout: it re-runs scripts 01–09 and
   compares a regenerated manifest against the preserved one, which cannot match
   the submission layout. Use `98_verify_assembly.py` instead.
3. Full model reproduction was **not** tested during assembly. Only the
   comparison scripts were re-run, in a disposable copy. See §6.

---

## 1. Requirements

- Python 3.14.6, recorded by each of the three execution workspaces and read
  from the comparison workspace's environment at assembly time.
- Dependencies: `python -m pip install -r requirements.txt`.
- `openpyxl` is needed only for `comparison/src/08_excel_evidence.py`, which
  reads the guided Excel workbooks.

The three executions did not share one environment:

| Execution | pandas | NumPy | scikit-learn | Recorded in |
|---|---|---|---|---|
| guided | 3.1.1 | 2.5.4 | 1.9.1 | `executions/guided/results/execution/guided/cv/environment.json` |
| autonomous | 3.1.1 | 2.5.5 | 1.9.1 | `executions/autonomous/results/execution/autonomous/audit/environment.csv` |
| fresh | 3.1.2 | 2.5.5 | 1.9.1 | `executions/fresh_session/results/execution/fresh_session/model_log/environment.txt` |

`requirements.txt` gives ranges because there is no single recorded environment.
Exact byte-identical output is not promised for a different patch level;
agreement within the recorded `1e-12` tolerance is what was observed.

---

## 2. Running one execution

Each bundle is self-contained. From inside the bundle:

```bash
cd executions/guided
python -m pip install -r ../../requirements.txt

python src/01_audit_data.py --run-id guided
python src/02_build_model_table.py --run-id guided
python src/03_fit_models.py --run-id guided
python src/04_bootstrap_uncertainty.py --run-id guided
python src/05_sensitivity.py --run-id guided
```

Flags that actually exist:

- `--run-id` is **required** by the guided scripts (`01`–`05`).
- `--run-id` is optional in the autonomous and fresh scripts; it defaults to
  `autonomous` and `fresh_session` respectively.
- `--force` is accepted by `02_build_model_table.py` and `03_fit_models.py` in
  the guided bundle, and rebuilds a stage that already exists. Without it, the
  scripts refuse to overwrite a successful stage.
- `executions/guided/src/00_pseudonymize.py` takes `--input`, `--output` and
  `--manifest`. The original dataset is not part of this submission, so this
  step cannot and need not be repeated.

Stage dependencies:

- `02` needs the audit outputs from `01`.
- `03` needs `data/derived/<run_id>/model_table.csv` and
  `results/execution/<run_id>/features/predictor_lists.json` from `02`.
- `04` needs the saved out-of-fold predictions from `03`.
- `05` needs the same, **and** the guided bundle additionally reads
  `results/execution/verification/tennis_cv_correction/review_evidence/recalculate_brier.py`
  by relative path. If that file is missing, `05` fails.

Fitting is deterministic: `GroupKFold` without shuffling and `lbfgs`. No seed is
required for the fit. The bootstrap uses seed `20261206` and 5,000 replicates,
recorded in each run's uncertainty output.

---

## 3. Running the comparison

From `comparison/`:

```bash
cd comparison
python -m pip install -r ../requirements.txt

python src/01_inputs_eligibility.py
python src/02_definitions.py
python src/03_cv_settings.py
python src/04_provenance.py
python src/05_metrics_recompute.py
python src/06_bootstrap_recompute.py
python src/07_choices_errors.py
python src/08_excel_evidence.py
python src/09_report.py
```

`00_freeze_manifest.py` is only needed if you want fresh manifests; it scans
`executions/` and writes into `comparison/results/comparison/manifests/`, which
would overwrite the historical ones. Do not run it against this directory.

Path resolution is automatic: `comparison/src/common.py` uses
`TENNIS_SUBMISSION_ROOT`, then `config/paths.json`, then the directory above
`comparison/`.

---

## 4. Disposable copy — full workspace

```bash
WORK="$(mktemp -d)"
cp -R /path/to/my-analysis-submission "$WORK/submission"
cd "$WORK/submission"
python3.14 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
# run the stages you want, inside the copy
```

Nothing in the original directory is touched. Delete `$WORK` when finished.

---

## 5. Disposable copy — comparison only

Copy only the comparison workspace and point it at the original `executions/`:

```bash
WORK="$(mktemp -d)"
cp -R /path/to/my-analysis-submission/comparison "$WORK/comparison"
cd "$WORK/comparison"
export TENNIS_SUBMISSION_ROOT=/path/to/my-analysis-submission
python3.14 -m venv .venv
. .venv/bin/activate
python -m pip install -r ../requirements.txt
python src/05_metrics_recompute.py
```

Writes go to `$WORK/comparison/results/comparison/`. The `executions/` tree is
only read.

Caveat: outputs produced this way carry this workspace's paths in their `source`
columns, so they will not be byte-identical to the saved files. Compare numeric
columns, not hashes.

### Assembly checks

```bash
cd comparison
python src/98_verify_assembly.py
```

Read-only. Verifies that the copied bundles match
`manifests/assembly_manifest.csv` and that path resolution finds all four run
roots. Writes a small report under
`results/comparison/verification/assembly/`. Run it with
`PYTHONDONTWRITEBYTECODE=1` if you do not want a `__pycache__` directory created
inside the submission.

---

## 6. What was and was not tested at assembly

Tested, in a disposable copy outside this directory:

- the adapted comparison code ran end to end (`01`–`09`);
- 30 CSV outputs were compared with the saved versions and showed 0 numeric
  differences at `1e-12`;
- only path columns and three lines of `report.md` differed.

Not tested at assembly:

- re-running the three executions from the raw file;
- refitting any model;
- regenerating folds, bootstrap draws or sensitivity results.

No claim is made that the full pipeline was reproduced during assembly.

---

## 7. What is not reproducible here

| Item | Reason |
|---|---|
| `00_pseudonymize.py` | The original dataset is deliberately excluded |
| Guided pre-correction results | Superseded; archived under `executions/guided/results/execution/guided/archive/20261124T223843743600Z/` and excluded from all computations |
| Human verification | Human steps; evidence is included, the steps are not scripted |
| The original comparison verification | Layout-specific; preserved verbatim at `comparison/src/99_verify_comparison.py` and documented in `docs/path_adaptations.md` |
