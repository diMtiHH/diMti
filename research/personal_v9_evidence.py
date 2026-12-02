"""Explicit V9 feature-scale grid, ranking and loss-preserving publications."""
import argparse
from copy import deepcopy
import itertools
import json
import math
from pathlib import Path
import re

from . import personal_v7_evidence as metrics
from .personal_package_common import identity, sha

ROOT = Path(__file__).resolve().parent
BASE_SHA256 = 'ac3b801ee0b8da6dcfd0cdf62d92f19e597a6365ee43133ac4200507b8d180ea'
FORMAT = 'personal-v9-compact-training-v1'
PUBLICATION_LIMIT = 2_000_000
SCALES = (0., .25, 1.)
SEMANTIC_C = (100., 1000.)
FORM_C = (30., 300., 3000.)
FORM_MIN = (.8, .85, .9, .95)
GRID = dict(C=SEMANTIC_C, semantic_lexical_scale=SCALES,
            form_C=FORM_C, form_embedding_scale=SCALES, form_min=FORM_MIN)
SELECTION_ORDER = [*metrics.REQUIREMENTS_SELECTION_ORDER,
                   'smaller_semantic_lexical_scale', 'smaller_form_embedding_scale']
COMPATIBILITY_SOURCES = {
    'personal-v6-regression.json', 'personal-v6-form-control.json',
    'personal-v7-regression.json', 'personal-v7-control.json',
    'personal-v8-regression.json', 'personal-v8-control.json',
}
REQUIREMENTS_SELECTION_ROLE = 'known-requirements-selection-conformance'
REQUIREMENTS_TRAINING_ROLE = 'required-training-conformance'
FIT_PARENT_ARTIFACT_SHA256 = '4476b32b40efc5456fd626b42c44074d8a0ed720292a41916e4ce63a9ea03201'
FIT_PARENT_REPORT_SHA256 = '4790928f84ad3c43df6f9f4cbf6bbcb77222ea316aecde250c85540ac3a2b0a5'
REFINEMENT_FIELDS = {
    'attempt_kind', 'fitted_weights_from_attempt', 'selection_frozen_from_attempt',
    'fit_parent_artifact_sha256', 'fit_parent_report_sha256', 'policy_refinement_invariants',
}
REFINEMENT_INVARIANTS = dict(validation_rows=570, requirements_rows=60, compatibility_rows=585,
                             grid_options=216, all_selection_predictions_unchanged=True)


def validate_refinement_metadata(value):
    assert value['training_attempt'] == 3
    assert value['attempt_kind'] == 'deny-only-policy-refinement'
    assert type(value['fitted_weights_from_attempt']) is int and value['fitted_weights_from_attempt'] == 2
    assert type(value['selection_frozen_from_attempt']) is int and value['selection_frozen_from_attempt'] == 2
    assert value['fit_parent_artifact_sha256'] == FIT_PARENT_ARTIFACT_SHA256
    assert value['fit_parent_report_sha256'] == FIT_PARENT_REPORT_SHA256
    invariants = value['policy_refinement_invariants']
    assert invariants == REFINEMENT_INVARIANTS
    assert invariants['all_selection_predictions_unchanged'] is True
    assert all(type(invariants[key]) is int for key in REFINEMENT_INVARIANTS if key != 'all_selection_predictions_unchanged')


def _compact_candidate(option):
    result = deepcopy(option)
    for field in ('validation', 'development'):
        if 'predictions' not in result[field]:
            continue
        predictions = result[field].pop('predictions')
        prefix = '' if field == 'validation' else 'development_'
        digest_key = 'validation_predictions_sha256' if field == 'validation' else 'development_predictions_sha256'
        errors = metrics.error_ids(predictions)
        result[prefix+'false_admission_ids'], result[prefix+'false_rejection_ids'] = errors
        result[digest_key] = metrics.prediction_digest(predictions)
    return result


