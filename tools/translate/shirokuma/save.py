"""save.py K <<< idx<TAB>text : keep the Vietnamese (adds to NN.vi.tsv) and write the .srt pair; '-' drops the line, 'idx=<TAB>japanese' corrects the japanese"""
import sys,re,os
k=int(sys.argv[1]);O="../../Shirokuma-SongNgu/Shirokuma-%04d"%k
KANA=re.compile("[ぁ-んァ-ヶ一-龥]")
def ts(t): t=max(0,round(t*1000)); return f"{t//3600000:02d}:{t//60000%60:02d}:{t//1000%60:02d},{t%1000:03d}"
KAO=re.compile(r'\s*[oOwWyヽ＼～"／/〜~]*[(（]+ ?[^ぁ-んァ-ヶ一-龥]{0,8}[≧≦▽∀∇Дω￣⊙﹏′´`｀･^＾△□*\-_ﾟ?;；><][^ぁ-んァ-ヶ一-龥]*(?:ノ|ﾉ|ツ|ヽ)?[^ぁ-んァ-ヶ一-龥 ]*')
def kao(t):
    r=" / ".join(KAO.sub("",x).strip() for x in t.split(" / ")); 
    if r!=t: pass
    return r or t
def load(f): return dict(l.rstrip("\n").split("\t",1) for l in open(f)) if os.path.exists(f) else {}
V=load(f"{k:02}.vi.tsv")
for l in sys.stdin.read().splitlines():
    if l.strip():
        i,_,t=l.partition("\t"); assert t,l; V[i.strip()]=t.strip()
open(f"{k:02}.vi.tsv","w").writelines(f"{i}\t{t}\n" for i,t in sorted(V.items(),key=lambda x:(int(x[0].strip("=")),x[0])))
J=[l.rstrip("\n").split("\t") for l in open(f"{k:02}.tsv")]; ja=[];vi=[];bad=[]
for i,a,b,t in J:
    v=V.get(i); t=V[i+"="] if i+"=" in V else kao(t)
    if v=="-": continue
    if not v or KANA.search(v): bad.append(int(i)); continue
    n=len(ja)+1; h=f"{n}\n{ts(float(a))} --> {ts(float(b))}\n"
    ja.append(h+t.replace(" / ","\n")+"\n"); vi.append(h+v.replace(" / ","\n")+"\n")
ex=[i for i in V if int(i.strip("="))>=len(J)]
open(O+".ja.srt","w").write("\n".join(ja)); open(O+".vi.srt","w").write("\n".join(vi))
print(k,len(J),"lines, written",len(ja),"MISSING" if bad or ex else "ok",bad[:30],ex)
