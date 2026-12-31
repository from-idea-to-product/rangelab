"""Decode clean and deterministically perturbed recordings before touching labels."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import argparse,json
import numpy as np
from signals import save
import challenge

def one(job):
    src,split,sid,i,kind,output=job
    root=Path(src)
    folder=output/'observations'/split/src/kind
    folder.mkdir(parents=True,exist_ok=True)
    dst=folder/(sid+'.npz')
    if not dst.exists() or not dst.with_suffix('.json').exists():
        movie=root/'media'/(sid+'.mp4')
        if not movie.is_file(): raise FileNotFoundError(movie)
        import cv2
        v=cv2.VideoCapture(str(movie))
        width,height,n=[int(v.get(k)) for k in (3,4,7)];v.release()
        trace=challenge.settings(i+(50 if src=='hd' else 0),split=='test',n)[1]
        trace[:,:2]*=min(width/576,height/360)
        transform=(lambda img,t:challenge.apply(img,'drift',t,trace)) if kind=='drift' else None
        meta=save(dst,movie,transform)
    else:meta=json.loads(dst.with_suffix('.json').read_text())
    assert (meta['width'],meta['height'])==((1920,1080) if src=='hd' else (576,360))
    gt=json.loads((root/'truth'/(sid+'.json')).read_text())
    assert gt['frames']==meta['frames'] and gt['fps']==30
    return (src,kind,sid,gt)

def prepare(src,split,output,jobs):
    ids=json.loads((Path(src)/'split.json').read_text())[split]
    todo=[(src,split,sid,i,kind,output) for i,sid in enumerate(ids) for kind in ('base','drift')]
    with ProcessPoolExecutor(jobs) as pool:
        for src,kind,sid,gt in pool.map(one,todo):
            labels=output/'labels'/split/src
            labels.mkdir(parents=True,exist_ok=True)
            (labels/(sid+'.json')).write_text(json.dumps(gt))
            print('Verified',split,src,kind,sid,flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--split',choices=['dev','test'],default='dev')
    p.add_argument('--source',choices=['hd','legacy'],required=True)
    p.add_argument('--out',type=Path,default=Path('work'));p.add_argument('--jobs',type=int,default=3)
    a=p.parse_args();prepare(a.source,a.split,a.out,a.jobs)
