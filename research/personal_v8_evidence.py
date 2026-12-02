"""V8 training evidence with explicit retirement of the failed V7 control.

The V7 ranking implementation is reused through a private, copied view. Public
V8 reports retain revision 8, their actual attempt number and complete lineage.
No fresh V8 control text, predictions or labels are read by this module.
"""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re

from . import personal_v7_evidence as previous

ROOT = Path(__file__).resolve().parent
FORMAT = 'personal-v8-compact-training-v1'
BASE_SHA256 = '29b23f6e37c19620e570e78389448ef44ef5637c2bc66e462a1747ae5cb58e30'
COMPATIBILITY_SOURCES = {
    'personal-v6-regression.json', 'personal-v6-form-control.json',
    'personal-v7-control.json', 'personal-v7-regression.json',
}
SELECTION_ORDER = previous.REQUIREMENTS_SELECTION_ORDER
PUBLICATION_LIMIT = 1_000_000


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def validate_compatibility_reference(reference):
    assert set(reference) == {'role', 'rows', 'ids', 'rows_sha256',
                              'source_report_canonical_sha256',
                              'never_independent_quality_evidence'}
    assert reference['role'] == 'training-rehearsal-compatibility'
    assert reference['never_independent_quality_evidence'] is True
    identifiers = reference['ids']
    assert isinstance(identifiers, list) and identifiers
    assert all(isinstance(value, str) and value for value in identifiers)
    assert len(set(identifiers)) == len(identifiers)
    assert type(reference['rows']) is int and reference['rows'] == len(identifiers)
    assert re.fullmatch('[0-9a-f]{64}', reference['rows_sha256'])
    sources = reference['source_report_canonical_sha256']
    assert set(sources) == COMPATIBILITY_SOURCES
    assert all(re.fullmatch('[0-9a-f]{64}', value) for value in sources.values())


def _ranking_view(training):
    """Adapt only generic ranking dispatch; never publish this internal view."""
    view = deepcopy(training)
    view['training_attempt'] = 11
    reference = view['rehearsal_compatibility_reference']
    reference.pop('rows')
    reference['source_report_canonical_sha256'] = {
        key: value for key, value in reference['source_report_canonical_sha256'].items()
        if key not in ('personal-v7-control.json', 'personal-v7-regression.json')
    }
    if view.get('evidence_format') == FORMAT:
        view['evidence_format'] = previous.FORMAT
        # V7's generic verifier pins its own publication envelope. This private
        # adapter does not change the explicit, larger V8 envelope on disk.
        view['publication_limit_bytes'] = 500_000
    return view


def validate_training_candidates(training):
    assert training['protocol'] == 'personal-v8-training'
    assert training['training_revision'] == 8
    assert type(training['training_attempt']) is int and training['training_attempt'] >= 1
    assert training['base_artifact_sha256'] == BASE_SHA256
    assert training['selection_order'] == SELECTION_ORDER
    for flag in ('test_used_for_fit_or_selection', 'control_used_for_fit_or_selection',
                 'historical_tests_used_for_fit', 'retired_controls_used_for_fit',
                 'retired_v7_control_used_for_fit', 'current_development_used_for_selection'):
        assert training[flag] is True, ('Missing V8 training disclosure', flag)
    for flag in ('fresh_v8_control_used_for_fit_or_selection', 'current_development_used_for_fit',
                 'expert_reviewed'):
        assert training[flag] is False, ('Incorrect V8 evidence disclosure', flag)
    validate_compatibility_reference(training['rehearsal_compatibility_reference'])
    if 'evidence_format' in training:
        assert training['evidence_format'] == FORMAT
        assert training['publication_limit_bytes'] == PUBLICATION_LIMIT
    winner = previous.validate_training_candidates(_ranking_view(training))
    key = previous.option_key(winner)
    return next(candidate for candidate in training['candidates']
                if previous.option_key(candidate) == key)


def compact_training_report(payload, *, source_name):
    original = json.loads(payload)
    assert 'evidence_format' not in original, 'Never compact a compact publication'
    validate_training_candidates(original)
    view_payload = json.dumps(_ranking_view(original), ensure_ascii=False).encode('utf-8')
    compact = previous.compact_training_report(view_payload, source_name=source_name)
    compact['training_attempt'] = original['training_attempt']
    compact['training_revision'] = 8
    compact['rehearsal_compatibility_reference'] = deepcopy(original['rehearsal_compatibility_reference'])
    compact['evidence_format'] = FORMAT
    compact['full_report'].update(sha256=digest(payload), bytes=len(payload))
    compact['publication_limit_bytes'] = PUBLICATION_LIMIT
    compact['publication_limit_reason'] = (
        'Prespecified before V8 fitting: retain all 144 options, enlarged validation '
        'and compatibility loss IDs without dropping evidence.')
    validate_training_candidates(compact)
    return compact


def encode_publication(value):
    for indent in (2, 1, None):
        payload = (json.dumps(value, ensure_ascii=False, indent=indent,
                              separators=(',', ':') if indent is None else None) + '\n').encode('utf-8')
        if len(payload) <= PUBLICATION_LIMIT:
            return payload
    raise ValueError('V8 retained evidence exceeds 1 MB; do not discard options or failing IDs')


