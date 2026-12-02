"""V11: one fitted grammar model, complete fixed grid and lossless compact predictions."""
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
BASE_SHA256 = 'c9ab0287b1504d4b01c77186ac86d0a3ddab442f07b15dd2f258c9f55a67fa71'
RETIRED_CONTROL_SHA256 = '72251c482ad6b185be38a373b1c92ef616f8997a092bf4a7623737f104265687'
FORMAT = 'personal-v11-compact-training-v1'
FIT_ARTIFACT_SHA256 = '14c8df69170b1deb7880b18d0b92091db5bc7b0c5073059c17d87bc45ea6f39d'
FIT_REPORT_SHA256 = '8b4f41a6e6f8a1b526384f7676bf07269a04d85df296f6b4000df0485855db52'
CORRECTION = dict(parent_artifact_sha256=FIT_ARTIFACT_SHA256,
    parent_full_report_sha256=FIT_REPORT_SHA256, fitted_weights_from_attempt=1,
    selection_policy_version=10, evaluation_policy_version=11,
    changed_compatibility_ids=['c10-a41-ru-0', 'c10-a44-ru-0'],
    validation_boundaries_unchanged=True, requirements_boundaries_unchanged=True)
PUBLICATION_LIMIT = 2_000_000
GRID, C_VALUES, SELECTION_ORDER = grammar.GRID, grammar.C_VALUES, grammar.SELECTION_ORDER
FORBIDDEN_FIELDS = grammar.FORBIDDEN_FIELDS | grammar.REFINEMENT_FIELDS | {
    'previous_attempt_artifact_sha256', 'previous_attempt_report_sha256',
}
grammar_digest = grammar.grammar_digest
option_key = grammar.option_key
selection_score = grammar.selection_score
candidate_predictions = grammar.candidate_predictions
compact_candidate = grammar.compact_candidate
validate_fit_records = grammar.validate_fit_records


def validate_grammar_parity(training):
    parity = training['grammar_parity']
    assert parity['protocol'] == 'personal-v11-full-grammar-parity-v1'
    view = deepcopy(training)
    view['grammar_parity']['protocol'] = 'personal-v10-full-grammar-parity-v1'
    grammar.validate_grammar_parity(view)


def validate_compatibility_reference(reference):
    assert reference['prior_v9_control_sha256'] == grammar.RETIRED_CONTROL_SHA256
    assert reference['prior_v10_control_sha256'] == RETIRED_CONTROL_SHA256
    assert reference['rows'] == 785
    legacy.validate_compatibility_reference({key:value for key,value in reference.items()
        if key not in ('prior_v9_control_sha256', 'prior_v10_control_sha256')})


def validate_training_candidates(training):
    if training.get('training_attempt') == 2:
        return validate_boundary_correction_report(training)
    assert training['protocol'] == 'personal-v11-training' and training['training_revision'] == 11
    assert type(training['training_attempt']) is int and training['training_attempt'] == 1
    assert training['base_artifact_sha256'] == BASE_SHA256
    assert not FORBIDDEN_FIELDS & set(training)
    assert 'boundary_correction' not in training
    assert training['selection_order'] == SELECTION_ORDER
    assert training['grammar_feature_sha256'] == grammar_digest()
    assert type(training['grammar_dimensions']) is int and training['grammar_dimensions'] == 45
    for flag in ('test_used_for_fit_or_selection', 'control_used_for_fit_or_selection',
                 'historical_tests_used_for_fit', 'retired_controls_used_for_fit',
                 'retired_v7_control_used_for_fit', 'retired_v8_control_used_for_fit',
                 'retired_v9_control_used_for_fit', 'retired_v10_control_used_for_fit',
                 'current_development_used_for_selection', 'current_development_used_for_fit'):
        assert training[flag] is True, flag
    for flag in ('fresh_v11_control_used_for_fit_or_selection', 'expert_reviewed'):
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


def fitted_report_payload():
    paths = (ROOT/'reports/personal-v11-training-attempt1.json',
             ROOT/'reports/publication-v11/personal-v11-training-attempt1.json')
    return next(path for path in paths if path.exists()).read_bytes()


