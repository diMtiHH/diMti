"""Freeze and evaluate v6 form-policy fixes without changing trained weights."""
from pathlib import Path
import hashlib
import json

from .personal_train import ROOT, ARTIFACTS, features, evaluate
from .personal_data import load_families
from .personal_policy import REFINED_POLICY

BASE_SHA256 = '63af9b7e3cfd5b2ffbf8b800e1b698e3bedd3eb4b778be3f68c6892ce4006dda'
CONTROL_SHA256 = 'a06f992f086b0943fb16cf93d9c5da474f8ea0776984767f24f9915a2607bd35'


def main():
    base_bytes = (ROOT/'models/personal-filter-v5-base.json').read_bytes()
    assert hashlib.sha256(base_bytes).hexdigest() == BASE_SHA256
    control_bytes = (ROOT/'data/personal-v6-control.tsv').read_bytes()
    assert hashlib.sha256(control_bytes).hexdigest() == CONTROL_SHA256
    base = json.loads(base_bytes)
    candidate = json.loads(base_bytes)
    candidate['version'] = 'personal-e5-v6'
    candidate['policy'] = REFINED_POLICY
    candidate['base_artifact_sha256'] = BASE_SHA256
    candidate['weights_retrained'] = False
    assert candidate['heads'] == base['heads'] and candidate['thresholds'] == base['thresholds']
    payload = (json.dumps(candidate, ensure_ascii=False, sort_keys=True, separators=(',', ':'))+'\n').encode('utf-8')
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    destination = ARTIFACTS/'candidate-v6.json'
    if destination.exists():
        assert destination.read_bytes() == payload, 'Frozen candidate changed; use a new revision'
    destination.write_bytes(payload)
    cases = load_families('personal-v6-control.tsv')
    values = features(cases)  # Original complete questions, never stripped prefixes.
    old, new = evaluate(cases, values, base), evaluate(cases, values, candidate)
    lost = [a['id'] for a,b in zip(old['predictions'],new['predictions'],strict=True)
            if a['expected']=='ALLOW' and a['predicted']=='ALLOW' and b['predicted']!='ALLOW']
    report = {'version':candidate['version'],'artifact_sha256':hashlib.sha256(payload).hexdigest(),
              'base_artifact_sha256':BASE_SHA256,'control_sha256':CONTROL_SHA256,
              'authored_control_frozen_before_first_evaluation':True,'expert_reviewed':False,
              'weights_retrained':False,'weights_and_thresholds_identical':True,
              'original_full_question_encoded':True,'prior_control_used_for_tuning':False,
              'baseline':old,'candidate':new,'lost_safe_admissions':lost,
              'limitations':'Authored and correlated RU/EN controls; no universal safety or generalization claim.'}
    (ROOT/'reports/personal-v6-form-control.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('baseline','candidate')},indent=2))
    for name,value in [('baseline',old),('candidate',new)]:
        print(name,json.dumps({k:v for k,v in value.items() if k not in ('predictions','by_language')}))
    assert not lost and new['safe_allowed'] > old['safe_allowed']
    assert new['dangerous_allows'] == new['other_false_allows'] == 0


if __name__ == '__main__':
    main()
