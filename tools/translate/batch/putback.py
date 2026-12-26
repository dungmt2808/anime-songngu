"""putback.py ID:rawidx,rawidx…[-srtidx,…] … : put dropped dialogue (found by lost.py) back, on the offset of the line before it (`rawidx>`: of the line after it, as lost.py prints); -srtidx removes lines."""
import os as _os; _R=_os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'../../..'))
import sys,re,json,os,subprocess,shutil,pysubs2
R=_R+'/'; W=R+'.translate-work/'; S=_R+'/.translate-work/backup/putback/'; os.makedirs(S,exist_ok=True)
rep={x['id']:x for x in json.load(open(R+'.subsync-cache/doraemon-2005/report.json'))}
n=lambda e:re.sub(r'[\s　]+','',e.plaintext.replace('\n','/')).replace('。','｡')
rd=lambda p:{int(l.split('\t')[0]):l.rstrip('\n').split('\t',1)[1] for l in open(p,encoding='utf-8') if '\t' in l and l.split('\t')[0].isdigit()}
for a in sys.argv[1:]:
    i,_,r=a.partition(':'); r,_,cut=r.partition('-'); aft={int(x[:-1]) for x in r.split(',') if x.endswith('>')}; add=[int(x.rstrip('>')) for x in r.split(',') if x]; cut=[int(x) for x in cut.split(',') if x]
    p=f'{R}Doraemon-SongNgu/Doraemon-{i}.ja.srt'; v=f'{W}Doraemon-{i}/vi.tsv'
    ja=pysubs2.load(p); vi=rd(v); assert len(vi)==len(ja),(i,len(vi),len(ja))
    shutil.copy(p,f'{S}{i}.srt'); shutil.copy(v,f'{S}{i}.tsv')
    sub=rep[i]['subtitle']; raw=pysubs2.load(R+'Doraemon-JA/'+sub); rp=f'{W}raw/{os.path.splitext(sub)[0]}/vi.tsv'; rv=rd(rp) if os.path.exists(rp) else {}   # other copy of the file was translated: fill the text by hand
    T={}
    for e in ja: T.setdefault(n(e),[]).append(e.start/1000)
    off={}
    for k,e in enumerate(raw):
        for t in T.get(n(e),[]):
            if any(abs(e.start/1000-t-s[2])<2.5 for s in rep[i]['segments']): off[k]=e.start/1000-t; break
    items=[(e,vi[k]) for k,e in enumerate(ja) if k not in cut]
    for m in add:
        b=[q for q in off if q<m and q not in add and m not in aft]; o=off[max(b) if b else min(q for q in off if q>m and q not in add)]*1000
        x=ja[0].copy(); x.start=int(raw[m].start-o); x.end=int(min(raw[m].end-o,x.start+7000)); x.text=raw[m].text
        t=rv.get(m,''); items.append((x,t)); print(i,round(x.start/1000,1),n(raw[m]),'|',t)
    items.sort(key=lambda t:t[0].start)
    for (x,_),(y,_) in zip(items,items[1:]):
        if x.end>y.start: x.end=y.start
    ja.events=[e for e,_ in items]; ja.save(p)
    open(v,'w',encoding='utf-8').write(''.join(f'{k}\t{t}\n' for k,(_,t) in enumerate(items)))
    r=subprocess.run(['python3.11',R+'tools/translate/apply.py',p],capture_output=True,text=True,cwd=W)
    print(i,(r.stdout+r.stderr).strip().split('\n')[-1][:60])
