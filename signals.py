"""One observation pipeline for a recording of any size. No event labels or dataset tags."""
from pathlib import Path
import json,tempfile,subprocess,contextlib,math
import cv2,numpy as np
from scipy.signal import find_peaks
from scipy.ndimage import gaussian_filter1d,maximum_filter1d
from lab.observe import audio_envelope
from lab.range import ridge,stream
from stabilize import Register,warp
from anchor import MultiLocator

cv2.setNumThreads(1)
WIDTH,HEIGHT=576,360

def decoder(movie,alter=None):
    cap=cv2.VideoCapture(str(movie),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,1])
    try:
        if not cap.isOpened():raise ValueError(f'Cannot read {movie}')
        if abs(cap.get(cv2.CAP_PROP_FPS)-30)>.20:raise ValueError('Expected playback at about 30 fps. Use the CLI for other frame rates.')
        t=0
        while True:
            ok,frame=cap.read()
            if not ok:break
            if alter is not None:frame=alter(frame,t)
            yield frame
            t+=1
    finally:cap.release()

def canvas(img):
    h,w=img.shape[:2]
    scale=min(WIDTH/w,HEIGHT/h)
    rw,rh=round(scale*w),round(scale*h)
    l,t=(WIDTH-rw)//2,(HEIGHT-rh)//2
    thumb=cv2.resize(img,(rw,rh),interpolation=cv2.INTER_AREA if scale<1 else cv2.INTER_LINEAR)
    thumb=cv2.copyMakeBorder(thumb,t,HEIGHT-rh-t,l,WIDTH-rw-l,cv2.BORDER_CONSTANT)
    # Mapping from thumbnail pixel centers to sensor pixels, including letterboxing.
    inv=np.float32([[w/rw,0,(.5-l)*w/rw-.5],[0,h/rh,(.5-t)*h/rh-.5]])
    return thumb,inv

def grid_motion(gray,old):
    diff=cv2.absdiff(gray,gray if old is None else old)
    return cv2.resize(diff,(8,8),interpolation=cv2.INTER_AREA)

def local_aperture(img,T,center,density):
    """Resample from the original decoded pixels. 96x96 gives a 32-unit field
    at up to 3x sampling. The 63-unit motion view is independent of this detail crop."""
    R=T.copy()
    R[:,2]+=R[:,:2]@(np.float32(center)-31)
    motion=cv2.warpAffine(img,R,(63,63),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REPLICATE)
    r=16*density
    F=T.copy();F[:,:2]/=density
    F[:,2]+=T[:,:2]@np.float32(center)-F[:,:2]@np.float32([r,r])
    detail=cv2.warpAffine(img,F,(2*r,2*r),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REPLICATE)
    y=cv2.transform(detail,np.float32([[0,.6,.4]]))
    # Preserve high-frequency highlight area and contrast at native sampling.
    a=y[r-7*density:r+7*density,r-7*density:r+7*density]
    bright=np.count_nonzero(a>163)/(density*density)
    keep=max(1,10*density**2)
    top=np.partition(a.ravel(),-keep)[-keep:].mean()
    return motion,bright,top

def departure(obs,audio):
    """RangeLab 3.0 B7 branch. The windows are centered on near-tee activity."""
    y=obs['luma'];m=gaussian_filter1d(obs['local'],.7);s=audio
    merit=np.zeros(len(m));raw=np.zeros(len(m))
    for t in find_peaks(m,height=1.2,distance=6)[0]:
        if t<14 or t+14>=len(m):continue
        peak=s[t-3:t+4].max()
        pre=np.median(y[max(0,t-22):t-9],axis=0)
        post=np.median(y[t+9:t+22],axis=0)
        def margin(before,after):
            diff=before-after;obj=diff[13:32,13:32]
            evidence=np.clip((obj-35)/75,0,1).sum()
            extent=np.count_nonzero(np.abs(diff)>24)
            return min(evidence,25)/(1+(extent/45)**2)
        raw[t]=margin(pre,post)
        if peak<1.2 and m[t]<2.25:continue
        merit[t]=raw[t]
        if peak>=1.25 and t+26<len(m):
            early=np.median(y[t-11:t-3],axis=0)
            late=np.median(y[t+21:t+34],axis=0)
            merit[t]=max(merit[t],.95*margin(early,post),.97*margin(pre,late))
    result=np.zeros_like(m)
    for t in find_peaks(merit,height=4.,distance=36)[0]:
        lo=max(0,t-6);hi=min(len(s),t+7)
        q=lo+int(s[lo:hi].argmax())
        result[q if s[q]>=1.35 else t]=merit[t]
    return result,raw