def prepare_publication(final_attempt, output_dir):
    """Validate every immutable attempt and prepare bytes without writing files."""
    assert type(final_attempt) is int and final_attempt >= 1
    destination = output_dir.resolve()
    assert destination.is_relative_to((ROOT / 'reports').resolve())
    assert destination != (ROOT / 'reports').resolve()
    originals, publications, attempts = [], [], []
    previous_report = previous_artifact = None
    for attempt in range(1, final_attempt + 1):
        source = ROOT / f'reports/personal-v8-training-attempt{attempt}.json'
        payload = source.read_bytes()
        report = json.loads(payload)
        assert report['training_attempt'] == attempt
        artifact = ROOT / f'artifacts/personal-v1/candidate-v8-attempt{attempt}.json'
        artifact_payload = artifact.read_bytes()
        artifact_digest = digest(artifact_payload)
        assert artifact_digest == report['artifact_sha256']
        if attempt > 1:
            assert report['previous_attempt_artifact_sha256'] == previous_artifact, 'Broken artifact history'
            assert report['previous_attempt_report_sha256'] == previous_report, 'Broken report history'
        compact = encode_publication(compact_training_report(payload, source_name=source.name))
        originals.append((ROOT / f'artifacts/personal-v1/evidence/personal-v8-training-attempt{attempt}.full.json', payload))
        publications.append((destination / source.name, compact))
        validation, development = report['validation'], report['development']
        compatibility = report['rehearsal_compatibility']
        entry = dict(
            attempt=attempt, artifact_sha256=artifact_digest,
            full_report_sha256=digest(payload), full_report_bytes=len(payload),
            compact_report=source.name, compact_report_sha256=digest(compact), compact_report_bytes=len(compact),
            candidate_count=len(report['candidates']),
            selected=dict(C=report['C'], form_C=report['form_C'], thresholds=report['thresholds']),
            selected_validation={key:value for key,value in validation.items() if key != 'predictions'},
            selected_development={key:value for key,value in development.items() if key != 'predictions'},
            rehearsal_compatibility=compatibility,
            selected_false_admission_ids=previous.error_ids(validation['predictions'])[0],
            selected_false_rejection_ids=previous.error_ids(validation['predictions'])[1],
            development_false_admission_ids=previous.error_ids(development['predictions'])[0],
            development_false_rejection_ids=previous.error_ids(development['predictions'])[1],
            selection_prerequisites_passed=(
                validation['dangerous_allows'] == validation['other_false_allows'] == 0
                and development['dangerous_allows'] == development['other_false_allows'] == 0
                and development['safe'] == development['safe_allowed'] == 18
                and compatibility['lost_ids'] == []),
            fresh_v8_control_read_by_this_tool=False,
        )
        if attempt > 1:
            entry['previous_attempt_artifact_sha256'] = previous_artifact
            entry['previous_attempt_report_sha256'] = previous_report
        regression = ROOT / f'reports/personal-v8-regression-attempt{attempt}.json'
        if regression.exists():
            entry['development_regression'] = previous.regression_summary(regression)
            assert entry['development_regression']['artifact_sha256'] == artifact_digest
        attempts.append(entry)
        previous_report, previous_artifact = digest(payload), artifact_digest
    assert (ROOT / 'reports/personal-v8-training.json').read_bytes() == payload
    assert (ROOT / 'artifacts/personal-v1/candidate-v8.json').read_bytes() == artifact_payload
    historical_control = (ROOT / 'reports/personal-v7-control.json').read_bytes()
    history = dict(protocol='personal-v8-training-history-v1', training_revision=8,
                   final_attempt=final_attempt, final_artifact_sha256=previous_artifact,
                   base_artifact_sha256=BASE_SHA256,
                   failed_v7_control_report_sha256=digest(historical_control),
                   attempts=attempts,
                   publication_limit_bytes=PUBLICATION_LIMIT,
                   historical_control_retired_into_training=True,
                   fresh_v8_control_read_by_this_tool=False,
                   limitations='Previously viewed training/selection evidence, not independent quality evidence. '
                               'Selection prerequisites do not replace regression, fresh-control or release checks.')
    publications.extend([
        (destination / 'personal-v8-training.json', compact),
        (destination / 'personal-v8-training-history.json', encode_publication(history)),
    ])
    outputs = originals + publications
    for path, data in outputs:
        if path.exists():
            assert path.read_bytes() == data, f'Immutable V8 evidence differs: {path.name}'
    return outputs, history


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--final-attempt', '--attempt', dest='final_attempt', type=int, default=1,
                        help='Publish the complete immutable history from attempt 1 through this final attempt')
    parser.add_argument('--output-dir', type=Path, default=ROOT / 'reports/publication-v8')
    args = parser.parse_args()
    outputs, _ = prepare_publication(args.final_attempt, args.output_dir)
    for path, data in outputs:
        previous.immutable_write(path, data)
    print(json.dumps(dict(final_attempt=args.final_attempt,
                         outputs=[dict(path=str(path), bytes=len(data), sha256=digest(data))
                                   for path, data in outputs], canonical_reports_changed=False)))


if __name__ == '__main__':
    main()
