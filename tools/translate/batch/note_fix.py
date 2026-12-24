"""note_fix.py 0475 …: pure ♬ lines in vi.tsv become the same as in the Japanese file, then apply."""
import os as _os; _R=_os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'../../..'))
import sys,re,subprocess
T=_R+'/tools/translate'; sys.path.insert(0,T)
from prep import load_lines
for e in sys.argv[1:]:
    srt=f'{T}/../../Doraemon-SongNgu/Doraemon-{e}.ja.srt'; p=f'Doraemon-{e}/vi.tsv'
    V=dict(l.rstrip('\n').split('\t',1) for l in open(p,encoding='utf8') if '\t' in l)
    for i,(_,_,t) in enumerate(load_lines(srt)):
        if re.fullmatch(r'[♬♪～~\s]+',t): V[str(i)]=t
    open(p,'w',encoding='utf8').writelines(f'{k}\t{V[k]}\n' for k in sorted(V,key=int))
    r=subprocess.run([sys.executable,'apply.py',srt],cwd=T,capture_output=True,text=True); print(e,(r.stdout+r.stderr).strip()[-160:])
