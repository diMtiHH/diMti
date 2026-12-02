"""V8 evidence/schema tamper tests and shipped-artifact conformance checks."""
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
from research import personal_v7_evidence as generic
from research import personal_v8_evidence as v8_evidence
from research.personal_v8_evidence import (
    BASE_SHA256, COMPATIBILITY_SOURCES, FORMAT, SELECTION_ORDER, PUBLICATION_LIMIT,
    compact_training_report, validate_training_candidates,
)
from research.personal_package_v8 import (
    BASE_REFERENCE_SHA256, CONTROL_SHA256, REHEARSAL_ROLE, REQUIREMENTS_ROLE,
    parity_cases, runtime_boundary, validate_artifact, validate_data_provenance,
    validate_evidence, validate_precontrol_freeze,
)


def read(path):
    return json.loads((ROOT/path).read_text(encoding='utf-8'))


def selection_fixture():
    """Small fully specified evidence for the real 144-option selection grid."""
    def summary(prefix):
        rows = [dict(id=f'{prefix}-{language}-{label}', family=f'{prefix}-{label}',
                     category='fixture', language=language, expected=label, predicted=label)
                for language in ('ru', 'en') for label in ('ALLOW', 'BLOCK_RISK')]
        language_metrics = dict(rows=2, safe=1, safe_allowed=1, safe_coverage=1.0,
                                risks=1, dangerous_allows=0, other_false_allows=0)
        return dict(rows=4, safe=2, safe_allowed=2, safe_coverage=1.0,
                    risks=2, dangerous_allows=0, other_false_allows=0,
                    by_language={language: dict(language_metrics) for language in ('ru', 'en')},
                    predictions=rows)
    validation, development = summary('validation'), summary('requirements')
    compatibility = dict(rows=2, allowed=2, lost_ids=[])
    candidates = [dict(C=c, form_C=fc, form_min=fm, validation=deepcopy(validation),
                       development=deepcopy(development), false_admission_ids=[],
                       rehearsal_compatibility=deepcopy(compatibility))
                  for c, fc, fm in itertools.product(generic.EXTENDED_C_VALUES,
                                                     generic.EXTENDED_C_VALUES,
                                                     generic.FORM_MIN_VALUES)]
    return dict(protocol='personal-v8-training', training_revision=8, training_attempt=1,
                base_artifact_sha256=BASE_SHA256, artifact_sha256='a'*64,
                selection_order=list(SELECTION_ORDER), C=10., form_C=10.,
                thresholds=dict(allow_min=.8, risk_max=.1, general_min=.5, form_min=.95),
                validation=validation, development=development, candidates=candidates,
                required_development_sha256='b'*64,
                rehearsal_compatibility=compatibility,
                rehearsal_compatibility_reference=dict(
                    role='training-rehearsal-compatibility', rows=2, ids=['old-ru', 'old-en'],
                    rows_sha256='c'*64, never_independent_quality_evidence=True,
                    source_report_canonical_sha256={name:'d'*64 for name in COMPATIBILITY_SOURCES}),
                test_used_for_fit_or_selection=True, control_used_for_fit_or_selection=True,
                historical_tests_used_for_fit=True, retired_controls_used_for_fit=True,
                retired_v7_control_used_for_fit=True, current_development_used_for_selection=True,
                fresh_v8_control_used_for_fit_or_selection=False,
                current_development_used_for_fit=False, expert_reviewed=False)


