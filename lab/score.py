"""Scorer only. V1 one-to-one assignment and usable crop rule, extended with failure slices."""
from collections import Counter
from .range import match

def evaluate(cuts,d):
    hits=[e for e in d['player'] if e['impact'] is not None]
    true=[e['impact'] for e in hits]
    air=[e['plane'] for e in d['player'] if e['kind']=='air']
    neighbor=[e['impact'] for e in d['neighbor'] if e['impact'] is not None]
    aligned=[a for a in air if any(abs(a-b)<=15 for b in neighbor)]
    assert all(0<=l<=p<=r<d['frames'] for p,l,r in cuts)
    predicted=[c[0] for c in cuts]
    assert predicted==sorted(set(predicted))
    pairs=[(int(i),int(j)) for i,j in match(predicted,true)]
    c=Counter(sessions=1,frames=d['frames'],true=len(hits),air=len(air),neighbor=len(neighbor),
              proposals=len(cuts),matched=len(pairs),fp=len(cuts)-len(pairs),fn=len(hits)-len(pairs),
              synced=len(aligned),zero_target=int(not hits),zero_proposals=len(cuts) if not hits else 0)
    detail=[];errors=[];mapped={j:i for i,j in pairs}
    for j,e in enumerate(hits):
        p=e['impact'];mask=e['walker_occludes_player']
        groups=[d['view'],'left' if d['hand']==-1 else 'right','blocked' if mask else 'clear',
                'quiet' if e['quiet'] else 'normal']
        if 'tee' in mask:groups.append('tee_blocked')
        row=dict(truth=p,groups=groups,occluded=mask,matched=j in mapped,error=None,usable=False)
        if j in mapped:
            k=mapped[j];q,l,r=cuts[k]
            error=q-p;errors.append(abs(error))
            ok=l<=e['address'] and r>=e['finish']
            extra=(e['address']-l)+(r-e['finish'])
            usable=ok and extra<=90 and sum(l<=z<=r for z in true)==1
            c.update(complete=int(ok),within2=int(abs(error)<=2),usable=int(usable))
            row.update(pred=q,start=l,end=r,error=error,usable=usable)
        for g in groups:
            c[g]+=1;c[g+'_matched']+=int(j in mapped)
            c[g+'_usable']+=int(row['usable'])
        detail.append(row)
    fp=[]
    for i,q in enumerate(predicted):
        if any(i==k for k,_ in pairs):continue
        kinds=[]
        for key,events in [('air',air),('neighbor',neighbor),('sync',aligned)]:
            if any(abs(q-p)<=15 for p in events):
                c['fp_'+key]+=1;kinds.append(key)
        if any(abs(q-e['center'])<=15 for e in d['walks']):
            kinds.append('walker');c['fp_walker']+=1
        if not kinds:c['fp_other']+=1;kinds=['other']
        fp.append(dict(pred=q,near=kinds))
    return dict(counts=dict(c),targets=detail,false_positives=fp,abs_errors=errors)

def aggregate(records):
    import numpy as np
    c=Counter()
    for rec in records.values():c.update(rec['counts'])
    def rate(k,n):return round(k/n,6) if n else 0.
    tp=c['matched'];n=c['true'];p=c['proposals']
    errs=sum((r['abs_errors'] for r in records.values()),[])
    for key in 'complete within2 usable fp_air fp_neighbor fp_sync fp_walker fp_other zero_proposals'.split():
        c[key]+=0
    return dict(c,precision=rate(tp,p),recall=rate(tp,n),f1=rate(2*tp,n+p),usable_recall=rate(c['usable'],n),
                usable_f1=rate(2*c['usable'],n+p),tight_recall=rate(c['within2'],n),
                p90_abs_frame_error=round(float(np.percentile(errs,90)),2) if errs else None,
                fp_per_min=round(c['fp']*1800/c['frames'],4))

def selection(s,complexity):
    return (s['usable_f1'],s['tight_recall'],-s['zero_proposals'],-complexity)
