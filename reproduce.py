"""Run the three program searches and independently replay frozen evaluation artifacts."""
import argparse,json,os,sys,subprocess
from pathlib import Path

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--out',type=Path,default=Path('work/reproduce'),help='Fresh directory')
    ap.add_argument('--data',type=Path,default=Path('fixtures'))
    ap.add_argument('--skip-search',action='store_true')
    ap.add_argument('--search-only',action='store_true',help='Do not open the test split')
    args=ap.parse_args()
    if args.skip_search and args.search_only:ap.error('Nothing to do')
    root=Path(__file__).resolve().parent;os.chdir(root)
    args.out.mkdir(parents=True,exist_ok=False)
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
    env['PYTHONPATH']=os.pathsep.join(filter(None,[str(root),env.get('PYTHONPATH')]))
    def cmd(*args):subprocess.run([sys.executable,*map(str,args)],check=True,env=env)
    def identical(a,b):
        if a.read_bytes()!=b.read_bytes():raise ValueError(f'Different result in {a} versus {b}')
    if not args.skip_search:
        for study,steps in [('exploration',8),('visual',12),('final',12)]:
            ref=Path('runs')/study
            tool=Path('learn.py') if study=='final' else ref/'snapshot/learn.py'
            where=args.out/study
            cmd(tool,'--root',args.data,'--out',where,'--rounds',steps)
            for filename in ['policy.py','experiments.jsonl','rounds.json','strategy.json','dev.json']:
                identical(where/filename,ref/filename)
            print('Verified',study,flush=True)
        cmd('tournament.py','freeze','--run',args.out/'final')
    if args.search_only:return
    for tool,reference,phases in [('tournament.py','benchmark',['dev','test']),
                  ('study.py','followup',['dev','test','wide']),
                  ('confirmation.py','confirmation',['dev','test','wide','confirm'])]:
        for phase in phases:
            dest=args.out/reference
            cmd(tool,phase,'--root',args.data,'--output',dest)
            filename=phase+'-metrics.json'
            actual=json.loads((dest/filename).read_text())
            expected=json.loads((Path('runs')/reference/filename).read_text())
            assert actual==expected,(reference,phase)
        print('Verified',reference,flush=True)
    print('All frozen scores match.')
if __name__=='__main__':main()
