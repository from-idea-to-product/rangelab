"""Version C. Supplement the B detector with a sustained, relative change in occupancy.
Never propose from an audio transient without supporting visual motion and two stable states.
"""
import numpy as np
from scipy.signal import find_peaks
from hybrid import Event
from robust import choose

def transitions(f):
    area=f['area'];y=f['highlight'];local=f['local'];s=f['audio']
    activity=find_peaks(local,height=2.2,distance=4)[0]
    sounds=find_peaks(s,height=1.25,distance=12)[0]
    points=sorted(set(map(int,activity))|set(map(int,sounds)))
    options=[]
    for t in points:
        if t<20 or t+30>=len(s):continue
        m=float(local[t-3:t+4].max())
        if m<2.2:continue
        pre=slice(t-17,t-5);post=slice(t+15,t+31)
        a,b=float(np.median(area[pre])),float(np.median(area[post]))
        p,q=float(np.median(y[pre])),float(np.median(y[post]))
        if a<3.5 or a>40 or p<162 or b>.67*a or p-q<28:continue
        # The object must be compact and stable on both sides of the swing.
        left=np.mean((abs(area[pre]-a)<=max(1.4,.17*a))&(abs(y[pre]-p)<=9))
        right=np.mean((area[post]<=.71*a)&(y[post]<p-20))
        if left<.66 or right<.68:continue
        attack=float(s[t])
        strength=float(2*(attack>=1.25)+min(.7,attack*.04)+left+right+min(.5,local[t]/20))
        options.append((strength,t,a,b,p,q,m,attack))
    order=[]
    for option in sorted(options,reverse=True):
        if all(abs(v[1]-option[1])>=36 for v in order):order.append(option)
    return order

def supplement(f,known):
    allrows=transitions(f)
    new=[]
    for _,t,a,b,p,q,m,attack in allrows:
        # In silent video require a second departure of similar size at the same position.
        repeat=any(abs(t-r[1])>=36 and abs(a-r[2])<=max(1.6,.21*a) and abs(p-r[4])<=15 for r in allrows)
        # A set-down often leaves a moving shadow. Require a small, stable
        # residual object and low late-window highlight variance.
        if not .20<=b/a<=.60 or np.std(f['highlight'][t+16:t+33])>7:continue
        if attack<1.25:
            # A club can cover the ball as the player returns to address.
            # For silent recordings require a stable smaller residual (the tee)
            # plus another departure from the same spot.
            if np.any(f['audio']) or not repeat:continue
            after=f['highlight'][t+15:t+31]
            if np.median(np.abs(after-np.median(after)))>3.0:continue
            if np.std(f['area'][t-17:t-5])>1.1:continue
        if any(abs(t-x[0])<36 for x in known+new):continue
        evidence=dict(before=a,after=b,contrast=p-q,attack=attack,repeated=int(repeat),local=m)
        new.append((t,'occupancy',Event(None,t,None,evidence)))
    return sorted(known+new,key=lambda row:row[0])

def select(f,decide):
    return supplement(f,choose(f,decide))
