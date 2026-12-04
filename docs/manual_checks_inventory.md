# Human verification inventory

Human verification is the part of the evidence that the agent-run scripts cannot
supply. This document lists every human check present in the three executions,
what evidence exists, and what is genuinely still needed.

Two clarifications used throughout:

- A **human check** is a recomputation or inspection performed by a person,
  independently of the analysis scripts. The calculation may be done in a
  spreadsheet or in Python; the method is not part of the requirement.
- An **agent-run check** is a script that writes a saved table. Those are
  counted in `docs/error_analysis.md` §2 and are not listed here.

A template marked "pending" records that a check was offered, not that the
assignment requires it for that run.

---

## 1. What exists

### Guided execution

| Check | Evidence | State |
|---|---|---|
| Brier recomputation (Excel workbook) | `executions/guided/results/execution/verification/Brier_Excel.xlsx` | Completed. Formulas and cached values present; cached values reproduce the Python Brier scores to about `3.05e-16`; the workbook includes an explicit comparison block against `main_brier.csv` (differences zero or of order 1e-16). Performed by Kristal. |
| Game scoring (`Check1_Game`) | `executions/guided/results/execution/verification/raw_manual_checks.xlsx` | Completed. Conclusion text: first-game scores consistent before each point, including deuce/advantage and the game transition. Performed by Kristal. |
| Set reconstruction (`Check2_Set`) | same workbook | Completed. Conclusion text: reconstructed 6-3 winner matches recorded `set_victor` for `match_01` set 1. Performed by Kristal. |
| Tie-break set reconstruction (`Check3_Tiebreak`) | same workbook | Completed. Tie-break of `match_01` set 2 (game 13, points 142–155) reconstructed point by point: 6-8 tie-break, 6-7 set, won by Player 2; matches the single nonzero `set_victor` (= 2) at point 155. Performed by Kristal. |
| Point after a set boundary | same workbook, `Check3_Tiebreak` | Completed. Point 156 opens set 3 with sets 1-1, games 0-0 and point score 0-0, after `game_victor` and `set_victor` = 2 at point 155. Performed by Kristal. |
| Random eligible point (`Check4_Random`) | same workbook | Completed. `match_25`, set 1, `point_no = 12` (seed 20261206): manual `prior_share` 6/11 and `roll5_share` 3/5 match the model table (0.5454545454545454 and 0.6); `y_set_p1 = 1` matches the reconstructed set winner (7-6, tie-break 7-3, Player 1). Performed by Kristal. |
| `prior_share` / `roll5_share` spot check | `executions/guided/results/execution/verification/manual_checks.md` | Completed and recorded as human-performed: first five points of `match_01`, 3/5 = 0.6, matched at `point_no = 6`. |
| Inner-CV correction review | `executions/guided/results/execution/verification/tennis_cv_correction/` | AI-assisted review, not counted as a human check. Detection was manual; see `executions/guided/mistakes.md`, section 8. |

The verification folder sits at `results/execution/verification/`, one level
above the run-specific `results/execution/guided/` folder, because it holds
evidence for the guided run as a whole rather than output of a single stage.

### Autonomous execution

| Check | Evidence | State |
|---|---|---|
| Brier recomputation | `executions/autonomous/results/execution/verification/brier_excel_instructions.md`, `brier_excel_input.csv` | Not performed. Input and instructions prepared; no workbook. |
| Point/set checks | `executions/autonomous/results/execution/verification/manual_checks.md`, `manual_check_candidates.csv`, `manual_check_evidence.csv` | Not performed. Five candidates prepared with evidence rows; conclusion column is `PENDING`. |

### Fresh session execution

| Check | Evidence | State |
|---|---|---|
| Brier recomputation | `executions/fresh_session/results/execution/verification/pending_student_checks.md`, `brier_recheck.csv` | Not performed. |
| Point/set checks | same | Not performed. |

---

## 2. What is genuinely required

The assignment requires that the headline number be recomputed independently of
the agent. That requirement is satisfied once, by the guided workbook. Nothing
in the saved project files requires a separate recomputation per execution, and
the three executions estimate the same quantity from the same data.

### Required before submission

None outstanding. The guided workbook checks are now attributed (Performed by Kristal, recorded in the workbooks and in the table above).


### Optional, not required

| Item | Why it is optional | Effort |
|---|---|---|
| Autonomous Brier recomputation | The guided recomputation already satisfies the requirement; a second one would add redundancy, not coverage | ~10 minutes using the prepared input CSV |
| Autonomous point/set check (5 candidates) | The guided spot check already covers the shared model-table logic | ~10 minutes |
| Fresh Brier recomputation | Same reasoning | ~10 minutes |
| Fresh point/set check | Same reasoning | ~10 minutes |

### Becomes required only if

The rubric asks for a human verification step **per execution**, or for a second
independent recomputation of a different run's headline number. The assignment
brief (*Individual AI Project Brief*) asks for the headline number to be
recomputed without the agent and grades verification as evidence that the
agent's output was tested rather than accepted; it does not require a separate
human check for each execution.

---

## 3. Status wording used in this submission

- `Completed` — evidence exists and a conclusion is recorded.
- `Not performed` — a template or instruction exists, no result.

No item is described as completed unless its evidence file contains a recorded
conclusion. Unperformed items are not counted in the verification totals
reported in `README.md` §7.

---

## 4. Related files

- `comparison/results/comparison/manual_verification_status.csv` — the
  comparison's own status table, including the absolute paths recorded at
  comparison time.
- `comparison/results/comparison/excel_brier_evidence.csv` — cached-value
  comparison for the guided workbook.
- `comparison/results/comparison/missing_evidence.csv` — 17 rows listing
  evidence the comparison could not obtain.
