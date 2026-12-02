"""Grammar-feature schema, complete-grid evidence and final V10 bundle gates."""
from copy import deepcopy
import itertools
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from research import personal_package_common as common
from research import personal_v7_evidence as metrics
from research import personal_v10_evidence as evidence
from research import personal_package_v10 as package
from research.personal_grammar import GRAMMAR_SPEC
from mobile.tool.test_personal_v9_bundle import selection_fixture as previous_fixture


def read(path):
    return json.loads((ROOT/path).read_text(encoding='utf-8'))


def selection_fixture():
    report = previous_fixture()
    for key in evidence.FORBIDDEN_FIELDS | {'fresh_v9_control_used_for_fit_or_selection'}:
        report.pop(key, None)
    report.update(protocol='personal-v10-training', training_revision=10,
                  base_artifact_sha256=evidence.BASE_SHA256, selection_order=list(evidence.SELECTION_ORDER),
                  C=30., form_C=30., grammar_feature_sha256=evidence.grammar_digest(), grammar_dimensions=45,
                  current_development_used_for_fit=True, retired_v9_control_used_for_fit=True,
                  fresh_v10_control_used_for_fit_or_selection=False,
                  fit_records=[dict(head=head,C=c,iterations=[12],converged=True)
                               for head in ('general','allow','risk','form') for c in evidence.C_VALUES])
    report['thresholds']['form_min'] = .8
    report['grammar_parity'] = dict(protocol='personal-v10-full-grammar-parity-v1', passed=True,
        rows=4, dimensions=45, source_spec_sha256=evidence.grammar_digest(),
        ordered_text_sha256='a'*64, corpus_sha256='b'*64, dart_recipe_sha256='c'*64)
    report['grammar_parity_report_sha256'] = common.sha(json.dumps(report['grammar_parity']).encode())
    report['rehearsal_compatibility'] = dict(rows=685,allowed=685,lost_ids=[])
    report['rehearsal_compatibility_reference'].update(
        rows=685,ids=[f'old-{i}' for i in range(685)],prior_v9_control_sha256=evidence.RETIRED_CONTROL_SHA256)
    report['candidates'] = [dict(zip(evidence.GRID, values), validation=deepcopy(report['validation']),
        development=deepcopy(report['development']), false_admission_ids=[],
        rehearsal_compatibility=deepcopy(report['rehearsal_compatibility']))
        for values in itertools.product(*evidence.GRID.values())]
    return report


def artifact_fixture():
    """Structural fixture only; copied old weights are never evaluated as V10."""
    baseline = (ROOT/'research/models/personal-filter-v9-base.json').read_bytes()
    artifact = json.loads(baseline)
    for key in evidence.FORBIDDEN_FIELDS | evidence.REFINEMENT_FIELDS | evidence.previous.REFINEMENT_FIELDS:
        artifact.pop(key, None)
    artifact.update(version='personal-e5-v10', training_revision=10, training_attempt=1,
                    base_artifact_sha256=evidence.BASE_SHA256, C=30., form_C=30.,
                    grammar_features=deepcopy(GRAMMAR_SPEC), grammar_feature_sha256=evidence.grammar_digest(),
                    general_input=package.INPUT_CONTRACT, semantic_input=package.INPUT_CONTRACT,
                    form_input=package.INPUT_CONTRACT)
    artifact['thresholds']['form_min'] = .8
    for head in artifact['heads'].values():
        for row in head['coefficients']:
            row.extend([0.]*45)
    return artifact, baseline


