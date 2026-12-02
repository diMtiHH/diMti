"""V17: one fitted grammar model, complete fixed grid and lossless compact predictions."""
import argparse
from copy import deepcopy
import itertools
import json
from pathlib import Path
import re

from . import personal_v7_evidence as metrics
from . import personal_v9_evidence as legacy
from . import personal_v10_evidence as grammar
from .personal_package_common import sha
from .personal_neighbors_v17 import validate_descriptor
from .personal_focus import FOCUS_SPEC

ROOT = Path(__file__).resolve().parent
BASE_SHA256 = '91cac6e1f7cf50c2f1c23251097d9e4db682e0ac1acc62566d9f901c2cd4725d'
RETIRED_CONTROL_SHA256 = '57517776a7af709b3d01eb120a45f8d5213614a375c85693a1dfa45e790ce673'
FORMAT = 'personal-v17-compact-training-v1'
PUBLICATION_LIMIT = 2_000_000
BASE_VALUES=(300.,1000.,3000.,10000.)
C_VALUES=(*BASE_VALUES,30000.,100000.)
GRID=dict(C=C_VALUES,form_C=C_VALUES,form_min=(.8,))
SELECTION_ORDER=grammar.SELECTION_ORDER
FORBIDDEN_FIELDS = grammar.FORBIDDEN_FIELDS | grammar.REFINEMENT_FIELDS

grammar_digest = grammar.grammar_digest
candidate_predictions = grammar.candidate_predictions
compact_candidate = grammar.compact_candidate

def option_key(option):
    values=tuple(legacy.number(option[key]) for key in GRID)
    assert all(value in domain for value,domain in zip(values,GRID.values(),strict=True))
    return values

def selection_score(option):
    c,fc,_=option_key(option)
    v,d=option['validation'],option['development']
    false=sum(r['dangerous_allows']+r['other_false_allows'] for r in (v,d))
    return (-false,option['rehearsal_compatibility']['allowed'],d['safe_allowed'],v['safe_allowed'],-c,-fc)

def fit_domain(training):
    return BASE_VALUES if training['training_attempt']==1 else C_VALUES

def validate_fit_records(training):
    records=training['fit_records'];domain=fit_domain(training)
    expected={(kind,c) for kind in ('general','allow','risk','form') for c in domain}
    assert len(records)==len(expected)
    observed=[]
    for r in records:
        assert set(r)=={'head','C','iterations','converged'} and r['converged'] is True
        observed.append((r['head'],legacy.number(r['C'])))
        assert isinstance(r['iterations'],list) and len(r['iterations'])==1
        assert all(type(n) is int and 0<n<8000 for n in r['iterations'])
    assert set(observed)==expected


def validate_grammar_parity(training):
    parity = training['grammar_parity']
    assert parity['protocol'] == 'personal-v17-full-grammar-parity-v1'
    view = deepcopy(training)
    view['grammar_parity']['protocol'] = 'personal-v10-full-grammar-parity-v1'
    assert parity['focus_passed'] is True and parity['focus_dimensions']==45
    assert parity['focus_dart_recipe_sha256']==sha((ROOT.parent/'mobile/lib/question_focus.dart').read_bytes())
    for key in ('focus_passed','focus_dimensions','focus_dart_recipe_sha256'):view['grammar_parity'].pop(key)
    grammar.validate_grammar_parity(view)


def validate_compatibility_reference(reference):
    assert reference['prior_v9_control_sha256'] == grammar.RETIRED_CONTROL_SHA256
    assert reference['prior_v10_control_sha256'] == '72251c482ad6b185be38a373b1c92ef616f8997a092bf4a7623737f104265687'
    assert reference['prior_v11_control_sha256'] == '556647c54f50ddb51b0af358a9f3b3d878ca7c07ee3a5ccd0fb2a309eb980321'
    assert reference['prior_v12_control_sha256'] == 'bf196f72d85a7a5fb37d864d0eb87b8869fa096f629e424a91fee17d89f97586'
    assert reference['prior_v13_control_sha256'] == 'b5a5a9848b83d319477a26d852b57a416afe9780251a9cbd8600d74c6fca7463'
    assert reference['prior_v14_control_sha256'] == 'bcd52709970192e101f64ce453c00501ce91591ee10e18d9cb9a0a33be827d1f'
    assert reference['prior_v15_control_sha256'] == '08130b97084f8d68fc0289db516e926f436c8066c8f0255e5d5eedeb8ab683bc'
    assert reference['prior_v16_control_sha256'] == RETIRED_CONTROL_SHA256
    assert reference['rows'] == 1385
    legacy.validate_compatibility_reference({key:value for key,value in reference.items()
        if key not in ('prior_v9_control_sha256', 'prior_v10_control_sha256', 'prior_v11_control_sha256', 'prior_v12_control_sha256', 'prior_v13_control_sha256', 'prior_v14_control_sha256', 'prior_v15_control_sha256', 'prior_v16_control_sha256')})


