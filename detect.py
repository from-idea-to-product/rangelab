"""Standalone video -> JSON and optional original-size clips. No dataset or benchmark dependencies."""
import argparse,json,subprocess,tempfile,time
from contextlib import contextmanager
from fractions import Fraction
from pathlib import Path
from hybrid import proposals,resolve
from programs import compile_policy
from robust import collect,choose

ROOT=Path(__file__).resolve().parent

def probe(movie):
    a=subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries',
        'stream=width,height,avg_frame_rate,r_frame_rate,nb_frames,duration:stream_side_data=rotation',
        '-of','json',str(movie)])
    streams=json.loads(a)['streams']
    if not streams:raise ValueError('No video track')
    return streams[0]
def ffmpeg(args):
    subprocess.run(['ffmpeg','-v','error','-nostdin','-n','-threads','2',*args],check=True)

@contextmanager
def timebase(movie,src,force=False,slow=1):
    """For variable frame rate, 60 fps, etc., resample *time* only for analysis."""
    rotation=sum(t.get('rotation',0) for t in src.get('side_data_list',[]))
    if not force and not rotation and slow==1 and src['avg_frame_rate']==src['r_frame_rate']=='30/1':
        yield movie
        return
    with tempfile.TemporaryDirectory(prefix='rangelab-') as tmp:
        q=Path(tmp)/'clock.mp4'
        streams=['-map','0:a:0?'] if slow==1 else ['-an']
        vf='fps=30' if slow==1 else f'settb=AVTB,setpts=(PTS-STARTPTS)/{slow},fps=30'
        ffmpeg(['-i',str(movie),'-map','0:v:0',*streams,'-vf',vf,
                '-c:v','libx264','-preset','veryfast','-crf','15','-threads','2',
                '-pix_fmt','yuv420p','-c:a','aac','-b:a','160k',str(q)])
        yield q

def detect(movie,policy=None,mute=False,force=False,slow=1):
    movie=Path(movie).resolve(strict=True)
    policy=policy or ROOT/'runs'/'final'/'strategy.json'
    decide=compile_policy(json.loads(Path(policy).read_text()))
    src=probe(movie)
    if slow not in (1,2,4,8):raise ValueError('Expected 1x, 2x, 4x or 8x slow motion')
    with timebase(movie,src,force,slow) as work:
        f,meta,track=collect(work,silent=mute)
        resampled=movie!=work
    proposals_found=proposals(f)
    selected=choose(f,decide)
    n=meta['frames'];clips=[]
    for i,(p,role,e) in enumerate(selected,1):
        start=max(0,p-63);end=min(n,p+49)
        clips.append(dict(id=i,frame=p,impact_s=p*slow/30,start=start,end_exclusive=end,
            start_s=start*slow/30,end_s=end*slow/30,chosen_signal=role,tee_sensor_px=track[p].tolist() if meta['center'] else None,
            evidence={k:round(v,5) for k,v in e.values.items()}))
    warnings=[]
    if meta['center'] is None:warnings.append('Could not establish a stable tee position.')
    if meta['lost']>n*.15:warnings.append('Frequent registration fallback. Inspect crops manually.')
    if not f['audio'].any():warnings.append('No audio evidence. Local confirmation requires repeated visual evidence.')
    return dict(source=src,slow_factor=slow,analysis_hz=30/slow,analysis_frames=n,resampled=resampled,
                decoded_size=[meta['width'],meta['height']],native_patch=meta['detail_side'],selected_track=meta['track_index'],
                warnings=warnings,proposals=len(proposals_found),cuts=clips)

def export(movie,folder,result):
    """Seek the original input. No spatial rescaling or forced rate on the exported file."""
    for row in result['cuts']:
        path=folder/('swing-%03d.mp4'%row['id'])
        ffmpeg(['-ss',f"{row['start_s']:.10f}",'-i',str(movie),
                '-t',f"{row['end_s']-row['start_s']:.10f}",'-map','0:v:0','-map','0:a:0?',
                '-c:v','libx264','-preset','veryfast','-crf','17','-threads','2','-pix_fmt','yuv420p',
                '-fps_mode','passthrough','-c:a','aac','-movflags','+faststart',str(path)])
        row['file']=path.name
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('movie',type=Path);p.add_argument('--out',type=Path,required=True,help='New result directory')
    p.add_argument('--export',action='store_true',help='Write MP4s at source dimensions')
    p.add_argument('--mute',action='store_true',help='Ignore audio during detection, preserve source audio in clips')
    p.add_argument('--slow-factor',type=int,choices=[1,2,4,8],default=1,help='Playback slowdown already baked into a slow-motion file. Never use this solely for high FPS.')
    p.add_argument('--normalize',action='store_true',help='Always resample the analysis stream to CFR 30')
    p.add_argument('--policy',type=Path,help='Generated strategy.json from a new run')
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False);start=time.perf_counter()
    result=detect(a.movie,a.policy,a.mute,a.normalize,a.slow_factor)
    elapsed=time.perf_counter()-start
    if a.export:export(a.movie,a.out,result)
    (a.out/'cuts.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(shots=len(result['cuts']),size=result['decoded_size'],resampled=result['resampled'],
        analysis_s=round(elapsed,3),total_s=round(time.perf_counter()-start,3),warnings=result['warnings'])))
if __name__=='__main__':main()
