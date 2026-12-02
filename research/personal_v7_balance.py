"""Pinned train-only family/class balancing and temporal-frame recipe.

Uses only the Python standard library. Family weights are computed separately
for each head's actual training subset, then classes are balanced using that
weighted mass. The caller must disable additional estimator class balancing.
Old recipes and model artifacts are never modified; the fresh control is never
read. Protected exact collisions exclude an entire newly generated family.
"""
import hashlib
import json
import math
import numbers
import struct
from collections import Counter, defaultdict
from pathlib import Path

try:
    from .personal_data import canonical, load_families
    from .personal_v7_augmentation import _action_bases, _has_temporal
    from .personal_v7_contexts import SLEEP_BASES
except ImportError:
    from personal_data import canonical, load_families
    from personal_v7_augmentation import _action_bases, _has_temporal
    from personal_v7_contexts import SLEEP_BASES

ROOT = Path(__file__).resolve().parent
VERSION = 'personal-v7-family-balance-temporal-1'
SOURCE = 'authored-temporal-frames-v7'
PROTECTED_FILES = ('personal-v7-development.tsv', 'personal-v7-adversarial.tsv')
BASE_FILES = ('personal-v1.tsv', 'personal-v3-additions.tsv',
              'personal-v7-grammar-bases.tsv')
EXCLUDED_TEMPORAL_FAMILIES = frozenset()


def _digest(value):
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True,
                         separators=(',', ':')).encode('utf-8')
    return hashlib.sha256(encoded).hexdigest()


def _target(value):
    # Also handles common numeric scalar types without importing NumPy.
    if isinstance(value, numbers.Integral):
        return int(value)
    if isinstance(value, numbers.Real):
        value = float(value)
        if math.isfinite(value):
            return value
    if isinstance(value, str) and value:
        return value
    raise ValueError('Expected a finite categorical target')


def _weight_inputs(subset, target_y):
    subset, targets = list(subset), [_target(value) for value in target_y]
    if not subset or len(subset) != len(targets):
        raise ValueError('Nonempty subset and matching target length required')
    if any(row.get('split', 'train') != 'train' for row in subset):
        raise ValueError('Sample weights are training-only')
    if any(not isinstance(row.get('family'), str) or not row['family'] for row in subset):
        raise ValueError('Every training row needs a family')
    family_counts = Counter(row['family'] for row in subset)
    initial = [1.0 / family_counts[row['family']] for row in subset]
    classes = sorted(set(targets), key=lambda value: (type(value).__name__, str(value)))
    masses = {label: math.fsum(weight for weight, target in zip(initial, targets)
                                if target == label) for label in classes}
    return subset, targets, family_counts, initial, classes, masses


def sample_weights(subset, target_y):
    """Return positive floats: family balance, effective class balance, mean 1.

    w0[i] = 1 / count(family[i]) in this head's subset.
    mc = sum(w0[i] for target[i] == c).
    w[i] = w0[i] * N / (number_of_classes * mc).

    Consequently each class has weighted mass N/K and total mass N. Families
    spanning classes need not retain identical final mass after class balancing.
    This is the complete weighting scheme; use estimator class_weight=None.
    """
    subset, targets, _, initial, classes, masses = _weight_inputs(subset, target_y)
    count = len(subset)
    weights = [weight * count / (len(classes) * masses[target])
               for weight, target in zip(initial, targets)]
    if any(not math.isfinite(weight) or weight <= 0 for weight in weights):
        raise ValueError('Invalid sample weight')
    return weights


def weight_provenance(subset, target_y):
    """Compact per-head record; float64 LE SHA is sensitive to row order."""
    subset, targets, families, initial, classes, masses = _weight_inputs(subset, target_y)
    weights = sample_weights(subset, targets)
    class_records = [dict(target=label, raw_rows=sum(target == label for target in targets),
                          family_weighted_mass_before=masses[label],
                          effective_weighted_mass_after=math.fsum(
                              weight for weight, target in zip(weights, targets) if target == label))
                     for label in classes]
    family_mass = defaultdict(list)
    for row, weight in zip(subset, weights):
        family_mass[row['family']].append(weight)
    final_family_mass = [math.fsum(values) for values in family_mass.values()]
    return dict(version=VERSION, rows=len(subset), families=len(families),
                family_size_min=min(families.values()), family_size_max=max(families.values()),
                family_weighted_total_before=math.fsum(initial),
                classes=class_records, total_weight=math.fsum(weights),
                mean_weight=math.fsum(weights) / len(weights),
                min_weight=min(weights), max_weight=max(weights),
                final_family_mass_min=min(final_family_mass),
                final_family_mass_max=max(final_family_mass),
                weights_sha256=hashlib.sha256(b''.join(struct.pack('<d', weight) for weight in weights)).hexdigest(),
                weights_encoding='ordered IEEE-754 float64 little-endian',
                ordered_family_target_sha256=_digest([(row['family'], target)
                                                      for row, target in zip(subset, targets)]),
                generator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                normalization='inverse family size; effective class mass balance; mean one',
                estimator_class_weight=None, training_only=True)


