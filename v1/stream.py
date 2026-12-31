"""Semi-synthetic timeline: real natural-speed GolfDB motion grids concatenated.
No sound, ball or tracking features. Output indices are zero-based.
"""
from corpus import *
from real import load
from policy import *
from scipy.signal import find_peaks
from scipy.optimize import linear_sum_assignment
import json,csv,sys
def detect(x,model,threshold,pre,post):
    if isinstance(model,dict):
        y=score(x,model["ridge"])
        sim=score(x,model["template"])
        from scipy.ndimage import maximum_filter1d
        # Allow locally weak peaks if their time profile is consistent.
        support=maximum_filter1d(sim,5)
        ok=(y>=threshold)|((y>=.12)&(support>=.67))
        peaks=find_peaks(np.where(ok,y,-1),height=.12,distance=60)[0]
    else:
        y=score(x,model)
        peaks=find_peaks(y,height=threshold,distance=60)[0]
    return [(int(p),max(0,int(p)-pre),min(len(x)-1,int(p)+post)) for p in peaks]
def match(peaks,truth,radius=15):
    if not len(peaks) or not len(truth):return []
    cost=np.abs(np.subtract.outer(peaks,truth))
    ii,jj=linear_sum_assignment(np.where(cost<=radius,cost,10**8))
    return [(i,j) for i,j in zip(ii,jj) if cost[i,j]<=radius]
def sequences(d,split):
    clips=[a for a in d if a['part']==split and not a['slow']]
    rng=np.random.default_rng(736);rng.shuffle(clips)
    for i in range(0,len(clips),10):
        batch=clips[i:i+10];t=[];chunks=[];start=0
        for a in batch:
            t.append(a['t']+start);chunks.append(a['x']);start+=len(a['x'])
        yield i//10,np.concatenate(chunks),np.array(t),[a['id'] for a in batch]
def bench(d,split,model,threshold,pre,post,log=None):
    c=Counter(dict(sessions=0,true=0,proposals=0,matched=0,within2=0,complete=0,usable=0));loss=[];records=[]
    for sid,x,t,ids in sequences(d,split):
        cand=detect(x,model,threshold,pre,post)
        pairs=match([p[0] for p in cand],t[:,6])
        c.update(sessions=1,true=len(t),proposals=len(cand),matched=len(pairs))
        for i,j in pairs:
            p,l,r=cand[i];s,im,e=t[j,[1,6,8]]
            ok=l<=s and e<=r
            extra=(s-l)+(r-e)
            good=ok and extra<=90 and sum((t[:,6]>=l)&(t[:,6]<=r))==1
            c.update(within2=int(abs(im-p)<=2),complete=int(ok),usable=int(good))
        records.append(dict(sid=sid,source_ids=ids,cuts=cand,truth=t[:,[1,6,8]].tolist(),matched=np.asarray(pairs).tolist()))
    if log:Path(log).write_text(json.dumps(records))
    return dict(c,precision=round(c['matched']/max(c['proposals'],1),4),recall=round(c['matched']/c['true'],4),usable_rate=round(c['usable']/c['true'],4))
def models(d):
    fit=[a for a in d if not a["slow"] and a["part"]=="fit"]
    return {k:train(fit,k,0) for k in ("ridge","template")}
if __name__=="__main__":
    d=load();m=models(d)
    for kind,levels in [("ridge",[.14,.16,.17,.18,.19,.22,.30,.38,.46]),("hybrid",[.18,.20,.22,.24])]:
        for threshold in levels:
            print(kind,threshold,bench(d,"dev",m if kind=="hybrid" else m["ridge"],threshold,63,48))
