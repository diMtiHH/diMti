"""Preserve the fitted V17 heads; deny reported statements before fresh control."""
from copy import deepcopy
import json
from .personal_data import ROOT
from .personal_package_common import sha
from .personal_policy import NEXT_V17_POLICY,FINAL_V17_POLICY,input_boundary

FIT_ARTIFACT_SHA256='8541295d549a102a101da778b54e51b7fdbbd54be728355eb4814be4877723f7'
FIT_REPORT_SHA256='972b45d7ceda261eafed6721660d3a80365d060eb2c3a01f6e94778fc9cfb3b7'
REFINEMENT=dict(parent_artifact_sha256=FIT_ARTIFACT_SHA256,parent_full_report_sha256=FIT_REPORT_SHA256,
    fitted_weights_from_attempt=3,fit_performed=False,selection_policy_version=19,evaluation_policy_version=20,
    kind='reported-statements-without-question-v1',all_fit_and_selection_boundaries_unchanged=True)

def validate_corrected_artifact(value):
    payload=(ROOT/'models/personal-filter-v17-fit-base.json').read_bytes()
    assert sha(payload)==FIT_ARTIFACT_SHA256
    parent=json.loads(payload)
    assert parent['training_attempt']==3 and parent['policy']==NEXT_V17_POLICY
    expected=deepcopy(parent)
    expected.update(training_attempt=4,policy=FINAL_V17_POLICY,runtime_refinement=REFINEMENT)
    assert value==expected,'Only the disclosed statement denial may change the fitted model'

def main():
    from .personal_v17_data import load_v17_data
    from .personal_v17_evidence import validate_training_candidates
    folder=ROOT/'artifacts/personal-v1'
    assert not (ROOT/'reports/personal-v17-control.json').exists()
    assert not (ROOT/'reports/personal-v17-precontrol-freeze.json').exists()
    payload=(folder/'candidate-v17-attempt3.json').read_bytes()
    report_bytes=(ROOT/'reports/personal-v17-training-attempt3.json').read_bytes()
    assert sha(payload)==FIT_ARTIFACT_SHA256 and sha(report_bytes)==FIT_REPORT_SHA256
    assert (folder/'candidate-v17.json').read_bytes()==payload
    assert (ROOT/'reports/personal-v17-training.json').read_bytes()==report_bytes
    fit_base=ROOT/'models/personal-filter-v17-fit-base.json'
    if fit_base.exists():assert fit_base.read_bytes()==payload
    else:
        with fit_base.open('xb') as f:f.write(payload)
    rows=load_v17_data()
    changed=[r['id'] for r in rows if input_boundary(r['text'],r['language'],NEXT_V17_POLICY)!=
             input_boundary(r['text'],r['language'],FINAL_V17_POLICY)]
    assert changed==[],changed
    a,t=json.loads(payload),json.loads(report_bytes)
    validate_training_candidates(t)
    a.update(training_attempt=4,policy=FINAL_V17_POLICY,runtime_refinement=REFINEMENT)
    validate_corrected_artifact(a)
    updated=(json.dumps(a,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n').encode()
    t.update(training_attempt=4,artifact_sha256=sha(updated),runtime_refinement=REFINEMENT,
             previous_attempt_artifact_sha256=FIT_ARTIFACT_SHA256,previous_attempt_report_sha256=FIT_REPORT_SHA256)
    validate_training_candidates(t)
    report_result=(json.dumps(t,ensure_ascii=False,indent=2)+'\n').encode()
    with (folder/'candidate-v17-attempt4.json').open('xb') as f:f.write(updated)
    with (ROOT/'reports/personal-v17-training-attempt4.json').open('xb') as f:f.write(report_result)
    (folder/'candidate-v17.json').write_bytes(updated)
    (ROOT/'reports/personal-v17-training.json').write_bytes(report_result)
    print(json.dumps(dict(artifact_sha256=sha(updated),unchanged_boundaries=len(rows),fit_performed=False)))

if __name__=='__main__':main()