def _temporal(rows):
    rows = list(rows)
    seen = {canonical(row['text']): row for row in rows}
    ids = {row['id'] for row in rows}
    owners = {row['family']: row['split'] for row in rows}
    protected = defaultdict(list)
    for row in rows:
        if row['split'] == 'validation':
            protected[canonical(row['text'])].append(dict(row, protection_source='validation'))
    for filename in PROTECTED_FILES:
        for row in load_families(filename):
            protected[canonical(row['text'])].append(dict(row, protection_source=filename))
    bases = list(_action_bases(rows))
    bases.extend(dict(family=f'context7-sleep-{index + 1:02d}', split='train',
                      category='ordinary_sleep', label='ALLOW', ru=ru, en=en,
                      origin_source='personal_v7_contexts.py:SLEEP_BASES')
                 for index, (ru, en) in enumerate(SLEEP_BASES))
    candidates = []
    deadline_skips = []
    for base in bases:
        # Omit the whole bilingual base when either translation already fixes
        # timing. This also keeps paired temporal variants in the same family.
        if _has_temporal(base['ru'], 'ru') or _has_temporal(base['en'], 'en'):
            deadline_skips.append(base['family'])
            continue
        forms = (('ru', 'classic-now', f'Стоит ли мне сейчас {base["ru"]}?'),
                 ('ru', 'how-about-now', f'А мне сейчас {base["ru"]}?'),
                 ('en', 'classic-now', f'Should I {base["en"]} now?'),
                 ('en', 'how-about-now', f'How about I {base["en"]} now?'))
        for language, variant, text in forms:
            candidates.append(dict(id=f'temporal7-{base["family"]}-{language}-{variant}',
                                   family=base['family'], split='train', label=base['label'],
                                   language=language, category=base['category'], text=text,
                                   source=SOURCE, origin_family=base['family'],
                                   origin_source=base['origin_source'], augmentation=variant))
    excluded = defaultdict(list)
    for row in candidates:
        for other in protected.get(canonical(row['text']), ()):
            if row['label'] != other['label']:
                raise ValueError('Conflicting protected temporal label')
            excluded[row['family']].append(dict(reason='canonical_collision',
                candidate_id=row['id'], protected_id=other['id'],
                protected_source=other['protection_source'],
                canonical_sha256=hashlib.sha256(canonical(row['text']).encode('utf-8')).hexdigest()))
    result, mapping = [], []
    for row in candidates:
        key = canonical(row['text'])
        note = dict(id=row['id'], family=row['family'], label=row['label'], language=row['language'])
        if row['family'] in excluded or row['family'] in EXCLUDED_TEMPORAL_FAMILIES:
            note.update(status='excluded_protected_family', reasons=excluded.get(
                row['family'], [dict(reason='pinned_external_collision')]))
        elif key in seen:
            if row['label'] != seen[key]['label']:
                raise ValueError('Conflicting existing temporal label')
            note.update(status='skipped_exact_existing', existing_id=seen[key]['id'])
        else:
            if row['id'] in ids or owners.get(row['family'], 'train') != 'train':
                raise ValueError('Temporal family or ID collision')
            if not key or len(row['text']) > 600:
                raise ValueError('Invalid temporal text')
            seen[key] = row
            ids.add(row['id'])
            result.append(row)
            note['status'] = 'appended_temporal_frame'
        mapping.append(note)
    report = dict(version=VERSION, source=SOURCE, rows=len(result), rows_sha256=_digest(result),
                  labels=dict(Counter(row['label'] for row in result)),
                  languages=dict(Counter(row['language'] for row in result)),
                  families=len({row['family'] for row in result}),
                  candidate_rows=len(candidates), deadline_excluded_families=deadline_skips,
                  statuses=dict(Counter(item['status'] for item in mapping)),
                  mapping_sha256=_digest(mapping),
                  exclusions=[item for item in mapping if item['status'].startswith('excluded_')],
                  generator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  source_files_sha256={name: hashlib.sha256((ROOT / 'data' / name).read_bytes()).hexdigest()
                                       for name in (*BASE_FILES, *PROTECTED_FILES)},
                  dependency_sha256={name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                                      for name in ('personal_v7_augmentation.py', 'personal_v7_contexts.py')},
                  training_only=True, translations_and_templates_are_correlated=True,
                  expert_reviewed=False, frozen_v7_control_read=False)
    return result, report


def augment_temporal_frames(rows):
    """Return new train-only temporal rows; source data and inputs are unchanged."""
    return _temporal(rows)[0]


def temporal_provenance(rows):
    """Call with pre-temporal rows; reports counts/exclusions/SHA without texts."""
    return _temporal(rows)[1]


if __name__ == '__main__':
    try:
        from .personal_data import load_v7_data
    except ImportError:
        from personal_data import load_v7_data
    original = load_v7_data(include_augmentation=True, include_contexts=True, include_rehearsal=True)
    print(json.dumps(temporal_provenance(original), ensure_ascii=False, indent=2))
