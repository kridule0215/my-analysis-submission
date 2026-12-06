# Path adaptations and editorial changes

This document records every change made to copied code or configuration during
assembly, and the documentation corrections made after assembly (§4.3). Nothing
else in the copied trees was edited. Statistical code, model settings, fold
generation and every saved numeric result are unchanged.

---

## 1. Code changes (comparison workspace only)

The three execution bundles are path-portable as written: every script derives
its root with `Path(__file__).resolve().parents[1]` and then uses
`data/...`, `data/derived/<run>/...` and `results/execution/<run>/...`. Copying a
bundle to `executions/<run>/` therefore required **no** code change.

The comparison workspace did contain absolute paths. Four files were adapted.

### 1.1 `comparison/src/common.py`

Before:

```python
BASE = Path("/Users/krikriminaj")
COMP = BASE / "my-analysis-comparison"
RUNS = {"guided": {"project": BASE / "my-analysis", ...}, ...}
```

After:

```python
COMP = Path(__file__).resolve().parents[1]

def _submission_root() -> Path:
    # 1. TENNIS_SUBMISSION_ROOT environment variable
    # 2. submission_root in config/paths.json
    # 3. the directory that contains comparison/

BASE = _submission_root()
EXECUTIONS = BASE / "executions"
RUNS = {"guided": {"project": EXECUTIONS / "guided", ...}, ...}
```

Resolution order is explicit and documented in the module docstring. `COMP` is
always local to the file, so a copy of `comparison/` can be run in a disposable
directory while pointing at a different `executions/` tree through the
environment variable.

The `ARTIFACTS` registry, tolerances and helper functions are untouched.

### 1.2 `comparison/src/04_provenance.py`

Before:

```python
inputs = pd.read_csv(RUNS["guided"]["project"].parent
                     / "my-analysis-comparison/results/comparison/input_hashes.csv")
```

This assumed the four sibling-project layout. After:

```python
inputs = pd.read_csv(OUT / "input_hashes.csv")
```

`OUT` was added to the `common` import. Without this change the script fails in
the submission layout; it is a functional fix, not a cosmetic one.

### 1.3 `comparison/src/07_choices_errors.py`

The evidence-path prefixes changed from project directory names to bundle paths:

| Before | After |
|---|---|
| `my-analysis` | `executions/guided` |
| `my-analysis-autonomous` | `executions/autonomous` |
| `my-analysis-fresh-session` | `executions/fresh_session` |

These prefixes build strings recorded in `choices.csv`, `errors.csv` and
`correction_evidence.csv`. They are labels, not filesystem reads.

### 1.4 `comparison/src/09_report.py`

The scope table in the generated report now names the bundle paths:

`executions/guided/results/execution/guided`, and likewise for the other two.

---

## 2. Code that was deliberately not changed

| File | Observation | Why unchanged |
|---|---|---|
| `comparison/src/99_verify_comparison.py` | Re-runs scripts 01–09, compares the after-manifest with the preserved before-manifest, and asserts the three source projects are unchanged | It is the historical harness for the original four-project layout. Adapting it would mean rewriting the verification that produced the saved evidence. It is preserved verbatim and documented as layout-specific. Assembly checks are in `98_verify_assembly.py` instead. |
| `comparison/src/00_freeze_manifest.py` | Scans `RUNS[project]["project"]` recursively | Correct as-is under `executions/`, because no bundle contains another bundle |
| `executions/guided/src/02_build_model_table.py` | Error message contains `results/execution/guided/...` | Cosmetic string in a message; no behaviour change |
| `executions/guided/src/04_bootstrap_uncertainty.py` | Docstrings mention `results/execution/guided/...` | Documentation string only |
| `executions/guided/src/01_audit_data.py` | Branches on `RUN_ID == "guided"` | Run IDs are unchanged, so the branch is still correct |

---

## 3. Saved results that contain absolute paths

Six comparison CSVs record the original absolute evidence paths in a `source`
column:

- `provenance.csv`
- `guided_archive_exclusion.csv`
- `manual_verification_status.csv`
- `excel_brier_evidence.csv`
- `bootstrap_intervals.csv`
- `metrics_recomputed.csv`

These files were **not** rewritten. They are saved evidence, and editing them
would invalidate the hash-comparison checks that form part of that evidence.

Consequence: a reader will see `/Users/krikriminaj/...` inside those six files.
The mapping is:

