# Analysis and interpretation

This document states what was estimated, how, what the saved results show, and
what can and cannot be concluded. Every number below is copied from a saved file
and is attributed to the script that produced it.

---

## 1. Question

Does the proportion of the previous five points won improve prediction of the
current set winner beyond pre-point score state, server and prior within-match
performance?

Two nested models are compared:

- **M0** (57 predictors): pre-point score state (point score with all-zero
  reference categories, game and set score, tie-break state and target),
  server identity, set-point ownership, the share of prior points won in the
  match (`prior_share`), and selected interactions between those.
- **M1** (58 predictors): M0 plus `roll5_share`, the proportion of the previous
  five points won by the same player.

M1 differs from M0 by exactly one column. It is a recent-form extension of M0,
not a "score-state model": score state, server and prior match performance are
already in the baseline.

The unit of prediction is a single point. The outcome is the winner of the set
that contains the point, which is known only after the set ends. All predictors
are measured strictly before the point is played.

Direction of the metric: the primary metric is the Brier score, where lower is
better. `Delta = B_M1 - B_M0`, so a **negative** `Delta` favours the recent-form
extension.

---

## 2. Data and eligibility

Source: `executions/*/data/raw/tennis_points_pseudonymized.csv`, SHA-256
`534318d27751adc1579d420c7fe30dbce878151fa9d53620872a56ee870379b0`.

| Step | Rows | Reason |
|---|---|---|
| Raw | 7,284 | 31 matches, 117 sets, 46 columns |
| Eligible | 7,129 | 155 removed: the first five points of each match (31 × 5), because `roll5_share` requires five prior point outcomes |
| Sensitivity | 6,860 | 269 further removed: all of `match_18`, whose stored cumulative counts are inconsistent on 21 rows |

The exclusion is applied identically to M0 and M1. M0 does not need a five-point
history, but both models are estimated on the same 7,129 rows so that `Delta`
compares the same points. This is an eligibility choice for a paired comparison,
not a requirement of M0.

Eligibility is identical in all three executions
(`comparison/results/comparison/eligibility.csv`, produced by
`comparison/src/01_inputs_eligibility.py`). No row was dropped for missing
predictors; the technical fields with missing values (`speed_mph`,
`serve_width`, `serve_depth`, `return_depth`) are not used.

Two properties of the data are recorded as limitations rather than corrected:

- `match_19` is a two-set result in an otherwise best-of-five dataset. It is
  retained because the target is the set winner, not the match winner.
- The CSV has no tournament identifier, so the expectation of a single
  tournament cannot be verified from the file.

Neither the raw file nor any derived file was modified during this submission's
assembly.

---

## 3. Design

| Element | Choice | Recorded in |
|---|---|---|
| Estimator | L2 logistic regression (`lbfgs`) | `comparison/results/comparison/settings.csv` |
| Outer validation | `GroupKFold(5)`, grouped by `match_id`, no shuffle | same |
| Inner validation | `GroupKFold(3)` inside each outer training fold | same |
| Tuning | pooled inner-validation Brier over C ∈ {0.01, 0.1, 1.0, 10.0}; smaller C wins ties | same |
| Scalers | fitted inside each training fold only | same |
| Predictors | 57 (M0), 58 (M1); M1 adds `roll5_share` only | `predictor_lists.csv` |
| Primary metric | pooled point-level Brier over out-of-fold points | `metrics_summary.csv` |
| Uncertainty | paired match bootstrap, 5,000 replicates, seed 20261206, percentile interval | `bootstrap_intervals.csv` |
| Sensitivity | refit with `match_18` excluded, folds preserved | `metrics_summary.csv` |

Grouping by `match_id` is what prevents a point from the same match appearing in
both training and validation data. The fold assignment is verified in
`fold_checks.csv` and the tuning in `tuning_checks.csv`, both produced by
`comparison/src/03_cv_settings.py`.

The three executions implemented the same plan but not the same code. Their
recorded differences are listed in `settings.csv` and summarised in
`docs/error_analysis.md` §5. They are treated as implementation variation, not
as a treatment.

---

## 4. Results

### 4.1 Primary

Source: `comparison/results/comparison/metrics_summary.csv`, computed by
`comparison/src/05_metrics_recompute.py` from each run's saved out-of-fold
predictions.

