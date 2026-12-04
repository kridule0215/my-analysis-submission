# Error analysis

This document describes how errors were recorded, which checks detected them,
what was corrected, and what effect each correction had on the saved results.
It distinguishes automated checks from manual checks, and problems in the source
data from mistakes made during the analysis.

Wording is impersonal throughout. Every entry below is traceable to a saved log;
nothing is reconstructed from recollection and no entry is added that is not in a
saved file.

---

## 1. Sources

| Source | Contents |
|---|---|
| `executions/guided/mistakes.md` | Guided run: planning-stage entries, execution errors, source-data notes, tool-provenance note |
| `executions/autonomous/mistakes.md` | Autonomous run: source-data problems (S1–S3), agent mistakes (A1–A7) |
| `executions/fresh_session/mistakes.md` | Fresh run: source-data problems (1–4), agent mistakes (1–9) |
| `comparison/results/comparison/errors.csv` | Normalised register, 43 rows |
| `comparison/results/comparison/planning_stage_errors.csv` | Planning-stage entries extracted separately |
| `comparison/results/comparison/correction_evidence.csv` | For each corrected error, the pre- and post-correction evidence paths |

The register in `errors.csv` mirrors each run's own log. It is **not**
deduplicated across runs, so the same source-data property can appear once per
run that observed it. The 43 rows are therefore 43 run-level entries, not 43
distinct defects.

Distribution as saved:

| Run | Agent | Planning-stage | Source-data | Initial condition | Tool / provenance |
|---|---|---|---|---|---|
| guided | 9 | 7 | 2 | 0 | 1 |
| autonomous | 7 | 0 | 3 | 1 | 0 |
| fresh | 6 | 1 | 3 | 3 | 0 |

`Initial condition` entries are starting-state facts (missing virtual
environment, no earlier outputs, absent pseudonymisation script), not defects in
the analysis. `Tool / provenance` is the guided model-selector observation.

---

## 2. Automated checks

These run inside the analysis code and write a saved table. All counts below are
read from those tables.

### 2.1 Guided execution

| Check file | Rows | Passing |
|---|---|---|
| `results/execution/guided/cv/cv_checks.csv` | 126 | 126 |
| `results/execution/guided/sensitivity/sensitivity_checks.csv` | 387 | 387 |
| `results/execution/guided/features/feature_checks.csv` | 30 | 30 |
| `results/execution/guided/uncertainty/bootstrap_checks.csv` | 24 | 24 |
| `results/execution/guided/audit/dimension_checks.csv` | 6 | 6 |
| `results/execution/guided/audit/tiebreak_rule_checks.csv` | 4 | 4 |
| `results/execution/guided/audit/file_checks.csv` | 1 | 1 |

`cv_checks.csv` grew from 46 to 126 rows during the inner-CV correction: 80
checks were added that count actual out-of-fold assignments per point and test
that every inner-validation point receives exactly one prediction.

### 2.2 Autonomous execution

| Check file | Rows | Passing |
|---|---|---|
| `results/execution/autonomous/audit/feature_checks.csv` | 21 | 21 |
| `results/execution/autonomous/audit/dimension_checks.csv` | 6 | 6 |
| `results/execution/autonomous/audit/domain_checks.csv` | 6 | 6 |
| `results/execution/autonomous/audit/extra_checks.csv` | 4 | 4 |
| `results/execution/autonomous/audit/tiebreak_rule_checks.csv` | 4 | 4 |
| `results/execution/autonomous/audit/key_checks.csv` | 1 | 1 |
| `results/execution/autonomous/metrics/reproducibility_checks.csv` | 6 | 6 |
| `results/execution/autonomous/sensitivity/reproducibility_checks.csv` | 6 | 6 |
| `results/execution/autonomous/verification/brier_recheck.csv` | 20 | 20 |

### 2.3 Fresh session execution