| Recorded path | In this submission |
|---|---|
| `/Users/krikriminaj/my-analysis/...` | `executions/guided/...` |
| `/Users/krikriminaj/my-analysis-autonomous/...` | `executions/autonomous/...` |
| `/Users/krikriminaj/my-analysis-fresh-session/...` | `executions/fresh_session/...` |
| `/Users/krikriminaj/my-analysis-comparison/...` | `comparison/...` |

Also note: because those paths were recorded at run time, re-running the
comparison scripts here would reproduce every numeric value but would rewrite
the `source` strings. That is why the saved outputs are treated as frozen and
are not regenerated as part of the submission.

### 3.1 Other saved outputs that change on re-run

Four further saved CSVs contain the old *relative* project prefixes
(`my-analysis/...`, `my-analysis-autonomous/...`, `my-analysis-fresh-session/...`)
without an absolute path, plus the generated report:

- `choices.csv` (`evidence_path`)
- `errors.csv` (`evidence_path`)
- `planning_stage_errors.csv` (`evidence_path`)
- `correction_evidence.csv` (four evidence columns)
- `excel_brier_evidence.csv` (`workbook`)
- `guided_archive_exclusion.csv` (`excluded_path`)
- `report.md` (the scope table)

These were also left as saved. A relocation test confirmed the consequence
exactly: re-running scripts 01–09 against this submission reproduced **30 CSV
outputs with zero numeric differences**, and the only differences were the path
columns above and three lines of `report.md`. See
`comparison/results/comparison/verification/assembly/assembly_checks.csv` for
the integrity checks and §5 below for the test itself.

---

## 4. Editorial changes

### 4.1 Normalisation of the three `mistakes.md` files

The submission copies of `executions/guided/mistakes.md` and
`executions/fresh_session/mistakes.md` were reworded to remove first-person
voice. `executions/autonomous/mistakes.md` already used impersonal wording and
was not changed.

The rule applied was narrow:

- first-person singular ("I reviewed", "I inspected ... myself") replaced by a
  passive or impersonal construction;
- "the student" as the actor replaced by a description of the inspection method;
- no fact, number, file path, date, error classification or correction was
  changed;
- no new error, check or personal action was added.

Examples:

| Before | After |
|---|---|
| `I reviewed the draft plans myself and communicated ...` | `The draft plans were reviewed and the resulting feedback was communicated ...` |
| `I inspected the saved fitting script and structural traces myself.` | `Manual inspection of the saved fitting script and structural traces, outside the automated check suite.` |
| `This is an agent implementation error that I detected through my own review.` | `This is an agent implementation error detected through manual review.` |
| `I had the old script replaced with the corrected ...` | `The old script was replaced with the corrected ...` |
| `I deduplicated the file and re-ran both scripts` | `The file was deduplicated and both scripts were re-run` |

17 replacements were made in the guided file and 3 in the fresh file. The
original hashes are retained in `manifests/assembly_manifest.csv` (column
`origin_sha256`), and the original files remain unmodified in the source
projects.

### 4.2 Files written for the submission

| File | Nature |
|---|---|
| `README.md` | new |
| `index.html` | new; project web page generated by OpenCode (DeepSeek V4.1 Flash Free) in a separate session from copies of the project documents |
| `requirements.txt` | new |
| `config/paths.json` | new |
| `environments/*.md` | new; quotes values from run-recorded environment files |
| `docs/*.md` | new |
| `comparison/README.md` | new |
| `comparison/src/98_verify_assembly.py` | new; read-only assembly checks |
| `manifests/*.csv` | new; generated at assembly |

At assembly, no historical file was rewritten, renamed or reformatted other than
the `mistakes.md` copies described in §4.1, and no historical metadata (dates,
authors, model names, check outcomes) was added to any copied file. The
corrections made after assembly, including added performer attribution and new
manual checks, are listed separately in §4.3.

### 4.3 Post-assembly corrections (December 2026)

After assembly, the following documentation and evidence files were corrected.
No statistical code, model setting, fold, prediction or numeric result was
changed. The comparison scripts `07` and `08` were adapted but **not re-run**;
the affected saved outputs were corrected by hand to match, so their numeric
content and path columns are exactly as originally saved.

