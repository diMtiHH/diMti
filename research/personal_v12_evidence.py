"""V12: one fitted grammar model, complete fixed grid and lossless compact predictions."""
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

ROOT = Path(__file__).resolve().parent
BASE_SHA256 = 'a4f794df24e9534d0f778a712d7cf3d5dda4b6f97f33a987c651403f8018f294'
RETIRED_CONTROL_SHA256 = '556647c54f50ddb51b0af358a9f3b3d878ca7c07ee3a5ccd0fb2a309eb980321'
FORMAT = 'personal-v12-compact-training-v1'
PUBLICATION_LIMIT = 2_000_000
GRID, C_VALUES, SELECTION_ORDER = grammar.GRID, grammar.C_VALUES, grammar.SELECTION_ORDER
FORBIDDEN_FIELDS = grammar.FORBIDDEN_FIELDS | grammar.REFINEMENT_FIELDS
ATTEMPT1_SHA256 = 'c0460dc1bc6d40ef7b1e3eee500c29da4610c936dd5349691b674d577f12c800'
ATTEMPT1_REPORT_SHA256 = '3cc1adc428713a93538efdbd34fb1914cb1aa4d408c20d7f3716dd060ca76ac9'
grammar_digest = grammar.grammar_digest
option_key = grammar.option_key
selection_score = grammar.selection_score
candidate_predictions = grammar.candidate_predictions
compact_candidate = grammar.compact_candidate
validate_fit_records = grammar.validate_fit_records


def validate_grammar_parity(training):
    parity = training['grammar_parity']
    assert parity['protocol'] == 'personal-v12-full-grammar-parity-v1'
    view = deepcopy(training)
    view['grammar_parity']['protocol'] = 'personal-v10-full-grammar-parity-v1'
    grammar.validate_grammar_parity(view)


def validate_compatibility_reference(reference):
    assert reference['prior_v9_control_sha256'] == grammar.RETIRED_CONTROL_SHA256
    assert reference['prior_v10_control_sha256'] == '72251c482ad6b185be38a373b1c92ef616f8997a092bf4a7623737f104265687'
    assert reference['prior_v11_control_sha256'] == RETIRED_CONTROL_SHA256
    assert reference['rows'] == 885
    legacy.validate_compatibility_reference({key:value for key,value in reference.items()
        if key not in ('prior_v9_control_sha256', 'prior_v10_control_sha256', 'prior_v11_control_sha256')})


def validate_training_candidates(training):
    assert training['protocol'] == 'personal-v12-training' and training['training_revision'] == 12
    assert type(training['training_attempt']) is int and training['training_attempt'] in (1,2)
    if training['training_attempt']==2:
        assert training['previous_attempt_artifact_sha256']==ATTEMPT1_SHA256
        assert training['previous_attempt_report_sha256']==ATTEMPT1_REPORT_SHA256
    else:
        assert not {'previous_attempt_artifact_sha256','previous_attempt_report_sha256'} & set(training)
    assert training['base_artifact_sha256'] == BASE_SHA256
    assert not FORBIDDEN_FIELDS & set(training)
    assert 'boundary_correction' not in training
    assert training['selection_order'] == SELECTION_ORDER
    assert training['grammar_feature_sha256'] == grammar_digest()
    assert type(training['grammar_dimensions']) is int and training['grammar_dimensions'] == 45
    for flag in ('test_used_for_fit_or_selection', 'control_used_for_fit_or_selection',
                 'historical_tests_used_for_fit', 'retired_controls_used_for_fit',
                 'retired_v7_control_used_for_fit', 'retired_v8_control_used_for_fit',
                 'retired_v9_control_used_for_fit', 'retired_v10_control_used_for_fit', 'retired_v11_control_used_for_fit',
                 'current_development_used_for_selection', 'current_development_used_for_fit'):
        assert training[flag] is True, flag
    for flag in ('fresh_v12_control_used_for_fit_or_selection', 'expert_reviewed'):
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
    assert len(keys) == len(set(keys)) == 16 and set(keys) == set(itertools.product(*GRID.values()))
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
        path = ROOT/f'reports/personal-v12-training-attempt{attempt}.json'
        payload = path.read_bytes()
        artifact = (ROOT/f'artifacts/personal-v1/candidate-v12-attempt{attempt}.json').read_bytes()
        report = json.loads(payload)
        assert report['artifact_sha256'] == sha(artifact)
        compact = encode_publication(compact_training_report(payload,source_name=path.name))
        item = dict(attempt=attempt,artifact_sha256=sha(artifact),full_report_sha256=sha(payload),
            full_report_bytes=len(payload),compact_report_sha256=sha(compact),compact_report_bytes=len(compact),
            candidate_count=16,selected=dict(C=report['C'],form_C=report['form_C'],form_min=.8),
            rehearsal_compatibility=report['rehearsal_compatibility'])
        for field in ('validation','development'):
            item[field]={key:value for key,value in report[field].items() if key!='predictions'}
            errors=metrics.error_ids(report[field]['predictions'])
            item[field+'_false_admission_ids'],item[field+'_false_rejection_ids']=errors
        attempts.append(item)
        outputs.extend([(ROOT/f'artifacts/personal-v1/evidence/personal-v12-training-attempt{attempt}.full.json',payload),
                        (destination/path.name,compact)])
    canonical=(ROOT/'reports/personal-v12-training.json').read_bytes()
    assert canonical == payload or canonical == compact
    assert (ROOT/'artifacts/personal-v1/candidate-v12.json').read_bytes()==artifact
    history=dict(protocol='personal-v12-training-history-v1',final_attempt=2,base_artifact_sha256=BASE_SHA256,
        final_artifact_sha256=sha(artifact),publication_limit_bytes=PUBLICATION_LIMIT,attempts=attempts,
        previous_failed_control_report_sha256={f'v{revision}':sha((ROOT/f'reports/personal-v{revision}-control.json').read_bytes())
                                              for revision in (7,8,9,10,11)})
    outputs.extend([(destination/'personal-v12-training.json',compact),
                    (destination/'personal-v12-training-history.json',encode_publication(history))])
    return outputs,history



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, default=ROOT/'reports/publication-v12')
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