| Check file | Rows | Passing |
|---|---|---|
| `results/execution/fresh_session/audit/integrity_checks.csv` | 11 | 11 |
| `results/execution/fresh_session/audit/leakage_checks.csv` | 7 | 7 |
| `results/execution/fresh_session/audit/tiebreak_rule_checks.csv` | 4 | 4 |
| `results/execution/fresh_session/cv/cv_checks.csv` | 9 | 9 |
| `results/execution/fresh_session/sensitivity/sensitivity_checks.csv` | 4 | 4 |
| `results/execution/fresh_session/uncertainty/bootstrap_checks.csv` | 5 | 5 |
| `results/execution/verification/reproducibility_checks.csv` | 25 | 25 |
| `results/execution/verification/brier_recheck.csv` | 149 | 149 |

The last two paths are correct as written: in the fresh bundle these files sit at
`results/execution/verification/`, one level above the run-specific
`results/execution/fresh_session/` folder, because they cover the run as a whole
rather than one stage. The guided and autonomous bundles use the same
`results/execution/verification/` location, and autonomous additionally has a
run-specific copy.

### 2.4 Comparison workspace

Saved under `comparison/results/comparison/verification/`:

- `comparison_recheck.csv` — 10 checks, 0 failures.
- `output_manifest.csv` — 35 expected outputs, all present.
- `pass_column_failures.csv` — one summary row: 0 not-true, 0 unrecognised.
- `source_differences.csv` — one summary row: all source files byte-identical.
- `independent_metric_recheck.csv` — the independent headline recomputation.

Saved one level up, at `comparison/results/comparison/bootstrap_checks.csv`:

- 25 bootstrap reconstruction checks, 0 failures (guided 10, autonomous 9,
  fresh 6).

What those files record, in aggregate:

- 127 `pass` values validated as explicit booleans; 0 missing, 0 unrecognised.
- 33 analysis outputs re-generated and hash-compared; 0 changed.
- 35 of 35 expected outputs present.

Assembly-time checks added for this submission are in
`comparison/results/comparison/verification/assembly/`; they verify copied-file
integrity and path resolution, and are reported separately from the run-time
checks above.

---

## 3. Manual checks

Two kinds of evidence are kept separate throughout:

- **agent-run automated checks** — scripts that write a saved table, counted in
  §2;
- **human-performed verification** — a person recomputes a value or inspects a
  record independently of the scripts. The calculation may be done in a
  spreadsheet or in Python; the saved guided evidence happens to use Excel, and
  the method is not part of the requirement.

Status is recorded in `docs/manual_checks_inventory.md` and, at run level, in
`comparison/results/comparison/manual_verification_status.csv`.

| Run | Human check | Status |
|---|---|---|
| guided | Brier recomputation (Excel workbook) | completed; cached values agree with the Python scores to `3.05e-16`; performed by Kristal |
| guided | Game scoring (`Check1_Game`) | completed; conclusion present in `raw_manual_checks.xlsx` |
| guided | Set reconstruction (`Check2_Set`) | completed; conclusion present, matches `set_victor` |
| guided | Tie-break set reconstruction (`Check3_Tiebreak`) | completed; `match_01` set 2 tie-break reconstructed (6-8, set 6-7), matches `set_victor` |
| guided | Point after a set boundary (`Check3_Tiebreak`) | completed; point 156 opens set 3 at sets 1-1, games 0-0, score 0-0 |
| guided | Random eligible point (`Check4_Random`) | completed; `match_25` point 12: `prior_share`, `roll5_share` and `y_set_p1` match the model table |
| guided | `prior_share` / `roll5_share` check | completed; recorded as human-performed (3/5 = 0.6) |
| autonomous | Brier recomputation | not performed; input and instructions prepared |
| autonomous | Point/set checks (5 candidates) | not performed; candidates and evidence prepared |
| fresh | Brier recomputation | not performed |
| fresh | Point/set checks | not performed |

All guided workbook checks are attributed (performed by Kristal). The four
autonomous and fresh items are optional and are not required merely because
their templates mark them pending. See `docs/manual_checks_inventory.md` §2 for
the reasoning.

No item is described as completed unless its evidence file contains a recorded
conclusion. The submission does not treat a template as evidence that a check
was performed.

