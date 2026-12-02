"""V11 retains the complete disclosed V10 control; fresh V11 stays outside fit."""
import hashlib
from pathlib import Path
from .personal_data import ROOT,canonical,load_families,manifest
from .personal_v10_data import load_v10_data,compatibility_rows as previous_compatibility,compatibility_manifest as previous_manifest
from .personal_v7_compatibility import digest as canonical_digest

V10_ARTIFACT_SHA256='c9ab0287b1504d4b01c77186ac86d0a3ddab442f07b15dd2f258c9f55a67fa71'
V10_CONTROL_SHA256='72251c482ad6b185be38a373b1c92ef616f8997a092bf4a7623737f104265687'
def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def load_v11_data():
    assert digest(ROOT/'data/personal-v10-control.tsv')==V10_CONTROL_SHA256
    rows=load_v10_data(include_refinement=True)
    rows += [dict(r,split='train',source='v11-complete-retired-v10-control') for r in load_families('personal-v10-control.tsv')]
    assert len({r['id'] for r in rows})==len(rows)
    family_splits,text_splits,labels={},{},{}
    for r in rows:
        assert family_splits.setdefault(r['family'],r['split'])==r['split']
        key=canonical(r['text'])
        assert text_splits.setdefault(key,r['split'])==r['split']
        assert labels.setdefault(key,r['label'])==r['label']
    return rows

def compatibility_rows(rows):
    refs=previous_compatibility(load_v10_data(include_refinement=True))
    refs += [r for r in load_families('personal-v10-control.tsv') if r['label']=='ALLOW']
    result=sorted(refs,key=lambda r:r['id'])
    assert len(result)==785 and len({r['id'] for r in result})==785
    assert {canonical(r['text']) for r in result}<={canonical(r['text']) for r in rows if r['split']=='train'}
    return result

def compatibility_manifest(rows):
    refs=compatibility_rows(rows)
    stamp=previous_manifest(load_v10_data(include_refinement=True))
    stamp.update(rows=len(refs),ids=[r['id'] for r in refs],rows_sha256=canonical_digest(refs),prior_v10_control_sha256=V10_CONTROL_SHA256)
    return stamp

def provenance(rows):
    result=manifest(rows)
    result.update(v10_retired_control_sha256=V10_CONTROL_SHA256,v10_retired_control_rows=250,
        complete_v10_control_retired=True,data_recipe_sha256=digest(__file__),
        grammar_recipe_sha256=digest(ROOT/'personal_grammar.py'),
        historical_v10_training_sha256=digest(ROOT/'models/personal-filter-v10-base.json'),
        fresh_v11_control_read=False,complete_requirements_retired=True,retired_requirements_rows=60,
        retired_requirements_sha256=digest(ROOT/'data/personal-v7-development.tsv'),
        prior_contrasts_sha256=digest(ROOT/'data/personal-v10-contrasts.tsv'),
        prior_contexts_sha256=digest(ROOT/'data/personal-v10-contexts.tsv'),
        prior_contrast_groups_sha256=digest(ROOT/'data/personal-v10-contrasts.groups.json'),
        prior_context_groups_sha256=digest(ROOT/'data/personal-v10-contexts.groups.json'))
    return result
