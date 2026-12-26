"""rawto.py 0338 ...: carry the translation of the matched subtitle file(s) over to the episode's .ja.srt, apply it, list what is still missing"""
import sys,os,json,subprocess
import pathlib; R=str(pathlib.Path(__file__).resolve().parents[3]); T=f'{R}/tools/translate'; sys.path.insert(0,T)
from prep import load_lines
from remap import remap,read_tsv
rep=json.load(open(f'{R}/.subsync-cache/doraemon-2005/report.json')); rep=rep if isinstance(rep,list) else rep.get('episodes',list(rep.values())); rep={x['id']:x for x in rep}
# the same broadcast is in the library twice; the translation was made from the dated file
ALIAS={f'Doraemon {n}.srt':f'Doraemon_({"" if d[:4]=="2019" else "2018."}{d}).srt' for n,d in zip([513,*range(515,547),548,549,550],'''02.23 03.09 04.06 04.13 04.20 04.27
 05.11 05.18 05.25 06.01 06.08 06.15 06.22 06.29 07.06 07.20 07.27 08.03 08.17 08.24 08.31 09.07 09.14 10.12 10.19 10.26 11.02 11.09 11.16 11.23 11.30
 12.07 12.14 2019.01.18 2019.01.25 2019.02.08'''.split())}
ALIAS['[NanakoRaws] Doraemon Birthday Special 2018 (EX-CS1 1920x1080 x265 AAC).srt']='Doraemon_(2018.09.07).srt'
# 0554+: here the numbered file was translated
for d,n in {'2019.04.26':558,'2019.06.14':563,'2019.06.21':564,'2019.06.28':565,'2019.07.05':566,'2019.08.02':568,'2019.08.09':569,'2019.11.09':577}.items():
    ALIAS[f'Doraemon_({d}).srt']=ALIAS[f'Doraemon_({d})_alt.srt']=f'Doraemon {n}.srt'
for e in sys.argv[1:]:
    if not rep.get(e,{}).get('subtitle'): print(e,'NO SUBTITLE'); continue
    old=[];vi={}
    for f in rep[e]['subtitle'].split(' + '):
        f=ALIAS.get(f,f)
        d=f'{R}/.translate-work/raw/{f[:-4]}'
        if not os.path.exists(f'{d}/vi.tsv'): print(e,'not translated yet:',f); continue
        k=len(old); old+=[r[-1] for r in read_tsv(f'{d}/lines.tsv')]
        for r in read_tsv(f'{d}/vi.tsv'): vi[k+int(r[0])]=r[1] if len(r)>1 else ''
    if not old: continue
    srt=f'{R}/Doraemon-SongNgu/Doraemon-{e}.ja.srt'; L=load_lines(srt); new=[t.replace('\n',' / ') for *_,t in L]
    out,missing,_=remap(old,new,vi)
    d=f'{R}/.translate-work/Doraemon-{e}'; os.makedirs(d,exist_ok=True)
    open(f'{d}/vi.tsv','w',encoding='utf-8').writelines(f'{i}\t{out[i]}\n' for i in range(len(new)))
    print(e,rep[e]['status'],rep[e]['subtitle'],f'{len(old)} -> {len(new)} lines, missing {len(missing)}')
    for j in missing: print('   ',j,f'{L[j][0]:.0f}s',new[j],'| after:',out.get(j-1,''),'| before:',out.get(j+1,''))
    if not missing: print('   ',subprocess.run([sys.executable,'apply.py',srt],cwd=T,capture_output=True,text=True).stdout.strip()[-300:])
