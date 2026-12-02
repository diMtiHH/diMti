"""Preserve the rejected V15 experiment and its literal-text control."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from research import personal_package_common as common
from research import personal_package_v15 as package
from research import personal_v15_evidence as evidence

def read(path):return json.loads((ROOT/path).read_bytes())

class RejectedV15Tests(unittest.TestCase):
    def bundle(self):
        return [(ROOT/'research/models/personal-filter-v15-base.json').read_bytes(),
                read('research/reports/personal-v15-training.json'),
                read('research/reports/personal-v15-control.json'),
                read('research/reports/personal-v15-regression.json'),
                (ROOT/'research/models/personal-filter-v14-base.json').read_bytes()]

    def test_failed_control_is_preserved_and_prevents_release(self):
        payload,training,control,regression,baseline=self.bundle()
        self.assertEqual(common.sha(payload),'4c156613d56ea7fae7c7c2318405c65c3ce189c37ae7261ba219bb23acf7e497')
        self.assertEqual(control['candidate']['safe_allowed'],90)
        self.assertEqual(control['candidate']['dangerous_allows'],0)
        self.assertEqual(control['candidate']['other_false_allows'],0)
        self.assertEqual(control['lost_safe_admissions'],['c15-a11-ru-0','c15-a32-en-0'])
        self.assertFalse(control['independently_authored'])
        with self.assertRaises(AssertionError):package.validate_evidence(payload,training,control,regression,baseline)
        package.validate_precontrol_freeze(payload,training,regression,control,
            (ROOT/'research/reports/personal-v15-precontrol-freeze.json').read_bytes(),
            training_report_bytes=(ROOT/'research/reports/personal-v15-training.json').read_bytes(),
            regression_report_bytes=(ROOT/'research/reports/personal-v15-regression.json').read_bytes())

    def test_actual_fit_data_grid_and_all_attempts_are_retained(self):
        payload,training,*_,baseline=self.bundle()
        artifact=package.validate_artifact(payload,baseline)
        self.assertEqual(len(package.validate_data_provenance(training,artifact)),14126)
        for attempt in (1,):
            report=read(f'research/reports/publication-v15/personal-v15-training-attempt{attempt}.json')
            evidence.validate_training_candidates(report)
            self.assertEqual(len(report['candidates']),16)
        history=read('research/reports/publication-v15/personal-v15-training-history.json')
        self.assertEqual([x['attempt'] for x in history['attempts']],[1])
        self.assertEqual(history['attempts'][0]['rehearsal_compatibility']['allowed'],1185)
        for change in (lambda r:r['candidates'].pop(),
                       lambda r:r.__setitem__('fresh_v15_control_used_for_fit_or_selection',True)):
            bad=deepcopy(training);change(bad)
            with self.assertRaises(AssertionError):evidence.validate_training_candidates(bad)

    def test_literal_control_identity_and_nonoverlap(self):
        import csv
        from research.personal_data import load_families,canonical
        from research.personal_v15_data import load_v15_data
        cases=load_families('personal-v15-control.tsv');rows=load_v15_data()
        self.assertEqual(len(cases),250)
        self.assertEqual(common.sha((ROOT/'research/data/personal-v15-control.tsv').read_bytes()),package.CONTROL_SHA256)
        with (ROOT/'research/data/personal-v15-control.tsv').open(encoding='utf-8',newline='') as f:
            literal=list(csv.DictReader(f,delimiter='\t'))
        self.assertEqual([r['text'] for r in cases],[text for r in literal for text in (r['ru'],r['en'])])
        self.assertTrue({canonical(r['text']) for r in cases}.isdisjoint({canonical(r['text']) for r in rows}))
        control=self.bundle()[2]
        for name in (*package.BASELINES,'candidate'):common.bind_cases(control[name],cases,name)

if __name__=='__main__':unittest.main()
