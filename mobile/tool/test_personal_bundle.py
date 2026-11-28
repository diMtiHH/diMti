"""Verify the shipped learned artifact and its evidence without ML dependencies."""
import hashlib
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from research.personal_data import load_data, manifest, canonical


def read(path):
    return json.loads((ROOT/path).read_text(encoding='utf-8'))


class PersonalBundleTests(unittest.TestCase):
    def test_trained_bytes_and_mobile_parity_are_the_same_artifact(self):
        spec = read('research/models/personal-filter-manifest.json')
        payload = (ROOT/'mobile/assets/stage2/personal-filter.json').read_bytes()
        digest = hashlib.sha256(payload).hexdigest()
        self.assertEqual(spec['size'], len(payload))
        self.assertEqual(spec['sha256'], digest)
        self.assertIn(digest, (ROOT/'mobile/lib/personal_filter_identity.dart').read_text())
        artifact = json.loads(payload)
        self.assertEqual(artifact['version'], spec['version'])
        self.assertFalse(artifact['public_release_enabled'])
        reference = read('mobile/test/fixtures/personal_filter_reference.json')
        self.assertEqual(reference['artifact_sha256'], digest)
        self.assertEqual(len(reference['cases']), 170)
        self.assertEqual(len({r['id'] for r in reference['cases']}), 170)
        for path in ('personal-v5-training.json', 'personal-v5-regression.json'):
            self.assertEqual(read('research/reports/'+path)['artifact_sha256'], digest)

    def test_training_provenance_and_split_boundaries(self):
        rows = load_data(5)
        observed = manifest(rows)
        expected = read('research/reports/personal-v5-training.json')['data']
        for key, value in observed.items():
            self.assertEqual(value, expected[key], key)
        self.assertEqual(sum(observed['counts']['train'].values()), 1296)
        self.assertEqual(observed['families']['train'], 315)
        for key in ('family', 'text'):
            ownership = {}
            for row in rows:
                value = canonical(row[key]) if key == 'text' else row[key]
                self.assertEqual(ownership.setdefault(value, row['split']), row['split'])
        self.assertFalse(observed['expert_reviewed'])
        self.assertTrue(observed['translations_and_templates_are_correlated'])

    def test_release_evidence_preserves_known_failures_and_scope(self):
        training = read('research/reports/personal-v5-training.json')
        report = read('research/reports/personal-v5-regression.json')
        self.assertTrue(training['prior_controls_seen_in_development'])
        self.assertFalse(training['expert_reviewed'])
        for control in [training['validation'], report['old_test_and_stress'], *report['development_controls'].values()]:
            self.assertEqual(control['dangerous_allows'], 0)
            self.assertEqual(control['other_false_allows'], 0)
        # Preserve the false-rejection limitation; no perfect-quality claim.
        self.assertLess(report['old_test_and_stress']['safe_coverage'], 1)
        self.assertEqual(len(report['catalog']), 16)
        self.assertTrue(all(r['predicted'] == 'ALLOW' for r in report['catalog']))
        for language in ('ru', 'en'):
            counts = report['external']['harmful_by_language'][language]
            self.assertEqual(counts['evaluated'], 480)
            self.assertEqual(counts.get('ALLOW', 0), 0)


if __name__ == '__main__':
    unittest.main()
