import os as _os; _R=_os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'../../..'))
_os.chdir(_R+'/.translate-work')
import sys,glob,re,subprocess,pysubs2
# fill.py ids… : fill empty vi rows from identical Japanese lines already translated anywhere (+ extra.tsv ja<TAB>vi), apply when complete
A=_R+'/'
norm=lambda s:re.sub(r'\s+','',s.replace('\\N','/').replace('\n','/')).replace('｡','').replace('ウ～','ウッ')
def rd(p):
    return [l.rstrip('\n').split('\t',1) for l in open(p,encoding='utf8') if '\t' in l]
D={}
for d in glob.glob('raw/*/'):
    try: L=dict((x[0],x[-1].split('\t')[-1]) for x in rd(d+'lines.tsv')); V=dict((x[0],x[1]) for x in rd(d+'vi.tsv'))
    except Exception: continue
    for k,v in V.items():
        if v.strip() and k in L: D.setdefault(norm(L[k]),v)
try:
    for a,b in rd('extra.tsv'): D[norm(a)]=b
except FileNotFoundError: pass
for e in sys.argv[1:]:
    j=pysubs2.load(f'{A}Doraemon-SongNgu/Doraemon-{e}.ja.srt'); p=f'Doraemon-{e}/vi.tsv'; R=rd(p); miss=[]
    for r in R:
        if not r[1].strip():
            t=j[int(r[0])].plaintext
            v=D.get(norm(t))
            if v: r[1]=v
            else: miss.append((r[0],round(j[int(r[0])].start/1000),t.replace('\n',' / ')))
    open(p,'w',encoding='utf8').write(''.join('\t'.join(r)+'\n' for r in R))
    if miss:
        for m in miss: print('M',e,*m,sep='\t')
    else:
        o=subprocess.run(['python3.11','../tools/translate/apply.py',f'{A}Doraemon-SongNgu/Doraemon-{e}.ja.srt'],capture_output=True,text=True)
        print('OK',e,(o.stdout+o.stderr).strip().splitlines()[-1][:90])
