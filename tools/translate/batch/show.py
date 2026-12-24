"""show.py EP a-b …: Japanese and Vietnamese next to each other."""
import os as _os; _R=_os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'../../..'))
import sys,re
R=_R+'/Doraemon-SongNgu/Doraemon-'
rd=lambda p:[x.split('\n',2) for x in re.split(r'\n\s*\n',open(p,encoding='utf-8-sig').read().strip())]
e=sys.argv[1]; J,V=rd(R+e+'.ja.srt'),rd(R+e+'.vi.srt')
for a in sys.argv[2:]:
    s,_,t=a.partition('-')
    for i in range(int(s),min(int(t or s)+1,len(J))): print(i,J[i][1][3:8],J[i][2].replace('\n','/'),'||',V[i][2].replace('\n',' / '))
