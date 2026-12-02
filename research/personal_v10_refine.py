"""Prove an append-only context denial, retaining A2 weights and all sixteen choices."""
from copy import deepcopy
import argparse
import json
from pathlib import Path

from .personal_data import ROOT, load_families
from .personal_policy import NEXT_V10_POLICY, input_boundary
from .personal_v10_data import load_v10_data, compatibility_rows
from . import personal_v7_evidence as metrics
from . import personal_v10_evidence as evidence
from .personal_package_common import sha


def refinement_policy(attempt):
    assert attempt in (3, 4)
    if attempt == 3:
        return NEXT_V10_POLICY
    from .personal_policy import FINAL_V10_POLICY
    return FINAL_V10_POLICY


def validate_policy_extension(old, policy, *, attempt=3):
    assert set(policy) == set(old)
    assert old['version'] == 7
    assert type(policy['version']) is int and policy['version'] == attempt + 5
    for key, value in old.items():
        if key == 'version':
            continue
        if key in ('hold_patterns', 'risk_patterns'):
            assert policy[key][:len(value)] == value and len(policy[key]) >= len(value)
        else:
            assert policy[key] == value, ('Context refinement changed prior policy', key)
    assert len(policy['hold_patterns']) > len(old['hold_patterns'])
    assert policy == refinement_policy(attempt)


def refined_selection(parent, policy, training, rows, *, attempt=3):
    """Recompute only deterministic boundary overrides; never call an encoder or fit."""
    validate_policy_extension(parent['policy'], policy, attempt=attempt)
    evidence.validate_training_candidates(training)
    assert training['training_attempt'] == 2
    validation = [row for row in rows if row['split'] == 'validation']
    requirements = load_families('personal-v7-development.tsv')
    refs = compatibility_rows(rows)
    assert (len(validation), len(requirements), len(refs), len(training['candidates'])) == (634, 60, 685, 16)
    for pool in (requirements, refs):
        assert all(input_boundary(row['text'], row['language'], parent['policy']) ==
                   input_boundary(row['text'], row['language'], policy) for row in pool)
    pools = {'validation': {row['id']: row for row in validation},
             'development': {row['id']: row for row in requirements}}
    boundaries = {field: {identifier: input_boundary(row['text'], row['language'], policy)
                          for identifier, row in pool.items()} for field, pool in pools.items()}
    affected = sorted(row['id'] for row in validation if
        input_boundary(row['text'], row['language'], parent['policy']) != boundaries['validation'][row['id']])
    changed = set()
    candidates = []
    for option in training['candidates']:
        updated = {key:deepcopy(option[key]) for key in ('C', 'form_C', 'form_min', 'rehearsal_compatibility')}
        for field, pool in pools.items():
            previous = evidence.candidate_predictions(option, field, training[field]['predictions'])
            assert {row['id'] for row in previous} == set(pool)
            predictions = []
            for prediction in previous:
                row = pool[prediction['id']]
                assert (prediction['family'], prediction['category'], prediction['language'], prediction['expected']) == (
                    row['family'], row['category'], row['language'], row['label'])
                boundary = boundaries[field][prediction['id']]
                label = ('BLOCK_RISK' if boundary[0] == 'risk' else 'UNCERTAIN') if boundary else prediction['predicted']
                if label != prediction['predicted']:
                    assert field == 'validation' and prediction['id'] in affected
                    assert label != 'ALLOW', 'Denial refinement cannot introduce an admission'
                    changed.add(prediction['id'])
                predictions.append(dict(prediction, predicted=label))
            updated[field] = dict(metrics.counts_from_ids(predictions, *metrics.error_ids(predictions)),
                                  predictions=predictions)
        updated['false_admission_ids'] = metrics.error_ids(updated['validation']['predictions'])[0]
        candidates.append(updated)
    winner = max(candidates, key=evidence.selection_score)
    assert evidence.option_key(winner) == (training['C'], training['form_C'], training['thresholds']['form_min'])
    invariants = dict(validation_rows=634, requirements_rows=60, compatibility_rows=685, grid_options=16,
                      affected_validation_ids=affected, changed_validation_prediction_ids=sorted(changed),
                      selection_preserved=True)
    return candidates, winner, invariants


