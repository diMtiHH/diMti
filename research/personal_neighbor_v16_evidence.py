"""Standard-library binding of the deny-only bank to training and actual Dart parity."""
import json
from pathlib import Path
from .personal_neighbors_v16 import decoded_rows, encode, groups_for, sha, validate_descriptor

ROOT=Path(__file__).resolve().parent

def canonical_descriptor(spec):
    return (json.dumps(spec,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n').encode()

def validate_bank_binding(artifact,training,rows,*,directory=None):
    spec=artifact['risk_neighbor_veto']
    validate_descriptor(spec)
    assert training['risk_neighbor_veto']==spec
    assert artifact['neighbor_recipe_sha256']==training['neighbor_recipe_sha256']==sha((ROOT/'personal_neighbors_v16.py').read_bytes())
    training_rows=[r for r in rows if r['split']=='train']
    groups,families=groups_for(training_rows)
    assert spec['training_rows_sha256']==sha(encode(training_rows))
    assert spec['family_keys_sha256']==sha(encode(families))
    assert spec['rows']==len(groups) and spec['families']==len(families)
    if directory is None:
        candidates=[ROOT/'artifacts/personal-v16-bank',ROOT/'models/personal-v16-bank',ROOT.parent/'mobile/assets/stage2']
        directory=next((d for d in candidates if (d/spec['parts'][0]['file']).exists()
            and sha((d/spec['parts'][0]['file']).read_bytes())==spec['parts'][0]['sha256']),None)
        assert directory is not None,'Missing bank bound to this artifact'
    records=decoded_rows(spec,[(directory/p['file']).read_bytes() for p in spec['parts']])
    ids={family:i for i,family in enumerate(families)}
    assert [(family,risk) for family,risk,_ in records]==[(ids[k[0]],k[2]) for k in sorted(groups)]
    return spec

def validate_neighbor_parity(artifact,rows):
    from .personal_data import load_families
    from .personal_v16_data import compatibility_rows
    cases=[*[r for r in rows if r['split']=='validation'],
           *load_families('personal-v7-development.tsv'),*compatibility_rows(rows)]
    payload=(ROOT/'models/personal-v16-neighbor-parity.json').read_bytes()
    report=json.loads(payload)
    assert report['protocol']=='personal-v16-full-neighbor-parity-v1' and report['passed'] is True
    assert report['cases']==len(cases)==1979
    assert 0<=report['maximum_score_error']<1e-6
    assert report['descriptor_sha256']==sha(canonical_descriptor(artifact['risk_neighbor_veto']))
    assert report['ordered_ids_sha256']==sha(encode([r['id'] for r in cases]))
    assert report['dart_recipe_sha256']==sha((ROOT.parent/'mobile/lib/risk_neighbor_veto.dart').read_bytes())
    return sha(payload)
