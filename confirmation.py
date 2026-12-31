"""Final C study. The scorer and initial selection remain sealed."""
import json,gzip,csv,argparse,concurrent.futures
from pathlib import Path
import numpy as np
from bench import Sample,record,summarize,show
from study import fingerprints,groups,readbank
from tournament import get_policy,digest,write
from robust import choose,route
from occupancy import supplement
from prepare_b import save
import challenge

OUT=Path('runs/confirmation')
def signature():
    paths=['runs/followup/lock.json','confirm_protocol.json','confirmation.py','confirm_plan.py',
           'occupancy.py','rangelab.py','confirm/split.json']+[str(p) for p in sorted(Path('confirm/plans').glob('*.json'))]
    return {p:digest(p) for p in paths}
def check():
    assert json.loads(Path('runs/followup/lock.json').read_text())==fingerprints()
    assert signature()==json.loads((OUT/'lock.json').read_text())
    return get_policy(Path('runs/final'))

def decode(job):
    root,sid,i,kind=job
    dst=root/'bank/test/confirm'/kind/(sid+'.npz')
    if dst.is_file():return
    movie=Path('confirm/media')/(sid+'.mp4')
    import cv2
    cap=cv2.VideoCapture(str(movie));w,h,n=[int(cap.get(k)) for k in [3,4,7]];cap.release()
    assert (w,h,n)==(1920,1080,390)
    trace=challenge.settings(280+i,True,n)[1]
    trace[:,:2]*=min(w/576,h/360)
    transform=None if kind=='base' else lambda img,t:challenge.apply(img,'drift',t,trace)
    save(movie,transform,dst)

def inputs(root,phase):
    if phase!='confirm':yield from groups(root,phase);return
    ids=json.loads(Path('confirm/split.json').read_text())['test']
    for sid in ids:
        label=json.loads((Path('confirm/truth')/(sid+'.json')).read_text())
        for kind in ['base','drift']:
            g='confirm/'+kind
            bank=readbank(root/'bank'/'test'/g/(sid+'.npz'))
            yield Sample(g+'/'+sid,g,bank[0],label),bank

def evaluate(root,phase,dest):
    policy=check()
    data={k:{} for k in ['B','C','B-muted','C-muted']}
    for s,bank in inputs(root,phase):
        for muted in [False,True]:
            suffix='-muted' if muted else ''
            options=[dict(t,audio=np.zeros_like(t['audio']),ball=t['mute_ball']) for t in bank] if muted else bank
            f=options[route(options)]
            base=choose(f,policy)
            for model,case in [('B',base),('C',supplement(f,base))]:
                row=record(s,[a for a,_,_ in case])
                row['evidence']=[dict(frame=a,role=k,signals=e.values) for a,k,e in case]
                data[model+suffix][s.tag]=row
    metrics={k:summarize(v) for k,v in data.items()}
    if phase!='confirm':
        original=json.loads((Path('runs/followup')/(phase+'-metrics.json')).read_text())
        assert original['B']==metrics['B'] and original['B-muted']==metrics['B-muted']
    dest.mkdir(parents=True,exist_ok=True)
    write(dest/(phase+'-metrics.json'),metrics)
    with gzip.open(dest/(phase+'-records.json.gz'),'wt') as f:json.dump(data,f)
    keys='sessions frames true proposals matched fp fn precision recall f1 usable usable_recall usable_f1 within2 tight_recall p90_abs_frame_error zero_proposals air fp_air neighbor fp_neighbor synced fp_sync blocked blocked_matched quiet quiet_matched'.split()
    with open(dest/(phase+'-scores.csv'),'w',newline='') as f:
        w=csv.writer(f);w.writerow(['model','group',*keys])
        for model,m in metrics.items():
            for g,r in m.items():w.writerow([model,g,*[r.get(k,'') for k in keys]])
    with open(dest/(phase+'-events.csv'),'w',newline='') as f:
        w=csv.writer(f);w.writerow(['model','case','event','impact','predicted','delta','start','end','usable','role','tags'])
        for model,rows in data.items():
            for tag,r in rows.items():
                cues={e['frame']:e['role'] for e in r['evidence']}
                for t in r['targets']:
                    w.writerow([model,tag,'tp' if t['matched'] else 'fn',t['truth'],t.get('pred'),t.get('error'),
                                t.get('start'),t.get('end'),t['usable'],cues.get(t.get('pred')),'|'.join(t['groups'])])
                for t in r['false_positives']:
                    w.writerow([model,tag,'fp','',t['pred'],'','','',False,cues[t['pred']],'|'.join(t['near'])])
    for k,m in metrics.items():
        print(phase,k,[(g,z['matched'],z['true'],z['fp'],z['f1']) for g,z in m.items()
                     if g.count('/')==1 and g not in ['golf/face','golf/line','golf/other']])
    if phase=='confirm':
        for model in ['B','C']:
            v=[metrics[k]['confirm/'+kind]['f1'] for k,kind in [(model,'base'),(model,'drift'),(model+'-muted','base')]]
            print(model,'minimum on locked confirmation',min(v))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('phase',choices=['freeze','decode','dev','test','wide','confirm'])
    p.add_argument('--root',type=Path,default=Path('work'));p.add_argument('--output',type=Path,default=Path('work/replay-C'))
    p.add_argument('--jobs',type=int,default=3)
    a=p.parse_args()
    if a.phase=='freeze':
        OUT.mkdir(parents=True,exist_ok=True)
        if (OUT/'lock.json').exists():raise FileExistsError('Already sealed')
        write(OUT/'lock.json',signature());check();print('Sealed',digest(OUT/'lock.json'))
    elif a.phase=='decode':
        check();ids=json.loads(Path('confirm/split.json').read_text())['test']
        with concurrent.futures.ProcessPoolExecutor(a.jobs) as pool:
            list(pool.map(decode,[(a.root,sid,i,k) for i,sid in enumerate(ids) for k in ['base','drift']]))
    else:evaluate(a.root,a.phase,a.output)
