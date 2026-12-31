"""RangeLab. Cut swings from a video. Review candidates are never added to the detections."""
import argparse,json,time,sys
from pathlib import Path
from detect import timebase,export,probe,ROOT
from programs import compile_policy
from robust import collect
from occupancy import select

def analyze(movie,strategy,mute=False,force=False,slow=1):
    movie=Path(movie).resolve(strict=True)
    decide=compile_policy(json.loads(Path(strategy).read_text()))
    src=probe(movie)
    if slow not in (1,2,4,8):raise ValueError('Invalid slow-motion playback factor')
    with timebase(movie,src,force,slow) as temp:
        f,meta,track=collect(temp,silent=mute)
        resampled=temp!=movie
    n=len(f['body']);cuts=[]
    for i,(p,k,e) in enumerate(select(f,decide),1):
        start=max(0,p-63);end=min(n,p+49)
        cuts.append(dict(id=i,frame=p,impact_s=p*slow/30,start=start,end_exclusive=end,
             start_s=start*slow/30,end_s=end*slow/30,chosen_signal=k,
             tee_sensor_px=track[p].tolist() if meta['center'] else None,
             evidence={key:round(v,5) for key,v in e.values.items()}))
    warnings=[]
    if meta['center'] is None:warnings.append('No reliable tee. Motion-only suggestions may include rehearsals.')
    if meta['lost']>n*.15:warnings.append('Frequent tracking fallback. Inspect visually.')
    if not f['audio'].any():warnings.append('No audio evidence. Weak shots may be missed.')
    if not cuts:warnings.append('No automatic clips. Consider review.py on a fixed-camera recording.')
    return dict(version='C',source=src,slow_factor=slow,analysis_hz=30/slow,analysis_frames=n,
      resampled=resampled,decoded_size=[meta['width'],meta['height']],native_patch=meta['detail_side'],
      selected_track=meta['track_index'],warnings=warnings,cuts=cuts)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('video',type=Path)
    ap.add_argument('--out',type=Path,required=True,help='New directory, never overwritten')
    ap.add_argument('--policy',type=Path,default=ROOT/'runs/final/strategy.json')
    ap.add_argument('--export',action='store_true',help='Export at original video size, including source audio if present')
    ap.add_argument('--mute',action='store_true',help='Ignore audio during analysis only')
    ap.add_argument('--normalize',action='store_true',help='Force 30 Hz analysis for irregular time stamps')
    ap.add_argument('--slow-factor',type=int,choices=[1,2,4,8],default=1,help='Baked-in slow motion, leave at 1 for real-time 60 fps')
    a=ap.parse_args()
    if a.out.exists():ap.error('Choose a fresh output directory')
    start=time.perf_counter()
    result=analyze(a.video,a.policy,a.mute,a.normalize,a.slow_factor)
    seconds=time.perf_counter()-start
    a.out.mkdir(parents=True,exist_ok=False)
    (a.out/'cuts.json').write_text(json.dumps(result,indent=2)+'\n')
    if a.export:
        export(a.video.resolve(),a.out,result)
        (a.out/'cuts.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(shots=len(result['cuts']),size=result['decoded_size'],analysis_s=round(seconds,3),
       total_s=round(time.perf_counter()-start,3),warnings=result['warnings'])))
if __name__=='__main__':main()
