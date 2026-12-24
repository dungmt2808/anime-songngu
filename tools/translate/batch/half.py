"""half.py: sentences (…→) of which the next subtitle line did not make it into the .ja.srt"""
import os as _os; _R=_os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'../../..'))
import sys,re,pathlib,os,json; R=pathlib.Path(_R+''); sys.path.insert(0,str(R/'tools/subsync')); os.chdir(R/'tools/subsync')
import pysubs2
from subsync import config as C
c=C.load('configs/doraemon-2005.json'); files={os.path.basename(str(p)):p for p in C.subtitle_files(c)}
rep=json.load(open(R/'.subsync-cache/doraemon-2005/report.json')); rep=rep if isinstance(rep,list) else rep.get('episodes',list(rep.values()))
n=lambda s: re.sub(r'[\s\u3000]|\\N','',s)
for e in rep:
    if len(sys.argv)>1 and e['id'] not in sys.argv[1:]: continue
    p=R/f"Doraemon-SongNgu/Doraemon-{e['id']}.ja.srt"
    if not e.get('subtitle') or not p.exists(): continue
    have=[(n(x.plaintext),x.start/1000) for x in pysubs2.load(str(p))]; H={t for t,_ in have}
    for f in e['subtitle'].split(' + '):
        if f not in files: continue
        x=[n(y.plaintext) for y in pysubs2.load(str(files[f]))]
        for a,b in zip(x,x[1:]):
            if a.endswith('→') and a in H and b not in H: print(e['id'],[round(t) for q,t in have if q==a],a,'||',b)
