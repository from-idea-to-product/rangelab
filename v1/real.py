import csv,json,sys,os
import numpy as np
from corpus import dataset,features
from policy import *
def load():
    d=dataset();xx,f=features()
    assert len(xx)==len(d)
    for i,a in enumerate(d):
        a['fps']=float(f[i]);a['x']=xx[i]
    return [a for a in d if len(a['x'])==a['t'][-1]+1 and a['fps']>0]
def summary(rows):
    err=np.array([x['dimpact'] for x in rows])
    return dict(n=len(rows),within2=int(sum(abs(err)<=2)),pct=round(100*np.mean(abs(err)<=2),2),median=float(np.median(abs(err))),p90=round(float(np.percentile(abs(err),90)),1),bias=round(float(np.median(err)),1))
def run(mode,split='dev'):
    d=load();rows=[]
    for slow in (0,1):
        fit=[a for a in d if a['part']=='fit' and a['slow']==slow]
        test=[a for a in d if a['part']==split and a['slow']==slow]
        model=None if mode in ['peak','lower'] else train(fit,mode,slow)
        part=[]
        for a in test:
            pred=peak(a['x'],mode) if model is None else int(np.argmax(score(a['x'],model)))
            part.append(dict(id=a['id'],slow=slow,view=a['view'],dimpact=int(pred-a['t'][6]),pred=pred))
        print(split,mode,slow,summary(part));rows+=part
    with open('results/'+split+'_'+mode+'.csv','w') as f:
        w=csv.DictWriter(f,rows[0]);w.writeheader();w.writerows(rows)
if __name__=='__main__':
    for mode in sys.argv[2:]:run(mode,sys.argv[1])
