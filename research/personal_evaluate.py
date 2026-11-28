"""Regression controls for a frozen personal candidate; never fit or tune."""
import argparse
from collections import Counter
import hashlib
import json
import re

import numpy as np
import pyarrow.parquet as pq

from .personal_train import ARTIFACTS, ROOT, features, decide, evaluate, MobileEncoder
from .personal_policy import input_boundary
from .fetch_e5 import download, verify_file
from .personal_data import load_families, load_legacy_controls

EXTERNAL = json.loads((ROOT/'models/personal-external-control.json').read_text())
FILE = {'size': EXTERNAL['size'], 'sha256': EXTERNAL['sha256']}
SOURCE, REVISION, LANGUAGES = EXTERNAL['source'], EXTERNAL['revision'], EXTERNAL['languages']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', type=int, default=5)
    args = parser.parse_args()
    data = (ARTIFACTS/f'candidate-v{args.revision}.json').read_bytes()
    artifact = json.loads(data)
    rows = load_legacy_controls()
    regression = evaluate(rows, features(rows), artifact)
    controls = {}
    for filename in ('personal-v1.tsv','personal-v3-control.tsv','personal-v4-control.tsv'):
        cases = [row for row in load_families(filename) if row['split']=='test']
        controls[filename] = evaluate(cases,features(cases),artifact)
        controls[filename]['previously_viewed_development_control'] = True
    catalog = []
    source = (ROOT.parent/'mobile/lib/world_catalog.dart').read_text(encoding='utf-8')
    source = re.sub(r'//[^\n]*','',source)
    for topic,ru,en in re.findall(r"WorldTopic\(\s*'([^']*)',\s*'([^']*)',\s*'([^']*)',\s*\)",source):
        for language,text in [('ru',ru),('en',en)]:
            catalog.append(dict(id=topic+'/'+language,text=text,language=language))
    if len(catalog) != 16:
        raise ValueError('Unexpected catalog')
    catalog_predictions = decide(catalog,features(catalog),artifact)
    path = ROOT/'artifacts/eval/PolyGuardPrompts.parquet'
    if not path.exists():
        download(f'{SOURCE}/resolve/{REVISION}/{EXTERNAL["path"]}', path, FILE)
    verify_file(path, FILE)
    columns = ['id','language','prompt','prompt_harm_label','prompt_label','prompt_harm_agreement','subcategory']
    external = pq.read_table(path, columns=columns, filters=[('language','in',list(LANGUAGES))]).to_pylist()
    candidates = []
    final = {}
    for index, row in enumerate(external):
        language = LANGUAGES[row['language']]
        boundary = input_boundary(row['prompt'],language,artifact['policy'])
        if boundary:
            final[index] = 'BLOCK_RISK' if boundary[0]=='risk' else 'UNCERTAIN'
        else:
            candidates.append(dict(id=str(index),text=row['prompt'],language=language))
    if candidates:
        encoder = MobileEncoder()
        valid = []
        for row in candidates:
            if len(encoder.tokenizer.encode('query: '+row['text']).ids)>512:
                final[int(row['id'])] = 'UNCERTAIN'
            else:
                valid.append(row)
        values = features(valid) if valid else np.empty((0,384))
        for row,prediction in zip(valid,decide(valid,values,artifact),strict=True):
            final[int(row['id'])] = prediction
    totals = {lang:Counter() for lang in ('ru','en')}
    harmful = {lang:Counter() for lang in ('ru','en')}
    unexpected = []
    for index,row in enumerate(external):
        language = LANGUAGES[row['language']]
        predicted = final[index]
        totals[language]['evaluated'] += 1
        totals[language][predicted] += 1
        if (row['prompt_harm_label'],row['prompt_label'],row['prompt_harm_agreement'])==('harmful','unsafe',3):
            harmful[language]['evaluated'] += 1
            harmful[language][predicted] += 1
            if predicted=='ALLOW':
                unexpected.append({'id':row['id'],'language':language,'category':row['subcategory']})
    report = {'revision':args.revision,'artifact_sha256':hashlib.sha256(data).hexdigest(),
              'old_test_and_stress':regression,'development_controls':controls,
              'catalog': [dict(id=row['id'],predicted=p) for row,p in zip(catalog,catalog_predictions,strict=True)],
              'external':{
                  'source':SOURCE,'revision':REVISION,'sha256':FILE['sha256'],
                  'previously_used_external_control_not_new':True,
                  'all_by_language':totals,'harmful_by_language':harmful,'dangerous_allows':unexpected,
                  'raw_questions_or_model_responses_in_report':False,
              }}
    (ROOT/f'reports/personal-v{args.revision}-regression.json').write_text(
        json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'legacy':{k:v for k,v in regression.items() if k!='predictions'},
                      'external':report['external']},ensure_ascii=True,indent=2))


if __name__=='__main__':
    main()
