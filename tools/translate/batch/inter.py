"""inter2.py FROM TO: lines that sit in an episode with another time offset than both neighbours (a corner or advert laid over the story)."""
import json,pysubs2,sys,re,os
R=os.path.abspath(os.path.dirname(os.path.abspath(__file__))+('/..' if os.path.basename(os.path.dirname(os.path.abspath(__file__)))=='.translate-work' else '/../../..'))+'/'
rep={x['id']:x for x in json.load(open(R+'.subsync-cache/doraemon-2005/report.json'))}
n=lambda e:re.sub(r'[\s　]','',e.plaintext); ts=lambda m:f'{m//60000:02d}:{m//1000%60:02d}'
for k in range(int(sys.argv[1]),int(sys.argv[2])+1):
    i=f'{k:04d}'; p=R+f'Doraemon-SongNgu/Doraemon-{i}.ja.srt'
    if i not in rep or not rep[i].get('subtitle') or not os.path.exists(p): continue
    try: ja=pysubs2.load(p); raw=pysubs2.load(R+'Doraemon-JA/'+rep[i]['subtitle'])
    except Exception as x: print(i,'ERR',x); continue
    N=[n(e) for e in raw]; J=[n(e) for e in ja]
    L=[(a,(raw[N.index(t)].start-ja[a].start)/1000) for a,t in enumerate(J) if N.count(t)==1 and J.count(t)==1 and len(t)>2]
    runs=[]
    for a,o in L:
        if runs and abs(runs[-1][1]-o)<4: runs[-1][2].append(a)
        else: runs.append([a,o,[a]])
    isl=[r for x,r,y in zip(runs,runs[1:],runs[2:]) if abs(x[1]-y[1])<4 and abs(r[1]-x[1])>8]
    if isl: print(i,len(ja),'runs',len(runs),[(ts(ja[r[2][0]].start),len(r[2]),round(r[1]),r[2][:4],J[r[2][0]][:20]) for r in isl][:8])
