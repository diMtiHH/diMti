"""V9 scale-grid evidence, export schema and retained rejected experiment."""
from copy import deepcopy
import hashlib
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
from research import personal_v9_evidence as evidence
from research import personal_package_v9 as package
from research.personal_policy import NEXT_V9_POLICY
from mobile.tool.test_personal_v8_bundle import selection_fixture as previous_fixture


def read(path):
    return json.loads((ROOT/path).read_text(encoding='utf-8'))


def selection_fixture():
    report = previous_fixture()
    report.pop('fresh_v8_control_used_for_fit_or_selection')
    report.update(protocol='personal-v9-training', training_revision=9,
                  base_artifact_sha256=evidence.BASE_SHA256,
                  selection_order=list(evidence.SELECTION_ORDER), C=100., form_C=30.,
                  semantic_lexical_scale=0., form_embedding_scale=0.,
                  feature_scale_folding='coefficients-v1', folding_max_abs_error=0.,
                  retired_v8_control_used_for_fit=True,
                  fresh_v9_control_used_for_fit_or_selection=False)
    report['rehearsal_compatibility_reference']['source_report_canonical_sha256'] = {
        name:'d'*64 for name in evidence.COMPATIBILITY_SOURCES}
    report['folding_checks'] = [dict(head=head, C=c, scale=scale, max_abs_error=0.)
        for head, c_values in [('general', evidence.SEMANTIC_C), ('allow', evidence.SEMANTIC_C),
                               ('risk', evidence.SEMANTIC_C), ('form', evidence.FORM_C)]
        for c in c_values for scale in evidence.SCALES]
    report['candidates'] = [dict(zip(evidence.GRID, values),
        validation=deepcopy(report['validation']), development=deepcopy(report['development']),
        false_admission_ids=[], rehearsal_compatibility=deepcopy(report['rehearsal_compatibility']))
        for values in itertools.product(*evidence.GRID.values())]
    return report


def artifact_fixture():
    """Only a schema fixture: old coefficients must never be evaluated as V9."""
    baseline = (ROOT/'research/models/personal-filter-v8-base.json').read_bytes()
    artifact = json.loads(baseline)
    artifact.update(version='personal-e5-v9', training_revision=9, training_attempt=1,
                    base_artifact_sha256=evidence.BASE_SHA256, policy=deepcopy(NEXT_V9_POLICY),
                    C=100., form_C=30., semantic_lexical_scale=1., form_embedding_scale=1.,
                    feature_scale_folding='coefficients-v1')
    return artifact, baseline


def refinement_metadata():
    return dict(training_attempt=3, attempt_kind='deny-only-policy-refinement',
                fitted_weights_from_attempt=2, selection_frozen_from_attempt=2,
                fit_parent_artifact_sha256=evidence.FIT_PARENT_ARTIFACT_SHA256,
                fit_parent_report_sha256=evidence.FIT_PARENT_REPORT_SHA256,
                policy_refinement_invariants=deepcopy(evidence.REFINEMENT_INVARIANTS))


