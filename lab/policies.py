"""Candidate algorithms. Returned triples are (impact, start, end) in frames."""
import numpy as np
from scipy.signal import find_peaks
from scipy.ndimage import gaussian_filter1d
from .range import baseline

def cuts(indices,n,pre=63,post=48):
    return [(p,max(0,p-pre),min(n-1,p+post)) for p in sorted(set(map(int,indices))) if 0<=p<n]

def sound(obs):
    # Robust local attack relative to the median noise floor.
    hf=obs['audio'][:,2]
    return hf/(np.median(hf)+.0035)

def local_motion(obs):
    # Relative motion at the tee versus the larger body/foreground.
    low,body,near,wide=obs['motion'].T
    return gaussian_filter1d((low+.4*near)/(1+.45*wide),.86)

def bright(obs):
    # White or yellow small object. No hard-coded sprite hue or RGB value.
    rgb=obs['tap'][:,11:34,11:34]
    y=.6*rgb[...,1]+.4*rgb[...,2]
    return np.partition(y.reshape(len(y),-1),-12,axis=1)[:,-12:].mean(axis=1)

def step_signal(signal,width):
    a=np.pad(signal,(width,width),mode='edge')
    windows=np.lib.stride_tricks.sliding_window_view(a,width*2+1)
    return np.median(windows[:,:width],axis=1)-np.median(windows[:,-width:],axis=1)

def patch_change(obs,gap):
    # Robust before/after appearance. A lost ball changes a small connected area,
    # whereas a returning shaft or a walker also changes the surroundings.
    rgb=obs['tap'].astype(np.float32)
    y=.6*rgb[...,1]+.4*rgb[...,2]
    k=np.arange(len(y))
    pos=k[:,None]+np.arange(-2,3)[None,:]*2
    pre=np.median(y[np.clip(pos-gap,0,len(y)-1)],axis=1)
    post=np.median(y[np.clip(pos+gap,0,len(y)-1)],axis=1)
    d=pre-post
    core=d[:,12:33,12:33]
    mass=np.sum(np.clip((core-35)/80,0,1),axis=(1,2))
    spill=(np.abs(d)>26).sum((1,2))
    return np.minimum(mass,22)/(1+(spill/55)**2)

def suppress(indices,scores,spacing):
    kept=[]
    for i in sorted(indices,key=lambda j:-scores[j]):
        if all(abs(i-k)>=spacing for k in kept):kept.append(i)
    return sorted(kept)

def persistent_loss(obs,gap):
    b=bright(obs)
    k=np.arange(len(b))
    offsets=np.arange(gap,gap+10)
    return np.median(b[np.maximum(k[:,None]-offsets,0)],axis=1)-np.median(b[np.minimum(k[:,None]+offsets,len(b)-1)],axis=1)

def visual_loss(obs,config):
    # Motion proposes instants. Estimate the appearance of the tee on either side.
    # Score disappearance only if the surrounding background agrees across time.
    m=gaussian_filter1d(obs['motion'][:,2],.7)
    peaks=find_peaks(m,height=1.2,distance=6)[0]
    rgb=obs['tap'].astype(np.float32)
    y=.6*rgb[...,1]+.4*rgb[...,2]
    merit=np.zeros(len(y))
    for p in peaks:
        g=config['gap']
        if p<g+6 or p+g+6>=len(y):continue
        u=np.median(y[max(0,p-g-13):p-g],axis=0)
        after=config.get('after',g)
        if p+after>=len(y)-5:continue
        v=np.median(y[p+after:min(len(y),p+after+13)],axis=0)
        change=u-v
        core=change[11:34,11:34]
        # Maximize the evidence for a small bright region becoming background.
        evidence=np.clip((core-35)/75,0,1).sum()
        area=np.count_nonzero(abs(change)>24)
        merit[p]=min(evidence,25)/(1+(area/45)**2)
    return merit

