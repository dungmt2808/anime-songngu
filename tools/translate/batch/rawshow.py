"""rawshow.py 2013.07.26 [from to]: the lines of one subtitle FILE (before it is matched to a video), like show.py. Openers, trailers and gift ads can be left out of the translation."""
import os as _os; _R=_os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'../../..'))
import sys,glob,os
sys.path.insert(0,_R+'/tools/translate')
from prep import load_lines
k=sys.argv[1]; a,b=(int(x) for x in (sys.argv[2:4] or (0,9999)))
f=[p for p in glob.glob(_R+'/Doraemon-JA/*.srt') if k in os.path.basename(p)]
f=[p for p in f if 'KANSAI' not in p and '_alt' not in p] if len(f)>1 else f
assert len(f)==1,f
d=_R+f'/.translate-work/raw/{os.path.basename(f[0])[:-4]}'; os.makedirs(d,exist_ok=True)
L=load_lines(f[0]); one=lambda t:t.replace('\n',' / ')
open(f'{d}/lines.tsv','w',encoding='utf-8').writelines(f'{i}\t{s:.1f}\t{one(t)}\n' for i,(s,_,t) in enumerate(L))
prev=None; print('##',os.path.basename(f[0]),len(L))
for i,(s,en,t) in enumerate(L):
    if a<=i<=b:
        if prev is not None and s-prev>=6: print(f'-- {int(s//60)}:{int(s%60):02d}' if s-prev>40 else '')
        t=one(t).replace('\u3000',' ').replace('｡','。').replace('･','・').replace('｢','「').replace('｣','」'); print(f'{i}\t{t}')
    prev=en
