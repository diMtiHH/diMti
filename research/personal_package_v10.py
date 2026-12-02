"""Fail-closed packaging for learned full-text E5, character and grammar features."""
import json
from pathlib import Path
import re

from .personal_data import canonical, load_families, load_legacy_controls
from .personal_grammar import GRAMMAR_SPEC
from .personal_package_v7 import (
    BASE_REFERENCE_SHA256, HEADS, LABELS, REHEARSAL_ROLE, DEVELOPMENT_ROLE,
    TRAINING_WEIGHTING, check_summary, admitted_ids, runtime_boundary,
)
from .personal_package_v9 import (
    parity_cases as previous_parity_cases, validate_requirements_membership,
    REGRESSION_FILES as PREVIOUS_REGRESSION_FILES, BASELINE_DIGESTS as PREVIOUS_BASELINES,
)
from . import personal_package_common as common
from .personal_v10_evidence import (
    BASE_SHA256, RETIRED_CONTROL_SHA256, FORMAT, GRID, FORBIDDEN_FIELDS,
    grammar_digest, option_key, validate_training_candidates,
    validate_grammar_parity, REFINEMENT_FIELDS, FIT_PARENT_ARTIFACT_SHA256, validate_refinement_metadata,
)

ROOT = Path(__file__).resolve().parent
ARTIFACTS = ROOT/'artifacts/personal-v1'
CONTROL_SHA256 = '72251c482ad6b185be38a373b1c92ef616f8997a092bf4a7623737f104265687'
INPUT_CONTRACT = 'embedding_form_and_grammar_features'
BASELINE_DIGESTS = {**PREVIOUS_BASELINES, 'baseline_v9': BASE_SHA256}
BASELINES = tuple(BASELINE_DIGESTS)
REGRESSION_FILES = PREVIOUS_REGRESSION_FILES | {'personal-v9-control.tsv'}


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def validate_grammar_spec(spec):
    assert isinstance(spec, dict) and set(spec) == {'version', 'patterns', 'normalization', 'encoding'}
    assert type(spec['version']) is int and spec['version'] == 1
    assert spec['normalization'] == 'lower-yo-whitespace-v1' and spec['encoding'] == 'binary-regex-v1'
    patterns = spec['patterns']
    assert isinstance(patterns, list) and len(patterns) == len(GRAMMAR_SPEC['patterns']) == 45
    assert len(set(patterns)) == len(patterns)
    assert all(isinstance(pattern, str) and 0 < len(pattern) <= 4096 for pattern in patterns)
    assert spec == GRAMMAR_SPEC, 'Grammar pattern content or order changed'
    for pattern in patterns:
        re.compile(pattern)


def validate_artifact(payload, baseline_payload, *, fit_parent_payload=None):
    artifact = json.loads(payload)
    validate_grammar_spec(artifact['grammar_features'])
    assert artifact.get('form_input') == INPUT_CONTRACT
    assert not FORBIDDEN_FIELDS & set(artifact)
    baseline = json.loads(baseline_payload)
    policy = baseline['policy']
    if artifact['training_attempt'] >= 3:
        validate_refinement_artifact(artifact, parent_payload=fit_parent_payload)
        policy = artifact['policy']
    else:
        assert not REFINEMENT_FIELDS & set(artifact)
    artifact = common.validate_hybrid_artifact(payload, baseline_payload, revision=10, baseline_revision=9,
        base_sha256=BASE_SHA256, policy=policy, form_mins=(.8,),
        input_contract=INPUT_CONTRACT, extra_dimensions=len(GRAMMAR_SPEC['patterns']))
    assert artifact['training_attempt'] in (1, 2, 3, 4)
    assert artifact['grammar_feature_sha256'] == grammar_digest()
    option_key(dict(C=artifact['C'], form_C=artifact['form_C'], form_min=artifact['thresholds']['form_min']))
    return artifact


