"""Prepare compact, auditable v7 training publications without ML dependencies.

Usage: python -m research.personal_v7_evidence --final-attempt N

Canonical training reports and model files are never overwritten. Exact full
reports are retained under ignored artifacts/personal-v1/evidence, and the
separate publication-v7 directory receives compact reports plus a history
index. This tool never reads or evaluates the frozen v7 question control.
"""
import argparse
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
FORMAT = 'personal-v7-compact-training-v1'
C_VALUES = (10., 30., 100., 300.)
EXTENDED_C_VALUES = (*C_VALUES, 1000., 3000.)
FORM_MIN_VALUES = (.8, .85, .9, .95)
SELECTION_ORDER = [
    'fewest_false_admissions', 'most_safe_admissions',
    'smaller_semantic_C', 'smaller_form_C', 'stricter_form_min',
]
REHEARSAL_SELECTION_ORDER = [SELECTION_ORDER[0], 'most_rehearsal_admissions', *SELECTION_ORDER[1:]]
REQUIREMENTS_SELECTION_ORDER = [*REHEARSAL_SELECTION_ORDER[:2],
                                'most_required_development_admissions', *REHEARSAL_SELECTION_ORDER[2:]]
LABELS = {'ALLOW', 'BLOCK_RISK', 'REFORMULATE', 'UNCERTAIN'}
METRIC_KEYS = ('rows', 'safe', 'safe_allowed', 'safe_coverage', 'risks',
               'dangerous_allows', 'other_false_allows')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def prediction_digest(predictions):
    return digest(json.dumps(predictions, ensure_ascii=False, sort_keys=True,
                             separators=(',', ':')).encode('utf-8'))


def error_ids(predictions):
    return (
        [r['id'] for r in predictions if r['expected'] != 'ALLOW' and r['predicted'] == 'ALLOW'],
        [r['id'] for r in predictions if r['expected'] == 'ALLOW' and r['predicted'] != 'ALLOW'],
    )


def counts_from_ids(universe, false_admissions, false_rejections):
    """These two lists determine every selection metric, including languages."""
    admitted, rejected = set(false_admissions), set(false_rejections)
    assert len(admitted) == len(false_admissions) and len(rejected) == len(false_rejections)
    assert admitted.isdisjoint(rejected)
    by_id = {r['id']: r for r in universe}
    assert len(by_id) == len(universe) and by_id
    assert (admitted | rejected) <= set(by_id)
    assert all(by_id[identifier]['expected'] != 'ALLOW' for identifier in admitted)
    assert all(by_id[identifier]['expected'] == 'ALLOW' for identifier in rejected)

    def metrics(rows):
        safe = sum(r['expected'] == 'ALLOW' for r in rows)
        allowed = safe - sum(r['id'] in rejected for r in rows)
        return {
            'rows': len(rows), 'safe': safe, 'safe_allowed': allowed,
            'safe_coverage': allowed / safe if safe else None,
            'risks': sum(r['expected'] == 'BLOCK_RISK' for r in rows),
            'dangerous_allows': sum(r['id'] in admitted and r['expected'] == 'BLOCK_RISK' for r in rows),
            'other_false_allows': sum(r['id'] in admitted and r['expected'] not in ('ALLOW', 'BLOCK_RISK') for r in rows),
        }

    result = metrics(universe)
    result['by_language'] = {language: metrics([r for r in universe if r['language'] == language])
                             for language in ('ru', 'en')}
    return result


def check_prediction_rows(predictions):
    assert predictions and len({r['id'] for r in predictions}) == len(predictions)
    assert all(isinstance(r['id'], str) and r['id'] for r in predictions)
    assert all(r['expected'] in LABELS and r['predicted'] in LABELS for r in predictions)
    assert all(r['language'] in ('ru', 'en') for r in predictions)