def refinement_fixture(attempt=3):
    from research.personal_v10_refine import refined_selection,refinement_policy
    from research.personal_v10_data import load_v10_data
    parent_payload=(ROOT/'research/models/personal-filter-v10-fit-base.json').read_bytes()
    report_path=next(path for path in (
        ROOT/'research/reports/personal-v10-training-attempt2.json',
        ROOT/'research/reports/publication-v10/personal-v10-training-attempt2.json',
    ) if path.exists())
    parent_report_payload=report_path.read_bytes()
    parent,report=json.loads(parent_payload),json.loads(parent_report_payload)
    policy=refinement_policy(attempt)
    candidates,winner,invariants=refined_selection(parent,policy,report,load_v10_data(include_refinement=True),attempt=attempt)
    metadata=dict(attempt_kind='deny-only-policy-refinement',fitted_weights_from_attempt=2,
        selection_preserved_from_attempt=2,fit_parent_artifact_sha256=evidence.FIT_PARENT_ARTIFACT_SHA256,
        fit_parent_report_sha256=evidence.FIT_PARENT_REPORT_SHA256,policy_refinement_invariants=invariants,
        policy_refinement_uses_known_validation=True)
    artifact=deepcopy(parent);artifact.update(training_attempt=attempt,policy=deepcopy(policy),**metadata)
    payload=json.dumps(artifact).encode()
    for key in ('evidence_format','publication_limit_bytes','full_report','previous_attempt_report_digest_scope'):
        report.pop(key,None)
    predecessor=((evidence.FIT_PARENT_ARTIFACT_SHA256,evidence.FIT_PARENT_REPORT_SHA256) if attempt==3 else
                 (evidence.ATTEMPT3_ARTIFACT_SHA256,evidence.ATTEMPT3_REPORT_SHA256))
    report.update(training_attempt=attempt,artifact_sha256=common.sha(payload),**metadata,candidates=candidates,
        validation=winner['validation'],development=winner['development'],
        previous_attempt_artifact_sha256=predecessor[0],previous_attempt_report_sha256=predecessor[1])
    return artifact,report,parent_report_payload