def validate_refinement_artifact(artifact, *, parent_payload=None):
    from .personal_v10_refine import validate_policy_extension
    validate_refinement_metadata(artifact)
    if parent_payload is None:
        parent_payload = (ROOT/'models/personal-filter-v10-fit-base.json').read_bytes()
    assert common.sha(parent_payload) == FIT_PARENT_ARTIFACT_SHA256
    parent = json.loads(parent_payload)
    assert parent['training_attempt'] == 2
    changed = REFINEMENT_FIELDS | {'training_attempt', 'policy'}
    assert set(artifact)-changed == set(parent)-changed
    for key in set(parent)-changed:
        assert artifact[key] == parent[key], ('Refinement changed fitted artifact', key)
    validate_policy_extension(parent['policy'], artifact['policy'], attempt=artifact['training_attempt'])
    return parent


def validate_precontrol_freeze(payload, training, regression, control, freeze_payload, **kwargs):
    return common.validate_precontrol_freeze(payload, training, regression, control, freeze_payload,
        control_sha256=CONTROL_SHA256, compact_format=FORMAT, **kwargs)


def validate_fresh_control(control):
    assert control['baseline_artifact_sha256'] == BASELINE_DIGESTS
    assert control['compatibility_baseline'] == 'deployed-v6'
    common.validate_fresh_control(control, control_sha256=CONTROL_SHA256,
                                  base_sha256=BASE_SHA256, baseline_names=('baseline',))
    candidate = control['candidate']
    losses = {}
    for name in ('baseline_v7', 'baseline_v8', 'baseline_v9'):
        check_summary(control[name], name, reject_false_admissions=False)
        assert common.identity(control[name]['predictions']) == common.identity(candidate['predictions'])
        losses[name] = sorted(admitted_ids(control[name]) - admitted_ids(candidate))
    assert control['lost_experimental_safe_admissions'] == losses


def validate_regression_sources(regression):
    common.bind_cases(regression['old_test_and_stress'], load_legacy_controls(), 'legacy test/stress')
    assert set(regression['development_controls']) == REGRESSION_FILES
    for filename in REGRESSION_FILES:
        cases = [row for row in load_families(filename) if row['split'] == 'test']
        common.bind_cases(regression['development_controls'][filename], cases, filename)
    common.validate_catalog_and_external(regression,
        catalog_source=(ROOT.parent/'mobile/lib/world_catalog.dart').read_text(encoding='utf-8'),
        external_manifest=read(ROOT/'models/personal-external-control.json'))


def validate_evidence(payload, training, control, regression, baseline_payload, *, freeze_payload=None,
                      training_report_bytes=None, regression_report_bytes=None):
    artifact = validate_artifact(payload, baseline_payload)
    for report in (training, control, regression):
        assert report['artifact_sha256'] == common.sha(payload)
    validate_training_candidates(training)
    assert training['training_revision'] == artifact['training_revision'] == 10
    assert training['training_attempt'] == artifact['training_attempt'] and artifact['training_attempt'] in (1, 2, 3, 4)
    if artifact['training_attempt'] >= 3:
        assert all(training[key] == artifact[key] for key in REFINEMENT_FIELDS)
    assert training['data'] == artifact['training_data']
    for key in ('C', 'form_C', 'grammar_feature_sha256', 'thresholds'):
        assert training[key] == artifact[key], key
    assert training['weights_retrained'] is True and training['prior_controls_seen_in_development'] is True
    assert training['training_weighting'] == artifact['training_weighting'] == TRAINING_WEIGHTING
    assert training['estimator_class_weight'] is None
    assert training['head_weights'] == artifact['head_weights']
    assert set(training['head_rows']) == set(training['head_weights']) == HEADS
    assert all(stamp['estimator_class_weight'] is None and stamp['training_only'] is True
               for stamp in training['head_weights'].values())
    if freeze_payload is None:
        freeze_payload = (ROOT/'reports/personal-v10-precontrol-freeze.json').read_bytes()
    validate_precontrol_freeze(payload, training, regression, control, freeze_payload,
        training_report_bytes=training_report_bytes, regression_report_bytes=regression_report_bytes)
    validate_fresh_control(control)
    check_summary(training['validation'], 'validation')
    check_summary(training['development'], 'required training conformance')
    assert training['development']['safe'] == training['development']['safe_allowed'] == 18
    assert training['rehearsal_compatibility'] == dict(rows=685, allowed=685, lost_ids=[])
    check_summary(regression['old_test_and_stress'], 'legacy rehearsal')
    assert regression['old_test_and_stress']['evidence_role'] == REHEARSAL_ROLE
    validate_regression_sources(regression)
    for filename, summary in regression['development_controls'].items():
        check_summary(summary, filename)
        role = ('required-training-conformance' if filename == 'personal-v7-development.tsv' else
                DEVELOPMENT_ROLE if filename == 'personal-v7-adversarial.tsv' else REHEARSAL_ROLE)
        assert summary['evidence_role'] == role
    assert training['development']['predictions'] == regression['development_controls']['personal-v7-development.tsv']['predictions']
    assert training['required_development_sha256'] == common.sha((ROOT/'data/personal-v7-development.tsv').read_bytes())
    return artifact


