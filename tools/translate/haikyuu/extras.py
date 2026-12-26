"""extras.py: the OADs, the OVAs and the four films get the numbers 86-94; the English tracks give the clock"""
import json,glob,subprocess,os
import pathlib; R=str(pathlib.Path(__file__).resolve().parents[3])
F=glob.glob(glob.escape(R+'/Haikyuu')+'/**/*.mkv',recursive=True)
one=lambda s:next(f for f in F if s in f)
J=R+'/Phu-de/Nhat/Anime-Phim-va-OVA-123-JA/'
X={86:(one('Lev Appears'),'TV và OVA/Haikyuu Lev Kenzan'),87:(one('VS Failing'),'TV và OVA/Haikyuu VS Akaten'),88:(one('Tokushuu'),'TV và OVA/Haikyuu Tokushuu Haru-kou Volley ni Kaketa Seishun'),
 89:(one('Riku vs. Kuu - 01'),'TV và OVA/Haikyuu Riku VS Kuu'),90:(one('Riku vs. Kuu - 02'),'TV và OVA/Haikyuu Riku VS Kuu'),
 91:(one('Movie 1'),'Haikyu!!/Haikyuu Owari to Hajimari'),92:(one('Movie 2'),'Haikyu!!/Haikyuu Shousha to Haisha'),93:(one('Movie 3'),'Haikyu!!/Haikyuu Sainou to Sense'),94:(one('Movie 4'),'Haikyu!!/Haikyuu Concept no Tatakai')}
json.dump({k:[a,J+b+'.ja.srt'] for k,(a,b) in X.items()},open('map2.json','w'),ensure_ascii=False,indent=1)
if __name__=='__main__':
    for k,(v,_) in X.items():
        p=json.loads(subprocess.run(['ffprobe','-v','error','-show_entries','stream=index,codec_type,codec_name:stream_tags=language,title:format=duration','-of','json',v],capture_output=True,text=True).stdout)
        s=[x for x in p['streams'] if x['codec_type']=='subtitle']
        print(k,float(p['format']['duration'])//60,[(x['codec_type'][0],x['codec_name'],x.get('tags',{}).get('language')) for x in p['streams'] if x['codec_type']!='attachment'])
        for n,x in zip('ab',s): subprocess.run(['ffmpeg','-v','error','-nostdin','-y','-i',v,'-map',f"0:{x['index']}",f'{k:04d}{n}.ass'])
