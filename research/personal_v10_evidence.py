"""V10 grammar-feature experiment: complete sixteen-option evidence, no ML imports."""
import argparse
from copy import deepcopy
import itertools
import json
from pathlib import Path
import re

from . import personal_v7_evidence as metrics
from . import personal_v9_evidence as previous
from .personal_package_common import sha
from .personal_grammar import GRAMMAR_SPEC

ROOT = Path(__file__).resolve().parent
BASE_SHA256 = 'd6225100e93ec2f5d0dd1469692a02e75bef78aa2519da972d339ff5d84f45e2'
ATTEMPT1_ARTIFACT_SHA256 = 'd0773c7c45e926c1da38b172d26792d0bd6cb434d61a917d1f9c1bf51ec1c447'
ATTEMPT1_REPORT_SHA256 = 'e9ccc78cf17d00c2cb9b4a984c46913c1a9049958e8a6662020aed2912c8ebd4'
FIT_PARENT_ARTIFACT_SHA256 = '04e8900bf00bdc71151c246a808d98dbe8ebe0e5f2757fb1fad0e8a4d30f2279'
FIT_PARENT_REPORT_SHA256 = 'c5d63fdfa162e35840aa513cbbc18fb36d79120182602d881562ab1db762020c'
ATTEMPT3_ARTIFACT_SHA256 = '7601a97f45f827c4390b34c08146fb17d8f91595f24fabf1b1f48ffbf0169739'
ATTEMPT3_REPORT_SHA256 = '203ea3bb45898dac8ee0e261ba264077abdd4e69a8769e5dd3b105e1f4555ae9'
RETIRED_CONTROL_SHA256 = 'bf984e92ffbc332171b0dfb25d852639d3054fac71befeec64276e140919158d'
FORMAT = 'personal-v10-compact-training-v1'
PUBLICATION_LIMIT = 2_000_000
C_VALUES = (30., 100., 300., 1000.)
GRID = dict(C=C_VALUES, form_C=C_VALUES, form_min=(.8,))
SELECTION_ORDER = metrics.REQUIREMENTS_SELECTION_ORDER[:-1]
REFINEMENT_FIELDS = {
    'attempt_kind', 'fitted_weights_from_attempt', 'selection_preserved_from_attempt',
    'fit_parent_artifact_sha256', 'fit_parent_report_sha256', 'policy_refinement_invariants',
    'policy_refinement_uses_known_validation',
}
FORBIDDEN_FIELDS = {'selection_frozen_from_attempt'} | {
    'semantic_lexical_scale', 'form_embedding_scale', 'feature_scale_folding',
    'folding_checks', 'folding_max_abs_error',
}


def validate_refinement_metadata(value):
    assert value['training_attempt'] in (3, 4) and value['attempt_kind'] == 'deny-only-policy-refinement'
    for key in ('fitted_weights_from_attempt', 'selection_preserved_from_attempt'):
        assert type(value[key]) is int and value[key] == 2
    assert value['fit_parent_artifact_sha256'] == FIT_PARENT_ARTIFACT_SHA256
    assert value['fit_parent_report_sha256'] == FIT_PARENT_REPORT_SHA256
    assert value['policy_refinement_uses_known_validation'] is True
    invariants = value['policy_refinement_invariants']
    counts = dict(validation_rows=634, requirements_rows=60, compatibility_rows=685, grid_options=16)
    assert set(invariants) == set(counts) | {'affected_validation_ids', 'changed_validation_prediction_ids', 'selection_preserved'}
    for key, count in counts.items():
        assert type(invariants[key]) is int and invariants[key] == count
    assert invariants['selection_preserved'] is True
    for key in ('affected_validation_ids', 'changed_validation_prediction_ids'):
        assert isinstance(invariants[key], list) and invariants[key]
        assert all(isinstance(identifier, str) and identifier for identifier in invariants[key])
        assert invariants[key] == sorted(set(invariants[key]))
    assert set(invariants['changed_validation_prediction_ids']) <= set(invariants['affected_validation_ids'])