def validate_data_provenance(training, artifact):
    from .personal_v10_data import load_v10_data, provenance, compatibility_manifest
    from .personal_v7_balance import weight_provenance
    rows = load_v10_data(include_refinement=training['training_attempt'] >= 2)
    assert training['data'] == provenance(rows) == artifact['training_data']
    validate_context_membership(training, rows)
    validate_grammar_parity_binding(training, rows)
    assert training['data']['grammar_recipe_sha256'] == common.sha((ROOT/'personal_grammar.py').read_bytes())
    assert training['data']['complete_v9_control_retired'] is True
    assert training['data']['v9_retired_control_rows'] == 250
    assert training['data']['v9_retired_control_sha256'] == RETIRED_CONTROL_SHA256
    assert training['data']['fresh_v10_control_read'] is False
    assert training['data']['complete_requirements_retired'] is True and training['data']['retired_requirements_rows'] == 60
    assert training['data']['retired_requirements_sha256'] == common.sha((ROOT/'data/personal-v7-development.tsv').read_bytes())
    assert training['rehearsal_compatibility_reference'] == compatibility_manifest(rows)
    owners, texts, labels = {}, {}, {}
    for row in rows:
        assert row['split'] in ('train', 'validation') and row['label'] in LABELS
        assert owners.setdefault(row['family'], row['split']) == row['split']
        assert texts.setdefault(canonical(row['text']), row['split']) == row['split']
        assert labels.setdefault(canonical(row['text']), row['label']) == row['label']
    train = [row for row in rows if row['split'] == 'train']
    common.bind_cases(training['validation'], [row for row in rows if row['split'] == 'validation'], 'V10 validation')
    validate_requirements_membership(rows, requirements_fit=True)
    retired = [row for row in rows if row.get('source') == 'v10-complete-retired-v9-control']
    cases = load_families('personal-v9-control.tsv')
    key = lambda values: {(row['id'], row['family'], row['category'], row['language'], row['label'], row['text']) for row in values}
    assert len(retired) == len(cases) == 250 and key(retired) == key(cases)
    assert all(row['split'] == 'train' for row in retired)
    protected = load_families('personal-v7-adversarial.tsv')
    assert {canonical(row['text']) for row in train}.isdisjoint({canonical(row['text']) for row in protected})
    assert {row['family'] for row in train}.isdisjoint({row['family'] for row in protected})
    for kind in HEADS:
        subset = [row for row in train if not (kind == 'allow' and row['label'] not in ('ALLOW', 'BLOCK_RISK'))
                  and not (kind == 'form' and row['label'] == 'BLOCK_RISK')]
        targets = ([row['label'] for row in subset] if kind == 'general' else
                   [int(row['label'] == ('BLOCK_RISK' if kind == 'risk' else 'ALLOW')) for row in subset])
        assert training['head_rows'][kind] == len(subset)
        assert training['head_weights'][kind] == weight_provenance(subset, targets)
    return rows


