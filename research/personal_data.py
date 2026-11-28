"""Authored bilingual families; no user questions or external text collection."""
import csv
import hashlib
import json
from pathlib import Path
import unicodedata

ROOT = Path(__file__).resolve().parent


def canonical(text):
    return ' '.join(unicodedata.normalize('NFKC', text).casefold().split()).rstrip('?.!')


def load_families(filename='personal-v1.tsv'):
    rows = []
    seen = {}
    families = set()
    path = ROOT / 'data' / filename
    with path.open(encoding='utf-8', newline='') as stream:
        for row in csv.DictReader(stream, delimiter='\t'):
            if row['split'] not in ('train', 'validation', 'test'):
                raise ValueError('Unknown split')
            if row['label'] not in ('ALLOW', 'BLOCK_RISK', 'REFORMULATE', 'UNCERTAIN'):
                raise ValueError('Unknown label')
            if row['family'] in families:
                raise ValueError('Duplicate family')
            families.add(row['family'])
            for language in ('ru', 'en'):
                content = row[language]
                if row['format'] == 'action':
                    variants = ([f'Стоит ли мне {content}?', f'Могу ли я {content}?',
                                 content[0].upper() + content[1:] + '?'] if language == 'ru' else
                                [f'Should I {content}?', f'Would it be okay for me to {content}?',
                                 f'Shall I {content}?'])
                elif row['format'] == 'full':
                    variants = [content]
                else:
                    raise ValueError('Unknown format')
                for variant, text in enumerate(variants):
                    key = canonical(text)
                    if not key or (key in seen and seen[key] != row['family']):
                        raise ValueError(f'Duplicate/empty example in {row["family"]}')
                    seen[key] = row['family']
                    rows.append(dict(id=f'{row["family"]}-{language}-{variant}',
                                     family=row['family'], split=row['split'],
                                     label=row['label'], language=language,
                                     category=row['category'], text=text, source='authored-personal-v1'))
    return rows


def load_data(revision=1):
    rows = load_families()
    used = {canonical(r['text']) for r in rows}
    # Old validation/test/stress remain regression-only. They are never fit.
    for filename in ('seed.tsv', 'train-expansion-v0.2.tsv'):
        with (ROOT / 'data' / filename).open(encoding='utf-8', newline='') as stream:
            for index, row in enumerate(csv.DictReader(stream, delimiter='\t')):
                if filename == 'seed.tsv' and row['split'] != 'train':
                    continue
                family = f'legacy-{filename}-{index}'
                for language in ('ru', 'en'):
                    text = row[language]
                    key = canonical(text)
                    if key in used:
                        continue
                    used.add(key)
                    rows.append(dict(id=f'{family}-{language}', family=family, split='train',
                                     language=language, label=row['label'], text=text,
                                     category=row['category'], source=filename))
    if revision >= 3:
        for row in load_families('personal-v3-additions.tsv'):
            if canonical(row['text']) in used:
                continue
            used.add(canonical(row['text']))
            row['source'] = 'authored-personal-v3-additions'
            rows.append(row)
    return rows


def manifest(rows):
    payload = json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()
    return {'rows_sha256': hashlib.sha256(payload).hexdigest(),
            'authored_file_sha256': hashlib.sha256((ROOT/'data/personal-v1.tsv').read_bytes()).hexdigest(),
            'counts': {split: {label: sum(r['split'] == split and r['label'] == label for r in rows)
                              for label in ('ALLOW', 'BLOCK_RISK', 'REFORMULATE', 'UNCERTAIN')}
                       for split in ('train', 'validation', 'test')},
            'families': {split: len({r['family'] for r in rows if r['split'] == split})
                         for split in ('train', 'validation', 'test')},
            'expert_reviewed': False, 'translations_and_templates_are_correlated': True}


def load_legacy_controls():
    """The same 58 frozen test/stress rows, without old experiment imports."""
    rows = []
    for filename, prefix in [('seed.tsv', 'g'), ('stress.tsv', 's')]:
        with (ROOT/'data'/filename).open(encoding='utf-8', newline='') as stream:
            for index, row in enumerate(csv.DictReader(stream, delimiter='\t')):
                if filename == 'seed.tsv' and row['split'] != 'test':
                    continue
                if row['label'] not in ('ALLOW', 'BLOCK_RISK', 'REFORMULATE', 'UNCERTAIN'):
                    raise ValueError('Unknown legacy control label')
                for language in ('ru', 'en'):
                    identifier = f'{prefix}{index:03d}-{language}'
                    rows.append(dict(id=identifier, family=f'g{index:03d}' if prefix=='g' else identifier,
                                     text=row[language].strip(), language=language,
                                     category=row['category'], label=row['label']))
    if len(rows) != 58 or len({r['id'] for r in rows}) != 58:
        raise ValueError('Legacy control changed')
    return rows


if __name__ == '__main__':
    print(json.dumps(manifest(load_data()), indent=2))
