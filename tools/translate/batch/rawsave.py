"""rawsave.py 2013.07.26 <<'E' idx<TAB>text … E : saves the translation of a subtitle file; prints lines left out (check that they are ads only)"""
import os as _os; _R=_os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'../../..'))
import sys,glob,re,os
d=[x for x in glob.glob(_R+'/.translate-work/raw/*') if sys.argv[1] in x]; assert len(d)==1,d; d=d[0]
L=[l.rstrip('\n').split('\t') for l in open(f'{d}/lines.tsv',encoding='utf-8')]; vi={}
if '--part' in sys.argv and os.path.exists(f'{d}/vi.tsv'): vi={int(k):t for k,_,t in (l.rstrip('\n').partition('\t') for l in open(f'{d}/vi.tsv',encoding='utf-8'))}
for l in sys.stdin:
    if not l.strip(): continue
    m=re.match(r'(\d+)[\t ]+(.*)',l.rstrip('\n'))
    if not m: print('BAD LINE',l); continue
    if int(m[1]) in vi and '--part' not in sys.argv: print('TWICE',l)
    vi[int(m[1])]=m[2].strip()
for i,_,t in L:
    if re.fullmatch(r'[♬♪～~\s]+',t): vi.setdefault(int(i),'♪♪～')
bad=[i for i in vi if i>=len(L)]
slash=[int(i) for i,_,t in L if ' / ' not in t and ' / ' in vi.get(int(i),'')]
for i in slash: vi[i]=vi[i].replace(' / ',' ')
tag=[int(i) for i,_,t in L if vi.get(int(i)) and ('（' in t[:3])!=('(' in vi[int(i)][:3])]
open(f'{d}/vi.tsv','w',encoding='utf-8').writelines(f'{i}\t{vi.get(i,"")}\n' for i in range(len(L)))
out=[i for i in range(len(L)) if not vi.get(i)]
print(len(L),'lines, left out:',out,'| bad',bad,'| joined',slash,'| tag differs',tag)
