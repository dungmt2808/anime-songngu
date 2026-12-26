"""frame.py out.jpg K idx idx ... : one picture per line, to see who speaks"""
import sys,glob,subprocess,io
from PIL import Image,ImageDraw
from concurrent.futures import ThreadPoolExecutor
k=int(sys.argv[2]); f=glob.glob(glob.escape("../../Shirokuma/{B.O.Team} Shirokuma Cafe - %02d "%k)+"*.mkv")[0]
T={l.split("\t")[0]:l.split("\t") for l in open(f"{k:02}.tsv")}
def g(i):
    a,b=float(T[i][1]),float(T[i][2]); r=subprocess.run(["ffmpeg","-v","error","-ss",str((a+b)/2),"-i",f,"-frames:v","1","-an","-sn","-vf","scale=320:180","-f","image2pipe","-c:v","png","-"],capture_output=True)
    m=Image.open(io.BytesIO(r.stdout)).convert("RGB"); d=ImageDraw.Draw(m); d.rectangle((0,0,40,14),fill="black"); d.text((3,1),i,fill="yellow"); return m
with ThreadPoolExecutor(4) as p: L=list(p.map(g,sys.argv[3:]))
W=5; o=Image.new("RGB",(320*W,180*((len(L)+W-1)//W)))
for n,m in enumerate(L): o.paste(m,(320*(n%W),180*(n//W)))
o.save(sys.argv[1],quality=80)