| Run | Points | `B_M0` | `B_M1` | `Delta` |
|---|---|---|---|---|
| guided | 7,129 | 0.2143599471364103 | 0.21438970588173684 | +2.9758745326541325e-05 |
| autonomous | 7,129 | 0.2167928873034265 | 0.21668626220712986 | -1.0662509629663641e-04 |
| fresh | 7,129 | 0.21435994713641032 | 0.21438970588173575 | +2.9758745325431102e-05 |

Two of the three executions put M1 very slightly *behind* M0 on this metric; one
puts M1 slightly ahead. In all three the difference is on the order of 1e-4 or
smaller, against Brier scores of about 0.215.

### 4.2 Uncertainty

Source: `comparison/results/comparison/bootstrap_intervals.csv`, produced by
`comparison/src/06_bootstrap_recompute.py`. Intervals are percentiles of `Delta`
across 5,000 paired match replicates; matches are drawn with replacement and a
match drawn *k* times enters *k* times.

| Run | 2.5% | 97.5% | Spans zero |
|---|---|---|---|
| guided | -2.4583984314474616e-04 | +3.091390301432473e-04 | yes |
| autonomous | -7.201348887138831e-04 | +5.160947650078898e-04 | yes |
| fresh | -2.458398431449918e-04 | +3.091390301426797e-04 | yes |

All three intervals include zero.

Scope of this interval, stated explicitly: it describes variation in the **saved
out-of-fold losses** under resampling of matches. It does not include refitting,
retuning, or fold generation, so it is narrower than an interval for the full
modelling pipeline would be. It is not a full-pipeline uncertainty statement.

### 4.3 Sensitivity

Source: `metrics_summary.csv`, stage `sensitivity`. The folds are preserved from
the primary run, so this is a documented comparison of the primary analysis with
the analysis that excludes one match. It isolates the effect of that exclusion
within the saved design; it is not a general robustness test.

| Run | Points | `B_M0` | `B_M1` | `Delta` |
|---|---|---|---|---|
| guided | 6,860 | 0.2122423401999971 | 0.21225784372588336 | +1.5503525886251257e-05 |
| autonomous | 6,860 | 0.21483680548307368 | 0.21470272110221644 | -1.3408438085724117e-04 |
| fresh | 6,860 | 0.21224234019999716 | 0.21225784372588336 | +1.5503525886195746e-05 |

Every Brier score falls slightly when `match_18` is removed, and the sign of
`Delta` is unchanged in every run. The observed comparison is therefore not
driven by that match.

### 4.4 Agreement between executions

Source: `comparison/results/comparison/prediction_agreement.csv`, produced by
`comparison/src/03_cv_settings.py`.

- Guided and fresh agree to a mean absolute probability difference of
  `5.376e-16` (M0) and `1.914e-14` (M1), with maxima of `1.044e-14` and
  `6.045e-13`. Both maxima are below the `1e-12` tolerance used for the saved
  metrics.
- Guided and autonomous differ by about `0.026` on average (M0 `2.646e-02`,
  M1 `2.512e-02`), with per-fold maxima up to `0.635`.

Numerical agreement between guided and fresh shows that the result does not
depend on the recorded patch-level differences (pandas 3.1.1 versus 3.1.2,
`max_iter` 1000 versus 5000, column order). It is **not** proof against a shared
error: the two runs were produced from the same plan and the same feature
definitions, so a mistake in a definition or in the eligibility rule would
appear in both and would not be detected by comparing them.

---

## 5. Interpretation

1. **The data do not show a reliable improvement from recent form.** Adding
   `roll5_share` to a model that already contains score state, server and prior
   match performance changes the Brier score by about 1e-4 or less, the sign of
   the change is not stable across executions, and every 95% interval includes
   zero. The honest statement is that the added predictor neither clearly helps
   nor clearly harms set-winner prediction at the point level on this dataset.

2. **The observed exclusion comparison is stable.** Removing `match_18` lowers
   the Brier scores by about 2e-3 and leaves the sign of `Delta` unchanged in
   each run. That is what the saved sensitivity analysis shows; it is not a
   claim that the result is robust to arbitrary changes in the data.

3. **Guided and fresh produce the same numbers.** Their agreement to better than
   `1e-12` means the estimated `Delta` is not an artefact of the recorded library
   patch versions or iteration caps. It does not establish that the shared
   specification is correct.

4. **The autonomous execution is a different numerical result, not a different
   conclusion.** Its `Delta` has the opposite sign and is about three times
   larger in magnitude, but it is still small relative to the Brier level, and
   its interval is wider and still spans zero.

