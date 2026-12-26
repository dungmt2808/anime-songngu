import re,collections,pickle
from merge import *
sfx=collections.Counter(); names=collections.Counter(); inter=collections.Counter(); tot=miss=0
allE={}
for k in sorted(M,key=int):
    J,src=load(k); g={w:assign(J,C) for w,C in src.items()}; allE[k]=(J,src,g)
    for i,(a,b,t) in enumerate(J):
        tot+=1
        for p in t.split(' / '):
            m=re.match(r'^[（(]([^（）()]+)[）)](.*)$',p.strip())
            if m and not m[2].strip(): sfx[m[1]]+=1
            elif m: names[m[1]]+=1
        got=any(g[w][i] for w in g)
        body=re.sub(r'[（(][^（）()]+[）)]','',t).strip()
        if not got and body and not re.search('♪',t):
            miss+=1; inter[re.sub(r'[ 　]+',' ',body)]+=1
pickle.dump(allE,open('all.pkl','wb'))
print(tot,'cues; no VI at all (not sound):',miss)
print(len(sfx),sum(sfx.values()),len(names),sum(names.values()),len(inter))
open('sfx.txt','w').write('\n'.join(f'{k}\t{v}' for k,v in sfx.most_common()))
open('names.txt','w').write('\n'.join(f'{k}\t{v}' for k,v in names.most_common()))
open('inter.txt','w').write('\n'.join(f'{k}\t{v}' for k,v in inter.most_common()))
