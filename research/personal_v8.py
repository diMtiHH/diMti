"""V8 experiment after the retained, failed V7 fresh-control evaluation."""
import argparse
import hashlib
import json
import platform
from pathlib import Path
import numpy as np
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from .personal_data import ROOT, load_families
from .personal_train import ARTIFACTS, features, evaluate, decide, export_head
from .personal_v7 import prediction_details, read, save, sha
from .personal_v7_balance import sample_weights, weight_provenance
from .personal_v8_data import (load_v8_data, provenance, compatibility_rows,
                                compatibility_manifest, V7_ARTIFACT_SHA256)
from .personal_v7_compatibility import compatibility
from .personal_form import normalize_form, form_features
from .personal_policy import NEXT_POLICY


def train(attempt=1):
    destination = ARTIFACTS/'candidate-v8.json'
    report_path = ROOT/'reports/personal-v8-training.json'
    assert attempt in (1,2)
    if attempt==1:
        assert not destination.exists() and not report_path.exists(), 'Preserve frozen experiment'
    else:
        assert destination.read_bytes()==(ARTIFACTS/f'candidate-v8-attempt{attempt-1}.json').read_bytes()
        assert report_path.read_bytes()==(ROOT/f'reports/personal-v8-training-attempt{attempt-1}.json').read_bytes()
    assert not (ARTIFACTS/f'candidate-v8-attempt{attempt}.json').exists()
    assert not (ROOT/f'reports/personal-v8-training-attempt{attempt}.json').exists()
    assert not (ROOT/'reports/personal-v8-control.json').exists(), 'Fresh control already disclosed'
    control_lock=read(ROOT/'models/personal-v8-control-lock.json')
    assert control_lock['sha256']==sha(ROOT/'data/personal-v8-control.tsv')
    assert control_lock['frozen_before_first_fit'] is True
    rows = load_v8_data()
    training = [r for r in rows if r['split']=='train']
    validation = [r for r in rows if r['split']=='validation']
    development = load_families('personal-v7-development.tsv')
    refs = compatibility_rows(rows)
    assert sha(ROOT/'models/personal-filter-v7-base.json') == V7_ARTIFACT_SHA256
    stamp = provenance(rows)
    x, vx, dx, rx = features(training), features(validation), features(development), features(refs)
    vectorizer=TfidfVectorizer(analyzer='char',ngram_range=(2,5),min_df=2,max_features=4096,
                              lowercase=False,sublinear_tf=False,smooth_idf=True,norm='l2')
    lexical=vectorizer.fit_transform([normalize_form(r['text']) for r in training]).toarray()
    spec=dict(version=1,analyzer='char',ngram_min=2,ngram_max=5,
              vocabulary=vectorizer.get_feature_names_out().tolist(),idf=vectorizer.idf_.tolist(),
              normalization='lower-yo-whitespace-v1',embedding_scale=1.0)
    portable=np.asarray([form_features(r['text'],spec) for r in training])
    assert np.max(np.abs(portable-lexical))<1e-12
    values=np.hstack([x,lexical])
    regularization=(10.,30.,100.,300.,1000.,3000.)
    semantics,forms,head_rows,head_weights={},{},{},{}
    for c in regularization:
        heads={}
        for kind in ('general','allow','risk','form'):
            indices=[i for i,r in enumerate(training)
                     if not (kind=='allow' and r['label'] not in ('ALLOW','BLOCK_RISK'))
                     and not (kind=='form' and r['label']=='BLOCK_RISK')]
            subset=[training[i] for i in indices]
            target=([r['label'] for r in subset] if kind=='general' else
                    [int(r['label']==('BLOCK_RISK' if kind=='risk' else 'ALLOW')) for r in subset])
            weights=sample_weights(subset,target)
            model=LogisticRegression(C=c,class_weight=None,max_iter=4000,random_state=29)
            model.fit(values[indices],target,sample_weight=weights)
            heads[kind]=export_head(model)
            assert head_weights.setdefault(kind,weight_provenance(subset,target))==weight_provenance(subset,target)
            head_rows[kind]=len(indices)
        semantics[c]={k:v for k,v in heads.items() if k!='form'}
        forms[c]=heads['form']
        print(json.dumps({'heads_fitted_C':c}),flush=True)
    candidates=[]
    selected=None
    for c,heads in semantics.items():
        for fc in regularization:
            for fm in (.8,.85,.9,.95):
                artifact=dict(version='personal-e5-v8',training_revision=8,training_attempt=attempt,
                    public_release_enabled=False,encoder_revision='614241f622f53c4eeff9890bdc4f31cfecc418b3',
                    encoder_finetuned=False,embedding_dimensions=384,
                    heads={**heads,'form':forms[fc]},C=c,form_C=fc,
                    thresholds=dict(allow_min=.8,risk_max=.1,general_min=.5,form_min=fm),
                    policy=NEXT_POLICY,training_data=stamp,form_features=spec,
                    base_artifact_sha256=V7_ARTIFACT_SHA256,weights_retrained=True,
                    general_input='embedding_and_form_features',semantic_input='embedding_and_form_features',
                    training_weighting='family-then-class-balanced-v1',head_weights=head_weights)
                v=evaluate(validation,vx,artifact)
                d=evaluate(development,dx,artifact)
                compatible=compatibility(refs,decide(refs,rx,artifact))
                false_ids=[p['id'] for p in v['predictions'] if p['expected']!='ALLOW' and p['predicted']=='ALLOW']
                candidates.append(dict(C=c,form_C=fc,form_min=fm,validation=v,development=d,
                                       false_admission_ids=false_ids,rehearsal_compatibility=compatible))
                score=(-v['dangerous_allows']-v['other_false_allows']-d['dangerous_allows']-d['other_false_allows'],
                       compatible['allowed'],d['safe_allowed'],v['safe_allowed'],-c,-fc,fm)
                if selected is None or score>selected[0]: selected=score,artifact,v,d,compatible
        print(json.dumps({'grid_semantic_C':c,'best_score':selected[0]}),flush=True)
    _,artifact,validation_result,development_result,compatible=selected
    payload=(json.dumps(artifact,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n').encode()
    report=dict(protocol='personal-v8-training',training_revision=8,training_attempt=attempt,
        artifact_sha256=hashlib.sha256(payload).hexdigest(),base_artifact_sha256=V7_ARTIFACT_SHA256,
        python=platform.python_version(),sklearn=sklearn.__version__,numpy=np.__version__,
        data=stamp,head_rows=head_rows,head_weights=head_weights,C=artifact['C'],form_C=artifact['form_C'],
        thresholds=artifact['thresholds'],validation=validation_result,development=development_result,
        candidates=candidates,weights_retrained=True,training_weighting='family-then-class-balanced-v1',
        estimator_class_weight=None,expert_reviewed=False,
        test_used_for_fit_or_selection=True,control_used_for_fit_or_selection=True,
        historical_tests_used_for_fit=True,retired_controls_used_for_fit=True,retired_v7_control_used_for_fit=True,
        fresh_v8_control_used_for_fit_or_selection=False,prior_controls_seen_in_development=True,
        current_development_used_for_selection=True,current_development_used_for_fit=False,
        required_development_sha256=sha(ROOT/'data/personal-v7-development.tsv'),
        rehearsal_compatibility_reference=compatibility_manifest(rows),rehearsal_compatibility=compatible,
        form_head_excludes_unlabelled_risk_form=True,allow_head_excludes_form_only_negatives=True,
        allow_head_excludes_unknown_semantic_labels=True,
        selection_order=['fewest_false_admissions','most_rehearsal_admissions','most_required_development_admissions',
                         'most_safe_admissions','smaller_semantic_C','smaller_form_C','stricter_form_min'])
    if attempt>1:
        report['previous_attempt_artifact_sha256']=sha(ARTIFACTS/f'candidate-v8-attempt{attempt-1}.json')
        report['previous_attempt_report_sha256']=sha(ROOT/f'reports/personal-v8-training-attempt{attempt-1}.json')
    with (ARTIFACTS/f'candidate-v8-attempt{attempt}.json').open('xb') as f:f.write(payload)
    save(ROOT/f'reports/personal-v8-training-attempt{attempt}.json',report)
    destination.write_bytes(payload)
    save(report_path,report)
    print(json.dumps({'artifact_sha256':report['artifact_sha256'],'rows':len(training),'best_score':selected[0],
                      'validation':{k:v for k,v in validation_result.items() if k not in ('predictions','by_language')}}),flush=True)


def evaluate_frozen():
    path=ROOT/'reports/personal-v8-control.json'
    assert not path.exists(), 'Preserve first control evaluation; never tune on it'
    freeze_path=ROOT/'reports/personal-v8-precontrol-freeze.json'
    freeze=read(freeze_path)
    assert freeze['criteria_passed'] is True and freeze['fresh_control_evaluated'] is False
    assert freeze['all_known_negative_sets_clear'] is True
    assert freeze['artifact_sha256']==sha(ARTIFACTS/'candidate-v8.json')
    assert freeze['training_full_report_sha256']==sha(ROOT/'reports/personal-v8-training.json')
    assert freeze['regression_sha256']==sha(ROOT/'reports/personal-v8-regression.json')
    assert freeze['control_sha256']==sha(ROOT/'data/personal-v8-control.tsv')
    assert freeze['control_sha256']==read(ROOT/'models/personal-v8-control-lock.json')['sha256']
    rows=load_families('personal-v8-control.tsv')
    values=features(rows)
    candidate=read(ARTIFACTS/'candidate-v8.json')
    models={name:read(ROOT/f'models/personal-filter-{version}-base.json')
            for name,version in [('baseline','v6'),('baseline_v7','v7')]}
    models['candidate']=candidate
    evaluations={name:evaluate(rows,values,model) for name,model in models.items()}
    admitted=lambda result:{p['id'] for p in result['predictions'] if p['expected']==p['predicted']=='ALLOW'}
    lost=sorted((admitted(evaluations['baseline'])|admitted(evaluations['baseline_v7']))-admitted(evaluations['candidate']))
    report=dict(artifact_sha256=freeze['artifact_sha256'],base_artifact_sha256=V7_ARTIFACT_SHA256,
        precontrol_freeze_sha256=sha(freeze_path),control_sha256=freeze['control_sha256'],
        authored_control_frozen_before_first_evaluation=True,control_used_for_fit_or_selection=False,
        expert_reviewed=False,**evaluations,lost_safe_admissions=lost,
        limitations='New authored correlated RU/EN control; not expert or universal safety evidence.')
    save(path,report)
    details=prediction_details(rows,values,candidate)
    reasons={}
    for row in details: reasons[row['reason']]=reasons.get(row['reason'],0)+1
    report['decision_reasons']=reasons
    save(path,report)
    print(json.dumps({name:{k:v for k,v in result.items() if k!='predictions'} for name,result in evaluations.items()}),flush=True)
    print(json.dumps({'lost_safe_admissions':lost,'decision_reasons':reasons}),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=('train','evaluate'))
    parser.add_argument('--attempt',type=int,choices=(1,2),default=1)
    args=parser.parse_args()
    train(args.attempt) if args.command=='train' else evaluate_frozen()
