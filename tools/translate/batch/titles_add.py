"""titles_add.py < rows : put new `id<TAB>name<TAB>desc` rows before the last comment line of titles/Doraemon.tsv (an existing id is replaced)"""
import sys,pathlib
p=pathlib.Path(__file__).resolve().parents[2]/'player/titles/Doraemon.tsv'; t=open(p,encoding='utf-8').read()
rows=[l for l in sys.stdin.read().splitlines() if l.strip()]
for r in rows: assert len(r.split('\t'))==3,r
ids={r.split('\t')[0] for r in rows}; L=[l for l in t.splitlines() if l.split('\t')[0] not in ids]
k=max(i for i,l in enumerate(L) if l.startswith('# id<TAB>')); L[k:k]=rows
open(p,'w',encoding='utf-8').write('\n'.join(L)+'\n'); print(len(rows),'rows; total',sum(1 for l in L if l[:1].isdigit()))
