"""Find the parts of the videos that cannot be decoded, so that the player jumps over them (Chrome stops there for good).

  python3.11 find_broken.py ../../Doraemon-SongNgu --series Doraemon [--mib 48-66] [--start 0301]

Every video of the torrent "Doraemon (2005) [JAPAN]" has the wrong bytes from 50 to 51 MiB (a copy of a later MiB), so a
second or more of picture and sound is lost, mostly in minutes 1-4. The torrent's own checksums match: downloading again
does not help. Writes titles/<Series>.broken.tsv:  id<TAB>from<TAB>to  in seconds, "to" being the first clean picture after
it. build_data.py puts it into <Series>.index.json (skip). Episodes whose video is not in the folder keep their rows.

--mib A-B looks only at that part of the files: quicker, and enough for a file of which only that part was downloaded.
Needs ffprobe. H.264 in mp4 only.
"""
import argparse
import glob
import os
import struct
import subprocess
from concurrent.futures import ProcessPoolExecutor
from functools import partial


def whole(f, pos, size):
    """Do the NAL units of an H.264 packet add up to its size?"""
    at = 0
    while at < size:
        f.seek(pos + at)
        head = f.read(4)
        n = struct.unpack('>I', head)[0] if len(head) == 4 else 0
        if not n or at + 4 + n > size:
            return False
        at += 4 + n
    return True


def parts(video, audio, bad):
    """video, audio: [(time, position, size, keyframe)], bad: positions of the video packets that do not decode.
    -> [(from, to)]: from the first damaged sound or picture to the first keyframe after the damage. The bytes between the
    last good picture before and the first good one after count as damaged: the sound in there has no mark of its own."""
    order, out = sorted(video, key=lambda p: p[1]), []
    i = 0
    while i < len(order):
        if order[i][1] not in bad:
            i += 1
            continue
        j = i
        while j + 1 < len(order) and order[j + 1][1] in bad:
            j += 1
        lo = order[i - 1][1] + order[i - 1][2] if i else 0
        hi = order[j + 1][1] if j + 1 < len(order) else float('inf')
        lost = [p[0] for p in video + audio if p[1] < hi and p[1] + p[2] > lo]
        end = max([p[0] for p in audio if p[1] < hi], default=0)
        keys = [p[0] for p in video if p[3] and p[1] >= hi and p[0] >= end]
        if not keys:
            break                                        # damaged to the end: nothing to jump to
        if out and min(lost) <= out[-1][1]:
            out[-1] = (out[-1][0], min(keys))
        else:
            out.append((min(lost), min(keys)))
        i = j + 1
    return out


def scan(path, window=None):
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'packet=codec_type,pts_time,pos,size,flags', '-of', 'csv=p=0', path],
                       capture_output=True, text=True).stdout
    rows = {'video': [], 'audio': []}
    for ln in r.splitlines():
        p = ln.split(',')
        if len(p) >= 5 and p[0] in rows and 'N/A' not in p[:4]:
            rows[p[0]].append((float(p[1]), int(p[3]), int(p[2]), 'K' in p[4]))
    if not rows['video']:
        raise ValueError(f'{path}: no video packets')
    lo, hi = window or (0, float('inf'))
    with open(path, 'rb') as f:
        bad = {pos for _, pos, size, _ in rows['video'] if pos >= lo and pos + size <= hi and not whole(f, pos, size)}
    return parts(rows['video'], rows['audio'], bad)


def read_broken(path):
    """broken TSV -> {id: [[from, to], ...]}"""
    out = {}
    if os.path.exists(path):
        with open(path, encoding='utf-8') as f:
            for ln in f:
                p = ln.split()
                if len(p) == 3 and not ln.startswith('#'):
                    out.setdefault(p[0], []).append([float(p[1]), float(p[2])])
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('media_dir')
    p.add_argument('--series', required=True)
    p.add_argument('--mib', help='only this part of the files, e.g. 48-66')
    p.add_argument('--start', default='', help='only episodes from this id on, e.g. 0301 (a new batch)')
    a = p.parse_args()
    window = tuple(int(float(x) * 2 ** 20) for x in a.mib.split('-')) if a.mib else None
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'titles', a.series + '.broken.tsv')
    table = read_broken(out)
    videos = sorted(glob.glob(os.path.join(glob.escape(a.media_dir), a.series + '-*.mp4')))
    videos = [v for v in videos if os.path.basename(v)[len(a.series) + 1:-4] >= a.start]
    with ProcessPoolExecutor(max(1, (os.cpu_count() or 2) // 2)) as pool:
        for v, got in zip(videos, pool.map(partial(scan, window=window), videos)):
            table[os.path.basename(v)[len(a.series) + 1:-4]] = got
    with open(out, 'w', encoding='utf-8') as f:
        f.write('# id<TAB>from<TAB>to: seconds of the video that cannot be decoded (find_broken.py)\n')
        for i in sorted(table):
            for s, e in table[i]:
                f.write(f'{i}\t{s:.2f}\t{e:.2f}\n')
    n = [e - s for v in table.values() for s, e in v]
    print(f'{len(videos)} videos read, {sum(map(bool, table.values()))} episodes with a broken part, {sum(n):.0f} s in all, longest {max(n, default=0):.0f} s')


if __name__ == '__main__':
    main()
