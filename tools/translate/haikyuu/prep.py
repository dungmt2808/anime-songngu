"""prep.py K...: make lines.tsv (idx start end japanese) and draft vi.tsv for Haikyu episodes, from the japanese cues and the Vietnamese subtitles on hand"""
import sys,re,os,pickle
from merge import load,assign,M,R
from tagsvi import tag,interj
def tidy(J):
    out=[]
    for a,b,t in J:                       # one line that is cut in slices because another line overlaps it
        for o in reversed(out[-8:]):
            if o[2]==t and a-o[1]<.35: o[1]=max(o[1],b); break
        else: out.append([a,b,t])
    out=[o for o in out if o[2].strip(' /♪〜')]
    out.sort(key=lambda o:o[0]); res=[]
    for a,b,t in out:
        t=re.sub(r'\s+',' ',t.strip(' /')); t=re.sub(r'^(（[^（）]+）) / ',r'\1',t) if '（' in t else t
        if res and a-res[-1][0]<.45 and res[-1][1]>a+.05: res[-1][2]+=' / '+t; res[-1][1]=max(res[-1][1],b); continue
        if res and res[-1][1]>a: res[-1][1]=a
        res.append([a,b,t])
    return res
def draft(t,A):
    """-> (text, sure)"""
    t=re.sub(r'^(（[^（）]+）)\s*(（[^（）]+）)$',r'\1 / \2',t)
    parts=t.split(' / '); out=[]; needs=False
    for p in parts:
        m=re.match(r'^（([^（）]+)）\s*(.*)$',p); g=tag(m[1]) if m else None; body=m[2] if m else p
        if body: 
            v=interj(body); needs|=v is None; out.append((g,v))
        else: out.append((g,''))
    if not needs: return ' / '.join((f'({g})' if g else '')+(' ' if g and v else '')+(v or '') for g,v in out),True
    if not A: return '',False
    A=re.sub(r'^- | - ',' ',' '+A).strip() if A.count(' - ')+A.startswith('- ')==1 else A
    A=re.sub(r'\s*-$','...',A); A=A[0].upper()+A[1:]
    first=out[0][0]; many=sum(g is not None for g,_ in out)>1 
    x=(f'({first}) ' if first else '')+A
    return x,not many
if __name__=='__main__':
    for k in sys.argv[1:]:
        J,src=load(k); J=tidy(J); g={w:assign(J,C) for w,C in src.items()}
        d=f'{R}/.translate-work/Haikyuu-{int(k):04d}'; os.makedirs(d,exist_ok=True)
        w0='A' if 'A' in src else 'B'
        with open(d+'/lines.tsv','w') as f, open(d+'/draft.tsv','w') as h:
            for i,(a,b,t) in enumerate(J):
                A=' '.join(src[w0][n][2] for n in g[w0][i]); B=' '.join(src['B'][n][2] for n in g['B'][i]) if w0=='A' and 'B' in g else ''
                v,ok=draft(t,A)
                if not v and B: v,ok=draft(t,B)[0],False
                f.write(f'{i}\t{a:.2f}\t{b:.2f}\t{t}\n'); h.write(f'{i}\t{v}\t{int(ok)}\t{B}\n')
