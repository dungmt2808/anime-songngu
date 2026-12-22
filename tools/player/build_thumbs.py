"""Make <Series>.thumbs.json: one small picture per episode, for the home screen of the player.

  python3.11 build_thumbs.py ../../Doraemon-SongNgu --series Doraemon [--also ~/other/video/folder]

Reads <Series>-*.mp4 from the media folder (and --also folders), samples frames, keeps the most
colourful and sharp one. Episodes already in the json are kept, so it also works after the videos
were removed from this computer. --at 0005=412 picks the frame at that second instead.
"""
import argparse
import base64
import glob
import io
import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image

W, H, SAMPLES = 854, 480, 16


def grab(video, t):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{t:.2f}', '-i', video, '-frames:v', '1',
                        '-vf', f'scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}', '-f', 'image2pipe', '-c:v', 'png', '-'],
                       capture_output=True)
    return Image.open(io.BytesIO(r.stdout)).convert('RGB') if r.stdout else None


def score(im):
    a = np.asarray(im.resize((160, 90)), dtype=np.float32)
    rg, yb = a[..., 0] - a[..., 1], (a[..., 0] + a[..., 1]) / 2 - a[..., 2]
    colour = np.hypot(rg.std(), yb.std()) + .3 * np.hypot(rg.mean(), yb.mean())
    g = a.mean(axis=2)
    edges = np.abs(np.diff(g, axis=0)).mean() + np.abs(np.diff(g, axis=1)).mean()
    light = g.mean()
    return colour + 2.2 * min(edges, 14) - (40 if light < 60 or light > 215 else 0)


def pick(video, at=None):
    if at is not None:
        return grab(video, at)
    d = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', video]))
    frames = [f for f in (grab(video, d * (.14 + .72 * k / (SAMPLES - 1))) for k in range(SAMPLES)) if f]
    return max(frames, key=score)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('media_dir')
    p.add_argument('--series', required=True)
    p.add_argument('--also', action='append', default=[], help='another folder that holds the videos')
    p.add_argument('--at', action='append', default=[], metavar='ID=SECOND')
    p.add_argument('--redo', action='store_true', help='make every picture again')
    a = p.parse_args(argv)
    out = os.path.join(a.media_dir, f'{a.series}.thumbs.json')
    thumbs = {}
    if os.path.exists(out) and not a.redo:
        with open(out) as f:
            thumbs = json.load(f)
    at = {k: float(v) for k, v in (x.split('=') for x in a.at)}
    jobs = {}
    for folder in [a.media_dir, *a.also]:
        for v in glob.glob(os.path.join(glob.escape(os.path.expanduser(folder)), f'{a.series}-*.mp4')):
            i = os.path.basename(v)[len(a.series) + 1:-4]
            if i not in thumbs or i in at:
                jobs.setdefault(i, v)

    def run(item):
        i, v = item
        buf = io.BytesIO()
        pick(v, at.get(i)).save(buf, 'WEBP', quality=60, method=6)
        return i, 'data:image/webp;base64,' + base64.b64encode(buf.getvalue()).decode()
    with ThreadPoolExecutor(6) as ex:
        thumbs.update(ex.map(run, sorted(jobs.items())))
    with open(out, 'w') as f:
        json.dump(dict(sorted(thumbs.items())), f, separators=(',', ':'))
    print(f'{len(jobs)} new, {len(thumbs)} pictures, {os.path.getsize(out) / 1e6:.1f} MB')


if __name__ == '__main__':
    main()
