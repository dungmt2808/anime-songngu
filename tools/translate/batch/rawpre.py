"""rawpre.py 577 …: fill a subtitle file's vi.tsv with stories already translated in episodes (reruns); needs rawshow first"""
import os as _os; _R=_os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'../../..'))
import sys,os,glob,collections,difflib
R=_R; sys.path.insert(0,R+'/tools/translate')
from remap import clean
from prep import load_lines
from apply import read_vi
def ep(e): return [clean(t.replace('\n',' / ')) for *_,t in load_lines(f'{R}/Doraemon-SongNgu/Doraemon-{e}.ja.srt')]
E={os.path.basename(p)[9:13]:ep(os.path.basename(p)[9:13]) for p in glob.glob(R+'/Doraemon-SongNgu/Doraemon-0*.ja.srt')}
own=collections.defaultdict(set)
for e,L in E.items():
    for x in L:
        if len(x)>=8: own[x].add(e)
for k in sys.argv[1:]:
    p=f'{R}/Doraemon-JA/Doraemon {k}.srt'; L=load_lines(p); one=[t.replace('\n',' / ') for *_,t in L]; B=[clean(t) for t in one]
    d=f'{R}/.translate-work/raw/Doraemon {k}'; os.makedirs(d,exist_ok=True)
    open(f'{d}/lines.tsv','w',encoding='utf-8').writelines(f'{i}\t{s:.1f}\t{t}\n' for i,((s,_,_),t) in enumerate(zip(L,one)))
    c=collections.Counter(o for x in B if len(x)>=8 for o in own[x]); out={}
    for o,n in c.most_common(2):
        if n<25: continue
        vi=read_vi(f'{R}/.translate-work/Doraemon-{o}/vi.tsv')
        for op,a,b,x,y in difflib.SequenceMatcher(None,E[o],B,autojunk=False).get_opcodes():
            if op=='equal' and b-a>=2:
                for i in range(b-a):
                    if vi.get(a+i): out.setdefault(x+i,vi[a+i])
    if out and not os.path.exists(f'{d}/vi.tsv'): open(f'{d}/vi.tsv','w',encoding='utf-8').writelines(f'{i}\t{out.get(i,"")}\n' for i in range(len(B)))
    print(k,len(B),'dòng, điền sẵn',len(out),c.most_common(2))
