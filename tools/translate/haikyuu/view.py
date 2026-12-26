"""view.py K [from to]: japanese and draft side by side, only the lines worth reading"""
import sys,re
from merge import R
from norm import norm
k=int(sys.argv[1]); a,b=(int(sys.argv[2]),int(sys.argv[3])) if len(sys.argv)>3 else (0,9999)
d=f'{R}/.translate-work/Haikyuu-{k:04d}'
J=[l.rstrip('\n').split('\t') for l in open(d+'/lines.tsv')]; V=[l.rstrip('\n').split('\t') for l in open(d+'/draft.tsv')]
for v in V: v[1]=norm(v[1])
for j,v in zip(J,V):
    i=int(j[0]); 
    if not a<=i<=b: continue
    ja=re.sub(r'（[^（）]+）\s*(/ )?','',j[3]).strip()
    if not re.search('[一-龥ぁ-んァ-ヶA-Za-z０-９]',ja) or (len(ja)<8 and v[2]=='1' and v[1] and len(v[1])<12): continue
    tags=[t for t in re.findall('（([^（）]+)）',j[3])]
    t=j[3].replace(' / ','/') if v[2]=='0' else ja.replace(' / ','/')
    print(f"{i}\t{t}\t{v[1] or '??? '+v[3]}{'  ⚠' if v[1] and v[2]=='0' else ''}")
