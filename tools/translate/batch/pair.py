import os as _os; _R=_os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'../../..'))
_os.chdir(_R+'/.translate-work')
import sys,pysubs2
# pair.py ID a-b … : idx sec JA | VI(vi.tsv)
e=sys.argv[1]; j=pysubs2.load(f'../Doraemon-SongNgu/Doraemon-{e}.ja.srt'); v=dict(l.rstrip('\n').split('\t',1) for l in open(f'Doraemon-{e}/vi.tsv',encoding='utf8') if '\t' in l)
for r in sys.argv[2:]:
    a,b=(r.split('-')+[r])[:2]
    for k in range(int(a),int(b)+1): print(e,k,round(j[k].start/1000,1),j[k].plaintext.replace('\n','/'),'|',v.get(str(k)))
