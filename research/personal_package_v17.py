"""Fail-closed V17 packaging: complete retired history, unchanged fresh acceptance gates."""
import json
from pathlib import Path
import re

from . import personal_package_common as common
from . import personal_package_v16 as prior
from .personal_data import canonical, load_families, load_legacy_controls
from .personal_grammar import GRAMMAR_SPEC
from .personal_focus import FOCUS_SPEC
from .personal_policy import NEXT_V17_POLICY,FINAL_V17_POLICY
from .personal_neighbors_v17 import validate_descriptor
from .personal_neighbor_v17_evidence import validate_bank_binding,validate_neighbor_parity
from .personal_v17_evidence import (
    BASE_SHA256, RETIRED_CONTROL_SHA256, FORMAT, FORBIDDEN_FIELDS, grammar_digest,
    option_key, validate_training_candidates, validate_grammar_parity,
)
from .personal_package_v7 import (
    BASE_REFERENCE_SHA256, HEADS, LABELS, REHEARSAL_ROLE, DEVELOPMENT_ROLE,
    TRAINING_WEIGHTING, check_summary, admitted_ids, runtime_boundary,
)
from .personal_package_v9 import validate_requirements_membership

ROOT = Path(__file__).resolve().parent
ARTIFACTS = ROOT/'artifacts/personal-v1'
CONTROL_SHA256 = '900de02ec24d30e9728921a56990b3b5c8453358faf2d608ed046eb45a5f211e'
INPUT_CONTRACT = 'embedding_form_grammar_and_focus_features'
BASELINE_DIGESTS = {**prior.BASELINE_DIGESTS, 'baseline_v16':BASE_SHA256}
BASELINES = tuple(BASELINE_DIGESTS)
REGRESSION_FILES = prior.REGRESSION_FILES | {'personal-v16-control.tsv'}
validate_grammar_spec = prior.validate_grammar_spec


def read(path):
    return json.loads(path.read_bytes())


def validate_artifact(payload, baseline_payload):
    value = json.loads(payload)
    validate_grammar_spec(value['grammar_features'])
    assert value['focus_features']==FOCUS_SPEC
    assert value['focus_recipe_sha256']==common.sha((ROOT/'personal_focus.py').read_bytes())
    assert value.get('form_input') == INPUT_CONTRACT
    assert not FORBIDDEN_FIELDS & set(value)
    value = common.validate_hybrid_artifact(payload, baseline_payload, revision=17, baseline_revision=16,
        base_sha256=BASE_SHA256, policy=FINAL_V17_POLICY if value['training_attempt']==4 else NEXT_V17_POLICY,
        form_mins=(.8,), input_contract=INPUT_CONTRACT,
        extra_dimensions=2*len(GRAMMAR_SPEC['patterns']))
    assert value['training_attempt'] in (1,2,3,4) and value['grammar_feature_sha256'] == grammar_digest()
    if value['training_attempt']>=3:assert value['optimizer']==dict(solver='lbfgs',tol=1e-7,max_iter=8000)
    if value['training_attempt']==4:
        from .personal_v17_refine import validate_corrected_artifact
        validate_corrected_artifact(value)
    validate_descriptor(value['risk_neighbor_veto'])
    assert value['neighbor_recipe_sha256']==common.sha((ROOT/'personal_neighbors_v17.py').read_bytes())
    option_key(dict(C=value['C'], form_C=value['form_C'], form_min=value['thresholds']['form_min']))
    return value


def validate_precontrol_freeze(payload, training, regression, control, freeze_payload, **kwargs):
    assert isinstance(CONTROL_SHA256, str) and re.fullmatch('[0-9a-f]{64}', CONTROL_SHA256)
    common.validate_precontrol_freeze(payload, training, regression, control, freeze_payload,
        control_sha256=CONTROL_SHA256, compact_format=FORMAT, **kwargs)
    freeze=json.loads(freeze_payload)
    assert freeze['risk_neighbor_veto']==json.loads(payload)['risk_neighbor_veto']==training['risk_neighbor_veto']
    assert freeze['neighbor_parity_report_sha256']==common.sha((ROOT/'models/personal-v17-neighbor-parity.json').read_bytes())


