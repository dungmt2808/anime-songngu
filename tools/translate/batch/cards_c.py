import subprocess,sys,os,re
from concurrent.futures import ThreadPoolExecutor
from PIL import Image,ImageDraw
import pathlib; R=str(pathlib.Path(__file__).resolve().parents[3]); S=R+'/.translate-work/backup/cards_c'; os.makedirs(S,exist_ok=True)
V=R+'/Doraemon-SongNgu/Doraemon-%s.mp4'
ts=lambda s:int(s[:2])*3600+int(s[3:5])*60+float(s[6:].replace(',','.'))
rows=[]
for a in sys.argv[2:]:
    e,lo,hi=a.split(':'); lo,hi=float(lo),float(hi)
    b=[(ts(x),ts(y)) for x,y in re.findall(r'(\d\d:\d\d:\d\d,\d+) --> (\d\d:\d\d:\d\d,\d+)',open(V.replace('.mp4','.ja.srt')%e,encoding='utf-8-sig').read())]
    pts=[];p=lo
    for x,y in b+[(hi,hi)]:
        x=min(x,hi)
        if x-p>3.5:
            t=p+1.2
            while t<x-.3: pts.append((e,t)); t+=2.6
        p=max(p,min(y,hi))
        if x>=hi: break
    rows.append(pts[:22])
def cut(j):
    f=f'{S}/{j[0]}-{j[1]:.0f}.jpg'
    subprocess.run(['ffmpeg','-v','error','-y','-ss',f'{j[1]:.2f}','-i',V%j[0],'-frames:v','1','-vf','scale=170:-1',f]); return f
with ThreadPoolExecutor(3) as p: res=[list(p.map(cut,r)) for r in rows]
L=[]
for r in res:
    for i in range(0,len(r),11): L.append(r[i:i+11])
im=Image.new('RGB',(170*11,108*len(L)),'black'); d=ImageDraw.Draw(im)
for y,r in enumerate(L):
    for x,f in enumerate(r):
        if os.path.exists(f): im.paste(Image.open(f),(x*170,y*108))
        d.text((x*170+3,y*108+96),os.path.basename(f)[:-4],fill='yellow')
im.save(S+'/'+sys.argv[1],quality=85); print(im.size)