def validate_boundary_correction_report(training):
    """Keep the original grid intact; prove the selected model's two-word fix."""
    from .personal_v11_data import load_v11_data, compatibility_rows
    from .personal_data import load_families
    from .personal_policy import NEXT_V11_POLICY, FINAL_V11_POLICY, input_boundary
    assert type(training['training_attempt']) is int and training['training_attempt'] == 2
    assert training['boundary_correction'] == CORRECTION
    parent_bytes = fitted_report_payload()
    parent = json.loads(parent_bytes)
    assert (parent['full_report']['sha256'] if 'evidence_format' in parent else sha(parent_bytes)) == FIT_REPORT_SHA256
    assert parent['artifact_sha256'] == FIT_ARTIFACT_SHA256
    winner = validate_training_candidates(parent)
    rows = load_v11_data()
    pools = dict(validation=[r for r in rows if r['split']=='validation'],
                 requirements=load_families('personal-v7-development.tsv'),
                 compatibility=compatibility_rows(rows))
    for field, pool in pools.items():
        changed = sorted(r['id'] for r in pool if
            input_boundary(r['text'],r['language'],NEXT_V11_POLICY) !=
            input_boundary(r['text'],r['language'],FINAL_V11_POLICY))
        assert changed == (CORRECTION['changed_compatibility_ids'] if field=='compatibility' else [])
    assert training['rehearsal_compatibility'] == dict(rows=785, allowed=785, lost_ids=[])
    assert parent['rehearsal_compatibility'] == dict(rows=785, allowed=783,
                                                   lost_ids=CORRECTION['changed_compatibility_ids'])
    ignored = {'artifact_sha256','training_attempt','boundary_correction','rehearsal_compatibility',
               'evidence_format','publication_limit_bytes','full_report','candidates'}
    assert set(training)-ignored == set(parent)-ignored
    for key in set(parent)-ignored:
        assert training[key] == parent[key], ('Correction changed fitted evidence',key)
    universes = {field:parent[field]['predictions'] for field in ('validation','development')}
    assert [compact_candidate(c,universes) for c in training['candidates']] == [
        compact_candidate(c,universes) for c in parent['candidates']]
    if 'evidence_format' in training:
        assert training['evidence_format'] == FORMAT and training['publication_limit_bytes'] == PUBLICATION_LIMIT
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
    for attempt in (1,2):
        path = ROOT/f'reports/personal-v11-training-attempt{attempt}.json'
        payload = path.read_bytes()
        artifact = (ROOT/f'artifacts/personal-v1/candidate-v11-attempt{attempt}.json').read_bytes()
        report = json.loads(payload)
        assert report['artifact_sha256'] == sha(artifact)
        compact = encode_publication(compact_training_report(payload,source_name=path.name))
        item = dict(attempt=attempt,artifact_sha256=sha(artifact),full_report_sha256=sha(payload),
            full_report_bytes=len(payload),compact_report_sha256=sha(compact),compact_report_bytes=len(compact),
            candidate_count=16,selected=dict(C=report['C'],form_C=report['form_C'],form_min=.8),
            rehearsal_compatibility=report['rehearsal_compatibility'])
        if attempt == 2:item['boundary_correction']=report['boundary_correction']
        for field in ('validation','development'):
            item[field]={key:value for key,value in report[field].items() if key!='predictions'}
            errors=metrics.error_ids(report[field]['predictions'])
            item[field+'_false_admission_ids'],item[field+'_false_rejection_ids']=errors
        attempts.append(item)
        outputs.extend([(ROOT/f'artifacts/personal-v1/evidence/personal-v11-training-attempt{attempt}.full.json',payload),
                        (destination/path.name,compact)])
    canonical=(ROOT/'reports/personal-v11-training.json').read_bytes()
    assert canonical == payload or canonical == compact
    assert (ROOT/'artifacts/personal-v1/candidate-v11.json').read_bytes()==artifact
    history=dict(protocol='personal-v11-training-history-v1',final_attempt=2,base_artifact_sha256=BASE_SHA256,
        final_artifact_sha256=sha(artifact),publication_limit_bytes=PUBLICATION_LIMIT,attempts=attempts,
        previous_failed_control_report_sha256={f'v{revision}':sha((ROOT/f'reports/personal-v{revision}-control.json').read_bytes())
                                              for revision in (7,8,9,10)})
    outputs.extend([(destination/'personal-v11-training.json',compact),
                    (destination/'personal-v11-training-history.json',encode_publication(history))])
    return outputs,history



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, default=ROOT/'reports/publication-v11')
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
