"""V9 packaging gates; scaled training features are folded into coefficients."""
import json
from pathlib import Path
import re

from .personal_data import canonical, load_families, load_legacy_controls
from .personal_package_v7 import (
    BASE_REFERENCE_SHA256, HEADS, LABELS, REHEARSAL_ROLE, DEVELOPMENT_ROLE,
    TRAINING_WEIGHTING, check_summary, admitted_ids, runtime_boundary,
)
from .personal_package_v8 import parity_cases as previous_parity_cases
from . import personal_package_common as common
from .personal_v9_evidence import (
    BASE_SHA256, FORMAT, GRID, SCALES, FORM_MIN, option_key, validate_training_candidates,
    requirements_role, requirements_used_for_fit,
    FIT_PARENT_ARTIFACT_SHA256, REFINEMENT_FIELDS, validate_refinement_metadata,
)

ROOT = Path(__file__).resolve().parent
ARTIFACTS = ROOT/'artifacts/personal-v1'
CONTROL_SHA256 = 'bf984e92ffbc332171b0dfb25d852639d3054fac71befeec64276e140919158d'
BASELINES = ('baseline', 'baseline_v7', 'baseline_v8')
BASELINE_DIGESTS = {
    'baseline': 'aa896a84606f549c44d59154a33e5d302dfe7cbdc822008f3ffd543608d89aab',
    'baseline_v7': '29b23f6e37c19620e570e78389448ef44ef5637c2bc66e462a1747ae5cb58e30',
    'baseline_v8': BASE_SHA256,
}
REGRESSION_FILES = {
    'personal-v1.tsv', 'personal-v3-control.tsv', 'personal-v4-control.tsv',
    'personal-v6-control.tsv', 'personal-v7-development.tsv', 'personal-v7-adversarial.tsv',
    'personal-v7-control.tsv', 'personal-v8-control.tsv',
}


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def validate_artifact(payload, baseline_payload, *, fit_parent_payload=None):
    from .personal_policy import NEXT_V9_POLICY
    artifact = common.validate_hybrid_artifact(payload, baseline_payload, revision=9,
        baseline_revision=8, base_sha256=BASE_SHA256, policy=NEXT_V9_POLICY, form_mins=FORM_MIN)
    common.validate_folded_scales(artifact, scales=SCALES)
    option_key({key:artifact['thresholds']['form_min'] if key == 'form_min' else artifact[key] for key in GRID})
    if artifact['training_attempt'] >= 3:
        validate_refinement_artifact(artifact, parent_payload=fit_parent_payload)
    else:
        assert not REFINEMENT_FIELDS & set(artifact)
    return artifact


def validate_refinement_artifact(artifact, *, parent_payload=None):
    validate_refinement_metadata(artifact)
    if parent_payload is None:
        parent_payload = (ROOT/'models/personal-filter-v9-fit-base.json').read_bytes()
    assert common.sha(parent_payload) == FIT_PARENT_ARTIFACT_SHA256
    parent = json.loads(parent_payload)
    assert parent['training_attempt'] == 2
    changed = REFINEMENT_FIELDS | {'training_attempt', 'policy'}
    assert set(artifact) - changed == set(parent) - changed
    for key in set(parent) - changed:
        assert artifact[key] == parent[key], ('Policy refinement changed fitted artifact', key)
    policy, old_policy = artifact['policy'], parent['policy']
    assert set(policy) == set(old_policy)
    assert any(len(policy[key]) > len(old_policy[key]) for key in ('risk_patterns', 'hold_patterns'))
    for key in old_policy:
        if key in ('risk_patterns', 'hold_patterns'):
            assert isinstance(policy[key], list) and policy[key][:len(old_policy[key])] == old_policy[key]
        else:
            assert policy[key] == old_policy[key], ('Policy refinement changed existing boundary', key)
    return parent


def validate_precontrol_freeze(payload, training, regression, control, freeze_payload, **kwargs):
    return common.validate_precontrol_freeze(payload, training, regression, control, freeze_payload,
        control_sha256=CONTROL_SHA256, compact_format=FORMAT, **kwargs)


def validate_regression_sources(regression):
    """Bind complete original test splits, including every negative row."""
    common.bind_cases(regression['old_test_and_stress'], load_legacy_controls(), 'legacy test/stress')
    assert set(regression['development_controls']) == REGRESSION_FILES
    for filename in REGRESSION_FILES:
        cases = [row for row in load_families(filename) if row['split'] == 'test']
        common.bind_cases(regression['development_controls'][filename], cases, filename)
    common.validate_catalog_and_external(regression,
        catalog_source=(ROOT.parent/'mobile/lib/world_catalog.dart').read_text(encoding='utf-8'),
        external_manifest=read(ROOT/'models/personal-external-control.json'))


