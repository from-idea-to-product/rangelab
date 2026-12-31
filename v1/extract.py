"""Read only numbered GolfDB movies. Extract 8x8 motion grids. No event labels are used."""
import os,zipfile,cv2,numpy as np, tempfile,concurrent.futures,io,sys
from pathlib import Path
cv2.setNumThreads(1)
def one(i):
    with zipfile.ZipFile('data/videos.zip') as z:
        raw=z.read('videos_160/%d.mp4'%i)
    with tempfile.NamedTemporaryFile(suffix='.mp4') as f:
        f.write(raw);f.flush()
        cap=cv2.VideoCapture(f.name,cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,1])
        fps=cap.get(cv2.CAP_PROP_FPS)
        rows=[];prev=None
        while True:
            ok,img=cap.read()
            if not ok:break
            gray=cv2.cvtColor(img,cv2.COLOR_BGR2GRAY)
            if prev is None:prev=gray
            diff=cv2.absdiff(prev,gray)
            # mean grayscale change, and area of strong changes
            rows.append(np.stack([cv2.resize(a,(8,8),interpolation=cv2.INTER_AREA) for a in (diff,cv2.threshold(diff,20,255,cv2.THRESH_BINARY)[1])]))
            prev=gray
        cap.release()
    if len(rows)<2 or fps<=0:raise ValueError(i)
    return np.array(rows),fps
if __name__=='__main__':
    frames=[];rates=[]
    with concurrent.futures.ThreadPoolExecutor(int(os.getenv('JOBS','5'))) as ex:
        for i,(arr,fps) in enumerate(ex.map(one,range(1400))):
            frames.append(arr);rates.append(fps)
            if i%200==0:print(i,len(arr),fps,flush=True)
    np.savez('data/grid.npz',x=np.concatenate(frames),offset=np.cumsum([0]+[len(a) for a in frames]),fps=np.array(rates))
    print('Decoded',len(frames),'movies.',sum(map(len,frames)),'frames')