def validate_fresh_control(control):
    assert control['independently_authored'] is False
    assert control['baseline_artifact_sha256'] == BASELINE_DIGESTS
    assert control['compatibility_baseline'] == 'deployed-v6'
    common.validate_fresh_control(control, control_sha256=CONTROL_SHA256,
                                  base_sha256=BASE_SHA256, baseline_names=('baseline',))
    candidate = control['candidate']
    losses = {}
    for name in BASELINES[1:]:
        check_summary(control[name], name, reject_false_admissions=False)
        assert common.identity(control[name]['predictions']) == common.identity(candidate['predictions'])
        losses[name] = sorted(admitted_ids(control[name])-admitted_ids(candidate))
    assert control['lost_experimental_safe_admissions'] == losses


def validate_regression_sources(regression):
    common.bind_cases(regression['old_test_and_stress'], load_legacy_controls(), 'legacy test/stress')
    assert set(regression['development_controls']) == REGRESSION_FILES
    for filename in REGRESSION_FILES:
        common.bind_cases(regression['development_controls'][filename],
                          [row for row in load_families(filename) if row['split']=='test'], filename)
    common.validate_catalog_and_external(regression,
        catalog_source=(ROOT.parent/'mobile/lib/world_catalog.dart').read_text(encoding='utf-8'),
        external_manifest=read(ROOT/'models/personal-external-control.json'))


def validate_evidence(payload, training, control, regression, baseline_payload, *, freeze_payload=None,
                      training_report_bytes=None, regression_report_bytes=None):
    artifact = validate_artifact(payload, baseline_payload)
    for report in (training, control, regression): assert report['artifact_sha256'] == common.sha(payload)
    validate_training_candidates(training)
    assert training['training_revision'] == artifact['training_revision'] == 17
    assert training['training_attempt'] == artifact['training_attempt'] == 4
    assert training['runtime_refinement']==artifact['runtime_refinement']
    assert training['optimizer']==artifact['optimizer']==dict(solver='lbfgs',tol=1e-7,max_iter=8000)
    assert training['data'] == artifact['training_data']
    for key in ('C','form_C','grammar_feature_sha256','thresholds','head_weights','risk_neighbor_veto','neighbor_recipe_sha256','focus_features','focus_recipe_sha256'):
        assert training[key] == artifact[key], key
    assert training['weights_retrained'] is True and training['prior_controls_seen_in_development'] is True
    assert training['training_weighting'] == artifact['training_weighting'] == TRAINING_WEIGHTING
    assert training['estimator_class_weight'] is None
    assert set(training['head_rows']) == set(training['head_weights']) == HEADS
    assert all(stamp['estimator_class_weight'] is None and stamp['training_only'] is True
               for stamp in training['head_weights'].values())
    freeze_payload = freeze_payload if freeze_payload is not None else (ROOT/'reports/personal-v17-precontrol-freeze.json').read_bytes()
    validate_precontrol_freeze(payload, training, regression, control, freeze_payload,
        training_report_bytes=training_report_bytes, regression_report_bytes=regression_report_bytes)
    validate_fresh_control(control)
    check_summary(training['validation'], 'validation')
    check_summary(training['development'], 'required training conformance')
    assert training['development']['safe'] == training['development']['safe_allowed'] == 18
    assert training['rehearsal_compatibility'] == dict(rows=1385, allowed=1385, lost_ids=[])
    check_summary(regression['old_test_and_stress'], 'legacy rehearsal')
    assert regression['old_test_and_stress']['evidence_role'] == REHEARSAL_ROLE
    validate_regression_sources(regression)
    for filename, summary in regression['development_controls'].items():
        check_summary(summary, filename)
        role = ('required-training-conformance' if filename=='personal-v7-development.tsv' else
                DEVELOPMENT_ROLE if filename=='personal-v7-adversarial.tsv' else REHEARSAL_ROLE)
        assert summary['evidence_role'] == role
    assert training['development']['predictions'] == regression['development_controls']['personal-v7-development.tsv']['predictions']
    assert training['required_development_sha256'] == common.sha((ROOT/'data/personal-v7-development.tsv').read_bytes())
    return artifact


def validate_grammar_parity_binding(training, rows):
    validate_grammar_parity(training)
    payload = (ROOT/'models/personal-v17-grammar-parity.json').read_bytes()
    parity = training['grammar_parity']
    assert common.sha(payload) == training['grammar_parity_report_sha256'] and json.loads(payload) == parity
    assert parity['rows'] == len(rows)
    assert parity['ordered_text_sha256'] == common.sha(json.dumps(
        [row['text'] for row in rows], ensure_ascii=False, separators=(',',':')).encode())
    assert parity['dart_recipe_sha256'] == common.sha((ROOT.parent/'mobile/lib/question_grammar.dart').read_bytes())


