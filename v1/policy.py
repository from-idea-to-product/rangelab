"""Policies receive ordered pixel-change features only. No labels at inference."""
import numpy as np
from scipy.ndimage import gaussian_filter1d
def signal(x,mode):
    v=x[:,0].astype(float)
    if mode=='peak':return v.mean((1,2))
    return gaussian_filter1d(v[:,5:,:].mean((1,2)),.88)
def peak(x,mode):
    return int(np.argmax(signal(x,mode)))

def channels(x,variant):
    # Convert grid to a vertical signature. Use mostly central region for the golfer.
    v=x[:,0].astype(np.float32)
    core=v[:,:,2:6].mean(2)
    if variant=='template':return core/10
    flank=v[:,:,[0,1,6,7]].mean(2)
    return np.concatenate([np.log1p(core),np.log1p(flank)],1)

def design(x,mode,slow):
    v=channels(x,mode)
    spacing=4 if slow else 1
    z=gaussian_filter1d(v,.6*spacing,axis=0)
    pos=np.arange(len(x))[:,None]+np.arange(-9,10)[None,:]*spacing
    return z[np.clip(pos,0,len(z)-1)].reshape(len(x),-1)
def train(fit,mode,slow):
    pos=[];G=[];h=[]
    for a in fit:
        x=design(a['x'],mode,slow)
        t=a['t'][6]
        if mode=='template':
            pos.append(x[t])
        else:
            xx=np.column_stack([x,np.ones(len(x))])
            y=np.exp(-.5*((np.arange(len(x))-t)/(4 if slow else 1.25))**2)
            if len(G)==0:G=xx.T@xx;h=y@xx
            else:G+=xx.T@xx;h+=y@xx
    if mode=='template':
        w=np.mean(pos,0);w-=w.mean();w/=np.linalg.norm(w)
    else:w=np.linalg.solve(G+np.eye(len(h))*25,h)
    return mode,slow,w
def score(x,model):
    mode,slow,w=model
    z=design(x,mode,slow)
    if mode=='template':
        z-=z.mean(axis=1,keepdims=True)
        return z@w/(np.linalg.norm(z,axis=1)+.3)
    return z@w[:-1]+w[-1]
