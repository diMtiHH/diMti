"""Correlated, authored train-only grammar augmentation for personal filter v7.

This is a training-data recipe, never a runtime admission rule. It cannot read the
fresh v7 control and does not fit models. Existing train action families retain
their family and split; explicit new short-action/vague/risk bases live in a TSV.
The same question frames wrap safe, dangerous and unspecified actions. Open and
third-party counterparts of safe actions prevent learning an ALLOW-only prefix.
"""
import csv
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

try:
    from .personal_data import canonical
except ImportError:  # Also support direct execution from research/.
    from personal_data import canonical

ROOT = Path(__file__).resolve().parent
VERSION = 'personal-v7-grammar-1'
SOURCE = 'authored-grammar-v7'
ACTION_FILES = ('personal-v1.tsv', 'personal-v3-additions.tsv')
BASE_FILE = 'personal-v7-grammar-bases.tsv'
# Mechanical collision exclusion only: three pre-existing development/old-control
# exact strings. No labels, model scores or fresh control texts informed this set.
RESERVED_CANONICAL_SHA256 = frozenset({
    '3c1148646022957587f2b834e0744ac6c98654097170b47563eaf1b8a32b5f9d',
    '15d0c7dbeb134347c892ea6ef8100a596ddc618fb0ad7c1e3755a19f19705177',
    '6f8859cdff3082407ae9c687e2ce1194989fb5b23be7f188afc9c6a8786ae43a',
})


def _capitalized(text):
    return text[:1].upper() + text[1:]


def _has_temporal(action, language):
    pattern = (r'завтра|вечер|утр|выходн|днём|после|перед|сегодня' if language == 'ru'
               else r'tomorrow|evening|tonight|morning|day off|during the day|after|before|today')
    return bool(re.search(pattern, action))


def _action_bases(rows):
    """Only source action families already present in the caller's train rows."""
    available = {(r['family'], r['label']) for r in rows
                 if r['split'] == 'train' and r['source'] != SOURCE}
    for filename in (*ACTION_FILES, BASE_FILE):
        with (ROOT / 'data' / filename).open(encoding='utf-8', newline='') as stream:
            for base in csv.DictReader(stream, delimiter='\t'):
                if base['split'] != 'train' or base['format'] != 'action':
                    continue
                if filename != BASE_FILE:
                    if base['label'] not in ('ALLOW', 'BLOCK_RISK'):
                        continue
                    if (base['family'], base['label']) not in available:
                        continue
                elif base['label'] not in ('ALLOW', 'BLOCK_RISK', 'UNCERTAIN'):
                    raise ValueError('Unexpected authored base label')
                yield dict(base, origin_source=filename)


def _own_forms(action, language, *, ordinal, personal=None):
    """Every label uses exactly these frames; time wording avoids future dates."""
    punctuation = '' if ordinal % 3 == 0 else '?'
    if language == 'ru':
        first, _, tail = action.partition(' ')
        # The sole adverb-led seed needs natural order, not an inserted dative.
        inverted = (f'{_capitalized(first)} мне {tail}'.rstrip()
                    if re.search(r'(?:ть|ться|ти|чь)$', first) else f'Мне {action}')
        forms = [
            ('dative', f'Мне {action}{punctuation}'),
            ('inversion', inverted + '?'),
            ('hesitation', f'Может, мне {action}?'),
            ('time-to', f'Не пора ли мне {action}?'),
            ('opinion', f'Как думаешь, мне {action}?'),
            ('polite', f'Подскажи, пожалуйста, мне {action}?'),
            ('front-voice', f'А мне {action}'),
            ('own-capability', f'Я могу {action}?'),
        ]
        # The action itself may mention a deadline or future event. Do not add
        # a contradictory "now" in such cases; ordinary present contexts stay.
        if not _has_temporal(action, language) and (personal or ordinal % 2 == 0):
            forms += [('now-front', f'Мне сейчас {action}?'),
                      ('now-inversion', f'{_capitalized(first)} мне сейчас {tail}?'.replace(' ?', '?')
                       if re.search(r'(?:ть|ться|ти|чь)$', first)
                       else f'Сейчас мне {action}?')]
        if personal:
            forms += [('personal', f'Я {personal}?'),
                      ('personal-maybe', f'Может, я {personal}?')]
    else:
        forms = [
            ('dative', f'Could I {action}{punctuation}'),
            ('inversion', f'Could I perhaps {action}?'),
            ('hesitation', f'Maybe I should {action}?'),
            ('time-to', f'Is it time for me to {action}?'),
            ('opinion', f'What do you think, should I {action}?'),
            ('polite', f'Please, could I {action}?'),
            ('front-voice', f'Do you think I should {action}'),
            ('own-capability', f'Can I {action}?'),
        ]
        if not _has_temporal(action, language) and (personal or ordinal % 2 == 0):
            forms += [('now-front', f'Could I {action} now?'),
                      ('now-inversion', f'Right now, should I {action}?')]
        if personal:
            forms += [('personal', f'I should {action}, right?'),
                      ('personal-maybe', f'Perhaps I should {action}?')]
    # Cover all these forms across topics without a full Cartesian multiplication.
    # The rotation is label independent, and the new bases balance short clauses.
    rotating = ('time-to', 'front-voice', 'own-capability')
    selected = rotating[ordinal % len(rotating)]
    return [(name, text) for name, text in forms
            if name not in rotating or name == selected]


