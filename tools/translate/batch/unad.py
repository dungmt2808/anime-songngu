"""unad.py ID[-idx,idx…][+rawidx,rawidx…] … : remove quiz/film-ad lines from ID.ja.srt, put back the dialogue they hid, renumber vi.tsv, apply.
Run adscan2.py first: it prints the lines and what was lost under them."""
import os as _os; _R=_os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'../../..'))
import sys,re,json,os,subprocess,shutil,pysubs2
R=_R+'/'; W=R+'.translate-work/'
S=_R+'/.translate-work/backup/unad/'; os.makedirs(S,exist_ok=True)
rep={x['id']:x for x in json.load(open(R+'.subsync-cache/doraemon-2005/report.json'))}
AD=re.compile(r'公開(まで|中)|ｄボタン|ラッキーマンボウが飛び出す|今夜もチャレンジ|今夜も ?どこでも|隠れているかな|しめきり|^見てね')
n=lambda e:e.plaintext.replace('\n','/').replace('　',' ').replace('。','｡')
rd=lambda p:{int(l.split('\t')[0]):l.rstrip('\n').split('\t',1)[1] for l in open(p,encoding='utf-8') if '\t' in l and l.split('\t')[0].isdigit()}
for a in sys.argv[1:]:
    # ID-3,4: remove just these srt lines (the quiz itself is in many videos)
    i,_,add=a.partition('+'); i,_,cut=i.partition('-'); cut=[int(x) for x in cut.split(',') if x]; add=[int(x) for x in add.split(',') if x]
    p=f'{R}Doraemon-SongNgu/Doraemon-{i}.ja.srt'; v=f'{W}Doraemon-{i}/vi.tsv'
    ja=pysubs2.load(p); vi=rd(v); assert len(vi)==len(ja),(i,len(vi),len(ja))
    if not os.path.exists(f'{S}{i}.srt'): shutil.copy(p,f'{S}{i}.srt'); shutil.copy(v,f'{S}{i}.tsv')
    sub=rep[i]['subtitle']; raw=pysubs2.load(R+'Doraemon-JA/'+sub); rv=rd(f'{W}raw/{os.path.splitext(sub)[0]}/vi.tsv') if add else {}
    N=[n(e) for e in raw]
    items=[(e,vi[k]) for k,e in enumerate(ja) if not(k in cut if cut else AD.search(n(e)) and e.start<1270e3)]
    gone=len(ja)-len(items)
    for m in add:
        # offset of the next raw line that is in the episode
        q=next(q for q in range(m+1,len(raw)) if q not in add and sum(n(e)==N[q] for e,_ in items)==1 and N.count(N[q])==1 and len(N[q])>4)
        ref=next(e for e,_ in items if n(e)==N[q]); off=raw[q].start-ref.start
        x=raw[m].copy(); x.start-=off; x.end-=off
        tpl=ref.copy(); tpl.start,tpl.end,tpl.text=x.start,min(x.end,x.start+7000),raw[m].text
        items.append((tpl,rv[m])); print(i,'back',round(tpl.start/1000,1),N[m],'|',rv[m])
    items.sort(key=lambda t:t[0].start)
    for (x,_),(y,_) in zip(items,items[1:]):
        if x.end>y.start: x.end=y.start
    ja.events=[e for e,_ in items]; ja.save(p)
    open(v,'w',encoding='utf-8').write(''.join(f'{k}\t{t}\n' for k,(_,t) in enumerate(items)))
    r=subprocess.run(['python3.11',R+'tools/translate/apply.py',p],capture_output=True,text=True,cwd=W)
    print(i,f'-{gone} +{len(add)}',(r.stdout+r.stderr).strip().split('\n')[-1])
