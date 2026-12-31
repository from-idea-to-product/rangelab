"""Deterministic stage directions. Frame numbers always start at zero."""
import json, random
from pathlib import Path

FPS=30
W,H=1920,1080
N=600
# No session is derived by cropping an earlier recording.
SEEDS={'dev':[4628175,6203941],
       'test':[9466113,8291130,7210645,4118326,6884579,1933477]}
def scene(split,i):
    seed=SEEDS[split][i]
    r=random.Random(seed)
    view='face' if i%2==0 else 'line'
    mirror=-1 if i in (2,5,7) else 1
    types=['strike']*3+['air']
    r.shuffle(types)
    if split=='test' and i==5: types=['air']*4
    def event(p,kind,actor):
        fast=r.random()<.33
        down=r.randint(6,9) if fast else r.randint(9,13)
        back=r.randint(18,25) if fast else r.randint(25,34)
        top=p-down
        return dict(actor=actor,kind=kind,plane=p,impact=p if kind=='strike' else None,
                    address=top-back-r.randint(3,9),takeaway=top-back,top=top,
                    finish=p+r.randint(18,33),hold=r.randint(10,23),
                    amplitude=round(r.uniform(.72,1.0),3),lift=0 if kind=='strike' else r.uniform(.068,.145),
                    speed=r.uniform(37,66),launch=r.uniform(.16,.34),azimuth=r.uniform(-.085,.085))
    frames=[r.randint(64,92)]
    for k in range(3):frames.append(frames[-1]+r.randint(118,138))
    a=[event(p,k,'player') for p,k in zip(frames,types)]
    strikes=[e for e in a if e['kind']=='strike']
    practice=[e for e in a if e['kind']=='air']
    # Deliberately align a neighboring strike with a rehearsal.
    sync=r.choice(practice)
    q=sync['plane']+r.randint(-3,3)
    other=[q]
    for direction in (-1,1):
        t=q
        while True:
            t+=direction*r.randint(123,177)
            if not 55<t<N-56:break
            other.append(t)
    b=[event(p,'strike' if p==q or r.random()>.18 else 'air','neighbor') for p in sorted(other)]
    for e in a+b:
        e['quiet']=e['kind']=='strike' and r.random()<.18
        e['scuff']=e['kind']=='air' and r.random()<.48
    if strikes:
        r.choice(strikes)['quiet']=True
    r.shuffle(strikes)
    walks=[]
    for j,e in enumerate([*(strikes[:1] or practice[:1]),r.choice(practice if strikes else practice[1:])]):
        walks.append(dict(center=e['plane']+r.randint(-4,5),speed=r.uniform(1.1,1.9)*(-1 if j else 1),
                          depth=r.uniform(.48,.74),offset=r.choice([.08,.28,.54]),phase=r.random()*6.28))
    clicks=[r.randint(10,N-10) for _ in range(r.randint(4,9))]
    camx=r.uniform(4.35,5.1)
    camz=r.uniform(1.12,1.58)
    camera=[r.uniform(-.35,.35),-camx,camz] if view=='face' else [-mirror*camx,r.uniform(-1.32,-.52),camz]
    focus=[mirror*r.uniform(.10,.38),-.24,1.16] if view=='face' else [.0,r.uniform(-.3,.05),1.19]
    for event in a+b:
        event['feed_at']=r.uniform(1.23,2.23)
        event['feed_duration']=r.uniform(.39,.70)
    spec=dict(seed=seed,frames=N,fps=FPS,width=W,height=H,view=view,hand=mirror,
        camera=camera,focus=focus,lens=camx*r.uniform(5.35,5.80),player=a,neighbor=b,
        bay=[mirror*r.uniform(2.1,2.64),r.uniform(2.66,3.14),0],
        walks=walks,ambient=clicks,playerScale=r.uniform(.94,1.04),neighborScale=r.uniform(.94,1.045),
        sky=r.choice(['99d3ef','a5dcef','88c8ee','afccd8']),wardrobe=r.randrange(5),
        ball=r.choice(['fffae9','fffef3','fffef3','f3ff69']),tap_noise=[r.uniform(-6,6),r.uniform(-5,5)],
        noise=r.uniform(.004,.014),crf=r.randint(16,23))
    if split=='test':
        # Prior frames, actors and MP4s are never reused in the test cohort.
        spec['lens']*=r.uniform(.925,1.012)
        spec['focus'][0]+=r.uniform(-.14,.14)
        spec['focus'][1]+=r.uniform(-.10,.10)
        spec['crf']=r.randint(18,26)
        spec['noise']*=r.uniform(.85,1.25)
        spec['ball']=r.choice(['ffeb7f','fcf9ec','efefea','f5ff87'])
        # Additional incidental transients, including during a rehearsal.
        spec['ambient'] += [r.choice(practice)['plane']+r.randint(-3,3),r.randrange(30,N-30)]
    if split=='test' and i in (1,4):
        # Wider shot and a smaller apparent golfer.
        spec['lens']*=.86
        spec['focus'][1]-=.16
    return spec

def generate(out):
    root=Path(out);(root/'plans').mkdir(exist_ok=True,parents=True)
    splits={}
    for split,seeds in SEEDS.items():
        splits[split]=[]
        for i,seed in enumerate(seeds):
            sid='bay'+str(seed).zfill(5)
            splits[split].append(sid)
            (root/'plans'/f'{sid}.json').write_text(json.dumps(scene(split,i),indent=2)+'\n')
    (root/'split.json').write_text(json.dumps(splits,indent=2)+'\n')
if __name__=='__main__':
    import sys
    generate(sys.argv[1] if len(sys.argv)>1 else '.')