---

## 4. Source-data problems (not agent errors)

These are properties of the input file. They were detected by the audit, were
not repaired, and are handled by documented analysis choices.

| Issue | Detected by | Handling |
|---|---|---|
| Stored cumulative counts inconsistent on 21 rows of `match_18`, set 1, points 21–41 | `audit/cumulative_count_check.csv`, reconstructed from `point_victor` | stored columns are not used as predictors; `match_18` is the sensitivity exclusion |
| `match_19` has 2 sets in a best-of-five dataset | set-count audit | retained; target is the set winner; disclosed as a limitation |
| No tournament column | column audit | the "one tournament" expectation is recorded as unverifiable |
| Missing technical fields: `speed_mph` 752, `serve_width` 54, `serve_depth` 54, `return_depth` 1,309 | `audit/missing_values.csv` | fields are not predictors; no imputation |

The causes of the cumulative-count inconsistency are not established, and no
claim is made about them.

---

## 5. Agent errors and corrections

Each row states how the error was detected and what changed. "Effect" means the
effect on saved results, as recorded in the run's log.

### 5.1 Guided execution

| Error | Detected by | Correction | Effect |
|---|---|---|---|
| Audit assumed `point_no` resets within each game; 1,157 ordering failures | Audit output | validation changed to contiguous ordering within a match | final failure count 0 |
| `p1_sets_won`/`p2_sets_won` declared as predictors but never created | `KeyError` on first run of `02_build_model_table.py` | numeric copies created; predictor-name uniqueness check added | no table written before the fix |
| Three feature checks required exactly one dummy per row, but the design uses all-zero reference categories | Second run reported three failures; inspection of 7,129 rows showed no multi-dummy rows | checks replaced with at-most-one plus reference-alignment checks | feature table rebuilt |
| `set_no` written twice, producing `set_no.1` on readback | Column-name inspection | identifiers deduplicated; uniqueness check added | table rebuilt |
| Predictor check looked in the reduced OOF table instead of the model table | `KeyError` on first run of `03_fit_models.py` | check pointed at the model-table frame | stage rerun |
| Explicit `penalty='l2'` passed to scikit-learn 1.9.1 | 130 `FutureWarning` rows in `cv/convergence_warnings.csv` | argument removed after confirming identical coefficients | none; warnings cleared |
| **Inner validation-fold labels used to select training rows** | Manual inspection of the saved script (later confirmed by structural traces), outside the automated check suite; the original 46 checks tested fold labels, not prediction multiplicity | mask inverted; script replaced; 80 multiplicity/finite checks added; guided rerun | **changed the guided headline result** (see §6) |
| Ad-hoc verification snippet referenced `d` instead of `draws` | `NameError` | variable corrected | none; saved outputs unaffected |
| Only the last line of pretty-printed JSON was parsed | `JSONDecodeError` in the sensitivity stage | full `stdout` parsed with `json.loads` | partial outputs removed; stage rerun |

### 5.2 Autonomous execution

| Error | Detected by | Correction | Effect |
|---|---|---|---|
| Tie-break inventory computed maximum scores from the whole set and tried to cast `AD` to int | Script failure (`ValueError`) | restricted to rows with 6–6 games | failed run wrote no summary |
| Tie-break state dummies all zero (compared against `tb_`-prefixed names) | Post-build distribution check: sums 0 instead of 55 and 22 | comparison fixed | model table overwritten before any fit |
| Duplicate `set_no` column | Column inspection | `set_no` removed from the identifier list | 64-column table, no duplicate |
| Draft verification script used `p_B_M0`/`p_B_M1` | Code review before execution | names corrected | none |
| Draft interaction block referenced `server_p1` before creation | Code review before execution | creation moved earlier | none |
| Set-boundary candidate used `point_no == 1`, but `point_no` is match-level | Code review before execution | grouped by `(match_id, set_no)` | none |
| Manifest recorded the pandas version as the scikit-learn version | Inspection of `run_manifest.json` | environment table extended; manifest corrected; pipeline rerun | metrics, bootstrap and sensitivity unchanged |

