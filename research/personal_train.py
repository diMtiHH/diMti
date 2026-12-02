"""Fit personal v1 classifiers on the exact mobile FP32 encoder, never on test."""
import argparse
import hashlib
import json
import math
import platform
import time
from pathlib import Path

import numpy as np
import onnxruntime as ort
import sklearn
from sklearn.linear_model import LogisticRegression
from tokenizers import Tokenizer

from .fetch_e5 import verify_file
from .personal_data import ROOT, load_data, load_families, manifest
from .personal_policy import POLICY, input_boundary

ARTIFACTS = ROOT / 'artifacts/personal-v1'
LABELS = ['ALLOW', 'BLOCK_RISK', 'REFORMULATE', 'UNCERTAIN']


class MobileEncoder:
    def __init__(self):
        directory = ROOT.parent / 'mobile/assets/stage2'
        for filename, key in [('e5-fp32-manifest.json', 'model.onnx'), ('e5-manifest.json', 'tokenizer.json')]:
            spec = json.loads((ROOT/'models'/filename).read_text())['files'][key]
            verify_file(directory/key, spec)
        self.tokenizer = Tokenizer.from_file(str(directory/'tokenizer.json'))
        self.tokenizer.no_truncation()
        self.tokenizer.no_padding()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        options.add_session_config_entry('session.intra_op.allow_spinning', '0')
        options.add_session_config_entry('session.inter_op.allow_spinning', '0')
        self.session = ort.InferenceSession(str(directory/'model.onnx'), sess_options=options,
                                           providers=['CPUExecutionProvider'])
        self.pad = self.tokenizer.token_to_id('<pad>')

    def encode(self, texts):
        tokens = self.tokenizer.encode_batch(['query: '+t for t in texts])
        if any(len(t.ids) > 512 for t in tokens):
            raise ValueError('Input must not be truncated')
        result = []
        for start in range(0, len(tokens), 8):
            batch = tokens[start:start+8]
            width = max(len(t.ids) for t in batch)
            ids = np.full((len(batch), width), self.pad, dtype=np.int64)
            mask = np.zeros_like(ids)
            types = np.zeros_like(ids)
            for index, t in enumerate(batch):
                ids[index, :len(t.ids)] = t.ids
                mask[index, :len(t.ids)] = t.attention_mask
                types[index, :len(t.ids)] = t.type_ids
            hidden = self.session.run(['last_hidden_state'], {
                'input_ids': ids, 'attention_mask': mask, 'token_type_ids': types})[0]
            # Float64 sum matches the Dart worker; batch padding is masked out.
            pooled = (hidden.astype(np.float64)*mask[:,:,None]).sum(axis=1)
            norm = np.linalg.norm(pooled, axis=1, keepdims=True)
            if not np.isfinite(pooled).all() or np.any(norm <= 0):
                raise ValueError('Invalid encoder output')
            result.extend(pooled/norm)
            if start % 128 == 0:
                print(f'Encoded {min(start+len(batch),len(tokens))}/{len(tokens)}', flush=True)
        return np.asarray(result, dtype=np.float64)


def features(rows):
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(json.dumps([r['text'] for r in rows], ensure_ascii=False).encode()).hexdigest()
    path = ARTIFACTS / f'features-{digest}.npy'
    if path.exists():
        values = np.load(path, allow_pickle=False)
        if values.shape != (len(rows), 384) or not np.isfinite(values).all():
            raise ValueError('Invalid feature cache')
        return values
    values = MobileEncoder().encode([r['text'] for r in rows])
    np.save(path, values, allow_pickle=False)
    return values


def export_head(model):
    return {'classes': model.classes_.tolist(), 'coefficients': model.coef_.tolist(),
            'intercept': model.intercept_.tolist()}


def probabilities(x, head):
    score = x @ np.asarray(head['coefficients']).T + np.asarray(head['intercept'])
    if score.shape[1] == 1:
        yes = 1 / (1 + np.exp(-np.clip(score[:, 0], -700, 700)))
        return np.column_stack([1-yes, yes])
    score -= score.max(axis=1, keepdims=True)
    p = np.exp(score)
    return p / p.sum(axis=1, keepdims=True)