5. **No ranking and no general claim about agent modes.** The comparison
   describes three implementations of one plan. Brier score is the performance
   criterion defined for this analysis; it is one criterion on one dataset. The
   differences between executions are not attributed to any single cause, and
   nothing here establishes that one execution mode is generally better at this
   task or at others.

6. **No main cause is isolated.**

   - The selected C differs only in outer fold 1, and fold 1 has the *smallest*
     guided-versus-autonomous prediction difference. The selected-C difference
     alone therefore cannot explain the differences in folds 2–5, where C is
     identical.
   - The autonomous interval is wider, but its out-of-fold predictions and its
     draw sequence both differ. No decomposition was performed, so the extra
     width is not attributed to a particular implementation difference.

7. **Nothing here is causal.** The analysis is predictive. It does not estimate
   the effect of any feature, player ability, or strategy, and the three
   executions are not a controlled experiment.

8. **Applicability to other matches and tournaments.** Every prediction behind
   the headline Brier scores comes from a model that never saw the match it
   predicts: the outer cross-validation is grouped by `match_id`, and the
   regularisation strength is tuned only on inner folds of the training
   matches. The reported scores therefore estimate performance on new matches.
   The predictors are built only from the score state, server, set and
   tie-break structure and within-match performance; no predictor encodes
   player identity, tournament, surface or time. The models can therefore be
   applied to point-by-point data from any tournament played under standard
   scoring rules; their performance on other tournaments (external validation) has not been tested.

---

## 6. Limitations

- The interval covers saved out-of-fold losses only, not the full modelling
  pipeline.
- 31 matches is a small number of independent groups; the bootstrap resamples
  matches, so its effective sample size is 31.
- No paired inferential test between runs was performed. The per-match table
  (`appendix_per_match_brier.csv`) is aligned by `match_id` but is descriptive
  only.
- Agreement between two executions does not exclude a shared specification or
  data-handling error.
- `match_19` (two sets) and the absent tournament column limit how far the
  results generalise.
- The guided run's model selector showed unstable behaviour, and per-message
  model attribution could not be verified from the metadata available at the
  time. The recorded limitation is retained; the statistical results are not
  claimed to be affected either way.
- The comparison workspace saved no environment record of its own; the versions
  in `environments/comparison.md` were read at assembly time.

---

## 7. Traceability

Values in §4 are quoted to the full precision stored in the source files. The
CSVs write negative numbers as fixed decimals (`-0.00024583984314474616`); the
tables use scientific notation for the same digits. Nothing is rounded beyond
the stored representation.

| Claim | File | Script |
|---|---|---|
| 7,284 → 7,129 rows, 155 removed | `comparison/results/comparison/eligibility.csv` | `comparison/src/01_inputs_eligibility.py` |
| M1 = M0 + `roll5_share`; 57 / 58 predictors | `predictor_lists.csv`, `feature_mapping.csv` | `comparison/src/02_definitions.py` |
| Fold, tuning and C settings | `settings.csv`, `fold_checks.csv`, `tuning_checks.csv`, `selected_c.csv` | `comparison/src/03_cv_settings.py` |
| Guided/fresh and guided/autonomous agreement | `prediction_agreement.csv` | `comparison/src/03_cv_settings.py` |
| Package and model provenance | `provenance.csv` | `comparison/src/04_provenance.py` |
| Headline and sensitivity Brier scores | `metrics_summary.csv`, `metrics_recomputed.csv` | `comparison/src/05_metrics_recompute.py` |
| Bootstrap intervals | `bootstrap_intervals.csv`, `bootstrap_recomputed.csv` | `comparison/src/06_bootstrap_recompute.py` |
| Choices and errors | `choices.csv`, `errors.csv` | `comparison/src/07_choices_errors.py` |
| Excel evidence | `excel_brier_evidence.csv`, `excel_brier_row_check.csv` | `comparison/src/08_excel_evidence.py` |
| Run-level narratives | `comparison/results/comparison/report.md` | `comparison/src/09_report.py` |
| Superseded guided results, excluded | `guided_archive_exclusion.csv` | `comparison/src/01_inputs_eligibility.py` |

The guided run's own saved outputs are under
`executions/guided/results/execution/guided/`. Its manual and Excel evidence is
not inside that directory: it is at
`executions/guided/results/execution/verification/`, one level above the
run-specific results folder, because it is shared across guided stages rather
than produced by one of them. The autonomous and fresh bundles use the same
layout.