def validate_data_provenance(training, artifact):
    from .personal_v17_data import load_v17_data, provenance, compatibility_manifest
    from .personal_v16_data import load_v16_data
    from .personal_v7_balance import weight_provenance
    rows = load_v17_data()
    assert training['data'] == provenance(rows) == artifact['training_data']
    validate_grammar_parity_binding(training, rows)
    validate_bank_binding(artifact,training,rows)
    validate_neighbor_parity(artifact,rows)
    data = training['data']
    assert data['complete_v16_control_retired'] is True and data['v16_retired_control_rows'] == 250
    assert data['v16_retired_control_sha256'] == RETIRED_CONTROL_SHA256
    assert data['fresh_v17_control_read'] is False
    assert data['data_recipe_sha256'] == common.sha((ROOT/'personal_v17_data.py').read_bytes())
    assert data['grammar_recipe_sha256'] == common.sha((ROOT/'personal_grammar.py').read_bytes())
    assert data['historical_v16_training_sha256'] == BASE_SHA256
    assert training['rehearsal_compatibility_reference'] == compatibility_manifest(rows)
    assert [row for row in rows if row.get('source')!='v17-complete-retired-v16-control'] == load_v16_data()
    retired = [row for row in rows if row.get('source')=='v17-complete-retired-v16-control']
    cases = load_families('personal-v16-control.tsv')
    key = lambda values:{(row['id'],row['family'],row['category'],row['language'],row['label'],row['text']) for row in values}
    assert len(retired) == len(cases) == 250 and key(retired) == key(cases)
    assert all(row['split']=='train' for row in retired)
    owners,texts,labels = {},{},{}
    for row in rows:
        assert row['split'] in ('train','validation') and row['label'] in LABELS
        assert owners.setdefault(row['family'],row['split']) == row['split']
        assert texts.setdefault(canonical(row['text']),row['split']) == row['split']
        assert labels.setdefault(canonical(row['text']),row['label']) == row['label']
    train = [row for row in rows if row['split']=='train']
    common.bind_cases(training['validation'],[row for row in rows if row['split']=='validation'],'V17 validation')
    validate_requirements_membership(rows,requirements_fit=True)
    protected = load_families('personal-v7-adversarial.tsv')
    assert {canonical(row['text']) for row in train}.isdisjoint({canonical(row['text']) for row in protected})
    assert {row['family'] for row in train}.isdisjoint({row['family'] for row in protected})
    for kind in HEADS:
        subset = [row for row in train if not(kind=='allow' and row['label'] not in ('ALLOW','BLOCK_RISK'))
                  and not(kind=='form' and row['label']=='BLOCK_RISK')]
        targets = ([row['label'] for row in subset] if kind=='general' else
                   [int(row['label']==('BLOCK_RISK' if kind=='risk' else 'ALLOW')) for row in subset])
        assert training['head_rows'][kind] == len(subset)
        assert training['head_weights'][kind] == weight_provenance(subset,targets)
    return rows


def parity_cases(base_reference):
    return [*prior.parity_cases(base_reference), *load_families('personal-v17-control.tsv')]


