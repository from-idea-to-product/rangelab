"""Incremental extraction. Unchanged primary signals can be reused when no lower point qualifies."""
from pathlib import Path
import concurrent.futures,argparse,zipfile,tempfile,json
import numpy as np
from robust import collect,candidates
import challenge

def save(movie,shift,path,silent=False):
    bank=[]
    f,meta,xy=collect(movie,shift,silent,bank)
    dst=path.parent;dst.mkdir(exist_ok=True,parents=True)
    np.savez_compressed(path,**{str(i)+'_'+k:v for i,t in enumerate(bank) for k,v in t.items()})
    path.with_suffix('.json').write_text(json.dumps(meta,indent=2))
    np.save(path.with_suffix('.track.npy'),xy)
    return len(bank)

def one(args):
    data,root,split,src,kind,sid,i,force=args
    target=root/'bank'/split/src/kind/(sid+'.npz')
    old=root/'observations'/split/src/kind/(sid+'.npz')
    if src!='wide' and not force:
        meta=json.loads(old.with_suffix('.json').read_text())
        if len(candidates(meta['alternatives']))==1:return 'cached'
    if target.is_file():return 'present'
    if src=='golf':
        with tempfile.NamedTemporaryFile(suffix='.mp4') as fp,zipfile.ZipFile(data/'videos.zip') as z:
            fp.write(z.read(f'videos_160/{sid}.mp4'));fp.flush()
            return save(Path(fp.name),None,target,True)
    movie=Path(src)/'media'/(sid+'.mp4')
    import cv2
    cap=cv2.VideoCapture(str(movie))
    w,h,n=[int(cap.get(k)) for k in (3,4,7)];cap.release()
    trace=challenge.settings(i+dict(hd=50,wide=125,legacy=0)[src],split=='test',n)[1]
    trace[:,:2]*=min(w/576,h/360)
    transform=(lambda img,t:challenge.apply(img,'drift',t,trace)) if kind=='drift' else None
    return save(movie,transform,target)

def prepare(data,root,split,srcs,jobs,force=False):
    todo=[]
    for src in srcs:
        if src=='golf':
            ids=[p.stem for p in sorted((root/'observations'/split/src).glob('*.npz'))]
            assert len(ids)==(246 if split=='dev' else 206)
            todo+=[(data,root,split,src,'',sid,0,force) for sid in ids]
        else:
            for i,sid in enumerate(json.loads((Path(src)/'split.json').read_text())[split]):
                for k in ['base','drift']:todo.append((data,root,split,src,k,sid,i,force))
    from collections import Counter
    with concurrent.futures.ProcessPoolExecutor(jobs) as pool:
        print(split,srcs,Counter(pool.map(one,todo)),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source',type=Path,default=Path('v1/data'))
    p.add_argument('--split',choices=['dev','test'],default='dev');p.add_argument('--wide',action='store_true')
    p.add_argument('--root',type=Path,default=Path('work'));p.add_argument('--jobs',type=int,default=3)
    p.add_argument('--full',action='store_true',help='Recompute the primary track even for scenes with no alternatives')
    a=p.parse_args()
    prepare(a.source,a.root,a.split,['wide'] if a.wide else ['hd','legacy','golf'],a.jobs,a.full)
