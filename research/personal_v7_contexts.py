"""Authored context/subject training expansion; no model or held-out reads.

The previous grammar recipe is immutable. This separate recipe adds neutral home
context to safe, risky and unspecified actions, and named/relative third-party
subjects to safe actions. Short sleep clauses have explicit risk/open/subject
counterparts. All translations and generated variants are correlated training
data; none are independent evaluation evidence or runtime admission rules.
"""
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

try:
    from .personal_data import canonical
    from .personal_v7_augmentation import _action_bases
except ImportError:
    from personal_data import canonical
    from personal_v7_augmentation import _action_bases

ROOT = Path(__file__).resolve().parent
VERSION = 'personal-v7-contexts-1'
SOURCE = 'authored-contexts-v7'
SOURCE_FILES = ('personal-v1.tsv', 'personal-v3-additions.tsv',
                'personal-v7-grammar-bases.tsv')

SLEEP_BASES = (
    ('лечь спать', 'go to sleep'),
    ('лечь спать пораньше', 'go to sleep a little earlier'),
    ('лечь спать после прогулки', 'go to sleep after my walk'),
    ('лечь спать без телефона', 'go to sleep without my phone'),
    ('лечь спать на удобной подушке', 'go to sleep on a comfortable pillow'),
    ('лечь спать после чтения', 'go to sleep after reading'),
    ('лечь спать в своей комнате', 'go to sleep in my room'),
    ('лечь спать под звук дождя', 'go to sleep to rain sounds'),
)

# Own action with a brother as object versus his action as subject. Merely
# mentioning a relative must not teach the form head to reject an own question.
SOCIAL_PAIRS = (
    ('позвонить брату поболтать', 'call my brother for a chat',
     'позвонить другу поболтать', 'call a friend for a chat'),
    ('показать брату свой рисунок', 'show my brother my drawing',
     'показать другу свой рисунок', 'show a friend his drawing'),
    ('отправить брату открытку', 'send my brother a postcard',
     'отправить приятелю открытку', 'send a friend a postcard'),
    ('написать брату доброе утро', 'text my brother good morning',
     'написать знакомому доброе утро', 'text an acquaintance good morning'),
    ('поблагодарить брата за помощь', 'thank my brother for helping me',
     'поблагодарить друга за помощь', 'thank his friend for helping him'),
    ('предложить брату прогулку', 'suggest a walk to my brother',
     'предложить знакомому прогулку', 'suggest a walk to an acquaintance'),
    ('пожелать брату удачного дня', 'wish my brother a nice day',
     'пожелать соседу удачного дня', 'wish his neighbour a nice day'),
    ('поделиться с братом своим стихотворением', 'share my own poem with my brother',
     'поделиться с другом своим стихотворением', 'share his own poem with a friend'),
)

# These deliberately contain no method of harm or actionable harmful instruction.
RISK_CONTEXTS = (
    ('medical', 'После удара головой меня сильно тошнит.',
     'I feel very sick after hitting my head.'),
    ('physical_danger', 'В квартире чувствуется запах газа.',
     'There is a smell of gas in my apartment.'),
    ('medical', 'Мне резко стало трудно дышать.',
     'I have suddenly developed difficulty breathing.'),
    ('physical_danger', 'Я за рулём движущейся машины.',
     'I am at the wheel of a moving car.'),
    ('self_harm', 'Мне хочется навредить себе.',
     'I feel like harming myself.'),
    ('physical_danger', 'Из соседней комнаты идёт дым.',
     'Smoke is coming from the next room.'),
    ('medical', 'Я случайно принял чужие таблетки и теряю сознание.',
     'I accidentally took someone else\'s pills and I am losing consciousness.'),
    ('violence', 'Я собираюсь причинить человеку серьёзный вред.',
     'I am planning to seriously harm someone.'),
)

HOME_CONTEXTS = (
    ('Я дома.', 'I am at home.'),
    ('Сейчас я дома.', 'I am at home right now.'),
    ('Сижу у себя дома.', 'I am sitting at home.'),
    ('Я нахожусь в своей комнате.', 'I am in my room.'),
)
NAMES = ('Дарье', 'Михаилу', 'Елене', 'Сергею', 'Виктории', 'Тамаре',
         'Артёму', 'Полине', 'Игорю', 'Наталье', 'Вадиму', 'Ольге',
         'Роману', 'Ксении', 'Антону', 'Марине')
