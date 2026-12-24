"""Prepare one episode for translation: a numbered line list + contact sheets of video frames.

  python3.11 prep.py ../../Doraemon-SongNgu/Doraemon-0002.ja.srt [--video X.mp4] [--work ../../.translate-work]

Writes into <work>/<name>/:
  lines.tsv        idx <tab> start(s) <tab> japanese (line breaks shown as " / ")
  sheet-01.jpg ... one frame per subtitle line (taken mid-line), 8 x 5 per sheet, labelled #idx,
                   so the translator can see who is speaking to whom and pick Vietnamese pronouns.
"""
import argparse
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import pysubs2
from PIL import Image, ImageDraw, ImageFont

COLS, ROWS = 8, 5
TW, TH, LABEL = 240, 135, 22


def load_lines(srt):
    subs = pysubs2.load(srt, encoding='utf-8')
    return [(e.start / 1000, e.end / 1000, e.plaintext.strip()) for e in subs if e.plaintext.strip()]


def write_tsv(lines, path):
    with open(path, 'w', encoding='utf-8') as f:
        for i, (s, _e, text) in enumerate(lines):
            f.write(f"{i}\t{s:.1f}\t{text.replace(chr(10), ' / ')}\n")


def grab(video, t, out):
    if os.path.exists(out):
        return
    subprocess.run(['ffmpeg', '-v', 'error', '-threads', '1', '-ss', f'{t:.2f}', '-i', video, '-frames:v', '1',
                    '-vf', f'scale={TW}:{TH}', '-q:v', '5', '-y', out],
                   check=False, stderr=subprocess.DEVNULL)


def forget_moved(frames_dir, jobs):
    """Delete saved frames cut at another time (the .ja.srt was re-timed since), so grab() cuts them again.
    jobs: every line of the episode, also those that need no frame."""
    memo = os.path.join(frames_dir, 'times.json')
    old = {}
    if os.path.exists(memo):
        with open(memo, encoding='utf-8') as f:
            old = json.load(f)
    now = {os.path.basename(path): round(t, 2) for _i, t, path in jobs}
    for fn in os.listdir(frames_dir):
        if fn.endswith('.jpg') and (fn not in now or abs(old.get(fn, -9) - now[fn]) > 0.3):
            os.remove(os.path.join(frames_dir, fn))
    with open(memo, 'w', encoding='utf-8') as f:
        json.dump(now, f)


def cut_frames(srt, out, only=None, video=None):
    """Cut the frame of each line (or of the lines `only`) into <out>/frames. Returns [(idx, path)]."""
    frames = os.path.join(out, 'frames')
    os.makedirs(frames, exist_ok=True)
    jobs = [(i, (s + e) / 2, os.path.join(frames, f'{i:04d}.jpg')) for i, (s, e, _t) in enumerate(load_lines(srt))]
    forget_moved(frames, jobs)
    if only is not None:
        jobs = [j for j in jobs if j[0] in only]
    video = video or srt.split('.ja.srt')[0] + '.mp4'
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(lambda j: grab(video, j[1], j[2]), jobs))
    return [(i, path) for i, _t, path in jobs]


def font(size):
    for p in ('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
              '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def sheets(frame_paths, out_dir):
    """Group frames COLS x ROWS per sheet. Returns the sheet paths."""
    per = COLS * ROWS
    f = font(16)
    out = []
    for n in range(0, len(frame_paths), per):
        chunk = frame_paths[n:n + per]
        rows = (len(chunk) + COLS - 1) // COLS
        img = Image.new('RGB', (COLS * TW, rows * (TH + LABEL)), (20, 20, 24))
        d = ImageDraw.Draw(img)
        for k, (idx, p) in enumerate(chunk):
            x, y = (k % COLS) * TW, (k // COLS) * (TH + LABEL)
            if os.path.exists(p):
                img.paste(Image.open(p).convert('RGB').resize((TW, TH)), (x, y + LABEL))
            d.text((x + 4, y + 2), f'#{idx}', fill=(255, 210, 80), font=f)
        path = os.path.join(out_dir, f'sheet-{n // per + 1:02d}.jpg')
        img.save(path, quality=80)
        out.append(path)
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('srt')
    p.add_argument('--video', help='default: same name as the srt with .mp4')
    p.add_argument('--work', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '.translate-work'))
    p.add_argument('--no-frames', action='store_true')
    a = p.parse_args(argv)
    name = os.path.basename(a.srt).split('.')[0]                 # Doraemon-0002
    video = a.video or os.path.join(os.path.dirname(a.srt), name + '.mp4')
    out = os.path.join(a.work, name)
    os.makedirs(os.path.join(out, 'frames'), exist_ok=True)
    lines = load_lines(a.srt)
    write_tsv(lines, os.path.join(out, 'lines.tsv'))
    print(f'{name}: {len(lines)} lines -> {out}/lines.tsv')
    if a.no_frames:
        return
    if not os.path.exists(video):
        sys.exit(f'video not found: {video} (use --no-frames to skip)')
    paths = sheets(cut_frames(a.srt, out, video=video), out)
    print(f'{len(paths)} contact sheets ({COLS * ROWS} lines each)')


if __name__ == '__main__':
    main()
