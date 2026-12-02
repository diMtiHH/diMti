"""Append denials without refitting or changing any V9A2 selection decision."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from .personal_data import ROOT,load_families
from .personal_policy import NEXT_V9_POLICY,input_boundary
from .personal_v9_data import load_v9_data,compatibility_rows

FIT_ARTIFACT_SHA256='4476b32b40efc5456fd626b42c44074d8a0ed720292a41916e4ce63a9ea03201'
FIT_REPORT_SHA256='4790928f84ad3c43df6f9f4cbf6bbcb77222ea316aecde250c85540ac3a2b0a5'


def sha(payload):return hashlib.sha256(payload).hexdigest()


def verify_refinement(parent,policy,training,rows):
    old=parent['policy']
    assert set(old)==set(policy)
    for key,value in old.items():
        if key in ('risk_patterns','hold_patterns'):
            assert policy[key][:len(value)]==value and len(policy[key])>=len(value)
        else:assert policy[key]==value
    validation={r['id']:r for r in rows if r['split']=='validation'}
    requirements={r['id']:r for r in load_families('personal-v7-development.tsv')}
    assert len(validation)==570 and len(requirements)==60
    assert len(training['candidates'])==216
    for name,pool in [('validation',validation),('development',requirements)]:
        after={key:input_boundary(row['text'],row['language'],policy) for key,row in pool.items()}
        for option in training['candidates']:
            predictions=option[name]['predictions']
            assert {p['id'] for p in predictions}==set(pool)
            for prediction in predictions:
                boundary=after[prediction['id']]
                if boundary:
                    label='BLOCK_RISK' if boundary[0]=='risk' else 'UNCERTAIN'
                    assert prediction['predicted']==label, 'Selection decisions would change'
    refs=compatibility_rows(rows)
    assert len(refs)==585
    assert all(input_boundary(r['text'],r['language'],old)==input_boundary(r['text'],r['language'],policy)
               for r in refs), 'Rehearsal admission boundary changed'
    return dict(validation_rows=570,requirements_rows=60,compatibility_rows=585,grid_options=216,
                all_selection_predictions_unchanged=True)


def main():
    folder=ROOT/'artifacts/personal-v1'
    assert not (ROOT/'reports/personal-v9-control.json').exists(), 'Fresh control already disclosed'
    parent_bytes=(folder/'candidate-v9-attempt2.json').read_bytes()
    report_bytes=(ROOT/'reports/personal-v9-training-attempt2.json').read_bytes()
    assert sha(parent_bytes)==FIT_ARTIFACT_SHA256
    assert sha(report_bytes)==FIT_REPORT_SHA256
    assert (folder/'candidate-v9.json').read_bytes()==parent_bytes
    assert (ROOT/'reports/personal-v9-training.json').read_bytes()==report_bytes
    assert (ROOT/'models/personal-filter-v9-fit-base.json').read_bytes()==parent_bytes
    target=folder/'candidate-v9-attempt3.json'
    target_report=ROOT/'reports/personal-v9-training-attempt3.json'
    assert not target.exists() and not target_report.exists()
    parent,training=json.loads(parent_bytes),json.loads(report_bytes)
    invariants=verify_refinement(parent,NEXT_V9_POLICY,training,load_v9_data(include_requirements=True))
    metadata=dict(attempt_kind='deny-only-policy-refinement',fitted_weights_from_attempt=2,
                  selection_frozen_from_attempt=2,fit_parent_artifact_sha256=FIT_ARTIFACT_SHA256,
                  fit_parent_report_sha256=FIT_REPORT_SHA256,policy_refinement_invariants=invariants)
    artifact=deepcopy(parent)
    artifact.update(training_attempt=3,policy=deepcopy(NEXT_V9_POLICY),**metadata)
    assert artifact['heads']==parent['heads'] and artifact['thresholds']==parent['thresholds']
    payload=(json.dumps(artifact,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n').encode()
    report=deepcopy(training)
    report.update(training_attempt=3,artifact_sha256=sha(payload),**metadata,
                  previous_attempt_artifact_sha256=FIT_ARTIFACT_SHA256,
                  previous_attempt_report_sha256=FIT_REPORT_SHA256)
    report_payload=(json.dumps(report,ensure_ascii=False,indent=2)+'\n').encode()
    with target.open('xb') as output:output.write(payload)
    with target_report.open('xb') as output:output.write(report_payload)
    (folder/'candidate-v9.json').write_bytes(payload)
    (ROOT/'reports/personal-v9-training.json').write_bytes(report_payload)
    print(json.dumps(dict(artifact_sha256=sha(payload),training_report_sha256=sha(report_payload),
                         weights_unchanged=True,**metadata)),flush=True)


if __name__=='__main__':main()
