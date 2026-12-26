"""rawmiss.py 577 [a b]: lines of 'Doraemon 577.srt' that have no translation yet (… = already filled)"""
import sys
d=f'{__import__("pathlib").Path(__file__).resolve().parents[3]}/.translate-work/raw/Doraemon {sys.argv[1]}'; a,b=(int(x) for x in (sys.argv[2:4] or (0,9999)))
L=[l.rstrip('\n').split('\t') for l in open(d+'/lines.tsv',encoding='utf-8')]
try: V=dict(l.rstrip('\n').split('\t',1) for l in open(d+'/vi.tsv',encoding='utf-8'))
except FileNotFoundError: V={}
p=None; gap=False
for i,s,t in L:
    if not a<=int(i)<=b: continue
    s=float(s)
    if V.get(i): 
        if not gap: print('…')
        gap=True; p=s; continue
    if p is not None and s-p>=9: print('--')
    gap=False; p=s; print(i,t.replace('\u3000',' ').replace('｡','。').replace('･','・').replace('｢','「').replace('｣','」'),sep='\t')
