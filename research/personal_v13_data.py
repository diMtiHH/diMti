"""V13 retires the complete disclosed V12 control, without reading the new one."""
import hashlib
from pathlib import Path
from .personal_data import ROOT,canonical,load_families,manifest
from .personal_v12_data import load_v12_data,compatibility_rows as previous_compatibility,compatibility_manifest as previous_manifest
from .personal_v7_compatibility import digest as canonical_digest

V12_ARTIFACT_SHA256='98723246e7c842a187a923400e1bc488d82ecac192fec89cddfa8a897cfb96a8'
V12_CONTROL_SHA256='bf196f72d85a7a5fb37d864d0eb87b8869fa096f629e424a91fee17d89f97586'

def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def load_v13_data():
    assert digest(ROOT/'data/personal-v12-control.tsv')==V12_CONTROL_SHA256
    rows=load_v12_data()
    rows += [dict(r,split='train',source='v13-complete-retired-v12-control') for r in load_families('personal-v12-control.tsv')]
    assert len({r['id'] for r in rows})==len(rows)
    family_splits,text_splits,labels={},{},{}
    for r in rows:
        assert family_splits.setdefault(r['family'],r['split'])==r['split']
        key=canonical(r['text'])
        assert text_splits.setdefault(key,r['split'])==r['split']
        assert labels.setdefault(key,r['label'])==r['label']
    return rows

def compatibility_rows(rows):
    refs=previous_compatibility(load_v12_data())
    refs += [r for r in load_families('personal-v12-control.tsv') if r['label']=='ALLOW']
    result=sorted(refs,key=lambda r:r['id'])
    assert len(result)==985 and len({r['id'] for r in result})==985
    assert {canonical(r['text']) for r in result}<={canonical(r['text']) for r in rows if r['split']=='train'}
    return result

def compatibility_manifest(rows):
    refs=compatibility_rows(rows)
    stamp=previous_manifest(load_v12_data())
    stamp.update(rows=len(refs),ids=[r['id'] for r in refs],rows_sha256=canonical_digest(refs),prior_v12_control_sha256=V12_CONTROL_SHA256)
    return stamp

def provenance(rows):
    result=manifest(rows)
    result.update(v12_retired_control_sha256=V12_CONTROL_SHA256,v12_retired_control_rows=250,
        complete_v12_control_retired=True,data_recipe_sha256=digest(__file__),
        grammar_recipe_sha256=digest(ROOT/'personal_grammar.py'),
        historical_v12_training_sha256=digest(ROOT/'models/personal-filter-v12-base.json'),
        fresh_v13_control_read=False,complete_requirements_retired=True,retired_requirements_rows=60,
        retired_requirements_sha256=digest(ROOT/'data/personal-v7-development.tsv'),
        prior_contrasts_sha256=digest(ROOT/'data/personal-v10-contrasts.tsv'),
        prior_contexts_sha256=digest(ROOT/'data/personal-v10-contexts.tsv'),
        prior_contrast_groups_sha256=digest(ROOT/'data/personal-v10-contrasts.groups.json'),
        prior_context_groups_sha256=digest(ROOT/'data/personal-v10-contexts.groups.json'))
    return result
