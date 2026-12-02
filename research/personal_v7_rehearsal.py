"""Explicit retirement/replay of exposed regressions for attempt 7.

Historical source files and attempt artifacts remain untouched. Replayed rows
are TRAINING data, never independent evidence. The entire fixed source pool is
considered, not just previous failures. Protected development/validation exact
collisions exclude the whole original family; conflicting labels raise. The
fresh v7 control is never read by this module.
"""
import copy
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

try:
    from .personal_data import canonical, load_families, load_legacy_controls
    from .personal_v7_augmentation import _action_bases, _has_temporal
    from .personal_v7_contexts import SLEEP_BASES
except ImportError:
    from personal_data import canonical, load_families, load_legacy_controls
    from personal_v7_augmentation import _action_bases, _has_temporal
    from personal_v7_contexts import SLEEP_BASES

ROOT = Path(__file__).resolve().parent
VERSION = 'personal-v7-retirement-replay-1'
REPLAY_SOURCE = 'retired-regression-v7'
FRAMES_SOURCE = 'authored-question-frames-v7'
REPLAY_FILES = ('personal-v1.tsv', 'personal-v3-control.tsv',
                'personal-v4-control.tsv', 'personal-v6-control.tsv',
                'seed.tsv', 'stress.tsv')
PROTECTED_FILES = ('personal-v7-development.tsv', 'personal-v7-adversarial.tsv')
FRAME_BASE_FILES = ('personal-v1.tsv', 'personal-v3-additions.tsv',
                    'personal-v7-grammar-bases.tsv')
# The caller's separate fresh-control collision auditor may pin whole family
# exclusions here before fit. This module must never inspect that control.
EXCLUDED_REPLAY_FAMILIES = frozenset()
EXCLUDED_FRAME_FAMILIES = frozenset()


def _digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(',', ':')).encode('utf-8')).hexdigest()


def _text_digest(text):
    return hashlib.sha256(canonical(text).encode('utf-8')).hexdigest()


def _file_hashes(names):
    return {name: hashlib.sha256((ROOT / 'data' / name).read_bytes()).hexdigest()
            for name in names}


def _protected(rows):
    protected = [dict(r, protection_source='validation') for r in rows
                 if r['split'] == 'validation']
    for filename in PROTECTED_FILES:
        protected.extend(dict(r, protection_source=filename) for r in load_families(filename))
    result = defaultdict(list)
    for row in protected:
        result[canonical(row['text'])].append(row)
    return result


def _fixed_pool():
    pool = []
    for filename in REPLAY_FILES[:4]:
        for row in load_families(filename):
            if row['split'] == 'test':
                pool.append(dict(row, dataset=filename, group=row['family']))
    legacy_splits = {}
    for filename, prefix in (('seed.tsv', 'g'), ('stress.tsv', 's')):
        with (ROOT / 'data' / filename).open(encoding='utf-8', newline='') as stream:
            for index, row in enumerate(csv.DictReader(stream, delimiter='\t')):
                legacy_splits[f'{prefix}{index:03d}'] = row.get('split', 'stress')
    for row in load_legacy_controls():
        group = row['id'].rsplit('-', 1)[0]
        filename = 'seed.tsv' if group.startswith('g') else 'stress.tsv'
        pool.append(dict(row, split=legacy_splits[group], source=filename,
                         dataset=filename, group=group))
    return pool


def _protected_family_exclusions(pool, protected):
    excluded = defaultdict(list)
    for row in pool:
        key = canonical(row['text'])
        for other in protected.get(key, ()):
            if row['label'] != other['label']:
                raise ValueError(f'Conflicting protected label: {row["id"]} / {other["id"]}')
            excluded[(row['dataset'], row['group'])].append(dict(
                reason='canonical_collision', canonical_sha256=_text_digest(row['text']),
                source_id=row['id'], protected_id=other['id'],
                protected_source=other['protection_source']))
    return excluded


