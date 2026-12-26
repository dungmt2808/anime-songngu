import sys
# a short view of each episode: every 7th line, enough to write its description
a,b=int(sys.argv[1]),int(sys.argv[2])
for k in range(a,b+1):
    L=[l.rstrip('\n').split('\t',1) for l in open(f'{k:02d}.vi.tsv',encoding='utf-8')]
    L=[t for i,t in L if '=' not in i and t!='-' and len(t)>24]
    print(f'## {k}'); print(' | '.join(L[::6]))
