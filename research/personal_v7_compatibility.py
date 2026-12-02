"""Known admissions from retired training rows; never a new quality estimate."""
import hashlib
import json
from pathlib import Path

from .personal_data import canonical
from .personal_v7_rehearsal import _fixed_pool

ROOT = Path(__file__).resolve().parent


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(',', ':')).encode('utf-8')).hexdigest()


def reference_rows(training):
    previous = json.loads((ROOT/'reports/personal-v6-regression.json').read_bytes())
    control = json.loads((ROOT/'reports/personal-v6-form-control.json').read_bytes())
    by_dataset = {**previous['development_controls'], 'personal-v6-control.tsv': control['candidate'],
                  'seed.tsv': previous['old_test_and_stress'], 'stress.tsv': previous['old_test_and_stress']}
    old_ids = {name: {p['id'] for p in summary['predictions']
                     if p['expected'] == p['predicted'] == 'ALLOW'} for name, summary in by_dataset.items()}
    labels = {canonical(r['text']): r['label'] for r in training if r['split'] == 'train'}
    rows = []
    for row in _fixed_pool():
        if row['id'] not in old_ids[row['dataset']]:
            continue
        assert row['label'] == labels.get(canonical(row['text'])) == 'ALLOW', 'Compatibility requires a retired training row'
        rows.append(dict(row, id=row['dataset']+':'+row['id']))
    assert rows and len({r['id'] for r in rows}) == len(rows)
    return rows


def reference_manifest(training):
    rows = reference_rows(training)
    return dict(role='training-rehearsal-compatibility', ids=[r['id'] for r in rows],
                rows_sha256=digest(rows),
                source_report_canonical_sha256={name:digest(json.loads((ROOT/'reports'/name).read_bytes()))
                    for name in ('personal-v6-regression.json','personal-v6-form-control.json')},
                never_independent_quality_evidence=True)


def compatibility(rows, predictions):
    assert len(rows) == len(predictions)
    lost = [r['id'] for r,p in zip(rows,predictions,strict=True) if p != 'ALLOW']
    return dict(rows=len(rows), allowed=len(rows)-len(lost), lost_ids=lost)
