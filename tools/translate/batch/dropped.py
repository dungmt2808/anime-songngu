"""dropped.py ids...: subtitle lines that did not make it into the .ja.srt (run from anywhere)."""
import os as _os; _R=_os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'../../..'))
import sys,re,pathlib; R=pathlib.Path(_R+''); sys.path.insert(0,str(R/'tools/subsync'))
import os; os.chdir(R/'tools/subsync')
import json,pysubs2
from subsync import config as C
c=C.load('configs/doraemon-2005.json'); files={os.path.basename(str(p)):p for p in C.subtitle_files(c)}
rep=json.load(open(R/'.subsync-cache/doraemon-2005/report.json')); rep=rep if isinstance(rep,list) else rep.get('episodes',list(rep.values()))
n=lambda s: re.sub(r'[\s\u3000→]|\\N','',s)
for i in sys.argv[1:]:
    e=[x for x in rep if x['id']==i][0]
    have=[n(x.plaintext) for x in pysubs2.load(str(R/f'Doraemon-SongNgu/Doraemon-{i}.ja.srt'))]
    out=[];k=0
    for f in e['subtitle'].split(' + '):
        for x in pysubs2.load(str(files[f])):
            t=n(x.plaintext)
            if t and t not in have: out.append((x.start/1000,t))
    print('==',i,e['status'],e['lines_kept'],e['segments']); print(' | '.join(f'{int(s//60)}:{int(s%60):02d} {t[:22]}' for s,t in out))
