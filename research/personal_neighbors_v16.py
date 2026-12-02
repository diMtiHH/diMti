"""Deny-only semantic neighbors, one vote per training family, portable FP16 bank."""
import base64
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import struct

DIMENSIONS=384
TOP_FAMILIES=3
MIN_SIMILARITY=.8
PART_ROWS=1024

def sha(payload):return hashlib.sha256(payload).hexdigest()

def encode(value):return (json.dumps(value,ensure_ascii=False,separators=(',',':'))+'\n').encode()

def groups_for(rows):
    groups=defaultdict(list)
    families=set()
    for i,row in enumerate(rows):
        assert row['split']=='train','Only training families can enter the bank'
        risk=row['label']=='BLOCK_RISK'
        families.add(row['family'])
        groups[(row['family'],row['language'],risk)].append(i)
    return groups,sorted(families)

def fit_bank(rows,embeddings,directory):
    import numpy as np
    assert embeddings.shape==(len(rows),DIMENSIONS) and np.isfinite(embeddings).all()
    groups,families=groups_for(rows)
    indices={name:i for i,name in enumerate(families)}
    keys=sorted(groups)
    values=np.asarray([embeddings[groups[key]].mean(axis=0) for key in keys])
    values/=np.linalg.norm(values,axis=1,keepdims=True)
    half=values.astype('<f2')
    assert np.isfinite(half).all()
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    parts=[]
    for start in range(0,len(keys),PART_ROWS):
        stop=min(start+PART_ROWS,len(keys));name=f'personal-neighbors-{len(parts)+1}.json'
        data=dict(version=1,first_row=start,rows=stop-start,dimensions=DIMENSIONS,
            family_ids=[indices[key[0]] for key in keys[start:stop]],
            risk_flags=[key[2] for key in keys[start:stop]],
            vectors_le_f16=base64.b64encode(half[start:stop].tobytes()).decode())
        payload=encode(data);target=directory/name
        if target.exists():assert target.read_bytes()==payload,'Preserve frozen bank'
        else:
            with target.open('xb') as f:f.write(payload)
        parts.append(dict(file=name,sha256=sha(payload),size=len(payload),rows=stop-start,first_row=start))
    descriptor=dict(version=1,encoding='family-means-f16-le-renorm-f32-v1',dimensions=DIMENSIONS,
        top_families=TOP_FAMILIES,minimum_similarity=MIN_SIMILARITY,rows=len(keys),
        families=len(families),parts=parts,
        training_rows_sha256=sha(encode(rows)),training_only=True,may_authorize=False,
        family_keys_sha256=sha(encode(families)))
    return descriptor

def validate_descriptor(spec):
    assert spec['version']==1 and type(spec['version']) is int
    assert spec['encoding']=='family-means-f16-le-renorm-f32-v1'
    assert spec['dimensions']==DIMENSIONS and spec['top_families']==TOP_FAMILIES
    assert spec['minimum_similarity']==MIN_SIMILARITY
    assert spec['training_only'] is True and spec['may_authorize'] is False
    assert type(spec['rows']) is int and 3<=spec['rows']<=10000
    assert type(spec['families']) is int and 3<=spec['families']<=spec['rows']
    parts=spec['parts'];assert isinstance(parts,list) and 1<=len(parts)<=10
    position=0
    for i,part in enumerate(parts,1):
        assert part['file']==f'personal-neighbors-{i}.json'
        assert part['first_row']==position and type(part['rows']) is int and 1<=part['rows']<=PART_ROWS
        assert type(part['size']) is int and 1<=part['size']<=1_100_000
        assert len(part['sha256'])==64 and all(c in '0123456789abcdef' for c in part['sha256'])
        position+=part['rows']
    assert position==spec['rows']

