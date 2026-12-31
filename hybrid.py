"""Candidate extraction. A policy sees per-event signals without indices or media metadata."""
from dataclasses import dataclass
import numpy as np
from scipy.signal import find_peaks
from scipy.ndimage import gaussian_filter1d,maximum_filter1d

@dataclass(frozen=True)
class Event:
    swing:int | None
    tee:int | None
    native:int | None
    values:dict

def native_edges(f):
    """Use native-aperture brightness loss. A white object must stay gone after the pass."""
    a=f['area'];y=f['highlight'];m=gaussian_filter1d(f['local'],.75)
    attack=np.zeros(len(a))
    for i in find_peaks(m,height=1.,distance=6)[0]:
        if i<15 or i+15>=len(a):continue
        pre=slice(i-15,i-4);post=slice(i+5,i+16)
        p=np.median(a[pre]);q=np.median(a[post])
        # Exclude broad lights, clothing and most camera movement.
        if 2<=p<=42 and q<.45*p:
            fall=np.median(y[pre])-np.median(y[post])
            if fall>=22:attack[i]=min(p-q,24)*min(fall/65,1)
    return attack

def repeatability(strength):
    """A ball at a fixed tee has similar apparent size on separate visits.
    Require multiple equally compact departures. Ignore transients with no visual drop."""
    values=strength[strength>0.]
    if len(values)<2:return False
    if len(values)==2:return bool(values.min()>=7 and abs(values[1]-values[0])<=.10*values.mean())
    typical=np.median(values)
    return bool(typical>=5.0 and np.percentile(np.abs(values-typical),80)<=.13*typical)

def proposals(f):
    body=f['body'];main=find_peaks(body,height=.085,distance=36)[0]
    balls=np.flatnonzero(f['ball'])
    edge=native_edges(f)
    native=find_peaks(edge,height=1.5,distance=30)[0]
    shape=maximum_filter1d(f['template'],size=7)
    sound=maximum_filter1d(f['audio'],size=9)
    anchor=f['reliability'][0]
    repeated=repeatability(f['ball'])
    groups=[dict(tee=int(i)) for i in balls]
    for key,indices in [('native',native),('swing',main)]:
        for i in indices:
            closest=min((g for g in groups if key not in g),
                key=lambda g:min(abs(i-v) for v in g.values()),default=None)
            if closest is not None and min(abs(i-v) for v in closest.values())<=12:
                closest[key]=int(i)
            else:groups.append({key:int(i)})
    out=[]
    for g in groups:
        s,t,b=(g.get(k) for k in ['swing','tee','native'])
        q=next(iter(g.values()));j=q if s is None else s
        lo=max(0,q-5);hi=q+6
        before=f['area'][max(0,q-19):max(0,q-5)]
        after=f['area'][q+6:q+20]
        fade=np.median(before)-np.median(after) if len(before) and len(after) else 0
        # Motion onset above the local background (less sensitive to handheld movement).
        noise=body[max(0,j-30):j+31]
        # Competing motion in a local three-second context reduces confidence.
        flank=np.r_[body[max(0,j-90):max(0,j-19)],body[j+20:j+91]]
        clear=body[j]-max(.0,float(flank.max())) if len(flank) else 0.
        corroborated=(sound[q]>=1.25 or repeated)
        z=dict(confirmed=int(corroborated),clarity=clear,swing=body[j] if s is not None and j>=12 and j+10<len(body) else 0.,
               shape=shape[j], prominence=body[j]-np.median(noise),
               drop=f['ball'][t] if t is not None else 0.,
               native=edge[b] if b is not None else 0.,
               attack=sound[q],focus=anchor,fade=fade,
               local=max(f['local'][lo:hi]),contrast=max(f['highlight'][lo:hi]),
               body_peak=max(body[lo:hi]),detail=max(f['drop'][lo:hi]))
        out.append(Event(s,t,b,{k:float(v) for k,v in z.items()}))
    return out

def resolve(events,decide):
    candidates=[]
    for e in events:
        role=decide(e.values)
        if role is None:continue
        if role not in ('swing','tee','native'):raise ValueError(role)
        t=getattr(e,role)
        if t is None:continue
        x=e.values
        score=(x['swing']*2+.3*x['shape'] if role=='swing' else
               .4+min(.33,x['drop']/60)+min(.3,x['native']/55)+min(.25,x['attack']/15))
        candidates.append((float(score),t,role,e))
    chosen=[]
    for _,t,role,e in sorted(candidates,key=lambda v:(-v[0],v[1])):
        if all(abs(t-k)>=36 for k,_,_ in chosen):chosen.append((t,role,e))
    return sorted(chosen,key=lambda x:x[0])

def predict(f,decide):
    return [p for p,_,_ in resolve(proposals(f),decide)]
