"""The Haikyu OADs, the OVAs and the films of map2.json (0090 has no Japanese subtitles: left out). Starts after transcode.py; takes the audio track marked jpn."""
import json, subprocess, time, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[3]
OUT = ROOT / "Haikyuu-SongNgu"
while subprocess.run(["pgrep", "-f", "python3.11 [t]ranscode.py"], capture_output=True).returncode == 0:
    time.sleep(20)
m = json.load(open(ROOT / ".translate-work/hk/map2.json"))
for k in sorted(m, key=int):
    dst = OUT / f"Haikyuu-{int(k):04d}.mp4"
    if k == "90" or dst.exists(): continue
    langs = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream_tags=language", "-of", "csv=p=0", m[k][0]],
                           capture_output=True, text=True).stdout.split()
    a = langs.index("jpn")
    tmp = dst.with_suffix(".part")
    r = subprocess.run(["nice", "-n", "19", "ffmpeg", "-v", "error", "-nostdin", "-y", "-i", m[k][0],
        "-map", "0:v:0", "-map", f"0:a:{a}", "-vf", "scale=1280:720,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast",
        "-crf", "21", "-threads", "4", "-c:a", "aac", "-b:a", "160k", "-ac", "2", "-map_chapters", "-1", "-movflags", "+faststart", "-f", "mp4", str(tmp)],
        capture_output=True, text=True)
    if r.returncode == 0: tmp.rename(dst)
    print(time.strftime("%T"), k, "audio", a, "ok" if r.returncode == 0 else "FAILED", r.stderr[-300:], flush=True)
