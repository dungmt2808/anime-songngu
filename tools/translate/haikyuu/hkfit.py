import glob,os,re,json,bisect,sys,collections
import pysubs2
import pathlib; R=str(pathlib.Path(__file__).resolve().parents[3]); V=R+'/Phu-de/Viet/Haikyu!!'
M=json.load(open('map.json'))
def cues(p,styles=False):
    s=pysubs2.load(p,encoding='utf-8-sig'); ev=[e for e in s if e.plaintext.strip() and not e.is_comment]
    if styles: ev=[e for e in ev if not re.search('^(op|ed)|sign|title|song|kara',e.style,re.I)]
    return sorted((e.start/1000,e.end/1000,e.plaintext.strip()) for e in ev)
def near(ref,t):
    i=bisect.bisect_left(ref,t); return min((abs(ref[j]-t) for j in (i-1,i) if 0<=j<len(ref)),default=9)
def best(st,ref,lo=-40,hi=40):
    c=collections.Counter()
    for t in st:
        for r in ref[bisect.bisect_left(ref,t+lo):bisect.bisect_right(ref,t+hi)]:
            b=round((r-t)*10); c[b]+=1;c[b-1]+=.5;c[b+1]+=.5
    if not c: return 0,0
    o=c.most_common(1)[0][0]/10
    d=sorted((r-t-o for t in st for r in ref[bisect.bisect_left(ref,t+o-.25):bisect.bisect_right(ref,t+o+.25)]),key=abs)
    if d: d.sort(); o+=d[len(d)//2]
    return o,sum(near(ref,t+o)<.25 for t in st)/len(st)
def piece(cu,ref,w=25):
    st=[c[0] for c in cu]; out=[]
    for i in range(0,len(st),w):
        a=st[max(0,i-w//2):i+w+w//2]; out.append(best(a,ref))
    return out
def eng(k):
    return max(([c[0] for c in cues(f'{int(k):04d}{x}.ass',True)] for x in 'ab'),key=len)
def vi_file(k,which):
    s,e=M[k][1][1],int(M[k][1][3:])
    ids={'A':{'1':'2945401','2':'2945402','3':'2945404','4':'2945406' if e<14 else '2945407'},'B':{'1':'3094119','2':'3094120','3':'3094121','4':'3094122' if e<14 else '3094123'},'C':{'1':'3608379'}}[which].get(s)
    for f in glob.glob(f'{glob.escape(V)}/*/{ids}/*'):
        b=os.path.basename(f); m=re.search(r'^E(\d+)_|S\d+E(\d+)|\((\d+)\)\.srt',b)
        if m and int(next(g for g in m.groups() if g))==e: return f
def ja_file(k): return f'{R}/Phu-de/Nhat/Shirokuma-50-Haikyu-85-JA/Haikyu/{M[k][1]}.ja.srt'
if __name__=='__main__':
    for k in sorted(M,key=int):
        ref=eng(k)
        row=[k,M[k][1],len(ref)]
        for f in (ja_file(k),vi_file(k,'A'),vi_file(k,'B')):
            if not f: row.append('none'); continue
            c=cues(f); o,q=best([x[0] for x in c],ref); p=piece(c,ref); row.append(f'n{len(c)} {o:+.2f} {q:.0%} ['+' '.join(f'{a:+.1f}' for a,_ in p)+']')
        print(*row,sep=' | ')
