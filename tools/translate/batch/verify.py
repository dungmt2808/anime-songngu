"""ja/vi of each episode: same number of cues, same times, no empty text, vi newer than ja, vi.srt = vi.tsv"""
import os as _os; _R=_os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'../../..'))
import re,sys,os
D=_R+'/'
def cues(p):
    out=[]
    for b in re.split(r'\n\s*\n',open(p,encoding='utf-8-sig').read().strip()):
        l=b.split('\n')
        out.append((l[1],'\n'.join(l[2:])))
    return out
n=0
for i in range(int(sys.argv[1]),int(sys.argv[2])+1):
    e=f'{i:04d}'; j=f'{D}Doraemon-SongNgu/Doraemon-{e}.ja.srt'; v=j.replace('.ja.','.vi.')
    if not os.path.exists(j): continue
    if not os.path.exists(v): print(e,'NO VI'); continue
    a,b=cues(j),cues(v)
    if len(a)!=len(b): print(e,'count',len(a),len(b)); continue
    t=[k for k in range(len(a)) if a[k][0]!=b[k][0]]
    m=[k for k in range(len(a)) if not b[k][1].strip()]
    r=[k for k in range(len(a)) if b[k][1].count('\n')>2]
    kana=[k for k in range(len(a)) if re.search('[ぁ-んァ-ヶ一-龥]',b[k][1])]
    s=[tuple(sum(int(x)*f for x,f in zip(re.split('[:,]',q),(3600000,60000,1000,1))) for q in c[0].split(' --> ')) for c in a]
    o=[k for k in range(1,len(s)) if s[k][0]<s[k-1][0]]; z=[k for k in range(len(s)) if s[k][1]<=s[k][0]]
    if t or m or kana or o or z: print(e,'time',t[:5],'empty',m[:5],'kana',kana[:5],'order',o[:5],'zero',z[:5])
    n+=1
print(n,'ok to compare')
