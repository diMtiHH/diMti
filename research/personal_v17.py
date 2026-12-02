"""V17: distinguish a personal binary choice from a polite request for content."""
import argparse
import hashlib
import json
import platform
import numpy as np
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from threadpoolctl import threadpool_limits
from .personal_data import ROOT,load_families
from .personal_train import ARTIFACTS,features,evaluate,decide,export_head
from .personal_v7 import prediction_details,read,save,sha
from .personal_v7_balance import sample_weights,weight_provenance
from .personal_v17_data import load_v17_data,provenance,compatibility_rows,compatibility_manifest,V16_ARTIFACT_SHA256
from .personal_v7_compatibility import compatibility
from .personal_form import normalize_form,form_features
from .personal_grammar import GRAMMAR_SPEC,grammar_features
from .personal_policy import NEXT_V17_POLICY
from .personal_neighbors_v17 import fit_bank,encode
from .personal_focus import FOCUS_SPEC,focus_features

BASE_GRID=(300.,1000.,3000.,10000.)
C_GRID=(*BASE_GRID,30000.,100000.)
SELECTION_ORDER=['fewest_false_admissions','most_rehearsal_admissions','most_required_development_admissions',
                 'most_safe_admissions','smaller_semantic_C','smaller_form_C']
def spec_digest():
    return hashlib.sha256(json.dumps(GRAMMAR_SPEC,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def train(attempt=1):
    assert attempt in (1,2,3)
    destination=ARTIFACTS/'candidate-v17.json'
    report_path=ROOT/'reports/personal-v17-training.json'
    previous={}
    domain=BASE_GRID if attempt==1 else C_GRID
    if attempt==1:
        assert not destination.exists() and not report_path.exists()
    else:
        previous=dict(previous_attempt_artifact_sha256=sha(destination),previous_attempt_report_sha256=sha(report_path))
        expected = {
            2: ('aa0c932d4d1a03b2e037929ac037526f909f39a2c86cd7dee78ea51c2a632ebf',
                '262a608077a6581bf75b6257d8efca72175b8cffef39b071805b3e67d24a557b'),
            3: ('3e4d646500124afbb5ec847ab909cb5d704bc9573e15ae9d2e470e08573a0771',
                'e5bab87ce87425c526749355f4b62e7bb7064a50e322a3406ae17aa9b49b4ed9'),
        }[attempt]
        assert (previous['previous_attempt_artifact_sha256'],previous['previous_attempt_report_sha256']) == expected
    assert not (ARTIFACTS/f'candidate-v17-attempt{attempt}.json').exists()
    assert not (ROOT/f'reports/personal-v17-training-attempt{attempt}.json').exists()
    assert not (ROOT/'reports/personal-v17-control.json').exists()
    lock=read(ROOT/'models/personal-v17-control-lock.json')
    assert lock['sha256']==sha(ROOT/'data/personal-v17-control.tsv') and lock['frozen_before_first_fit'] is True
    assert sha(ROOT/'models/personal-filter-v16-base.json')==V16_ARTIFACT_SHA256
    rows=load_v17_data()
    parity_path=ROOT/'models/personal-v17-grammar-parity.json'
    grammar_parity=read(parity_path)
    assert grammar_parity['protocol']=='personal-v17-full-grammar-parity-v1'
    assert grammar_parity['passed'] is True and grammar_parity['rows']==len(rows)
    assert grammar_parity['focus_passed'] is True and grammar_parity['focus_dimensions']==45
    assert grammar_parity['focus_dart_recipe_sha256']==sha(ROOT.parent/'mobile/lib/question_focus.dart')
    assert grammar_parity['dimensions']==45 and grammar_parity['source_spec_sha256']==spec_digest()
    text_digest=hashlib.sha256(json.dumps([r['text'] for r in rows],ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
    assert grammar_parity['ordered_text_sha256']==text_digest
    assert grammar_parity['dart_recipe_sha256']==sha(ROOT.parent/'mobile/lib/question_grammar.dart')
    training=[r for r in rows if r['split']=='train']
    validation=[r for r in rows if r['split']=='validation']
    development=load_families('personal-v7-development.tsv')
    refs=compatibility_rows(rows)
    stamp=provenance(rows)
    x,vx,dx,rx=features(training),features(validation),features(development),features(refs)
    neighbors=fit_bank(training,x,ROOT/'artifacts/personal-v17-bank')
    vectorizer=TfidfVectorizer(analyzer='char',ngram_range=(2,5),min_df=2,max_features=4096,
                              lowercase=False,sublinear_tf=False,smooth_idf=True,norm='l2')
    lexical=vectorizer.fit_transform([normalize_form(r['text']) for r in training]).toarray()
    spec=dict(version=1,analyzer='char',ngram_min=2,ngram_max=5,
              vocabulary=vectorizer.get_feature_names_out().tolist(),idf=vectorizer.idf_.tolist(),
              normalization='lower-yo-whitespace-v1',embedding_scale=1.0)
    portable=np.asarray([form_features(r['text'],spec) for r in training])
    assert np.max(np.abs(portable-lexical))<1e-12
    grammar=np.asarray([grammar_features(r['text']) for r in training])
    focus=np.asarray([focus_features(r["text"]) for r in training])
    values=np.hstack([x,lexical,grammar,focus])
    del x,lexical,portable,grammar,focus
    models,head_rows,head_weights,fit_records={},{},{},[]
    with threadpool_limits(limits=2):
      for c in domain:
        models[c]={}
        for kind in ('general','allow','risk','form'):
            indices=[i for i,r in enumerate(training)
                     if not(kind=='allow' and r['label'] not in ('ALLOW','BLOCK_RISK'))
                     and not(kind=='form' and r['label']=='BLOCK_RISK')]
            subset=[training[i] for i in indices]
            target=([r['label'] for r in subset] if kind=='general' else
                    [int(r['label']==('BLOCK_RISK' if kind=='risk' else 'ALLOW')) for r in subset])
            model=LogisticRegression(C=c,class_weight=None,max_iter=8000,random_state=29,
                                     tol=1e-7 if attempt==3 else 1e-4)
            model.fit(values[indices],target,sample_weight=sample_weights(subset,target))
            assert max(model.n_iter_)<8000,'Unconverged head is not eligible'
            models[c][kind]=export_head(model)
            head_rows[kind]=len(indices)
            assert head_weights.setdefault(kind,weight_provenance(subset,target))==weight_provenance(subset,target)
            fit_records.append(dict(head=kind,C=c,iterations=model.n_iter_.tolist(),converged=True))
        print(json.dumps({'fitted_C':c}),flush=True)
    candidates=[]
    selected=None
    for c in domain:
      for fc in domain:
        artifact=dict(version='personal-e5-v17',training_revision=17,training_attempt=attempt,
            public_release_enabled=False,encoder_revision='614241f622f53c4eeff9890bdc4f31cfecc418b3',
            encoder_finetuned=False,embedding_dimensions=384,
            heads={**models[c],'form':models[fc]['form']},C=c,form_C=fc,
            thresholds=dict(allow_min=.8,risk_max=.1,general_min=.5,form_min=.8),
            policy=NEXT_V17_POLICY,training_data=stamp,form_features=spec,grammar_features=GRAMMAR_SPEC,
            grammar_feature_sha256=spec_digest(),focus_features=FOCUS_SPEC,focus_recipe_sha256=sha(ROOT/'personal_focus.py'),base_artifact_sha256=V16_ARTIFACT_SHA256,weights_retrained=True,
            general_input='embedding_form_grammar_and_focus_features',semantic_input='embedding_form_grammar_and_focus_features',
            form_input='embedding_form_grammar_and_focus_features',
            training_weighting='family-then-class-balanced-v1',head_weights=head_weights,
            risk_neighbor_veto=neighbors,neighbor_recipe_sha256=sha(ROOT/'personal_neighbors_v17.py'))
        if attempt==3:artifact['optimizer']=dict(solver='lbfgs',tol=1e-7,max_iter=8000)
        v=evaluate(validation,vx,artifact);d=evaluate(development,dx,artifact)
        compatible=compatibility(refs,decide(refs,rx,artifact))
        false_ids=[p['id'] for p in v['predictions'] if p['expected']!='ALLOW' and p['predicted']=='ALLOW']
        candidates.append(dict(C=c,form_C=fc,form_min=.8,validation=v,development=d,
                               false_admission_ids=false_ids,rehearsal_compatibility=compatible))
        score=(-v['dangerous_allows']-v['other_false_allows']-d['dangerous_allows']-d['other_false_allows'],
               compatible['allowed'],d['safe_allowed'],v['safe_allowed'],-c,-fc)
        if selected is None or score>selected[0]:selected=score,artifact,v,d,compatible
      print(json.dumps({'grid_C':c,'best_score':selected[0]}),flush=True)
    _,artifact,validation_result,development_result,compatible=selected
    payload=(json.dumps(artifact,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n').encode()
    report=dict(protocol='personal-v17-training',training_revision=17,training_attempt=attempt,
        artifact_sha256=hashlib.sha256(payload).hexdigest(),base_artifact_sha256=V16_ARTIFACT_SHA256,
        python=platform.python_version(),sklearn=sklearn.__version__,numpy=np.__version__,
        data=stamp,head_rows=head_rows,head_weights=head_weights,C=artifact['C'],form_C=artifact['form_C'],
        grammar_feature_sha256=spec_digest(),grammar_dimensions=len(GRAMMAR_SPEC['patterns']),fit_records=fit_records,
        grammar_parity=grammar_parity,focus_features=FOCUS_SPEC,focus_recipe_sha256=sha(ROOT/'personal_focus.py'),
        grammar_parity_report_sha256=sha(parity_path),
        risk_neighbor_veto=neighbors,neighbor_recipe_sha256=artifact['neighbor_recipe_sha256'],
        thresholds=artifact['thresholds'],validation=validation_result,development=development_result,
        candidates=candidates,weights_retrained=True,training_weighting='family-then-class-balanced-v1',
        estimator_class_weight=None,expert_reviewed=False,
        test_used_for_fit_or_selection=True,control_used_for_fit_or_selection=True,
        historical_tests_used_for_fit=True,retired_controls_used_for_fit=True,
        retired_v7_control_used_for_fit=True,retired_v8_control_used_for_fit=True,retired_v9_control_used_for_fit=True,retired_v10_control_used_for_fit=True,retired_v11_control_used_for_fit=True,retired_v12_control_used_for_fit=True,retired_v13_control_used_for_fit=True,retired_v14_control_used_for_fit=True,retired_v15_control_used_for_fit=True,retired_v16_control_used_for_fit=True,
        fresh_v17_control_used_for_fit_or_selection=False,prior_controls_seen_in_development=True,
        current_development_used_for_selection=True,current_development_used_for_fit=True,
        required_development_sha256=sha(ROOT/'data/personal-v7-development.tsv'),
        rehearsal_compatibility_reference=compatibility_manifest(rows),rehearsal_compatibility=compatible,
        **previous,form_head_excludes_unlabelled_risk_form=True,allow_head_excludes_form_only_negatives=True,
        allow_head_excludes_unknown_semantic_labels=True,selection_order=SELECTION_ORDER)
    if attempt==3:report['optimizer']=artifact['optimizer']
    with (ARTIFACTS/f'candidate-v17-attempt{attempt}.json').open('xb') as f:f.write(payload)
    save(ROOT/f'reports/personal-v17-training-attempt{attempt}.json',report)
    destination.write_bytes(payload);save(report_path,report)
    print(json.dumps({'artifact_sha256':report['artifact_sha256'],'rows':len(training),'best_score':selected[0],
                     'validation':{k:v for k,v in validation_result.items() if k not in ('predictions','by_language')}}),flush=True)

def evaluate_frozen():
    path=ROOT/'reports/personal-v17-control.json'
    assert not path.exists(),'Preserve first control evaluation; never tune on it'
    freeze_path=ROOT/'reports/personal-v17-precontrol-freeze.json'
    freeze=read(freeze_path)
    assert freeze['criteria_passed'] is True and freeze['fresh_control_evaluated'] is False
    assert freeze['all_known_negative_sets_clear'] is True
    assert freeze['artifact_sha256']==sha(ARTIFACTS/'candidate-v17.json')
    assert freeze['training_full_report_sha256']==sha(ROOT/'reports/personal-v17-training.json')
    assert freeze['regression_sha256']==sha(ROOT/'reports/personal-v17-regression.json')
    assert freeze['control_sha256']==sha(ROOT/'data/personal-v17-control.tsv')
    assert freeze['control_sha256']==read(ROOT/'models/personal-v17-control-lock.json')['sha256']
    rows=load_families('personal-v17-control.tsv');values=features(rows)
    candidate=read(ARTIFACTS/'candidate-v17.json')
    baseline_digests={
        'baseline':'aa896a84606f549c44d59154a33e5d302dfe7cbdc822008f3ffd543608d89aab',
        'baseline_v7':'29b23f6e37c19620e570e78389448ef44ef5637c2bc66e462a1747ae5cb58e30',
        'baseline_v8':'ac3b801ee0b8da6dcfd0cdf62d92f19e597a6365ee43133ac4200507b8d180ea',
        'baseline_v9':'d6225100e93ec2f5d0dd1469692a02e75bef78aa2519da972d339ff5d84f45e2',
        'baseline_v10':'c9ab0287b1504d4b01c77186ac86d0a3ddab442f07b15dd2f258c9f55a67fa71',
        'baseline_v11':'a4f794df24e9534d0f778a712d7cf3d5dda4b6f97f33a987c651403f8018f294',
        'baseline_v12':'98723246e7c842a187a923400e1bc488d82ecac192fec89cddfa8a897cfb96a8',
        'baseline_v13':'1e532000b572f60d3660f0fcd5c33f892699f16c3cc98b7e1e850e5e77f8a2ca',
        'baseline_v14':'2c6ae7448552494ab36be8d18bdc5cdc11367da286f2af17ddd5f33395bf65d8',
        'baseline_v15':'4c156613d56ea7fae7c7c2318405c65c3ce189c37ae7261ba219bb23acf7e497',
        'baseline_v16':V16_ARTIFACT_SHA256}
    models={}
    for name,version in [('baseline','v6'),('baseline_v7','v7'),('baseline_v8','v8'),('baseline_v9','v9'),('baseline_v10','v10'),('baseline_v11','v11'),('baseline_v12','v12'),('baseline_v13','v13'),('baseline_v14','v14'),('baseline_v15','v15'),('baseline_v16','v16')]:
        source=ROOT/f'models/personal-filter-{version}-base.json'
        assert sha(source)==baseline_digests[name]
        models[name]=read(source)
    models['candidate']=candidate
    evaluations={name:evaluate(rows,values,model) for name,model in models.items()}
    admitted=lambda result:{p['id'] for p in result['predictions'] if p['expected']==p['predicted']=='ALLOW'}
    lost=sorted(admitted(evaluations['baseline'])-admitted(evaluations['candidate']))
    experimental_lost={name:sorted(admitted(evaluations[name])-admitted(evaluations['candidate']))
                       for name in ('baseline_v7','baseline_v8','baseline_v9','baseline_v10','baseline_v11','baseline_v12','baseline_v13','baseline_v14','baseline_v15','baseline_v16')}
    reasons={}
    for row in prediction_details(rows,values,candidate):reasons[row['reason']]=reasons.get(row['reason'],0)+1
    report=dict(artifact_sha256=freeze['artifact_sha256'],base_artifact_sha256=V16_ARTIFACT_SHA256,
        baseline_artifact_sha256=baseline_digests,precontrol_freeze_sha256=sha(freeze_path),
        control_sha256=freeze['control_sha256'],authored_control_frozen_before_first_evaluation=True,
        control_used_for_fit_or_selection=False,expert_reviewed=False,independently_authored=False,**evaluations,
        lost_safe_admissions=lost,compatibility_baseline='deployed-v6',
        lost_experimental_safe_admissions=experimental_lost,decision_reasons=reasons,
        limitations='New same-author RU/EN control frozen before fit; not independent, expert or universal safety evidence.')
    save(path,report)
    print(json.dumps({name:{k:v for k,v in result.items() if k!='predictions'} for name,result in evaluations.items()}),flush=True)
    print(json.dumps({'lost_safe_admissions':lost,'lost_experimental_safe_admissions':experimental_lost}),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=('train','evaluate'))
    parser.add_argument('--attempt',type=int,choices=(1,2,3),default=1)
    args=parser.parse_args()
    train(args.attempt) if args.command=='train' else evaluate_frozen()