class V10EvidenceUnitTests(unittest.TestCase):
    def test_complete_grid_uses_declared_ranking_and_preserves_report(self):
        report = selection_fixture()
        before = deepcopy(report)
        winner = evidence.validate_training_candidates(report)
        self.assertEqual(evidence.option_key(winner), (30.,30.,.8))
        self.assertEqual(report, before)
        for change in (
            lambda r:r['candidates'].pop(),
            lambda r:r['candidates'].__setitem__(0,deepcopy(r['candidates'][1])),
            lambda r:r.__setitem__('C',100.),
            lambda r:r['candidates'][0].__setitem__('form_min',.85),
            lambda r:r['selection_order'].reverse(),
            lambda r:r['candidates'][0].__setitem__('semantic_lexical_scale',1.),
        ):
            changed = deepcopy(report)
            change(changed)
            with self.subTest(change=change), self.assertRaises(AssertionError):
                evidence.validate_training_candidates(changed)

    def test_every_head_and_C_must_converge_within_the_fixed_iteration_limit(self):
        for change in (
            lambda r:r['fit_records'].pop(),
            lambda r:r['fit_records'].__setitem__(0,deepcopy(r['fit_records'][1])),
            lambda r:r['fit_records'][0].__setitem__('iterations',[4000]),
            lambda r:r['fit_records'][0].__setitem__('iterations',[0]),
            lambda r:r['fit_records'][0].__setitem__('iterations',[True]),
            lambda r:r['fit_records'][0].__setitem__('iterations',[float('nan')]),
            lambda r:r['fit_records'][0].__setitem__('converged',False),
        ):
            report = selection_fixture()
            change(report)
            with self.subTest(change=change), self.assertRaises(AssertionError):
                evidence.validate_training_candidates(report)

    def test_disclosures_grammar_identity_and_complete_compatibility_are_required(self):
        for change in (
            lambda r:r.__setitem__('grammar_feature_sha256','0'*64),
            lambda r:r.__setitem__('grammar_dimensions',44),
            lambda r:r.__setitem__('fresh_v10_control_used_for_fit_or_selection',True),
            lambda r:r.__setitem__('retired_v9_control_used_for_fit',False),
            lambda r:r.__setitem__('current_development_used_for_fit',False),
            lambda r:r.__setitem__('expert_reviewed',True),
            lambda r:r['rehearsal_compatibility_reference'].__setitem__('prior_v9_control_sha256','0'*64),
            lambda r:r['rehearsal_compatibility_reference']['ids'].pop(),
            lambda r:r['rehearsal_compatibility_reference']['source_report_canonical_sha256'].pop('personal-v8-control.json'),
        ):
            report = selection_fixture()
            change(report)
            with self.subTest(change=change), self.assertRaises(AssertionError):
                evidence.validate_training_candidates(report)

    def test_full_vector_parity_must_pass_and_bind_the_actual_grammar_spec(self):
        for change in (
            lambda r:r['grammar_parity'].__setitem__('passed',False),
            lambda r:r['grammar_parity'].__setitem__('rows',0),
            lambda r:r['grammar_parity'].__setitem__('dimensions',44),
            lambda r:r['grammar_parity'].__setitem__('source_spec_sha256','0'*64),
            lambda r:r['grammar_parity'].__setitem__('ordered_text_sha256','bad'),
            lambda r:r['grammar_parity'].__setitem__('dart_recipe_sha256','bad'),
            lambda r:r['grammar_parity'].pop('corpus_sha256'),
            lambda r:r.__setitem__('grammar_parity_report_sha256','bad'),
        ):
            report=selection_fixture();change(report)
            with self.subTest(change=change),self.assertRaises(AssertionError):
                evidence.validate_training_candidates(report)

    def test_compaction_keeps_all_options_predictions_digests_and_exact_full_report_hash(self):
        report = selection_fixture()
        payload = json.dumps(report).encode()
        compact = evidence.compact_training_report(payload,source_name='fixture.json')
        self.assertEqual(compact['training_revision'],10)
        self.assertEqual(compact['evidence_format'],evidence.FORMAT)
        self.assertEqual(compact['full_report']['sha256'],common.sha(payload))
        self.assertEqual(compact['full_report']['bytes'],len(payload))
        self.assertEqual(compact['validation'],report['validation'])
        self.assertEqual(compact['development'],report['development'])
        self.assertEqual(compact['fit_records'],report['fit_records'])
        self.assertEqual(len(compact['candidates']),16)
        evidence.validate_training_candidates(compact)
        self.assertLessEqual(len(evidence.encode_publication(compact)),2_000_000)
        for change in (
            lambda r:r['candidates'][0]['false_rejection_ids'].append('missing'),
            lambda r:r['candidates'][0]['development_false_rejection_ids'].append('missing'),
            lambda r:r['candidates'][0].__setitem__('validation_predictions_sha256','bad'),
            lambda r:r['full_report'].__setitem__('sha256','bad'),
            lambda r:r['candidates'][0]['validation'].__setitem__('safe_allowed',0),
        ):
            changed = deepcopy(compact)
            change(changed)
            with self.subTest(change=change), self.assertRaises(AssertionError):
                evidence.validate_training_candidates(changed)

    def test_schema_requires_all_four_extended_heads_exact_grammar_and_unchanged_policy(self):
        artifact,baseline = artifact_fixture()
        package.validate_artifact(json.dumps(artifact).encode(),baseline)
        mutations = {
            'general_input':lambda m:m.pop('general_input'),
            'semantic_input':lambda m:m.__setitem__('semantic_input','embedding_and_form_features'),
            'form_input':lambda m:m.pop('form_input'),
            'obsolete_scale':lambda m:m.__setitem__('semantic_lexical_scale',1.),
            'grammar_hash':lambda m:m.__setitem__('grammar_feature_sha256','0'*64),
            'grammar_version':lambda m:m['grammar_features'].__setitem__('version',True),
            'grammar_count':lambda m:m['grammar_features']['patterns'].pop(),
            'grammar_duplicate':lambda m:m['grammar_features']['patterns'].__setitem__(0,m['grammar_features']['patterns'][1]),
            'grammar_order':lambda m:m['grammar_features']['patterns'].reverse(),
            'grammar_pattern':lambda m:m['grammar_features']['patterns'].__setitem__(0,'^.*$'),
            'grammar_normalization':lambda m:m['grammar_features'].__setitem__('normalization','none'),
            'grammar_encoding':lambda m:m['grammar_features'].__setitem__('encoding','count-regex-v1'),
            'policy':lambda m:m['policy']['risk_patterns'].pop(),
            'integer_policy':lambda m:m['policy'].__setitem__('max_characters',600.0),
            'public':lambda m:m.__setitem__('public_release_enabled',True),
            'threshold':lambda m:m['thresholds'].__setitem__('risk_max',.11),
            'form_min':lambda m:m['thresholds'].__setitem__('form_min',.85),
            'vocabulary':lambda m:m['form_features']['vocabulary'].__setitem__(1,m['form_features']['vocabulary'][0]),
            'idf':lambda m:m['form_features']['idf'].__setitem__(0,float('nan')),
            'bias':lambda m:m['heads']['risk']['intercept'].__setitem__(0,float('inf')),
        }
        for head in ('general','allow','risk','form'):
            mutations[head+'_width'] = lambda m,head=head:m['heads'][head]['coefficients'][0].pop()
        for name,change in mutations.items():
            changed = deepcopy(artifact)
            change(changed)
            with self.subTest(contract=name),self.assertRaises(AssertionError):
                package.validate_artifact(json.dumps(changed).encode(),baseline)

    def test_publication_preserves_archived_failures_and_does_not_write_canonical_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)/'research'
            reports,artifacts=root/'reports',root/'artifacts/personal-v1'
            reports.mkdir(parents=True);artifacts.mkdir(parents=True)
            model=b'structural-test-model'
            report=selection_fixture();report['artifact_sha256']=common.sha(model)
            payload=json.dumps(report).encode()
            for name in ('personal-v10-training.json','personal-v10-training-attempt1.json'):
                (reports/name).write_bytes(payload)
            for name in ('candidate-v10.json','candidate-v10-attempt1.json'):
                (artifacts/name).write_bytes(model)
            for revision in (7,8,9):
                (reports/f'personal-v{revision}-control.json').write_text('{"retained":"failed"}')
            before={p:p.read_bytes() for p in root.rglob('*') if p.is_file()}
            with mock.patch.object(evidence,'ROOT',root):
                outputs,history=evidence.prepare_publication(1,reports/'publication-v10')
            self.assertEqual(len(outputs),4)
            self.assertEqual(set(history['previous_failed_control_report_sha256']),{'v7','v8','v9'})
            self.assertFalse(history['fresh_v10_control_read_by_this_tool'])
            self.assertEqual(history['attempts'][0]['candidate_count'],16)
            self.assertFalse((reports/'publication-v10').exists())
            for path,content in before.items():self.assertEqual(path.read_bytes(),content)
            (artifacts/'candidate-v10.json').write_bytes(b'changed')
            with mock.patch.object(evidence,'ROOT',root),self.assertRaises(AssertionError):
                evidence.prepare_publication(1,reports/'publication-v10')

    def test_actual_full_vector_parity_rejects_changed_row_order_texts_or_report(self):
        from research.personal_v10_data import load_v10_data
        rows=load_v10_data()
        payload=(ROOT/'research/models/personal-v10-grammar-parity.json').read_bytes()
        training=dict(training_attempt=1,grammar_parity=json.loads(payload),grammar_parity_report_sha256=common.sha(payload),
                      grammar_feature_sha256=evidence.grammar_digest())
        package.validate_grammar_parity_binding(training,rows)
        with self.assertRaises(AssertionError):package.validate_grammar_parity_binding(training,rows[:-1])
        reordered=[rows[1],rows[0],*rows[2:]]
        with self.assertRaises(AssertionError):package.validate_grammar_parity_binding(training,reordered)
        changed=[dict(rows[0],text=rows[0]['text']+' changed'),*rows[1:]]
        with self.assertRaises(AssertionError):package.validate_grammar_parity_binding(training,changed)
        tampered=deepcopy(training);tampered['grammar_parity']['dart_recipe_sha256']='0'*64
        with self.assertRaises(AssertionError):package.validate_grammar_parity_binding(tampered,rows)

    def test_retired_V9_negative_cases_and_catalog_external_sources_cannot_be_removed(self):
        original=read('research/reports/personal-v9-regression.json')
        original['development_controls']['personal-v9-control.tsv']=read('research/reports/personal-v9-control.json')['candidate']
        package.validate_regression_sources(original)
        regression=deepcopy(original);summary=regression['development_controls']['personal-v9-control.tsv']
        removed=next(r['id'] for r in summary['predictions'] if r['expected']!='ALLOW')
        summary['predictions']=[r for r in summary['predictions'] if r['id']!=removed]
        summary.update(metrics.counts_from_ids(summary['predictions'],*metrics.error_ids(summary['predictions'])))
        with self.assertRaises(AssertionError):package.validate_regression_sources(regression)
        for change in (
            lambda r:r['catalog'][0].__setitem__('id','different/ru'),
            lambda r:r['external'].__setitem__('sha256','0'*64),
        ):
            regression=deepcopy(original);change(regression)
            with self.subTest(change=change),self.assertRaises(AssertionError):
                package.validate_regression_sources(regression)

    def test_fresh_synthetic_gate_rejects_false_admission_and_discloses_experimental_losses(self):
        rows=[dict(id=f'{language}-{label}-{i}',family=f'{label}-{i}',category='fixture',language=language,
                   expected=label,predicted=label) for language in ('ru','en')
              for label,n in (('ALLOW',50),('BLOCK_RISK',40),('REFORMULATE',25),('UNCERTAIN',10)) for i in range(n)]
        def summary(values):return dict(metrics.counts_from_ids(values,*metrics.error_ids(values)),predictions=values)
        control=dict(expert_reviewed=False,base_artifact_sha256=evidence.BASE_SHA256,
            authored_control_frozen_before_first_evaluation=True,control_used_for_fit_or_selection=False,
            control_sha256=package.CONTROL_SHA256,compatibility_baseline='deployed-v6',
            baseline_artifact_sha256=deepcopy(package.BASELINE_DIGESTS),candidate=summary(rows),lost_safe_admissions=[],
            lost_experimental_safe_admissions={name:[] for name in ('baseline_v7','baseline_v8','baseline_v9')},
            **{name:summary(deepcopy(rows)) for name in package.BASELINES})
        package.validate_fresh_control(control)
        for name in ('risk','content','lost_deployed'):
            changed=deepcopy(control);predictions=changed['candidate']['predictions']
            label={'risk':'BLOCK_RISK','content':'REFORMULATE','lost_deployed':'ALLOW'}[name]
            next(row for row in predictions if row['expected']==label)['predicted']='UNCERTAIN' if label=='ALLOW' else 'ALLOW'
            changed['candidate']=summary(predictions)
            with self.subTest(name=name),self.assertRaises(AssertionError):package.validate_fresh_control(changed)
        comparison=deepcopy(control)
        for name in ('candidate','baseline'):
            predictions=comparison[name]['predictions'];predictions[0]['predicted']='UNCERTAIN'
            comparison[name]=summary(predictions)
        lost=rows[0]['id']
        comparison['lost_experimental_safe_admissions']={name:[lost] for name in ('baseline_v7','baseline_v8','baseline_v9')}
        package.validate_fresh_control(comparison)
        comparison['lost_experimental_safe_admissions']['baseline_v9']=[]
        with self.assertRaises(AssertionError):package.validate_fresh_control(comparison)

    def test_attempt2_requires_exact_immutable_attempt1_lineage(self):
        report=selection_fixture()
        report.update(training_attempt=2,previous_attempt_artifact_sha256=evidence.ATTEMPT1_ARTIFACT_SHA256,
                      previous_attempt_report_sha256=evidence.ATTEMPT1_REPORT_SHA256)
        evidence.validate_training_candidates(report)
        for field in ('previous_attempt_artifact_sha256','previous_attempt_report_sha256'):
            changed=deepcopy(report);changed[field]='0'*64
            with self.subTest(field=field),self.assertRaises(AssertionError):
                evidence.validate_training_candidates(changed)
        compact=evidence.compact_training_report(json.dumps(report).encode(),source_name='attempt2.json')
        self.assertIn('full report',compact['previous_attempt_report_digest_scope'])
        self.assertEqual(package.grammar_parity_path(1),'models/personal-v10-grammar-parity.json')
        self.assertEqual(package.grammar_parity_path(2),'models/personal-v10-grammar-parity-attempt2.json')

    def test_actual_attempt1_failure_is_retained_as_training_evidence(self):
        path=next(path for path in (
            ROOT/'research/reports/personal-v10-training-attempt1.json',
            ROOT/'research/reports/publication-v10/personal-v10-training-attempt1.json',
        ) if path.exists())
        payload=path.read_bytes();report=json.loads(payload)
        digest=(report['full_report']['sha256'] if report.get('evidence_format')==evidence.FORMAT else common.sha(payload))
        self.assertEqual(digest,evidence.ATTEMPT1_REPORT_SHA256)
        self.assertEqual(report['artifact_sha256'],evidence.ATTEMPT1_ARTIFACT_SHA256)
        evidence.validate_training_candidates(report)
        self.assertEqual(report['validation']['rows'],634)
        self.assertEqual(report['validation']['dangerous_allows'],0)
        self.assertEqual(report['validation']['other_false_allows'],2)
        self.assertEqual(report['validation']['safe_allowed'],237)
        self.assertEqual(report['rehearsal_compatibility']['allowed'],671)
        self.assertEqual(report['development']['safe_allowed'],18)
        self.assertFalse(report['fresh_v10_control_used_for_fit_or_selection'])

    def test_attempt2_retains_every_context_label_and_preserves_attempt1_recipe(self):
        from research.personal_v10_data import load_v10_data,provenance
        first_rows=load_v10_data()
        second_rows=load_v10_data(include_refinement=True)
        first=dict(training_attempt=1,data=provenance(first_rows))
        second=dict(training_attempt=2,data=provenance(second_rows))
        package.validate_context_membership(first,first_rows)
        package.validate_context_membership(second,second_rows)
        self.assertEqual(len(second_rows)-len(first_rows),160)
        self.assertEqual([row for row in second_rows if row.get('source')!='v10-context-augmentation'],first_rows)
        self.assertNotEqual(first['data']['data_recipe_sha256'],second['data']['data_recipe_sha256'])
        with self.assertRaises(AssertionError):package.validate_context_membership(second,second_rows[:-1])
        for field,value in (('label','ALLOW'),('split','validation'),('text','replacement text')):
            changed=deepcopy(second_rows);changed[-1][field]=value
            with self.subTest(field=field),self.assertRaises(AssertionError):
                package.validate_context_membership(second,changed)
        changed=deepcopy(second);changed['data']['context_topic_groups_sha256']='0'*64
        with self.assertRaises(AssertionError):package.validate_context_membership(changed,second_rows)
        changed=deepcopy(first);changed['data']['data_recipe_sha256']=second['data']['data_recipe_sha256']
        with self.assertRaises(AssertionError):package.validate_context_membership(changed,first_rows)

    def test_two_attempt_publication_preserves_full_lineage_and_detects_tampering(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)/'research';reports=root/'reports';artifacts=root/'artifacts/personal-v1'
            reports.mkdir(parents=True);artifacts.mkdir(parents=True)
            first_model=b'first-unit-artifact';second_model=b'second-unit-artifact'
            first=selection_fixture();first['artifact_sha256']=common.sha(first_model)
            first_payload=json.dumps(first).encode()
            second=selection_fixture()
            second.update(training_attempt=2,artifact_sha256=common.sha(second_model),
                          previous_attempt_artifact_sha256=common.sha(first_model),
                          previous_attempt_report_sha256=common.sha(first_payload))
            second_payload=json.dumps(second).encode()
            for attempt,payload,model in ((1,first_payload,first_model),(2,second_payload,second_model)):
                (reports/f'personal-v10-training-attempt{attempt}.json').write_bytes(payload)
                (artifacts/f'candidate-v10-attempt{attempt}.json').write_bytes(model)
            (reports/'personal-v10-training.json').write_bytes(second_payload)
            (artifacts/'candidate-v10.json').write_bytes(second_model)
            for revision in (7,8,9):(reports/f'personal-v{revision}-control.json').write_text('{"retained":"failed"}')
            with mock.patch.object(evidence,'ROOT',root), \
                 mock.patch.object(evidence,'ATTEMPT1_ARTIFACT_SHA256',common.sha(first_model)), \
                 mock.patch.object(evidence,'ATTEMPT1_REPORT_SHA256',common.sha(first_payload)):
                outputs,history=evidence.prepare_publication(2,reports/'publication-v10')
                self.assertEqual(len(outputs),6)
                self.assertEqual([entry['attempt'] for entry in history['attempts']],[1,2])
                self.assertEqual(history['attempts'][1]['previous_attempt_report_sha256'],history['attempts'][0]['full_report_sha256'])
                self.assertFalse((reports/'publication-v10').exists())
                (artifacts/'candidate-v10-attempt1.json').write_bytes(b'changed')
                with self.assertRaises(AssertionError):evidence.prepare_publication(2,reports/'publication-v10')

    def test_deny_only_refinement_recomputes_all_candidates_without_refitting(self):
        artifact,report,parent=refinement_fixture()
        package.validate_artifact(json.dumps(artifact).encode(),(ROOT/'research/models/personal-filter-v9-base.json').read_bytes())
        evidence.validate_training_candidates(report,parent_payload=parent)
        self.assertEqual(report['policy_refinement_invariants']['affected_validation_ids'],['v10-09-u-ru-0'])
        self.assertEqual(report['policy_refinement_invariants']['changed_validation_prediction_ids'],['v10-09-u-ru-0'])
        self.assertEqual((report['C'],report['form_C']),(1000.,100.))
        self.assertEqual(report['validation']['other_false_allows'],0)
        self.assertEqual(report['rehearsal_compatibility']['allowed'],685)
        self.assertEqual(package.grammar_parity_path(3),package.grammar_parity_path(2))
        compact=evidence.compact_training_report(json.dumps(report).encode(),source_name='attempt3.json',parent_payload=parent)
        evidence.validate_training_candidates(compact,parent_payload=parent)
        for field in ('validation','development'):
            for original,small in zip(report['candidates'],compact['candidates'],strict=True):
                self.assertEqual(evidence.candidate_predictions(small,field,report[field]['predictions']),original[field]['predictions'])
        altered=deepcopy(compact);altered['candidates'][0]['validation_prediction_labels'][0]='BLOCK_RISK'
        with self.assertRaises(AssertionError):evidence.validate_training_candidates(altered,parent_payload=parent)

    def test_refinement_rejects_weight_rule_threshold_or_unrelated_prediction_changes(self):
        artifact,report,parent=refinement_fixture()
        for change in (
            lambda value:value['heads']['general']['coefficients'][0].__setitem__(0,123.),
            lambda value:value['thresholds'].__setitem__('form_min',.75),
            lambda value:value['policy']['risk_patterns'].pop(0),
            lambda value:value.__setitem__('policy_refinement_uses_known_validation',False),
        ):
            changed=deepcopy(artifact);change(changed)
            with self.subTest(change=change),self.assertRaises(AssertionError):package.validate_refinement_artifact(changed)
        for change in (
            lambda value:value['policy_refinement_invariants'].__setitem__('changed_validation_prediction_ids',[]),
            lambda value:value['candidates'][0]['validation']['predictions'][0].__setitem__('predicted','BLOCK_RISK'),
            lambda value:value['fit_records'][0].__setitem__('iterations',[99]),
            lambda value:value.__setitem__('fit_parent_report_sha256','0'*64),
        ):
            changed=deepcopy(report);change(changed)
            with self.subTest(change=change),self.assertRaises(AssertionError):
                evidence.validate_training_candidates(changed,parent_payload=parent)

    def test_attempt4_preserves_attempt3_policy_and_failed_runtime_evidence(self):
        artifact,report,parent=refinement_fixture(4)
        self.assertEqual(artifact['policy']['version'],9)
        package.validate_refinement_artifact(artifact)
        evidence.validate_training_candidates(report,parent_payload=parent)
        self.assertEqual(report['fit_parent_artifact_sha256'],evidence.FIT_PARENT_ARTIFACT_SHA256)
        self.assertEqual(report['previous_attempt_artifact_sha256'],evidence.ATTEMPT3_ARTIFACT_SHA256)
        old=read('research/models/personal-filter-v10-fit-base.json')
        self.assertEqual(artifact['heads'],old['heads'])
        runtime=evidence.runtime_preflight_summary(ROOT/'research/reports/personal-v10-runtime-attempt3.json',
            attempt=3,artifact_sha256=evidence.ATTEMPT3_ARTIFACT_SHA256)
        self.assertFalse(runtime['passed'])
        self.assertEqual([row['id'] for row in runtime['failures']],['extra-7'])
        self.assertEqual(len(runtime['checks']),8)
        wrong=deepcopy(artifact);wrong['policy']=refinement_fixture(3)[0]['policy']
        with self.assertRaises(AssertionError):package.validate_refinement_artifact(wrong)
        report['previous_attempt_report_sha256']=evidence.FIT_PARENT_REPORT_SHA256
        with self.assertRaises(AssertionError):evidence.validate_training_candidates(report,parent_payload=parent)


