"""Experimental rescue tool for fixed-camera recordings. Never merged into the scored detections.
Search for a small stationary highlight followed by a lasting local change and a moving club.
"""
from pathlib import Path
import numpy as np,cv2,json,argparse
from fractions import Fraction
from detect import probe,export

def read(movie):
    src=probe(movie)
    rot=sum(t.get('rotation',0) for t in src.get('side_data_list',[]))%360
    cap=cv2.VideoCapture(str(movie),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,2])
    cap.set(cv2.CAP_PROP_ORIENTATION_AUTO,0)
    fps=float(Fraction(src['avg_frame_rate']))
    t=0
    while True:
        ok,a=cap.read()
        if not ok:break
        if rot:a=cv2.rotate(a,{270:cv2.ROTATE_90_CLOCKWISE,90:cv2.ROTATE_90_COUNTERCLOCKWISE,180:cv2.ROTATE_180}[rot])
        h,w=a.shape[:2];scale=min(1.,960/max(w,h))
        a=cv2.resize(a,(round(w*scale),round(h*scale)),interpolation=cv2.INTER_AREA)
        y=int(.38*a.shape[0])
        # White and yellow balls both have relatively strong red and green channels.
        v=cv2.transform(a[y:],np.float32([[0.,.5,.5]]))
        yield t,v,y,scale,fps
        t+=1
    cap.release()

def candidates(movie):
    from collections import deque
    buf=deque();allhits=[]
    for t,v,offset,scale,fps in read(movie):
        radius=max(8,round(fps*.55))
        buf.append(v)
        if len(buf)<2*radius+1:continue
        if len(buf)>2*radius+1:buf.popleft()
        center=t-radius
        if center%max(1,round(fps/10)):continue
        before=[buf[j] for j in (0,radius//4,radius//2)]
        after=[buf[-1-j] for j in (0,radius//4,radius//2)]
        low=cv2.min(cv2.min(*before[:2]),before[2]);high=cv2.max(cv2.max(*after[:2]),after[2])
        white=cv2.morphologyEx(low,cv2.MORPH_TOPHAT,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(17,17)))
        change=cv2.subtract(low,high)
        # In direct sunlight a ball on a tee can be darker than the turf behind it.
        before_max=cv2.max(cv2.max(*before[:2]),before[2])
        after_min=cv2.min(cv2.min(*after[:2]),after[2])
        dark=cv2.morphologyEx(before_max,cv2.MORPH_BLACKHAT,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(17,17)))
        rise=cv2.subtract(after_min,before_max)
        good=((white>20)&(change>19)&(low>108)) | ((dark>20)&(rise>19)&(before_max<168))
        count,labels,stats,points=cv2.connectedComponentsWithStats(good.astype('uint8'))
        for i in range(1,count):
            l,u,w,h,n=stats[i]
            if not (5<=n<=190 and 3<=w<=18 and 3<=h<=18 and .45<w/h<2.2 and n>=.42*w*h):continue
            x,y=map(round,points[i])
            if min(x,y,v.shape[0]-y,v.shape[1]-x)<23:continue
            q=np.s_[y-22:y+23,x-22:x+23]
            mask=labels[q]==i
            frames=np.stack([a[q] for a in buf]).astype(np.float32)
            light=frames[:,mask].mean(axis=1)
            old=np.median(light[:radius//2]);new=np.median(light[-radius//2:])
            valley=abs(old-new)
            if valley<20:continue
            # Fit a single sustained step over the full window.
            costs=np.cumsum(abs(light-old)-abs(light-new))
            j=int(np.argmin(costs))+1
            if not radius//2<j<radius*1.5:continue
            ring=np.ones((45,45),bool);ring[14:31,14:31]=False
            bg=frames[:,ring]
            clutter=np.mean(abs(bg[:3].mean(0)-bg[-3:].mean(0))>20)
            motion=np.mean(abs(np.diff(bg,axis=0))>18,axis=1)
            spike=float(max(motion[max(0,j-4):j+4]))-float(np.median(motion))
            if spike<.015 or clutter>.28:continue
            purity=n/(w*h);grade=valley*np.sqrt(min(n,60))*purity*min(.2,spike)/(1+clutter*18)
            allhits.append(dict(frame=int(t-2*radius+j),x=int(x/scale),y=int((y+offset)/scale),score=round(float(grade),3)))
    found=[]
    for hit in sorted(allhits,key=lambda h:-h['score']):
        if all(abs(hit['frame']-v['frame'])>fps*1.5 for v in found):
            found.append(hit)
    return found

def main():
    p=argparse.ArgumentParser();p.add_argument('movie',type=Path);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--export',action='store_true');p.add_argument('--limit',default=3,type=int)
    p.add_argument('--slow-factor',type=int,choices=[1,2,4,8],default=1,help='Only controls the exported window')
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
    src=probe(a.movie);fps=float(Fraction(src['avg_frame_rate']))
    hits=candidates(a.movie);rows=[]
    for i,h in enumerate(hits[:max(0,a.limit)]):
        t=h['frame']/fps
        rows.append(dict(h,id=i+1,impact_s=t,start_s=max(0,t-2.1*a.slow_factor),
                         end_s=min(float(src.get('duration',1e8)),t+1.65*a.slow_factor)))
    report=dict(manual_review_only=True,total_candidates=len(hits),cuts=rows)
    if a.export:export(a.movie,a.out,report)
    (a.out/'review.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report))
if __name__=='__main__':main()
