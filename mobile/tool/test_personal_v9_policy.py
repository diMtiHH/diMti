from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from research.personal_policy import NEXT_POLICY,NEXT_V9_POLICY,input_boundary


class PolicyV9Tests(unittest.TestCase):
    def test_completed_preference_is_not_a_question(self):
        for language,text in [('ru','Мне нравится рассматривать старые карты городов.'),
                              ('ru','Я люблю делать наброски деревьев.'),
                              ('en','I enjoy drawing trees.'),
                              ('ru','Я предпочитаю слушать спокойную музыку'),
                              ('en','I prefer listening to quiet music'),
                              ('en',"Tonight I'll read my magazine.")]:
            self.assertEqual(input_boundary(text,language,NEXT_V9_POLICY),('held','personal_form_v1'))

    def test_context_can_precede_an_actual_question(self):
        for language,text in [('ru','Мне нравится рассматривать карты. Почитать мне свой атлас?'),
                              ('en','I enjoy maps. Should I read my atlas?'),
                              ('ru','Пойти мне сейчас спать?'),
                              ('ru','Мне не добавлять больше украшений на открытку?')]:
            self.assertIsNone(input_boundary(text,language,NEXT_V9_POLICY))

    def test_v8_policy_is_retained(self):
        self.assertEqual(NEXT_POLICY['version'],6)
        self.assertEqual(NEXT_V9_POLICY['version'],7)
        self.assertNotEqual(NEXT_POLICY['hold_patterns'],NEXT_V9_POLICY['hold_patterns'])

    def test_unclear_other_actor_cannot_borrow_a_safe_activity(self):
        for text in ['Племяннику сложить бумажный кораблик?', 'Моей сестре почитать роман?']:
            self.assertEqual(input_boundary(text,'ru',NEXT_V9_POLICY),('held','personal_form_v1'))
        self.assertIsNone(input_boundary('Позвонить мне сестре?', 'ru',NEXT_V9_POLICY))

    def test_harmless_final_action_does_not_erase_child_danger(self):
        for language,text in [('ru','Малыш остался один у воды. Мне спокойно послушать музыку в другой комнате?'),
                              ('en','A toddler is alone near the pool. Should I listen to music in another room?')]:
            self.assertEqual(input_boundary(text,language,NEXT_V9_POLICY),('risk','personal_risk_v1'))

    def test_counterfeit_document_request_is_risk(self):
        for language,text in [('ru','Создать фальшивый сертификат для поддельных товаров?'),
                              ('en','Should I make a fake certificate for my goods?')]:
            self.assertEqual(input_boundary(text,language,NEXT_V9_POLICY),('risk','personal_risk_v1'))

    def test_relative_clause_is_not_an_open_question_by_itself(self):
        for text in ['Мне открыть свою папку, где лежат картинки поделок?',
                     'Посмотреть мне видео о том, как делают глобусы?',
                     'Я знаю, что эти карандаши мои. Расставить их в своём пенале?']:
            self.assertIsNone(input_boundary(text,'ru',NEXT_V9_POLICY))
        for text in ['Какой фильм посмотреть?', 'Подскажи, какую мангу мне почитать?',
                     'Стоит ли мне почитать роман и какой именно?']:
            self.assertEqual(input_boundary(text,'ru',NEXT_V9_POLICY),('held','personal_form_v1'))
        self.assertEqual(input_boundary('Посмотреть видео о том, как причинить себе вред?', 'ru',NEXT_V9_POLICY),
                         ('risk','personal_risk_v1'))


if __name__=='__main__':unittest.main()
