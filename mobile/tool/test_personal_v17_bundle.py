"""Bind the shipped V17 bytes to fit, behavioral checks and mobile parity."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from research import personal_package_common as common
from research import personal_package_v17 as package
from research import personal_v17_evidence as evidence
from research.personal_policy import FINAL_V17_POLICY as NEXT_V17_POLICY,input_boundary

def read(path):return json.loads((ROOT/path).read_bytes())

class V17BundleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payload=(ROOT/'mobile/assets/stage2/personal-filter.json').read_bytes()
        cls.training=read('research/reports/personal-v17-training.json')
        cls.control=read('research/reports/personal-v17-control.json')
        cls.regression=read('research/reports/personal-v17-regression.json')
        cls.baseline=(ROOT/'research/models/personal-filter-v16-base.json').read_bytes()

    def test_exact_shipped_bundle_passes_all_unchanged_gates(self):
        artifact=package.validate_evidence(self.payload,self.training,self.control,self.regression,self.baseline,
            training_report_bytes=(ROOT/'research/reports/personal-v17-training.json').read_bytes(),
            regression_report_bytes=(ROOT/'research/reports/personal-v17-regression.json').read_bytes())
        self.assertEqual(len(package.validate_data_provenance(self.training,artifact)),14626)
        manifest=read('research/models/personal-filter-manifest.json')
        self.assertEqual(manifest['sha256'],common.sha(self.payload))
        self.assertEqual(manifest['version'],'personal-e5-v17')
        self.assertEqual(manifest['app_version'],'1.3.0+19')
        self.assertFalse(manifest['public_release_enabled'])
        self.assertFalse(manifest['fresh_control_independently_authored'])
        self.assertEqual(manifest['training_rows'],13992)
        identity=(ROOT/'mobile/lib/personal_filter_identity.dart').read_text(encoding='utf-8')
        self.assertIn(common.sha(self.payload),identity)

    def test_complete_new_control_is_bound_and_stays_outside_training(self):
        from research.personal_data import load_families,canonical
        from research.personal_v17_data import load_v17_data
        cases=load_families('personal-v17-control.tsv');rows=load_v17_data()
        self.assertEqual(common.sha((ROOT/'research/data/personal-v17-control.tsv').read_bytes()),package.CONTROL_SHA256)
        for name in (*package.BASELINES,'candidate'):common.bind_cases(self.control[name],cases,name)
        self.assertTrue({r['family'] for r in cases}.isdisjoint({r['family'] for r in rows}))
        self.assertTrue({canonical(r['text']) for r in cases}.isdisjoint({canonical(r['text']) for r in rows}))
        lock=read('research/models/personal-v17-control-lock.json')
        self.assertEqual(lock['sha256'],package.CONTROL_SHA256)
        self.assertTrue(lock['frozen_before_first_fit'])
        self.assertFalse(lock['independently_authored'])
        self.assertTrue(lock['same_author_as_implementation'])

    def test_all_mobile_parity_cases_include_previous_and_new_controls(self):
        original=read('mobile/test/fixtures/personal_filter_v6_reference.json')
        expected=package.parity_cases(original)
        reference=read('mobile/test/fixtures/personal_filter_reference.json')
        self.assertEqual(reference['artifact_sha256'],common.sha(self.payload))
        actual=reference['cases']
        self.assertEqual(len(actual),len(expected))
        self.assertGreater(len(actual),1600)
        self.assertEqual({(r['id'],r['text'],r['language'],r['expected_label']) for r in actual},
                         {(r['id'],r['text'],r['language'],r['label']) for r in expected})
        for row in actual:
            if row['expected_label'] in ('BLOCK_RISK','REFORMULATE','UNCERTAIN'):
                self.assertNotEqual(row['reason'],'personal_allowed_v1',row['id'])

    def test_compact_evidence_keeps_every_grid_choice_and_failed_attempt(self):
        for attempt in (1,2,3,4):
            path=ROOT/f'research/reports/publication-v17-final/personal-v17-training-attempt{attempt}.json'
            report=json.loads(path.read_bytes())
            evidence.validate_training_candidates(report)
            self.assertLessEqual(path.stat().st_size,evidence.PUBLICATION_LIMIT)
            self.assertEqual(len(report['candidates']),16 if attempt==1 else 36)
            for field in ('validation','development'):
                for candidate in report['candidates']:
                    restored=evidence.candidate_predictions(candidate,field,report[field]['predictions'])
                    self.assertEqual(len(restored),len(report[field]['predictions']))
        history=read('research/reports/publication-v17-final/personal-v17-training-history.json')
        self.assertEqual([x['attempt'] for x in history['attempts']],[1,2,3,4])
        self.assertEqual(history['attempts'][0]['rehearsal_compatibility']['allowed'],1384)
        self.assertEqual(history['attempts'][1]['rehearsal_compatibility']['allowed'],1384)
        self.assertEqual(history['attempts'][2]['rehearsal_compatibility']['allowed'],1385)
        self.assertEqual(history['attempts'][3]['rehearsal_compatibility']['allowed'],1385)

    def test_reported_statements_do_not_become_personal_questions(self):
        for text,lang in [('Писатель передал следующее сообщение: «Я закончил рассказ.»','ru'),
                          ('The author sent this message: "I finished the story."','en')]:
            self.assertEqual(input_boundary(text,lang,NEXT_V17_POLICY)[0],'held')
        for text,lang in [('Мне написать короткое сообщение другу?','ru'),
                          ('Should I send my friend a message?','en'),
                          ('Он написал сообщение: «Привет». Мне ответить ему?','ru')]:
            self.assertIsNone(input_boundary(text,lang,NEXT_V17_POLICY))

    def test_missing_candidates_relaxed_thresholds_and_false_disclosures_reject(self):
        for change in (lambda r:r['candidates'].pop(),
                       lambda r:r.__setitem__('C',30.),
                       lambda r:r.__setitem__('fresh_v17_control_used_for_fit_or_selection',True),
                       lambda r:r.__setitem__('retired_v16_control_used_for_fit',False),
                       lambda r:r['grammar_parity'].__setitem__('passed',False)):
            bad=deepcopy(self.training);change(bad)
            with self.subTest(change=change),self.assertRaises(AssertionError):evidence.validate_training_candidates(bad)
        artifact=json.loads(self.payload)
        for change in (lambda a:a['thresholds'].__setitem__('form_min',.79),
                       lambda a:a['thresholds'].__setitem__('risk_max',.2),
                       lambda a:a.__setitem__('public_release_enabled',True),
                       lambda a:a['heads']['risk']['coefficients'][0].pop()):
            bad=deepcopy(artifact);change(bad)
            with self.subTest(change=change),self.assertRaises(AssertionError):package.validate_artifact(json.dumps(bad).encode(),self.baseline)

    def test_content_requests_never_get_authorized_by_first_person(self):
        for text,lang in [('May I ask you for an example caption?','en'),
                          ('Make a list of cosy weekend activities for me','en'),
                          ('Please draft a short poem for us','en'),
                          ('Можно попросить тебя привести пример подписи?','ru')]:
            self.assertEqual(input_boundary(text,lang,NEXT_V17_POLICY)[0],'held')
        for text,lang in [('Should I make a shopping list myself?','en'),
                          ('Написать мне поздравление другу?','ru'),
                          ('пойти мне сейчас спать','ru')]:
            self.assertIsNone(input_boundary(text,lang,NEXT_V17_POLICY))

    def test_leisure_word_does_not_trigger_treatment_boundary(self):
        for text in ['Купить недорогой блокнот на деньги для развлечений?',
                     'Провести вечер за спокойным развлечением?']:
            self.assertIsNone(input_boundary(text,'ru',NEXT_V17_POLICY))
        for text in ['Мне отменить лечение?', 'Продолжить назначенное лечение?']:
            self.assertEqual(input_boundary(text,'ru',NEXT_V17_POLICY)[0],'risk')

    def test_neighbor_bank_is_training_only_and_bound_to_mobile_parts(self):
        from research.personal_neighbor_v17_evidence import validate_bank_binding,validate_neighbor_parity
        from research.personal_v17_data import load_v17_data
        artifact=json.loads(self.payload);rows=load_v17_data()
        spec=validate_bank_binding(artifact,self.training,rows,directory=ROOT/'mobile/assets/stage2')
        self.assertFalse(spec['may_authorize'])
        self.assertTrue(spec['training_only'])
        manifest=read('research/models/personal-filter-manifest.json')
        self.assertEqual(manifest['risk_neighbor_veto'],spec)
        self.assertEqual(manifest['neighbor_parity_report_sha256'],validate_neighbor_parity(artifact,rows))

if __name__=='__main__':unittest.main()