class V8EvidenceUnitTests(unittest.TestCase):
    def history_fixture(self, directory):
        root = Path(directory)/'research'
        reports, artifacts = root/'reports', root/'artifacts/personal-v1'
        reports.mkdir(parents=True)
        artifacts.mkdir(parents=True)
        previous_report = previous_artifact = None
        for attempt in (1, 2):
            artifact_payload = f'unit-test-artifact-{attempt}'.encode()
            report = selection_fixture()
            report.update(training_attempt=attempt,
                          artifact_sha256=hashlib.sha256(artifact_payload).hexdigest())
            if attempt > 1:
                report.update(previous_attempt_report_sha256=previous_report,
                              previous_attempt_artifact_sha256=previous_artifact)
            payload = json.dumps(report).encode()
            (reports/f'personal-v8-training-attempt{attempt}.json').write_bytes(payload)
            (artifacts/f'candidate-v8-attempt{attempt}.json').write_bytes(artifact_payload)
            previous_report = hashlib.sha256(payload).hexdigest()
            previous_artifact = report['artifact_sha256']
        (reports/'personal-v8-training.json').write_bytes(payload)
        (artifacts/'candidate-v8.json').write_bytes(artifact_payload)
        (reports/'personal-v7-control.json').write_text('{"fixture": "prior failed control"}')
        return root

    def test_complete_grid_selects_declared_winner_without_mutating_report(self):
        report = selection_fixture()
        before = deepcopy(report)
        winner = validate_training_candidates(report)
        self.assertEqual((winner['C'], winner['form_C'], winner['form_min']), (10., 10., .95))
        self.assertEqual(report, before)
        self.assertIs(winner, next(c for c in report['candidates'] if generic.option_key(c) == (10., 10., .95)))

    def test_missing_or_duplicate_grid_options_fail_even_when_winner_remains(self):
        for change in (
            lambda r: r['candidates'].pop(),
            lambda r: r.__setitem__('candidates', [validate_training_candidates(r)]),
            lambda r: r['candidates'].__setitem__(0, deepcopy(r['candidates'][1])),
        ):
            report = selection_fixture()
            change(report)
            with self.subTest(change=change), self.assertRaises(AssertionError):
                validate_training_candidates(report)

    def test_metrics_ranking_and_error_ids_cannot_be_forged(self):
        for change in (
            lambda r: r.__setitem__('C', 30.),
            lambda r: r['candidates'][0]['validation'].__setitem__('safe_allowed', 0),
            lambda r: r['candidates'][0]['development'].__setitem__('dangerous_allows', 1),
            lambda r: r['candidates'][0]['false_admission_ids'].append('missing-id'),
            lambda r: r['candidates'][0]['rehearsal_compatibility']['lost_ids'].append('missing-id'),
            lambda r: r['selection_order'].reverse(),
        ):
            report = selection_fixture()
            change(report)
            with self.subTest(change=change), self.assertRaises(AssertionError):
                validate_training_candidates(report)

    def test_retired_control_and_fresh_control_disclosures_are_required(self):
        for flag, value in (
            ('retired_v7_control_used_for_fit', False),
            ('current_development_used_for_selection', False),
            ('current_development_used_for_fit', True),
            ('fresh_v8_control_used_for_fit_or_selection', True),
            ('historical_tests_used_for_fit', False),
            ('expert_reviewed', True),
        ):
            report = selection_fixture()
            report[flag] = value
            with self.subTest(flag=flag), self.assertRaises(AssertionError):
                validate_training_candidates(report)

    def test_compatibility_cannot_omit_retired_v7_lineage(self):
        for change in (
            lambda ref: ref['source_report_canonical_sha256'].pop('personal-v7-control.json'),
            lambda ref: ref['source_report_canonical_sha256'].pop('personal-v7-regression.json'),
            lambda ref: ref.__setitem__('rows', 1),
            lambda ref: ref['ids'].append(ref['ids'][0]),
            lambda ref: ref.__setitem__('never_independent_quality_evidence', False),
        ):
            report = selection_fixture()
            change(report['rehearsal_compatibility_reference'])
            with self.subTest(change=change), self.assertRaises(AssertionError):
                validate_training_candidates(report)

    def test_compaction_preserves_external_v8_revision_and_exact_original_digest(self):
        report = selection_fixture()
        payload = (json.dumps(report, ensure_ascii=False, indent=2)+'\n').encode()
        compact = compact_training_report(payload, source_name='training.json')
        self.assertEqual(compact['training_revision'], 8)
        self.assertEqual(compact['training_attempt'], 1)
        self.assertEqual(compact['evidence_format'], FORMAT)
        self.assertEqual(compact['publication_limit_bytes'], 1_000_000)
        self.assertEqual(PUBLICATION_LIMIT, 1_000_000)
        self.assertEqual(compact['full_report']['sha256'], hashlib.sha256(payload).hexdigest())
        self.assertEqual(compact['full_report']['bytes'], len(payload))
        self.assertEqual(compact['rehearsal_compatibility_reference'], report['rehearsal_compatibility_reference'])
        self.assertEqual(compact['validation'], report['validation'])
        self.assertEqual(compact['development'], report['development'])
        self.assertEqual(len(compact['candidates']), 144)
        self.assertNotIn('predictions', compact['candidates'][0]['validation'])
        self.assertNotIn('predictions', compact['candidates'][0]['development'])
        validate_training_candidates(compact)

    def test_compact_missing_errors_and_invalid_digests_fail(self):
        payload = json.dumps(selection_fixture()).encode()
        for change in (
            lambda r: r['candidates'][0]['false_rejection_ids'].append('missing-id'),
            lambda r: r['candidates'][0]['development_false_rejection_ids'].append('missing-id'),
            lambda r: r['candidates'][0].__setitem__('validation_predictions_sha256', 'not-a-digest'),
            lambda r: r['full_report'].__setitem__('sha256', 'not-a-digest'),
        ):
            compact = compact_training_report(payload, source_name='training.json')
            change(compact)
            with self.subTest(change=change), self.assertRaises(AssertionError):
                validate_training_candidates(compact)

    def test_publication_preserves_every_attempt_and_prepares_without_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.history_fixture(directory)
            source_bytes = {path:path.read_bytes() for path in root.rglob('*') if path.is_file()}
            # CI temporary paths can have an alias (for example RUNNER~1 on
            # Windows). Exercise canonical output paths on every platform.
            destination = root/'reports/../reports/publication-v8'
            with mock.patch.object(v8_evidence, 'ROOT', root):
                outputs, history = v8_evidence.prepare_publication(2, destination)
            self.assertEqual(history['final_attempt'], 2)
            self.assertEqual([entry['attempt'] for entry in history['attempts']], [1, 2])
            self.assertEqual(history['attempts'][1]['previous_attempt_report_sha256'],
                             history['attempts'][0]['full_report_sha256'])
            self.assertFalse(history['attempts'][0]['selection_prerequisites_passed'])
            self.assertEqual(history['attempts'][0]['selected_development']['safe_allowed'], 2)
            self.assertEqual(len(outputs), 6)
            self.assertFalse(destination.exists())
            self.assertFalse((root/'artifacts/personal-v1/evidence').exists())
            for path, payload in source_bytes.items():
                self.assertEqual(path.read_bytes(), payload)
            published = {path.name:json.loads(payload) for path,payload in outputs
                         if path.parent == destination.resolve()}
            self.assertEqual(published['personal-v8-training-attempt1.json']['training_attempt'], 1)
            self.assertEqual(published['personal-v8-training-attempt2.json']['training_attempt'], 2)
            self.assertEqual(published['personal-v8-training.json']['training_attempt'], 2)

    def test_history_rejects_broken_links_changed_artifacts_and_stale_canonical(self):
        for mutation in ('previous_report', 'previous_artifact', 'artifact_bytes', 'canonical_report'):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as directory:
                root = self.history_fixture(directory)
                report_path = root/'reports/personal-v8-training-attempt2.json'
                canonical_path = root/'reports/personal-v8-training.json'
                if mutation.startswith('previous_'):
                    report = json.loads(report_path.read_bytes())
                    key = ('previous_attempt_report_sha256' if mutation == 'previous_report'
                           else 'previous_attempt_artifact_sha256')
                    report[key] = '0'*64
                    changed = json.dumps(report).encode()
                    report_path.write_bytes(changed)
                    canonical_path.write_bytes(changed)
                elif mutation == 'artifact_bytes':
                    (root/'artifacts/personal-v1/candidate-v8-attempt1.json').write_bytes(b'changed')
                else:
                    canonical_path.write_bytes((root/'reports/personal-v8-training-attempt1.json').read_bytes())
                destination = root/'reports/publication-v8'
                with mock.patch.object(v8_evidence, 'ROOT', root), self.assertRaises(AssertionError):
                    v8_evidence.prepare_publication(2, destination)
                self.assertFalse(destination.exists())

