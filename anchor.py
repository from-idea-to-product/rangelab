"""Find a compact bright object repeatedly visible against a fairly uniform surround."""
import numpy as np
import cv2
from functools import lru_cache

def luminance(image):
    return cv2.transform(image,np.float32([[0,.6,.4]])) if image.ndim==3 else image

def compact_vote(img):
    y=luminance(img)
    h,w=y.shape
    score=np.zeros_like(y,np.float32)
    _,_,stats,centers=cv2.connectedComponentsWithStats(np.uint8(y>=148))
    for (x,z,b,a,n),(cx,cy) in zip(stats[1:],centers[1:]):
        if not(5<=n<=72 and 2<=b<=10 and 3<=a<=13 and b<=a*1.6):continue
        p,q=round(cx),round(cy)
        if q<10 or p<10 or p>=w-10 or q>=h-10:continue
        tile=y[q-10:q+11,p-10:p+11]
        extra=max(np.count_nonzero(tile>=140)-n-6,0)
        if extra>15:continue
        if tile[7:14,7:14].max()<180:continue
        score[q,p]=min(n/19,1)*max(.08,1-extra/16)
    return score

def choose(heat,point=None):
    h,w=heat.shape
    y,x=np.mgrid[:h,:w]
    a=cv2.GaussianBlur(heat,(9,9),1.45)
    if point is None:
        # No user point. Prefer foreground objects over the distant bay.
        a*=(y>h*.54)*(y/h)**2*np.exp(-((x-w/2)/(.47*w))**2)
    else:
        d=np.hypot(x-point[0],y-point[1])
        a*=np.where(d<36,np.exp(-d/85),0)
    v,u=np.unravel_index(np.argmax(a),a.shape)
    return ([int(u),int(v)] if a[v,u]>.001 else None),float(a[v,u])

def locate(images,offset):
    h,w=images.shape[1:3]
    c=(w//2,h//2)
    a=images[::7]
    heat=sum(compact_vote(v) for v in a)/len(a)
    heat[:26]=0;heat[-22:]=0;heat[:,:30]=0;heat[:,-29:]=0
    pt,score=choose(heat,(c[0]+offset,c[1]))
    if pt is None:return offset,0
    return pt[0]-c[0],pt[1]-c[1]

class Locator:
    """Vote across the whole foreground. Downweight fixed highlights using local variation."""
    def __init__(self):
        self.count=0
        self.sum=0
        self.square=0
        self.density=0

    def add(self,frame):
        y=luminance(frame).astype('float32')
        self.sum+=y
        self.square+=y*y
        self.density+=compact_vote(y)
        self.count+=1

    def finish(self):
        mean=self.sum/self.count
        std=np.sqrt(np.maximum(self.square/self.count-mean**2,0))
        reliability=np.clip((cv2.blur(std,(5,5))-10)/22,.07,1.)
        heat=self.density/self.count*reliability
        point,strength=choose(heat)
        return point,strength

class MultiLocator(Locator):
    """Keep separated hypotheses. Compare compact support and foreground depth
    before discarding the less likely ball positions. Bounded memory."""
    def __init__(self):
        super().__init__()
        self.history=[]
    def add(self,frame):
        super().add(frame)
        # A distributed sample prevents an unbounded movie buffer.
        if not hasattr(self,'step'):self.step=1
        if (self.count-1)%self.step==0:
            self.history.append(luminance(frame))
        if len(self.history)>=128:
            self.history=self.history[::2]
            self.step*=2

    def finish(self):
        mean=self.sum/self.count
        sd=np.sqrt(np.maximum(self.square/self.count-mean**2,0))
        heat=self.density/self.count*np.clip((cv2.blur(sd,(5,5))-10)/22,.07,1.)
        self.alternatives=[]
        for _ in range(6):
            pt,v=choose(heat)
            if pt is None:break
            x,y=pt
            cv2.circle(heat,(x,y),13,0,-1)
            patch=np.stack([a[y-9:y+10,x-9:x+10] for a in self.history])
            core=(patch[:,6:13,6:13]>=150).sum((1,2))
            outer=(patch>=140).sum((1,2))-(patch[:,6:13,6:13]>=140).sum((1,2))
            support=np.mean((core>=3)&(core<=32)&(outer<15))
            strength=v*(.55+.45*support)*(y/heat.shape[0])**1.5
            self.alternatives.append((pt,v,float(strength)))
        if not self.alternatives:return None,0.
        return max(self.alternatives,key=lambda item:item[2])[:2]