def predict(obs,config):
    mode=config['mode'];n=len(obs['grid'])
    if mode=='v1':return baseline(obs['grid'])
    if mode=='audio':
        peaks=find_peaks(sound(obs),height=config['gain'],distance=18)[0]
        return cuts(peaks,n)
    if mode=='sweep':
        peaks=find_peaks(local_motion(obs),height=config['level'],distance=42)[0]
        return cuts(peaks,n)
    if mode=='paired':
        from scipy.ndimage import maximum_filter1d
        a=sound(obs)
        aligned=maximum_filter1d(local_motion(obs),7)>=config['level']
        peaks=find_peaks(np.where(aligned,a,0),height=config['gain'],distance=36)[0]
        return cuts(peaks,n)
    if mode=='depart':
        step=step_signal(bright(obs),config['width'])
        peaks=find_peaks(step,height=config['drop'],distance=36)[0]
        return cuts(peaks,n)
    if mode=='compact':
        step=patch_change(obs,config['gap'])
        peaks=find_peaks(step,height=config['threshold'],distance=40)[0]
        return cuts(peaks,n)
    if mode=='acoustic_loss':
        a=sound(obs)
        drop=persistent_loss(obs,config['gap'])
        peaks=find_peaks(a,height=config['gain'],distance=8)[0]
        kept=[t for t in peaks if drop[t]>config['drop'] and obs['motion'][max(0,t-2):t+3,2].max()>1]
        return cuts(suppress(kept,a,32),n)
    if mode=='visual':
        merit=visual_loss(obs,config)
        peaks=find_peaks(merit,height=config['threshold'],distance=36)[0]
        return cuts(peaks,n)
    if mode=='refined':
        # Never create an event from sound alone. The time anchor is optional.
        merit=visual_loss(obs,config)
        a=sound(obs)
        if config['recover']:
            # The walker can hide the ball after the strike. Require a corroborating
            # sound before a delayed comparison may introduce an extra candidate.
            from scipy.ndimage import maximum_filter1d
            late=visual_loss(obs,dict(config,after=21))
            merit=np.maximum(merit,np.where(maximum_filter1d(a,7)>=1.3,.86*late,0))
        peaks=find_peaks(merit,height=config['threshold'],distance=36)[0]
        result=[]
        for p in peaks:
            radius=config['radius']
            lo=max(0,p-radius);hi=min(n,p+radius+1)
            q=lo+int(np.argmax(a[lo:hi]))
            result.append(q if a[q]>=1.35 else p)
        return cuts(result,n)
    raise ValueError(mode)

def experiments():
    return [
      ('V1',dict(mode='v1'),0,'Frozen RangeLab 1.0 stream ridge. Test transfer from GolfDB motion grids.'),
      ('A1',dict(mode='audio',gain=6.),1,'Can a high frequency attack isolate ball contacts?'),
      ('A2',dict(mode='sweep',level=1.5),2,'Use only localized motion to reject unrelated sounds and distant activity.'),
      ('A3',dict(mode='paired',gain=5.,level=1.25),3,'A1 admits distant sounds, A2 fires on recovery. Require short-window coincidence.'),
      ('A4',dict(mode='depart',drop=21.,width=7),3,'Quiet hits and synchronized rehearsals confound A3. Test a local, persistent loss of a bright spot.'),
      ('A5',dict(mode='compact',gap=11,threshold=4.),4,'A4 confuses re-address and an occluder with departure. Suppress changes that extend beyond a small spot.'),
      ('A6',dict(mode='acoustic_loss',gain=1.3,gap=10,drop=18.),4,'Use weaker sound onsets as a time anchor and require a sustained visual disappearance across the swing.'),
      ('A7',dict(mode='visual',gap=9,threshold=4.),4,'Without a microphone, anchor compact patch changes at independent near-tee motion peaks. Avoid A5 plateaus.')]

def refine(log):
    """A final bounded feedback step. It consumes development aggregates only."""
    v=log['A7'];timing=v['matched']-v['within2']
    misses=v.get('blocked',0)-v.get('blocked_matched',0)
    config=dict(mode='refined',gap=9,
                threshold=5.5 if v['fp']>v['fn'] else 4.,
                recover=bool(misses and v['fn']>v['fp']),
                radius=8 if timing and log['A6']['tight_recall']>v['tight_recall'] else 2)
    reason=(f"A7 has {v['fp']} FP, {misses} blocked misses, {timing} imprecise matches. "
            "Gate delayed visual evidence by sound when blocked misses dominate. "
            "Let the better-timed modality refine confirmed events.")
    return ('A8',config,6,reason)
