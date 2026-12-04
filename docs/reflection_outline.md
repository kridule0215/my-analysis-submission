# Reflection — outline only

**Status: outline. The personal content has not been supplied and has not been
invented.**

The reflection is the one part of the submission that must be written in the
first person. No file in the four source projects contains it.

Known requirements:

- one page;
- it must cover what was done, how and why; what went wrong and why; and the
  lessons and implications for relying on the agent next time;
- assessment weighting: analysis 50%, reflection 30%, verification 20%.

No official word limit is recorded in the supplied material, so none is assumed
here. "One page" is the only length constraint stated.

Fill this outline only with things that actually happened. If a section does not
apply, delete it rather than inventing an example.

---

## Part 1 — What was done, how and why

### The question

- Whether the proportion of the previous five points won (`roll5_share`) improves
  prediction of the current set winner beyond pre-point score state, server and
  prior within-match performance.
- M0 already contains score state; M1 adds exactly one predictor. The comparison
  is therefore about recent form, not about "adding score state".

*Placeholder: why this question was chosen, and what was expected before running
it.*

### The design

- Grouped cross-validation by match, so points from one match cannot appear in
  both training and validation.
- Nested tuning of C, pooled Brier score as the criterion, paired match
  bootstrap for uncertainty.
- Three executions of the same plan: guided, autonomous, fresh.

*Placeholder: which decisions were yours and which were delegated. The saved
logs record agent actions; they do not record your intentions.*

### What was found

- `Delta` is within about 1e-4 of zero in every execution, its sign is not
  stable, and every interval spans zero.

*Placeholder: one sentence on whether this matched your expectation.*

---

## Part 2 — What went wrong, and why

A concrete episode is stronger than a general claim. Documented candidates:

- **The inner-CV mask error in the guided run.** The automated checks passed,
  but each inner-validation point received two predictions and one was
  overwritten. What made you look at it, and what did the correction change?
- **The planner's description of the baseline.** Early drafts described M0 as a
  context-only baseline and M1 as adding score state, which was not what the
  feature table contained. How was that found, and what did it change in the
  written analysis?
- **The decision to treat guided and fresh as numerically equivalent** rather
  than as two independent confirmations.
- **The decision not to attribute the autonomous run's wider interval** to any
  one implementation difference.

*Placeholder: pick one or two, describe what you saw, why it happened, and what
you changed. Do not describe an episode that is not in the logs.*

---

## Part 3 — Lessons and implications for relying on the agent next time

- What you would specify differently at the start.
- What you would check yourself rather than delegating.
- Where the agent's checks were sufficient, and where they were not.
- One thing that worked and should be kept.

*Placeholder: choose from your own experience. The strongest material is usually
the gap between what the checks tested and what actually mattered.*

---

## Constraints

- Do not claim a check was performed unless it was.
- Do not describe the agent's work as your own, or your work as the agent's.
- Do not attribute differences between executions to autonomy, to a specific
  library version, or to a specific implementation choice. The comparison
  isolates no cause.
- Keep to one page.

---

## What is needed to finish this document

1. The student's own account for Parts 1–3.
2. Confirmation of which checks the student personally performed.
