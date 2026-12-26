"""xfix.py K <<< idx<TAB>text : like fix.py for lines without a draft; the speaker tag of the Japanese line is put in front by itself (each " / " part), unless the text starts with "(" """
import sys,re,subprocess
from merge import R
from tagsvi import tag
k=int(sys.argv[1]); J={int(l.split('\t')[0]):l.rstrip('\n').split('\t')[3] for l in open(f'{R}/.translate-work/Haikyuu-{k:04d}/lines.tsv')}
out=[]; un=set()
for l in sys.stdin.read().splitlines():
    if not l.strip(): continue
    i,_,t=l.partition('\t'); i=int(i); t=t.strip()
    if t!='-' and not t.startswith('('):
        P=J[i].split(' / '); T=t.split(' / ')
        def g(p):
            m=re.match(r'^((?:（[^（）]+）)+)',p)
            if not m: return ''
            r=''
            for x in re.findall('（([^（）]+)）',m[1]):
                y=tag(x)
                if y is None: un.add((i,x))
                else: r+=f'({y}) '
            return r
        if len(P)==len(T): t=' / '.join((g(p) if not q.startswith('(') else '')+q for p,q in zip(P,T))
        else: t=g(P[0])+t
    out.append(f'{i}\t{t}')
if un: print('unknown tags',sorted(un))
print(subprocess.run(['python3.11','fix.py',str(k)],input='\n'.join(out),text=True,capture_output=True).stdout)
