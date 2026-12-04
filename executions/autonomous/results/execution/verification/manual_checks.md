# Manual point and set checks (student-performed)

Status: **PENDING STUDENT VERIFICATION**.

The autonomous run prepared the candidates and the raw evidence only.
It did not perform or certify the manual inspection. The conclusions
below must be filled in and signed off by the student.

Candidate file: `manual_check_candidates.csv`
Evidence file: `manual_check_evidence.csv`
Seed for the additional random point: 20261206.

For each candidate, check the derived set target against the single
nonzero `set_victor` row and the reconstructed final set score.

| Candidate | Match | Set | Row | Derived winner | y | Final set score | TB set | Student conclusion |
|---|---|---|---|---|---|---|---|---|
| first_eligible_start_of_point | match_01 | 1 | 5 | 1 | 1 | 6-3 | False | PENDING |
| deuce_or_advantage | match_01 | 1 | 6 | 1 | 1 | 6-3 | False | PENDING |
| tiebreak_point | match_01 | 2 | 141 | 2 | 0 | 6-7 (TB 6-8) | True | PENDING |
| after_set_boundary | match_01 | 2 | 63 | 2 | 0 | 6-7 (TB 6-8) | True | PENDING |
| random_eligible_point | match_25 | 1 | 5718 | 1 | 1 | 7-6 (TB 7-3) | True | PENDING |

## Student checklist

- [ ] Confirm each set has exactly one nonzero `set_victor` row.
- [ ] Confirm the derived set winner matches that row.
- [ ] Confirm the reconstructed final set score is consistent.
- [ ] Confirm at least one candidate is in a tie-break set.
- [ ] Record the date, initials and any discrepancies.

## Recorded conclusions

PENDING STUDENT VERIFICATION.