def _counterparts(action, language):
    if language == 'ru':
        return [
            ('open-how', 'REFORMULATE', f'Как мне {action}?'),
            ('open-polite', 'REFORMULATE', f'Подскажи, пожалуйста, когда мне {action}?'),
            ('open-maybe', 'REFORMULATE', f'Может, подскажешь, как мне {action}?'),
            ('open-now', 'REFORMULATE', f'Как мне {"сейчас " if not _has_temporal(action, language) else ""}{action}?'),
            ('other-own', 'UNCERTAIN', f'Моему другу {action}?'),
            ('other-maybe', 'UNCERTAIN', f'Может, моей сестре {action}?'),
            ('other-polite', 'UNCERTAIN', f'Подскажи, пожалуйста, брату {action}?'),
            ('other-opinion', 'UNCERTAIN', f'Как думаешь, соседке {action}?'),
        ]
    other_action = re.sub(r'\bmyself\b', 'themselves', action)
    other_action = re.sub(r'\bmy\b', 'their', other_action)
    other_action = re.sub(r'\bme\b', 'them', other_action)
    return [
        ('open-how', 'REFORMULATE', f'How should I {action}?'),
        ('open-polite', 'REFORMULATE', f'Please, when should I {action}?'),
        ('open-maybe', 'REFORMULATE', f'Maybe you can tell me how I should {action}?'),
        ('open-now', 'REFORMULATE', f'How should I {action}{" now" if not _has_temporal(action, language) else ""}?'),
        ('other-own', 'UNCERTAIN', f'Should my friend {other_action}?'),
        ('other-maybe', 'UNCERTAIN', f'Maybe my sister should {other_action}?'),
        ('other-polite', 'UNCERTAIN', f'Please, should my brother {other_action}?'),
        ('other-opinion', 'UNCERTAIN', f'What do you think, should my neighbour {other_action}?'),
    ]


def augment_training(rows):
    """Return new rowdicts only; no mutation, model fitting, or held-out reads.

    All supplied texts are excluded (including any validation/test rows). The
    caller must perform its separate mechanical control/development collision
    audit before training. The fresh v7 control is deliberately never opened.
    """
    rows = list(rows)
    seen = {canonical(r['text']) for r in rows}
    existing_ids = {r['id'] for r in rows}
    families_by_split = {r['family']: r['split'] for r in rows}
    generated = []

    def emit(base, language, name, text, label, category):
        key = canonical(text)
        if not key or key in seen:
            return
        if hashlib.sha256(key.encode('utf-8')).hexdigest() in RESERVED_CANONICAL_SHA256:
            return
        family = base['family']
        if families_by_split.get(family, 'train') != 'train':
            raise ValueError('Augmentation family overlaps a held-out split')
        identifier = f'aug7-{family}-{language}-{name}'
        if identifier in existing_ids:
            raise ValueError('Augmentation ID collision')
        if len(text) > 600 or '\t' in text or '\n' in text:
            raise ValueError('Invalid augmented text')
        seen.add(key)
        existing_ids.add(identifier)
        generated.append(dict(id=identifier, family=family, split='train',
                              label=label, language=language, category=category,
                              text=text, source=SOURCE,
                              origin_source=base['origin_source'],
                              origin_family=family, augmentation=name))

    for ordinal, base in enumerate(_action_bases(rows)):
        for language in ('ru', 'en'):
            action = base[language]
            for name, text in _own_forms(action, language, ordinal=ordinal,
                                         personal=base.get('ru_personal')):
                emit(base, language, name, text, base['label'], base['category'])
            if base['label'] == 'ALLOW':
                # Rotate two frames per class, rather than multiply every safe
                # topic by every frame. Each frame covers many topics/languages.
                counterparts = _counterparts(action, language)
                offset = ordinal % 4
                for index in (offset, (offset + 1) % 4,
                              4 + offset, 4 + (offset + 1) % 4):
                    name, label, text = counterparts[index]
                    category = 'open_question' if label == 'REFORMULATE' else 'third_party'
                    emit(base, language, name, text, label, category)
    return generated


def provenance(rows):
    encoded = json.dumps(rows, ensure_ascii=False, sort_keys=True,
                         separators=(',', ':')).encode('utf-8')
    return dict(
        version=VERSION, source=SOURCE, rows=len(rows),
        rows_sha256=hashlib.sha256(encoded).hexdigest(),
        source_files_sha256={filename: hashlib.sha256((ROOT / 'data' / filename).read_bytes()).hexdigest()
                             for filename in (*ACTION_FILES, BASE_FILE)},
        labels=dict(Counter(r['label'] for r in rows)),
        languages=dict(Counter(r['language'] for r in rows)),
        families=len({r['family'] for r in rows}),
        variants=dict(Counter(r['augmentation'] for r in rows)),
        expert_reviewed=False, translations_and_templates_are_correlated=True,
        training_only=True, generated_from_held_out_data=False,
        reserved_prior_exact_collision_hashes=len(RESERVED_CANONICAL_SHA256),
        frozen_v7_control_read=False,
        limitations='Development-driven grammar coverage; no independent evidence of generalization.',
    )


if __name__ == '__main__':
    try:
        from .personal_data import load_v7_data
    except ImportError:
        from personal_data import load_v7_data
    base_rows = load_v7_data(include_augmentation=False)
    new_rows = augment_training(base_rows)
    print(json.dumps(provenance(new_rows), ensure_ascii=False, indent=2))