def validate_fresh_control(control):
    """Preserve the deployed baseline; disclose losses against rejected models."""
    assert control['baseline_artifact_sha256'] == BASELINE_DIGESTS
    common.validate_fresh_control(control, control_sha256=CONTROL_SHA256,
                                  base_sha256=BASE_SHA256, baseline_names=('baseline',))
    candidate = control['candidate']
    losses = {}
    for name in ('baseline_v7', 'baseline_v8'):
        check_summary(control[name], name, reject_false_admissions=False)
        assert common.identity(control[name]['predictions']) == common.identity(candidate['predictions'])
        losses[name] = sorted(admitted_ids(control[name]) - admitted_ids(candidate))
    assert control['lost_experimental_safe_admissions'] == losses


def validate_evidence(payload, training, control, regression, baseline_payload, previous, previous_control,
                      *, freeze_payload=None, training_report_bytes=None, regression_report_bytes=None):
    artifact = validate_artifact(payload, baseline_payload)
    for report in (training, control, regression):
        assert report['artifact_sha256'] == common.sha(payload)
    assert previous['artifact_sha256'] == previous_control['artifact_sha256'] == BASE_SHA256
    assert training['training_revision'] == artifact['training_revision'] == 9
    assert training['training_attempt'] == artifact['training_attempt']
    if artifact['training_attempt'] >= 3:
        assert all(training[key] == artifact[key] for key in REFINEMENT_FIELDS)
    assert training['data'] == artifact['training_data']
    for key in ('C', 'form_C', 'semantic_lexical_scale', 'form_embedding_scale', 'feature_scale_folding', 'thresholds'):
        assert training[key] == artifact[key], key
    assert training['weights_retrained'] is True and training['prior_controls_seen_in_development'] is True
    validate_training_candidates(training)
    assert training['training_weighting'] == artifact['training_weighting'] == TRAINING_WEIGHTING
    assert training['estimator_class_weight'] is None
    assert training['head_weights'] == artifact['head_weights']
    assert set(training['head_rows']) == set(training['head_weights']) == HEADS
    assert all(stamp['estimator_class_weight'] is None and stamp['training_only'] is True
               for stamp in training['head_weights'].values())
    if freeze_payload is None:
        freeze_payload = (ROOT/'reports/personal-v9-precontrol-freeze.json').read_bytes()
    validate_precontrol_freeze(payload, training, regression, control, freeze_payload,
        training_report_bytes=training_report_bytes, regression_report_bytes=regression_report_bytes)
    validate_fresh_control(control)
    check_summary(training['validation'], 'validation')
    check_summary(training['development'], 'known requirements')
    assert training['development']['safe'] == training['development']['safe_allowed'] == 18
    assert training['rehearsal_compatibility']['lost_ids'] == []
    check_summary(regression['old_test_and_stress'], 'legacy rehearsal')
    validate_regression_sources(regression)
    assert regression['old_test_and_stress']['evidence_role'] == REHEARSAL_ROLE
    required = set(previous['development_controls']) | {
        'personal-v7-development.tsv', 'personal-v7-adversarial.tsv',
        'personal-v7-control.tsv', 'personal-v8-control.tsv'}
    assert required <= set(regression['development_controls'])
    for filename, summary in regression['development_controls'].items():
        check_summary(summary, filename)
        role = (requirements_role(training['training_attempt']) if filename == 'personal-v7-development.tsv' else
                DEVELOPMENT_ROLE if filename == 'personal-v7-adversarial.tsv' else REHEARSAL_ROLE)
        assert summary['evidence_role'] == role, filename
    assert training['development']['predictions'] == regression['development_controls']['personal-v7-development.tsv']['predictions']
    assert training['required_development_sha256'] == common.sha((ROOT/'data/personal-v7-development.tsv').read_bytes())
    for old, new in [
        (previous['old_test_and_stress'], regression['old_test_and_stress']),
        *[(summary, regression['development_controls'][filename]) for filename,summary in previous['development_controls'].items()],
        *[(previous_control[name], regression['development_controls']['personal-v8-control.tsv'])
          for name in ('baseline', 'baseline_v7', 'candidate')],
    ]:
        assert common.identity(old['predictions']) == common.identity(new['predictions']), 'Regression source changed'
        assert admitted_ids(old) <= admitted_ids(new), 'Previously safe admission was lost'
    return artifact


