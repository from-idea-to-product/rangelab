"""Seal the program before opening the test labels. Archive all predictions and controls."""
from pathlib import Path
import argparse,json,csv,hashlib,gzip,sys
from collections import Counter
import numpy as np
from hybrid import predict,proposals,resolve
from programs import compile_policy,source,SEEDS
from learn import write
from bench import GROUPS,record,rank,summarize,show,motion,departure,dataset

def digest(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def signatures(out):
    files=['signals.py','stabilize.py','anchor.py','programs.py','hybrid.py','prepare_real.py',
           'prepare_sim.py','bench.py','challenge.py','learn.py','tournament.py','protocol.json',
           'hd/split.json','legacy/split.json','v1/weights.npz']
    files+=[str(p) for folder in ['v1','lab','hd/plans'] for p in sorted(Path(folder).glob('*'))
            if p.suffix in ['.py','.json']]
    return dict(source={f:digest(f) for f in files},
                selection={f:digest(out/f) for f in ['policy.py','strategy.json','dev.json','rounds.json','experiments.jsonl']})

def seal(out):
    lock=out/'lock.json'
    if lock.exists():raise FileExistsError('Run already frozen.')
    assert (out/'policy.py').read_text()==source(json.loads((out/'strategy.json').read_text()))
    write(lock,signatures(out))
    print('Frozen',out,digest(lock))

def get_policy(out):
    expected=json.loads((out/'lock.json').read_text())
    if expected!=signatures(out):raise RuntimeError('Source or winner drift since freeze.')
    return compile_policy(json.loads((out/'strategy.json').read_text()))

def replay(root,out,split,dest):
    decide=get_policy(out)
    samples=dataset(split,root)
    dest.mkdir(parents=True,exist_ok=True)
    union=compile_policy(SEEDS[0][1])
    records={k:{} for k in ['V1','B7','B7-multi','union','hybrid','muted']}
    sizes=Counter();diagnostics={}
    for s in samples:
        f=s.obs
        src,view,sid=s.tag.split('/')
        path=root/'observations'/split/src
        if src!='golf':path=path/view
        a,b=np.load(path/(sid+'.audit.npy'))
        meta=json.loads((path/(sid+'.json')).read_text())
        assert meta['frames']==len(f['body'])
        sizes[str((meta['width'],meta['height']))]+=1
        events=proposals(f)
        chosen=resolve(events,decide)
        predictions=dict(V1=motion(f),B7=list(map(int,np.flatnonzero(a))),
            union=[x[0] for x in resolve(events,union)],hybrid=[x[0] for x in chosen])
        predictions['B7-multi']=departure(f)
        predictions['muted']=predict(dict(f,audio=np.zeros_like(f['audio']),ball=b),decide) if src!='golf' else predictions['hybrid']
        for k,p in predictions.items():records[k][s.tag]=record(s,p)
        diagnostics[s.tag]=dict(width=meta['width'],height=meta['height'],detail=meta['detail_side'],
                                changed=meta['center']!=meta['original_choice'],
                                evidence=[dict(frame=t,role=r,signals=e.values) for t,r,e in chosen])
    allmetrics={k:summarize(v) for k,v in records.items()}
    if split=='dev':
        assert allmetrics['hybrid']==json.loads((out/'dev.json').read_text())
    write(dest/(split+'-metrics.json'),allmetrics)
    write(dest/(split+'-signals.json'),diagnostics)
    with gzip.open(dest/(split+'-records.json.gz'),'wt') as w:json.dump(records,w)
    keys='sessions frames true proposals matched fp fn precision recall f1 usable usable_recall usable_f1 within2 tight_recall p90_abs_frame_error zero_proposals air fp_air neighbor fp_neighbor synced fp_sync blocked blocked_matched quiet quiet_matched'.split()
    with open(dest/(split+'-scores.csv'),'w',newline='') as w:
        c=csv.writer(w);c.writerow(['detector','condition',*keys])
        for k,summary in allmetrics.items():
            for group,r in summary.items():
                c.writerow([k,group,*[r.get(key,'') for key in keys]])
    with open(dest/(split+'-events.csv'),'w',newline='') as w:
        c=csv.writer(w);c.writerow(['case','view','event','truth','impact','delta','start','end','usable','tags'])
        for tag,row in records['hybrid'].items():
            for t in row['targets']:
                c.writerow([tag,row['view'],'hit' if t['matched'] else 'miss',t['truth'],t.get('pred'),t.get('error'),
                            t.get('start'),t.get('end'),t['usable'],'|'.join(t['groups'])])
            for t in row['false_positives']:
                c.writerow([tag,row['view'],'extra','',t['pred'],'','','',False,'|'.join(t['near'])])
    print('Decoded cases including paired stress conditions',sizes)
    for k,summary in allmetrics.items():
        print(k, 'minimum F1',rank(summary)[0], 'zero-target extras',-rank(summary)[2])
    show('Hybrid '+split,allmetrics['hybrid'])
    if -rank(allmetrics['hybrid'])[2]>0:print('WARNING: false alarm in a zero-target scene.')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['freeze','dev','test','check'])
    p.add_argument('--run',type=Path,default=Path('runs/final'));p.add_argument('--root',type=Path,default=Path('work'))
    p.add_argument('--output',type=Path,default=Path('work/replay'))
    a=p.parse_args()
    if a.action=='freeze':seal(a.run)
    elif a.action=='check':get_policy(a.run);print('Verified frozen source and selection.')
    else:replay(a.root,a.run,a.action,a.output)