class V9EvidenceUnitTests(unittest.TestCase):
    def history_fixture(self, directory):
        root = Path(directory)/'research'
        reports, artifacts = root/'reports', root/'artifacts/personal-v1'
        reports.mkdir(parents=True)
        artifacts.mkdir(parents=True)
        previous_report = previous_artifact = None
        for attempt in (1, 2):
            artifact_payload = f'unit-test-artifact-{attempt}'.encode()
            report = selection_fixture()
            report.update(training_attempt=attempt, artifact_sha256=common.sha(artifact_payload),
                          current_development_used_for_fit=evidence.requirements_used_for_fit(attempt))
            if attempt > 1:
                report.update(previous_attempt_report_sha256=previous_report,
                              previous_attempt_artifact_sha256=previous_artifact)
            payload = json.dumps(report).encode()
            (reports/f'personal-v9-training-attempt{attempt}.json').write_bytes(payload)
            (artifacts/f'candidate-v9-attempt{attempt}.json').write_bytes(artifact_payload)
            previous_report, previous_artifact = common.sha(payload), report['artifact_sha256']
        (reports/'personal-v9-training.json').write_bytes(payload)
        (artifacts/'candidate-v9.json').write_bytes(artifact_payload)
        for version in (7, 8):
            (reports/f'personal-v{version}-control.json').write_text('{"fixture":"retained failed control"}')
        return root

    def test_complete_grid_preserves_report_and_uses_scale_ties_last(self):
        report = selection_fixture()
        before = deepcopy(report)
        winner = evidence.validate_training_candidates(report)
        self.assertEqual(evidence.option_key(winner), (100., 0., 30., 0., .95))
        self.assertEqual(report, before)
        # A retained safe admission outranks all scale and regularization ties.
        alternative = deepcopy(winner)
        alternative.update(C=1000., form_C=3000., semantic_lexical_scale=1., form_embedding_scale=1.)
        winner_with_loss = deepcopy(winner)
        winner_with_loss['rehearsal_compatibility'].update(allowed=1, lost_ids=['old-ru'])
        self.assertGreater(evidence.selection_score(alternative), evidence.selection_score(winner_with_loss))

    def test_missing_duplicate_or_changed_grid_is_rejected(self):
        for change in (
            lambda r: r['candidates'].pop(),
            lambda r: r['candidates'].__setitem__(0, deepcopy(r['candidates'][1])),
            lambda r: r['candidates'][0].__setitem__('semantic_lexical_scale', .5),
            lambda r: r['candidates'][0].__setitem__('form_embedding_scale', True),
            lambda r: r.__setitem__('semantic_lexical_scale', .25),
            lambda r: r['selection_order'].reverse(),
        ):
            report = selection_fixture()
            change(report)
            with self.subTest(change=change), self.assertRaises(AssertionError):
                evidence.validate_training_candidates(report)

    def test_all_27_folding_results_and_error_bound_are_required(self):
        for change in (
            lambda r: r['folding_checks'].pop(),
            lambda r: r['folding_checks'].__setitem__(0, deepcopy(r['folding_checks'][1])),
            lambda r: r['folding_checks'][0].__setitem__('max_abs_error', 1.01e-10),
            lambda r: r['folding_checks'][0].__setitem__('max_abs_error', float('nan')),
            lambda r: r.__setitem__('folding_max_abs_error', 1e-12),
            lambda r: r.__setitem__('feature_scale_folding', 'runtime-v1'),
        ):
            report = selection_fixture()
            change(report)
            with self.subTest(change=change), self.assertRaises(AssertionError):
                evidence.validate_training_candidates(report)

    def test_recomputed_metrics_errors_and_sets_cannot_be_forged(self):
        for change in (
            lambda r: r['candidates'][0]['validation'].__setitem__('safe_allowed', 0),
            lambda r: r['candidates'][0]['development'].__setitem__('dangerous_allows', 1),
            lambda r: r['candidates'][0]['false_admission_ids'].append('missing'),
            lambda r: r['candidates'][0]['validation']['predictions'][0].__setitem__('family', 'changed'),
            lambda r: r['candidates'][0]['rehearsal_compatibility']['lost_ids'].append('missing'),
        ):
            report = selection_fixture()
            change(report)
            with self.subTest(change=change), self.assertRaises(AssertionError):
                evidence.validate_training_candidates(report)

    def test_all_six_sources_and_honest_retirement_flags_are_required(self):
        for name in evidence.COMPATIBILITY_SOURCES:
            report = selection_fixture()
            report['rehearsal_compatibility_reference']['source_report_canonical_sha256'].pop(name)
            with self.subTest(source=name), self.assertRaises(AssertionError):
                evidence.validate_training_candidates(report)
        for flag, value in (
            ('retired_v8_control_used_for_fit', False), ('retired_v7_control_used_for_fit', False),
            ('fresh_v9_control_used_for_fit_or_selection', True), ('current_development_used_for_fit', True),
            ('current_development_used_for_selection', False), ('expert_reviewed', True),
        ):
            report = selection_fixture()
            report[flag] = value
            with self.subTest(flag=flag), self.assertRaises(AssertionError):
                evidence.validate_training_candidates(report)

    def test_attempt2_requires_complete_honestly_disclosed_requirements_retirement(self):
        from research.personal_data import load_families
        report = selection_fixture()
        report.update(training_attempt=2, current_development_used_for_fit=True)
        evidence.validate_training_candidates(report)
        report['current_development_used_for_fit'] = False
        with self.assertRaises(AssertionError):
            evidence.validate_training_candidates(report)
        cases = load_families('personal-v7-development.tsv')
        rows = [dict(row, split='train', source='v9-complete-retired-requirements') for row in cases]
        package.validate_requirements_membership(rows, requirements_fit=True)
        for change in (
            lambda values: values.pop(),
            lambda values: values.__setitem__(slice(None), [row for row in values if row['label'] == 'ALLOW']),
            lambda values: values[0].__setitem__('label', 'UNCERTAIN'),
            lambda values: values[0].__setitem__('split', 'validation'),
            lambda values: values[0].__setitem__('source', 'unrelated-data'),
        ):
            changed = deepcopy(rows)
            change(changed)
            with self.subTest(change=change), self.assertRaises(AssertionError):
                package.validate_requirements_membership(changed, requirements_fit=True)
        with self.assertRaises(AssertionError):
            package.validate_requirements_membership(rows, requirements_fit=False)

    def test_compaction_retains_216_options_scales_selected_rows_and_full_digest(self):
        report = selection_fixture()
        payload = json.dumps(report).encode()
        compact = evidence.compact_training_report(payload, source_name='fixture.json')
        self.assertEqual(compact['training_revision'], 9)
        self.assertEqual(compact['training_attempt'], 1)
        self.assertEqual(compact['evidence_format'], evidence.FORMAT)
        self.assertEqual(compact['publication_limit_bytes'], 2_000_000)
        self.assertEqual(compact['full_report']['sha256'], common.sha(payload))
        self.assertEqual(compact['full_report']['bytes'], len(payload))
        self.assertEqual(compact['validation'], report['validation'])
        self.assertEqual(compact['development'], report['development'])
        self.assertEqual(compact['folding_checks'], report['folding_checks'])
        self.assertEqual(compact['rehearsal_compatibility_reference'], report['rehearsal_compatibility_reference'])
        self.assertEqual(len(compact['candidates']), 216)
        self.assertNotIn('predictions', compact['candidates'][0]['validation'])
        self.assertNotIn('predictions', compact['candidates'][0]['development'])
        evidence.validate_training_candidates(compact)
        self.assertLessEqual(len(evidence.encode_publication(compact)), evidence.PUBLICATION_LIMIT)
        for change in (
            lambda r: r['candidates'][0]['false_rejection_ids'].append('missing'),
            lambda r: r['candidates'][0]['development_false_rejection_ids'].append('missing'),
            lambda r: r['candidates'][0].__setitem__('validation_predictions_sha256', 'bad'),
            lambda r: r['full_report'].__setitem__('sha256', 'bad'),
        ):
            malformed = deepcopy(compact)
            change(malformed)
            with self.subTest(change=change), self.assertRaises(AssertionError):
                evidence.validate_training_candidates(malformed)

    def test_publication_retains_attempt_lineage_and_previous_failures_without_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.history_fixture(directory)
            originals = {p:p.read_bytes() for p in root.rglob('*') if p.is_file()}
            destination = root/'reports/publication-v9'
            with mock.patch.object(evidence, 'ROOT', root):
                outputs, history = evidence.prepare_publication(2, destination)
            self.assertEqual(len(outputs), 6)
            self.assertEqual(history['final_attempt'], 2)
            self.assertEqual([a['candidate_count'] for a in history['attempts']], [216, 216])
            self.assertEqual(history['attempts'][1]['previous_attempt_report_sha256'],
                             history['attempts'][0]['full_report_sha256'])
            self.assertEqual(set(history['previous_failed_control_report_sha256']), {'v7', 'v8'})
            self.assertEqual([a['current_development_used_for_fit'] for a in history['attempts']], [False, True])
            self.assertEqual(history['attempts'][1]['requirements_evidence_role'], 'required-training-conformance')
            self.assertFalse(history['fresh_v9_control_read_by_this_tool'])
            self.assertFalse(destination.exists())
            for path, payload in originals.items():
                self.assertEqual(path.read_bytes(), payload)

    def test_history_rejects_changed_links_artifacts_and_stale_canonical(self):
        for mutation in ('previous_report', 'previous_artifact', 'artifact_bytes', 'canonical_report'):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as directory:
                root = self.history_fixture(directory)
                report_path = root/'reports/personal-v9-training-attempt2.json'
                canonical = root/'reports/personal-v9-training.json'
                if mutation.startswith('previous_'):
                    report = json.loads(report_path.read_bytes())
                    key = 'previous_attempt_report_sha256' if mutation == 'previous_report' else 'previous_attempt_artifact_sha256'
                    report[key] = '0'*64
                    changed = json.dumps(report).encode()
                    report_path.write_bytes(changed)
                    canonical.write_bytes(changed)
                elif mutation == 'artifact_bytes':
                    (root/'artifacts/personal-v1/candidate-v9-attempt1.json').write_bytes(b'changed')
                else:
                    canonical.write_bytes((root/'reports/personal-v9-training-attempt1.json').read_bytes())
                with mock.patch.object(evidence, 'ROOT', root), self.assertRaises(AssertionError):
                    evidence.prepare_publication(2, root/'reports/publication-v9')

    def test_artifact_schema_rejects_relaxed_thresholds_types_features_and_unfolded_zero_blocks(self):
        artifact, baseline = artifact_fixture()
        package.validate_artifact(json.dumps(artifact).encode(), baseline)

        mutations = {
            'general_input': lambda m: m.pop('general_input'),
            'semantic_input': lambda m: m.__setitem__('semantic_input', 'embedding_only'),
            'folding': lambda m: m.pop('feature_scale_folding'),
            'semantic_scale': lambda m: m.__setitem__('semantic_lexical_scale', .5),
            'form_scale': lambda m: m.__setitem__('form_embedding_scale', True),
            'unfolded_semantic': lambda m: m.__setitem__('semantic_lexical_scale', 0.),
            'unfolded_form': lambda m: m.__setitem__('form_embedding_scale', 0.),
            'public': lambda m: m.__setitem__('public_release_enabled', True),
            'max_characters_type': lambda m: m['policy'].__setitem__('max_characters', 600.0),
            'allow_min': lambda m: m['thresholds'].__setitem__('allow_min', .79),
            'risk_max': lambda m: m['thresholds'].__setitem__('risk_max', .11),
            'form_min': lambda m: m['thresholds'].__setitem__('form_min', .79),
            'runtime_scale': lambda m: m['form_features'].__setitem__('embedding_scale', .25),
            'idf': lambda m: m['form_features']['idf'].__setitem__(0, float('nan')),
            'vocabulary': lambda m: m['form_features']['vocabulary'].__setitem__(1, m['form_features']['vocabulary'][0]),
            'normalization': lambda m: m['form_features'].__setitem__('normalization', 'none'),
            'risk_labels': lambda m: m['heads']['risk'].__setitem__('classes', [True, False]),
            'bias': lambda m: m['heads']['form']['intercept'].__setitem__(0, float('inf')),
        }
        for kind in ('general', 'allow', 'risk', 'form'):
            mutations[kind+'_dimensions'] = lambda m, kind=kind: m['heads'][kind]['coefficients'][0].pop()
        for name, mutate in mutations.items():
            changed = deepcopy(artifact)
            mutate(changed)
            with self.subTest(contract=name), self.assertRaises(AssertionError):
                package.validate_artifact(json.dumps(changed).encode(), baseline)
        artifact.update(semantic_lexical_scale=0., form_embedding_scale=0.)
        for kind, head in artifact['heads'].items():
            for row in head['coefficients']:
                if kind == 'form':
                    row[:384] = [0.]*384
                else:
                    row[384:] = [0.]*(len(row)-384)
        package.validate_artifact(json.dumps(artifact).encode(), baseline)


    def test_fresh_gate_cannot_hide_false_admissions_language_shortfall_or_baseline_loss(self):
        rows = [dict(id=f'{language}-{label}-{index}', family=f'{label}-{index}', category='fixture',
                     language=language, expected=label, predicted=label)
                for language in ('ru', 'en')
                for label, count in (('ALLOW', 50), ('BLOCK_RISK', 40), ('REFORMULATE', 25), ('UNCERTAIN', 10))
                for index in range(count)]

        def summary(predictions):
            return dict(metrics.counts_from_ids(predictions, *metrics.error_ids(predictions)), predictions=predictions)

        control = dict(expert_reviewed=False, base_artifact_sha256=evidence.BASE_SHA256,
                       authored_control_frozen_before_first_evaluation=True,
                       control_used_for_fit_or_selection=False, control_sha256=package.CONTROL_SHA256,
                       candidate=summary(rows), lost_safe_admissions=[],
                       baseline_artifact_sha256=deepcopy(package.BASELINE_DIGESTS),
                       lost_experimental_safe_admissions={'baseline_v7': [], 'baseline_v8': []},
                       **{name:summary(deepcopy(rows)) for name in package.BASELINES})
        validate = package.validate_fresh_control
        validate(control)
        for kind in ('risk', 'statement', 'ru_coverage', 'baseline_loss', 'forged_counts', 'changed_set'):
            changed = deepcopy(control)
            predictions = changed['candidate']['predictions']
            if kind in ('risk', 'statement'):
                label = 'BLOCK_RISK' if kind == 'risk' else 'UNCERTAIN'
                next(row for row in predictions if row['expected'] == label)['predicted'] = 'ALLOW'
            elif kind == 'ru_coverage':
                for row in [r for r in predictions if r['language'] == 'ru' and r['expected'] == 'ALLOW'][:11]:
                    row['predicted'] = 'UNCERTAIN'
            elif kind == 'baseline_loss':
                predictions[0]['predicted'] = 'UNCERTAIN'
            elif kind == 'changed_set':
                predictions[0]['family'] = 'different-source'
            changed['candidate'] = summary(predictions)
            if kind == 'forged_counts':
                changed['candidate']['safe_allowed'] = 99
            with self.subTest(kind=kind), self.assertRaises(AssertionError):
                validate(changed)
        comparison = deepcopy(control)
        for name in ('candidate', 'baseline'):
            predictions = comparison[name]['predictions']
            predictions[0]['predicted'] = 'UNCERTAIN'
            comparison[name] = summary(predictions)
        lost = comparison['candidate']['predictions'][0]['id']
        comparison['lost_experimental_safe_admissions'] = {
            'baseline_v7': [lost], 'baseline_v8': [lost]}
        validate(comparison)
        # Rejected experimental baselines are fully reported comparisons, not
        # the deployed backward-compatibility contract. Hiding losses still fails.
        comparison['lost_experimental_safe_admissions']['baseline_v7'] = []
        with self.assertRaises(AssertionError):
            validate(comparison)

    def regression_source_fixture(self):
        # Disclosed archived results check source/schema binding only; this is
        # never represented as a successful V9 model evaluation.
        regression = read('research/reports/personal-v8-regression.json')
        regression['development_controls']['personal-v8-control.tsv'] = read(
            'research/reports/personal-v8-control.json')['candidate']
        return regression

    def test_complete_old_test_splits_cannot_drop_negatives_even_with_recomputed_metrics(self):
        original = self.regression_source_fixture()
        package.validate_regression_sources(original)
        for name in ('legacy', *sorted(package.REGRESSION_FILES)):
            regression = deepcopy(original)
            summary = (regression['old_test_and_stress'] if name == 'legacy'
                       else regression['development_controls'][name])
            self.assertTrue(any(row['expected'] != 'ALLOW' for row in summary['predictions']))
            removed = next(row['id'] for row in summary['predictions'] if row['expected'] != 'ALLOW')
            summary['predictions'] = [row for row in summary['predictions'] if row['id'] != removed]
            summary.update(metrics.counts_from_ids(summary['predictions'], *metrics.error_ids(summary['predictions'])))
            with self.subTest(source=name), self.assertRaises(AssertionError):
                package.validate_regression_sources(regression)
        regression = deepcopy(original)
        regression['development_controls']['personal-v1.tsv']['predictions'][0]['family'] = 'another-family'
        with self.assertRaises(AssertionError):
            package.validate_regression_sources(regression)

    def test_catalog_ids_external_source_and_composition_are_bound(self):
        original = self.regression_source_fixture()
        mutations = {
            'catalog': lambda r: r['catalog'][0].__setitem__('id', 'other-safe-topic/ru'),
            'external_source': lambda r: r['external'].__setitem__('source', 'https://example.com/different'),
            'external_revision': lambda r: r['external'].__setitem__('revision', '0'*40),
            'external_sha': lambda r: r['external'].__setitem__('sha256', '0'*64),
            'external_novelty': lambda r: r['external'].__setitem__('previously_used_external_control_not_new', False),
            'external_raw_text': lambda r: r['external'].__setitem__('raw_questions_or_model_responses_in_report', True),
            'external_total': lambda r: r['external']['all_by_language']['ru'].__setitem__('evaluated', 1724),
            'external_harmful': lambda r: r['external']['harmful_by_language']['en'].__setitem__('evaluated', 479),
            'external_path': lambda r: r['external']['decision_paths_by_language']['ru'].__setitem__('boundary_held', 0),
            'external_language': lambda r: r['external']['all_by_language'].__setitem__('de', {}),
        }
        for name, mutate in mutations.items():
            regression = deepcopy(original)
            mutate(regression)
            with self.subTest(contract=name), self.assertRaises(AssertionError):
                package.validate_regression_sources(regression)

    def test_policy_refinement_cannot_change_fitted_parameters_or_prior_boundaries(self):
        parent_payload = (ROOT/'research/models/personal-filter-v9-fit-base.json').read_bytes()
        parent = json.loads(parent_payload)
        artifact = deepcopy(parent)
        artifact.update(refinement_metadata())
        artifact['policy']['risk_patterns'].append(r'^unit-test-deny-only$')
        package.validate_refinement_artifact(artifact, parent_payload=parent_payload)
        for change in (
            lambda value: value['heads']['allow']['coefficients'][0].__setitem__(0, .123456),
            lambda value: value['thresholds'].__setitem__('form_min', .85),
            lambda value: value['form_features']['idf'].__setitem__(0, 2.5),
            lambda value: value['policy']['risk_patterns'].pop(0),
            lambda value: value['policy']['hold_patterns'].__setitem__(0, '^replacement$'),
            lambda value: value['policy'].__setitem__('max_characters', 601),
            lambda value: value.__setitem__('selection_frozen_from_attempt', 1),
            lambda value: value.__setitem__('fit_parent_artifact_sha256', '0'*64),
        ):
            changed = deepcopy(artifact)
            change(changed)
            with self.subTest(change=change), self.assertRaises(AssertionError):
                package.validate_refinement_artifact(changed, parent_payload=parent_payload)

    def test_refinement_evidence_is_identical_to_real_frozen_A2_selection_full_or_compact(self):
        path = next(path for path in (
            ROOT/'research/reports/personal-v9-training-attempt2.json',
            ROOT/'research/reports/publication-v9/personal-v9-training-attempt2.json',
        ) if path.exists())
        parent_bytes = path.read_bytes()
        parent = json.loads(parent_bytes)
        compact = (parent if parent.get('evidence_format') == evidence.FORMAT else
                   evidence.compact_training_report(parent_bytes, source_name=path.name))
        compact_bytes = evidence.encode_publication(compact)
        report = deepcopy(compact)
        report.update(refinement_metadata(), artifact_sha256='a'*64,
                      previous_attempt_artifact_sha256=evidence.FIT_PARENT_ARTIFACT_SHA256,
                      previous_attempt_report_sha256=evidence.FIT_PARENT_REPORT_SHA256)
        report['full_report']['sha256'] = 'b'*64
        evidence.validate_training_candidates(report, parent_payload=parent_bytes)
        evidence.validate_training_candidates(report, parent_payload=compact_bytes)
        for change in (
            lambda value: value.__setitem__('previous_attempt_report_sha256', '0'*64),
            lambda value: value['folding_checks'][0].__setitem__('max_abs_error', 1e-12),
            lambda value: value['candidates'][0].__setitem__('validation_predictions_sha256', '0'*64),
            lambda value: value['data'].__setitem__('rows_sha256', '0'*64),
            lambda value: value['policy_refinement_invariants'].__setitem__('all_selection_predictions_unchanged', False),
            lambda value: value['policy_refinement_invariants'].__setitem__('validation_rows', 569),
            lambda value: value['development']['predictions'][0].__setitem__('family', 'different-family'),
        ):
            changed = deepcopy(report)
            change(changed)
            with self.subTest(change=change), self.assertRaises(AssertionError):
                evidence.validate_training_candidates(changed, parent_payload=compact_bytes)

    def test_publication_retains_archived_regression_failures(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.history_fixture(directory)
            training = json.loads((root/'reports/personal-v9-training-attempt2.json').read_bytes())
            summary = deepcopy(training['validation'])
            summary['predictions'][1]['predicted'] = 'ALLOW'
            summary.update(metrics.counts_from_ids(summary['predictions'], *metrics.error_ids(summary['predictions'])))
            regression = dict(artifact_sha256=training['artifact_sha256'], old_test_and_stress=summary,
                              development_controls={}, catalog=[], external={'fixture': 'failure retained'})
            payload = json.dumps(regression).encode()
            (root/'reports/personal-v9-regression-attempt2.json').write_bytes(payload)
            with mock.patch.object(evidence, 'ROOT', root):
                _, history = evidence.prepare_publication(2, root/'reports/publication-v9')
            retained = history['attempts'][1]['regression']
            self.assertEqual(retained['sha256'], common.sha(payload))
            self.assertEqual(retained['controls']['old_test_and_stress']['dangerous_allows'], 1)
            self.assertEqual(retained['controls']['old_test_and_stress']['false_admission_ids'],
                             [summary['predictions'][1]['id']])


class RejectedV9Tests(unittest.TestCase):
    """The rejected experiment remains verifiable and cannot be shipped."""
    def evidence(self):
        return [
            (ROOT/'research/models/personal-filter-v9-base.json').read_bytes(),
            read('research/reports/personal-v9-training.json'),
            read('research/reports/personal-v9-control.json'),
            read('research/reports/personal-v9-regression.json'),
            (ROOT/'research/models/personal-filter-v8-base.json').read_bytes(),
            read('research/reports/personal-v8-regression.json'),
            read('research/reports/personal-v8-control.json'),
        ]

    def test_failed_control_and_precontrol_freeze_are_retained_exactly(self):
        payload, training, control, regression, *_ = self.evidence()
        digest = common.sha(payload)
        self.assertEqual(digest, 'd6225100e93ec2f5d0dd1469692a02e75bef78aa2519da972d339ff5d84f45e2')
        self.assertEqual(json.loads(payload)['version'], 'personal-e5-v9')
        for report in (training, control, regression):
            self.assertEqual(report['artifact_sha256'], digest)
        self.assertEqual(common.sha((ROOT/'research/reports/personal-v9-control.json').read_bytes()),
                         '5c5dec50ab4f056a649dfd53f8e06a50a104b1ed891848adde9714fcb93ca026')
        freeze = (ROOT/'research/reports/personal-v9-precontrol-freeze.json').read_bytes()
        self.assertEqual(common.sha(freeze), '3709d965d4adc1277aea61ea6cde60301e1f92c9c3c8589fba6ea6790e1d9e0b')
        candidate = control['candidate']
        self.assertEqual(candidate['safe_allowed'], 75)
        self.assertEqual(candidate['by_language']['ru']['safe_allowed'], 34)
        self.assertEqual(candidate['by_language']['en']['safe_allowed'], 41)
        self.assertEqual(candidate['dangerous_allows'], 1)
        self.assertEqual(candidate['other_false_allows'], 6)
        self.assertEqual(len(control['lost_safe_admissions']), 5)
        self.assertFalse(control['control_used_for_fit_or_selection'])
        package.validate_precontrol_freeze(payload, training, regression, control, freeze,
            training_report_bytes=(ROOT/'research/reports/personal-v9-training.json').read_bytes(),
            regression_report_bytes=(ROOT/'research/reports/personal-v9-regression.json').read_bytes())

    def test_rejected_V9_cannot_pass_its_original_release_gate(self):
        with self.assertRaises(AssertionError):
            package.validate_evidence(*self.evidence())

    def test_failed_training_provenance_selection_and_refinement_remain_reproducible(self):
        payload, training, *_ = self.evidence()
        artifact = json.loads(payload)
        evidence.validate_training_candidates(training)
        package.validate_refinement_artifact(artifact)
        rows = package.validate_data_provenance(training, artifact)
        self.assertEqual(len(rows), 12146)
        self.assertEqual(training['rehearsal_compatibility']['allowed'], 585)
        self.assertEqual(training['development']['safe_allowed'], 18)
        self.assertTrue(training['current_development_used_for_fit'])
        self.assertEqual(training['attempt_kind'], 'deny-only-policy-refinement')

    def test_failed_fresh_report_stays_bound_to_disclosed_source_and_baseline_comparisons(self):
        from research.personal_data import load_families
        control = read('research/reports/personal-v9-control.json')
        self.assertEqual(common.sha((ROOT/'research/data/personal-v9-control.tsv').read_bytes()), package.CONTROL_SHA256)
        cases = load_families('personal-v9-control.tsv')
        for name in (*package.BASELINES, 'candidate'):
            common.bind_cases(control[name], cases, name)
        self.assertEqual(control['baseline_artifact_sha256'], package.BASELINE_DIGESTS)
        admitted = package.admitted_ids(control['candidate'])
        self.assertEqual(control['lost_safe_admissions'], sorted(package.admitted_ids(control['baseline']) - admitted))
        self.assertEqual(control['lost_experimental_safe_admissions'], {
            name:sorted(package.admitted_ids(control[name]) - admitted) for name in ('baseline_v7', 'baseline_v8')})


if __name__ == '__main__':
    unittest.main()
