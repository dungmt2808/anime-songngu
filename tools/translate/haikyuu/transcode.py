"""Haikyu videos -> Haikyuu-SongNgu/Haikyuu-NNNN.mp4 (720p H.264, Japanese audio). Waits for the refine job, skips finished files."""
import json, subprocess, sys, time, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[3]
OUT = ROOT / "Haikyuu-SongNgu"
LIMIT = sys.argv[1:]                       # e.g. "-t 5" for a trial
while not LIMIT and subprocess.run(["pgrep", "-f", "[s]ubsync configs/.* refine"], capture_output=True).returncode == 0:
    time.sleep(20)
m = json.load(open(ROOT / ".translate-work/hk/map.json"))
for k in sorted(m, key=int)[: 1 if LIMIT else None]:
    dst = OUT / f"Haikyuu-{int(k):04d}.mp4"
    if dst.exists(): continue
    src = pathlib.Path(m[k][0]); src = src if src.is_absolute() else ROOT / src
    tmp = (pathlib.Path("/tmp/trial.mp4") if LIMIT else dst.with_suffix(".part"))
    r = subprocess.run(["nice", "-n", "19", "ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(src), *LIMIT,
        "-map", "0:v:0", "-map", "0:a:1", "-vf", "scale=1280:720,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast",
        "-crf", "21", "-threads", "4", "-c:a", "aac", "-b:a", "160k", "-map_chapters", "-1", "-movflags", "+faststart", "-f", "mp4", str(tmp)],
        capture_output=True, text=True)
    if r.returncode == 0 and not LIMIT: tmp.rename(dst)
    print(time.strftime("%T"), k, "ok" if r.returncode == 0 else "FAILED", r.stderr[-300:], flush=True)
