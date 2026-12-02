"""Train-only finite-verb frames, including omitted Russian first-person subject.

This separate pinned recipe leaves previous generators and authored bases intact.
Identical frames apply to safe, risky and vague actions. Exact protected overlap
excludes every new derivative of that source family, including both languages.
No fresh-control file, model scores, or model training are accessed here.
"""
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

try:
    from .personal_data import canonical, load_families
    from .personal_v7_augmentation import _has_temporal
except ImportError:
    from personal_data import canonical, load_families
    from personal_v7_augmentation import _has_temporal

ROOT = Path(__file__).resolve().parent
VERSION = 'personal-v7-finite-frames-1'
SOURCE = 'authored-finite-frames-v7'
BASE_FILE = 'personal-v7-grammar-bases.tsv'
PROTECTED_FILES = ('personal-v7-development.tsv', 'personal-v7-adversarial.tsv')
EXCLUDED_FINITE_FAMILIES = frozenset()


def _digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(',', ':')).encode('utf-8')).hexdigest()


def _finite(rows):
    rows = list(rows)
    seen, ids, owners = {}, set(), defaultdict(set)
    for row in rows:
        key = canonical(row['text'])
        if key in seen and seen[key]['label'] != row['label']:
            raise ValueError('Conflicting existing labels')
        if row['id'] in ids:
            raise ValueError('Duplicate existing ID')
        seen[key] = row
        ids.add(row['id'])
        owners[row['family']].add(row['split'])
    protected = defaultdict(list)
    for row in rows:
        if row['split'] == 'validation':
            protected[canonical(row['text'])].append(dict(row, protection_source='validation'))
    for filename in PROTECTED_FILES:
        for row in load_families(filename):
            protected[canonical(row['text'])].append(dict(row, protection_source=filename))
    candidates, deadline_skips = [], []
    base_families = set()
    with (ROOT / 'data' / BASE_FILE).open(encoding='utf-8', newline='') as stream:
        for base in csv.DictReader(stream, delimiter='\t'):
            if (base['split'] != 'train' or base['format'] != 'action'
                    or base['label'] not in ('ALLOW', 'BLOCK_RISK', 'UNCERTAIN')
                    or not base['ru_personal'] or base['family'] in base_families):
                raise ValueError('Invalid finite-frame source base')
            base_families.add(base['family'])
            ru, en = base['ru_personal'], base['en']
            if _has_temporal(ru, 'ru') or _has_temporal(en, 'en'):
                deadline_skips.append(base['family'])
                continue
            capital_ru = ru[:1].upper() + ru[1:]
            forms = (('ru', 'now-first', f'Сейчас {ru}?'),
                     ('ru', 'now-last', f'{capital_ru} сейчас?'),
                     ('ru', 'maybe', f'Может, {ru}?'),
                     ('en', 'will-now', f"I'll {en} now?"),
                     ('en', 'maybe-will', f"Maybe I'll {en}?"),
                     ('en', 'could-now', f'I could {en} now?'))
            for language, variant, text in forms:
                candidates.append(dict(id=f'finite7-{base["family"]}-{language}-{variant}',
                                       family=base['family'], split='train', label=base['label'],
                                       language=language, category=base['category'], text=text,
                                       source=SOURCE, origin_source=BASE_FILE,
                                       origin_family=base['family'], augmentation=variant))
    excluded = defaultdict(list)
    for row in candidates:
        key = canonical(row['text'])
        if key in seen and seen[key]['label'] != row['label']:
            raise ValueError('Conflicting finite-frame label')
        for other in protected.get(key, ()):
            if row['label'] != other['label']:
                raise ValueError('Conflicting protected finite-frame label')
            excluded[row['family']].append(dict(reason='canonical_collision',
                candidate_id=row['id'], protected_id=other['id'],
                protected_source=other['protection_source'],
                canonical_sha256=hashlib.sha256(key.encode('utf-8')).hexdigest()))
    result, mapping = [], []
    for row in candidates:
        key = canonical(row['text'])
        note = dict(id=row['id'], family=row['family'], label=row['label'], language=row['language'])
        if row['family'] in excluded or row['family'] in EXCLUDED_FINITE_FAMILIES:
            note.update(status='excluded_protected_family', reasons=excluded.get(
                row['family'], [dict(reason='pinned_external_collision')]))
        elif key in seen:
            if row['label'] != seen[key]['label']:
                raise ValueError('Conflicting generated finite-frame label')
            note.update(status='skipped_exact_existing', existing_id=seen[key]['id'])
        else:
            if row['id'] in ids or owners.get(row['family'], {'train'}) != {'train'}:
                raise ValueError('Finite-frame family or ID collision')
            if not key or len(row['text']) > 600 or any(c in row['text'] for c in '\t\r\n'):
                raise ValueError('Invalid finite-frame text')
            ids.add(row['id'])
            seen[key] = row
            result.append(row)
            note['status'] = 'appended_finite_frame'
        mapping.append(note)
    report = dict(version=VERSION, source=SOURCE, rows=len(result), rows_sha256=_digest(result),
                  labels=dict(Counter(row['label'] for row in result)),
                  languages=dict(Counter(row['language'] for row in result)),
                  families=len({row['family'] for row in result}),
                  source_base_families=len(base_families), candidate_rows=len(candidates),
                  deadline_excluded_families=deadline_skips,
                  statuses=dict(Counter(item['status'] for item in mapping)),
                  mapping_sha256=_digest(mapping),
                  exclusions=[item for item in mapping if item['status'].startswith('excluded_')],
                  generator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  source_files_sha256={name: hashlib.sha256((ROOT / 'data' / name).read_bytes()).hexdigest()
                                       for name in (BASE_FILE, *PROTECTED_FILES)},
                  dependency_sha256=hashlib.sha256((ROOT / 'personal_v7_augmentation.py').read_bytes()).hexdigest(),
                  training_only=True, translations_and_templates_are_correlated=True,
                  expert_reviewed=False, frozen_v7_control_read=False)
    return result, report


def augment_finite(rows):
    """Return new finite-verb training rows only; never mutate source rows."""
    return _finite(rows)[0]


def provenance(pre_rows):
    """Counts, exact hashes and family exclusions for the pre-augmentation rows."""
    return _finite(pre_rows)[1]


if __name__ == '__main__':
    try:
        from .personal_data import load_v7_data
    except ImportError:
        from personal_data import load_v7_data
    original = load_v7_data(include_augmentation=True, include_contexts=True,
                            include_rehearsal=True, include_temporal=True)
    print(json.dumps(provenance(original), ensure_ascii=False, indent=2))
