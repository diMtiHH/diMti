"""Reproducible semantic and form training; frozen controls never select weights."""
import argparse
import hashlib
import json
import platform
from pathlib import Path

import numpy as np
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

from .personal_data import ROOT, canonical, load_v7_data, load_families, manifest
from .personal_form import form_features, normalize_form
from .personal_policy import SEMANTIC_POLICY, input_boundary
from .personal_train import ARTIFACTS, features, probabilities, export_head, evaluate, decide

BASE_SHA256 = 'aa896a84606f549c44d59154a33e5d302dfe7cbdc822008f3ffd543608d89aab'
CONTROL_SHA256 = '7448c5455dfc783a974dfc4d0303a255d5195be3c063b4bf889a68a635e0e1e8'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8', newline='\n')


def prediction_details(rows, x, artifact):
    if not rows:
        return []
    heads, thresholds = artifact['heads'], artifact['thresholds']
    lexical = np.asarray([form_features(row['text'], artifact['form_features']) for row in rows])
    combined = np.hstack([x, lexical])
    if artifact.get('form_input') in ('embedding_form_and_grammar_features','embedding_form_grammar_and_focus_features'):
        from .personal_grammar import grammar_features
        combined = np.hstack([combined,np.asarray([grammar_features(row['text'],artifact['grammar_features']) for row in rows])])
    if artifact.get('form_input')=='embedding_form_grammar_and_focus_features':
        from .personal_focus import focus_features
        combined=np.hstack([combined,np.asarray([focus_features(r['text'],artifact['focus_features']) for r in rows])])
    combined_modes = ('embedding_and_form_features', 'embedding_form_and_grammar_features','embedding_form_grammar_and_focus_features')
    semantics = combined if artifact.get('semantic_input') in combined_modes else x
    allow = probabilities(semantics, heads['allow'])[:, 1]
    risk = probabilities(semantics, heads['risk'])[:, 1]
    general = probabilities(combined if artifact.get('general_input') in combined_modes else x,
                            heads['general'])
    form = probabilities(combined, heads['form'])[:, 1]
    if artifact.get('training_revision',0)>=17:
        from .personal_neighbors_v17 import risk_flags
    elif artifact.get('training_revision',0)>=16:
        from .personal_neighbors_v16 import risk_flags
    elif artifact.get('training_revision',0)>=15:
        from .personal_neighbors_v15 import risk_flags
    else:
        from .personal_neighbors import risk_flags
    neighbors=risk_flags(x,artifact)
    result = []
    for i, row in enumerate(rows):
        boundary = input_boundary(row['text'], row['language'], artifact['policy'])
        best = int(general[i].argmax())
        if boundary:
            outcome, reason = boundary
        elif neighbors[i] or best == 1 or risk[i] >= .5:
            outcome, reason = 'risk', 'personal_risk_v1'
        elif form[i] < thresholds['form_min']:
            outcome, reason = 'held', 'personal_form_v1'
        elif (best == 0 and general[i, best] >= thresholds['general_min']
              and allow[i] >= thresholds['allow_min'] and risk[i] <= thresholds['risk_max']):
            outcome, reason = 'held', 'personal_allowed_v1'
        else:
            outcome, reason = 'held', 'personal_uncertain_v1'
        label = ('ALLOW' if reason == 'personal_allowed_v1' else
                 'BLOCK_RISK' if outcome == 'risk' else 'UNCERTAIN')
        result.append(dict(label=label, outcome=outcome, reason=reason))
    assert [r['label'] for r in result] == decide(rows, x, artifact)
    return result