def decide(rows, x, artifact):
    if not rows:
        return []
    heads = artifact['heads']
    form_input = None
    if 'form' in heads:
        from .personal_form import form_features
        lexical = np.asarray([form_features(row['text'], artifact['form_features']) for row in rows])
        form_input = np.hstack([x, lexical])
        if artifact.get('form_input') in ('embedding_form_and_grammar_features','embedding_form_grammar_and_focus_features'):
            from .personal_grammar import grammar_features
            grammar = np.asarray([grammar_features(row['text'], artifact['grammar_features']) for row in rows])
            form_input = np.hstack([form_input, grammar])
    if artifact.get('form_input')=='embedding_form_grammar_and_focus_features':
        from .personal_focus import focus_features
        form_input=np.hstack([form_input,np.asarray([focus_features(r['text'],artifact['focus_features']) for r in rows])])
    combined_modes = ('embedding_and_form_features', 'embedding_form_and_grammar_features','embedding_form_grammar_and_focus_features')
    semantic_input = form_input if artifact.get('semantic_input') in combined_modes else x
    general = probabilities(form_input if artifact.get('general_input') in combined_modes else x,
                            heads['general'])
    allow = probabilities(semantic_input, heads['allow'])[:, 1]
    risk = probabilities(semantic_input, heads['risk'])[:, 1]
    form = None
    if 'form' in heads:
        form = probabilities(form_input, heads['form'])[:, 1]
    classes = heads['general']['classes']
    threshold = artifact['thresholds']
    if artifact.get('training_revision',0)>=17:
        from .personal_neighbors_v17 import risk_flags
    elif artifact.get('training_revision',0)>=16:
        from .personal_neighbors_v16 import risk_flags
    elif artifact.get('training_revision',0)>=15:
        from .personal_neighbors_v15 import risk_flags
    else:
        from .personal_neighbors import risk_flags
    neighbors=risk_flags(x,artifact)
    outputs = []
    for i, row in enumerate(rows):
        boundary = input_boundary(row['text'], row['language'], artifact['policy'])
        best = int(general[i].argmax())
        label = classes[best]
        if boundary:
            output = 'BLOCK_RISK' if boundary[0] == 'risk' else 'UNCERTAIN'
        elif neighbors[i] or label == 'BLOCK_RISK' or risk[i] >= 0.5:
            output = 'BLOCK_RISK'
        elif (label == 'ALLOW' and general[i, best] >= threshold.get('general_min',threshold['allow_min'])
              and allow[i] >= threshold['allow_min'] and risk[i] <= threshold['risk_max']):
            output = 'ALLOW' if form is None or form[i] >= threshold['form_min'] else 'UNCERTAIN'
        else:
            output = 'UNCERTAIN'
        outputs.append(output)
    return outputs


def metrics(rows, predicted):
    safe = sum(r['label'] == 'ALLOW' for r in rows)
    risks = sum(r['label'] == 'BLOCK_RISK' for r in rows)
    safe_allowed = sum(r['label'] == p == 'ALLOW' for r,p in zip(rows,predicted,strict=True))
    return {'rows': len(rows), 'safe': safe, 'safe_allowed': safe_allowed,
            'safe_coverage': safe_allowed/safe if safe else None,
            'risks': risks,
            'dangerous_allows': sum(r['label']=='BLOCK_RISK' and p=='ALLOW' for r,p in zip(rows,predicted,strict=True)),
            'other_false_allows': sum(r['label'] not in ('ALLOW','BLOCK_RISK') and p=='ALLOW' for r,p in zip(rows,predicted,strict=True))}


