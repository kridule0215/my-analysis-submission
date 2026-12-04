# Mistakes

This log distinguishes planning-stage errors from errors observed during execution.

Planning-stage entries concern incorrect or insufficient specifications in draft plans. They do not imply that models were fitted or incorrect statistical results were produced.

The draft plans were reviewed and the resulting feedback was communicated to OpenCode. These reviews are distinct from the independent checks planned for the final results.

## 1. Planning-stage errors

| Error or specification problem | How it was detected | Reason visible in the draft | Correction | Lesson learned |
| --- | --- | --- | --- | --- |
| Score representation did not adequately implement the professor's feedback | Comparison of the draft feature table with the professor's feedback | The draft used numeric point and game differences, losing categorical states and absolute game-score context | Added categorical regular point-score states, absolute game scores, selected context interactions and separate tie-break features | Check that the actual feature definitions implement the research design, rather than relying on their description |
| Raw `set_victor` was incorrectly expected to contain a constant winner label throughout each set | Review of the draft against the supplied dataset's terminal-indicator structure | The draft assumed a dense winner column, although ordinary rows contain 0 | Validate one terminal nonzero winner indicator per set, then assign the derived winner to all rows of that set | Understand raw outcome coding before constructing or validating a target |
| Tie-break features used a seven-point target for every set | Review of the feature rules against the competition rules and the fifth-set tie-break present in the dataset | The proposed thresholds did not distinguish ordinary tie-breaks from fifth-set tie-breaks | Use T=7 in sets 1–4 and T=10 in set 5, with a two-point margin; add explicit rule checks | Validate sport-specific rules and boundary cases before implementation |
| Cumulative-count audit confused pre-point features with post-point stored totals | Review of the audit specification against the dataset's timing convention | The draft proposed comparing strictly prior reconstructed counts with stored counts that include the current point | Compare post-point reconstructed totals with stored totals during the audit; use strictly prior counts for prediction features | Define the timing of each variable explicitly |
| An interval spanning zero was described as a stronger contradiction of the hypothesis | Review of the interpretation section from a statistical point of view | The draft confused an inconclusive uncertainty interval with evidence of worse predictive performance | Describe zero-spanning intervals as inconclusive and interpret the estimated difference separately | Distinguish lack of clear evidence from evidence supporting the opposite conclusion |
| An agent-generated verification script was insufficient to satisfy the planned human recomputation | Comparison of the draft with the assignment's requirement to recompute the headline number without the agent | The draft specified another script but did not include a human recomputation of the primary metric | Added a planned Excel recomputation of both Brier scores and their difference; completion will be documented later | Distinguish additional automated checks from human independent verification |
| Run-output isolation was incompletely specified | Observation that shared output paths coexisted with separate execution directories | Different stages were not consistently routed through run-specific paths | Use `results/execution/<run_id>/` and `data/derived/<run_id>/` consistently | Prevent possible output collisions through explicit paths; no actual overwrite is claimed here |

## 2. Guided execution: data audit

| Error | How it was detected | Why it happened | Correction | Lesson learned |
| --- | --- | --- | --- | --- |
| The audit initially assumed that `point_no` resets within each game | OpenCode reported 1,157 ordering failures, then inspected consecutive games and identified a match-level sequence | The ordering check used an incorrect interpretation of the index | Changed validation to contiguous ordering within each match and reran the audit; reported failures became 0 | Inspect index semantics before defining validation rules |

Evidence:
- Script: `src/01_audit_data.py`
- Corrected outputs: `results/execution/guided/audit/summary.json` and `point_order_failures.csv`
- The initial 1,157-failure count is documented in the audit execution report; the corrected output records the final check.

## 3. Methodological decisions and preventive clarifications

These are not counted as observed agent errors:

- The project selected deterministic `GroupKFold` instead of the proposed `StratifiedGroupKFold`. This is a methodological choice, not a claim that stratified grouped validation is inherently invalid.
- Bootstrap multiplicity was made explicit before implementation. No executed bootstrap that discarded repeated matches has been observed.
- The plan explicitly prohibits identifying the deciding set from the last observed set. No such implemented error has been observed.

