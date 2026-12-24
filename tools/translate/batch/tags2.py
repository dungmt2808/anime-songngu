import os as _os; _R=_os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'../../..'))
_os.chdir(_R+'/.translate-work')
import re,sys
a,b=int(sys.argv[1]),int(sys.argv[2])
T=lambda w:re.compile(r'(?<!\w)('+w+r')(?!\w)',re.I)
tao,may,to,cau=T('tao'),T('mày|chúng mày|bọn mày'),T('tớ'),T('cậu(?! bé| ấy| ta| chủ| nhóc)')
for n in range(a,b+1):
    p=f'Doraemon-{n:04d}/vi.tsv'
    try: L=open(p,encoding='utf8').read().split('\n')
    except OSError: continue
    for l in L:
        t=l.split('\t')[-1]; q=re.sub(r'"[^"]*"','',t)
        two=t.count('(')>1 or re.search(r'[?!….] / ',q)
        parts=q.split(' / ') if two else [q]
        bad=any((to.search(x) and (may.search(x) or tao.search(x))) or (tao.search(x) and cau.search(x)) for x in parts)
        if '(Suneo)' in t and t.count('(')==1 and (may.search(q) or tao.search(q)): bad=True
        if bad: print(f'{n:04d}',l.replace('\t',' | '))
