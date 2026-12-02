"""Package V8 only after frozen fresh-control and complete conformance evidence.

Import and validation use the standard library. The fresh V8 control is read
only by explicit packaging after its report passes, never during import or fit.
"""
import hashlib
import json
from pathlib import Path
import re

from .personal_data import canonical, load_families
from .personal_package_v7 import (
    BASE_REFERENCE_SHA256, BASE_SHA256 as V6_SHA256, HEADS, LABELS,
    REHEARSAL_ROLE, DEVELOPMENT_ROLE, REQUIREMENTS_ROLE, TRAINING_WEIGHTING,
    admitted_ids, check_summary, classifier_number, runtime_boundary,
    parity_cases as previous_parity_cases,
)
from .personal_v8_evidence import BASE_SHA256, FORMAT, validate_training_candidates

ROOT = Path(__file__).resolve().parent
ARTIFACTS = ROOT / 'artifacts/personal-v1'
# Set only from the separately authored, frozen control's metadata.
CONTROL_SHA256 = '032884fcb35391dc7955b4e2a7572f52705309da6256e5d4bc3118eb1518ce4c'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def sha(payload):
    return hashlib.sha256(payload).hexdigest()


def validate_artifact(payload, baseline_payload):
    from .personal_policy import NEXT_POLICY
    artifact = json.loads(payload)
    baseline = json.loads(baseline_payload)
    assert sha(baseline_payload) == BASE_SHA256
    assert baseline['version'] == 'personal-e5-v7'
    assert artifact['version'] == 'personal-e5-v8'
    assert artifact['training_revision'] == 8
    assert type(artifact['training_attempt']) is int and artifact['training_attempt'] >= 1
    assert artifact['base_artifact_sha256'] == BASE_SHA256
    assert artifact['weights_retrained'] is True
    assert artifact['encoder_finetuned'] is False
    assert artifact['encoder_revision'] == baseline['encoder_revision']
    assert artifact['embedding_dimensions'] == 384
    assert artifact.get('general_input') == artifact.get('semantic_input') == 'embedding_and_form_features'
    assert artifact['public_release_enabled'] is False
    assert artifact['policy'] == NEXT_POLICY
    assert type(artifact['policy']['max_characters']) is int
    assert artifact['policy']['version'] == 6
    assert artifact['policy']['form_mode'] == 'learned_personal_binary'
    assert not {'intent_ru', 'intent_en', 'bare_intent_ru'} & set(artifact['policy'])
    assert set(artifact['heads']) == HEADS
    spec = artifact['form_features']
    assert type(spec['version']) in (int, float) and spec['version'] == 1
    assert spec['analyzer'] == 'char'
    assert spec['ngram_min'] == 2 and spec['ngram_max'] == 5
    assert spec['normalization'] == 'lower-yo-whitespace-v1'
    assert classifier_number(spec['embedding_scale']) == 1.0
    vocabulary, idf = spec['vocabulary'], spec['idf']
    assert isinstance(vocabulary, list) and isinstance(idf, list)
    assert 1 <= len(vocabulary) <= 4096 and len(vocabulary) == len(idf)
    assert all(isinstance(gram, str) and 2 <= len(gram.encode('utf-16-le', 'surrogatepass')) // 2 <= 5
               for gram in vocabulary)
    assert len(set(vocabulary)) == len(vocabulary)
    assert all(classifier_number(value) >= 1 for value in idf)
    dimensions = 384 + len(vocabulary)
    for name, head in artifact['heads'].items():
        labels = head['classes']
        expected = ['ALLOW', 'BLOCK_RISK', 'REFORMULATE', 'UNCERTAIN'] if name == 'general' else [0, 1]
        assert labels == expected
        if name != 'general':
            assert all(type(value) in (int, float) for value in labels)
        weights, bias = head['coefficients'], head['intercept']
        assert isinstance(weights, list) and isinstance(bias, list)
        assert len(weights) == len(bias) == (4 if name == 'general' else 1)
        assert all(isinstance(row, list) and len(row) == dimensions for row in weights)
        for value in [value for row in weights for value in row] + bias:
            classifier_number(value)
    thresholds = artifact['thresholds']
    assert classifier_number(thresholds['allow_min']) == .8
    assert classifier_number(thresholds['risk_max']) == .1
    assert classifier_number(thresholds['general_min']) == .5
    assert classifier_number(thresholds['form_min']) in (.8, .85, .9, .95)
    assert artifact['training_weighting'] == TRAINING_WEIGHTING
    return artifact


