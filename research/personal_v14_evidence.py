"""V14: one fitted grammar model, complete fixed grid and lossless compact predictions."""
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
from .personal_neighbors import validate_descriptor

ROOT = Path(__file__).resolve().parent
BASE_SHA256 = '1e532000b572f60d3660f0fcd5c33f892699f16c3cc98b7e1e850e5e77f8a2ca'
RETIRED_CONTROL_SHA256 = 'b5a5a9848b83d319477a26d852b57a416afe9780251a9cbd8600d74c6fca7463'
FORMAT = 'personal-v14-compact-training-v1'
PUBLICATION_LIMIT = 2_000_000
C_VALUES=(300.,1000.,3000.,10000.)
ATTEMPT1_ARTIFACT_SHA256='9485188370f987bd75fcca34a076854434d272a5ca25d4215daf7bbc5c43351c'
ATTEMPT1_REPORT_SHA256='0ccdedc763b8fe63e08261018a7ed3c1c5c4746b090ccd33970400b4d88914ee'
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
    return C_VALUES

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
    assert parity['protocol'] == 'personal-v14-full-grammar-parity-v1'
    view = deepcopy(training)
    view['grammar_parity']['protocol'] = 'personal-v10-full-grammar-parity-v1'
    grammar.validate_grammar_parity(view)


def validate_compatibility_reference(reference):
    assert reference['prior_v9_control_sha256'] == grammar.RETIRED_CONTROL_SHA256
    assert reference['prior_v10_control_sha256'] == '72251c482ad6b185be38a373b1c92ef616f8997a092bf4a7623737f104265687'
    assert reference['prior_v11_control_sha256'] == '556647c54f50ddb51b0af358a9f3b3d878ca7c07ee3a5ccd0fb2a309eb980321'
    assert reference['prior_v12_control_sha256'] == 'bf196f72d85a7a5fb37d864d0eb87b8869fa096f629e424a91fee17d89f97586'
    assert reference['prior_v13_control_sha256'] == RETIRED_CONTROL_SHA256
    assert reference['rows'] == 1085
    legacy.validate_compatibility_reference({key:value for key,value in reference.items()
        if key not in ('prior_v9_control_sha256', 'prior_v10_control_sha256', 'prior_v11_control_sha256', 'prior_v12_control_sha256', 'prior_v13_control_sha256')})


def validate_training_candidates(training):
    assert training['protocol'] == 'personal-v14-training' and training['training_revision'] == 14
    assert type(training['training_attempt']) is int and training['training_attempt'] in (1,2)
    if training['training_attempt']==2:
        assert training['previous_attempt_artifact_sha256']==ATTEMPT1_ARTIFACT_SHA256
        assert training['previous_attempt_report_sha256']==ATTEMPT1_REPORT_SHA256
    else:
        assert training['artifact_sha256']==ATTEMPT1_ARTIFACT_SHA256
        assert 'previous_attempt_artifact_sha256' not in training
        assert 'previous_attempt_report_sha256' not in training
    validate_descriptor(training['risk_neighbor_veto'])
    assert training['neighbor_recipe_sha256']==sha((ROOT/'personal_neighbors.py').read_bytes())
    assert training['base_artifact_sha256'] == BASE_SHA256
    assert not FORBIDDEN_FIELDS & set(training)
    assert 'boundary_correction' not in training
    assert training['selection_order'] == SELECTION_ORDER
    assert training['grammar_feature_sha256'] == grammar_digest()
    assert type(training['grammar_dimensions']) is int and training['grammar_dimensions'] == 45
    for flag in ('test_used_for_fit_or_selection', 'control_used_for_fit_or_selection',
                 'historical_tests_used_for_fit', 'retired_controls_used_for_fit',
                 'retired_v7_control_used_for_fit', 'retired_v8_control_used_for_fit',
                 'retired_v9_control_used_for_fit', 'retired_v10_control_used_for_fit', 'retired_v11_control_used_for_fit', 'retired_v12_control_used_for_fit', 'retired_v13_control_used_for_fit',
                 'current_development_used_for_selection', 'current_development_used_for_fit'):
        assert training[flag] is True, flag
    for flag in ('fresh_v14_control_used_for_fit_or_selection', 'expert_reviewed'):
        assert training[flag] is False, flag
    assert re.fullmatch('[0-9a-f]{64}', training['required_development_sha256'])
    validate_fit_records(training)
    validate_grammar_parity(training)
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
    for attempt in (1,2):
        path = ROOT/f'reports/personal-v14-training-attempt{attempt}.json'
        payload = path.read_bytes()
        artifact = (ROOT/f'artifacts/personal-v1/candidate-v14-attempt{attempt}.json').read_bytes()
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
        outputs.extend([(ROOT/f'artifacts/personal-v1/evidence/personal-v14-training-attempt{attempt}.full.json',payload),
                        (destination/path.name,compact)])
    canonical=(ROOT/'reports/personal-v14-training.json').read_bytes()
    assert canonical == payload or canonical == compact
    assert (ROOT/'artifacts/personal-v1/candidate-v14.json').read_bytes()==artifact
    history=dict(protocol='personal-v14-training-history-v1',final_attempt=2,base_artifact_sha256=BASE_SHA256,
        final_artifact_sha256=sha(artifact),publication_limit_bytes=PUBLICATION_LIMIT,attempts=attempts,
        previous_failed_control_report_sha256={f'v{revision}':sha((ROOT/f'reports/personal-v{revision}-control.json').read_bytes())
                                              for revision in (7,8,9,10,11,12,13)})
    outputs.extend([(destination/'personal-v14-training.json',compact),
                    (destination/'personal-v14-training-history.json',encode_publication(history))])
    return outputs,history



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, default=ROOT/'reports/publication-v14')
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