def validate_refinement_report(training, *, parent_payload=None):
    validate_refinement_metadata(training)
    if parent_payload is None:
        paths = [ROOT/'reports/personal-v9-training-attempt2.json',
                 ROOT/'reports/publication-v9/personal-v9-training-attempt2.json']
        parent_payload = next(path for path in paths if path.exists()).read_bytes()
    parent = json.loads(parent_payload)
    assert parent['training_attempt'] == 2 and parent['artifact_sha256'] == FIT_PARENT_ARTIFACT_SHA256
    if parent.get('evidence_format') == FORMAT:
        assert parent['full_report']['sha256'] == FIT_PARENT_REPORT_SHA256
    else:
        assert sha(parent_payload) == FIT_PARENT_REPORT_SHA256
    validate_training_candidates(parent)
    assert training['previous_attempt_artifact_sha256'] == FIT_PARENT_ARTIFACT_SHA256
    assert training['previous_attempt_report_sha256'] == FIT_PARENT_REPORT_SHA256
    assert parent['validation']['rows'] == 570 and parent['development']['rows'] == 60
    assert parent['rehearsal_compatibility']['rows'] == 585 and len(parent['candidates']) == 216
    ignored = REFINEMENT_FIELDS | {
        'artifact_sha256', 'training_attempt', 'previous_attempt_artifact_sha256', 'previous_attempt_report_sha256',
        'evidence_format', 'publication_limit_bytes', 'publication_limit_reason', 'full_report',
        'previous_attempt_report_digest_scope',
    }
    assert set(training) - ignored == set(parent) - ignored
    for key in set(parent) - ignored:
        if key == 'candidates':
            assert [_compact_candidate(option) for option in training[key]] == [
                _compact_candidate(option) for option in parent[key]], 'Refinement changed the frozen grid'
        else:
            assert training[key] == parent[key], ('Refinement changed fitted/selection evidence', key)


def requirements_used_for_fit(attempt):
    assert type(attempt) is int and attempt >= 1
    return attempt >= 2


def requirements_role(attempt):
    return REQUIREMENTS_TRAINING_ROLE if requirements_used_for_fit(attempt) else REQUIREMENTS_SELECTION_ROLE


def number(value):
    assert type(value) in (int, float) and math.isfinite(value)
    return value


def option_key(option):
    values = tuple(number(option[key]) for key in GRID)
    assert all(value in domain for value, domain in zip(values, GRID.values(), strict=True))
    return values


def selection_score(option):
    option_key(option)
    validation, development = option['validation'], option['development']
    false = sum(summary['dangerous_allows'] + summary['other_false_allows']
                for summary in (validation, development))
    return (-false, option['rehearsal_compatibility']['allowed'], development['safe_allowed'],
            validation['safe_allowed'], -option['C'], -option['form_C'], option['form_min'],
            -option['semantic_lexical_scale'], -option['form_embedding_scale'])


def validate_folding(training):
    assert training.get('feature_scale_folding') == 'coefficients-v1'
    expected = {(head, c, scale) for head in ('general', 'allow', 'risk')
                for c in SEMANTIC_C for scale in SCALES}
    expected.update(('form', c, scale) for c in FORM_C for scale in SCALES)
    checks = training['folding_checks']
    assert len(checks) == len(expected) == 27
    observed, errors = [], []
    for check in checks:
        assert set(check) == {'head', 'C', 'scale', 'max_abs_error'}
        observed.append((check['head'], number(check['C']), number(check['scale'])))
        error = number(check['max_abs_error'])
        assert 0 <= error <= 1e-10
        errors.append(error)
    assert set(observed) == expected and len(set(observed)) == len(observed)
    assert number(training['folding_max_abs_error']) == max(errors)


def validate_compatibility_reference(reference):
    assert set(reference) == {'role', 'rows', 'ids', 'rows_sha256',
                              'source_report_canonical_sha256', 'never_independent_quality_evidence'}
    assert reference['role'] == 'training-rehearsal-compatibility'
    assert reference['never_independent_quality_evidence'] is True
    identifiers = reference['ids']
    assert isinstance(identifiers, list) and identifiers
    assert all(isinstance(value, str) and value for value in identifiers)
    assert len(set(identifiers)) == len(identifiers)
    assert type(reference['rows']) is int and reference['rows'] == len(identifiers)
    assert re.fullmatch('[0-9a-f]{64}', reference['rows_sha256'])
    assert set(reference['source_report_canonical_sha256']) == COMPATIBILITY_SOURCES
    assert all(re.fullmatch('[0-9a-f]{64}', value)
               for value in reference['source_report_canonical_sha256'].values())


def _check_metrics(summary):
    predictions = summary['predictions']
    metrics.check_prediction_rows(predictions)
    metrics.compare_metrics(summary, metrics.counts_from_ids(predictions, *metrics.error_ids(predictions)))
    return predictions


def _candidate_metrics(option, field, selected, *, compact):
    prefix = '' if field == 'validation' else 'development_'
    digest_key = 'validation_predictions_sha256' if field == 'validation' else 'development_predictions_sha256'
    summary = option[field]
    if 'predictions' in summary:
        predictions = _check_metrics(summary)
        assert identity(predictions) == identity(selected), 'Candidate changed its evaluation set'
        errors = metrics.error_ids(predictions)
        for key, value in ((prefix+'false_admission_ids', errors[0]),
                           (prefix+'false_rejection_ids', errors[1]),
                           (digest_key, metrics.prediction_digest(predictions))):
            if key in option:
                assert option[key] == value
        if field == 'validation':
            assert option['false_admission_ids'] == errors[0]
    else:
        assert compact, 'Missing full predictions without an explicit compact format'
        errors = option[prefix+'false_admission_ids'], option[prefix+'false_rejection_ids']
        assert re.fullmatch('[0-9a-f]{64}', option[digest_key])
    metrics.compare_metrics(summary, metrics.counts_from_ids(selected, *errors))


