"""Correct two overbroad Russian vetoes without changing fitted weights or selection."""
from copy import deepcopy
import json

from .personal_data import ROOT, load_families
from .personal_v11_data import load_v11_data, compatibility_rows
from .personal_v7_compatibility import compatibility
from .personal_policy import NEXT_V11_POLICY, FINAL_V11_POLICY
from .personal_v11_evidence import (
    FIT_ARTIFACT_SHA256, FIT_REPORT_SHA256, CORRECTION, validate_training_candidates,
)
from .personal_package_common import sha


def validate_corrected_artifact(artifact):
    payload = (ROOT/'models/personal-filter-v11-fit-base.json').read_bytes()
    assert sha(payload) == FIT_ARTIFACT_SHA256
    parent = json.loads(payload)
    assert parent['training_attempt'] == 1 and parent['policy'] == NEXT_V11_POLICY
    expected = deepcopy(parent)
    expected.update(training_attempt=2, policy=FINAL_V11_POLICY, boundary_correction=CORRECTION)
    assert artifact == expected, 'Only the documented word-boundary correction is allowed'


def main():
    from .personal_train import features, evaluate, decide
    folder = ROOT/'artifacts/personal-v1'
    assert not (ROOT/'reports/personal-v11-control.json').exists()
    assert not (ROOT/'reports/personal-v11-precontrol-freeze.json').exists()
    payload = (folder/'candidate-v11-attempt1.json').read_bytes()
    report_bytes = (ROOT/'reports/personal-v11-training-attempt1.json').read_bytes()
    assert sha(payload) == FIT_ARTIFACT_SHA256 and sha(report_bytes) == FIT_REPORT_SHA256
    assert (folder/'candidate-v11.json').read_bytes() == payload
    assert (ROOT/'reports/personal-v11-training.json').read_bytes() == report_bytes
    artifact, report = json.loads(payload), json.loads(report_bytes)
    validate_training_candidates(report)
    artifact.update(training_attempt=2, policy=FINAL_V11_POLICY, boundary_correction=CORRECTION)
    validate_corrected_artifact(artifact)
    rows = load_v11_data()
    validation = [r for r in rows if r['split']=='validation']
    required = load_families('personal-v7-development.tsv')
    refs = compatibility_rows(rows)
    for name,pool in [('validation',validation),('development',required)]:
        assert evaluate(pool, features(pool), artifact) == report[name]
    compatible = compatibility(refs, decide(refs,features(refs),artifact))
    assert compatible == dict(rows=785,allowed=785,lost_ids=[])
    result = (json.dumps(artifact,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n').encode()
    report.update(training_attempt=2,artifact_sha256=sha(result),boundary_correction=CORRECTION,
                  rehearsal_compatibility=compatible)
    validate_training_candidates(report)
    report_result = (json.dumps(report,ensure_ascii=False,indent=2)+'\n').encode()
    with (folder/'candidate-v11-attempt2.json').open('xb') as f:f.write(result)
    with (ROOT/'reports/personal-v11-training-attempt2.json').open('xb') as f:f.write(report_result)
    (folder/'candidate-v11.json').write_bytes(result)
    (ROOT/'reports/personal-v11-training.json').write_bytes(report_result)
    print(json.dumps(dict(artifact_sha256=sha(result),rehearsal_compatibility=compatible)))


if __name__ == '__main__':
    main()
