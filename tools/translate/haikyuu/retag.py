"""retag.py K: gives lines whose Japanese has a speaker tag, but whose Vietnamese has none, to xfix.py again"""
import sys,subprocess,re
k=int(sys.argv[1]); d=f'../Haikyuu-{k:04d}/'
J={l.split('\t')[0]:l.rstrip('\n').split('\t')[3] for l in open(d+'lines.tsv')}
F=[l.rstrip('\n').split('\t') for l in open(d+'fix.tsv')]
o='\n'.join(f'{i}\t{t}' for i,t in F if '（' in J[i] and '(' not in t and t!='-')
print(o.count('\n')+1 if o else 0,'lines'); print(subprocess.run(['python3.11','xfix.py',str(k)],input=o,text=True,capture_output=True).stdout)