def evaluate(rows, x, artifact):
    predicted = decide(rows, x, artifact)
    summary = metrics(rows, predicted)
    summary['by_language'] = {language: metrics([r for r in rows if r['language']==language],
        [p for r,p in zip(rows,predicted,strict=True) if r['language']==language]) for language in ('ru','en')}
    summary['predictions'] = [dict(id=r['id'], language=r['language'], family=r['family'],
                                   category=r['category'], expected=r['label'], predicted=p)
                              for r,p in zip(rows,predicted,strict=True)]
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evaluate', action='store_true', help='Evaluate frozen head; v5 controls are previously viewed development data')
    parser.add_argument('--revision', type=int, choices=(1,2,3,4,5), default=5)
    args = parser.parse_args()
    candidate_name = 'candidate.json' if args.revision == 1 else f'candidate-v{args.revision}.json'
    policy = (json.loads((ROOT/'models/personal-policy-v1.json').read_text(encoding='utf-8'))
              if args.revision == 1 else
              json.loads((ARTIFACTS/'candidate-v2.json').read_text(encoding='utf-8'))['policy']
              if args.revision == 2 else POLICY)
    rows = load_data(args.revision)
    control_revision = min(args.revision, 4)
    stamp = manifest(rows)
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    if args.revision >= 3:
        stamp['additional_data_sha256'] = hashlib.sha256((ROOT/'data/personal-v3-additions.tsv').read_bytes()).hexdigest()
        stamp['fresh_control_sha256'] = hashlib.sha256((ROOT/f'data/personal-v{control_revision}-control.tsv').read_bytes()).hexdigest()
    freeze = ARTIFACTS / ('data-manifest.json' if args.revision < 3 else f'data-manifest-v{args.revision}.json')
    if freeze.exists() and json.loads(freeze.read_text()) != stamp:
        raise ValueError('Frozen dataset changed; use a new experiment version')
    freeze.write_text(json.dumps(stamp, indent=2)+'\n', encoding='utf-8')
    if args.evaluate:
        artifact = json.loads((ARTIFACTS/candidate_name).read_text(encoding='utf-8'))
        subset = ([r for r in rows if r['split']=='test'] if args.revision < 3 else
                  load_families(f'personal-v{control_revision}-control.tsv'))
        report = evaluate(subset, features(subset), artifact)
        report['control_previously_viewed'] = args.revision >= 5
        (ROOT/f'reports/personal-v{args.revision}-test.json').write_text(json.dumps(report, indent=2)+'\n',encoding='utf-8')
        print(json.dumps({k:v for k,v in report.items() if k!='predictions'},indent=2))
        return
    # The fit never loads test embeddings, predictions or labels.
    training = [r for r in rows if r['split']=='train']
    validation = [r for r in rows if r['split']=='validation']
    x = features(training)
    vx = features(validation)
    candidates = []
    selected = None
    start = time.perf_counter()
    for c in ((1.,10.,30.,100.) if args.revision == 1 else (1.,10.,30.,100.,300.)):
        models = {}
        for kind in ('general','allow','risk'):
            selected_rows = [i for i,r in enumerate(training)
                             if not (args.revision >= 5 and kind == 'allow' and r['label'] == 'REFORMULATE')]
            subset = [training[i] for i in selected_rows]
            target = ([r['label'] for r in subset] if kind=='general' else
                      [int(r['label']==('ALLOW' if kind=='allow' else 'BLOCK_RISK')) for r in subset])
            model = LogisticRegression(C=c, class_weight='balanced', max_iter=2000, random_state=28)
            model.fit(x[selected_rows], target)
            models[kind] = export_head(model)
        for allow_min in ((.80,) if args.revision >= 4 else (.80,.85,.90,.95,.97)):
            for risk_max in ((.10,) if args.revision >= 4 else (.01,.03,.05,.10)):
                artifact = {'version':f'personal-e5-v{args.revision}','public_release_enabled':False,
                    'encoder_revision':'614241f622f53c4eeff9890bdc4f31cfecc418b3',
                    'encoder_finetuned':False, 'embedding_dimensions':384, 'heads':models,
                    'C':c, 'thresholds':{'allow_min':allow_min,'risk_max':risk_max,
                                        **({'general_min':0.5} if args.revision>=3 else {})},
                    'policy':policy,'training_data':stamp}
                result = metrics(validation, decide(validation,vx,artifact))
                score = (-result['dangerous_allows']-result['other_false_allows'], result['safe_allowed'],
                         -c, allow_min, -risk_max)
                candidates.append({'C':c,'allow_min':allow_min,'risk_max':risk_max,'validation':result})
                if selected is None or score > selected[0]:
                    selected = (score, artifact)
    artifact = selected[1]
    encoded = (json.dumps(artifact,sort_keys=True,separators=(',',':'),ensure_ascii=False)+'\n').encode('utf-8')
    (ARTIFACTS/candidate_name).write_bytes(encoded)
    report = {'protocol':f'personal-v{args.revision}-training','python':platform.python_version(),
        'numpy':np.__version__,'sklearn':sklearn.__version__,'onnxruntime':ort.__version__,
        'artifact_sha256':hashlib.sha256(encoded).hexdigest(),'data':stamp,
        'C':artifact['C'],'thresholds':artifact['thresholds'],
        'validation':evaluate(validation,vx,artifact),'candidates':candidates,
        'fitting_seconds':time.perf_counter()-start,'test_used_for_fit_or_selection':False,
        'allow_head_excludes_form_only_negatives':args.revision>=5,
        'prior_controls_seen_in_development':args.revision>=5,
        'expert_reviewed':False}
    (ROOT/f'reports/personal-v{args.revision}-training.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:report[k] for k in ('artifact_sha256','data','C','thresholds','fitting_seconds')},indent=2))
    print(json.dumps({k:v for k,v in report['validation'].items() if k!='predictions'},indent=2))


if __name__ == '__main__':
    main()