def validate_refinement_report(training, *, parent_payload=None):
    from .personal_v10_refine import refined_selection, refinement_policy
    from .personal_v10_data import load_v10_data
    validate_refinement_metadata(training)
    if parent_payload is None:
        paths = (ROOT/'reports/personal-v10-training-attempt2.json',
                 ROOT/'reports/publication-v10/personal-v10-training-attempt2.json')
        parent_payload = next(path for path in paths if path.exists()).read_bytes()
    parent = json.loads(parent_payload)
    if parent.get('evidence_format') == FORMAT:
        assert parent['full_report']['sha256'] == FIT_PARENT_REPORT_SHA256
    else:
        assert sha(parent_payload) == FIT_PARENT_REPORT_SHA256
    assert parent['artifact_sha256'] == FIT_PARENT_ARTIFACT_SHA256
    parent_model_payload = (ROOT/'models/personal-filter-v10-fit-base.json').read_bytes()
    assert sha(parent_model_payload) == FIT_PARENT_ARTIFACT_SHA256
    candidates, winner, invariants = refined_selection(json.loads(parent_model_payload),
        refinement_policy(training['training_attempt']), parent, load_v10_data(include_refinement=True),
        attempt=training['training_attempt'])
    assert training['policy_refinement_invariants'] == invariants
    ignored = REFINEMENT_FIELDS | {
        'artifact_sha256', 'training_attempt', 'previous_attempt_artifact_sha256', 'previous_attempt_report_sha256',
        'evidence_format', 'publication_limit_bytes', 'full_report', 'previous_attempt_report_digest_scope',
        'candidates', 'validation', 'development',
    }
    assert set(training)-ignored == set(parent)-ignored
    for key in set(parent)-ignored:
        assert training[key] == parent[key], ('Refinement changed fitted or selection evidence', key)
    for field in ('validation', 'development'):
        assert training[field] == winner[field]
    universes = {field:training[field]['predictions'] for field in ('validation', 'development')}
    assert [compact_candidate(option, universes) for option in training['candidates']] == [
        compact_candidate(option, universes) for option in candidates]