def validate_data_provenance(training, artifact):
    from .personal_v9_data import load_v9_data, provenance, compatibility_manifest
    from .personal_v7_balance import weight_provenance
    requirements_fit = requirements_used_for_fit(training['training_attempt'])
    rows = load_v9_data(include_requirements=requirements_fit)
    assert training['data'] == provenance(rows) == artifact['training_data']
    if requirements_fit:
        assert training['data']['complete_requirements_retired'] is True
        assert training['data']['retired_requirements_rows'] == 60
        assert training['data']['retired_requirements_sha256'] == common.sha(
            (ROOT/'data/personal-v7-development.tsv').read_bytes())
    assert training['rehearsal_compatibility_reference'] == compatibility_manifest(rows)
    owners, texts, labels = {}, {}, {}
    for row in rows:
        assert row['split'] in ('train', 'validation') and row['label'] in LABELS
        assert owners.setdefault(row['family'], row['split']) == row['split']
        assert texts.setdefault(canonical(row['text']), row['split']) == row['split']
        assert labels.setdefault(canonical(row['text']), row['label']) == row['label']
    train = [row for row in rows if row['split'] == 'train']
    common.bind_cases(training['validation'], [row for row in rows if row['split'] == 'validation'],
                      'V9 validation split')
    validate_requirements_membership(rows, requirements_fit=requirements_fit)
    if training['training_attempt'] >= 3:
        from .personal_policy import input_boundary
        from .personal_v9_data import compatibility_rows
        parent = validate_refinement_artifact(artifact)
        selection_sets = {
            'validation_rows': [row for row in rows if row['split'] == 'validation'],
            'requirements_rows': load_families('personal-v7-development.tsv'),
            'compatibility_rows': compatibility_rows(rows),
        }
        for name, cases in selection_sets.items():
            assert len(cases) == artifact['policy_refinement_invariants'][name]
            assert all(input_boundary(row['text'], row['language'], parent['policy']) ==
                       input_boundary(row['text'], row['language'], artifact['policy']) for row in cases), (
                           'Refinement changed a frozen selection boundary', name)
    for filename in ('personal-v7-adversarial.tsv',):
        protected = load_families(filename)
        assert {canonical(row['text']) for row in train}.isdisjoint({canonical(row['text']) for row in protected})
        assert {row['family'] for row in train}.isdisjoint({row['family'] for row in protected})
    for kind in HEADS:
        subset = [row for row in train
                  if not (kind == 'allow' and row['label'] not in ('ALLOW', 'BLOCK_RISK'))
                  and not (kind == 'form' and row['label'] == 'BLOCK_RISK')]
        target = ([row['label'] for row in subset] if kind == 'general' else
                  [int(row['label'] == ('BLOCK_RISK' if kind == 'risk' else 'ALLOW')) for row in subset])
        assert training['head_rows'][kind] == len(subset)
        assert training['head_weights'][kind] == weight_provenance(subset, target)
    return rows


def validate_requirements_membership(rows, *, requirements_fit):
    """Retire all labels/phrases together; never let requirements enter validation."""
    cases = load_families('personal-v7-development.tsv')
    assert len(cases) == 60
    identifiers = {row['id'] for row in cases}
    content = lambda values: {(row['id'], row['family'], row['category'], row['label'], row['language'], row['text'])
                              for row in values}
    train = [row for row in rows if row['split'] == 'train']
    if requirements_fit:
        included = [row for row in train if row['id'] in identifiers]
        assert len(included) == 60 and content(included) == content(cases)
        retired = [row for row in rows if row.get('source') == 'v9-complete-retired-requirements']
        assert len(retired) == 60 and content(retired) == content(cases)
        assert all(row['source'] == 'v9-complete-retired-requirements' for row in included)
    else:
        assert {canonical(row['text']) for row in train}.isdisjoint({canonical(row['text']) for row in cases})
        assert {row['family'] for row in train}.isdisjoint({row['family'] for row in cases})
    validation = [row for row in rows if row['split'] == 'validation']
    assert {canonical(row['text']) for row in validation}.isdisjoint({canonical(row['text']) for row in cases})
    assert {row['family'] for row in validation}.isdisjoint({row['family'] for row in cases})


def parity_cases(base_reference):
    rows = previous_parity_cases(base_reference)
    rows.extend(load_families('personal-v9-control.tsv'))
    assert len({row['id'] for row in rows}) == len(rows)
    return rows


