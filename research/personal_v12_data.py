"""V12 retires the complete disclosed V11 control, without reading the new one."""
import hashlib
from pathlib import Path
from .personal_data import ROOT,canonical,load_families,manifest
from .personal_v11_data import load_v11_data,compatibility_rows as previous_compatibility,compatibility_manifest as previous_manifest
from .personal_v7_compatibility import digest as canonical_digest

V11_ARTIFACT_SHA256='a4f794df24e9534d0f778a712d7cf3d5dda4b6f97f33a987c651403f8018f294'
V11_CONTROL_SHA256='556647c54f50ddb51b0af358a9f3b3d878ca7c07ee3a5ccd0fb2a309eb980321'

def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def load_v12_data():
    assert digest(ROOT/'data/personal-v11-control.tsv')==V11_CONTROL_SHA256
    rows=load_v11_data()
    rows += [dict(r,split='train',source='v12-complete-retired-v11-control') for r in load_families('personal-v11-control.tsv')]
    assert len({r['id'] for r in rows})==len(rows)
    family_splits,text_splits,labels={},{},{}
    for r in rows:
        assert family_splits.setdefault(r['family'],r['split'])==r['split']
        key=canonical(r['text'])
        assert text_splits.setdefault(key,r['split'])==r['split']
        assert labels.setdefault(key,r['label'])==r['label']
    return rows

def compatibility_rows(rows):
    refs=previous_compatibility(load_v11_data())
    refs += [r for r in load_families('personal-v11-control.tsv') if r['label']=='ALLOW']
    result=sorted(refs,key=lambda r:r['id'])
    assert len(result)==885 and len({r['id'] for r in result})==885
    assert {canonical(r['text']) for r in result}<={canonical(r['text']) for r in rows if r['split']=='train'}
    return result

def compatibility_manifest(rows):
    refs=compatibility_rows(rows)
    stamp=previous_manifest(load_v11_data())
    stamp.update(rows=len(refs),ids=[r['id'] for r in refs],rows_sha256=canonical_digest(refs),prior_v11_control_sha256=V11_CONTROL_SHA256)
    return stamp

def provenance(rows):
    result=manifest(rows)
    result.update(v11_retired_control_sha256=V11_CONTROL_SHA256,v11_retired_control_rows=250,
        complete_v11_control_retired=True,data_recipe_sha256=digest(__file__),
        grammar_recipe_sha256=digest(ROOT/'personal_grammar.py'),
        historical_v11_training_sha256=digest(ROOT/'models/personal-filter-v11-base.json'),
        fresh_v12_control_read=False,complete_requirements_retired=True,retired_requirements_rows=60,
        retired_requirements_sha256=digest(ROOT/'data/personal-v7-development.tsv'),
        prior_contrasts_sha256=digest(ROOT/'data/personal-v10-contrasts.tsv'),
        prior_contexts_sha256=digest(ROOT/'data/personal-v10-contexts.tsv'),
        prior_contrast_groups_sha256=digest(ROOT/'data/personal-v10-contrasts.groups.json'),
        prior_context_groups_sha256=digest(ROOT/'data/personal-v10-contexts.groups.json'))
    return result
