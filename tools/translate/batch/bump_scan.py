import os as _os; _R=_os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'../../..'))
_os.chdir(_R+'/tools/subsync')
import sys,json,os; sys.path.insert(0,'.')
import numpy as np
from subsync import config as C, fit as F
from subsync.matching import SubtitleLibrary, anchors
cfg=C.load('configs/doraemon-2005.json'); lib=SubtitleLibrary(C.subtitle_files(cfg))
rep={r['id']:r for r in json.load(open(os.path.join(cfg['work_dir'],'report.json')))}
for vid,r in sorted(rep.items()):
    if not r.get('subtitle') or ' + ' in r['subtitle'] or vid<sys.argv[1]: continue
    d=json.load(open(os.path.join(cfg['work_dir'],'asr',vid+'.json'))); asr=[tuple(s) for s in d['segments']]
    ev=lib.events(os.path.join(cfg['sub_dir'],r['subtitle']))
    segs=r['segments']; W=anchors(asr,ev,0.35)
    A=anchors(asr,ev); segs=F.late_cut(ev,F.fit_segments([(i,o) for i,o,_ in A]),W,d['duration']); offs=F.assign(ev,segs,A); new=F.drop_bumpers(ev,offs,W)
    for j in range(1,len(ev)):
        if offs[j]-offs[j-1]<=F.SMALL: continue
        h=ev[j].start/1000-offs[j]; t=ev[j-1].end/1000-offs[j-1]
        if t-h>16 and t-h<60:
            good={i for i,o,s in W if abs(o-offs[i])<1.5}
            tx=lambda i:ev[i].text.replace('\\N','/')[:16]
            T=[i for i in range(max(0,j-12),j) if ev[i].end/1000-offs[i]>h]; H=[i for i in range(j,min(len(ev),j+12)) if ev[i].start/1000-offs[i]<t]
            print(f'{vid} at {j} overlap {t-h:.1f} dropped tail {sum(np.isnan(new[i]) for i in T)}/{len(T)} head {sum(np.isnan(new[i]) for i in H)}/{len(H)}')
            print('   T', ' | '.join(f"{ev[i].start/1000-offs[i]-h:.0f}{'*' if i in good else ''} {tx(i)}" for i in T)); print('   H', ' | '.join(f"{ev[i].start/1000-offs[i]-h:.0f}{'*' if i in good else ''} {tx(i)}" for i in H))
