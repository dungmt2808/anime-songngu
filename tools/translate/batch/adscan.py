import os as _os; _R=_os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'../../..'))
import sys,re,json,pysubs2,subprocess,os
from concurrent.futures import ThreadPoolExecutor
R=_R+'/'
S=_R+'/.translate-work/backup/quiz2/'; os.makedirs(S,exist_ok=True)
rep={x['id']:x for x in json.load(open(R+'.subsync-cache/doraemon-2005/report.json'))}
AD=re.compile(r'公開(まで|中)|ｄボタン|今夜もチャレンジ|今夜も ?どこでも|隠れているかな|しめきり|^見てね')
n=lambda e:e.plaintext.replace('\n','/').replace('　',' ').replace('。','｡')
jobs=[]
for i in sys.argv[1:]:
    p=f'{R}Doraemon-SongNgu/Doraemon-{i}.ja.srt'
    if not os.path.exists(p): continue
    ja=pysubs2.load(p); raw=pysubs2.load(R+'Doraemon-JA/'+rep[i]['subtitle'])
    J=[n(e) for e in ja]; W=[n(e) for e in raw]
    ads=[k for k,t in enumerate(J) if AD.search(t) and ja[k].start<1270e3]
    for k in ads:
        r=W.index(J[k]) if J[k] in W else -1
        nx=next((q for q in range(k+1,len(J)) if q not in ads),None)
        pv=next((q for q in range(k-1,-1,-1) if q not in ads),None)
        print(f'{i} [{k}] {ja[k].start/1000:.1f} {J[k]} | prev ends {ja[pv].end/1000:.1f} next[{nx}] {ja[nx].start/1000:.1f} {J[nx][:20]}')
        jobs.append((i,k,(ja[k].start+ja[k].end)/2000))
        if k+1 in ads: continue
        cand=[m for m in range(r+1,len(W)) if W[m]==J[nx]]
        if not cand: print('   next not in raw'); continue
        off=raw[cand[0]].start-ja[nx].start
        for m in range(r+1,cand[0]):
            t=(raw[m].start-off)/1000
            if t>=ja[pv].end/1000-1.5: print(f'   lost @{t:.1f}-{(raw[m].end-off)/1000:.1f} raw{m} {W[m]}')
def cut(j):
    i,k,t=j
    subprocess.run(['ffmpeg','-v','error','-y','-ss',f'{t:.2f}','-i',f'{R}Doraemon-SongNgu/Doraemon-{i}.mp4','-frames:v','1','-threads','1','-vf','scale=240:-1',f'{S}{i}-{k}.jpg'])
with ThreadPoolExecutor(4) as ex: list(ex.map(cut,jobs))
subprocess.run(['montage','-label','%t','-font','DejaVu-Sans','-pointsize','14']+[f'{S}{i}-{k}.jpg' for i,k,_ in jobs]+['-tile','6x','-geometry','+3+3',S+'m.jpg'])