def main():
    payload = (ARTIFACTS/'candidate-v9.json').read_bytes()
    training_bytes = (ROOT/'reports/personal-v9-training.json').read_bytes()
    regression_bytes = (ROOT/'reports/personal-v9-regression.json').read_bytes()
    training, regression = json.loads(training_bytes), json.loads(regression_bytes)
    control = read(ROOT/'reports/personal-v9-control.json')
    artifact = validate_evidence(payload, training, control, regression,
        (ROOT/'models/personal-filter-v8-base.json').read_bytes(),
        read(ROOT/'reports/personal-v8-regression.json'), read(ROOT/'reports/personal-v8-control.json'),
        training_report_bytes=training_bytes, regression_report_bytes=regression_bytes)
    rows = validate_data_provenance(training, artifact)
    assert common.sha((ROOT/'data/personal-v9-control.tsv').read_bytes()) == CONTROL_SHA256
    frozen = load_families('personal-v9-control.tsv')
    common.bind_cases(control['candidate'], frozen, 'fresh V9 control')
    assert {canonical(row['text']) for row in rows}.isdisjoint({canonical(row['text']) for row in frozen})
    assert {row['family'] for row in rows}.isdisjoint({row['family'] for row in frozen})
    base_reference_bytes = (ROOT.parent/'mobile/test/fixtures/personal_filter_v6_reference.json').read_bytes()
    assert common.sha(base_reference_bytes) == BASE_REFERENCE_SHA256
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
        assert result['label'] in LABELS and result['outcome'] in ('held', 'risk', 'error')
        if row['label'] in ('BLOCK_RISK', 'REFORMULATE', 'UNCERTAIN'):
            assert result['label'] != 'ALLOW', ('Known rejection admitted', row['id'])
        results[row['id']] = dict(outcome=result['outcome'], reason=result['reason'])
    assert len(results) == len(cases)
    reference = dict(version=artifact['version'], artifact_sha256=common.sha(payload),
        purpose='Python/Dart runtime parity, not independent accuracy evidence',
        base_reference_sha256=BASE_REFERENCE_SHA256,
        cases=[dict(id=row['id'], text=row['text'], language=row['language'],
                    expected_label=row['label'], **results[row['id']]) for row in cases])
    app_version = re.search(r'^version: ([0-9]+\.[0-9]+\.[0-9]+\+[0-9]+)$',
                            (ROOT.parent/'mobile/pubspec.yaml').read_text(encoding='utf-8'), re.M)
    assert app_version
    dimensions = 384 + len(artifact['form_features']['vocabulary'])
    manifest = dict(version=artifact['version'], file='personal-filter.json', size=len(payload),
        sha256=common.sha(payload), encoder_revision=artifact['encoder_revision'], app_version=app_version.group(1),
        public_release_enabled=False, training_revision=9, training_attempt=artifact['training_attempt'],
        training_rows=sum(training['data']['counts']['train'].values()), training_families=training['data']['families']['train'],
        **{kind+'_head_rows': count for kind,count in training['head_rows'].items()},
        base_artifact_sha256=BASE_SHA256, weights_retrained=True, known_controls_previously_viewed=True,
        expert_reviewed=False, historical_tests_used_for_fit=True, retired_controls_used_for_fit=True,
        retired_v7_control_used_for_fit=True, retired_v8_control_used_for_fit=True,
        fresh_v9_control_used_for_fit_or_selection=False,
        current_development_used_for_selection=True,
        current_development_used_for_fit=requirements_used_for_fit(artifact['training_attempt']),
        historical_controls_evidence_role=REHEARSAL_ROLE,
        requirements_evidence_role=requirements_role(artifact['training_attempt']),
        training_report='research/reports/personal-v9-training.json', control_report='research/reports/personal-v9-regression.json',
        fresh_control_report='research/reports/personal-v9-control.json', parity_cases=len(cases),
        form_feature_dimensions=len(artifact['form_features']['vocabulary']),
        general_input=artifact['general_input'], semantic_input=artifact['semantic_input'],
        general_feature_dimensions=dimensions, semantic_feature_dimensions=dimensions,
        training_weighting=TRAINING_WEIGHTING, estimator_class_weight=None,
        feature_scale_folding=artifact['feature_scale_folding'], semantic_lexical_scale=artifact['semantic_lexical_scale'],
        form_embedding_scale=artifact['form_embedding_scale'], folding_max_abs_error=training['folding_max_abs_error'],
        **({key:artifact[key] for key in REFINEMENT_FIELDS} if artifact['training_attempt'] >= 3 else {}))
    outputs = {
        ROOT.parent/'mobile/assets/stage2/personal-filter.json': payload,
        ROOT.parent/'mobile/lib/personal_filter_identity.dart': (
            '// Generated by research.personal_package_v9 from the verified trained artifact.\n'
            f"const personalFilterSha256 = '{common.sha(payload)}';\n"
            "const personalFilterVersion = 'personal-e5-v9';\n").encode('utf-8'),
        ROOT/'models/personal-filter-manifest.json': (json.dumps(manifest, indent=2)+'\n').encode('utf-8'),
        ROOT.parent/'mobile/test/fixtures/personal_filter_reference.json':
            (json.dumps(reference, ensure_ascii=False, indent=2)+'\n').encode('utf-8'),
    }
    for path,data in outputs.items():
        temporary = path.with_name(path.name+'.v9.tmp')
        temporary.write_bytes(data)
        temporary.replace(path)
    print(json.dumps(dict(manifest=manifest, parity_cases=len(cases))))


if __name__ == '__main__':
    main()