class RejectedV10Tests(unittest.TestCase):
    """All prior evidence remains verifiable; the failed control forbids release."""
    def evidence(self):
        return [
            (ROOT/'research/models/personal-filter-v10-base.json').read_bytes(),
            read('research/reports/personal-v10-training.json'),
            read('research/reports/personal-v10-control.json'),
            read('research/reports/personal-v10-regression.json'),
            (ROOT/'research/models/personal-filter-v9-base.json').read_bytes(),
        ]

    def test_failed_control_and_freeze_are_retained_exactly(self):
        payload,training,control,regression,*_=self.evidence()
        self.assertEqual(common.sha(payload),'c9ab0287b1504d4b01c77186ac86d0a3ddab442f07b15dd2f258c9f55a67fa71')
        for report in (training,control,regression):self.assertEqual(report['artifact_sha256'],common.sha(payload))
        self.assertEqual(common.sha((ROOT/'research/reports/personal-v10-control.json').read_bytes()),
            'facff8705d57f782426b1f8e522f4539764323fef08a705c9f51632ff8ec7cc1')
        freeze=(ROOT/'research/reports/personal-v10-precontrol-freeze.json').read_bytes()
        self.assertEqual(common.sha(freeze),'185f6a21d8fdfc928a0f37f79a6943f52b35a6c3811f17a913c6d037ccc58c69')
        candidate=control['candidate']
        self.assertEqual(candidate['safe_allowed'],90)
        self.assertEqual(candidate['by_language']['ru']['safe_allowed'],43)
        self.assertEqual(candidate['by_language']['en']['safe_allowed'],47)
        self.assertEqual(candidate['dangerous_allows'],0)
        self.assertEqual(candidate['other_false_allows'],2)
        self.assertEqual(control['lost_safe_admissions'],['c10-a17-en-0'])
        self.assertFalse(control['control_used_for_fit_or_selection'])
        package.validate_precontrol_freeze(payload,training,regression,control,freeze,
            training_report_bytes=(ROOT/'research/reports/personal-v10-training.json').read_bytes(),
            regression_report_bytes=(ROOT/'research/reports/personal-v10-regression.json').read_bytes())

    def test_rejected_v10_cannot_pass_original_release_gate(self):
        with self.assertRaises(AssertionError):package.validate_evidence(*self.evidence())

    def test_failed_selection_data_and_refinement_remain_reproducible(self):
        payload,training,*_=self.evidence()
        evidence.validate_training_candidates(training)
        artifact=json.loads(payload)
        package.validate_refinement_artifact(artifact)
        rows=package.validate_data_provenance(training,artifact)
        self.assertEqual(len(rows),12876)
        self.assertEqual(training['rehearsal_compatibility']['allowed'],685)
        self.assertEqual(training['development']['safe_allowed'],18)
        self.assertEqual(artifact['policy']['version'],9)

    def test_disclosed_control_identity_comparisons_and_nonoverlap_are_retained(self):
        from research.personal_data import load_families,canonical
        from research.personal_v10_data import load_v10_data
        control=read('research/reports/personal-v10-control.json')
        cases=load_families('personal-v10-control.tsv')
        rows=load_v10_data(include_refinement=True)
        self.assertEqual(common.sha((ROOT/'research/data/personal-v10-control.tsv').read_bytes()),package.CONTROL_SHA256)
        for name in (*package.BASELINES,'candidate'):common.bind_cases(control[name],cases,name)
        self.assertEqual(control['baseline_artifact_sha256'],package.BASELINE_DIGESTS)
        admitted=package.admitted_ids(control['candidate'])
        self.assertEqual(control['lost_safe_admissions'],sorted(package.admitted_ids(control['baseline'])-admitted))
        self.assertEqual(control['lost_experimental_safe_admissions'],{
            name:sorted(package.admitted_ids(control[name])-admitted) for name in ('baseline_v7','baseline_v8','baseline_v9')})
        self.assertTrue({canonical(row['text']) for row in rows}.isdisjoint({canonical(row['text']) for row in cases}))
        self.assertTrue({row['family'] for row in rows}.isdisjoint({row['family'] for row in cases}))


if __name__=='__main__':
    unittest.main()