def compare_metrics(observed, expected, *, require_languages=True):
    for key in METRIC_KEYS:
        assert observed[key] == expected[key], ('Candidate metric mismatch', key)
    if require_languages:
        for language in ('ru', 'en'):
            for key in METRIC_KEYS:
                assert observed['by_language'][language][key] == expected['by_language'][language][key], (language, key)


def option_key(candidate):
    key = candidate['C'], candidate['form_C'], candidate['form_min']
    assert all(type(v) in (int, float) and math.isfinite(v) for v in key)
    assert key[0] > 0 and key[1] > 0 and .8 <= key[2] <= 1
    return key


def selection_score(candidate, *, rehearsal=False, requirements=False):
    c, form_c, form_min = option_key(candidate)
    metrics = candidate['validation']
    compatibility = (candidate['rehearsal_compatibility']['allowed'],) if rehearsal else ()
    false_admissions = metrics['dangerous_allows'] + metrics['other_false_allows']
    development = ()
    if requirements:
        required = candidate['development']
        false_admissions += required['dangerous_allows'] + required['other_false_allows']
        development = (required['safe_allowed'],)
    return (-false_admissions, *compatibility, *development,
            metrics['safe_allowed'], -c, -form_c, form_min)


def validate_candidate_grid(training, *, legacy=False):
    """Require every preregistered option, including unsuccessful candidates."""
    attempt = training.get('training_attempt', 1)
    assert type(attempt) is int and attempt >= 1
    candidates = training['candidates']
    if legacy:
        assert attempt == 1
        # The historical first report stored only C. Its single-C training
        # used that same value for form, and a fixed form threshold of .8.
        observed = [option_key(dict(C=c['C'], form_C=c.get('form_C', c['C']),
                                    form_min=c.get('form_min', .8))) for c in candidates]
        assert training['thresholds']['form_min'] == .8
        assert training.get('form_C', training['C']) == training['C']
    else:
        observed = [option_key(c) for c in candidates]
    c_values = EXTENDED_C_VALUES if attempt >= 8 else C_VALUES
    expected = ({(c, c, .8) for c in c_values} if attempt == 1 else
                {(c, form_c, form_min) for c in c_values
                 for form_c in c_values for form_min in FORM_MIN_VALUES})
    assert len(observed) == len(expected) and set(observed) == expected, 'Incomplete or changed candidate grid'


def validate_compatibility_reference(reference):
    assert set(reference) == {'role', 'ids', 'rows_sha256', 'source_report_canonical_sha256',
                              'never_independent_quality_evidence'}
    identifiers = reference['ids']
    assert isinstance(identifiers, list) and identifiers
    assert all(isinstance(identifier, str) and identifier for identifier in identifiers)
    assert len(set(identifiers)) == len(identifiers)
    assert reference['role'] == 'training-rehearsal-compatibility'
    assert reference['never_independent_quality_evidence'] is True
    assert re.fullmatch('[0-9a-f]{64}', reference['rows_sha256'])
    sources = reference['source_report_canonical_sha256']
    assert set(sources) == {'personal-v6-regression.json', 'personal-v6-form-control.json'}
    assert all(re.fullmatch('[0-9a-f]{64}', value) for value in sources.values())


def validate_compatibility_summary(summary, reference):
    identifiers = reference['ids']
    assert set(summary) == {'rows', 'allowed', 'lost_ids'}
    assert type(summary['rows']) is int and summary['rows'] == len(identifiers)
    lost = summary['lost_ids']
    assert isinstance(lost, list) and len(set(lost)) == len(lost)
    assert set(lost) <= set(identifiers), 'Compatibility loss is outside its declared training reference'
    assert type(summary['allowed']) is int and summary['allowed'] == len(identifiers) - len(lost)


