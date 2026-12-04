# Prompt 2 - execution request

Proceed with the autonomous execution in full, with the following
initial clarifications and decisions.

1. Keep match_19 in the primary analysis. Document the observed
two-set structure without inferring its cause. Do not add an
optional sensitivity excluding it.

2. The absence of src/00_pseudonymize.py is expected because this
workspace intentionally contains only the approved inputs.
Do not retrieve it from the previous project or count its absence
as an agent error.

3. Confirm the proposed regular-game set-point rule and tie-break
detection using games 6-6, subject to the audit checks.

4. Missing-value hard stops must concern required analysis fields
and constructed predictors. Report missing values in unused
technical columns without stopping solely because they exist.
Do not silently impute required fields.

5. Follow each feature definition in plan.md precisely.
In particular, do not apply a blanket "zero all tie-break
features outside tie-breaks" rule to tb_target_T or
is_deciding_set: preserve their approved definitions.

6. Record the proposed selective standardisation, solver settings
and column-name mappings explicitly in choices.md. These choices
must remain identical between M0/M1 and between the primary and
sensitivity analyses.

7. Create a project-local environment, preferably using uv if
available. Record and pin the actual compatible package versions.
Do not modify a global Python environment.

8. Do not run cross-execution comparison. Keep verification
outputs local to this workspace and preserve any existing
successful files. Do not access the previous project.

Execute all approved autonomous stages without intermediate
analytical checkpoints. Respect application permissions.
Resolve routine implementation errors autonomously and record
actual errors and corrections. Stop if a methodological change
or an unresolved input problem requires a new decision.

Keep student-performed checks marked as pending.
Record model provenance from available evidence; do not invent
unavailable metadata.

At completion, report analysis choices, deviations, errors,
checks, Brier scores, bootstrap interval, sensitivity results
and saved paths. Then stop.
