"""Create the annotated synthetic review only after scoring. It is never a benchmark input."""
from pathlib import Path
import json,subprocess,sys,gzip,os
from functools import lru_cache
import numpy as np,cv2
from PIL import Image,ImageFont,ImageDraw
cv2.setNumThreads(1)
CJK=os.environ.get('RANGELAB_FONT','/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc')
NUM=os.environ.get('RANGELAB_LATIN','/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf')
@lru_cache(None)
def font(size,en=False):return ImageFont.truetype(NUM if en else CJK,size,index=0 if en else 2)
light='#EFF6ED';green='#BFF669';muted='#ADC2BE';faint='#61817F';red='#FFB37C'
def write(d,xy,t,size,c=light,en=False):d.text(xy,t,font=font(size,en),fill=c,anchor='lt')
def bgr(img):return cv2.cvtColor(np.array(img),cv2.COLOR_RGB2BGR)
def render(dest):
    sid='bay8291130';src='hd/media/'+sid+'.mp4'
    rows=json.load(gzip.open('runs/confirmation/test-records.json.gz'))['C']['hd/base/'+sid]
    targets=rows['targets'];gt=json.load(open('hd/truth/'+sid+'.json'))
    xy=gt['tee_px']
    first=json.load(gzip.open('runs/benchmark/test-records.json.gz'))['hybrid']['hd/base/'+sid]
    second=json.load(gzip.open('runs/followup/test-records.json.gz'))['B']['hd/base/'+sid]
    assert [len(r['windows']) for r in (first,second,rows)]==[0,2,3]
    canvas=Image.new('RGB',(1920,1080),'#0A1F22');draw=ImageDraw.Draw(canvas)
    write(draw,(42,31),'RANGELAB',31,green,True)
    write(draw,(422,28),'广角侧后方  ·  原始机位回放',32)
    write(draw,(1490,33),'BLENDER   /   1080p   30',25,muted,True)
    draw.rounded_rectangle([1448,100,1878,874],20,fill='#153336')
    write(draw,(1480,138),'同一视频，三版结果',32)
    write(draw,(1480,195),'主角实击命中数',23,muted)
    for i,(code,name,n) in enumerate([('A','初版融合',0),('B','多球位复核',2),('C','相对变化',3)]):
        y=260+101*i
        write(draw,(1480,y),code,28,green if i==2 else muted,True)
        write(draw,(1528,y),name,26)
        write(draw,(1740,y),f'{n} / 3',29,green if i==2 else light,True)
        draw.rounded_rectangle([1480,y+48,1842,y+56],4,fill='#335456')
        if n:draw.rounded_rectangle([1480,y+48,1480+120*n,y+56],4,fill=green if i==2 else muted)
    draw.line([1480,569,1842,569],fill=faint)
    write(draw,(1480,608),'C 版逐杆时间误差',26)
    for i,row in enumerate(targets):
        y=681+54*i
        write(draw,(1480,y),'%05.2f s'%(row['truth']/30),24,muted,True)
        write(draw,(1700,y),'%+d'%row['error']+' 帧',25,green if abs(row['error'])<=2 else red)
    write(draw,(42,922),'真值',24,muted);write(draw,(42,980),'C 版',24,green)
    X=lambda t:round(175+t/599*1680)
    for y in [934,992]:draw.line([X(0),y,X(599),y],fill='#3C5958',width=3)
    for hit in gt['player']:
        x=X(hit['plane'])
        draw.ellipse((x-8,926,x+8,942),fill=light if hit['impact'] is not None else red)
        write(draw,(x-25,892),'击球' if hit['impact'] is not None else '空挥',21,light if hit['impact'] is not None else red)
    for p,l,r in rows['windows']:
        draw.rounded_rectangle((X(l),984,X(r),1000),6,fill='#42634B')
        draw.line([X(p),975,X(p),1009],fill=green,width=5)
    write(draw,(175,1036),'浅绿色竖线标记预测时刻，色带表示导出的片段。画面标记均在评分后添加。',20,muted)
    base=bgr(canvas)
    badges=[]
    for t,text,c in [(0,'模拟练习场   /   20 秒连续视频',light),(45,'空挥   /   邻位击球，未切片',red),(112,'等待下一杆',light),
        (156,'第 1 杆   /   行人遮挡，C 版找回',green),(232,'等待下一杆',light),(284,'第 2 杆   /   精确命中',green),
        (366,'等待下一杆',light),(416,'第 3 杆   /   预测晚 5 帧',red),(507,'共导出 3 段   /   无误报',green)]:
        badge=Image.new('RGB',(640,59),'#0A1F22');d=ImageDraw.Draw(badge);write(d,(14,14),text,28,c)
        badges.append((t,bgr(badge)))
    cam=cv2.VideoCapture(src)
    cmd=['ffmpeg','-nostdin','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1920x1080','-r','30',
        '-i','pipe:0','-i',src,'-map','0:v:0','-map','1:a:0','-c:v','libx264','-preset','veryfast','-crf','17',
        '-pix_fmt','yuv420p','-threads','3','-c:a','copy','-movflags','+faststart',str(dest)]
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    for i in range(600):
        ok,frame=cam.read();assert ok
        out=base.copy()
        out[100:874,42:1418]=cv2.resize(frame,(1376,774),interpolation=cv2.INTER_LINEAR)
        out[113:172,58:698]=next(v for t,v in reversed(badges) if i>=t)
        if any(abs(i-e['plane'])<21 for e in gt['player']):
            u,v=round(42+xy[0]*1376/1920),round(100+xy[1]*774/1080)
            cv2.circle(out,(u,v),22,(25,32,18),5,cv2.LINE_AA)
            cv2.circle(out,(u,v),22,(122,250,185),2,cv2.LINE_AA)
        cv2.line(out,(X(i),919),(X(i),1016),(239,249,239),2,cv2.LINE_AA)
        cv2.putText(out,'%05.2f / 20 s'%(i/30),(1620,1050),cv2.FONT_HERSHEY_SIMPLEX,.9,(241,250,236),2,cv2.LINE_AA)
        if i==192:cv2.imwrite(str(Path(dest).with_suffix('.jpg')),cv2.resize(out,(960,540)))
        proc.stdin.write(out.tobytes())
    cam.release();proc.stdin.close();assert proc.wait()==0
if __name__=='__main__':render(sys.argv[1])