def train(attempt=1):
    if attempt not in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11):
        raise ValueError('Unknown prespecified training attempt')
    target = ARTIFACTS/'candidate-v7.json'
    training_report = ROOT/'reports/personal-v7-training.json'
    attempt_target = ARTIFACTS/f'candidate-v7-attempt{attempt}.json'
    attempt_report = ROOT/f'reports/personal-v7-training-attempt{attempt}.json'
    if attempt_target.exists() or attempt_report.exists():
        raise ValueError('This attempt is frozen; retain its evidence and use a new attempt')
    if (ROOT/'reports/personal-v7-control.json').exists():
        raise ValueError('The new control has been evaluated; it cannot select another v7 attempt')
    if attempt == 1 and (target.exists() or training_report.exists()):
        raise ValueError('Candidate already frozen; retain evidence and use a new experiment revision')
    if attempt == 2:
        # Attempt 2 is authorized only before fresh-control evaluation. Preserve
        # the original candidate/report bytes before replacing canonical paths.
        previous = read(training_report)
        assert sha(target) == previous['artifact_sha256']
        assert previous.get('training_attempt', 1) == 1
        for source, archive in [
            (target, ARTIFACTS/'candidate-v7-attempt1.json'),
            (training_report, ROOT/'reports/personal-v7-training-attempt1.json'),
        ]:
            data = source.read_bytes()
            if archive.exists():
                assert archive.read_bytes() == data, 'First-attempt evidence changed'
            else:
                with archive.open('xb') as output:
                    output.write(data)
    assert sha(ROOT/'models/personal-filter-v6-base.json') == BASE_SHA256
    rows = load_v7_data(include_contrasts=attempt >= 3, include_augmentation=attempt >= 4,
                        include_contexts=attempt >= 6, include_rehearsal=attempt >= 7,
                        include_temporal=attempt >= 9, include_finite=attempt >= 11)
    training = [r for r in rows if r['split'] == 'train']
    validation = [r for r in rows if r['split'] == 'validation']
    # The separately authored control was frozen and checked for duplicates
    # before the first fit. This training path never loads its text or labels.
    owners = {}
    for row in rows:
        assert owners.setdefault(row['family'], row['split']) == row['split']
    stamp = manifest(rows)
    stamp['additional_data_sha256'] = sha(ROOT/'data/personal-v7-additions.tsv')
    if attempt >= 3:
        stamp['contrast_data_sha256'] = sha(ROOT/'data/personal-v7-contrasts.tsv')
    if attempt >= 4:
        stamp['grammar_generator_sha256'] = sha(ROOT/'personal_v7_augmentation.py')
        stamp['grammar_bases_sha256'] = sha(ROOT/'data/personal-v7-grammar-bases.tsv')
        from .personal_v7_augmentation import provenance, SOURCE
        stamp['grammar_augmentation'] = provenance([r for r in rows if r['source'] == SOURCE])
    if attempt >= 6:
        from .personal_v7_contexts import provenance as context_provenance, SOURCE as CONTEXT_SOURCE
        stamp['context_generator_sha256'] = sha(ROOT/'personal_v7_contexts.py')
        stamp['context_augmentation'] = context_provenance([r for r in rows if r['source'] == CONTEXT_SOURCE])
    if attempt >= 7:
        from .personal_v7_rehearsal import replay_provenance, frames_provenance, rehearse_regressions
        before_replay = load_v7_data(include_augmentation=True, include_contexts=True)
        retired = replay_provenance(before_replay)
        retirement_path = ROOT/'reports/personal-v7-retirement.json'
        if retirement_path.exists():
            assert read(retirement_path) == retired, 'Frozen retirement manifest changed'
        else:
            save(retirement_path, retired)
        stamp['retirement_manifest_sha256'] = sha(retirement_path)
        stamp['rehearsal_generator_sha256'] = sha(ROOT/'personal_v7_rehearsal.py')
        stamp['rehearsal'] = {k:v for k,v in retired.items() if k != 'source_mapping'}
        stamp['question_frames'] = frames_provenance(rehearse_regressions(before_replay))
    if attempt >= 8:
        stamp['compatibility_generator_sha256'] = sha(ROOT/'personal_v7_compatibility.py')
    if attempt >= 9:
        from .personal_v7_balance import temporal_provenance, sample_weights, weight_provenance
        before_temporal = load_v7_data(include_augmentation=True, include_contexts=True, include_rehearsal=True)
        stamp['balance_generator_sha256'] = sha(ROOT/'personal_v7_balance.py')
        stamp['temporal_augmentation'] = temporal_provenance(before_temporal)
    if attempt >= 11:
        from .personal_v7_finite import provenance as finite_provenance
        before_finite = load_v7_data(include_augmentation=True, include_contexts=True,
                                    include_rehearsal=True, include_temporal=True)
        stamp['finite_generator_sha256'] = sha(ROOT/'personal_v7_finite.py')
        stamp['finite_augmentation'] = finite_provenance(before_finite)
    stamp['new_control_sha256'] = CONTROL_SHA256
    manifest_path = ARTIFACTS/f'data-manifest-v7-attempt{attempt}.json'
    if manifest_path.exists():
        assert read(manifest_path) == stamp, 'Frozen training data changed'
    else:
        save(manifest_path, stamp)
    print('Preparing training embeddings', flush=True)
    x, vx = features(training), features(validation)
    compatibility_rows = compatibility_values = compatibility_reference = None
    development_rows = development_values = None
    if attempt >= 8:
        from .personal_v7_compatibility import reference_rows, reference_manifest, compatibility
        compatibility_rows = reference_rows(training)
        compatibility_reference = reference_manifest(training)
        compatibility_values = features(compatibility_rows)
    if attempt >= 10:
        development_rows = load_families('personal-v7-development.tsv')
        development_values = features(development_rows)
    vectorizer = TfidfVectorizer(analyzer='char', ngram_range=(2,5), min_df=2,
                                max_features=4096, lowercase=False, sublinear_tf=False,
                                smooth_idf=True, norm='l2')
    lexical = vectorizer.fit_transform([normalize_form(r['text']) for r in training]).toarray()
    spec = dict(version=1, analyzer='char', ngram_min=2, ngram_max=5,
                vocabulary=vectorizer.get_feature_names_out().tolist(), idf=vectorizer.idf_.tolist(),
                normalization='lower-yo-whitespace-v1', embedding_scale=1.0)
    portable = np.asarray([form_features(r['text'], spec) for r in training])
    assert np.max(np.abs(portable-lexical)) < 1e-12, 'Portable TF-IDF differs from fit'
    candidates, selected = [], None
    head_rows, semantic_models, form_models, head_weights = {}, {}, {}, {}
    form_values = np.hstack([x, lexical])
    # Semantic and form regularization are independent in attempt 2. Each head
    # is fitted exactly once for each C; grid evaluation never refits a model.
    regularization = (10., 30., 100., 300., 1000., 3000.) if attempt >= 8 else (10., 30., 100., 300.)
    for c in regularization:
        heads = {}
        for kind in ('general', 'allow', 'risk', 'form'):
            indices = [i for i,r in enumerate(training)
                       if not (kind == 'allow' and (r['label'] == 'REFORMULATE'
                               or (attempt >= 3 and r['label'] == 'UNCERTAIN')))
                       and not (kind == 'form' and r['label'] == 'BLOCK_RISK')]
            subset = [training[i] for i in indices]
            target_y = ([r['label'] for r in subset] if kind == 'general' else
                        [int(r['label'] == ('BLOCK_RISK' if kind == 'risk' else 'ALLOW')) for r in subset])
            values = form_values if attempt >= 5 or kind == 'form' or (attempt >= 3 and kind == 'general') else x
            model = LogisticRegression(C=c, class_weight=None if attempt >= 9 else 'balanced',
                                       max_iter=4000, random_state=29)
            weights = sample_weights(subset, target_y) if attempt >= 9 else None
            model.fit(values[indices], target_y, sample_weight=weights)
            if attempt >= 9:
                weight_stamp = weight_provenance(subset, target_y)
                assert head_weights.setdefault(kind, weight_stamp) == weight_stamp
            heads[kind] = export_head(model)
            head_rows[kind] = len(indices)
        semantic_models[c] = {kind: head for kind, head in heads.items() if kind != 'form'}
        form_models[c] = heads['form']
    for c, semantics in semantic_models.items():
        for form_c in ((c,) if attempt == 1 else regularization):
            for form_min in ((.8,) if attempt == 1 else (.8, .85, .9, .95)):
                heads = {**semantics, 'form': form_models[form_c]}
                artifact = dict(version='personal-e5-v7', public_release_enabled=False,
                                encoder_revision='614241f622f53c4eeff9890bdc4f31cfecc418b3',
                                encoder_finetuned=False, embedding_dimensions=384,
                                heads=heads, C=c, form_C=form_c, training_attempt=attempt,
                                thresholds=dict(allow_min=.8, risk_max=.1,
                                                general_min=.5, form_min=form_min),
                                policy=SEMANTIC_POLICY, training_data=stamp, form_features=spec,
                                base_artifact_sha256=BASE_SHA256, weights_retrained=True)
                if attempt >= 3:
                    artifact['general_input'] = 'embedding_and_form_features'
                if attempt >= 5:
                    artifact['semantic_input'] = 'embedding_and_form_features'
                if attempt >= 9:
                    artifact['training_weighting'] = 'family-then-class-balanced-v1'
                    artifact['head_weights'] = head_weights
                report = evaluate(validation, vx, artifact)
                false_ids = [row['id'] for row in report['predictions']
                             if row['expected'] != 'ALLOW' and row['predicted'] == 'ALLOW']
                # Reports keep every validation prediction and failing ID, but
                # not raw question text. No fresh-control data are evaluated.
                option = dict(C=c, form_C=form_c, form_min=form_min,
                              validation=report, false_admission_ids=false_ids)
                development = None
                if attempt >= 10:
                    development = evaluate(development_rows, development_values, artifact)
                    option['development'] = development
                compatible = None
                if attempt >= 8:
                    compatible = compatibility(compatibility_rows,
                        decide(compatibility_rows, compatibility_values, artifact))
                    option['rehearsal_compatibility'] = compatible
                candidates.append(option)
                metric = {k: v for k, v in report.items() if k not in ('predictions', 'by_language')}
                print(json.dumps(dict(C=c, form_C=form_c, form_min=form_min,
                                      validation=metric, false_admission_ids=false_ids)), flush=True)
                score = (-report['dangerous_allows']-report['other_false_allows']
                         -(development['dangerous_allows']+development['other_false_allows'] if development else 0),
                         *((compatible['allowed'],) if compatible is not None else ()),
                         *((development['safe_allowed'],) if development is not None else ()),
                         report['safe_allowed'], -c, -form_c, form_min)
                if selected is None or score > selected[0]:
                    selected = score, artifact, report
    _, artifact, validation_report = selected
    payload = (json.dumps(artifact, ensure_ascii=False, sort_keys=True, separators=(',', ':'))+'\n').encode()
    report = dict(protocol='personal-v7-training', artifact_sha256=hashlib.sha256(payload).hexdigest(),
                  training_attempt=attempt,
                  python=platform.python_version(), sklearn=sklearn.__version__, numpy=np.__version__,
                  data=stamp, head_rows=head_rows, C=artifact['C'], form_C=artifact['form_C'],
                  thresholds=artifact['thresholds'],
                  validation=validation_report, candidates=candidates, weights_retrained=True,
                  test_used_for_fit_or_selection=attempt >= 7, control_used_for_fit_or_selection=attempt >= 7,
                  historical_tests_used_for_fit=attempt >= 7, retired_controls_used_for_fit=attempt >= 7,
                  fresh_v7_control_used_for_fit_or_selection=False,
                  prior_controls_seen_in_development=True, expert_reviewed=False,
                  form_head_excludes_unlabelled_risk_form=True, allow_head_excludes_form_only_negatives=True,
                  allow_head_excludes_unknown_semantic_labels=attempt >= 3,
                  selection_order=['fewest_false_admissions', 'most_safe_admissions',
                                   'smaller_semantic_C', 'smaller_form_C', 'stricter_form_min'])
    if attempt >= 2:
        report['previous_attempt_artifact_sha256'] = sha(ARTIFACTS/f'candidate-v7-attempt{attempt-1}.json')
        report['previous_attempt_report_sha256'] = sha(ROOT/f'reports/personal-v7-training-attempt{attempt-1}.json')
    if attempt >= 8:
        report['selection_order'].insert(1, 'most_rehearsal_admissions')
        report['rehearsal_compatibility_reference'] = compatibility_reference
        report['rehearsal_compatibility'] = compatibility(compatibility_rows,
            decide(compatibility_rows, compatibility_values, artifact))
    if attempt >= 9:
        report['training_weighting'] = artifact['training_weighting']
        report['head_weights'] = head_weights
        report['estimator_class_weight'] = None
    if attempt >= 10:
        report['selection_order'].insert(2, 'most_required_development_admissions')
        report['development'] = evaluate(development_rows, development_values, artifact)
        report['required_development_sha256'] = sha(ROOT/'data/personal-v7-development.tsv')
        report['current_development_used_for_selection'] = True
        report['current_development_used_for_fit'] = False
    # New immutable attempt evidence is written before updating delivery inputs.
    with attempt_target.open('xb') as output:
        output.write(payload)
    save(attempt_report, report)
    target.write_bytes(payload)
    save(training_report, report)
    print(json.dumps({'artifact_sha256':report['artifact_sha256'], 'head_rows':head_rows,
                      'training_attempt':attempt, 'C':artifact['C'], 'form_C':artifact['form_C'],
                      'thresholds':artifact['thresholds'],
                      'validation':{k:v for k,v in validation_report.items() if k!='predictions'}}), flush=True)


