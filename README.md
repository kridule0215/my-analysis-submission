# Business Analytics — tennis set-winner prediction

**Kristal Dule** · Individual AI Project

> **Question:** does the share of the previous five points won (`roll5_share`)
> improve prediction of the current set winner beyond score state, server and
> prior match performance?
> **Headline result (guided run):** Brier M0 = 0.214360, M1 = 0.214390,
> Delta = +0.0000298; the 95% bootstrap interval spans zero. No reliable
> improvement. Details in §3.

## Guide to this submission

| Graded axis | Where to look | What it contains |
|---|---|---|
| **Analysis** (50%) | [`docs/analysis_and_interpretation.md`](docs/analysis_and_interpretation.md) | Question, design, results, interpretation and limitations |
| | [`comparison/results/comparison/report.md`](comparison/results/comparison/report.md) | Comparison of the guided, autonomous and fresh-session runs |
| **Reflection** (30%) | [`docs/reflection.md`](docs/reflection.md) | What was done, what went wrong and why, lessons for relying on the agent |
| | [`docs/error_analysis.md`](docs/error_analysis.md) | All recorded errors across the three runs, how they were found and corrected |
| | [`executions/guided/mistakes.md`](executions/guided/mistakes.md) | Error log of the guided run, including the inner-CV correction (§8) |
| **Verification** (20%) | [`Brier_Excel.xlsx`](executions/guided/results/execution/verification/Brier_Excel.xlsx) | Headline Brier scores recomputed by hand in Excel and compared with Python |
| | [`raw_manual_checks.xlsx`](executions/guided/results/execution/verification/raw_manual_checks.xlsx) | Manual checks: game scoring, set target, tie-break set, set boundary, random point |
| | [`manual_checks.md`](executions/guided/results/execution/verification/manual_checks.md) | Written summary of every manual check |
| | [`docs/manual_checks_inventory.md`](docs/manual_checks_inventory.md) | Every human check across the three runs: status and performer |

## Disclosures

