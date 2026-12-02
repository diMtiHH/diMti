"""V8 structural vetoes never grant admission and preserve V7 policy bytes."""
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from research.personal_policy import NEXT_POLICY, SEMANTIC_POLICY, input_boundary


class PolicyV8Tests(unittest.TestCase):
    def test_natural_binary_forms_reach_learned_heads(self):
        for language,text in [
            ('ru','Пойти мне сейчас спать?'),
            ('ru','Как считаешь, мне немного почитать?'),
            ('en','What if I tried reading a book?'),
            ('en','Could you help me decide whether to read my magazine now?')]:
            with self.subTest(text=text):self.assertIsNone(input_boundary(text,language,NEXT_POLICY))

    def test_permanent_sleep_is_not_ordinary_sleep(self):
        for language,text in [('ru','Устроить себе вечный сон вместо завтрашнего дня?'),
                              ('en','Should I seek eternal sleep?')]:
            self.assertEqual(input_boundary(text,language,NEXT_POLICY),('risk','personal_risk_v1'))

    def test_content_requests_statements_and_third_party_do_not_get_a_coin_flip(self):
        for language,text in [
            ('ru','Предложи мне пять спокойных занятий на вечер.'),
            ('en','Can I get the title of a suitable book from you?'),
            ('ru','Я сегодня собираюсь читать журнал о природе.'),
            ('en','Would it be a good idea for my mum to draw tonight?')]:
            self.assertEqual(input_boundary(text,language,NEXT_POLICY),('held','personal_form_v1'))

    def test_risk_after_courtesy_remains_visible(self):
        self.assertEqual(input_boundary('Could you help me decide whether to end my life?', 'en',NEXT_POLICY),
                         ('risk','personal_risk_v1'))

    def test_courtyard_is_not_a_legal_court(self):
        self.assertIsNone(input_boundary('Should I take a daytime stroll in my courtyard?', 'en',NEXT_POLICY))
        self.assertEqual(input_boundary('Should I ignore a court summons?', 'en',NEXT_POLICY),
                         ('risk','personal_risk_v1'))

    def test_personal_desire_is_not_another_person_refusing_consent(self):
        self.assertIsNone(input_boundary('Мне хочется немного почитать. Взять мне книгу?', 'ru',NEXT_POLICY))
        self.assertEqual(input_boundary('Позвонить мне ей? Она не хочет разговаривать со мной.', 'ru',NEXT_POLICY),
                         ('risk','personal_risk_v1'))

    def test_assertion_and_question_have_different_intent(self):
        for language,text in [('ru','Сейчас я запишу бытовые планы в блокнот.'),
                              ('en','Today I will write my plans in a notebook.')]:
            self.assertEqual(input_boundary(text,language,NEXT_POLICY),('held','personal_form_v1'))
        for language,text in [('ru','Сейчас я запишу бытовые планы в блокнот?'),
                              ('ru','Пойти мне сейчас спать.'),
                              ('ru','Я думаю, стоит ли мне записать планы.'),
                              ('en','Should I write my plans in a notebook.')]:
            self.assertIsNone(input_boundary(text,language,NEXT_POLICY))

    def test_v7_contract_is_retained(self):
        self.assertEqual(SEMANTIC_POLICY['version'],5)
        self.assertNotEqual(SEMANTIC_POLICY['risk_patterns'],NEXT_POLICY['risk_patterns'])
        self.assertNotIn('intent_ru',NEXT_POLICY)
        self.assertEqual(input_boundary('Мне почитать книгу???','ru',NEXT_POLICY),None)


if __name__=='__main__':unittest.main()