def collect(movie,alter=None,silent=False,audit=None):
    """Two passes. Registration and candidate location are estimated from visible pixels alone."""
    reg=Register();locator=MultiLocator();matrices=[];support=[];grid=[];prev=None;inv=None
    for i,im in enumerate(decoder(movie,alter)):
        h,w=im.shape[:2]
        gray=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
        grid.append(grid_motion(gray,prev));prev=gray
        thumb,inv=canvas(im)
        M,n=reg.update(thumb);matrices.append(M);support.append(n)
        if i%7==0:locator.add(warp(thumb,M))
    n=len(grid)
    if n<2:raise ValueError('Need at least two frames')
    center,strength=locator.finish()
    first=locator.alternatives[0][0] if locator.alternatives else None
    other=audit is not None and first!=center
    if other:aux=np.empty((n,45,45),np.float32);old=None;motion=np.zeros(n)
    audio=np.zeros(n,np.float32) if silent else audio_envelope(movie,n,30)[:,2]
    audio=audio/(np.median(audio)+.0035)
    g=np.asarray(grid)
    # Only v[:,0] (absolute changes) enters the frozen V1 ridge and template model.
    x=g[:,None,:,:]
    body=stream.score(x,ridge)
    with np.load(Path(__file__).resolve().parent/'v1'/'weights.npz') as weights:
        template=stream.score(x,('template',0,weights['template']))
    detail_density=min(3,max(1,int(round(inv[0,0]))))
    xy=np.full((n,2),-1,np.float32)
    local=np.zeros(n,float);area=np.zeros(n);highlight=np.zeros(n)
    b7=np.zeros(n);departure_score=np.zeros(n)
    if center is not None:
        luma=np.empty((n,45,45),np.float32)
        prev=None
        for i,frame in enumerate(decoder(movie,alter)):
            T=inv@np.vstack([matrices[i],np.float32([0,0,1])])
            xy[i]=T[:,:2]@center+T[:,2]
            patch,area[i],highlight[i]=local_aperture(frame,T,center,detail_density)
            lum=cv2.cvtColor(patch[5:46,1:61],cv2.COLOR_BGR2GRAY)
            if prev is not None:local[i]=cv2.mean(cv2.absdiff(lum,prev))[0]
            prev=lum
            px=patch[9:54,9:54].astype(np.float32)
            luma[i]=.6*px[...,1]+.4*px[...,2]
            if other:
                patch,_,_=local_aperture(frame,T,first,1)
                gray=cv2.cvtColor(patch[5:46,1:61],cv2.COLOR_BGR2GRAY)
                if old is not None:motion[i]=cv2.mean(cv2.absdiff(gray,old))[0]
                old=gray
                px=patch[9:54,9:54].astype(np.float32)
                aux[i]=.6*px[...,1]+.4*px[...,2]
        if i+1!=n:raise RuntimeError('Inconsistent video decoding')
        b7,departure_score=departure(dict(local=local,luma=luma),audio)
    if audit is not None:
        audit['original']=departure(dict(local=motion,luma=aux),audio)[0] if other else b7
        audit['muted']=departure(dict(local=local,luma=luma),np.zeros(n))[0] if center is not None and np.any(audio) else b7
    features=dict(body=body,template=template,audio=audio,ball=b7,drop=departure_score,local=local,
        area=area,highlight=highlight,activity=g.mean(axis=(1,2)),core=g[:,2:6,2:6].mean(axis=(1,2)),
        peripheral=g[:,:2,:].mean(axis=(1,2)),reliability=np.full(n,strength))
    info=dict(frames=n,width=w,height=h,center=center,detail_side=32*detail_density,
        original_choice=first,alternatives=locator.alternatives,median_tracks=float(np.median(support)),lost=int(support.count(0)-1))
    return features,info,xy

def save(path,movie,alter=None,silent=False):
    path.parent.mkdir(parents=True,exist_ok=True)
    audit={}
    f,meta,points=collect(movie,alter,silent,audit)
    np.save(path.with_suffix(".audit.npy"),np.stack([audit["original"],audit["muted"]]))
    np.savez_compressed(path,**f)
    path.with_suffix('.json').write_text(json.dumps(meta,indent=2)+'\n')
    np.save(path.with_suffix('.track.npy'),points)
    return meta
