"""Follow-up study, built on the frozen first experiment.
Compare physically plausible foreground points on the same two reads of the source.
"""
from pathlib import Path
import numpy as np
import cv2
from signals import (decoder,canvas,Register,MultiLocator,warp,grid_motion,local_aperture,
                     audio_envelope,stream,ridge,departure)
from hybrid import proposals,resolve,repeatability

def candidates(alternatives):
    # Retain near-ties in the foreground, avoiding a jump towards the far bay.
    options=sorted(alternatives,key=lambda r:-r[2])
    if not options:return [(None,0.,0.)]
    point,_,rank=options[0]
    return [options[0]]+[q for q in options[1:] if q[0][1]>point[1] and q[2]>=.35*rank][:2]

def score_track(f):
    ball=f['ball']
    positions=np.flatnonzero(ball)
    paired=sum(np.max(f['audio'][max(0,p-4):p+5])>=1.25 for p in positions)
    return max(int(paired),len(positions) if repeatability(ball) else 0)

def route(tracks):
    # One incidental impact should not attract the detector to a new location.
    scores=[score_track(t) for t in tracks]
    if scores[0]>=2 or max(scores)<2:return 0
    return int(np.argmax(scores))

def collect(movie,alter=None,silent=False,bank=None):
    reg=Register();locator=MultiLocator();matrices=[];support=[];grid=[];prev=None
    for i,im in enumerate(decoder(movie,alter)):
        h,w=im.shape[:2]
        gray=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
        grid.append(grid_motion(gray,prev));prev=gray
        thumb,inv=canvas(im)
        M,n=reg.update(thumb);matrices.append(M);support.append(n)
        if i%7==0:locator.add(warp(thumb,M))
    n=len(grid)
    if n<2:raise ValueError('Need at least two frames')
    locator.finish()
    options=candidates(locator.alternatives)
    audio=np.zeros(n,np.float32) if silent else audio_envelope(movie,n,30)[:,2]
    audio=audio/(np.median(audio)+.0035)
    g=np.asarray(grid);x=g[:,None,:,:]
    with np.load(Path(__file__).resolve().parent/'v1'/'weights.npz') as weights:
        template=stream.score(x,('template',0,weights['template']))
    shared=dict(body=stream.score(x,ridge),template=template,audio=audio,
        activity=g.mean(axis=(1,2)),core=g[:,2:6,2:6].mean(axis=(1,2)),peripheral=g[:,:2,:].mean(axis=(1,2)))
    density=min(3,max(1,int(round(inv[0,0]))))
    tracks=[];points=[];prev=[];images=[]
    for center,strength,_ in options:
        tracks.append(dict(shared,local=np.zeros(n),area=np.zeros(n),highlight=np.zeros(n),
                           reliability=np.full(n,strength),ball=np.zeros(n),drop=np.zeros(n)))
        points.append(np.full((n,2),-1,np.float32))
        prev.append(None);images.append(np.empty((n,45,45),np.float32))
    if options[0][0] is not None:
        for i,frame in enumerate(decoder(movie,alter)):
            T=inv@np.vstack([matrices[i],np.float32([0,0,1])])
            for j,(center,_,_) in enumerate(options):
                f=tracks[j];points[j][i]=T[:,:2]@center+T[:,2]
                patch,f['area'][i],f['highlight'][i]=local_aperture(frame,T,center,density)
                lum=cv2.cvtColor(patch[5:46,1:61],cv2.COLOR_BGR2GRAY)
                if prev[j] is not None:f['local'][i]=cv2.mean(cv2.absdiff(lum,prev[j]))[0]
                prev[j]=lum
                px=patch[9:54,9:54].astype(np.float32)
                images[j][i]=.6*px[...,1]+.4*px[...,2]
        if i+1!=n:raise RuntimeError('Inconsistent video decoding')
        for j,f in enumerate(tracks):
            obs=dict(local=f['local'],luma=images[j])
            f['ball'],f['drop']=departure(obs,audio)
            if bank is not None:
                f['mute_ball']=departure(obs,np.zeros(n))[0] if np.any(audio) else f['ball']
    elif bank is not None:tracks[0]['mute_ball']=np.zeros(n)
    if bank is not None:bank.extend(tracks)
    idx=route(tracks)
    info=dict(frames=n,width=w,height=h,center=options[idx][0],detail_side=32*density,
        track_index=idx,options=options,confirmations=[score_track(t) for t in tracks],
        median_tracks=float(np.median(support)),lost=int(support.count(0)-1))
    return tracks[idx],info,points[idx]

def still_on_tee(f,t):
    """Veto only strong evidence of a persistent object before and after a motion-only event."""
    if t<22 or t+22>=len(f['area']) or f['reliability'][t]<.020:return False
    left=slice(t-22,t-8);right=slice(t+9,t+23)
    before,after=[f['area'][a] for a in [left,right]]
    a,b=map(np.median,(before,after))
    p,q=[np.median(f['highlight'][z]) for z in [left,right]]
    return bool(5<=a<=40 and abs(a-b)<=max(1,.12*a) and min(p,q)>=175 and abs(p-q)<=8 and
                all(np.percentile(abs(w-np.median(w)),75)<2.5 for w in [before,after]))

def choose(f,decide):
    return [(p,k,e) for p,k,e in resolve(proposals(f),decide)
            if k!='swing' or e.values['drop']>=4 or not still_on_tee(f,p)]
