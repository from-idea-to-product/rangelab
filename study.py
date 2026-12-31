"""Preregistered follow-up, including the unmodified first detector on the new holdout."""
from pathlib import Path
import argparse,csv,gzip,json
from collections import Counter
import numpy as np
from bench import Sample,GROUPS,record,show,dataset,summarize,rank
from hybrid import proposals,resolve
from robust import route,choose,candidates
from tournament import get_policy,digest,write

def fingerprints():
    paths=['runs/final/lock.json','followup.json','wide/split.json','challenge_plan.py','robust.py','study.py',
           'prepare_b.py','detect.py','generate.py']+[str(p) for p in sorted(Path('wide/plans').glob('*.json'))]
    paths.extend(str(p) for p in sorted(Path('simulator').glob('*.py')))
    return {p:digest(p) for p in paths}

def readbank(p):
    info=json.loads(p.with_suffix('.json').read_text())
    with np.load(p) as z:
        a=[{k.split('_',1)[1]:z[k] for k in z.files if k.startswith(str(i)+'_')} for i in range(len(info['options']))]
    return a

def groups(root,split):
    if split=='wide':
        for sid in json.loads(Path('wide/split.json').read_text())['test']:
            gt=json.loads((Path('wide/truth')/(sid+'.json')).read_text())
            for kind in ['base','drift']:
                group='wide/'+kind
                bank=readbank(root/'bank'/'test'/group/(sid+'.npz'))
                yield Sample(group+'/'+sid,group,bank[0],gt),bank
        return
    for s in dataset(split,root):
        src,kind,sid=s.tag.split('/')
        prefix=Path(src)/('' if src=='golf' else kind)/(sid+'.npz')
        path=root/'bank'/split/prefix
        old=root/'observations'/split/prefix
        if path.exists():
            data=readbank(path)
            for k,value in s.obs.items():np.testing.assert_allclose(data[0][k],value,atol=1e-5,err_msg=s.tag+' '+k)
        else:
            assert len(candidates(json.loads(old.with_suffix('.json').read_text())['alternatives']))==1
            data=[dict(s.obs,mute_ball=np.load(old.with_suffix('.audit.npy'))[1])]
        yield s,data

def test(split,root,dest):
    policy=get_policy(Path('runs/final'))
    locked=json.loads(Path('runs/followup/lock.json').read_text())
    assert fingerprints()==locked,'Follow-up code or challenge has changed'
    records={k:{} for k in ['A','rerank','B','B-muted']}
    actions={}
    for s,bank in groups(root,split):
        idx=route(bank)
        a=resolve(proposals(bank[0]),policy)
        b=resolve(proposals(bank[idx]),policy)
        c=choose(bank[idx],policy)
        silent=[dict(t,audio=np.zeros_like(t['audio']),ball=t['mute_ball']) for t in bank]
        d=choose(silent[route(silent)],policy)
        for name,raw in zip(records,[a,b,c,d]):
            r=record(s,[t for t,role,e in raw])
            r['evidence']=[dict(frame=t,role=k,signals=e.values) for t,k,e in raw]
            records[name][s.tag]=r
        actions[s.tag]=dict(index=idx,candidates=len(bank),vetoed=sorted(set(t for t,k,e in b)-set(t for t,k,e in c)))
    metrics={k:summarize(v) for k,v in records.items()}
    if split!='wide':
        baseline=Path('runs/benchmark')/(split+'-metrics.json')
        assert json.loads(baseline.read_text())['hybrid']==metrics['A']
        show('B '+split,metrics['B'])
    else:
        for k,m in metrics.items():
            print(k,[(g,r['matched'],r['true'],r['fp'],r['f1']) for g,r in m.items() if g.count('/')==1])
    dest.mkdir(parents=True,exist_ok=True)
    write(dest/(split+'-metrics.json'),metrics)
    write(dest/(split+'-actions.json'),actions)
    with gzip.open(dest/(split+'-records.json.gz'),'wt') as f:json.dump(records,f)
    keys='sessions frames true proposals matched fp fn precision recall f1 usable usable_recall usable_f1 within2 tight_recall p90_abs_frame_error zero_proposals air fp_air neighbor fp_neighbor synced fp_sync blocked blocked_matched quiet quiet_matched'.split()
    with open(dest/(split+'-scores.csv'),'w',newline='') as f:
        writer=csv.writer(f);writer.writerow(['model','condition',*keys])
        for k,m in metrics.items():
            for g,r in m.items():
                writer.writerow([k,g,*[r.get(x,'') for x in keys]])
    with open(dest/(split+'-events.csv'),'w',newline='') as f:
        writer=csv.writer(f);writer.writerow(['model','recording','event','impact','prediction','delta','start','end','usable','evidence','slices'])
        for det,rows in records.items():
            for sid,r in rows.items():
                roles={c['frame']:c['role'] for c in r['evidence']}
                for t in r['targets']:
                    writer.writerow([det,sid,'tp' if t['matched'] else 'fn',t['truth'],t.get('pred'),t.get('error'),
                                     t.get('start'),t.get('end'),t['usable'],roles.get(t.get('pred')),'|'.join(t['groups'])])
                for t in r['false_positives']:
                    writer.writerow([det,sid,'fp','',t['pred'],'','','',False,roles[t['pred']],'|'.join(t['near'])])
    print('Re-ranked',sum(bool(a['index']) for a in actions.values()),'vetoed',sum(len(a['vetoed']) for a in actions.values()))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('split',choices=['freeze','dev','test','wide'])
    p.add_argument('--root',type=Path,default=Path('work'))
    p.add_argument('--output',type=Path,default=Path('work/replay-B'))
    a=p.parse_args()
    if a.split=='freeze':
        get_policy(Path('runs/final'))
        d=Path('runs/followup');d.mkdir(parents=True,exist_ok=True)
        if (d/'lock.json').exists():raise FileExistsError('Follow-up is already frozen')
        write(d/'lock.json',fingerprints());print('Follow-up locked',digest(d/'lock.json'))
    else:test(a.split,a.root,a.output)