Reasons: (1) the detection of the guided inner-CV error and of the planning-stage
feature error had been attributed to an AI-assisted review, whereas both were
found by manual inspection; the role of ChatGPT in the inner-CV correction is now
stated explicitly (see `executions/guided/mistakes.md`, section 8);
(2) the performer of the guided manual checks was not recorded and is now
recorded; (3) additional manual checks required by the guided `plan.md`
(tie-break set, point after a set boundary, random eligible point) were added.

| File | Change |
|---|---|
| `executions/guided/mistakes.md` | §8: detection and correction columns reworded; note on the role of ChatGPT added |
| `executions/guided/results/execution/guided/archive/20261124T223843743600Z/README.md` | detection attributed to manual inspection; ChatGPT's role in the final correction stated |
| `executions/guided/results/execution/verification/manual_checks.md` | impersonal wording; summaries of all workbook checks added; performer recorded |
| `executions/guided/results/execution/verification/Brier_Excel.xlsx` | sheet renamed `Foglio1` → `Brier_recomputation`; header typo `maual_brier_m1` → `manual_brier_m1`; comparison block against `main_brier.csv`, conclusion and performer added in columns X–Z. Columns A–V (data and formulas) unchanged |
| `executions/guided/results/execution/verification/raw_manual_checks.xlsx` | sheets `Check3_Tiebreak` and `Check4_Random` added, with performer. Existing sheets unchanged |
| `docs/error_analysis.md` | §5 and §6 detection and correction wording; human-check table extended |
| `docs/manual_checks_inventory.md` | performer recorded; new checks added; ChatGPT review row relabelled; required items updated |
| `docs/analysis_and_interpretation.md` | §5: point 8 added on applicability to other matches and tournaments |
| `comparison/src/07_choices_errors.py` | three `detected_by` texts corrected (not re-run) |
| `comparison/src/08_excel_evidence.py` | sheet name and header updated to match the workbook; status table updated (not re-run) |
| `comparison/results/comparison/errors.csv`, `planning_stage_errors.csv`, `correction_evidence.csv` | `detected_by` texts corrected by hand, matching `07` |
| `comparison/results/comparison/manual_verification_status.csv`, `missing_evidence.csv` | performer status and new checks, matching `08` |
| `comparison/results/comparison/report.md` | §10 and §12: performer status and new checks |
| `README.md` | submission guide and disclosures added; status statements updated |
| `manifests/assembly_manifest.csv` | status and hashes updated for the files above |

The following were deliberately **not** changed: the ChatGPT review files in
`executions/guided/results/execution/verification/tennis_cv_correction/`
(kept as original evidence, including `README.md` and `APPLY_IN_OPENCODE.txt`);
the frozen snapshot in `comparison/archive/postrun_verification_20261130/`; and
all files of the autonomous and fresh executions.

`comparison/results/comparison/excel_brier_evidence.csv`,
`excel_brier_row_check.csv` and `excel_manual_check_contents.csv` describe the
two workbooks as they were at comparison time (sheet `Foglio1`, no performer,
two check sheets). They are kept unchanged as a record of that state.

---

## 5. Relocation test

Performed at assembly time, in a disposable directory outside this submission:

1. `comparison/` was copied to a temporary directory.
2. `TENNIS_SUBMISSION_ROOT` was set to this submission.
3. Scripts `01`–`09` were run in the copy.

Result:

- All nine scripts completed without error.
- 30 CSV outputs were compared with the saved versions; **0 numeric
  differences** at `1e-12`.
- The only differences were the path columns listed in §3 and §3.1, and three
  lines of `report.md`.
- `bootstrap_recomputed.csv` and `bootstrap_checks.csv` were byte-identical.

This confirms that the portable path resolution works and that the code still
produces the saved numbers. It also confirms why the saved outputs are kept
frozen: regenerating them would change provenance strings while leaving every
statistic unchanged.

---

## 6. Environment separation

Each execution records its own environment, and the submission does not merge
them into one claim:

| Execution | Recorded by the run | File |
|---|---|---|
| guided | yes | `results/execution/guided/cv/environment.json` |
| autonomous | yes | `results/execution/autonomous/audit/environment.csv` |
| fresh | yes | `results/execution/fresh_session/model_log/environment.txt` |
| comparison | no | none saved; read from the workspace venv at assembly time |

`requirements.txt` gives ranges, not a single pin, precisely because the three
executions did not share one environment. See `environments/*.md`.
