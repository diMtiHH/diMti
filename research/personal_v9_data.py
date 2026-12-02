"""V9 full-history rehearsal; only a new V9 authored control is untouched."""
import hashlib
import json
from .personal_data import ROOT,canonical,load_families,manifest
from .personal_v8_data import load_v8_data,compatibility_rows as previous_compatibility
from .personal_v7_compatibility import digest as canonical_digest
from .personal_v7_rehearsal import _fixed_pool

V8_ARTIFACT_SHA256='ac3b801ee0b8da6dcfd0cdf62d92f19e597a6365ee43133ac4200507b8d180ea'
V8_CONTROL_SHA256='032884fcb35391dc7955b4e2a7572f52705309da6256e5d4bc3118eb1518ce4c'
SOURCES=('personal-v6-regression.json','personal-v6-form-control.json',
         'personal-v7-regression.json','personal-v7-control.json',
         'personal-v8-regression.json','personal-v8-control.json')


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def load_v9_data(*,include_requirements=False):
    assert digest(ROOT/'data/personal-v8-control.tsv')==V8_CONTROL_SHA256
    rows=load_v8_data()+[dict(r,split='train',source='v9-complete-retired-v8-control')
                        for r in load_families('personal-v8-control.tsv')]
    rows+=load_families('personal-v9-additions.tsv')
    if include_requirements:
        rows += [dict(r,split='train',source='v9-complete-retired-requirements')
                 for r in load_families('personal-v7-development.tsv')]
    assert len({r['id'] for r in rows})==len(rows)
    family_splits,text_splits,labels={},{},{}
    for r in rows:
        assert family_splits.setdefault(r['family'],r['split'])==r['split']
        key=canonical(r['text'])
        assert text_splits.setdefault(key,r['split'])==r['split']
        assert labels.setdefault(key,r['label'])==r['label']
    return rows


def compatibility_rows(rows):
    old={r['id']:r for r in previous_compatibility(load_v8_data())}
    report=json.loads((ROOT/'reports/personal-v8-regression.json').read_bytes())
    assert report['artifact_sha256']==V8_ARTIFACT_SHA256
    sets={**report['development_controls'],'seed.tsv':report['old_test_and_stress'],
          'stress.tsv':report['old_test_and_stress']}
    admitted={n:{p['id'] for p in s['predictions'] if p['expected']==p['predicted']=='ALLOW'}
              for n,s in sets.items()}
    for r in _fixed_pool():
        if r['id'] in admitted[r['dataset']]:
            identifier=r['dataset']+':'+r['id']
            old[identifier]=dict(r,id=identifier)
    for r in load_families('personal-v7-control.tsv'):
        if r['id'] in admitted['personal-v7-control.tsv']:old[r['id']]=r
    control=json.loads((ROOT/'reports/personal-v8-control.json').read_bytes())
    ids={p['id'] for key in ('baseline','baseline_v7','candidate') for p in control[key]['predictions']
         if p['expected']==p['predicted']=='ALLOW'}
    for r in load_families('personal-v8-control.tsv'):
        if r['id'] in ids:old[r['id']]=r
    result=sorted(old.values(),key=lambda r:r['id'])
    assert all(r['label']=='ALLOW' for r in result)
    assert {canonical(r['text']) for r in result}<={canonical(r['text']) for r in rows if r['split']=='train'}
    return result


def compatibility_manifest(rows):
    refs=compatibility_rows(rows)
    return dict(role='training-rehearsal-compatibility',rows=len(refs),ids=[r['id'] for r in refs],
                rows_sha256=canonical_digest(refs),never_independent_quality_evidence=True,
                source_report_canonical_sha256={name:canonical_digest(json.loads((ROOT/'reports'/name).read_bytes())) for name in SOURCES})


def provenance(rows):
    result=manifest(rows)
    required=[r for r in rows if r.get('source')=='v9-complete-retired-requirements']
    recipe=ROOT/'personal_v9_data.py' if required else ROOT/'models/recipes/personal_v9_data_attempt1.py'
    result.update(v8_retired_control_sha256=V8_CONTROL_SHA256,v8_retired_control_rows=250,
                  complete_v8_control_retired=True,additional_data_sha256=digest(ROOT/'data/personal-v9-additions.tsv'),
                  data_recipe_sha256=digest(recipe),
                  historical_v8_training_sha256=digest(ROOT/'models/personal-filter-v8-base.json'),
                  fresh_v9_control_read=False)
    if required:
        assert len(required)==60
        result.update(complete_requirements_retired=True,retired_requirements_rows=60,
                      retired_requirements_sha256=digest(ROOT/'data/personal-v7-development.tsv'))
    return result