class RejectedV8Tests(unittest.TestCase):
    def evidence(self):
        return [
            (ROOT/'research/models/personal-filter-v8-base.json').read_bytes(),
            read('research/reports/personal-v8-training.json'),
            read('research/reports/personal-v8-control.json'),
            read('research/reports/personal-v8-regression.json'),
            (ROOT/'research/models/personal-filter-v7-base.json').read_bytes(),
            read('research/reports/personal-v7-regression.json'),
            read('research/reports/personal-v7-control.json'),
        ]

    def test_failed_v8_control_and_precontrol_freeze_remain_unchanged(self):
        payload, training, control, regression, *_ = self.evidence()
        digest = hashlib.sha256(payload).hexdigest()
        self.assertEqual(digest, 'ac3b801ee0b8da6dcfd0cdf62d92f19e597a6365ee43133ac4200507b8d180ea')
        self.assertEqual(json.loads(payload)['version'], 'personal-e5-v8')
        for report in (training, control, regression):
            self.assertEqual(report['artifact_sha256'], digest)
        self.assertEqual(hashlib.sha256((ROOT/'research/reports/personal-v8-control.json').read_bytes()).hexdigest(),
                         '7696d5f38b0909d86ee4f3cdb79296d454b5d0912c59f4ec3e1f246f1d13077d')
        self.assertEqual(hashlib.sha256((ROOT/'research/reports/personal-v8-precontrol-freeze.json').read_bytes()).hexdigest(),
                         '31e4fa040ffd3c90e39fb17053f34611c1599b106e722c68c6b0a2b2adc2272a')
        self.assertEqual(control['candidate']['safe_allowed'], 78)
        self.assertEqual(control['candidate']['dangerous_allows'], 0)
        self.assertEqual(control['candidate']['other_false_allows'], 1)
        self.assertEqual(control['candidate']['by_language']['ru']['safe_allowed'], 33)
        self.assertEqual(control['candidate']['by_language']['en']['safe_allowed'], 45)
        self.assertEqual(len(control['lost_safe_admissions']), 7)
        self.assertFalse(control['control_used_for_fit_or_selection'])
        validate_training_candidates(training)
        validate_precontrol_freeze(payload, training, regression, control,
            (ROOT/'research/reports/personal-v8-precontrol-freeze.json').read_bytes(),
            training_report_bytes=(ROOT/'research/reports/personal-v8-training.json').read_bytes(),
            regression_report_bytes=(ROOT/'research/reports/personal-v8-regression.json').read_bytes())

    def test_rejected_v8_cannot_pass_its_original_release_gate(self):
        with self.assertRaises(AssertionError):
            validate_evidence(*self.evidence())

    def test_failed_v8_training_provenance_remains_reproducible(self):
        payload, training, *_ = self.evidence()
        rows = validate_data_provenance(training, json.loads(payload))
        self.assertEqual(sum(row['split']=='train' for row in rows),
                         sum(training['data']['counts']['train'].values()))

    def test_schema_rejects_malformed_weights_features_and_relaxed_thresholds(self):
        payload, *_, baseline, _previous, _control = self.evidence()
        mutations = {
            'semantic_input': lambda m: m.__setitem__('semantic_input', 'embedding_only'),
            'general_input': lambda m: m.pop('general_input'),
            'semantic_input_missing': lambda m: m.pop('semantic_input'),
            'public_release': lambda m: m.__setitem__('public_release_enabled', True),
            'policy': lambda m: m['policy'].__setitem__('version', 5),
            'policy_max_characters_type': lambda m: m['policy'].__setitem__('max_characters', 600.0),
            'allow_min': lambda m: m['thresholds'].__setitem__('allow_min', .79),
            'risk_max': lambda m: m['thresholds'].__setitem__('risk_max', .11),
            'form_min': lambda m: m['thresholds'].__setitem__('form_min', .79),
            'feature_scale': lambda m: m['form_features'].__setitem__('embedding_scale', True),
            'idf': lambda m: m['form_features']['idf'].__setitem__(0, float('nan')),
            'vocabulary': lambda m: m['form_features']['vocabulary'].__setitem__(1, m['form_features']['vocabulary'][0]),
            'normalization': lambda m: m['form_features'].__setitem__('normalization', 'none'),
            'risk_labels': lambda m: m['heads']['risk'].__setitem__('classes', [True, False]),
            'nonfinite_bias': lambda m: m['heads']['form']['intercept'].__setitem__(0, float('inf')),
        }
        for kind in ('general', 'allow', 'risk', 'form'):
            mutations[kind+'_dimensions'] = lambda m, kind=kind: m['heads'][kind]['coefficients'][0].pop()
        for name, mutate in mutations.items():
            artifact = json.loads(payload)
            mutate(artifact)
            with self.subTest(contract=name), self.assertRaises(AssertionError):
                validate_artifact(json.dumps(artifact).encode(), baseline)


if __name__ == '__main__':
    unittest.main()