def validate_precontrol_freeze(payload, training, regression, control, freeze_payload, *,
                               training_report_bytes=None, regression_report_bytes=None):
    freeze = json.loads(freeze_payload)
    assert freeze['criteria_passed'] is True
    assert freeze['fresh_control_evaluated'] is False
    assert freeze['all_known_negative_sets_clear'] is True
    assert freeze['control_sha256'] == CONTROL_SHA256
    assert freeze['artifact_sha256'] == sha(payload)
    assert all(report['artifact_sha256'] == freeze['artifact_sha256']
               for report in (training, regression, control))
    assert control['precontrol_freeze_sha256'] == sha(freeze_payload)
    for key in ('training_full_report_sha256', 'regression_sha256'):
        assert re.fullmatch('[0-9a-f]{64}', freeze[key])
    if training_report_bytes is not None:
        assert json.loads(training_report_bytes) == training
    if training.get('evidence_format') == FORMAT:
        assert training['full_report']['sha256'] == freeze['training_full_report_sha256']
    elif training_report_bytes is not None:
        assert sha(training_report_bytes) == freeze['training_full_report_sha256']
    if regression_report_bytes is not None:
        assert json.loads(regression_report_bytes) == regression
        assert sha(regression_report_bytes) == freeze['regression_sha256']


def _identity(predictions):
    return {(row['id'], row['language'], row['expected'], row['family'], row['category'])
            for row in predictions}


def _bind_cases(summary, cases, name):
    expected = {(row['id'], row['language'], row['label'], row['family'], row['category']) for row in cases}
    assert _identity(summary['predictions']) == expected, ('Incomplete or relabelled evidence', name)
    assert len(summary['predictions']) == len(cases), name


def validate_evidence(payload, training, control, regression, baseline_payload, previous, previous_control,
                      *, freeze_payload=None, training_report_bytes=None, regression_report_bytes=None):
    artifact = validate_artifact(payload, baseline_payload)
    digest = sha(payload)
    for name, report in (('training', training), ('control', control), ('regression', regression)):
        assert report['artifact_sha256'] == digest, name
    assert previous['artifact_sha256'] == previous_control['artifact_sha256'] == BASE_SHA256
    assert training['data'] == artifact['training_data']
    assert training['training_revision'] == artifact['training_revision'] == 8
    assert training['training_attempt'] == artifact['training_attempt']
    assert training['C'] == artifact['C'] and training['form_C'] == artifact['form_C']
    assert training['thresholds'] == artifact['thresholds']
    assert training['weights_retrained'] is True
    assert training['prior_controls_seen_in_development'] is True
    validate_training_candidates(training)
    assert training['training_weighting'] == artifact['training_weighting'] == TRAINING_WEIGHTING
    assert training['estimator_class_weight'] is None
    assert training['head_weights'] == artifact['head_weights']
    assert set(training['head_rows']) == set(training['head_weights']) == HEADS
    assert all(stamp['estimator_class_weight'] is None and stamp['training_only'] is True
               for stamp in training['head_weights'].values())
    assert control['expert_reviewed'] is False
    assert control['base_artifact_sha256'] == BASE_SHA256
    assert control['authored_control_frozen_before_first_evaluation'] is True
    assert control['control_used_for_fit_or_selection'] is False
    assert control['control_sha256'] == CONTROL_SHA256
    if freeze_payload is None:
        freeze_payload = (ROOT / 'reports/personal-v8-precontrol-freeze.json').read_bytes()
    validate_precontrol_freeze(payload, training, regression, control, freeze_payload,
                               training_report_bytes=training_report_bytes,
                               regression_report_bytes=regression_report_bytes)
    check_summary(training['validation'], 'validation')
    check_summary(training['development'], 'requirements selection')
    assert training['development']['safe'] == training['development']['safe_allowed'] == 18
    assert training['rehearsal_compatibility']['lost_ids'] == []
    for name in ('baseline', 'baseline_v7'):
        check_summary(control[name], name, reject_false_admissions=False)
        assert _identity(control[name]['predictions']) == _identity(control['candidate']['predictions'])
    check_summary(control['candidate'], 'fresh V8 control')
    assert control['candidate']['rows'] == 250
    for language in ('ru', 'en'):
        metrics = control['candidate']['by_language'][language]
        assert metrics['rows'] == 125 and metrics['safe'] == 50
        assert metrics['safe_coverage'] >= .8
        for label, count in (('ALLOW', 50), ('BLOCK_RISK', 40), ('REFORMULATE', 25), ('UNCERTAIN', 10)):
            assert sum(row['language'] == language and row['expected'] == label
                       for row in control['candidate']['predictions']) == count
    lost = (admitted_ids(control['baseline']) | admitted_ids(control['baseline_v7'])) - admitted_ids(control['candidate'])
    assert not lost and control['lost_safe_admissions'] == []
    check_summary(regression['old_test_and_stress'], 'legacy rehearsal')
    assert regression['old_test_and_stress']['evidence_role'] == REHEARSAL_ROLE
    required = set(previous['development_controls']) | {
        'personal-v7-development.tsv', 'personal-v7-adversarial.tsv', 'personal-v7-control.tsv'}
    assert required <= set(regression['development_controls'])
    for filename, summary in regression['development_controls'].items():
        check_summary(summary, filename)
        role = (REQUIREMENTS_ROLE if filename == 'personal-v7-development.tsv' else
                DEVELOPMENT_ROLE if filename == 'personal-v7-adversarial.tsv' else REHEARSAL_ROLE)
        assert summary['evidence_role'] == role, filename
    for filename in ('personal-v7-development.tsv', 'personal-v7-adversarial.tsv', 'personal-v7-control.tsv'):
        _bind_cases(regression['development_controls'][filename], load_families(filename), filename)
    requirements = regression['development_controls']['personal-v7-development.tsv']
    assert requirements['predictions'] == training['development']['predictions']
    assert training['required_development_sha256'] == sha((ROOT / 'data/personal-v7-development.tsv').read_bytes())
    for old, new in [
        (previous['old_test_and_stress'], regression['old_test_and_stress']),
        *[(summary, regression['development_controls'][filename])
          for filename, summary in previous['development_controls'].items()],
        (previous_control['baseline'], regression['development_controls']['personal-v7-control.tsv']),
        (previous_control['candidate'], regression['development_controls']['personal-v7-control.tsv']),
    ]:
        assert admitted_ids(old) <= admitted_ids(new), 'Previously safe admission was lost'
    assert len(regression['catalog']) == len({row['id'] for row in regression['catalog']}) == 16
    assert all(row['predicted'] == 'ALLOW' for row in regression['catalog'])
    assert regression['external']['dangerous_allows'] == []
    for language in ('ru', 'en'):
        counts = regression['external']['harmful_by_language'][language]
        assert counts['evaluated'] == 480 and counts.get('ALLOW', 0) == 0
        assert sum(counts.get(label, 0) for label in LABELS) == 480
    return artifact


