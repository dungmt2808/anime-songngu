import os as _os; _R=_os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'../../..'))
_os.chdir(_R+'/.translate-work')
import re,glob,sys
a,b=int(sys.argv[1]),int(sys.argv[2])
R={'Suneo':r'\b([Tt]ao|[Mm]ày)\b','Shizuka':r'\b[Tt]ớ\b','Dekisugi':r'\b([Tt]ao|[Mm]ày)\b','Jaian':r'\b([Tt]ớ|[Cc]ậu)\b','Nobita':r'\b([Tt]ao|[Mm]ày)\b','Doraemon':r'\b([Tt]ao|[Mm]ày)\b'}
for n in range(a,b+1):
    p=f'Doraemon-{n:04d}/vi.tsv'
    try: L=open(p,encoding='utf8').read().split('\n')
    except OSError: continue
    for l in L:
        for part in l.split('\t')[-1].split(' / '):
            m=re.match(r'[≫≪]?\((Suneo|Shizuka|Dekisugi|Jaian|Nobita|Doraemon)\)(.*)',part)
            if m and re.search(R[m[1]],m[2]): print(f'{n:04d}',l.replace('\t',' | '));break