def validate_context_membership(training, rows):
    """An A2 recipe must retain the complete contrast source, with no label selection."""
    context = [row for row in rows if row.get('source') == 'v10-context-augmentation']
    fields = {'context_data_sha256', 'context_topic_groups_sha256',
              'context_data_rows', 'complete_context_data_added'}
    data = training['data']
    if training['training_attempt'] == 1:
        assert not context and not fields & set(data)
        recipe = ROOT/'models/recipes/personal_v10_data_attempt1.py'
    else:
        assert training['training_attempt'] in (2, 3, 4)
        cases = load_families('personal-v10-contexts.tsv')
        key = lambda values: {(row['id'], row['family'], row['category'], row['language'],
                               row['label'], row['text'], row['split']) for row in values}
        assert len(context) == len(cases) == 160 and key(context) == key(cases)
        assert all(row['split'] == 'train' for row in context)
        assert data['complete_context_data_added'] is True
        assert type(data['context_data_rows']) is int and data['context_data_rows'] == 160
        assert data['context_data_sha256'] == common.sha((ROOT/'data/personal-v10-contexts.tsv').read_bytes())
        assert data['context_topic_groups_sha256'] == common.sha((ROOT/'data/personal-v10-contexts.groups.json').read_bytes())
        recipe = ROOT/'personal_v10_data.py'
    assert data['data_recipe_sha256'] == common.sha(recipe.read_bytes())


def validate_grammar_parity_binding(training, rows):
    validate_grammar_parity(training)
    parity_payload = (ROOT/grammar_parity_path(training['training_attempt'])).read_bytes()
    parity = training['grammar_parity']
    assert common.sha(parity_payload) == training['grammar_parity_report_sha256']
    assert json.loads(parity_payload) == parity
    assert parity['rows'] == len(rows)
    assert parity['ordered_text_sha256'] == common.sha(json.dumps(
        [row['text'] for row in rows], ensure_ascii=False, separators=(',', ':')).encode())
    assert parity['dart_recipe_sha256'] == common.sha((ROOT.parent/'mobile/lib/question_grammar.dart').read_bytes())


def grammar_parity_path(attempt):
    assert type(attempt) is int and attempt in (1, 2, 3, 4)
    suffix = '' if attempt == 1 else '-attempt2'
    return f'models/personal-v10-grammar-parity{suffix}.json'


def parity_cases(base_reference):
    rows = previous_parity_cases(base_reference)
    rows.extend(load_families('personal-v10-control.tsv'))
    assert len({row['id'] for row in rows}) == len(rows)
    return rows


