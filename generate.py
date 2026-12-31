"""Generate one or many continuous recordings. No ML or network access."""
from pathlib import Path
import json, os, subprocess, wave, argparse, concurrent.futures
import numpy as np
from scipy.signal import butter, sosfilt
from simulator.plan import generate
RENDER=Path(__file__).resolve().parent/'simulator'/'render.py'
RATE=24000

def ambience(d,output):
    """Wind, cloth, club swishes, contact transients and unrelated taps.
    This is a procedural sound design model, not an acoustic room solver."""
    rng=np.random.default_rng(9317+d['seed'])
    R=rng.uniform
    def noise(count,low,high):
        y=sosfilt(butter(2,[low,high],fs=RATE,btype='bandpass',output='sos'),rng.normal(size=count))
        return y/(np.std(y)+1e-8)
    n=round(d['frames']*RATE/d['fps'])
    audio=d['noise']*(.80*noise(n,25,520)+.37*noise(n,240,8200))
    def put(t,wav):
        k=round(t*RATE)
        if k>=n or k+len(wav)<=0:return
        lo=max(0,k);hi=min(n,k+len(wav))
        audio[lo:hi]+=wav[lo-k:hi-k]
    def impact(t,amp):
        # Both bays and incidental taps share the same family of impacts.
        u=np.arange(round(.158*RATE))/RATE
        pop=noise(len(u),R(240,1450),R(5300,10200))*np.exp(-u/R(.004,.017))
        ping=np.sin(2*np.pi*R(1650,5050)*u)*np.exp(-u/R(.008,.04))
        thud=np.sin(2*np.pi*R(70,190)*u)*np.exp(-u/.023)
        fx=amp*(pop*.61+ping*.62+thud*.35)
        put(t,fx);put(t+R(.035,.104),fx*R(.06,.22))
    for e in d['player']+d['neighbor']:
        near=e['actor']=='player'
        t=e['plane']/d['fps']+R(-.016,.024)+(.011 if near else .019)
        swish=noise(round(.5*RATE),100,3500)
        gain=R(.009,.031)*(1 if near else .50)
        put(t-.25,gain*swish*np.exp(-((np.arange(len(swish))/RATE-.24)/.056)**2))
        if e['impact'] is not None:
            amp=R(.19,.63) if near else R(.08,.45)
            if e['quiet']:amp*=R(.035,.18)
            impact(t,amp)
        elif e['scuff']:impact(t+R(-.04,.03),R(.02,.26))
    for f in d['ambient']:impact(f/d['fps'],R(.045,.31))
    for e in d['walks']:
        for i in range(-3,4):
            t=e['center']/d['fps']+i*.45
            put(t,noise(4200,45,530)*.023*np.exp(-np.arange(4200)/1450))
    with wave.open(str(output),'wb') as out:
        out.setnchannels(1);out.setsampwidth(2);out.setframerate(RATE)
        out.writeframes((np.tanh(audio)*30400).astype('<i2').tobytes())

def encode(root,sid,keep):
    d=json.loads((root/'truth'/f'{sid}.json').read_text())
    tmp=root/'work'/sid
    assert len(list(tmp.glob('f????.png')))==d['frames'],f'Incomplete render of {sid}'
    wav=tmp/'fx.wav';ambience(d,wav)
    (root/'media').mkdir(exist_ok=True)
    movie=tmp/'recording.mp4'
    subprocess.run(['ffmpeg','-v','error','-nostdin','-y','-framerate',str(d['fps']),'-start_number','1',
        '-i',str(tmp/'f%04d.png'),'-i',str(wav),'-c:v','libx264','-crf',str(d['crf']),'-preset','veryfast',
        '-pix_fmt','yuv420p','-threads','2','-c:a','aac','-b:a','80k','-movflags','+faststart',str(movie)],check=True)
    movie.replace(root/'media'/f'{sid}.mp4')
    if not keep:
        for frame in tmp.glob('f????.png'):frame.unlink()
        wav.unlink()
    print('Encoded',sid,flush=True)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--output',type=Path,required=True,help='Use a separate directory for new data')
    ap.add_argument('--only',nargs='+',help='IDs from split.json')
    ap.add_argument('--jobs',type=int,default=1);ap.add_argument('--threads',type=int,default=3)
    ap.add_argument('--blender',default='blender');ap.add_argument('--keep-frames',action='store_true')
    ap.add_argument('--encode-only',action='store_true');ap.add_argument('--save-all',action='store_true')
    ap.add_argument('--force',action='store_true',help='Replace existing recordings of the selected IDs')
    ap.add_argument('--existing-plans',action='store_true',help='Use custom plans and split in the output directory')
    args=ap.parse_args()
    root=args.output.resolve()
    if not args.encode_only and not args.existing_plans:
        if (root/'split.json').exists() and not args.force:
            ap.error('Output already initialized. Use --existing-plans to resume or a new directory.')
        generate(root)
    split=json.loads((root/'split.json').read_text());all_ids=sum(split.values(),[])
    if args.only and not set(args.only)<=set(all_ids):ap.error('Unknown session ID')
    def run(sid):
        if (root/'media'/f'{sid}.mp4').exists() and not args.force:
            print('Already present',sid,flush=True);return
        if not args.encode_only:
            (root/'work').mkdir(exist_ok=True)
            cmd=[args.blender,'-b','--factory-startup','-t',str(args.threads),'--python-exit-code','1',
                 '-P',str(RENDER),'--',str(root),sid]
            if args.save_all or sid==split['test'][0]:cmd.append('--save')
            log=root/'work'/f'{sid}.log'
            with open(log,'wb') as fp:
                print('Rendering',sid,flush=True)
                subprocess.run(cmd,env={**os.environ,'LP_NUM_THREADS':str(args.threads)},stdout=fp,stderr=subprocess.STDOUT,check=True)
        encode(root,sid,args.keep_frames)
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        list(pool.map(run,args.only or all_ids))
if __name__=='__main__':main()
