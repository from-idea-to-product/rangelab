"""Flatten the event labels into a single CSV for spreadsheets."""
from pathlib import Path
import csv,json,sys

def write(root):
    with open(root/'events.csv','w',newline='') as f:
        writer=csv.writer(f)
        frames=['address','takeaway','top','plane','impact','finish']
        writer.writerow(['split','session','view','hand','actor','kind','target',*frames,'plane_s','impact_s','quiet','scuff','player_blocked_at_plane','face_gap_m'])
        for phase,ids in json.loads((root/'split.json').read_text()).items():
            for sid in ids:
                d=json.loads((root/'truth'/f'{sid}.json').read_text())
                for e in sorted(d['player']+d['neighbor'],key=lambda e:e['plane']):
                    writer.writerow([phase,sid,d['view'],'right' if d['hand']==1 else 'left',e['actor'],e['kind'],
                        int(e['actor']=='player' and e['impact']!=None),*[e[key] for key in frames],
                        e['times_s']['plane'],e['times_s']['impact'],int(e['quiet']),int(e['scuff']),
                        '|'.join(e['walker_occludes_player']),e['gap_m']])
if __name__=='__main__':write(Path(sys.argv[1]) if len(sys.argv)>1 else Path('.'))
