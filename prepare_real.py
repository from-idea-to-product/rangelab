"""Extract the natural-speed GolfDB baseline and hybrid measurements with the V1 split."""
from pathlib import Path
import argparse,os,zipfile,tempfile,json,concurrent.futures
import numpy as np
from signals import save
from lab.range import stream
def one(job):
    archive,idx,out=job
    with tempfile.NamedTemporaryFile(suffix='.mp4') as f,zipfile.ZipFile(archive) as z:
        f.write(z.read(f'videos_160/{idx}.mp4'));f.flush()
        return save(out,Path(f.name),silent=True)
def prepare(source,out,split,jobs):
    out=out.resolve();src=source.resolve();old=Path.cwd()
    if src.name!='data':raise ValueError('Use the RangeLab GolfDB data/ directory')
    try:
        os.chdir(src.parent);d=[x for x in stream.load() if x['part']==split and not x['slow']]
    finally:os.chdir(old)
    folder=out/'observations'/split/'golf';folder.mkdir(parents=True,exist_ok=True)
    target=out/'labels'/split/'golf';target.mkdir(parents=True,exist_ok=True)
    work=[]
    for row in d:
        i=int(row['id']);path=folder/f'{i}.npz'
        if not (path.exists() and path.with_suffix('.track.npy').exists()):work.append((src/'videos.zip',i,path))
    if work:
        with concurrent.futures.ProcessPoolExecutor(jobs) as pool:
            for k,meta in enumerate(pool.map(one,work)):
                if k%30==0:print('GolfDB',split,k+1,len(work),flush=True)
    for row in d:
        sid=int(row['id']);path=folder/f'{sid}.npz'
        with np.load(path) as a:
            np.testing.assert_allclose(a['body'],stream.score(row['x'],stream_ridge()),atol=1e-6)
        v=row['view']
        obj=dict(n=len(row['x']),impact=[int(row['t'][6])],address=[int(row['t'][1])],finish=[int(row['t'][8])],
                view={'face-on':'face','down-the-line':'line'}.get(v,'other'),group=row['group'])
        (target/(str(sid)+'.json')).write_text(json.dumps(obj))
    print('Verified',len(d),'source clips, split',split,flush=True)
def stream_ridge():
    from lab.range import ridge
    return ridge
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('--split',choices=['dev','test'],default='dev')
    p.add_argument('--out',type=Path,default=Path('work'));p.add_argument('--jobs',type=int,default=4)
    a=p.parse_args();prepare(a.source,a.out,a.split,a.jobs)