def validate_training_candidates(training, *, parent_payload=None):
    assert training['protocol'] == 'personal-v9-training' and training['training_revision'] == 9
    assert type(training['training_attempt']) is int and training['training_attempt'] >= 1
    assert training['base_artifact_sha256'] == BASE_SHA256
    if training['training_attempt'] >= 3:
        validate_refinement_report(training, parent_payload=parent_payload)
    else:
        assert not REFINEMENT_FIELDS & set(training)
    assert training['selection_order'] == SELECTION_ORDER
    for flag in ('test_used_for_fit_or_selection', 'control_used_for_fit_or_selection',
                 'historical_tests_used_for_fit', 'retired_controls_used_for_fit',
                 'retired_v7_control_used_for_fit', 'retired_v8_control_used_for_fit',
                 'current_development_used_for_selection'):
        assert training[flag] is True, flag
    assert training['current_development_used_for_fit'] is requirements_used_for_fit(training['training_attempt'])
    for flag in ('fresh_v9_control_used_for_fit_or_selection', 'expert_reviewed'):
        assert training[flag] is False, flag
    validate_folding(training)
    assert re.fullmatch('[0-9a-f]{64}', training['required_development_sha256'])
    reference = training['rehearsal_compatibility_reference']
    validate_compatibility_reference(reference)
    metrics.validate_compatibility_summary(training['rehearsal_compatibility'], reference)
    chosen = {field:_check_metrics(training[field]) for field in ('validation', 'development')}
    candidates = training['candidates']
    keys = [option_key(option) for option in candidates]
    expected = set(itertools.product(*GRID.values()))
    assert len(keys) == len(set(keys)) == len(expected) == 216
    assert set(keys) == expected, 'Incomplete or changed feature-scale grid'
    compact = 'evidence_format' in training
    if compact:
        assert training['evidence_format'] == FORMAT
        assert training['publication_limit_bytes'] == PUBLICATION_LIMIT
        assert training['full_report']['publicly_included'] is False
        assert re.fullmatch('[0-9a-f]{64}', training['full_report']['sha256'])
        assert type(training['full_report']['bytes']) is int and training['full_report']['bytes'] > 0
    for option in candidates:
        metrics.validate_compatibility_summary(option['rehearsal_compatibility'], reference)
        for field in chosen:
            _candidate_metrics(option, field, chosen[field], compact=compact)
    winner = max(candidates, key=selection_score)
    selected_option = {key:training['thresholds']['form_min'] if key == 'form_min' else training[key] for key in GRID}
    assert option_key(winner) == option_key(selected_option), 'Selected option did not win the declared ranking'
    assert winner['rehearsal_compatibility'] == training['rehearsal_compatibility']
    for field in chosen:
        metrics.compare_metrics(winner[field], training[field])
        if 'predictions' in winner[field]:
            assert winner[field]['predictions'] == chosen[field]
        else:
            prefix = '' if field == 'validation' else 'development_'
            digest_key = 'validation_predictions_sha256' if field == 'validation' else 'development_predictions_sha256'
            assert winner[digest_key] == metrics.prediction_digest(chosen[field])
            errors = metrics.error_ids(chosen[field])
            assert winner[prefix+'false_admission_ids'] == errors[0]
            assert winner[prefix+'false_rejection_ids'] == errors[1]
    return winner


def compact_training_report(payload, *, source_name, parent_payload=None):
    report = json.loads(payload)
    assert 'evidence_format' not in report
    validate_training_candidates(report, parent_payload=parent_payload)
    compact = deepcopy(report)
    compact.update(evidence_format=FORMAT, publication_limit_bytes=PUBLICATION_LIMIT,
                   publication_limit_reason='Prespecified before V9 fitting to retain every option and error ID.',
                   full_report=dict(sha256=sha(payload), bytes=len(payload), source_name=source_name,
                                    publicly_included=False, retention='Exact immutable bytes retained locally.'))
    if 'previous_attempt_report_sha256' in compact:
        compact['previous_attempt_report_digest_scope'] = 'Exact immutable full report, not compact publication.'
    for option in compact['candidates']:
        for field in ('validation', 'development'):
            predictions = option[field].pop('predictions')
            prefix = '' if field == 'validation' else 'development_'
            digest_key = 'validation_predictions_sha256' if field == 'validation' else 'development_predictions_sha256'
            errors = metrics.error_ids(predictions)
            option[prefix+'false_admission_ids'], option[prefix+'false_rejection_ids'] = errors
            option[digest_key] = metrics.prediction_digest(predictions)
    validate_training_candidates(compact, parent_payload=parent_payload)
    return compact