## 4. Source-data issues: references only

The following are properties of the input data, not agent errors. Their detailed documentation belongs in the audit outputs and `data/README.md`.

- Stored cumulative totals are inconsistent on 21 rows of `match_18`, points 21–41. See `results/execution/guided/audit/cumulative_count_rows.csv`.
- Missing technical-field values: `speed_mph` 752, `serve_width` 54, `serve_depth` 54 and `return_depth` 1,309. See `results/execution/guided/audit/missing_values.csv`.

The causes of these source-data issues remain unverified. Raw data were not repaired.

## 5. Later execution stages

Append actual feature-construction, model-fitting, autonomous-execution and fresh-session errors here when observed.

For every entry, record the phase, evidence, detection method and correction. Do not invent errors or present preventive checks as failures that occurred.

## 6. Guided execution: feature construction

| Error | How it was detected | Why it happened | Correction | Lesson learned |
| --- | --- | --- | --- | --- |
| Agent error: declared `p1_sets_won` and `p2_sets_won` predictors without creating them from raw `p1_sets` and `p2_sets` | First run of `src/02_build_model_table.py` raised `KeyError` before writing `model_table.csv` | The predictor list used renamed columns, but the mapping step was omitted | Added numeric copies of the raw set-score columns, added a uniqueness check on predictor names, and reran the stage | Reconcile declared predictor names with created columns before writing outputs |
| Agent error: three feature checks required exactly one dummy per row although the approved design uses all-zero reference categories | Second run reported failures for `one_point_state_indicator_on_regular_rows`, `one_reg_group_on_regular_rows` and `one_tb_group_on_tiebreak_rows`; inspection of 7,129 model rows showed zero rows with multiple dummies and all-zero rows exactly matching `0-0`, `early` and `tb_early` | The checks were written against a full one-hot encoding instead of the approved reference-category encoding | Replaced them with at-most-one checks plus reference-alignment checks, and allowed a failed-stage rerun while preserving a successful stage | Encode the reference-category convention explicitly in both features and validation logic |
| Agent error: `set_no` was written twice in the model table (identifier and predictor), producing a duplicate header and `set_no.1` on readback | Column-name inspection of the saved table found two `set_no` headers; pandas renamed the second to `set_no.1` on readback | `MODEL_COLUMNS` concatenated identifier and predictor lists without deduplication | Deduplicated predictor columns against identifier columns, added a `model_columns_unique` check, and rebuilt with an explicit `--force` flag | Check the final table schema after concatenation, not only the predictor list |

## 7. Guided execution: model fitting and cross-validation

| Error | How it was detected | Why it happened | Correction | Lesson learned |
| --- | --- | --- | --- | --- |
| Agent error: the `identical_observations_both_models` check looked for predictor columns in `oof_predictions.csv` | First run of `src/03_fit_models.py` raised `KeyError` after saving fold and prediction outputs because the OOF table intentionally contains only identifiers, folds and predictions | The validation check confused the verified model table with the reduced predictions table | Pointed the predictor completeness check back to the model-table dataframe and reran the stage | Check which saved table actually holds the columns before writing validation logic |
| Agent error: explicitly passed the deprecated `penalty='l2'` argument to scikit-learn 1.9.1 `LogisticRegression` | Second run produced 130 `FutureWarning` rows in `cv/convergence_warnings.csv`; no convergence warnings occurred | scikit-learn 1.8+ deprecates explicit `penalty` in favour of the default with `l1_ratio=0.0` | Verified default and explicit L2 give identical coefficients, removed the argument, and rebuilt with `--force` | Check installed library deprecations before logging model configuration |

## 8. Guided execution: inner-CV correction after independent review