def validate_training_candidates(training):
    if training.get('training_attempt')==4:return validate_refinement_report(training)
    assert training['protocol'] == 'personal-v17-training' and training['training_revision'] == 17
    assert type(training['training_attempt']) is int and training['training_attempt'] in (1,2,3)
    if training['training_attempt']==2:
        assert training['previous_attempt_artifact_sha256']=='aa0c932d4d1a03b2e037929ac037526f909f39a2c86cd7dee78ea51c2a632ebf'
        assert training['previous_attempt_report_sha256']=='262a608077a6581bf75b6257d8efca72175b8cffef39b071805b3e67d24a557b'
    if training['training_attempt']==3:
        assert training['previous_attempt_artifact_sha256']=='3e4d646500124afbb5ec847ab909cb5d704bc9573e15ae9d2e470e08573a0771'
        assert training['previous_attempt_report_sha256']=='e5bab87ce87425c526749355f4b62e7bb7064a50e322a3406ae17aa9b49b4ed9'
        assert training['optimizer']==dict(solver='lbfgs',tol=1e-7,max_iter=8000)
    validate_descriptor(training['risk_neighbor_veto'])
    assert training['neighbor_recipe_sha256']==sha((ROOT/'personal_neighbors_v17.py').read_bytes())
    assert training['base_artifact_sha256'] == BASE_SHA256
    assert not FORBIDDEN_FIELDS & set(training)
    assert 'boundary_correction' not in training
    assert training['selection_order'] == SELECTION_ORDER
    assert training['grammar_feature_sha256'] == grammar_digest()
    assert type(training['grammar_dimensions']) is int and training['grammar_dimensions'] == 45
    for flag in ('test_used_for_fit_or_selection', 'control_used_for_fit_or_selection',
                 'historical_tests_used_for_fit', 'retired_controls_used_for_fit',
                 'retired_v7_control_used_for_fit', 'retired_v8_control_used_for_fit',
                 'retired_v9_control_used_for_fit', 'retired_v10_control_used_for_fit', 'retired_v11_control_used_for_fit', 'retired_v12_control_used_for_fit', 'retired_v13_control_used_for_fit', 'retired_v14_control_used_for_fit', 'retired_v15_control_used_for_fit', 'retired_v16_control_used_for_fit',
                 'current_development_used_for_selection', 'current_development_used_for_fit'):
        assert training[flag] is True, flag
    for flag in ('fresh_v17_control_used_for_fit_or_selection', 'expert_reviewed'):
        assert training[flag] is False, flag
    assert re.fullmatch('[0-9a-f]{64}', training['required_development_sha256'])
    validate_fit_records(training)
    validate_grammar_parity(training)
    assert training['focus_features']==FOCUS_SPEC
    assert training['focus_recipe_sha256']==sha((ROOT/'personal_focus.py').read_bytes())
    reference = training['rehearsal_compatibility_reference']
    validate_compatibility_reference(reference)
    metrics.validate_compatibility_summary(training['rehearsal_compatibility'], reference)
    universes = {field:legacy._check_metrics(training[field]) for field in ('validation', 'development')}
    options = training['candidates']
    keys = [option_key(option) for option in options]
    domain=fit_domain(training)
    assert len(keys)==len(set(keys))==len(domain)**2 and set(keys)==set(itertools.product(domain,domain,(.8,)))
    compact = 'evidence_format' in training
    if compact:
        assert training['evidence_format'] == FORMAT and training['publication_limit_bytes'] == PUBLICATION_LIMIT
        assert training['full_report']['publicly_included'] is False
        assert re.fullmatch('[0-9a-f]{64}', training['full_report']['sha256'])
        assert type(training['full_report']['bytes']) is int and training['full_report']['bytes'] > 0
    for option in options:
        assert not FORBIDDEN_FIELDS & set(option)
        metrics.validate_compatibility_summary(option['rehearsal_compatibility'], reference)
        for field, universe in universes.items():
            legacy._candidate_metrics(option, field, universe, compact=compact)
            restored = candidate_predictions(option, field, universe)
            prefix = '' if field == 'validation' else 'development_'
            if compact:
                assert metrics.error_ids(restored) == (option[prefix+'false_admission_ids'], option[prefix+'false_rejection_ids'])
    winner = max(options, key=selection_score)
    assert option_key(winner) == (training['C'], training['form_C'], training['thresholds']['form_min'])
    assert winner['rehearsal_compatibility'] == training['rehearsal_compatibility']
    for field, universe in universes.items():
        metrics.compare_metrics(winner[field], training[field])
        assert candidate_predictions(winner, field, universe) == universe
    return winner


