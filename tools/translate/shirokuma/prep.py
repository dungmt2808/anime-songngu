"""prep.py: all 50 Shirokuma episodes -> NN.tsv (idx start end japanese), from the fan .ja.srt; starts snapped to the subtitle track inside the video"""
import re,os,bisect,unicodedata
S="ass"   # NN.ass: the subtitle track of each .mkv (ffmpeg -i X.mkv -map 0:s:0 NN.ass)
def ts(x): h,m,s=x.replace(",",".").split(":"); return int(h)*3600+int(m)*60+float(s)
CRED=re.compile(r"字幕|諸神|诸神|kamigami|翻译|翻譯|校对|时间轴|后期|日听")
def clean(t):
    t=re.sub(r"\{[^}]*\}","",t); t=unicodedata.normalize("NFC",t)
    t=" / ".join(x for x in (re.sub(r"[ 　]{2,}|　"," ",y.strip()) for y in t.split("\n")) if x)
    return t.strip()
tot=0
for k in range(1,51):
    A=[]
    for l in open(f"{S}/{k:02}.ass",encoding="utf8",errors="replace"):
        if l.startswith("Dialogue"): p=l.split(",",9); A.append((ts(p[1]),ts(p[2])))
    A=sorted(set(A)); st=[a for a,_ in A]
    raw=open(f"../../Phu-de/Nhat/Shirokuma-50-Haikyu-85-JA/Shirokuma/EP{k:02}.ja.srt",encoding="utf-8-sig").read().replace("\r","")
    J=[]
    for m in re.finditer(r"(\d+:\d\d:\d\d,\d+) --> (\d+:\d\d:\d\d,\d+)\n(.*?)(?=\n\n+\d+\n\d+:\d\d|\Z)",raw,re.S):
        if CRED.search(m[3]): continue
        t=clean(m[3])
        if t: J.append([ts(m[1]),ts(m[2]),t])
    J.sort(key=lambda x:x[0]); R=[]
    for a,b,t in J:
        if R and a-R[-1][0]<.35:
            if t not in R[-1][2]: R[-1][2]+=" / "+t
            R[-1][1]=max(R[-1][1],b); continue
        R.append([a,b,t])
    for r in R:                                            # snap
        i=bisect.bisect(st,r[0]); c=min((x for x in A[max(0,i-3):i+3]),key=lambda x:abs(x[0]-r[0]),default=None)
        if c and abs(c[0]-r[0])<.45:
            r[0]=c[0]
            if abs(c[1]-r[1])<.6 or r[1]-r[0]<.3: r[1]=c[1]
    for i,r in enumerate(R):
        need=min(.9+.09*len(r[2]),5)
        nx=R[i+1][0] if i+1<len(R) else 1e9
        if r[1]-r[0]<.5: r[1]=r[0]+need
        if r[1]-r[0]<min(1.0,need): r[1]=r[0]+min(1.0,need)
        r[1]=min(r[1],nx) if nx>r[0]+.3 else r[1]
    open(f"{k:02}.tsv","w").write("".join(f"{i}\t{a:.2f}\t{b:.2f}\t{t}\n" for i,(a,b,t) in enumerate(R)))
    tot+=len(R); bad=[i for i,r in enumerate(R) if r[1]-r[0]<.4]
    print(k,len(R),"short",bad,"first %.0f last %.0f"%(R[0][0],R[-1][1]),end=" | ")
print(tot)