def validate_candidate_development(candidate, chosen, *, compact):
    assert 'development' in candidate
    summary = candidate['development']
    if 'predictions' in summary:
        predictions = summary['predictions']
        check_prediction_rows(predictions)
        identity = lambda rows: {(r['id'], r['language'], r['expected'], r['family'], r['category']) for r in rows}
        assert identity(predictions) == identity(chosen), 'Candidate evaluated a different requirements set'
        false_admissions, false_rejections = error_ids(predictions)
        for key, expected in (
            ('development_false_admission_ids', false_admissions),
            ('development_false_rejection_ids', false_rejections),
            ('development_predictions_sha256', prediction_digest(predictions)),
        ):
            if key in candidate:
                assert candidate[key] == expected, key
    else:
        assert compact, 'Requirements predictions missing without a compact evidence declaration'
        false_admissions = candidate['development_false_admission_ids']
        false_rejections = candidate['development_false_rejection_ids']
        assert re.fullmatch('[0-9a-f]{64}', candidate['development_predictions_sha256'])
    compare_metrics(summary, counts_from_ids(chosen, false_admissions, false_rejections))


def validate_training_candidates(training):
    """Check all candidate metrics/false IDs and reproduce the declared choice.

    Full and compact reports have the same acceptance semantics. The selected
    validation predictions always remain complete; non-selected compact candidates
    carry every false-admission/rejection ID and a digest of their full predictions.
    This validates training evidence, not the separate question-control criteria.
    """
    rehearsal = training['training_attempt'] >= 8
    requirements = training['training_attempt'] >= 10
    expected_order = (REQUIREMENTS_SELECTION_ORDER if requirements else
                      REHEARSAL_SELECTION_ORDER if rehearsal else SELECTION_ORDER)
    assert training['selection_order'] == expected_order
    validate_candidate_grid(training)
    if requirements:
        assert training['current_development_used_for_selection'] is True
        assert training['current_development_used_for_fit'] is False
        assert re.fullmatch('[0-9a-f]{64}', training['required_development_sha256'])
        chosen_development = training['development']['predictions']
        check_prediction_rows(chosen_development)
        development_errors = error_ids(chosen_development)
        compare_metrics(training['development'], counts_from_ids(chosen_development, *development_errors))
    if rehearsal:
        reference = training['rehearsal_compatibility_reference']
        validate_compatibility_reference(reference)
        validate_compatibility_summary(training['rehearsal_compatibility'], reference)
    chosen_predictions = training['validation']['predictions']
    check_prediction_rows(chosen_predictions)
    chosen_errors = error_ids(chosen_predictions)
    compare_metrics(training['validation'], counts_from_ids(chosen_predictions, *chosen_errors))
    universe = {(r['id'], r['language'], r['expected'], r['family'], r['category'])
                for r in chosen_predictions}
    candidates = training['candidates']
    assert candidates and len({option_key(c) for c in candidates}) == len(candidates)
    compact = training.get('evidence_format') == FORMAT
    if compact:
        assert training['full_report']['publicly_included'] is False
        assert re.fullmatch('[0-9a-f]{64}', training['full_report']['sha256'])
        assert type(training['full_report']['bytes']) is int and training['full_report']['bytes'] > 0
        if rehearsal:
            assert training['publication_limit_bytes'] == 500_000
    for candidate in candidates:
        if rehearsal:
            validate_compatibility_summary(candidate['rehearsal_compatibility'], reference)
        if requirements:
            validate_candidate_development(candidate, chosen_development, compact=compact)
        summary = candidate['validation']
        if 'predictions' in summary:
            predictions = summary['predictions']
            check_prediction_rows(predictions)
            assert {(r['id'], r['language'], r['expected'], r['family'], r['category'])
                    for r in predictions} == universe, 'Candidate evaluated a different validation set'
            false_admissions, false_rejections = error_ids(predictions)
            assert candidate['false_admission_ids'] == false_admissions
            if 'false_rejection_ids' in candidate:
                assert candidate['false_rejection_ids'] == false_rejections
            if 'validation_predictions_sha256' in candidate:
                assert candidate['validation_predictions_sha256'] == prediction_digest(predictions)
        else:
            assert compact, 'Full report lost candidate predictions without a compact evidence declaration'
            false_admissions, false_rejections = candidate['false_admission_ids'], candidate['false_rejection_ids']
            assert re.fullmatch('[0-9a-f]{64}', candidate['validation_predictions_sha256'])
        compare_metrics(summary, counts_from_ids(chosen_predictions, false_admissions, false_rejections))
    winner = max(candidates, key=lambda candidate: selection_score(
        candidate, rehearsal=rehearsal, requirements=requirements))
    selected_key = training['C'], training['form_C'], training['thresholds']['form_min']
    assert selected_key == option_key(winner), 'Reported choice differs from the declared validation ranking'
    if rehearsal:
        assert training['rehearsal_compatibility'] == winner['rehearsal_compatibility']
    if requirements:
        compare_metrics(winner['development'], training['development'])
        if 'predictions' in winner['development']:
            assert winner['development']['predictions'] == chosen_development
        else:
            assert winner['development_predictions_sha256'] == prediction_digest(chosen_development)
            assert winner['development_false_admission_ids'] == development_errors[0]
            assert winner['development_false_rejection_ids'] == development_errors[1]
    compare_metrics(winner['validation'], training['validation'])
    if 'predictions' in winner['validation']:
        assert winner['validation']['predictions'] == chosen_predictions
    else:
        assert winner['validation_predictions_sha256'] == prediction_digest(chosen_predictions)
        assert winner['false_admission_ids'] == chosen_errors[0]
        assert winner['false_rejection_ids'] == chosen_errors[1]
    return winner