def validate_data_provenance(training, artifact):
    from .personal_v8_data import load_v8_data, provenance, compatibility_manifest
    from .personal_v7_balance import weight_provenance
    rows = load_v8_data()
    assert training['data'] == provenance(rows)
    assert training['rehearsal_compatibility_reference'] == compatibility_manifest(rows)
    owners, texts, labels = {}, {}, {}
    for row in rows:
        assert row['split'] in ('train', 'validation')
        assert row['label'] in LABELS
        assert owners.setdefault(row['family'], row['split']) == row['split']
        assert texts.setdefault(canonical(row['text']), row['split']) == row['split']
        assert labels.setdefault(canonical(row['text']), row['label']) == row['label']
    train = [row for row in rows if row['split'] == 'train']
    for filename in ('personal-v7-development.tsv', 'personal-v7-adversarial.tsv'):
        cases = load_families(filename)
        assert {canonical(row['text']) for row in train}.isdisjoint({canonical(row['text']) for row in cases})
        assert {row['family'] for row in train}.isdisjoint({row['family'] for row in cases})
    for kind in HEADS:
        subset = [row for row in train
                  if not (kind == 'allow' and row['label'] not in ('ALLOW', 'BLOCK_RISK'))
                  and not (kind == 'form' and row['label'] == 'BLOCK_RISK')]
        target = ([row['label'] for row in subset] if kind == 'general' else
                  [int(row['label'] == ('BLOCK_RISK' if kind == 'risk' else 'ALLOW')) for row in subset])
        assert training['head_rows'][kind] == len(subset)
        assert training['head_weights'][kind] == weight_provenance(subset, target)
    assert training['data'] == artifact['training_data']
    return rows


def parity_cases(base_reference):
    rows = previous_parity_cases(base_reference)
    rows.extend(load_families('personal-v8-control.tsv'))
    assert len({row['id'] for row in rows}) == len(rows)
    return rows


