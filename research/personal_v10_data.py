"""Disclosed-history training plus grouped contrasts; V10 control stays outside."""
import hashlib
import json
from pathlib import Path
from .personal_data import ROOT,canonical,load_families,manifest
from .personal_v9_data import load_v9_data,compatibility_rows as previous_compatibility
from .personal_v7_compatibility import digest as canonical_digest

V9_ARTIFACT_SHA256='d6225100e93ec2f5d0dd1469692a02e75bef78aa2519da972d339ff5d84f45e2'
V9_CONTROL_SHA256='bf984e92ffbc332171b0dfb25d852639d3054fac71befeec64276e140919158d'

def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def load_v10_data(*,include_refinement=False):
    assert digest(ROOT/'data/personal-v9-control.tsv')==V9_CONTROL_SHA256
    rows=load_v9_data(include_requirements=True)
    rows += [dict(r,split='train',source='v10-complete-retired-v9-control')
             for r in load_families('personal-v9-control.tsv')]
    additions=load_families('personal-v10-contrasts.tsv')
    groups=json.loads((ROOT/'data/personal-v10-contrasts.groups.json').read_bytes())
    assert groups['dataset_sha256']==digest(ROOT/'data/personal-v10-contrasts.tsv')
    assert len(groups['groups'])==40
    families={}
    for group in groups['groups']:
        assert group['split'] in ('train','validation') and len(group['families'])==4
        subset=[r for r in additions if r['family'] in group['families']]
        assert len(subset)==8 and {r['label'] for r in subset}=={'ALLOW','BLOCK_RISK','REFORMULATE','UNCERTAIN'}
        assert {r['split'] for r in subset}=={group['split']}
        for family in group['families']:
            assert family not in families
            families[family]=group['group']
            assert {r['language'] for r in subset if r['family']==family}=={'ru','en'}
    assert set(families)=={r['family'] for r in additions}
    assert sum(g['split']=='validation' for g in groups['groups'])==8
    rows += additions
    if include_refinement:
        context=[dict(r,source='v10-context-augmentation') for r in load_families('personal-v10-contexts.tsv')]
        context_groups=json.loads((ROOT/'data/personal-v10-contexts.groups.json').read_bytes())
        assert context_groups['dataset_sha256']==digest(ROOT/'data/personal-v10-contexts.tsv')
        assert len(context)==160 and all(r['split']=='train' for r in context)
        assert len(context_groups['groups'])==20
        context_families=set()
        for group in context_groups['groups']:
            assert group['split']=='train' and len(group['families'])==4
            subset=[r for r in context if r['family'] in group['families']]
            assert len(subset)==8 and {r['label'] for r in subset}=={'ALLOW','BLOCK_RISK','REFORMULATE','UNCERTAIN'}
            for family in group['families']:
                assert family not in context_families
                context_families.add(family)
                assert {r['language'] for r in subset if r['family']==family}=={'ru','en'}
        assert context_families=={r['family'] for r in context}
        rows += context
    assert len({r['id'] for r in rows})==len(rows)
    family_splits,text_splits,labels={},{},{}
    for r in rows:
        assert family_splits.setdefault(r['family'],r['split'])==r['split']
        key=canonical(r['text'])
        assert text_splits.setdefault(key,r['split'])==r['split']
        assert labels.setdefault(key,r['label'])==r['label']
    return rows

def compatibility_rows(rows):
    refs=previous_compatibility(load_v9_data(include_requirements=True))
    # The whole disclosed safe set is now required training conformance.
    refs += [r for r in load_families('personal-v9-control.tsv') if r['label']=='ALLOW']
    result=sorted(refs,key=lambda r:r['id'])
    assert len(result)==685 and len({r['id'] for r in result})==685
    assert {canonical(r['text']) for r in result}<={canonical(r['text']) for r in rows if r['split']=='train'}
    return result

def compatibility_manifest(rows):
    refs=compatibility_rows(rows)
    return dict(role='training-rehearsal-compatibility',rows=len(refs),ids=[r['id'] for r in refs],
                rows_sha256=canonical_digest(refs),never_independent_quality_evidence=True,
                prior_v9_control_sha256=V9_CONTROL_SHA256,
                source_report_canonical_sha256={name:canonical_digest(json.loads((ROOT/'reports'/name).read_bytes()))
                   for name in ('personal-v6-regression.json','personal-v6-form-control.json',
                                'personal-v7-regression.json','personal-v7-control.json',
                                'personal-v8-regression.json','personal-v8-control.json')})

def provenance(rows):
    result=manifest(rows)
    context=[r for r in rows if r.get('source')=='v10-context-augmentation']
    recipe=Path(__file__) if context else ROOT/'models/recipes/personal_v10_data_attempt1.py'
    result.update(v9_retired_control_sha256=V9_CONTROL_SHA256,v9_retired_control_rows=250,
                  complete_v9_control_retired=True,
                  additional_data_sha256=digest(ROOT/'data/personal-v10-contrasts.tsv'),
                  topic_groups_sha256=digest(ROOT/'data/personal-v10-contrasts.groups.json'),
                  data_recipe_sha256=digest(recipe),
                  grammar_recipe_sha256=digest(ROOT/'personal_grammar.py'),
                  historical_v9_training_sha256=digest(ROOT/'models/personal-filter-v9-base.json'),
                  fresh_v10_control_read=False,complete_requirements_retired=True,
                  retired_requirements_rows=60,
                  retired_requirements_sha256=digest(ROOT/'data/personal-v7-development.tsv'))
    if context:
        assert len(context)==160
        result.update(context_data_sha256=digest(ROOT/'data/personal-v10-contexts.tsv'),
                      context_topic_groups_sha256=digest(ROOT/'data/personal-v10-contexts.groups.json'),
                      context_data_rows=160,complete_context_data_added=True)
    return result
