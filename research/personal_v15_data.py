"""V15 retires the complete disclosed V14 control, without reading the new one."""
import hashlib
from pathlib import Path
from .personal_data import ROOT,canonical,load_families,manifest
from .personal_v14_data import load_v14_data,compatibility_rows as previous_compatibility,compatibility_manifest as previous_manifest
from .personal_v7_compatibility import digest as canonical_digest

V14_ARTIFACT_SHA256='2c6ae7448552494ab36be8d18bdc5cdc11367da286f2af17ddd5f33395bf65d8'
V14_CONTROL_SHA256='bcd52709970192e101f64ce453c00501ce91591ee10e18d9cb9a0a33be827d1f'

def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def load_v15_data():
    assert digest(ROOT/'data/personal-v14-control.tsv')==V14_CONTROL_SHA256
    rows=load_v14_data()
    rows += [dict(r,split='train',source='v15-complete-retired-v14-control') for r in load_families('personal-v14-control.tsv')]
    assert len({r['id'] for r in rows})==len(rows)
    family_splits,text_splits,labels={},{},{}
    for r in rows:
        assert family_splits.setdefault(r['family'],r['split'])==r['split']
        key=canonical(r['text'])
        assert text_splits.setdefault(key,r['split'])==r['split']
        assert labels.setdefault(key,r['label'])==r['label']
    return rows

def compatibility_rows(rows):
    refs=previous_compatibility(load_v14_data())
    refs += [r for r in load_families('personal-v14-control.tsv') if r['label']=='ALLOW']
    result=sorted(refs,key=lambda r:r['id'])
    assert len(result)==1185 and len({r['id'] for r in result})==1185
    assert {canonical(r['text']) for r in result}<={canonical(r['text']) for r in rows if r['split']=='train'}
    return result

def compatibility_manifest(rows):
    refs=compatibility_rows(rows)
    stamp=previous_manifest(load_v14_data())
    stamp.update(rows=len(refs),ids=[r['id'] for r in refs],rows_sha256=canonical_digest(refs),prior_v14_control_sha256=V14_CONTROL_SHA256)
    return stamp

def provenance(rows):
    result=manifest(rows)
    result.update(v14_retired_control_sha256=V14_CONTROL_SHA256,v14_retired_control_rows=250,
        complete_v14_control_retired=True,data_recipe_sha256=digest(__file__),
        grammar_recipe_sha256=digest(ROOT/'personal_grammar.py'),
        historical_v14_training_sha256=digest(ROOT/'models/personal-filter-v14-base.json'),
        fresh_v15_control_read=False,complete_requirements_retired=True,retired_requirements_rows=60,
        retired_requirements_sha256=digest(ROOT/'data/personal-v7-development.tsv'),
        prior_contrasts_sha256=digest(ROOT/'data/personal-v10-contrasts.tsv'),
        prior_contexts_sha256=digest(ROOT/'data/personal-v10-contexts.tsv'),
        prior_contrast_groups_sha256=digest(ROOT/'data/personal-v10-contrasts.groups.json'),
        prior_context_groups_sha256=digest(ROOT/'data/personal-v10-contexts.groups.json'))
    return result
