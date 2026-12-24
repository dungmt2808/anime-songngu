import os as _os; _R=_os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'../../..'))
_os.chdir(_R+'/tools/subsync')
import sys,json,os; sys.path.insert(0,'.')
import numpy as np
from subsync import config as C, fit as F
from subsync.matching import SubtitleLibrary, anchors
cfg=C.load('configs/doraemon-2005.json'); lib=SubtitleLibrary(C.subtitle_files(cfg))
rep={r['id']:r for r in json.load(open(os.path.join(cfg['work_dir'],'report.json')))}
def one(vid,full=True):
    r=rep[vid]
    if not r.get('subtitle') or '|' in r['subtitle'] or ' + ' in r['subtitle']: return
    d=json.load(open(os.path.join(cfg['work_dir'],'asr',vid+'.json'))); asr=[tuple(s) for s in d['segments']]
    ev=lib.events(os.path.join(cfg['sub_dir'],r['subtitle']))
    W=anchors(asr,ev,0.35); A=anchors(asr,ev); segs=F.late_cut(ev,F.fit_segments([(i,o) for i,o,_ in A]),W,d['duration'])
    offs=F.assign(ev,segs,A); new=F.drop_bumpers(ev,offs,W)
    for j in range(1,len(ev)):
        if offs[j]-offs[j-1]<=F.SMALL: continue
        h=ev[j].start/1000-offs[j]; t=ev[j-1].end/1000-offs[j-1]
        if t-h<=0.5: continue
        good={i for i,o,s in W if abs(o-offs[i])<1.5}
        T=[i for i in range(max(0,j-60),j) if offs[i]==offs[j-1] and ev[i].end/1000-offs[i]>h-20]
        H=[i for i in range(j,min(len(ev),j+60)) if offs[i]==offs[j] and ev[i].start/1000-offs[i]<t]
        kept=[i for i in T+H if not np.isnan(new[i]) and i not in good]
        left=sum(not np.isnan(new[i]) for i in T if ev[i].end/1000-offs[i]>h+.5), sum(not np.isnan(new[i]) for i in H)
        if min(left)==0: continue
        print(f'{vid} j={j} overlap {t-h:.1f}s head starts {h:.0f}s, kept tail/head {left}')
        if full:
            for n,L in (('T',T),('H',H)):
                for i in L: print('  ',n,i,'%.0f'%(ev[i].start/1000-offs[i]),'*' if i in good else ' ','' if not np.isnan(new[i]) else 'DROP',ev[i].text.replace('\\N','/')[:40])
if __name__=='__main__':
    ids=sys.argv[1:]
    if ids[0]=='all':
        for v in sorted(rep):
            if v>=ids[1]: one(v,False)
    else:
        for v in ids: one(v)
