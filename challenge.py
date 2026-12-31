"""Frozen input transformations for benchmark use only. No access to ground truth."""
import cv2, numpy as np
from scipy.ndimage import gaussian_filter1d

def settings(order, holdout, n=960):
    seed=44101+(1000 if holdout else 0)+order
    r=np.random.default_rng(seed)
    angle=r.uniform(0,2*np.pi)
    offset=np.rint(r.uniform(18,26)*np.array([np.cos(angle),np.sin(angle)])).astype(int)
    # Independent drift, tremor and small roll. No actor-dependent times.
    def shift(d):
        v=gaussian_filter1d(r.normal(size=n),d,mode='reflect')
        return v/(np.std(v)+1e-9)
    return offset,np.stack([np.clip(3*shift(8)+.55*shift(.65),-9,9),
                            np.clip(2.6*shift(7)+.42*shift(.8),-8,8),
                            np.clip(.32*shift(11),-.85,.85)],axis=1)

def apply(frame,kind,t,trace):
    if kind=='base':return frame
    h,w=frame.shape[:2]
    if kind=='sine':
        matrix=np.float32([[1,0,3*np.sin(.28*t)],[0,1,3*np.sin(.15*t+.3)]])
    elif kind=='drift':
        dx,dy,rot=trace[t]
        matrix=cv2.getRotationMatrix2D((w/2,h/2),rot,1.)
        matrix[:,2]+=(dx,dy)
    else:raise ValueError(kind)
    return cv2.warpAffine(frame,matrix,(w,h),borderMode=cv2.BORDER_REFLECT)