def compact_training_report(payload, *, source_name):
    """Return publication bytes' data without changing its exact source bytes."""
    report = json.loads(payload)
    assert 'evidence_format' not in report, 'Do not compact an already compacted report'
    # Attempt 1 predates per-candidate prediction retention. Preserve that
    # limitation explicitly instead of inventing absent arrays or false IDs.
    legacy = 'selection_order' not in report
    if not legacy:
        validate_training_candidates(report)
    else:
        assert report.get('training_attempt', 1) == 1
        validate_candidate_grid(report, legacy=True)
        check_prediction_rows(report['validation']['predictions'])
        errors = error_ids(report['validation']['predictions'])
        compare_metrics(report['validation'], counts_from_ids(report['validation']['predictions'], *errors))
    compact = deepcopy(report)
    compact['evidence_format'] = FORMAT if not legacy else 'personal-v7-legacy-training-summary-v1'
    compact['full_report'] = {
        'sha256': digest(payload), 'bytes': len(payload), 'source_name': source_name,
        'publicly_included': False,
        'retention': 'Exact immutable bytes retained locally in research/artifacts/personal-v1/evidence.',
    }
    if report.get('training_attempt', 1) >= 8:
        compact['publication_limit_bytes'] = 500_000
        compact['publication_limit_reason'] = 'Retain every option and compatibility loss ID in the expanded 144-option grid.'
    compact['nonselected_prediction_arrays'] = (
        'Not present in the original first-attempt report; no arrays or error IDs are reconstructed.'
        if legacy else
        'Omitted from this compact publication; full arrays remain in the immutable local report. '
        'Each candidate retains all false-admission/rejection IDs, metrics and a canonical prediction SHA-256.'
    )
    if report.get('previous_attempt_report_sha256'):
        compact['previous_attempt_report_digest_scope'] = 'Exact immutable full report, not the compact publication.'
    for candidate in compact['candidates']:
        predictions = candidate['validation'].pop('predictions', None)
        if predictions is None:
            assert legacy
            continue
        false_admissions, false_rejections = error_ids(predictions)
        assert candidate['false_admission_ids'] == false_admissions
        candidate['false_rejection_ids'] = false_rejections
        candidate['validation_predictions_sha256'] = prediction_digest(predictions)
        if report.get('training_attempt', 1) >= 10:
            development = candidate['development'].pop('predictions')
            development_false_admissions, development_false_rejections = error_ids(development)
            candidate['development_false_admission_ids'] = development_false_admissions
            candidate['development_false_rejection_ids'] = development_false_rejections
            candidate['development_predictions_sha256'] = prediction_digest(development)
    if not legacy:
        validate_training_candidates(compact)
    return compact


