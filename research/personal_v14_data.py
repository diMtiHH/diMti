"""V14 retires the complete disclosed V13 control, without reading the new one."""
import hashlib
from pathlib import Path
from .personal_data import ROOT,canonical,load_families,manifest
from .personal_v13_data import load_v13_data,compatibility_rows as previous_compatibility,compatibility_manifest as previous_manifest
from .personal_v7_compatibility import digest as canonical_digest

V13_ARTIFACT_SHA256='1e532000b572f60d3660f0fcd5c33f892699f16c3cc98b7e1e850e5e77f8a2ca'
V13_CONTROL_SHA256='b5a5a9848b83d319477a26d852b57a416afe9780251a9cbd8600d74c6fca7463'

def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def load_v14_data():
    assert digest(ROOT/'data/personal-v13-control.tsv')==V13_CONTROL_SHA256
    rows=load_v13_data()
    rows += [dict(r,split='train',source='v14-complete-retired-v13-control') for r in load_families('personal-v13-control.tsv')]
    assert len({r['id'] for r in rows})==len(rows)
    family_splits,text_splits,labels={},{},{}
    for r in rows:
        assert family_splits.setdefault(r['family'],r['split'])==r['split']
        key=canonical(r['text'])
        assert text_splits.setdefault(key,r['split'])==r['split']
        assert labels.setdefault(key,r['label'])==r['label']
    return rows

def compatibility_rows(rows):
    refs=previous_compatibility(load_v13_data())
    refs += [r for r in load_families('personal-v13-control.tsv') if r['label']=='ALLOW']
    result=sorted(refs,key=lambda r:r['id'])
    assert len(result)==1085 and len({r['id'] for r in result})==1085
    assert {canonical(r['text']) for r in result}<={canonical(r['text']) for r in rows if r['split']=='train'}
    return result

def compatibility_manifest(rows):
    refs=compatibility_rows(rows)
    stamp=previous_manifest(load_v13_data())
    stamp.update(rows=len(refs),ids=[r['id'] for r in refs],rows_sha256=canonical_digest(refs),prior_v13_control_sha256=V13_CONTROL_SHA256)
    return stamp

def provenance(rows):
    result=manifest(rows)
    result.update(v13_retired_control_sha256=V13_CONTROL_SHA256,v13_retired_control_rows=250,
        complete_v13_control_retired=True,data_recipe_sha256=digest(__file__),
        grammar_recipe_sha256=digest(ROOT/'personal_grammar.py'),
        historical_v13_training_sha256=digest(ROOT/'models/personal-filter-v13-base.json'),
        fresh_v14_control_read=False,complete_requirements_retired=True,retired_requirements_rows=60,
        retired_requirements_sha256=digest(ROOT/'data/personal-v7-development.tsv'),
        prior_contrasts_sha256=digest(ROOT/'data/personal-v10-contrasts.tsv'),
        prior_contexts_sha256=digest(ROOT/'data/personal-v10-contexts.tsv'),
        prior_contrast_groups_sha256=digest(ROOT/'data/personal-v10-contrasts.groups.json'),
        prior_context_groups_sha256=digest(ROOT/'data/personal-v10-contexts.groups.json'))
    return result
