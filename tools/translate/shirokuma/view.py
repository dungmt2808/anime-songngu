"""view.py K [from to]: japanese lines of episode K; a dot line = a pause of 3 s or more"""
import sys
k=int(sys.argv[1]);a=int(sys.argv[2]) if len(sys.argv)>2 else 0;b=int(sys.argv[3]) if len(sys.argv)>3 else 9999
p=None
for l in open(f"{k:02}.tsv"):
    i,s,e,t=l.rstrip("\n").split("\t")
    if a<=int(i)<=b:
        if p and float(s)-p>3: print("·")
        print(i,t,sep="\t")
    p=float(e)
