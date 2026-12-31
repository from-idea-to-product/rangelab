"""Frozen RangeLab evaluation. The program is called with sensory arrays only."""
from pathlib import Path
from collections import defaultdict
from dataclasses import dataclass
import numpy as np
import json
from lab.score import aggregate, evaluate
from lab.policies import cuts
from scipy.signal import find_peaks

ROOT=Path(__file__).resolve().parent
GROUPS=json.loads((ROOT/'protocol.json').read_text())['primary_groups']

@dataclass
class Sample:
    tag:str
    group:str
    obs:dict
    label:dict

def lift(d):
    if 'player' in d:return d
    hits=[dict(impact=i,plane=i,kind='strike',address=l,finish=r,quiet=False,walker_occludes_player=[])
          for i,l,r in zip(d['impact'],d['address'],d['finish'],strict=True)]
    return dict(player=hits,frames=d['n'],view=d['view'],hand=1,neighbor=[],walks=[],source_group=d['group'])

def dataset(split='dev',root=Path('work'),strict=True):
    samples=[]
    for p in sorted((root/'observations'/split).rglob('*.npz')):
        src,*suffix=p.relative_to(root/'observations'/split).parts
        gt=root/'labels'/split/src/(p.stem+'.json')
        if not gt.is_file() and not strict:continue
        d=lift(json.loads(gt.read_text()))
        with np.load(p,allow_pickle=False) as z:
            obs={k:z[k] for k in z.files}
            for v in obs.values():
                assert len(v)==d['frames'] and np.isfinite(v).all()
                v.setflags(write=False)
        group=src+'/'+(suffix[0] if src!='golf' else d['view'])
        samples.append(Sample(group+'/'+p.stem,group,obs,d))
    if strict:
        ids={s.tag for s in samples}
        assert len(ids)==len(samples)
        for src in ['legacy','hd']:
            manifest=json.loads((ROOT/src/'split.json').read_text())
            assert not set(manifest['dev'])&set(manifest['test'])
            for kind in ['base','drift']:
                assert {s.tag.split('/')[-1] for s in samples if s.group==src+'/'+kind}==set(manifest[split])
        assert sum(s.group.startswith('golf/') for s in samples)=={'dev':246,'test':206}[split]
        assert {s.group for s in samples}==set(GROUPS)
    return samples

def motion(f):
    return list(map(int,find_peaks(f['body'],height=.18,distance=60)[0]))
def departure(f):
    return list(map(int,np.flatnonzero(f['ball'])))
def record(s,pred):
    windows=cuts(pred,len(s.obs['body']))
    assert len(windows)==len(pred)
    row=evaluate(windows,s.label)
    if s.group.startswith('golf/'):
        # Handedness, occlusion and acoustic conditions are not labeled by this adapter.
        for k in list(row['counts']):
            if k.startswith(('right','clear','normal')):del row['counts'][k]
        for hit in row['targets']:hit['groups']=[s.label['view']]
    row.update(windows=windows,group=s.group,view=s.label['view'])
    return row

def summarize(records):
    buckets=defaultdict(dict)
    for tag,row in records.items():
        group=row['group'];src=group.split('/')[0]
        buckets[group][tag]=row
        if src=='golf':buckets['golf/all'][tag]=row
        else:buckets[group+'/'+row['view']][tag]=row
    return {key:aggregate(rows) for key,rows in sorted(buckets.items())}

def rank(summary,size=0):
    main=[summary[g] for g in GROUPS]
    return (min(r['f1'] for r in main),min(r['usable_f1'] for r in main),
            -sum(r['zero_proposals'] for r in main),
            *[round(sum(r[k] for r in main)/len(main),8) for k in ('f1','usable_f1','tight_recall')],-size)

def run(samples,detector):
    results={s.tag:record(s,detector(s.obs)) for s in samples}
    return summarize(results),results

def show(name,summary):
    print(name)
    for group in ['golf/all']+GROUPS:
        if group not in summary:continue
        r=summary[group]
        print('%-16s  %3d/%3d  FP=%3d  F1=%.4f   cut=%3d  tight=%3d  neg=%d'%(group,r['matched'],r['true'],r['fp'],r['f1'],r['usable'],r['within2'],r['zero_proposals']))
if __name__=='__main__':
    samples=dataset(strict=False)
    for name,fn in [('motion',motion),('departure',departure)]:
        show(name,run(samples,fn)[0])
