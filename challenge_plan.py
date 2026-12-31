"""Second confirmation set. Four new, independently seeded wide cameras."""
from pathlib import Path
import json,sys
from simulator import plan

def generate(root):
    (root/'plans').mkdir(parents=True,exist_ok=True)
    seeds=[86896701,79142659,84581301,89330297]
    ids=[]
    for i,seed in enumerate(seeds):
        idx=[1,3,4,5][i]
        old=plan.SEEDS['test'][idx]
        plan.SEEDS['test'][idx]=seed
        try:d=plan.scene('test',idx)
        finally:plan.SEEDS['test'][idx]=old
        d['lens']*=[.98,.82,.94,.86][i]
        # Place the rehearsal in the first three slots before generating kinematics.
        # Generate another independent plan if a synchronized rehearsal was outside the horizon.
        if i!=3 and not any(e['kind']=='air' for e in d['player'][:3]):
            raise ValueError('pick seed with at least one rehearsal in the first three events')
        d['frames']=420
        d['player']=d['player'][:3]
        d['neighbor']=[e for e in d['neighbor'] if e['finish']<415]
        d['ambient']=[x for x in d['ambient'] if x<416]
        d['walks']=[w for w in d['walks'] if w['center']<410]
        if len(d['walks'])<2:
            d['walks'].append(dict(center=d['player'][0]['plane']+2,speed=1.32,depth=.54,offset=.28,phase=.43))
        sid='bay'+str(seed);ids.append(sid)
        (root/'plans'/(sid+'.json')).write_text(json.dumps(d,indent=2)+'\n')
    (root/'split.json').write_text(json.dumps({'dev':[],'test':ids},indent=2)+'\n')
if __name__=='__main__': generate(Path(sys.argv[1]))
