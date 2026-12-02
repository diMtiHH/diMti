"""Bind the cross-runtime grammar corpus to the actual training specification."""
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from research.personal_grammar import GRAMMAR_SPEC,grammar_features

class QuestionGrammarTests(unittest.TestCase):
    def test_shared_vectors_cover_both_values_of_every_indicator(self):
        data=json.loads((ROOT/'mobile/test/fixtures/question_grammar_reference.json').read_bytes())
        self.assertEqual(data['spec'],GRAMMAR_SPEC)
        covered=set()
        for row in data['cases']:
            with self.subTest(id=row['id']):
                result=grammar_features(row['text'])
                self.assertEqual(row['features'],result)
                covered.update(enumerate(result))
        self.assertEqual(len(covered),data['covered_feature_values'])
        self.assertEqual(len(covered),90)

    def test_no_runtime_dependent_word_or_space_boundaries(self):
        for pattern in GRAMMAR_SPEC['patterns']:
            for shorthand in (r'\b',r'\s',r'\S'):
                self.assertNotIn(shorthand,pattern)

if __name__=='__main__':unittest.main()