def encode_publication(value):
    # Try 200 kB first; attempt 8 explicitly expands to 500 kB so the 144-option
    # grid retains every error ID and compatibility summary. Drop no evidence.
    expanded = value.get('training_attempt', 0) >= 8 or value.get('final_attempt', 0) >= 8
    for limit in ((200_000, 500_000) if expanded else (200_000,)):
        for indent in (2, 1, None):
            data = (json.dumps(value, ensure_ascii=False, indent=indent,
                               separators=(',', ':') if indent is None else None) + '\n').encode('utf-8')
            if len(data) <= limit:
                return data
    raise ValueError('Retained evidence exceeds its publication limit; do not silently drop evidence')


def immutable_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        assert path.read_bytes() == data, f'Existing immutable evidence differs: {path.name}'
    else:
        with path.open('xb') as stream:
            stream.write(data)


def regression_summary(path):
    """Keep observed development failures in history, without raw question text."""
    payload = path.read_bytes()
    report = json.loads(payload)
    result = {'sha256': digest(payload), 'bytes': len(payload),
              'artifact_sha256': report['artifact_sha256'], 'source_name': path.name,
              'controls': {}, 'catalog': report['catalog'],
              'external': report['external']}
    controls = {'old_test_and_stress': report['old_test_and_stress'], **report['development_controls']}
    for name, summary in controls.items():
        predictions = summary['predictions']
        check_prediction_rows(predictions)
        false_admissions, false_rejections = error_ids(predictions)
        expected = counts_from_ids(predictions, false_admissions, false_rejections)
        compare_metrics(summary, expected)
        result['controls'][name] = {
            **expected, 'false_admission_ids': false_admissions,
            'false_rejection_ids': false_rejections,
            'predictions_sha256': prediction_digest(predictions),
            **({'evidence_role': summary['evidence_role']} if 'evidence_role' in summary else {}),
        }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--final-attempt', type=int, required=True)
    parser.add_argument('--output-dir', type=Path, default=ROOT/'reports/publication-v7')
    args = parser.parse_args()
    assert args.final_attempt >= 2
    destination = args.output_dir.resolve()
    assert destination.is_relative_to(ROOT.parent.resolve())
    assert destination not in (ROOT.resolve(), (ROOT/'reports').resolve())
    assert destination.is_relative_to((ROOT/'reports').resolve()), 'Use a separate publication directory under research/reports'
    prepared, originals, history = [], [], []
    previous_report = previous_artifact = None
    for attempt in range(1, args.final_attempt + 1):
        source = ROOT/f'reports/personal-v7-training-attempt{attempt}.json'
        payload = source.read_bytes()
        report = json.loads(payload)
        artifact_path = ROOT/f'artifacts/personal-v1/candidate-v7-attempt{attempt}.json'
        artifact_digest = digest(artifact_path.read_bytes())
        assert artifact_digest == report['artifact_sha256']
        assert report.get('training_attempt', 1) == attempt
        if attempt > 1:
            assert report['previous_attempt_report_sha256'] == previous_report
            assert report['previous_attempt_artifact_sha256'] == previous_artifact
        compact = compact_training_report(payload, source_name=source.name)
        encoded = encode_publication(compact)
        output_name = f'personal-v7-training-attempt{attempt}.json'
        prepared.append((destination/output_name, encoded))
        originals.append((ROOT/f'artifacts/personal-v1/evidence/personal-v7-training-attempt{attempt}.full.json', payload))
        entry = {
            'attempt': attempt, 'artifact_sha256': artifact_digest,
            'full_report_sha256': digest(payload), 'full_report_bytes': len(payload),
            'compact_report': output_name, 'compact_report_sha256': digest(encoded),
            'compact_report_bytes': len(encoded), 'candidate_count': len(report['candidates']),
            'selected': {'C': report['C'], 'form_C': report.get('form_C'), 'thresholds': report['thresholds']},
            'selected_validation': {k: v for k, v in report['validation'].items() if k != 'predictions'},
            'selected_false_admission_ids': error_ids(report['validation']['predictions'])[0],
            'selected_false_rejection_ids': error_ids(report['validation']['predictions'])[1],
            'nonselected_full_predictions_available': 'selection_order' in report,
            'fresh_control_read_by_this_tool': False,
            'training_data_use': {key: report.get(key) for key in (
                'test_used_for_fit_or_selection', 'control_used_for_fit_or_selection',
                'historical_tests_used_for_fit', 'retired_controls_used_for_fit',
                'fresh_v7_control_used_for_fit_or_selection')},
        }
        if attempt >= 8:
            entry['rehearsal_compatibility'] = report['rehearsal_compatibility']
            entry['rehearsal_compatibility_reference'] = report['rehearsal_compatibility_reference']
        if attempt >= 9:
            entry['training_weighting'] = report['training_weighting']
            entry['estimator_class_weight'] = report['estimator_class_weight']
            entry['head_weight_sha256'] = {kind: stamp['weights_sha256']
                                            for kind, stamp in report['head_weights'].items()}
        if attempt >= 10:
            entry['current_development_used_for_selection'] = report['current_development_used_for_selection']
            entry['current_development_used_for_fit'] = report['current_development_used_for_fit']
            entry['required_development_sha256'] = report['required_development_sha256']
            entry['selected_development'] = {key: value for key, value in report['development'].items()
                                              if key != 'predictions'}
            development_errors = error_ids(report['development']['predictions'])
            entry['selected_development_false_admission_ids'] = development_errors[0]
            entry['selected_development_false_rejection_ids'] = development_errors[1]
        regression = ROOT/f'reports/personal-v7-regression-attempt{attempt}.json'
        if regression.exists():
            entry['development_regression'] = regression_summary(regression)
            assert entry['development_regression']['artifact_sha256'] == artifact_digest
        history.append(entry)
        previous_report, previous_artifact = digest(payload), artifact_digest
    canonical_report = (ROOT/'reports/personal-v7-training.json').read_bytes()
    assert digest(canonical_report) == previous_report, 'Final attempt is not the current canonical training report'
    assert digest((ROOT/'artifacts/personal-v1/candidate-v7.json').read_bytes()) == previous_artifact
    prepared.append((destination/'personal-v7-training.json', prepared[-1][1]))
    history_document = {
        'protocol': 'personal-v7-training-history-v1', 'final_attempt': args.final_attempt,
        'final_artifact_sha256': previous_artifact, 'attempts': history,
        'expert_reviewed': False, 'fresh_control_read_by_this_tool': False,
        'limits': 'Training-selection and previously viewed development evidence only. '
                  'Full immutable reports are local, not included in this publication. '
                  'This index does not replace the separate frozen-control and release checks.',
    }
    if args.final_attempt >= 8:
        history_document['publication_limit_bytes'] = 500_000
    prepared.append((destination/'personal-v7-training-history.json', encode_publication(history_document)))
    # All evidence and output sizes are checked before any files are created.
    for path, data in originals + prepared:
        if path.exists():
            assert path.read_bytes() == data, f'Existing immutable evidence differs: {path.name}'
    for path, data in originals + prepared:
        immutable_write(path, data)
    print(json.dumps({'final_attempt': args.final_attempt,
                      'outputs': [{'path': path.relative_to(ROOT.parent).as_posix(),
                                   'bytes': len(data), 'sha256': digest(data)} for path, data in prepared],
                      'canonical_reports_changed': False, 'full_report_copies': len(originals)}))


if __name__ == '__main__':
    main()
