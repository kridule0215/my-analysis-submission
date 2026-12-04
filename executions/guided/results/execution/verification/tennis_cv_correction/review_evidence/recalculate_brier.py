#!/usr/bin/env python3
"""Recompute saved prediction losses only; this does not validate model tuning."""
import argparse
import csv
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--predictions', type=Path, required=True)
parser.add_argument('--metrics', type=Path, required=True)
parser.add_argument('--output-dir', type=Path, required=True)
args = parser.parse_args()
with args.predictions.open(newline='') as handle:
    rows = list(csv.DictReader(handle))
with args.metrics.open(newline='') as handle:
    reported = {r['metric']: float(r['value']) for r in csv.DictReader(handle)}
if not rows:
    raise ValueError('No predictions')
keys = [(r['match_id'], r['set_no'], r['game_no'], r['point_no']) for r in rows]
match_folds = defaultdict(set)
bad_probabilities = bad_targets = bad_losses = 0
for r in rows:
    y = int(r['y'])
    bad_targets += int(y not in (0, 1))
    match_folds[r['match_id']].add(r['outer_fold'])
    for model in ('M0', 'M1'):
        p = float(r['p_' + model])
        bad_probabilities += int(not math.isfinite(p) or not 0 <= p <= 1)
        if 'brier_' + model in r:
            bad_losses += int(not math.isclose((p-y)**2, float(r['brier_'+model]), rel_tol=0, abs_tol=1e-12))
computed = {f'Brier_{m}': math.fsum((float(r['p_'+m])-int(r['y']))**2 for r in rows)/len(rows)
            for m in ('M0','M1')}
computed['Delta'] = computed['Brier_M1'] - computed['Brier_M0']
comparisons = [{'metric': key, 'recomputed': value, 'reported': reported[key],
                'absolute_difference': abs(value-reported[key]),
                'pass': math.isclose(value, reported[key], rel_tol=0, abs_tol=1e-12)}
               for key, value in computed.items()]
checks = {'unique_point_keys': len(keys)==len(set(keys)),
          'binary_target': bad_targets==0, 'valid_probabilities': bad_probabilities==0,
          'saved_point_losses_match': bad_losses==0,
          'one_outer_fold_per_match': all(len(v)==1 for v in match_folds.values()),
          'metrics_match': all(r['pass'] for r in comparisons)}
args.output_dir.mkdir(parents=True, exist_ok=True)
with (args.output_dir/'independent_brier.csv').open('w',newline='') as handle:
    writer=csv.DictWriter(handle,fieldnames=list(comparisons[0]))
    writer.writeheader();writer.writerows(comparisons)
summary = {'n_points':len(rows),'n_matches':len(match_folds),'computed':computed,
           'checks':checks,'all_checks_pass':all(checks.values()),
           'sha256_inputs':{key:hashlib.sha256(path.read_bytes()).hexdigest()
                            for key,path in [('predictions',args.predictions),('metrics',args.metrics)]},
           'scope':'Arithmetic and saved-row integrity only; does not certify the CV algorithm.'}
(args.output_dir/'independent_brier_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2))
if not summary['all_checks_pass']:
    raise SystemExit(1)
