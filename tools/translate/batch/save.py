"""stdin: idx<TAB>text (♬ lines may be left out). Writes vi.tsv, runs apply.py, makes the review sheets."""
import os as _os; _R=_os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'../../..'))
import sys,re,subprocess,os
T=_R+'/tools/translate'; sys.path.insert(0,T)
from prep import load_lines
e=sys.argv[1]; name=f'Doraemon-{e}'; srt=f'{T}/../../Doraemon-SongNgu/{name}.ja.srt'; d=f'{T}/../../.translate-work/{name}'
os.makedirs(d,exist_ok=True)
vi={}
p=f'{d}/vi.tsv'
if '--part' in sys.argv and os.path.exists(p):
    for l in open(p,encoding='utf-8'):
        k,_,t=l.rstrip('\n').partition('\t'); vi[int(k)]=t
for l in sys.stdin:
    l=l.rstrip('\n')
    if not l.strip(): continue
    m=re.match(r'(\d+)[\t ]+(.*)',l)
    if not m: print('BAD LINE',l); continue
    if int(m[1]) in vi and '--part' not in sys.argv: print('TWICE',l)
    vi[int(m[1])]=m[2].strip()
for i,(_,_,t) in enumerate(load_lines(srt)):
    if i not in vi and re.fullmatch(r'[♬～~\s]+',t): vi[i]='♬～'
with open(p,'w',encoding='utf-8') as f: f.writelines(f'{i}\t{vi[i]}\n' for i in sorted(vi))
if '--more' in sys.argv: print('saved',len(vi)); sys.exit()
r=subprocess.run([sys.executable,'apply.py',srt],cwd=T,capture_output=True,text=True); print((r.stdout+r.stderr).strip()[-900:])
if os.path.exists(f'{d}/sheet-01.jpg'):
    print(subprocess.run([sys.executable,'review_sheets.py',name],cwd=T,capture_output=True,text=True).stdout.strip())
else: print('frames not ready')