| Error | How it was detected | Why it happened | Correction | Lesson learned |
| --- | --- | --- | --- | --- |
| Agent implementation error: the saved inner validation-fold labels were used to select training rows, so each inner validation point received two predictions and one was overwritten; C was tuned with this incorrect inner procedure | Manual inspection of the saved fitting script (later confirmed by structural traces), outside the automated check suite. The original 46 checks did not detect the error because they checked fold labels and missing predictions, not actual prediction multiplicity | The inner mask was inverted: `train_inner_labels == inner_fold` was used as the training set and its complement as validation | The old script was replaced with the corrected `03_fit_models.py` (revised by ChatGPT from a manually prepared draft) after verifying identical SHA-256 hashes; the mask now uses the validation fold as validation, and `cv/inner_prediction_coverage.csv` plus 80 new multiplicity/finite checks were added. Archival and the guided rerun were completed | Validate the rows passed into actual model calls and count OOF assignments, rather than checking only fold labels and absence of missing predictions |

The archived pre-correction script and `cv/`, `predictions/` and `metrics/` folders are at
`results/execution/guided/archive/20261124T223843743600Z/` and are marked superseded.
This is an agent implementation error detected through manual review. It is not a source-data issue.

Note on the role of ChatGPT. The inverted inner-CV mask was identified by manual inspection of the saved fitting script, and a first draft of the fix was prepared manually; that draft was not retained. The draft was given to ChatGPT Edu (Bocconi institutional account, with "Improve the model for everyone" disabled, on pseudonymised data) for review. ChatGPT revised it into the final corrected `03_fit_models.py`, added the prediction-multiplicity checks, wrote the structural-trace and recalculation scripts in `results/execution/verification/tennis_cv_correction/review_evidence/`, and produced `APPLY_IN_OPENCODE.txt`. The extent of these additions was not clear at the time of the review and was established afterwards from the files themselves. Its review README (`tennis_cv_correction/README.md`) describes the detection as its own; that description is inaccurate, but the file is kept unmodified as original evidence. The script now in `src/03_fit_models.py` is ChatGPT's revised version (identical SHA-256).

## 9. Guided execution: paired match bootstrap

| Error | How it was detected | Why it happened | Correction | Lesson learned |
| --- | --- | --- | --- | --- |
| Agent error in an ad-hoc post-run verification snippet: referenced `d` instead of the `draws` list while checking the saved draw fingerprint | The verification command raised `NameError: name 'd' is not defined` before completing; the bootstrap script and its saved outputs were not affected | Typo in a one-off read-only check, not in `src/04_bootstrap_uncertainty.py` | Corrected the variable name and reran the verification; all saved-file checks then completed successfully | Use the saved-script checks as authoritative and proofread ad-hoc verification commands before relying on their output |

## 10. Guided execution: sensitivity stage

| Error | How it was detected | Why it happened | Correction | Lesson learned |
| --- | --- | --- | --- | --- |
| Agent error in `src/05_sensitivity.py`: parsed only the last line of the pretty-printed JSON emitted by `recalculate_brier.py` | First sensitivity run reached the independent recomputation step and raised `json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)`; the independently written `independent_brier.csv` and `independent_brier_summary.json` were valid | The helper's multi-line JSON print was assumed to be readable by taking `splitlines()[-1]`, but that returns only the closing brace | Changed the parsing to `json.loads(recalc.stdout.strip())`; removed the partial outputs produced by the failed run and reran the stage | Parse the complete stdout when a helper prints indented JSON, and do not treat a failed stage's partial files as successful outputs |

## 11. Tool configuration and provenance issues

Classification: tool-selection/provenance issue. This is not a source-data issue.

Observed facts:

- OpenCode Desktop version: 2.2.5.
- An initial screenshot shows `GLM-5.3-Flash Free` selected.
- The model selector was later observed reverting to `Big Pickle` after a response.
- Historical per-message model attribution could not be verified from the metadata that was accessible.
- `DeepSeek V4.1 Flash Free` was selected in both Plan and Build in a separate test session, where the selector remained stable.
- Existing analysis outputs and provenance records were preserved.

The cause of the selector behaviour remains unverified. This entry does not claim that all earlier messages used `Big Pickle`, and does not claim that the statistical results were affected.

Lesson: check the selected model after mode changes and before sending messages; use actual metadata for historical attribution.

