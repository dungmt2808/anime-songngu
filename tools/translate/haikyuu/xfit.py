import json,glob,re
from hkfit import cues,best,piece
M=json.load(open('map2.json'))
def ref(k): return max(([c[0] for c in cues(f,True)] for f in glob.glob(f'{int(k):04d}[ab].ass')),key=len)
VI={91:'3277009',92:'3277010',93:'3277011',94:'3277013',90:'2945410',89:'2945410'}
def vi(k):
    i=VI.get(int(k)); f=glob.glob(f'../../Phu-de/Viet/Haikyu!!/*/{i}/*') if i else []; return f[0] if f else None
def nj(t): return re.sub(r'[（\(][^）\)]*[）\)]|[\s、。！？!?…・〜～♪「」『』→“”"\']','',t)
def pairs(p):
    b=open(p,encoding='utf-8').read().strip().split('\n\n'); o=[]
    for x in b:
        l=x.split('\n'); o.append('\n'.join(l[2:]))
    return o
if __name__=='__main__':
    tv={}
    for k in range(1,86):
        for j,v in zip(pairs(f'../../Haikyuu-SongNgu/Haikyuu-{k:04d}.ja.srt'),pairs(f'../../Haikyuu-SongNgu/Haikyuu-{k:04d}.vi.srt')):
            tv.setdefault(nj(j),(k,v))
    print('tv lines',len(tv))
    for k in M:
        r=ref(k); print(k,'eng',len(r))
        for n,f in (('ja',M[k][1]),('vi',vi(k))):
            if not f: print('  ',n,'none'); continue
            c=cues(f); o,q=best([x[0] for x in c],r); print('  ',n,len(c),f'{o:+.2f} {q:.0%}',' '.join(f'{a:+.1f}' for a,_ in piece(c,r,60)))
        c=cues(M[k][1]); t=[nj(x[2]) for x in c if nj(x[2])]; print('   same as TV',sum(x in tv for x in t),'of',len(t))
