"""Integrity, split independence, scorer edge cases and actual clips. Run in the release root."""
import sys,hashlib,gzip,json,math
from pathlib import Path
from collections import Counter
import cv2,numpy as np
from lab.range import match
from lab.score import evaluate
from programs import compile_policy
from confirmation import check
from checks.export_check import video
from simulator.plan import scene

def manifest():
    if Path('SHA256SUMS').exists():
        lines=Path('SHA256SUMS').read_text().splitlines()
        for ln in lines:
            expected,name=ln.split('  ',1)
            assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==expected,name
        print('Integrity checked',len(lines),'files.')

def scorer():
    assert len(match([10,11],[10]))==1 and len(match([0,14],[13,28]))==2
    assert len(match([14],[29]))==1 and not match([13],[29]) and not match([],[])
    d=dict(frames=240,view='line',hand=-1,walks=[],neighbor=[],player=[])
    assert evaluate([(100,37,148)],d)['counts']['zero_proposals']==1
    hit=dict(plane=100,impact=100,address=64,finish=125,kind='strike',quiet=False,walker_occludes_player=[])
    d['player']=[hit]
    rec=evaluate([(100,37,148),(103,40,151)],d)
    assert rec['counts']['fp']==rec['counts']['usable']==1
    assert not evaluate([(100,65,148)],d)['counts']['usable']
    assert not evaluate([(100,1,191)],d)['counts']['usable']
    d['player'].append(dict(hit,plane=145,impact=145,address=120,finish=164))
    assert not evaluate([(100,37,148)],d)['counts']['usable']
    for invalid in [[('tee',{'drop':4.,'dataset':1})],[('swing',{'swing':float('nan')})],[('hack',{})]]:
        try:compile_policy(invalid)
        except ValueError:continue
        raise AssertionError('Accepted invalid policy')
    print('One-to-one matching, boundaries, zero-target, cuts and policy schema OK.')

def media():
    allids=set();files=set();counts=Counter()
    for group in ['hd','legacy','wide','confirm']:
        root=Path(group)
        for split,ids in json.loads((root/'split.json').read_text()).items():
            for i,sid in enumerate(ids):
                assert sid not in allids;allids.add(sid)
                if group=='hd':assert scene(split,i)==json.loads((root/'plans'/(sid+'.json')).read_text())
                path=root/'media'/(sid+'.mp4');digest=hashlib.sha256(path.read_bytes()).digest()
                assert digest not in files;files.add(digest)
                d=json.loads((root/'truth'/(sid+'.json')).read_text())
                cap=cv2.VideoCapture(str(path))
                assert cap.isOpened()
                w,h,rate,n=[int(cap.get(k)) for k in [3,4,5,7]];cap.release()
                assert (n,rate)==(d['frames'],30)
                assert (w,h)==((576,360) if group=='legacy' else (1920,1080))
                tracks=[json.loads(t) for t in gzip.open(root/'truth'/(sid+'.jsonl.gz'),'rt')]
                assert [r['frame'] for r in tracks]==list(range(n))
                for actor in ['player','neighbor']:
                    actual=[r['frame'] for r in tracks if r[actor]['state']=='contact']
                    assert actual==[e['impact'] for e in d[actor] if e['impact'] is not None]
                    assert all(0<=e['address']<e['top']<e['plane']<=e['finish']<n for e in d[actor])
                counts[(w,h)]+=n
    assert len(allids)==32
    print(len(allids),'distinct recordings. Ground truth matches baked contact states.',dict(counts))

def real():
    components={}
    for split,n in [('dev',246),('test',206)]:
        data=list((Path('fixtures/labels')/split/'golf').glob('*.json'))
        assert len(data)==n
        components[split]={json.loads(q.read_text())['group'] for q in data}
    assert not components['dev']&components['test']
    print('GolfDB development and test groups disjoint.')

def clips():
    rows=json.load(gzip.open('runs/confirmation/test-records.json.gz'))['C']
    for name,rate,sid in [('c-30',30,'bay9466113'),('c-aim',30,'bay8291130'),('c-60',60,'bay9466113')]:
        directory=Path('examples')/name
        d=json.loads((directory/'cuts.json').read_text())
        assert d['native_patch']==96 and d['decoded_size']==[1920,1080]
        assert len(d['cuts'])==3
        if rate==30:assert [r['frame'] for r in d['cuts']]==[w[0] for w in rows['hd/base/'+sid]['windows']]
        for c in d['cuts']:
            info=video(directory/c['file'])
            assert (info['width'],info['height'],info['r_frame_rate'])==(1920,1080,f'{rate}/1')
            assert int(info['nb_read_frames'])==(c['end_exclusive']-c['start'])*rate//30
    print('Nine final MP4 cuts decoded. 30 fps matched the benchmark. 60 fps preserved frame rate and dimensions.')

if __name__=='__main__':
    if not __debug__:raise SystemExit('Run without -O')
    manifest();check();scorer();media();real();clips()