- **AI assistance outside OpenCode.** The guided inner-CV error was found by
  manual inspection. ChatGPT Edu (Bocconi institutional account, one of the
  course's AI tools; model training disabled; pseudonymised data) 
  revised a manual draft into the final corrected script and wrote the
  structural-trace and recalculation scripts. Its review README attributes the
  detection to itself; that is inaccurate, and the file is kept unmodified as
  evidence. See [`executions/guided/mistakes.md`](executions/guided/mistakes.md), §8.
- **Model selector.** During the guided run the OpenCode model selector reverted
  from GLM-5.3-Flash to Big Pickle without being chosen; per-message attribution
  could not be verified. See `executions/guided/mistakes.md`.
- **Post-assembly corrections** are listed in
  [`docs/path_adaptations.md`](docs/path_adaptations.md), §4.3.

---

Course submission. The project asks whether the proportion of the previous five
points won improves prediction of the current set winner beyond pre-point score
state, server and prior within-match performance.

The baseline M0 already contains pre-point score state (point, game and set
score, tie-break state), server identity, set-point ownership, the share of prior
points won in the match (`prior_share`), and their interactions. The extended
model M1 adds exactly one predictor, `roll5_share`: the proportion of the
previous five points won by the same player. M1 is therefore a recent-form
extension of M0, not a separate "score-state" model.

The submission contains three independent executions of the same approved
analysis plan and one comparison workspace that checks them against each other.

No result in this submission was regenerated for the submission. Every number is
the number saved by the execution that produced it. Documentation corrections
made after assembly are listed in `docs/path_adaptations.md` §4.3; none of them
changes a number.

---

## 1. Layout

```
my-analysis-submission/
├── README.md                  this file
├── requirements.txt           dependency ranges
├── pyproject.toml             project metadata (copied from the guided project)
├── config/paths.json          portable root for the comparison code
├── environments/              one recorded environment per execution
├── manifests/                 assembly manifest + source snapshot (new)
├── docs/                      analysis, error analysis, reflection outline
├── executions/
│   ├── guided/                full pipeline, corrected results, verification
│   ├── autonomous/            independent execution, results, pending checks
│   └── fresh_session/         independent execution, results, pending checks
└── comparison/                cross-run comparison code, results and archive
```

Each `executions/<name>/` directory is a complete, self-contained project with
the same internal shape:

```
AGENTS.md  plan.md  mistakes.md
src/                       numbered analysis scripts
data/raw/                  pseudonymised input (identical in all three)
data/derived/<run>/        model table
results/execution/<run>/   audit, features, cv, metrics, predictions,
                           sensitivity, uncertainty
results/execution/verification/   manual and Excel check evidence
```

Because each script resolves its paths relative to its own project root, every
bundle can be run from inside its own directory without editing any code.

---

## 2. What each part is

| Part | Role |
|---|---|
| `executions/guided` | Primary analysis. The only run with corrected inner-CV results, the archive of the superseded run, and completed Excel evidence. |
| `executions/autonomous` | Same plan, executed independently without step-by-step review. |
| `executions/fresh_session` | Same plan, executed from a clean workspace. |
| `comparison` | Recomputes the headline metrics from each run's saved out-of-fold predictions, reconstructs the bootstrap draws, and compares choices, errors and provenance. |

The comparison is **descriptive**. The three runs are not ranked, no causal
claim is made about why they differ, and no difference is attributed to agent
autonomy as such.

The three `plan.md` files foresee a per-run script `src/06_compare_executions.py`.
That step was replaced by the separate `comparison/` workspace, which compares all
three runs from their saved outputs in one place; no run contains the per-run
script.

---

## 3. Headline results

Primary metric: pooled point-level Brier score over the 7,129 eligible
out-of-fold points. `Delta = B_M1 - B_M0`, where M1 differs from M0 only by
`roll5_share`, so a negative `Delta` favours the recent-form extension.

| Run | `B_M0` | `B_M1` | `Delta` |
|---|---|---|---|
| guided | 0.2143599471364103 | 0.21438970588173684 | +2.9758745326541325e-05 |
| autonomous | 0.2167928873034265 | 0.21668626220712986 | -1.0662509629663641e-04 |
| fresh | 0.21435994713641032 | 0.21438970588173575 | +2.9758745325431102e-05 |

Paired match bootstrap (5,000 replicates, seed 20261206), 95% percentile
intervals for `Delta`:

| Run | 2.5% | 97.5% |
|---|---|---|
| guided | -2.4583984314474616e-04 | +3.091390301432473e-04 |
| autonomous | -7.201348887138831e-04 | +5.160947650078898e-04 |
| fresh | -2.458398431449918e-04 | +3.091390301426797e-04 |

All three intervals span zero. Each interval describes variation in the saved
out-of-fold losses under resampling of matches; it does not include refitting,
retuning or fold generation. Sensitivity analysis excluding `match_18`:

| Run | `B_M0` | `B_M1` | `Delta` |
|---|---|---|---|
| guided | 0.2122423401999971 | 0.21225784372588336 | +1.5503525886251257e-05 |
| autonomous | 0.21483680548307368 | 0.21470272110221644 | -1.3408438085724117e-04 |
| fresh | 0.21224234019999716 | 0.21225784372588336 | +1.5503525886195746e-05 |

Sources: `comparison/results/comparison/metrics_summary.csv` and
`bootstrap_intervals.csv`. The saved files store negative values as fixed
decimals (for example `-0.00024583984314474616`); the tables above show the same
digits in scientific notation. Full discussion, including the interpretation
limits, is in `docs/analysis_and_interpretation.md`.

---

## 4. Data

`executions/*/data/raw/tennis_points_pseudonymized.csv`

- 7,284 rows × 46 columns, 31 matches, 117 sets.
- SHA-256 `534318d27751adc1579d420c7fe30dbce878151fa9d53620872a56ee870379b0`.
- The file is byte-identical in all three bundles and was never modified.
- The first five points of each match are excluded from both models
  (155 rows, leaving 7,129), because `roll5_share` requires five prior point
  outcomes. Eligibility is identical for M0 and M1, so both models are
  estimated on the same 7,129 rows.
- The sensitivity analysis additionally excludes the whole of `match_18`
  (269 more rows, leaving 6,860), because 21 of its stored cumulative counts are
  inconsistent with a reconstruction from `point_victor`.

The file is duplicated once per bundle rather than shared, so that each bundle
stays runnable on its own. `manifests/assembly_manifest.csv` records that all
three copies share the same hash.

No original, non-pseudonymised dataset is included.

---

## 5. Agent instructions and provenance

- `executions/*/AGENTS.md` — the standing instructions each execution worked
  under.
- `executions/*/plan.md` — the approved analysis plan. The plans are preserved
  as approved; later corrections are recorded separately rather than by
  rewriting the plan.
- `executions/*/mistakes.md` — the error log for that execution.
- Model and tool call records:
  - guided: `results/execution/guided/*/model_call_log.md` and `model_calls.csv`
  - autonomous: `results/execution/autonomous/agent_log/model_calls.md` and
    `tool_calls.md`
  - fresh: `results/execution/fresh_session/model_log/agent_calls.jsonl`
- Recorded environments: `environments/*.md`.

No OpenCode configuration file was version-controlled in any of the four
source projects. None is reconstructed here. The `AGENTS.md` files are the
agent instructions that were actually in force, and they are included verbatim.

Historical model attribution is limited to what the saved logs record. In
particular, the guided run records an observed instability of the model
selector and states that per-message attribution could not be verified from
available metadata. That limitation is retained rather than resolved by
guesswork.

---

## 6. Documents

| Document | Contents |
|---|---|
| `docs/analysis_and_interpretation.md` | Question, design, results, interpretation, limitations, traceability table. |
| `docs/error_analysis.md` | Automated and manual checks, source-data issues versus agent errors, corrections, post-run verification improvements. |
| `docs/reflection.md` | Personal reflection: what was done, what went wrong and why, lessons. |
| `docs/reflection_outline.md` | The outline used to prepare the reflection. |
| `docs/manual_checks_inventory.md` | Every human check, its status, and which items are required or optional. |
| `docs/path_adaptations.md` | Every code or path change made during assembly. |
| `docs/exclusions.md` | What was excluded from the source trees and why. |
| `docs/reproduction.md` | How to re-run, and how to do so without touching this directory. |

---

## 7. Verification status

Automated, performed during the original work and saved under
`comparison/results/comparison/` (most of it in the `verification/`
subdirectory):

- 10 comparison verification checks, 0 failures
  (`verification/comparison_recheck.csv`).
- 25 bootstrap reconstruction checks, 0 failures, from
  `bootstrap_checks.csv`, which sits directly in
  `comparison/results/comparison/` rather than in `verification/`.
- 127 `pass` values checked for explicit boolean form, 0 missing or
  unrecognised.
- 33 analysis outputs re-run and compared, 0 changed.
- 35 of 35 expected comparison outputs present.

Assembly-time, performed when this submission was built and saved under
`comparison/results/comparison/verification/assembly/`:

- 334 copied files byte-identical to their origin; 6 adapted files (4 comparison
  source files for portable paths, 2 `mistakes.md` copies for impersonal
  wording), all recorded in `docs/path_adaptations.md` with their origin hashes;
- the four source projects unchanged after assembly (342 files, 0 added,
  0 removed, 0 changed);
- portable path resolution verified by running the adapted comparison scripts
  in a disposable copy: 30 CSV outputs, 0 numeric differences;
- all 295 documentary path references resolve to an existing file.

After assembly, 11 further copied files were updated: attribution wording was
corrected, the performer of the manual checks was recorded, and three
additional manual checks were added to the workbook. No data, original formula
or numeric result was changed. The files are listed in
`docs/path_adaptations.md` §4.3, and `manifests/assembly_manifest.csv` records
them as adapted.

Human verification is separate from the agent-run checks above. All guided
manual checks were performed by Kristal Dule: the Excel Brier recomputation,
game scoring, set reconstruction, tie-break set, point after a set boundary,
random eligible point and the `prior_share` / `roll5_share` check. Four further
checks (the autonomous and fresh workbook and point-set checks) are optional
and are not required for this submission. See
`docs/manual_checks_inventory.md`.

---

## 8. Reproduction

Short version: each execution bundle runs from its own directory, in order.
The guided scripts require `--run-id guided`; the autonomous and fresh scripts
default to their own run id. Full commands, supported flags and the
disposable-copy procedure are in `docs/reproduction.md`.

Re-running is optional and is not required to read the results. If you do
re-run, do it in a **copy** of the directory: the saved outputs are evidence and
several scripts overwrite them in place.

During assembly, only the comparison scripts were re-run, in a disposable copy.
Full model reproduction from the raw file was **not** tested during assembly.