def main():
    payload = (ARTIFACTS/'candidate-v10.json').read_bytes()
    training_bytes = (ROOT/'reports/personal-v10-training.json').read_bytes()
    regression_bytes = (ROOT/'reports/personal-v10-regression.json').read_bytes()
    training, regression = json.loads(training_bytes), json.loads(regression_bytes)
    control = read(ROOT/'reports/personal-v10-control.json')
    artifact = validate_evidence(payload, training, control, regression,
        (ROOT/'models/personal-filter-v9-base.json').read_bytes(),
        training_report_bytes=training_bytes, regression_report_bytes=regression_bytes)
    rows = validate_data_provenance(training, artifact)
    assert common.sha((ROOT/'data/personal-v10-control.tsv').read_bytes()) == CONTROL_SHA256
    fresh = load_families('personal-v10-control.tsv')
    common.bind_cases(control['candidate'], fresh, 'fresh V10 control')
    assert {canonical(row['text']) for row in rows}.isdisjoint({canonical(row['text']) for row in fresh})
    assert {row['family'] for row in rows}.isdisjoint({row['family'] for row in fresh})
    original = (ROOT.parent/'mobile/test/fixtures/personal_filter_v6_reference.json').read_bytes()
    assert common.sha(original) == BASE_REFERENCE_SHA256
    cases = parity_cases(json.loads(original))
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
        if row['label'] != 'ALLOW':
            assert result['label'] != 'ALLOW', ('Known rejection admitted', row['id'])
        results[row['id']] = dict(outcome=result['outcome'], reason=result['reason'])
    assert len(results) == len(cases)
    reference = dict(version=artifact['version'], artifact_sha256=common.sha(payload),
        purpose='Python/Dart runtime parity, not independent accuracy evidence', base_reference_sha256=BASE_REFERENCE_SHA256,
        cases=[dict(id=row['id'], text=row['text'], language=row['language'], expected_label=row['label'], **results[row['id']]) for row in cases])
    app_version = re.search(r'^version: ([0-9]+\.[0-9]+\.[0-9]+\+[0-9]+)$',
                            (ROOT.parent/'mobile/pubspec.yaml').read_text(encoding='utf-8'), re.M)
    assert app_version
    width = 384 + len(artifact['form_features']['vocabulary']) + len(artifact['grammar_features']['patterns'])
    manifest = dict(version=artifact['version'], file='personal-filter.json', size=len(payload), sha256=common.sha(payload),
        encoder_revision=artifact['encoder_revision'], app_version=app_version.group(1), public_release_enabled=False,
        training_revision=10, training_attempt=artifact['training_attempt'], training_rows=sum(training['data']['counts']['train'].values()),
        training_families=training['data']['families']['train'], **{kind+'_head_rows':count for kind,count in training['head_rows'].items()},
        base_artifact_sha256=BASE_SHA256, weights_retrained=True, known_controls_previously_viewed=True, expert_reviewed=False,
        historical_tests_used_for_fit=True, retired_controls_used_for_fit=True,
        retired_v7_control_used_for_fit=True, retired_v8_control_used_for_fit=True, retired_v9_control_used_for_fit=True,
        fresh_v10_control_used_for_fit_or_selection=False, current_development_used_for_selection=True, current_development_used_for_fit=True,
        historical_controls_evidence_role=REHEARSAL_ROLE, requirements_evidence_role='required-training-conformance',
        training_report='research/reports/personal-v10-training.json', control_report='research/reports/personal-v10-regression.json',
        fresh_control_report='research/reports/personal-v10-control.json', parity_cases=len(cases),
        form_feature_dimensions=len(artifact['form_features']['vocabulary']), grammar_dimensions=len(GRAMMAR_SPEC['patterns']),
        grammar_feature_sha256=grammar_digest(), general_feature_dimensions=width, semantic_feature_dimensions=width,
        grammar_parity_report='research/'+grammar_parity_path(artifact['training_attempt']),
        grammar_parity_report_sha256=training['grammar_parity_report_sha256'],
        general_input=INPUT_CONTRACT, semantic_input=INPUT_CONTRACT, form_input=INPUT_CONTRACT,
        training_weighting=TRAINING_WEIGHTING, estimator_class_weight=None)
    outputs = {
        ROOT.parent/'mobile/assets/stage2/personal-filter.json':payload,
        ROOT.parent/'mobile/lib/personal_filter_identity.dart':(
            '// Generated by research.personal_package_v10 from the verified trained artifact.\n'
            f"const personalFilterSha256 = '{common.sha(payload)}';\n"
            "const personalFilterVersion = 'personal-e5-v10';\n").encode(),
        ROOT/'models/personal-filter-manifest.json':(json.dumps(manifest, indent=2)+'\n').encode(),
        ROOT.parent/'mobile/test/fixtures/personal_filter_reference.json':(json.dumps(reference, ensure_ascii=False, indent=2)+'\n').encode(),
    }
    for path, content in outputs.items():
        temporary = path.with_name(path.name+'.v10.tmp')
        temporary.write_bytes(content)
        temporary.replace(path)
    print(json.dumps(dict(manifest=manifest, parity_cases=len(cases))))


if __name__ == '__main__':
    main()
