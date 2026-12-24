"""cover.py 0501 ... : stretches longer than 12 s without subtitles where Whisper heard speech (songs and sponsor parts are normal)"""
import sys,json,pathlib,pysubs2
R=str(pathlib.Path(__file__).resolve().parents[3])+'/'
for e in sys.argv[1:]:
    s=pysubs2.load(f'{R}Doraemon-SongNgu/Doraemon-{e}.ja.srt'); a=json.load(open(f'{R}.subsync-cache/doraemon-2005/asr/{e}.json')); d=a['duration']
    p=[(0,0)]+[(x.start/1000,x.end/1000) for x in s]+[(d,d)]; end=0
    for st,en in p:
        if st-end>12:
            t=[x[2][:16] for x in a['segments'] if end+1<x[0]<st-1]
            if len(t)>=2: print(e,f'{end:.0f}-{st:.0f}',len(t),' / '.join(t[:7]))
        end=max(end,en)