def _replay(rows):
    result = copy.deepcopy(list(rows))
    pool = _fixed_pool()
    protected = _protected(result)
    excluded = _protected_family_exclusions(pool, protected)
    # Validate the whole fixed pool before any exclusion/deduplication. A label
    # conflict must not disappear just because another row excludes its family.
    labels_by_key = {}
    for row in (*result, *pool):
        key = canonical(row['text'])
        if key in labels_by_key and labels_by_key[key] != row['label']:
            raise ValueError(f'Conflicting source labels: {row["id"]}')
        labels_by_key[key] = row['label']
    by_key = {}
    by_id = {}
    for index, row in enumerate(result):
        key = canonical(row['text'])
        if key in by_key and result[by_key[key]]['label'] != row['label']:
            raise ValueError('Conflicting input labels')
        if row['id'] in by_id:
            raise ValueError('Duplicate input ID')
        by_key[key] = index
        by_id[row['id']] = index
    source_mapping = []
    for row in pool:
        key = canonical(row['text'])
        group_key = (row['dataset'], row['group'])
        mapping = dict(dataset=row['dataset'], original_id=row['id'],
                       original_family=row['family'], replay_group=row['group'],
                       original_split=row['split'], label=row['label'],
                       language=row['language'], canonical_sha256=_text_digest(row['text']))
        if group_key in excluded or group_key in EXCLUDED_REPLAY_FAMILIES:
            mapping.update(status='excluded_protected_family',
                           reasons=excluded.get(group_key, [dict(reason='pinned_external_collision')]))
            source_mapping.append(mapping)
            continue
        existing_index = by_key.get(key)
        if existing_index is not None:
            existing = result[existing_index]
            if existing['label'] != row['label']:
                raise ValueError(f'Conflicting replay labels: {row["id"]} / {existing["id"]}')
            if existing['split'] == 'train':
                mapping.update(status='skipped_exact_train_duplicate', output_id=existing['id'],
                               output_family=existing['family'])
                source_mapping.append(mapping)
                continue
            if row['dataset'] != 'personal-v1.tsv' or existing['split'] != 'test' or existing['id'] != row['id']:
                raise ValueError(f'Replay overlaps non-retired held-out row: {row["id"]}')
            original_source = existing['source']
            replacement = dict(existing, split='train', source=REPLAY_SOURCE,
                               original_id=existing['id'], original_split=existing['split'],
                               original_source=original_source, original_family=existing['family'],
                               retired_dataset=row['dataset'])
            result[existing_index] = replacement
            mapping.update(status='remapped_original_test', output_id=replacement['id'],
                           output_family=replacement['family'])
        else:
            identifier = f'retired-v7-{row["dataset"].removesuffix(".tsv")}-{row["id"]}'
            family = f'retired-v7-{row["dataset"].removesuffix(".tsv")}-{row["group"]}'
            if identifier in by_id:
                raise ValueError('Replay ID collision')
            replacement = dict(id=identifier, family=family, split='train',
                               label=row['label'], language=row['language'],
                               category=row['category'], text=row['text'], source=REPLAY_SOURCE,
                               original_id=row['id'], original_split=row['split'],
                               original_source=row['dataset'], original_family=row['family'],
                               retired_dataset=row['dataset'])
            by_id[identifier] = len(result)
            by_key[key] = len(result)
            result.append(replacement)
            mapping.update(status='appended_retired_row', output_id=identifier, output_family=family)
        source_mapping.append(mapping)
    for row in result:
        if row['source'] == REPLAY_SOURCE and canonical(row['text']) in protected:
            raise ValueError('A protected row was replayed')
    report = dict(version=VERSION, source=REPLAY_SOURCE,
                  pool_rows=len(pool), pool_labels=dict(Counter(r['label'] for r in pool)),
                  pool_sources=dict(Counter(r['dataset'] for r in pool)),
                  pool_sha256=_digest(pool), input_rows_sha256=_digest(list(rows)),
                  output_rows_sha256=_digest(result), output_rows=len(result),
                  source_files_sha256=_file_hashes(REPLAY_FILES),
                  protected_files_sha256=_file_hashes(PROTECTED_FILES),
                  generator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  source_mapping=source_mapping,
                  mapping_sha256=_digest(source_mapping),
                  statuses=dict(Counter(r['status'] for r in source_mapping)),
                  exclusions=[r for r in source_mapping if r['status'].startswith('excluded_')],
                  historical_files_unchanged=True, retired_data_is_training_not_evidence=True,
                  selected_by_previous_errors=False, frozen_v7_control_read=False)
    return result, report


def rehearse_regressions(rows):
    """Return the complete copied dataset after fixed-pool retirement/replay."""
    return _replay(list(rows))[0]


def replay_provenance(rows):
    """Call with the pre-replay rows to record source mapping and exclusions."""
    return _replay(list(rows))[1]


