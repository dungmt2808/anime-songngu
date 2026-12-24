"""cards.py 0301 0302 ...: montage of the likely title cards (episode start + pauses in the middle)."""
import os as _os; _R=_os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'../../..'))
_os.makedirs(_R+'/.translate-work/backup/cards_b',exist_ok=True)
import os
import subprocess,sys,os,re
from concurrent.futures import ThreadPoolExecutor
from PIL import Image,ImageDraw
S=_R+'/.translate-work/backup/cards_b'
V=_R+'/Doraemon-SongNgu/Doraemon-%s.mp4'
def ts(s): h,m,r=s.split(':'); return int(h)*3600+int(m)*60+float(r.replace(',','.'))
jobs=[]
for e in sys.argv[1:]:
    b=re.findall(r'(\d\d:\d\d:\d\d,\d+) --> (\d\d:\d\d:\d\d,\d+)',open(V.replace('.mp4','.ja.srt')%e,encoding='utf-8-sig').read())
    b=[(ts(x),ts(y)) for x,y in b]
    g=sorted(((q[0]-p[1],p[1],q[0]) for p,q in zip(b,b[1:]) if 420<q[0]<1000),reverse=True)[:4]
    mid=[p[1] for p,q in zip(b,b[1:]) if q[0]-p[1]>5 and 600<q[0]<790]
    pts=[(e,3.5)]+[(e,t) for t in (677,680,683,686)]+[(e,m+3.2) for m in mid if not 673<m+3.2<689][:3]
    jobs.append(pts[:8])
def cut(j):
    f=f'{S}/{j[0]}-{j[1]:.0f}.jpg'
    subprocess.run(['ffmpeg','-v','error','-y','-ss',f'{j[1]:.2f}','-i',V%j[0],'-frames:v','1','-vf','scale=240:-1',f]); return f
with ThreadPoolExecutor(3) as p: it=iter(list(p.map(cut,[x for r in jobs for x in r]))); res=[[next(it) for _ in r] for r in jobs]
im=Image.new('RGB',(240*8,150*len(res)),'black'); d=ImageDraw.Draw(im)
for y,r in enumerate(res):
    for x,f in enumerate(r):
        if os.path.exists(f): im.paste(Image.open(f),(x*240,y*150))
        d.text((x*240+4,y*150+136),os.path.basename(f)[:-4],fill='yellow')
im.save(f'{S}/sheet.jpg',quality=88)
