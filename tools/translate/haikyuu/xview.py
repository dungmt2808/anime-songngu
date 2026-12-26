"""xview.py K [from to]: only the lines that do not come from a TV episode; "…" where TV lines were left out"""
import sys,re
from merge import R
from norm import norm
k=int(sys.argv[1]); a,b=(int(sys.argv[2]),int(sys.argv[3])) if len(sys.argv)>3 else (0,9999); d=f'{R}/.translate-work/Haikyuu-{k:04d}'
gap=False
for j,v in zip(open(d+'/lines.tsv'),open(d+'/draft.tsv')):
    j=j.rstrip('\n').split('\t'); v=v.rstrip('\n').split('\t'); i=int(j[0])
    if not a<=i<=b: continue
    if v[2]=='2': gap=True; continue
    ja=re.sub(r'（[^（）]+）\s*(/ )?','',j[3]).strip()
    if not re.search('[一-龥ぁ-んァ-ヶA-Za-z０-９]',ja) and v[1] or (len(ja)<8 and v[2]=='1' and v[1] and len(v[1])<14): continue
    if gap: print('…'); gap=False
    print(f"{i}\t{j[3].replace(' / ','/')}\t{norm(v[1]) or '???'}{'  ⚠' if v[1] and v[2]=='0' else ''}")