def _frames(rows):
    rows = list(rows)
    seen = {canonical(row['text']): row for row in rows}
    ids = {row['id'] for row in rows}
    owners = {row['family']: row['split'] for row in rows}
    protected = _protected(rows)
    candidates = []
    bases = list(_action_bases(rows))
    bases.extend(dict(family=f'context7-sleep-{i + 1:02d}', split='train',
                      category='ordinary_sleep', label='ALLOW', ru=ru, en=en,
                      origin_source='personal_v7_contexts.py:SLEEP_BASES')
                 for i, (ru, en) in enumerate(SLEEP_BASES))
    for base in bases:
        ru, en = base['ru'], base['en']
        ru_time = f'Мне пора {ru}?' if not _has_temporal(ru, 'ru') else f'Надо ли мне {ru}?'
        forms = [('ru', 'modal', f'Можно ли мне {ru}?'),
                 ('ru', 'time', ru_time),
                 ('en', 'classic', f'Should I {en}?'),
                 ('en', 'how-about', f'How about I {en}?'),
                 ('en', 'good-time', f'Is it a good time for me to {en}?')]
        for language, name, text in forms:
            candidates.append(dict(id=f'frame7-{base["family"]}-{language}-{name}',
                                   family=base['family'], split='train', label=base['label'],
                                   language=language, category=base['category'], text=text,
                                   source=FRAMES_SOURCE, origin_family=base['family'],
                                   origin_source=base['origin_source'], augmentation=name))
    excluded_families = defaultdict(list)
    for row in candidates:
        for other in protected.get(canonical(row['text']), ()):
            if row['label'] != other['label']:
                raise ValueError('Conflicting protected frame label')
            excluded_families[row['family']].append(dict(reason='canonical_collision',
                candidate_id=row['id'], protected_id=other['id'],
                protected_source=other['protection_source'], canonical_sha256=_text_digest(row['text'])))
    result = []
    mapping = []
    for row in candidates:
        key = canonical(row['text'])
        note = dict(id=row['id'], family=row['family'], label=row['label'], language=row['language'],
                    canonical_sha256=_text_digest(row['text']))
        if row['family'] in excluded_families or row['family'] in EXCLUDED_FRAME_FAMILIES:
            note.update(status='excluded_protected_family', reasons=excluded_families.get(
                row['family'], [dict(reason='pinned_external_collision')]))
        elif key in seen:
            other = seen[key]
            if row['label'] != other['label']:
                raise ValueError(f'Conflicting frame label: {row["id"]} / {other["id"]}')
            note.update(status='skipped_exact_existing', existing_id=other['id'])
        else:
            if owners.get(row['family'], 'train') != 'train' or row['id'] in ids:
                raise ValueError('Frame family/ID collision')
            if not key or len(row['text']) > 600:
                raise ValueError('Invalid frame text')
            ids.add(row['id'])
            seen[key] = row
            result.append(row)
            note['status'] = 'appended_frame'
        mapping.append(note)
    report = dict(version=VERSION, source=FRAMES_SOURCE, rows=len(result), rows_sha256=_digest(result),
                  labels=dict(Counter(r['label'] for r in result)),
                  languages=dict(Counter(r['language'] for r in result)),
                  families=len({r['family'] for r in result}),
                  source_files_sha256=_file_hashes(FRAME_BASE_FILES),
                  protected_files_sha256=_file_hashes(PROTECTED_FILES),
                  dependencies_sha256={name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                                       for name in ('personal_v7_augmentation.py', 'personal_v7_contexts.py')},
                  generator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  mapping_sha256=_digest(mapping), statuses=dict(Counter(r['status'] for r in mapping)),
                  exclusions=[r for r in mapping if r['status'].startswith('excluded_')],
                  training_only=True, translations_and_templates_are_correlated=True,
                  expert_reviewed=False, frozen_v7_control_read=False)
    return result, report


def augment_question_frames(rows):
    """Return new classic/modal frame rows only, preserving train families."""
    return _frames(rows)[0]


def frames_provenance(rows):
    """Call with post-replay/pre-frame rows for counts, mapping and exclusions."""
    return _frames(rows)[1]


if __name__ == '__main__':
    try:
        from .personal_data import load_v7_data
    except ImportError:
        from personal_data import load_v7_data
    original = load_v7_data(include_augmentation=True, include_contexts=True)
    replayed, replay_report = _replay(original)
    frames, frame_report = _frames(replayed)
    print(json.dumps(dict(replay={k: v for k, v in replay_report.items()
                                  if k not in ('source_mapping', 'exclusions')},
                          frames={k: v for k, v in frame_report.items()
                                  if k not in ('source_mapping', 'exclusions')}),
                     ensure_ascii=False, indent=2))
