"""Shirokuma videos -> Shirokuma-SongNgu/Shirokuma-NNNN.mp4: picture copied, sound to AAC; finished files are skipped"""
import glob,subprocess,time,pathlib
R=pathlib.Path(__file__).resolve().parents[3]
for k in range(1,51):
    d=R/"Shirokuma-SongNgu"/f"Shirokuma-{k:04d}.mp4"
    if d.exists(): continue
    f=glob.glob(glob.escape(str(R/"Shirokuma"/("{B.O.Team} Shirokuma Cafe - %02d "%k)))+"*.mkv")[0]; t=d.with_suffix(".part")
    r=subprocess.run(["nice","-n","19","ffmpeg","-v","error","-nostdin","-y","-i",f,"-map","0:v:0","-map","0:a:0","-c:v","copy","-c:a","aac","-b:a","160k","-ac","2","-map_chapters","-1","-movflags","+faststart","-f","mp4",str(t)],capture_output=True,text=True)
    if r.returncode==0: t.rename(d)
    print(time.strftime("%T"),k,"ok" if r.returncode==0 else "FAILED",r.stderr[-200:],flush=True)
