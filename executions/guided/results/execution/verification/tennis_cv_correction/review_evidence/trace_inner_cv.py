"""Trace actual fit calls without fitting models; compare to independent splits."""
import contextlib
import argparse
import importlib.util
import io
import json
import shutil
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--original', type=Path, required=True)
parser.add_argument('--corrected', type=Path, required=True)
parser.add_argument('--model-table', type=Path, required=True)
parser.add_argument('--predictors', type=Path, required=True)
parser.add_argument('--output-dir', type=Path, required=True)
args = parser.parse_args()
args.output_dir.mkdir(parents=True, exist_ok=True)
df = pd.read_csv(args.model_table)
specs = json.loads(args.predictors.read_text())
arrays = {name: df[specs[name]].to_numpy(float) for name in ('M0', 'M1')}
outer = list(GroupKFold(5).split(df, df.y_set_p1, df.match_id))
inner = {
    f: list(GroupKFold(3).split(df.iloc[tr], df.y_set_p1.iloc[tr], df.match_id.iloc[tr]))
    for f, (tr, _) in enumerate(outer, 1)
}


def trace(source, tag):
    root = args.output_dir / ('trace_' + tag)
    run_id = 'structural_trace'
    data = root / 'data/derived' / run_id
    features = root / 'results/execution' / run_id / 'features'
    data.mkdir(parents=True, exist_ok=True)
    features.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(args.model_table, data/'model_table.csv')
    shutil.copyfile(args.predictors, features/'predictor_lists.json')
    module_spec = importlib.util.spec_from_file_location('trace_module_' + tag, source)
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    module.ROOT = root
    records = []
    assignments = defaultdict(lambda: np.zeros(len(df), int))

    def inspect_call(X_train, y_train, X_predict, C, context, call_rows, warning_rows):
        f, model = context['outer_fold'], context['model']
        tr, va = outer[f-1]
        if context['stage'] == 'inner_tuning':
            it, iv = inner[f][context['inner_fold']-1]
            correct_train, correct_valid = tr[it], tr[iv]
        else:
            correct_train, correct_valid = tr, va
        train_ok = np.array_equal(X_train, arrays[model][correct_train])
        valid_ok = np.array_equal(X_predict, arrays[model][correct_valid])
        y_ok = np.array_equal(y_train, df.y_set_p1.to_numpy()[correct_train])
        rec = {**context, 'C': C, 'actual_training_rows': len(X_train),
               'expected_training_rows': len(correct_train),
               'actual_prediction_rows': len(X_predict),
               'expected_prediction_rows': len(correct_valid),
               'training_array_matches': train_ok, 'prediction_array_matches': valid_ok,
               'training_target_matches': y_ok}
        records.append(rec)
        if context['stage'] == 'inner_tuning':
            if valid_ok:
                actual_valid = correct_valid
            elif np.array_equal(X_predict, arrays[model][correct_train]):
                actual_valid = correct_train
            else:
                raise AssertionError('Unexpected prediction-row selection')
            assignments[(f, model, C)][actual_valid] += 1
        call_rows.append(rec)
        # A deliberately uninformative placeholder tests plumbing, not estimates.
        return np.full(len(X_predict), .5)

    module.fit_one = inspect_call
    previous_argv = sys.argv[:]
    sys.argv = [str(source), '--run-id', run_id, '--force']
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            module.main()
    finally:
        sys.argv = previous_argv
    summary = json.loads((root/'results/execution'/run_id/'cv/summary.json').read_text())
    coverage = []
    for (f, model, C), counts in assignments.items():
        counts = counts[outer[f-1][0]]
        coverage.append({'outer_fold': f, 'model': model, 'C': C,
                         'minimum_actual_assignments': int(counts.min()),
                         'maximum_actual_assignments': int(counts.max())})
    result = {
        'trace_type': 'Structural test with placeholder probabilities; no model estimates',
        'source': source.name, 'fit_call_count': len(records),
        'inner_calls': sum(r['stage']=='inner_tuning' for r in records),
        'inner_calls_matching_correct_splits': sum(
            r['stage']=='inner_tuning' and r['training_array_matches'] and
            r['prediction_array_matches'] and r['training_target_matches'] for r in records),
        'outer_calls_matching_correct_splits': sum(
            r['stage']=='outer_fit' and r['training_array_matches'] and
            r['prediction_array_matches'] and r['training_target_matches'] for r in records),
        'inner_prediction_multiplicities': sorted(set(
            (r['minimum_actual_assignments'], r['maximum_actual_assignments']) for r in coverage)),
        'builder_self_checks_pass_with_placeholder_predictions': summary['all_checks_pass'],
        'builder_self_check_count': summary['check_count'],
        'first_inner_call': next(r for r in records if r['stage']=='inner_tuning'),
    }
    (args.output_dir/('structural_'+tag+'.json')).write_text(json.dumps(result,indent=2)+'\n')
    # Remove deliberately artificial prediction tables; retain only trace evidence.
    shutil.rmtree(root)
    return result


original = trace(args.original, 'original')
corrected = trace(args.corrected, 'corrected')
assert original['inner_calls_matching_correct_splits'] == 0
assert original['outer_calls_matching_correct_splits'] == 10
assert original['inner_prediction_multiplicities'] == [(2,2)]
assert corrected['inner_calls_matching_correct_splits'] == 120
assert corrected['outer_calls_matching_correct_splits'] == 10
assert corrected['inner_prediction_multiplicities'] == [(1,1)]
print(json.dumps({'original': original, 'corrected': corrected},indent=2))
