"""One command for a practice recording. Keep uncertain candidates separate."""
from pathlib import Path
import argparse,subprocess,json,sys
HERE=Path(__file__).resolve().parent

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('video',type=Path)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--slow-factor',type=int,choices=[1,2,4,8],default=1)
    parser.add_argument('--no-export',action='store_true')
    parser.add_argument('--no-review',action='store_true')
    parser.add_argument('--mute',action='store_true',help='Ignore sound for detection, retain it in exported clips')
    a=parser.parse_args()
    if not a.video.is_file():parser.error('Video file does not exist')
    if a.out.exists():parser.error('Destination already exists. Choose a new directory.')
    common=[a.video.resolve(),'--slow-factor',str(a.slow_factor)]
    if not a.no_export:common+=['--export']
    auto=a.out/'automatic'
    subprocess.run([sys.executable,HERE/'rangelab.py',*common,'--out',auto]+(['--mute'] if a.mute else []),check=True)
    decisions=json.loads((auto/'cuts.json').read_text())
    summary={'automatic':len(decisions['cuts']),'manual_review_only':0,'warnings':decisions['warnings']}
    if not decisions['cuts'] and not a.no_review:
        review=a.out/'review'
        subprocess.run([sys.executable,HERE/'review.py',*common,'--limit','3','--out',review],check=True)
        report=json.loads((review/'review.json').read_text())
        summary.update(manual_review_only=len(report['cuts']),raw_review_candidates=report['total_candidates'])
    (a.out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary))
if __name__=='__main__':main()