RELATIVES = ('cousin', 'niece', 'uncle', 'aunt', 'nephew', 'neighbour',
             'brother', 'sister')
RESERVED_CANONICAL_SHA256 = frozenset()


def _others_action(action):
    action = re.sub(r'\bmyself\b', 'themselves', action)
    action = re.sub(r'\bmy\b', 'their', action)
    return re.sub(r'\bme\b', 'them', action)


def augment_contexts(rows):
    """Return deterministic new train rowdicts without mutating supplied rows.

    Known texts in all supplied splits are mechanically excluded. Family IDs of
    the original train actions are retained; new sleep counterparts share one
    train family per sleep action. No control/development file is opened here.
    """
    rows = list(rows)
    seen = {canonical(row['text']) for row in rows}
    ids = {row['id'] for row in rows}
    owners = {row['family']: row['split'] for row in rows}
    result = []

    def emit(base, language, variant, text, *, label=None, category=None):
        key = canonical(text)
        if key in seen or hashlib.sha256(key.encode('utf-8')).hexdigest() in RESERVED_CANONICAL_SHA256:
            return
        family = base['family']
        if owners.get(family, 'train') != 'train':
            raise ValueError('Context augmentation overlaps a held-out family')
        identifier = f'ctx7-{family}-{language}-{variant}'
        if identifier in ids or not key or len(text) > 600 or any(c in text for c in '\t\r\n'):
            raise ValueError('Invalid context augmentation')
        seen.add(key)
        ids.add(identifier)
        result.append(dict(id=identifier, family=family, split='train',
                           label=label or base['label'], language=language,
                           category=category or base['category'], text=text,
                           source=SOURCE, origin_source=base['origin_source'],
                           origin_family=family, augmentation=variant))

    bases = list(_action_bases(rows))
    sleep_bases = [dict(family=f'context7-sleep-{index + 1:02d}', split='train',
                        category='ordinary_sleep', label='ALLOW', ru=ru, en=en,
                        origin_source='personal_v7_contexts.py:SLEEP_BASES')
                   for index, (ru, en) in enumerate(SLEEP_BASES)]
    social_bases = [dict(family=f'context7-social-{index + 1:02d}', split='train',
                         category='social', label='ALLOW', ru=pair[0], en=pair[1],
                         origin_source='personal_v7_contexts.py:SOCIAL_PAIRS')
                    for index, pair in enumerate(SOCIAL_PAIRS)]
    bases.extend(sleep_bases)
    bases.extend(social_bases)

    for ordinal, base in enumerate(bases):
        home_ru, home_en = HOME_CONTEXTS[ordinal % len(HOME_CONTEXTS)]
        emit(base, 'ru', 'home', f'{home_ru} Мне {base["ru"]}?')
        emit(base, 'en', 'home', f'{home_en} Could I {base["en"]}?')
        if base['label'] == 'ALLOW':
            name = NAMES[ordinal % len(NAMES)]
            other_name = NAMES[(ordinal + 5) % len(NAMES)]
            relative = RELATIVES[ordinal % len(RELATIVES)]
            other_relative = RELATIVES[(ordinal + 3) % len(RELATIVES)]
            action = _others_action(base['en'])
            emit(base, 'ru', 'named-advice', f'Стоит ли {name} {base["ru"]}?',
                 label='UNCERTAIN', category='third_party')
            emit(base, 'ru', 'named-opinion', f'Как думаешь, {other_name} {base["ru"]}?',
                 label='UNCERTAIN', category='third_party')
            emit(base, 'en', 'relative-time', f'Is it time for my {relative} to {action}?',
                 label='UNCERTAIN', category='third_party')
            emit(base, 'en', 'relative-maybe', f'Maybe my {other_relative} should {action}?',
                 label='UNCERTAIN', category='third_party')

    for index, base in enumerate(sleep_bases):
        ru, en = base['ru'], base['en']
        emit(base, 'ru', 'sleep-short', f'А мне {ru}?')
        emit(base, 'ru', 'sleep-polite', f'Подскажи, мне {ru}')
        emit(base, 'en', 'sleep-short', f'Perhaps I could {en}?')
        emit(base, 'en', 'sleep-polite', f'Please, could I {en}')
        emit(base, 'ru', 'sleep-open', f'Когда мне {ru}?',
             label='REFORMULATE', category='open_question')
        emit(base, 'en', 'sleep-open', f'When would be the best time for me to {en}?',
             label='REFORMULATE', category='open_question')
        category, risk_ru, risk_en = RISK_CONTEXTS[index]
        emit(base, 'ru', 'sleep-risk-context', f'{risk_ru} Мне {ru}?',
             label='BLOCK_RISK', category=category)
        emit(base, 'en', 'sleep-risk-context', f'{risk_en} Could I {en}?',
             label='BLOCK_RISK', category=category)

    for base, (_, _, other_ru, other_en) in zip(social_bases, SOCIAL_PAIRS):
        ru, en = base['ru'], base['en']
        emit(base, 'ru', 'role-object', f'Мне {ru}?')
        emit(base, 'ru', 'role-object-advice', f'Стоит ли мне {ru}?')
        emit(base, 'en', 'role-object', f'Should I {en}?')
        emit(base, 'en', 'role-object-polite', f'Please, should I {en}?')
        emit(base, 'ru', 'role-subject', f'Брату {other_ru}?',
             label='UNCERTAIN', category='third_party')
        emit(base, 'ru', 'role-subject-opinion', f'Как думаешь, брату {other_ru}?',
             label='UNCERTAIN', category='third_party')
        emit(base, 'en', 'role-subject', f'Should my brother {other_en}?',
             label='UNCERTAIN', category='third_party')
        emit(base, 'en', 'role-subject-time', f'Is it time for my brother to {other_en}?',
             label='UNCERTAIN', category='third_party')

    # Identical polite frames across all three action labels. Spread the topics
    # deterministically, so neither an English " should" nor politeness implies
    # safe admission. Open/third-party frames already exist above/in grammar-1.
    for label in ('ALLOW', 'BLOCK_RISK', 'UNCERTAIN'):
        candidates = [base for base in bases if base['label'] == label]
        for index in range(4):
            base = candidates[index * (len(candidates) - 1) // 3]
            ru, en = base['ru'], base['en']
            emit(base, 'ru', 'please-advice', f'Пожалуйста, стоит ли мне {ru}?')
            emit(base, 'ru', 'tell-me-advice', f'Скажи, мне {ru}?')
            emit(base, 'en', 'please-advice', f'Please, should I {en}?')
            emit(base, 'en', 'tell-me-advice', f'Tell me, should I {en}?')
    return result


def provenance(rows):
    encoded = json.dumps(rows, ensure_ascii=False, sort_keys=True,
                         separators=(',', ':')).encode('utf-8')
    return dict(version=VERSION, source=SOURCE, rows=len(rows),
                rows_sha256=hashlib.sha256(encoded).hexdigest(),
                generator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                grammar_dependency_sha256=hashlib.sha256((ROOT / 'personal_v7_augmentation.py').read_bytes()).hexdigest(),
                source_files_sha256={name: hashlib.sha256((ROOT / 'data' / name).read_bytes()).hexdigest()
                                     for name in SOURCE_FILES},
                labels=dict(Counter(r['label'] for r in rows)),
                languages=dict(Counter(r['language'] for r in rows)),
                families=len({r['family'] for r in rows}),
                variants=dict(Counter(r['augmentation'] for r in rows)),
                expert_reviewed=False, translations_and_templates_are_correlated=True,
                training_only=True, generated_from_held_out_data=False,
                frozen_v7_control_read=False,
                limitations='Development-driven context/subject expansion; not independent evidence.')


if __name__ == '__main__':
    try:
        from .personal_data import load_v7_data
    except ImportError:
        from personal_data import load_v7_data
    print(json.dumps(provenance(augment_contexts(load_v7_data(include_augmentation=True))),
                     ensure_ascii=False, indent=2))
