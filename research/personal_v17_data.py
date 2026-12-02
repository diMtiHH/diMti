"""V17 retires the complete disclosed V16 control, without reading the new one."""
import hashlib
from pathlib import Path
from .personal_data import ROOT,canonical,load_families,manifest
from .personal_v16_data import load_v16_data,compatibility_rows as previous_compatibility,compatibility_manifest as previous_manifest
from .personal_v7_compatibility import digest as canonical_digest

V16_ARTIFACT_SHA256='91cac6e1f7cf50c2f1c23251097d9e4db682e0ac1acc62566d9f901c2cd4725d'
V16_CONTROL_SHA256='57517776a7af709b3d01eb120a45f8d5213614a375c85693a1dfa45e790ce673'

def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def load_v17_data():
    assert digest(ROOT/'data/personal-v16-control.tsv')==V16_CONTROL_SHA256
    rows=load_v16_data()
    rows += [dict(r,split='train',source='v17-complete-retired-v16-control') for r in load_families('personal-v16-control.tsv')]
    assert len({r['id'] for r in rows})==len(rows)
    family_splits,text_splits,labels={},{},{}
    for r in rows:
        assert family_splits.setdefault(r['family'],r['split'])==r['split']
        key=canonical(r['text'])
        assert text_splits.setdefault(key,r['split'])==r['split']
        assert labels.setdefault(key,r['label'])==r['label']
    return rows

def compatibility_rows(rows):
    refs=previous_compatibility(load_v16_data())
    refs += [r for r in load_families('personal-v16-control.tsv') if r['label']=='ALLOW']
    result=sorted(refs,key=lambda r:r['id'])
    assert len(result)==1385 and len({r['id'] for r in result})==1385
    assert {canonical(r['text']) for r in result}<={canonical(r['text']) for r in rows if r['split']=='train'}
    return result

def compatibility_manifest(rows):
    refs=compatibility_rows(rows)
    stamp=previous_manifest(load_v16_data())
    stamp.update(rows=len(refs),ids=[r['id'] for r in refs],rows_sha256=canonical_digest(refs),prior_v16_control_sha256=V16_CONTROL_SHA256)
    return stamp

def provenance(rows):
    result=manifest(rows)
    result.update(v16_retired_control_sha256=V16_CONTROL_SHA256,v16_retired_control_rows=250,
        complete_v16_control_retired=True,data_recipe_sha256=digest(__file__),
        grammar_recipe_sha256=digest(ROOT/'personal_grammar.py'),focus_recipe_sha256=digest(ROOT/'personal_focus.py'),
        historical_v16_training_sha256=digest(ROOT/'models/personal-filter-v16-base.json'),
        fresh_v17_control_read=False,complete_requirements_retired=True,retired_requirements_rows=60,
        retired_requirements_sha256=digest(ROOT/'data/personal-v7-development.tsv'),
        prior_contrasts_sha256=digest(ROOT/'data/personal-v10-contrasts.tsv'),
        prior_contexts_sha256=digest(ROOT/'data/personal-v10-contexts.tsv'),
        prior_contrast_groups_sha256=digest(ROOT/'data/personal-v10-contrasts.groups.json'),
        prior_context_groups_sha256=digest(ROOT/'data/personal-v10-contexts.groups.json'))
    return result
