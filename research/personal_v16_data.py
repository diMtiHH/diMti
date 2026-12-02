"""V16 retires the complete disclosed V15 control, without reading the new one."""
import hashlib
from pathlib import Path
from .personal_data import ROOT,canonical,load_families,manifest
from .personal_v15_data import load_v15_data,compatibility_rows as previous_compatibility,compatibility_manifest as previous_manifest
from .personal_v7_compatibility import digest as canonical_digest

V15_ARTIFACT_SHA256='4c156613d56ea7fae7c7c2318405c65c3ce189c37ae7261ba219bb23acf7e497'
V15_CONTROL_SHA256='08130b97084f8d68fc0289db516e926f436c8066c8f0255e5d5eedeb8ab683bc'

def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def load_v16_data():
    assert digest(ROOT/'data/personal-v15-control.tsv')==V15_CONTROL_SHA256
    rows=load_v15_data()
    rows += [dict(r,split='train',source='v16-complete-retired-v15-control') for r in load_families('personal-v15-control.tsv')]
    assert len({r['id'] for r in rows})==len(rows)
    family_splits,text_splits,labels={},{},{}
    for r in rows:
        assert family_splits.setdefault(r['family'],r['split'])==r['split']
        key=canonical(r['text'])
        assert text_splits.setdefault(key,r['split'])==r['split']
        assert labels.setdefault(key,r['label'])==r['label']
    return rows

def compatibility_rows(rows):
    refs=previous_compatibility(load_v15_data())
    refs += [r for r in load_families('personal-v15-control.tsv') if r['label']=='ALLOW']
    result=sorted(refs,key=lambda r:r['id'])
    assert len(result)==1285 and len({r['id'] for r in result})==1285
    assert {canonical(r['text']) for r in result}<={canonical(r['text']) for r in rows if r['split']=='train'}
    return result

def compatibility_manifest(rows):
    refs=compatibility_rows(rows)
    stamp=previous_manifest(load_v15_data())
    stamp.update(rows=len(refs),ids=[r['id'] for r in refs],rows_sha256=canonical_digest(refs),prior_v15_control_sha256=V15_CONTROL_SHA256)
    return stamp

def provenance(rows):
    result=manifest(rows)
    result.update(v15_retired_control_sha256=V15_CONTROL_SHA256,v15_retired_control_rows=250,
        complete_v15_control_retired=True,data_recipe_sha256=digest(__file__),
        grammar_recipe_sha256=digest(ROOT/'personal_grammar.py'),
        historical_v15_training_sha256=digest(ROOT/'models/personal-filter-v15-base.json'),
        fresh_v16_control_read=False,complete_requirements_retired=True,retired_requirements_rows=60,
        retired_requirements_sha256=digest(ROOT/'data/personal-v7-development.tsv'),
        prior_contrasts_sha256=digest(ROOT/'data/personal-v10-contrasts.tsv'),
        prior_contexts_sha256=digest(ROOT/'data/personal-v10-contexts.tsv'),
        prior_contrast_groups_sha256=digest(ROOT/'data/personal-v10-contrasts.groups.json'),
        prior_context_groups_sha256=digest(ROOT/'data/personal-v10-contexts.groups.json'))
    return result
