"""merge.py K: japanese cues of episode K on the clock of the video, with the Vietnamese cues that belong to each"""
import sys,re
from hkfit import *
def clean_ja(t):
    t=re.sub(r'(?<=[一-龥々ヶ])[\(（][ぁ-んァ-ヶー・ 　]+[\)）]','',t)
    return t.replace('\n',' / ')
def clean_vi(t): return re.sub(r'\s+',' ',re.sub(r'\n(?=-)',' / ',re.sub(r'<[^>]+>','',t)).replace('\n',' ')).strip()
def offs(cu,ref): return best([c[0] for c in cu],ref)[0]
def load(k):
    ref=eng(k); J=cues(ja_file(k)); o=offs(J,ref); J=[(a+o,b+o,clean_ja(t)) for a,b,t in J]
    src={}
    for w in 'AB':
        f=vi_file(k,w)
        if f: C=cues(f); o=offs(C,ref); src[w]=[(a+o,b+o,clean_vi(t)) for a,b,t in C]
    return J,src
def assign(J,C):
    """for each japanese cue: [(vietnamese cue number, share)]; number is negative when it also covers a neighbour"""
    got=[[] for _ in J]
    for n,(a,b,t) in enumerate(C):
        ov=[(max(0,min(b,y)-max(a,x)),i) for i,(x,y,_) in enumerate(J) if y>a-1 and x<b+1]
        ov=[(v,i) for v,i in ov if v>0]
        if not ov: continue
        m=max(ov)[1]; got[m].append(n)
    return got
if __name__=='__main__':
    k=sys.argv[1]; J,src=load(k); g={w:assign(J,C) for w,C in src.items()}
    for i,(a,b,t) in enumerate(J):
        print(i,t,*(' + '.join(src[w][n][2] for n in g[w][i]) or '·' for w in src),sep='\t')
