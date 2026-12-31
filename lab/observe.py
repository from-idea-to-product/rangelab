"""The entire input boundary: compressed media + optional user setup only.
Never import simulation code or inspect plan, truth, dates or filenames as signals.
"""
import subprocess,json,hashlib
import numpy as np
import cv2
from pathlib import Path

cv2.setNumThreads(1)
RATE=24000
def audio_envelope(movie,n,fps):
    probe=subprocess.check_output(['ffprobe','-v','error','-select_streams','a:0','-show_entries',
        'stream=index','-of','csv=p=0',str(movie)])
    if not probe.strip():return np.zeros((n,3),np.float32)
    raw=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-i',str(movie),
        '-vn','-ac','1','-ar',str(RATE),'-f','f32le','pipe:1'])
    y=np.frombuffer(raw,dtype='<f4')
    step=round(RATE/fps)
    # Each row covers [frame / fps, (frame + 1) / fps).
    y=np.pad(y,(0,max(0,n*step-len(y))))[:n*step].reshape(n,step)
    return np.column_stack([np.max(abs(y),axis=1),np.sqrt(np.mean(y*y,axis=1)),
                            np.sqrt(np.mean(np.diff(y,axis=1)**2,axis=1))])

def observe(movie,setup,shake=False):
    cap=cv2.VideoCapture(str(movie),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,1])
    if not cap.isOpened():raise ValueError(f'Cannot decode {movie}')
    fps=cap.get(cv2.CAP_PROP_FPS)
    if abs(fps-30)>.02:raise ValueError('This experiment requires CFR 30 fps')
    x,y=setup['tee_tap_px']
    grid=[];energy=[];patch=[];prev=None
    while True:
        ok,img=cap.read()
        if not ok:break
        if shake:
            t=len(grid)
            dx=3*np.sin(.28*t)
            dy=3*np.sin(.15*t+.3)
            img=cv2.warpAffine(img,np.float32([[1,0,dx],[0,1,dy]]),(img.shape[1],img.shape[0]),borderMode=cv2.BORDER_REFLECT)
        gray=cv2.cvtColor(img,cv2.COLOR_BGR2GRAY)
        if prev is None:
            prev=gray
            h,w=gray.shape
            if not(0<=x<w and 0<=y<h):raise ValueError('Tap outside recording')
            def roi(l,t,r,b):
                return np.s_[max(0,y+int(h*t)):min(h,y+int(h*b)),max(0,x+int(h*l)):min(w,x+int(h*r))]
            regions=[roi(-.27,-.146,.27,.04),roi(-.24,-.52,.24,-.135),roi(-.085,-.074,.085,.044),
                     roi(-.55,-.72,.55,.09)]
            span=max(12,round(.061*h))
        diff=cv2.absdiff(prev,gray);prev=gray
        strong=cv2.threshold(diff,20,255,cv2.THRESH_BINARY)[1]
        grid.append(np.stack([cv2.resize(a,(8,8),interpolation=cv2.INTER_AREA) for a in (diff,strong)]))
        energy.append([cv2.mean(diff[r])[0] for r in regions])
        raw=cv2.getRectSubPix(img,(span*2+1,span*2+1),(float(x),float(y)))
        patch.append(cv2.resize(raw,(45,45),interpolation=cv2.INTER_LINEAR) if span!=22 else raw)
    cap.release()
    if not grid:raise ValueError('Empty stream')
    return dict(grid=np.array(grid),motion=np.array(energy),tap=np.array(patch),
                audio=audio_envelope(movie,len(grid),fps))

def cached(root,sid,cache):
    media=root/'media'/f'{sid}.mp4'
    setup=root/'setup'/f'{sid}.json'
    key=hashlib.sha256(Path(__file__).read_bytes()+setup.read_bytes()+media.read_bytes()).hexdigest()
    path=cache/f'{key}.npz'
    if path.is_file():
        with np.load(path,allow_pickle=False) as v:return {k:v[k] for k in v.files}
    a=observe(media,json.loads(setup.read_text()))
    cache.mkdir(parents=True,exist_ok=True)
    np.savez(path,**a)
    return a
