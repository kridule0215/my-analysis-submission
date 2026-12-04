# Corrections to the preserved proposed execution plan

The preserved plan is in `execution_plan_proposed.md` and is left unchanged as a record.

Correction (2026-11-30): the proposed plan listed "`match_06`, set 4 ended 11-9" as a tie-break format exception requiring T=10 in a non-deciding set. That interpretation was wrong. A seven-point tie-break continues until a two-point margin is reached, so 11-9 is a valid seven-point tie-break score. The approved rule (T=7 in sets 1-4, T=10 in set 5) is retained. `src/01_audit_data.py` checks every observed tie-break final score against the assumed T and every set-ending row against the derived set-point owner.

No approved methodology was changed.