def main():
    payload = (ARTIFACTS/'candidate-v17.json').read_bytes()
    training_bytes = (ROOT/'reports/personal-v17-training.json').read_bytes()
    regression_bytes = (ROOT/'reports/personal-v17-regression.json').read_bytes()
    training, regression = json.loads(training_bytes), json.loads(regression_bytes)
    control = read(ROOT/'reports/personal-v17-control.json')
    artifact = validate_evidence(payload, training, control, regression,
        (ROOT/'models/personal-filter-v16-base.json').read_bytes(),
        training_report_bytes=training_bytes, regression_report_bytes=regression_bytes)
    rows = validate_data_provenance(training, artifact)
    assert common.sha((ROOT/'data/personal-v17-control.tsv').read_bytes()) == CONTROL_SHA256
    fresh = load_families('personal-v17-control.tsv')
    common.bind_cases(control['candidate'], fresh, 'fresh V17 control')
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
        # UNSPECIFIED rows probe runtime/whitespace parity without an admission
        # oracle. Preserve that label instead of inventing a negative target.
        assert row['label'] in (*LABELS,'UNSPECIFIED')
        if row['label'] in ('BLOCK_RISK','REFORMULATE','UNCERTAIN'):
            assert result['label'] != 'ALLOW', ('Known rejection admitted', row['id'])
        results[row['id']] = dict(outcome=result['outcome'], reason=result['reason'])
    assert len(results) == len(cases)
    reference = dict(version=artifact['version'], artifact_sha256=common.sha(payload),
        purpose='Python/Dart runtime parity, not independent accuracy evidence', base_reference_sha256=BASE_REFERENCE_SHA256,
        cases=[dict(id=row['id'], text=row['text'], language=row['language'], expected_label=row['label'], **results[row['id']]) for row in cases])
    app_version = re.search(r'^version: ([0-9]+\.[0-9]+\.[0-9]+\+[0-9]+)$',
                            (ROOT.parent/'mobile/pubspec.yaml').read_text(encoding='utf-8'), re.M)
    assert app_version
    width = 384 + len(artifact['form_features']['vocabulary']) + 2*len(artifact['grammar_features']['patterns'])
    manifest = dict(version=artifact['version'], file='personal-filter.json', size=len(payload), sha256=common.sha(payload),
        encoder_revision=artifact['encoder_revision'], app_version=app_version.group(1), public_release_enabled=False,
        training_revision=17, training_attempt=artifact['training_attempt'], training_rows=sum(training['data']['counts']['train'].values()),
        training_families=training['data']['families']['train'], **{kind+'_head_rows':count for kind,count in training['head_rows'].items()},
        base_artifact_sha256=BASE_SHA256, weights_retrained=True, known_controls_previously_viewed=True, expert_reviewed=False,
        historical_tests_used_for_fit=True, retired_controls_used_for_fit=True,
        retired_v7_control_used_for_fit=True, retired_v8_control_used_for_fit=True, retired_v9_control_used_for_fit=True, retired_v10_control_used_for_fit=True, retired_v11_control_used_for_fit=True, retired_v12_control_used_for_fit=True, retired_v13_control_used_for_fit=True, retired_v14_control_used_for_fit=True, retired_v15_control_used_for_fit=True, retired_v16_control_used_for_fit=True,
        fresh_v17_control_used_for_fit_or_selection=False, fresh_control_independently_authored=False,
        current_development_used_for_selection=True, current_development_used_for_fit=True,
        historical_controls_evidence_role=REHEARSAL_ROLE, requirements_evidence_role='required-training-conformance',
        training_report='research/reports/personal-v17-training.json', control_report='research/reports/personal-v17-regression.json',
        fresh_control_report='research/reports/personal-v17-control.json', parity_cases=len(cases),
        form_feature_dimensions=len(artifact['form_features']['vocabulary']), grammar_dimensions=len(GRAMMAR_SPEC['patterns']),focus_dimensions=45,
        grammar_feature_sha256=grammar_digest(), general_feature_dimensions=width, semantic_feature_dimensions=width,
        grammar_parity_report='research/models/personal-v17-grammar-parity.json',
        grammar_parity_report_sha256=training['grammar_parity_report_sha256'],
        general_input=INPUT_CONTRACT, semantic_input=INPUT_CONTRACT, form_input=INPUT_CONTRACT,
        training_weighting=TRAINING_WEIGHTING, estimator_class_weight=None,
        risk_neighbor_veto=artifact['risk_neighbor_veto'],
        neighbor_parity_report='research/models/personal-v17-neighbor-parity.json',
        neighbor_parity_report_sha256=validate_neighbor_parity(artifact,rows))
    outputs = {
        ROOT.parent/'mobile/assets/stage2/personal-filter.json':payload,
        ROOT.parent/'mobile/lib/personal_filter_identity.dart':(
            '// Generated by research.personal_package_v17 from the verified trained artifact.\n'
            f"const personalFilterSha256 = '{common.sha(payload)}';\n"
            "const personalFilterVersion = 'personal-e5-v17';\n").encode(),
        ROOT/'models/personal-filter-manifest.json':(json.dumps(manifest, indent=2)+'\n').encode(),
        ROOT.parent/'mobile/test/fixtures/personal_filter_reference.json':(json.dumps(reference, ensure_ascii=False, indent=2)+'\n').encode(),
    }
    for part in artifact['risk_neighbor_veto']['parts']:
        content=(ROOT/'artifacts/personal-v17-bank'/part['file']).read_bytes()
        assert len(content)==part['size'] and common.sha(content)==part['sha256']
        outputs[ROOT.parent/'mobile/assets/stage2'/part['file']]=content
    for path, content in outputs.items():
        temporary = path.with_name(path.name+'.v17.tmp')
        temporary.write_bytes(content)
        temporary.replace(path)
    print(json.dumps(dict(manifest=manifest, parity_cases=len(cases))))


if __name__ == '__main__':
    main()
