"""xprep.py K...: like prep.py for the films and OVAs (map2.json); a line that a TV episode has too takes its finished Vietnamese (ok=2)"""
import sys,os,re,json,difflib,collections
from merge import clean_ja,clean_vi,assign,R
from hkfit import cues,best
from prep import tidy,draft
from xfit import ref,vi,nj,pairs
M=json.load(open('map2.json'))
def key(t): return nj(t).replace('/','')
TV=[]
for k in range(1,86):
    for j,v in zip(pairs(f'{R}/Haikyuu-SongNgu/Haikyuu-{k:04d}.ja.srt'),pairs(f'{R}/Haikyuu-SongNgu/Haikyuu-{k:04d}.vi.srt')): TV.append((key(j),v.replace('\n',' / '),j,k))
IDX=collections.defaultdict(list)
for n,x in enumerate(TV): IDX[x[0]].append(n)
if __name__=='__main__':
    for k in sys.argv[1:]:
        r=ref(k); c=cues(M[k][1]); o=best([x[0] for x in c],r)[0]; J=tidy([(a+o,b+o,clean_ja(t)) for a,b,t in c])
        C=[]
        if vi(k):
            C=cues(vi(k)); 
            if k=='89': C=C[:390]
            o=best([x[0] for x in C],r)[0]; C=[(a+o,b+o,clean_vi(t)) for a,b,t in C]
        g=assign(J,C); K=[key(t) for _,_,t in J]; hit=[None]*len(J)
        # certain places first: long lines that are only once on TV
        for i,x in enumerate(K):
            if len(x)>=6 and len(IDX.get(x,()))==1: hit[i]=IDX[x][0]
        def pos(i):
            L=[(abs(i-j),hit[j]+(i-j)) for j in range(max(0,i-25),min(len(K),i+26)) if hit[j] is not None]
            return min(L)[1] if L else None
        base=list(hit)
        for i,x in enumerate(K):
            if hit[i] is not None or not x: continue
            p=pos(i)
            if p is None: continue
            near=[n for n in IDX.get(x,()) if abs(n-p)<40]
            if near: base[i]=min(near,key=lambda n:abs(n-p)); continue
            w=[(difflib.SequenceMatcher(None,x,TV[n][0]).ratio(),n) for n in range(max(0,p-12),min(len(TV),p+13)) if TV[n][0]]
            if w and len(x)>=4 and max(w)[0]>=.8: base[i]=max(w)[1]
        hit=base; d=f'{R}/.translate-work/Haikyuu-{int(k):04d}'; os.makedirs(d,exist_ok=True); s=collections.Counter()
        with open(d+'/lines.tsv','w') as f, open(d+'/draft.tsv','w') as h:
            for i,(a,b,t) in enumerate(J):
                if hit[i] is not None: v,ok=TV[hit[i]][1],2
                else: v,ok=draft(t,' '.join(C[n][2] for n in g[i])); ok=int(ok)
                s[ok if v else 'none']+=1
                f.write(f'{i}\t{a:.2f}\t{b:.2f}\t{t}\n'); h.write(f'{i}\t{v}\t{ok}\t\n')
        print(k,len(J),dict(s))