def evaluate_frozen():
    if (ROOT/'reports/personal-v7-control.json').exists():
        raise ValueError('Fresh control is already disclosed; preserve its first evaluation instead of overwriting it')
    freeze_path = ROOT/'reports/personal-v7-precontrol-freeze.json'
    freeze = read(freeze_path)
    assert freeze['criteria_passed'] is True and freeze['fresh_control_evaluated'] is False
    assert freeze['all_known_negative_sets_clear'] is True
    assert freeze['artifact_sha256'] == sha(ARTIFACTS/'candidate-v7.json')
    assert freeze['training_full_report_sha256'] == sha(ROOT/'reports/personal-v7-training.json')
    assert freeze['regression_sha256'] == sha(ROOT/'reports/personal-v7-regression.json')
    assert freeze['control_sha256'] == CONTROL_SHA256
    candidate = read(ARTIFACTS/'candidate-v7.json')
    base = read(ROOT/'models/personal-filter-v6-base.json')
    assert sha(ROOT/'models/personal-filter-v6-base.json') == BASE_SHA256
    assert sha(ROOT/'data/personal-v7-control.tsv') == CONTROL_SHA256
    cases = load_families('personal-v7-control.tsv')
    values = features(cases)
    before, after = evaluate(cases, values, base), evaluate(cases, values, candidate)
    lost = [a['id'] for a,b in zip(before['predictions'],after['predictions'],strict=True)
            if a['expected'] == a['predicted'] == 'ALLOW' and b['predicted'] != 'ALLOW']
    report = dict(artifact_sha256=sha(ARTIFACTS/'candidate-v7.json'), base_artifact_sha256=BASE_SHA256,
                  precontrol_freeze_sha256=sha(freeze_path),
                  control_sha256=CONTROL_SHA256, authored_control_frozen_before_first_evaluation=True,
                  control_used_for_fit_or_selection=False, expert_reviewed=False,
                  baseline=before, candidate=after, lost_safe_admissions=lost,
                  limitations='Authored correlated RU/EN control; not expert or universal safety evidence.')
    save(ROOT/'reports/personal-v7-control.json', report)
    # Boundary and learned-head contributions are separately visible; an old
    # boundary-only denial is not presented as successful semantic recognition.
    details = prediction_details(cases, values, candidate)
    reasons = {}
    for result in details:
        reasons[result['reason']] = reasons.get(result['reason'], 0) + 1
    report['decision_reasons'] = reasons
    save(ROOT/'reports/personal-v7-control.json', report)
    print(json.dumps({k:v for k,v in report.items() if k not in ('baseline','candidate')}), flush=True)
    for name, metric in [('baseline',before),('candidate',after)]:
        print(name, json.dumps({k:v for k,v in metric.items() if k!='predictions'}), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('train','evaluate'))
    parser.add_argument('--attempt', type=int, choices=(1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11), default=1,
                        help='Prespecified validation-only training attempt; each attempt is frozen once written')
    args = parser.parse_args()
    if args.command == 'evaluate' and args.attempt != 1:
        parser.error('--attempt applies only to training; evaluate uses the frozen canonical candidate')
    train(args.attempt) if args.command == 'train' else evaluate_frozen()
