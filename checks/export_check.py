"""Verify the actual exported byte streams. Run with release root as cwd."""
from pathlib import Path
import json,subprocess
def video(file):
    return json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0',
      '-count_frames','-show_entries','stream=width,height,nb_read_frames,r_frame_rate,duration','-of','json',str(file)]))['streams'][0]
def check(root=Path('examples')):
    for name,fps,n in [('b-30',30,3),('b-60',60,3),('b-cuts',30,2)]:
        folder=root/name
        report=json.loads((folder/'cuts.json').read_text())
        assert report['decoded_size']==[1920,1080] and report['native_patch']==96
        assert len(report['cuts'])==n
        for c in report['cuts']:
            file=folder/c['file'];info=video(file)
            assert int(info['nb_read_frames'])==(c['end_exclusive']-c['start'])*fps//30
            assert (info['width'],info['height'],info['r_frame_rate'])==(1920,1080,f'{fps}/1')
            print(name,c['file'],c['frame'],info['nb_read_frames'],'frames',info['r_frame_rate'])
if __name__=='__main__':check()
