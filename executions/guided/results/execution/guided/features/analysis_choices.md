# Feature-construction choices

- One-hot vocabularies are fixed by rule; no encoder or scaler was fitted.
- Reference categories (`0-0`, `early`, `tb_early`) are encoded as all-zero dummy rows by design; checks verify at-most-one dummies and alignment with the reference category.
- `point_no` is treated as a match-level index, consistent with the audit.
- First five points of each match are excluded from both M0 and M1.
- Stored cumulative columns are never used as predictors.
- Set-point context uses absolute games plus game-point state in regular games only.
- Tie-break target T is 7 for sets 1-4 and 10 for set 5; T comes from `set_no`, not the last observed set.
- No CV folds or statistical models were created in this stage.