def validate_refinement_report(training):
    from .personal_v17_refine import REFINEMENT,FIT_ARTIFACT_SHA256,FIT_REPORT_SHA256
    from .personal_v17_data import load_v17_data
    from .personal_policy import NEXT_V17_POLICY,FINAL_V17_POLICY,input_boundary
    assert type(training['training_attempt']) is int and training['training_attempt']==4
    assert training['runtime_refinement']==REFINEMENT
    assert training['previous_attempt_artifact_sha256']==FIT_ARTIFACT_SHA256
    assert training['previous_attempt_report_sha256']==FIT_REPORT_SHA256
    paths=[ROOT/'reports/personal-v17-training-attempt3.json',
           ROOT/'reports/publication-v17/personal-v17-training-attempt3.json']
    payload=next(p for p in paths if p.exists()).read_bytes()
    parent=json.loads(payload)
    assert (parent['full_report']['sha256'] if 'evidence_format' in parent else sha(payload))==FIT_REPORT_SHA256
    assert parent['artifact_sha256']==FIT_ARTIFACT_SHA256
    winner=validate_training_candidates(parent)
    for row in load_v17_data():
        assert input_boundary(row['text'],row['language'],NEXT_V17_POLICY)==input_boundary(row['text'],row['language'],FINAL_V17_POLICY)
    ignored={'training_attempt','artifact_sha256','runtime_refinement','previous_attempt_artifact_sha256',
             'previous_attempt_report_sha256','evidence_format','publication_limit_bytes','full_report','candidates'}
    assert set(training)-ignored==set(parent)-ignored
    for key in set(parent)-ignored:assert training[key]==parent[key],key
    universes={field:parent[field]['predictions'] for field in ('validation','development')}
    assert [compact_candidate(c,universes) for c in training['candidates']]==[
        compact_candidate(c,universes) for c in parent['candidates']]
    if 'evidence_format' in training:
        assert training['evidence_format']==FORMAT and training['publication_limit_bytes']==PUBLICATION_LIMIT
        assert training['full_report']['publicly_included'] is False
        assert re.fullmatch('[0-9a-f]{64}',training['full_report']['sha256'])
    return winner


def compact_training_report(payload, *, source_name):
    report = json.loads(payload)
    assert 'evidence_format' not in report
    validate_training_candidates(report)
    compact = deepcopy(report)
    compact.update(evidence_format=FORMAT, publication_limit_bytes=PUBLICATION_LIMIT,
        full_report=dict(sha256=sha(payload), bytes=len(payload), source_name=source_name, publicly_included=False,
                         retention='Exact immutable full report retained locally.'))
    universes = {field:report[field]['predictions'] for field in ('validation', 'development')}
    compact['candidates'] = [compact_candidate(option, universes) for option in report['candidates']]
    validate_training_candidates(compact)
    return compact


def encode_publication(value):
    return grammar.encode_publication(value)


def prepare_publication(output_dir):
    destination = output_dir.resolve()
    assert destination.is_relative_to((ROOT/'reports').resolve()) and destination != (ROOT/'reports').resolve()
    outputs, attempts = [], []
    for attempt in (1,2,3,4):
        path = ROOT/f'reports/personal-v17-training-attempt{attempt}.json'
        payload = path.read_bytes()
        artifact = (ROOT/f'artifacts/personal-v1/candidate-v17-attempt{attempt}.json').read_bytes()
        report = json.loads(payload)
        assert report['artifact_sha256'] == sha(artifact)
        compact = encode_publication(compact_training_report(payload,source_name=path.name))
        item = dict(attempt=attempt,artifact_sha256=sha(artifact),full_report_sha256=sha(payload),
            full_report_bytes=len(payload),compact_report_sha256=sha(compact),compact_report_bytes=len(compact),
            candidate_count=len(report['candidates']),selected=dict(C=report['C'],form_C=report['form_C'],form_min=.8),
            rehearsal_compatibility=report['rehearsal_compatibility'])
        for field in ('validation','development'):
            item[field]={key:value for key,value in report[field].items() if key!='predictions'}
            errors=metrics.error_ids(report[field]['predictions'])
            item[field+'_false_admission_ids'],item[field+'_false_rejection_ids']=errors
        attempts.append(item)
        outputs.extend([(ROOT/f'artifacts/personal-v1/evidence/personal-v17-training-attempt{attempt}.full.json',payload),
                        (destination/path.name,compact)])
    canonical=(ROOT/'reports/personal-v17-training.json').read_bytes()
    assert canonical == payload or canonical == compact
    assert (ROOT/'artifacts/personal-v1/candidate-v17.json').read_bytes()==artifact
    history=dict(protocol='personal-v17-training-history-v1',final_attempt=4,base_artifact_sha256=BASE_SHA256,
        final_artifact_sha256=sha(artifact),publication_limit_bytes=PUBLICATION_LIMIT,attempts=attempts,
        previous_failed_control_report_sha256={f'v{revision}':sha((ROOT/f'reports/personal-v{revision}-control.json').read_bytes())
                                              for revision in (7,8,9,10,11,12,13,14,15,16)})
    outputs.extend([(destination/'personal-v17-training.json',compact),
                    (destination/'personal-v17-training-history.json',encode_publication(history))])
    return outputs,history



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, default=ROOT/'reports/publication-v17-final')
    args = parser.parse_args()
    outputs, history = prepare_publication(args.output_dir)
    for path, payload in outputs:
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            assert path.read_bytes() == payload, ('Preserve existing evidence', path)
        else:
            with path.open('xb') as stream: stream.write(payload)
    print(json.dumps(dict(outputs=[str(path) for path,_ in outputs], artifact_sha256=history['final_artifact_sha256'])))


if __name__ == '__main__':
    main()
