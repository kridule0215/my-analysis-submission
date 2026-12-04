# Reproducibility checks (fresh_session)

All checks pass: True

| Check | Pass | Detail |
|---|---|---|
| outer_folds_one_per_match | True | 31 matches |
| oof_outer_fold_constant_within_match | True | max distinct folds per match=1 |
| oof_outer_fold_matches_saved_assignment | True | 31 matches compared |
| inner_folds_cover_outer_training_matches | True | scope mismatches=0 |
| inner_folds_do_not_use_outer_test_matches | True | overlaps=0 |
| cv_checks_all_pass | True | 9 checks |
| M0_and_M1_share_outer_folds | True | shared assignment |
| M0_and_M1_share_inner_folds | True | shared assignment |
| bootstrap_n_replicates_5000 | True | 5000 |
| bootstrap_seed_recorded | True | 20261206 |
| bootstrap_n_matches_31 | True | 31 |
| bootstrap_n_matches_drawn_each_replicate | True | all 31 |
| bootstrap_rows_match_drawn_multiplicity | True | row counts reproduced |
| bootstrap_delta_reproduced_from_seed | True | max abs diff=5.422e-17 |
| bootstrap_same_draws_for_M0_and_M1 | True | one draw index vector used for both models |
| sensitivity_only_match_18_excluded | True | 30 matches remain |
| sensitivity_preserves_saved_outer_folds | True | 30 matches compared |
| sensitivity_did_not_write_new_fold_file | True | no regenerated fold file |
| sensitivity_rows_equal_model_table_minus_match_18 | True | 6860 vs 6860 |
| only_fresh_session_run_present | True | run dirs=['fresh_session', 'verification'] |
| model_log_agent_calls.jsonl_present | True | /Users/krikriminaj/my-analysis-fresh-session/results/execution/fresh_session/model_log/agent_calls.jsonl |
| model_log_environment.txt_present | True | /Users/krikriminaj/my-analysis-fresh-session/results/execution/fresh_session/model_log/environment.txt |
| model_log_seeds.csv_present | True | /Users/krikriminaj/my-analysis-fresh-session/results/execution/fresh_session/model_log/seeds.csv |
| model_log_model_specification.md_present | True | /Users/krikriminaj/my-analysis-fresh-session/results/execution/fresh_session/model_log/model_specification.md |
| no_cross_run_comparison_performed | True | no comparison directory |

## Notes
- Model fitting is deterministic: GroupKFold has no shuffle, the row order is frozen in `data/derived/fresh_session/model_table.csv`, and lbfgs is deterministic.
- The only random component is the paired match bootstrap; it was reproduced exactly from seed 20261206.
- No cross-run comparison was performed.
- Student-performed Excel recomputation and manual point/set checks remain pending.
