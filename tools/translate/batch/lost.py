"""lost.py ids… : dialogue the aligner dropped although the video has a silent gap for it. `ID rawidx side video_s text`
side < = offset of the raw line before it, > = of the one after it."""
import os as _os; _R=_os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'../../..'))
import sys,re,json,os,pysubs2
R=_R+'/'
rep={x['id']:x for x in json.load(open(R+'.subsync-cache/doraemon-2005/report.json'))}
AD=re.compile(r'ボタン|ラッキー|マンボ|レッツ|えい[っッ]|エイッ|あるといいな|^\(一同\)ウッ|でした｡$|だぜ｡?！?$|始まる|お楽しみ|見て(ね|くれよな)|クレヨン|公開|次回|５歳|〈|〉|今夜|ダンス|来週|映画|^♬～$|^♪♪～$|運試し|運だめし|チャレンジ|しめきり|応募|プレゼント|スペシャル|テレビ朝日')
n=lambda e:re.sub(r'[\s　]+','',e.plaintext.replace('\n','/')).replace('。','｡')
for i in sys.argv[1:]:
    x=rep.get(i); p=f'{R}Doraemon-SongNgu/Doraemon-{i}.ja.srt'
    if not x or not x.get('subtitle') or not os.path.exists(p) or ' + ' in x['subtitle']: continue
    raw=pysubs2.load(R+'Doraemon-JA/'+x['subtitle']); ja=pysubs2.load(p); T={}
    for e in ja: T.setdefault(n(e),[]).append(e.start/1000)
    segs=x['segments']; off={}          # raw idx -> offset for the kept ones
    for k,e in enumerate(raw):
        for t in T.get(n(e),[]):
            o=e.start/1000-t
            if any(abs(o-s[2])<2.5 for s in segs): off[k]=o; break
    kept=sorted(off)
    for k,e in enumerate(raw):
        if k in off or not e.plaintext.strip() or AD.search(n(e)): continue
        a=max((q for q in kept if q<k),default=None); b=min((q for q in kept if q>k),default=None)
        for side,q in (('<',a),('>',b)):
            if q is None or abs(raw[q].start-e.start)>25e3: continue
            s=e.start/1000-off[q]; t=min(e.end/1000-off[q],s+7)
            if s<1: continue
            # free: nothing kept overlaps it by more than 0.6 s
            if all(min(t,j.end/1000)-max(s,j.start/1000)<0.6 for j in ja) and s<max(j.end for j in ja)/1000+6:
                print(i,k,side,round(s,1),n(e)); break