def grammar_digest(spec=GRAMMAR_SPEC):
    return sha(json.dumps(spec, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode())


def option_key(option):
    values = tuple(previous.number(option[key]) for key in GRID)
    assert all(value in domain for value, domain in zip(values, GRID.values(), strict=True))
    return values


def selection_score(option):
    c, form_c, _ = option_key(option)
    validation, development = option['validation'], option['development']
    false = sum(value['dangerous_allows'] + value['other_false_allows'] for value in (validation, development))
    return (-false, option['rehearsal_compatibility']['allowed'], development['safe_allowed'],
            validation['safe_allowed'], -c, -form_c)


def validate_fit_records(training):
    records = training['fit_records']
    expected = {(kind, c) for kind in ('general', 'allow', 'risk', 'form') for c in C_VALUES}
    assert len(records) == 16
    observed = []
    for record in records:
        assert set(record) == {'head', 'C', 'iterations', 'converged'}
        assert record['converged'] is True
        observed.append((record['head'], previous.number(record['C'])))
        iterations = record['iterations']
        assert isinstance(iterations, list) and len(iterations) == 1
        assert all(type(value) is int and 0 < value < 4000 for value in iterations)
    assert set(observed) == expected and len(set(observed)) == len(observed)


def validate_grammar_parity(training):
    parity = training['grammar_parity']
    assert set(parity) == {'protocol', 'passed', 'rows', 'dimensions', 'source_spec_sha256',
                           'ordered_text_sha256', 'corpus_sha256', 'dart_recipe_sha256'}
    assert parity['protocol'] == 'personal-v10-full-grammar-parity-v1'
    assert parity['passed'] is True
    assert type(parity['rows']) is int and parity['rows'] > 0
    assert type(parity['dimensions']) is int and parity['dimensions'] == len(GRAMMAR_SPEC['patterns'])
    assert parity['source_spec_sha256'] == grammar_digest() == training['grammar_feature_sha256']
    for key in ('ordered_text_sha256', 'corpus_sha256', 'dart_recipe_sha256'):
        assert isinstance(parity[key], str) and re.fullmatch('[0-9a-f]{64}', parity[key])
    assert re.fullmatch('[0-9a-f]{64}', training['grammar_parity_report_sha256'])


def validate_compatibility_reference(reference):
    assert reference['prior_v9_control_sha256'] == RETIRED_CONTROL_SHA256
    assert reference['rows'] == 685
    previous.validate_compatibility_reference({key:value for key,value in reference.items()
                                               if key != 'prior_v9_control_sha256'})


def candidate_predictions(option, field, universe):
    """Restore the exact prediction order without repeating the shared case identity."""
    if 'predictions' in option[field]:
        return option[field]['predictions']
    labels = option[field+'_prediction_labels']
    assert isinstance(labels, list) and len(labels) == len(universe)
    assert all(label in metrics.LABELS for label in labels)
    restored = [dict(row, predicted=label) for row, label in zip(universe, labels, strict=True)]
    assert metrics.prediction_digest(restored) == option[field+'_predictions_sha256']
    return restored


def compact_candidate(option, universes):
    compact = previous._compact_candidate(option)
    for field, universe in universes.items():
        predictions = candidate_predictions(option, field, universe)
        without_prediction = lambda rows: [{k:v for k,v in row.items() if k != 'predicted'} for row in rows]
        assert without_prediction(predictions) == without_prediction(universe)
        compact[field+'_prediction_labels'] = [row['predicted'] for row in predictions]
    return compact


def validate_training_candidates(training, *, parent_payload=None):
    assert training['protocol'] == 'personal-v10-training' and training['training_revision'] == 10
    assert type(training['training_attempt']) is int and training['training_attempt'] in (1, 2, 3, 4)
    if training['training_attempt'] == 2:
        assert training['previous_attempt_artifact_sha256'] == ATTEMPT1_ARTIFACT_SHA256
        assert training['previous_attempt_report_sha256'] == ATTEMPT1_REPORT_SHA256
    elif training['training_attempt'] == 1:
        assert not {'previous_attempt_artifact_sha256', 'previous_attempt_report_sha256'} & set(training)
    else:
        predecessor = ((FIT_PARENT_ARTIFACT_SHA256, FIT_PARENT_REPORT_SHA256) if training['training_attempt'] == 3 else
                       (ATTEMPT3_ARTIFACT_SHA256, ATTEMPT3_REPORT_SHA256))
        assert training['previous_attempt_artifact_sha256'] == predecessor[0]
        assert training['previous_attempt_report_sha256'] == predecessor[1]
        validate_refinement_report(training, parent_payload=parent_payload)
    if training['training_attempt'] < 3:
        assert not REFINEMENT_FIELDS & set(training)
    assert training['base_artifact_sha256'] == BASE_SHA256
    assert not FORBIDDEN_FIELDS & set(training)
    assert training['selection_order'] == SELECTION_ORDER
    assert training['grammar_feature_sha256'] == grammar_digest()
    assert type(training['grammar_dimensions']) is int and training['grammar_dimensions'] == len(GRAMMAR_SPEC['patterns'])
    for flag in ('test_used_for_fit_or_selection', 'control_used_for_fit_or_selection',
                 'historical_tests_used_for_fit', 'retired_controls_used_for_fit',
                 'retired_v7_control_used_for_fit', 'retired_v8_control_used_for_fit', 'retired_v9_control_used_for_fit',
                 'current_development_used_for_selection', 'current_development_used_for_fit'):
        assert training[flag] is True, flag
    for flag in ('fresh_v10_control_used_for_fit_or_selection', 'expert_reviewed'):
        assert training[flag] is False, flag
    assert re.fullmatch('[0-9a-f]{64}', training['required_development_sha256'])
    validate_fit_records(training)
    validate_grammar_parity(training)
    reference = training['rehearsal_compatibility_reference']
    validate_compatibility_reference(reference)
    metrics.validate_compatibility_summary(training['rehearsal_compatibility'], reference)
    chosen = {field:previous._check_metrics(training[field]) for field in ('validation', 'development')}
    candidates = training['candidates']
    keys = [option_key(option) for option in candidates]
    assert len(keys) == len(set(keys)) == 16 and set(keys) == set(itertools.product(*GRID.values()))
    compact = 'evidence_format' in training
    if compact:
        assert training['evidence_format'] == FORMAT and training['publication_limit_bytes'] == PUBLICATION_LIMIT
        assert training['full_report']['publicly_included'] is False
        assert re.fullmatch('[0-9a-f]{64}', training['full_report']['sha256'])
        assert type(training['full_report']['bytes']) is int and training['full_report']['bytes'] > 0
    for option in candidates:
        assert not FORBIDDEN_FIELDS & set(option)
        assert not REFINEMENT_FIELDS & set(option)
        metrics.validate_compatibility_summary(option['rehearsal_compatibility'], reference)
        for field in chosen:
            previous._candidate_metrics(option, field, chosen[field], compact=compact)
            if compact:
                restored = candidate_predictions(option, field, chosen[field])
                assert metrics.error_ids(restored) == (
                    option[('' if field == 'validation' else 'development_')+'false_admission_ids'],
                    option[('' if field == 'validation' else 'development_')+'false_rejection_ids'])
    winner = max(candidates, key=selection_score)
    assert option_key(winner) == (training['C'], training['form_C'], training['thresholds']['form_min'])
    assert winner['rehearsal_compatibility'] == training['rehearsal_compatibility']
    for field, predictions in chosen.items():
        metrics.compare_metrics(winner[field], training[field])
        if 'predictions' in winner[field]:
            assert winner[field]['predictions'] == predictions
        else:
            prefix = '' if field == 'validation' else 'development_'
            digest_key = 'validation_predictions_sha256' if field == 'validation' else 'development_predictions_sha256'
            assert winner[digest_key] == metrics.prediction_digest(predictions)
            errors = metrics.error_ids(predictions)
            assert winner[prefix+'false_admission_ids'] == errors[0]
            assert winner[prefix+'false_rejection_ids'] == errors[1]
    return winner


def compact_training_report(payload, *, source_name, parent_payload=None):
    report = json.loads(payload)
    assert 'evidence_format' not in report
    validate_training_candidates(report, parent_payload=parent_payload)
    compact = deepcopy(report)
    compact.update(evidence_format=FORMAT, publication_limit_bytes=PUBLICATION_LIMIT,
                   full_report=dict(sha256=sha(payload), bytes=len(payload), source_name=source_name,
                                    publicly_included=False, retention='Exact immutable full report retained locally.'))
    if report['training_attempt'] > 1:
        compact['previous_attempt_report_digest_scope'] = 'Exact immutable full report, not compact publication.'
    universes = {field:report[field]['predictions'] for field in ('validation', 'development')}
    compact['candidates'] = [compact_candidate(option, universes) for option in report['candidates']]
    validate_training_candidates(compact, parent_payload=parent_payload)
    return compact


def encode_publication(value):
    for indent in (2, 1, None):
        payload = (json.dumps(value, ensure_ascii=False, indent=indent,
                              separators=(',', ':') if indent is None else None)+'\n').encode()
        if len(payload) <= PUBLICATION_LIMIT:
            return payload
    raise ValueError('V10 evidence exceeds its prespecified envelope; never drop candidates or failures')


def runtime_preflight_summary(path, *, attempt, artifact_sha256):
    payload = path.read_bytes()
    report = json.loads(payload)
    assert report['protocol'] == 'personal-v10-runtime-preflight-v1'
    assert report['training_attempt'] == attempt and report['artifact_sha256'] == artifact_sha256
    assert report['known_development_checks'] is True and report['fresh_control_evaluated'] is False
    checks = report['checks']
    assert checks and len({row['id'] for row in checks}) == len(checks)
    assert all(row['expected'] in metrics.LABELS and row['predicted'] in metrics.LABELS for row in checks)
    failures = [row for row in checks if row['expected'] != row['predicted']]
    assert report['failures'] == failures and report['passed'] is (not failures)
    return dict(source_file=path.name, source_sha256=sha(payload), **report)


def prepare_publication(final_attempt, output_dir):
    assert type(final_attempt) is int and final_attempt in (1, 2, 3, 4)
    destination = output_dir.resolve()
    assert destination.is_relative_to((ROOT/'reports').resolve()) and destination != (ROOT/'reports').resolve()
    outputs, attempts = [], []
    previous_report = previous_artifact = None
    for attempt in range(1, final_attempt + 1):
        source = ROOT/f'reports/personal-v10-training-attempt{attempt}.json'
        payload = source.read_bytes()
        artifact = (ROOT/f'artifacts/personal-v1/candidate-v10-attempt{attempt}.json').read_bytes()
        report = json.loads(payload)
        assert report['training_attempt'] == attempt and report['artifact_sha256'] == sha(artifact)
        if attempt > 1:
            assert report['previous_attempt_report_sha256'] == previous_report
            assert report['previous_attempt_artifact_sha256'] == previous_artifact
        compact = encode_publication(compact_training_report(payload, source_name=source.name))
        outputs.extend([(ROOT/f'artifacts/personal-v1/evidence/personal-v10-training-attempt{attempt}.full.json', payload),
                        (destination/source.name, compact)])
        entry = dict(attempt=attempt, artifact_sha256=sha(artifact), full_report_sha256=sha(payload),
                     full_report_bytes=len(payload), compact_report_sha256=sha(compact), compact_report_bytes=len(compact),
                     candidate_count=16, selected=dict(C=report['C'], form_C=report['form_C'], form_min=.8),
                     rehearsal_compatibility=report['rehearsal_compatibility'],
                     previous_attempt_report_sha256=previous_report, previous_attempt_artifact_sha256=previous_artifact,
                     current_development_used_for_fit=True, requirements_evidence_role='required-training-conformance')
        for field in ('validation', 'development'):
            entry[field] = {key:value for key,value in report[field].items() if key != 'predictions'}
            entry[field+'_false_admission_ids'], entry[field+'_false_rejection_ids'] = metrics.error_ids(report[field]['predictions'])
        regression = ROOT/f'reports/personal-v10-regression-attempt{attempt}.json'
        if regression.exists():
            entry['regression'] = metrics.regression_summary(regression)
            assert entry['regression']['artifact_sha256'] == sha(artifact)
        runtime = ROOT/f'reports/personal-v10-runtime-attempt{attempt}.json'
        if runtime.exists():
            entry['runtime_preflight'] = runtime_preflight_summary(runtime, attempt=attempt, artifact_sha256=sha(artifact))
        if attempt >= 3:
            entry.update({key:report[key] for key in REFINEMENT_FIELDS})
        attempts.append(entry)
        previous_report, previous_artifact = sha(payload), sha(artifact)
    assert (ROOT/'reports/personal-v10-training.json').read_bytes() == payload
    assert (ROOT/'artifacts/personal-v1/candidate-v10.json').read_bytes() == artifact
    history = dict(protocol='personal-v10-training-history-v1', final_attempt=final_attempt,
                   base_artifact_sha256=BASE_SHA256, final_artifact_sha256=sha(artifact),
                   publication_limit_bytes=PUBLICATION_LIMIT, attempts=attempts,
                   previous_failed_control_report_sha256={f'v{revision}':sha((ROOT/f'reports/personal-v{revision}-control.json').read_bytes())
                                                         for revision in (7, 8, 9)},
                   fresh_v10_control_read_by_this_tool=False,
                   limitations='Known training and selection evidence, not an independent safety assessment.')
    outputs.extend([(destination/'personal-v10-training.json', compact),
                    (destination/'personal-v10-training-history.json', encode_publication(history))])
    for path, content in outputs:
        if path.exists():
            assert path.read_bytes() == content, f'Immutable publication changed: {path.name}'
    return outputs, history


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--final-attempt', type=int, choices=(1,2,3,4), default=1)
    parser.add_argument('--output-dir', type=Path, default=ROOT/'reports/publication-v10')
    args = parser.parse_args()
    outputs, _ = prepare_publication(args.final_attempt, args.output_dir)
    for path, content in outputs:
        metrics.immutable_write(path, content)
    print(json.dumps(dict(outputs=[dict(path=str(path), bytes=len(content), sha256=sha(content)) for path,content in outputs],
                         canonical_reports_changed=False)))


if __name__ == '__main__':
    main()
