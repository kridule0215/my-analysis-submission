# Guided paired match bootstrap — interpretation

Script: `src/04_bootstrap_uncertainty.py --run-id guided`. Seed: `20261206`. Replicates: 5000. Distinct matches resampled per replicate: 31. The identical multiset of match IDs is used for M0 and M1, repeated draws are preserved, and pooled point-level Brier is computed from the saved, corrected OOF probabilities.

Brier(M0) = 0.2143599471364103; Brier(M1) = 0.21438970588173684; Delta = 2.9758745326541325e-05. The empirical 95% percentile interval for Delta is [-0.00024583984314474616, 0.0003091390301432473].

This interval describes variation in the saved out-of-fold losses under match resampling only. It does not capture uncertainty from refitting the models, re-tuning C or regenerating folds. The fraction of negative bootstrap Deltas is descriptive: it is not a p-value and not a posterior probability. An interval spanning zero is inconclusive. No causal claim is made.

Preflight Brier values were independently recomputed from saved probabilities and matched `results/execution/guided/metrics/main_brier.csv` before any bootstrap output was written. Integrity checks are in `bootstrap_checks.csv`; full draw multiplicities are in `bootstrap_draws.csv`; machine-readable provenance is in `bootstrap_summary.json`. No model was refitted, no folds were regenerated and no other analysis stage was run.