def decoded_rows(spec,payloads):
    """Standard-library validation; exact decode/normalization used by Dart."""
    import math
    validate_descriptor(spec)
    assert len(payloads)==len(spec['parts'])
    result=[]
    for part,payload in zip(spec['parts'],payloads,strict=True):
        assert len(payload)==part['size'] and sha(payload)==part['sha256']
        item=json.loads(payload)
        assert item['version']==1 and item['dimensions']==DIMENSIONS
        assert item['rows']==part['rows'] and item['first_row']==part['first_row']
        family_ids=item['family_ids'];assert len(family_ids)==part['rows']
        assert all(type(i) is int and 0<=i<spec['families'] for i in family_ids)
        risk_flags=item['risk_flags'];assert len(risk_flags)==part['rows']
        assert all(type(v) is bool for v in risk_flags)
        raw=base64.b64decode(item['vectors_le_f16'],validate=True)
        assert len(raw)==part['rows']*DIMENSIONS*2
        values=struct.unpack('<'+'e'*(part['rows']*DIMENSIONS),raw)
        for i,family in enumerate(family_ids):
            vector=values[i*DIMENSIONS:(i+1)*DIMENSIONS]
            norm=math.sqrt(sum(v*v for v in vector))
            assert .99<=norm<=1.01 and all(math.isfinite(v) for v in vector)
            vector=struct.unpack('<'+'f'*DIMENSIONS,struct.pack('<'+'f'*DIMENSIONS,*(v/norm for v in vector)))
            result.append((family,risk_flags[i],vector))
    assert {family for family,_,_ in result}==set(range(spec['families']))
    return result

class NeighborVeto:
    def __init__(self,spec,payloads):
        import numpy as np
        records=decoded_rows(spec,payloads)
        self.spec=spec
        self.family_ids=np.asarray([r[0] for r in records])
        self.risk_flags=np.asarray([r[1] for r in records])
        self.matrix=np.asarray([r[2] for r in records],dtype=np.float64)

    def inspect(self,embedding):
        import numpy as np
        value=np.asarray(embedding,dtype=np.float64)
        if value.shape!=(DIMENSIONS,) or not np.isfinite(value).all() or abs(float(value@value)-1)>.0001:
            raise ValueError('Expected normalized complete-question embedding')
        scores=self.matrix@value
        maxima=np.full(self.spec['families'],-np.inf)
        np.maximum.at(maxima,self.family_ids,scores)
        family_risk=np.zeros(self.spec['families'],dtype=np.bool_)
        tied_risk=(scores==maxima[self.family_ids]) & self.risk_flags
        family_risk[self.family_ids[tied_risk]]=True
        order=sorted(range(len(maxima)),key=lambda i:(-maxima[i],i))[:TOP_FAMILIES]
        held=all(family_risk[i] and maxima[i]>=MIN_SIMILARITY for i in order)
        return dict(risk=held,families=order,similarities=[float(maxima[i]) for i in order])

    @classmethod
    def open(cls,spec,directory):
        validate_descriptor(spec)
        return cls(spec,[(Path(directory)/part['file']).read_bytes() for part in spec['parts']])


_BANKS={}
_DECISIONS={}

def risk_flags(embeddings,artifact):
    """Offline evaluation cache. The mobile implementation does not cache queries."""
    import numpy as np
    spec=artifact.get('risk_neighbor_veto')
    if spec is None:return [False]*len(embeddings)
    identity=sha(encode(spec))
    values=np.asarray(embeddings,dtype=np.float64)
    key=(identity,sha(values.tobytes()))
    if key in _DECISIONS:return _DECISIONS[key]
    if identity not in _BANKS:
        root=Path(__file__).resolve().parent
        locations=[root/'artifacts/personal-v16-bank',root.parent/'mobile/assets/stage2']
        directory=next((p for p in locations if (p/spec['parts'][0]['file']).exists()
            and sha((p/spec['parts'][0]['file']).read_bytes())==spec['parts'][0]['sha256']),None)
        if directory is None:raise ValueError('Missing verified semantic neighbor bank')
        _BANKS[identity]=NeighborVeto.open(spec,directory)
    results=[_BANKS[identity].inspect(row)['risk'] for row in values]
    if len(_DECISIONS)>=32:_DECISIONS.pop(next(iter(_DECISIONS)))
    _DECISIONS[key]=results
    return results
