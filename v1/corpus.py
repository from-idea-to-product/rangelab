from pathlib import Path
from scipy.io import loadmat
import hashlib,numpy as np
from collections import Counter
def dataset():
    d=loadmat('data/golfDB.mat',simplify_cells=True)['golfDB']
    # Group the connected components of player names and source videos.
    links={}
    def root(x):
        while links.get(x,x)!=x: x=links[x]
        return x
    for a in d:
        p,v=root('p:'+a['player'].strip().upper()),root('v:'+a['youtube_id'])
        if p!=v: links[max(p,v)]=min(p,v)
    for a in d:
        g=root('v:'+a['youtube_id']);a['group']=g
        value=int(hashlib.sha256(('range-v1:'+g).encode()).hexdigest()[:8],16)%100
        a['part']='fit' if value<55 else ('dev' if value<77 else 'test')
        a['t']=np.array(a['events'],int)-a['events'][0]
    assert len(d)==1400
    return d
def features():
    a=np.load('data/grid.npz')
    return list(np.split(a['x'],a['offset'][1:-1])),a['fps']
if __name__=='__main__':
    d=dataset()
    print(Counter((a['part'],a['slow']) for a in d))
    print(Counter(a['group'] for a in d).most_common(3))
    if Path('data/grid.npz').exists():
        x,f=features()
        print(Counter(len(z)-a['t'][-1]-1 for z,a in zip(x,d)).most_common(15), np.quantile(f,[0,.05,.5,.95,1]))
        print([(a['id'],len(z),a['t'].tolist()) for z,a in zip(x,d) if a['t'][-2]>=len(z)][:10])