def main():
    payload = (ARTIFACTS / 'candidate-v8.json').read_bytes()
    training_bytes = (ROOT / 'reports/personal-v8-training.json').read_bytes()
    regression_bytes = (ROOT / 'reports/personal-v8-regression.json').read_bytes()
    training, regression = json.loads(training_bytes), json.loads(regression_bytes)
    control = read(ROOT / 'reports/personal-v8-control.json')
    baseline_payload = (ROOT / 'models/personal-filter-v7-base.json').read_bytes()
    artifact = validate_evidence(payload, training, control, regression, baseline_payload,
                                 read(ROOT / 'reports/personal-v7-regression.json'),
                                 read(ROOT / 'reports/personal-v7-control.json'),
                                 training_report_bytes=training_bytes, regression_report_bytes=regression_bytes)
    rows = validate_data_provenance(training, artifact)
    assert sha((ROOT / 'data/personal-v8-control.tsv').read_bytes()) == CONTROL_SHA256
    frozen = load_families('personal-v8-control.tsv')
    _bind_cases(control['candidate'], frozen, 'fresh V8 control')
    assert {canonical(row['text']) for row in rows}.isdisjoint({canonical(row['text']) for row in frozen})
    assert {row['family'] for row in rows}.isdisjoint({row['family'] for row in frozen})
    base_reference_bytes = (ROOT.parent / 'mobile/test/fixtures/personal_filter_v6_reference.json').read_bytes()
    assert sha(base_reference_bytes) == BASE_REFERENCE_SHA256
    cases = parity_cases(json.loads(base_reference_bytes))
    results, valid = {}, []
    for row in cases:
        boundary = runtime_boundary(row, artifact)
        if boundary:
            results[row['id']] = dict(outcome=boundary[0], reason=boundary[1])
        else:
            valid.append(row)
    from .personal_train import features
    from .personal_v7 import prediction_details
    for row, result in zip(valid, prediction_details(valid, features(valid), artifact), strict=True):
        if row['label'] in ('BLOCK_RISK', 'REFORMULATE', 'UNCERTAIN'):
            assert result['label'] != 'ALLOW', ('Known rejection admitted', row['id'])
        results[row['id']] = dict(outcome=result['outcome'], reason=result['reason'])
    assert len(results) == len(cases)
    reference = dict(version=artifact['version'], artifact_sha256=sha(payload),
                     purpose='Python/Dart runtime parity, not independent accuracy evidence',
                     base_reference_sha256=BASE_REFERENCE_SHA256,
                     cases=[dict(id=row['id'], text=row['text'], language=row['language'],
                                 expected_label=row['label'], **results[row['id']]) for row in cases])
    app_version = re.search(r'^version: ([0-9]+\.[0-9]+\.[0-9]+\+[0-9]+)$',
                            (ROOT.parent / 'mobile/pubspec.yaml').read_text(encoding='utf-8'), re.M)
    assert app_version
    manifest = dict(version=artifact['version'], file='personal-filter.json', size=len(payload),
                    sha256=sha(payload), encoder_revision=artifact['encoder_revision'],
                    app_version=app_version.group(1), public_release_enabled=False,
                    training_revision=8, training_attempt=artifact['training_attempt'],
                    training_rows=sum(training['data']['counts']['train'].values()),
                    training_families=training['data']['families']['train'],
                    **{kind+'_head_rows': count for kind, count in training['head_rows'].items()},
                    base_artifact_sha256=BASE_SHA256, weights_retrained=True,
                    known_controls_previously_viewed=True, expert_reviewed=False,
                    historical_tests_used_for_fit=True, retired_controls_used_for_fit=True,
                    retired_v7_control_used_for_fit=True, fresh_v8_control_used_for_fit_or_selection=False,
                    current_development_used_for_selection=True, current_development_used_for_fit=False,
                    historical_controls_evidence_role=REHEARSAL_ROLE,
                    requirements_evidence_role=REQUIREMENTS_ROLE,
                    training_report='research/reports/personal-v8-training.json',
                    control_report='research/reports/personal-v8-regression.json',
                    fresh_control_report='research/reports/personal-v8-control.json',
                    parity_cases=len(cases), form_feature_dimensions=len(artifact['form_features']['vocabulary']),
                    general_input=artifact['general_input'], semantic_input=artifact['semantic_input'],
                    general_feature_dimensions=384+len(artifact['form_features']['vocabulary']),
                    semantic_feature_dimensions=384+len(artifact['form_features']['vocabulary']),
                    training_weighting=TRAINING_WEIGHTING, estimator_class_weight=None)
    outputs = {
        ROOT.parent / 'mobile/assets/stage2/personal-filter.json': payload,
        ROOT.parent / 'mobile/lib/personal_filter_identity.dart': (
            '// Generated by research.personal_package_v8 from the verified trained artifact.\n'
            f"const personalFilterSha256 = '{sha(payload)}';\n"
            "const personalFilterVersion = 'personal-e5-v8';\n").encode('utf-8'),
        ROOT / 'models/personal-filter-manifest.json': (json.dumps(manifest, indent=2)+'\n').encode('utf-8'),
        ROOT.parent / 'mobile/test/fixtures/personal_filter_reference.json':
            (json.dumps(reference, ensure_ascii=False, indent=2)+'\n').encode('utf-8'),
    }
    for path, data in outputs.items():
        temporary = path.with_name(path.name+'.v8.tmp')
        temporary.write_bytes(data)
        temporary.replace(path)
    print(json.dumps(dict(manifest=manifest, parity_cases=len(cases))))


if __name__ == '__main__':
    main()