### 5.3 Fresh session execution

| Error | Detected by | Correction | Effect |
|---|---|---|---|
| Treated an 11-9 tie-break as a ten-point format (planning stage) | Re-check against set-ending rows | interpretation withdrawn; T=7/T=10 retained | none |
| Default `python3` lacked the scientific stack | Import check | local `.venv` created | none; nothing had run |
| `KeyError` on `tbs__one_at_target` | Script failure | state labels and dummy vocabulary aligned | none; no table written |
| Local variable `derived` shadowed the `Path` object | `TypeError` on save | loop variable renamed | none |
| Duplicate `set_no` column | Column inspection after a successful run | identifiers excluded from the feature list | 63-column table |
| 130 deprecation warnings for `penalty="l2"` | `cv/fit_warnings.csv` | `l1_ratio=0` used | metrics bit-identical; warnings cleared |
| Outer-fold loop assigned training matches as well as test matches | Code reading before first execution | loop assigns test matches only | none; caught before fitting |
| Duplicated `02_build_model_table` row in `audit/row_counts.csv` | Inspection while preparing the report | append made idempotent; file deduplicated | outputs byte-identical |

---

## 6. The one error that changed a saved headline result

The guided inner-CV mask error is the only entry in any log that altered a saved
headline number.

- What happened: the saved inner validation-fold labels were used to select
  training rows, so each inner-validation point received two predictions and one
  was overwritten. C was tuned under this incorrect inner procedure.
- How it was found: manual inspection of the saved fitting script, outside the
  automated check suite; the defect was then confirmed by structural traces. The 46 automated checks present at
  the time did not detect it, because they tested fold labels and missing
  predictions rather than the number of predictions per point.
- Correction: the mask was inverted so the validation fold is used for
  validation. A first draft of the fix was prepared manually and then revised
  into the final corrected script, with 80 multiplicity and finite-value checks
  and structural-trace and recalculation scripts (see
  `executions/guided/mistakes.md`, section 8). The corrected script was verified
  by SHA-256 before use, and the guided pipeline was rerun.
- Evidence: `executions/guided/results/execution/verification/tennis_cv_correction/`
  (original script, patch, structural traces, corrected run validation).
- Consequence for this submission: the superseded outputs are archived at
  `executions/guided/results/execution/guided/archive/20261124T223843743600Z/`
  and are excluded from every comparison. The live corrected outputs are the
  source of truth. The archive is retained as correction evidence, not as an
  alternative result.

Every other recorded error either occurred before an output was written, was
corrected with byte-identical or bit-identical outputs, or affected only
warnings and documentation.

---

## 7. Post-run verification improvements

These were made after the comparison had already run. They tighten validation
and wording. They are **not** observed failures of any statistical result, and
no headline metric, interval or sensitivity value was recomputed or changed.

1. Bootstrap reconstruction now requires exactly 5,000 unique replicate IDs in
   both the saved and the reconstructed table, requires the two ID sets to be
   identical, rejects duplicates and missing IDs, and merges one-to-one. Guided
   draw records are aligned by replicate ID before comparison.
2. `pass` columns are validated strictly: only explicit boolean representations
   are accepted, and missing or unrecognised values are rejected rather than
   coerced to true.
3. The source-integrity check is repeated after all comparison scripts finish,
   and the after-manifest is regenerated at that point, so the final state of the
   source projects is confirmed after the reruns.

The pre-change scripts, report and verification outputs are preserved at
`comparison/archive/postrun_verification_20261130/`.

---

## 8. Limits of this error record

- The record covers errors that were noticed and written down. It cannot
  establish that no undetected error exists.
- Detection methods differ between runs: the guided run had more manual review,
  the autonomous run relied more on self-review before execution. This
  difference is a property of how the runs were conducted and is not evidence
  about their outputs.
- The guided model-selector observation is recorded as unverified. No claim is
  made about which model produced which message, and no claim is made that the
  statistical results were affected.
- Manual checks are incomplete for two of the three runs. Their status is stated
  as pending wherever it is reported.
