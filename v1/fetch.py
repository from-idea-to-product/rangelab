"""Download the research data from the links published by the GolfDB authors."""
from urllib.request import urlopen
from pathlib import Path
import hashlib,shutil,os
def verify(path,digest):
    with open(path,'rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=digest:
            raise ValueError(str(path)+': content differs. Check publisher source and version.')
def get():
    Path('data').mkdir(exist_ok=True)
    for fn,url,sha in [
    ('golfDB.mat','https://raw.githubusercontent.com/wmcnally/golfdb/master/data/golfDB.mat','36523fcef016d93334691ea058d643bcf0d3a4a8c70b733f3b4cc0b8e5e0cf0a'),
    ('videos.zip','https://drive.usercontent.google.com/download?id=1uBwRxFxW04EqG87VCoX3l6vXeV5T5JYJ&export=download&confirm=t','e99d4dfc8516656b56d62b95042f959f8a1f892c657093bd8e541229e0f2f053')]:
        path=Path('data')/fn
        if not path.exists():
            tmp=path.with_suffix('.part')
            with urlopen(url,timeout=120) as r, open(tmp,'wb') as f:shutil.copyfileobj(r,f)
            verify(tmp,sha);tmp.replace(path)
        verify(path,sha);print('verified',fn)
if __name__=='__main__':get()