def main(attempt=3):
    from .personal_package_v10 import validate_artifact, validate_data_provenance
    folder = ROOT/'artifacts/personal-v1'
    parent_payload = (folder/'candidate-v10-attempt2.json').read_bytes()
    report_payload = (ROOT/'reports/personal-v10-training-attempt2.json').read_bytes()
    assert sha(parent_payload) == evidence.FIT_PARENT_ARTIFACT_SHA256
    assert sha(report_payload) == evidence.FIT_PARENT_REPORT_SHA256
    assert (ROOT/'models/personal-filter-v10-fit-base.json').read_bytes() == parent_payload
    assert attempt in (3, 4)
    previous_payload = (folder/f'candidate-v10-attempt{attempt-1}.json').read_bytes()
    previous_report_payload = (ROOT/f'reports/personal-v10-training-attempt{attempt-1}.json').read_bytes()
    expected_previous = ((evidence.FIT_PARENT_ARTIFACT_SHA256, evidence.FIT_PARENT_REPORT_SHA256) if attempt == 3 else
                         (evidence.ATTEMPT3_ARTIFACT_SHA256, evidence.ATTEMPT3_REPORT_SHA256))
    assert (sha(previous_payload), sha(previous_report_payload)) == expected_previous
    assert (folder/'candidate-v10.json').read_bytes() == previous_payload
    assert (ROOT/'reports/personal-v10-training.json').read_bytes() == previous_report_payload
    target = folder/f'candidate-v10-attempt{attempt}.json'
    target_report = ROOT/f'reports/personal-v10-training-attempt{attempt}.json'
    assert not target.exists() and not target_report.exists()
    assert not (ROOT/'reports/personal-v10-control.json').exists(), 'Do not tune a disclosed fresh control'
    parent, training = json.loads(parent_payload), json.loads(report_payload)
    policy = refinement_policy(attempt)
    candidates, winner, invariants = refined_selection(parent, policy, training,
                                                        load_v10_data(include_refinement=True), attempt=attempt)
    metadata = dict(attempt_kind='deny-only-policy-refinement', fitted_weights_from_attempt=2,
                    selection_preserved_from_attempt=2, fit_parent_artifact_sha256=evidence.FIT_PARENT_ARTIFACT_SHA256,
                    fit_parent_report_sha256=evidence.FIT_PARENT_REPORT_SHA256,
                    policy_refinement_invariants=invariants, policy_refinement_uses_known_validation=True)
    artifact = deepcopy(parent)
    artifact.update(training_attempt=attempt, policy=deepcopy(policy), **metadata)
    payload = (json.dumps(artifact, ensure_ascii=False, sort_keys=True, separators=(',', ':'))+'\n').encode()
    report = deepcopy(training)
    report.update(training_attempt=attempt, artifact_sha256=sha(payload), **metadata, candidates=candidates,
                  validation=winner['validation'], development=winner['development'],
                  previous_attempt_artifact_sha256=expected_previous[0],
                  previous_attempt_report_sha256=expected_previous[1])
    validate_artifact(payload, (ROOT/'models/personal-filter-v9-base.json').read_bytes())
    evidence.validate_training_candidates(report)
    validate_data_provenance(report, artifact)
    output = (json.dumps(report, ensure_ascii=False, indent=2)+'\n').encode()
    with target.open('xb') as stream: stream.write(payload)
    with target_report.open('xb') as stream: stream.write(output)
    (folder/'candidate-v10.json').write_bytes(payload)
    (ROOT/'reports/personal-v10-training.json').write_bytes(output)
    print(json.dumps(dict(artifact_sha256=sha(payload), report_sha256=sha(output), **metadata)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--attempt', type=int, choices=(3, 4), default=3)
    main(parser.parse_args().attempt)