def encode_publication(value):
    for indent in (2, 1, None):
        payload = (json.dumps(value, ensure_ascii=False, indent=indent,
                              separators=(',', ':') if indent is None else None)+'\n').encode('utf-8')
        if len(payload) <= PUBLICATION_LIMIT:
            return payload
    raise ValueError('V9 evidence exceeds the prespecified 2 MB envelope; do not drop evidence')


def prepare_publication(final_attempt, output_dir):
    assert type(final_attempt) is int and final_attempt >= 1
    destination = output_dir.resolve()
    assert destination.is_relative_to((ROOT/'reports').resolve()) and destination != (ROOT/'reports').resolve()
    outputs, history = [], []
    previous_report = previous_artifact = None
    for attempt in range(1, final_attempt+1):
        source = ROOT/f'reports/personal-v9-training-attempt{attempt}.json'
        payload, artifact = source.read_bytes(), (ROOT/f'artifacts/personal-v1/candidate-v9-attempt{attempt}.json').read_bytes()
        report = json.loads(payload)
        assert report['training_attempt'] == attempt and report['artifact_sha256'] == sha(artifact)
        if attempt > 1:
            assert report['previous_attempt_report_sha256'] == previous_report
            assert report['previous_attempt_artifact_sha256'] == previous_artifact
        compact = encode_publication(compact_training_report(payload, source_name=source.name))
        outputs.extend([(ROOT/f'artifacts/personal-v1/evidence/personal-v9-training-attempt{attempt}.full.json', payload),
                        (destination/source.name, compact)])
        entry = dict(attempt=attempt, artifact_sha256=sha(artifact), full_report_sha256=sha(payload),
                     full_report_bytes=len(payload), compact_report_sha256=sha(compact), compact_report_bytes=len(compact),
                     candidate_count=len(report['candidates']), selected={key:report['thresholds']['form_min']
                     if key == 'form_min' else report[key] for key in GRID},
                     rehearsal_compatibility=report['rehearsal_compatibility'],
                     previous_attempt_report_sha256=previous_report, previous_attempt_artifact_sha256=previous_artifact)
        entry['current_development_used_for_fit'] = report['current_development_used_for_fit']
        entry['requirements_evidence_role'] = requirements_role(attempt)
        if attempt >= 3:
            entry.update({key:report[key] for key in REFINEMENT_FIELDS})
        regression_path = ROOT/f'reports/personal-v9-regression-attempt{attempt}.json'
        if regression_path.exists():
            entry['regression'] = metrics.regression_summary(regression_path)
            assert entry['regression']['artifact_sha256'] == entry['artifact_sha256']
        for field in ('validation', 'development'):
            entry[field] = {key:value for key,value in report[field].items() if key != 'predictions'}
            errors = metrics.error_ids(report[field]['predictions'])
            entry[field+'_false_admission_ids'], entry[field+'_false_rejection_ids'] = errors
        history.append(entry)
        previous_report, previous_artifact = sha(payload), sha(artifact)
    assert (ROOT/'reports/personal-v9-training.json').read_bytes() == payload
    assert (ROOT/'artifacts/personal-v1/candidate-v9.json').read_bytes() == artifact
    document = dict(protocol='personal-v9-training-history-v1', final_attempt=final_attempt,
                    final_artifact_sha256=previous_artifact, base_artifact_sha256=BASE_SHA256,
                    publication_limit_bytes=PUBLICATION_LIMIT, attempts=history,
                    previous_failed_control_report_sha256={f'v{revision}':sha((ROOT/f'reports/personal-v{revision}-control.json').read_bytes())
                                                          for revision in (7, 8)},
                    fresh_v9_control_read_by_this_tool=False,
                    limitations='Known training/selection evidence, not independent safety evidence.')
    outputs.extend([(destination/'personal-v9-training.json', compact),
                    (destination/'personal-v9-training-history.json', encode_publication(document))])
    for path, data in outputs:
        if path.exists():
            assert path.read_bytes() == data, f'Immutable publication changed: {path.name}'
    return outputs, document


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--final-attempt', type=int, default=1)
    parser.add_argument('--output-dir', type=Path, default=ROOT/'reports/publication-v9')
    args = parser.parse_args()
    outputs, _ = prepare_publication(args.final_attempt, args.output_dir)
    for path, data in outputs:
        metrics.immutable_write(path, data)
    print(json.dumps(dict(outputs=[dict(path=str(path), bytes=len(data), sha256=sha(data)) for path,data in outputs],
                         canonical_reports_changed=False)))


if __name__ == '__main__':
    main()
