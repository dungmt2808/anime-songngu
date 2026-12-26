"""fix.py K [K2 ...] <<< idx<TAB>text : corrections over the draft, then the two .srt files. With several K the lines are "K:idx<TAB>text"."""
import sys,re,os
from merge import R
from norm import norm
sys.path.insert(0,R+'/tools/translate')
KANA=re.compile('[ぁ-んァ-ヶ一-龥]')
def ts(t): t=max(0,round(t*1000)); return f'{t//3600000:02d}:{t//60000%60:02d}:{t//1000%60:02d},{t%1000:03d}'
ks=[int(k) for k in sys.argv[1:]]; new={k:{} for k in ks}
for l in sys.stdin.read().splitlines() if not sys.stdin.isatty() else []:
    if not l.strip(): continue
    i,_,t=l.partition('\t'); k,_,i=i.rpartition(':'); new[int(k) if k else ks[0]][int(i)]=t.strip()
out=R+'/Haikyuu-SongNgu'; os.makedirs(out,exist_ok=True)
for k in ks:
    d=f'{R}/.translate-work/Haikyuu-{k:04d}'
    J=[l.rstrip('\n').split('\t') for l in open(d+'/lines.tsv')]; V=[l.rstrip('\n').split('\t') for l in open(d+'/draft.tsv')]
    for v in V: v[1]=norm(v[1])
    old={}
    if os.path.exists(d+'/fix.tsv'): old={int(l.split('\t')[0]):l.rstrip('\n').split('\t')[1] for l in open(d+'/fix.tsv')}
    old.update(new[k]); open(d+'/fix.tsv','w').writelines(f'{i}\t{t}\n' for i,t in sorted(old.items()))
    bad=[i for i in old if i>=len(J)]; ja=[];vi=[];n=0
    for j,v in zip(J,V):
        i=int(j[0]); t=old.get(i,v[1])
        if t=='-': continue                                  # not wanted
        if not t and '♪' in j[3] and not KANA.search(j[3]): t=j[3]
        if i in new[k] and '(' not in t[:1]:                 # keep the speaker tag when I left it out
            m=re.match(r'^(\([^()]+\) )',v[1]); t=(m[1] if m else '')+t
            old[i]=t
        if not t or KANA.search(t): bad.append((i,j[3],t)); continue
        n+=1; tm=f'{ts(float(j[1]))} --> {ts(float(j[2]))}'
        ja.append(f"{n}\n{tm}\n"+j[3].replace(' / ','\n')+'\n'); vi.append(f"{n}\n{tm}\n"+t.replace(' / ','\n')+'\n')
    open(d+'/fix.tsv','w').writelines(f'{i}\t{t}\n' for i,t in sorted(old.items()))
    open(f'{out}/Haikyuu-{k:04d}.ja.srt','w').write('\n'.join(ja)); open(f'{out}/Haikyuu-{k:04d}.vi.srt','w').write('\n'.join(vi))
    print(k,len(J),'lines, written',n,'fixed',len(old),'PROBLEMS' if bad else 'ok',bad[:40])
