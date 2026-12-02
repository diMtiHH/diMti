"""V8 training provenance: all V7 control examples are disclosed rehearsal data."""
import hashlib
import json
from .personal_data import ROOT, canonical, load_families, load_v7_data, manifest
from .personal_v7_compatibility import reference_rows, digest as canonical_digest
from .personal_v7_rehearsal import _fixed_pool

V7_CONTROL_SHA256 = '7448c5455dfc783a974dfc4d0303a255d5195be3c063b4bf889a68a635e0e1e8'
V7_ARTIFACT_SHA256 = '29b23f6e37c19620e570e78389448ef44ef5637c2bc66e462a1747ae5cb58e30'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def v7_rows():
    return load_v7_data(include_augmentation=True, include_contexts=True,
                        include_rehearsal=True, include_temporal=True, include_finite=True)


def load_v8_data():
    rows = v7_rows()
    assert digest(ROOT/'data/personal-v7-control.tsv') == V7_CONTROL_SHA256
    retired = [dict(row, split='train', source='v8-complete-retired-v7-control')
               for row in load_families('personal-v7-control.tsv')]
    additions = load_families('personal-v8-additions.tsv')
    rows = rows + retired + additions
    assert len({r['id'] for r in rows}) == len(rows)
    owner, text_owner, labels = {}, {}, {}
    for row in rows:
        assert owner.setdefault(row['family'], row['split']) == row['split']
        assert text_owner.setdefault(canonical(row['text']), row['split']) == row['split']
        assert labels.setdefault(canonical(row['text']), row['label']) == row['label']
    return rows


def compatibility_rows(rows):
    fit = [r for r in rows if r['split'] == 'train']
    old = reference_rows([r for r in v7_rows() if r['split'] == 'train'])
    old_by_id = {r['id']:r for r in old}
    regression=json.loads((ROOT/'reports/personal-v7-regression.json').read_bytes())
    by_dataset={**regression['development_controls'],
                'seed.tsv':regression['old_test_and_stress'],
                'stress.tsv':regression['old_test_and_stress']}
    admitted={name:{p['id'] for p in summary['predictions'] if p['expected']==p['predicted']=='ALLOW'}
              for name,summary in by_dataset.items()}
    for row in _fixed_pool():
        if row['id'] in admitted[row['dataset']]:
            identifier=row['dataset']+':'+row['id']
            old_by_id[identifier]=dict(row,id=identifier)
    old=list(old_by_id.values())
    report = json.loads((ROOT/'reports/personal-v7-control.json').read_bytes())
    assert report['artifact_sha256'] == V7_ARTIFACT_SHA256
    ids = {p['id'] for key in ('baseline', 'candidate') for p in report[key]['predictions']
           if p['expected'] == p['predicted'] == 'ALLOW'}
    result = sorted(old + [r for r in fit if r['id'] in ids], key=lambda r:r['id'])
    assert len(result) == len(old)+len(ids) and all(r['label'] == 'ALLOW' for r in result)
    assert {canonical(r['text']) for r in result} <= {canonical(r['text']) for r in fit}
    return result


def compatibility_manifest(rows):
    refs = compatibility_rows(rows)
    payload = json.dumps([(r['id'],r['language'],r['text'],r['label']) for r in refs],
                         ensure_ascii=False,separators=(',',':')).encode()
    return dict(role='training-rehearsal-compatibility', rows=len(refs),
                ids=[r['id'] for r in refs], rows_sha256=hashlib.sha256(payload).hexdigest(),
                source_report_canonical_sha256={name:canonical_digest(json.loads((ROOT/'reports'/name).read_bytes()))
                    for name in ('personal-v6-regression.json','personal-v6-form-control.json','personal-v7-regression.json','personal-v7-control.json')},
                never_independent_quality_evidence=True)


def provenance(rows):
    result = manifest(rows)
    result.update(v7_retired_control_sha256=V7_CONTROL_SHA256,
                  v7_retired_control_rows=250, complete_v7_control_retired=True,
                  additional_data_sha256=digest(ROOT/'data/personal-v8-additions.tsv'),
                  data_recipe_sha256=digest(ROOT/'personal_v8_data.py'),
                  historical_v7_training_sha256=digest(ROOT/'models/personal-filter-v7-base.json'),
                  fresh_v8_control_read=False)
    return result
