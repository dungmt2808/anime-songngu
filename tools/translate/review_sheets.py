"""Pictures for checking a finished translation: one cell per line = video frame + number + Vietnamese text.

  python3.11 review_sheets.py Doraemon-0054 [Doraemon-0055 ...] [--all] [--work ../../.translate-work]

Cuts the frames it needs from the video (about a third of the lines), so prep.py --no-frames is enough before it.
Only lines whose Vietnamese names a person (tớ, cậu, mẹ, con, tao ...)
are shown, because those depend on who is speaking to whom; --all shows every line.
Writes <work>/<name>/review-01.jpg ... (6 x 8 cells). "*" marks lines with a speaker tag.
"""
import argparse
import os
import re
import textwrap

from PIL import Image, ImageDraw

from apply import read_vi
from prep import cut_frames, font

COLS, ROWS, W, H, TXT = 6, 8, 256, 144, 50
PEOPLE = re.compile(r'\b(tớ|cậu|tao|mày|mình|con|mẹ|bố|em|anh|chị|cháu|ông|bà|cô|chú|bác|ta|ngươi|thầy|tôi|bạn|nó|hắn|'
                    r'cưng|các người|người ta|chúng|bọn|ngài|quý khách)\b', re.I)
SOUND = re.compile(r'^[⚟⚞≪≫♬～~ ]*(\([^)]*\))?\s*$')


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('names', nargs='+')
    p.add_argument('--all', action='store_true')
    p.add_argument('--series-dir', help='folder with <name>.ja.srt and .mp4; default ../../<Series>-SongNgu')
    p.add_argument('--work', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '.translate-work'))
    a = p.parse_args(argv)
    f_txt, f_no = font(12), font(15)
    for name in a.names:
        d = os.path.join(a.work, name)
        vi = read_vi(os.path.join(d, 'vi.tsv'))
        pick = [i for i in sorted(vi) if not SOUND.match(vi[i]) and (a.all or PEOPLE.search(vi[i]))]
        folder = a.series_dir or os.path.join(a.work, '..', name.rsplit('-', 1)[0] + '-SongNgu')
        cut_frames(os.path.join(folder, name + '.ja.srt'), d, only=set(pick))
        for old in os.listdir(d):
            if old.startswith('review-'):
                os.remove(os.path.join(d, old))
        per = COLS * ROWS
        for n in range(0, len(pick), per):
            part = pick[n:n + per]
            img = Image.new('RGB', (COLS * W, ((len(part) + COLS - 1) // COLS) * (H + TXT)), (16, 16, 20))
            dr = ImageDraw.Draw(img)
            for k, i in enumerate(part):
                x, y = k % COLS * W, k // COLS * (H + TXT)
                fr = os.path.join(d, 'frames', f'{i:04d}.jpg')
                if os.path.exists(fr):
                    img.paste(Image.open(fr).convert('RGB').resize((W - 4, H)), (x, y))
                dr.rectangle((x, y, x + 40, y + 19), fill=(0, 0, 0))
                dr.text((x + 3, y + 1), str(i), fill=(255, 210, 80), font=f_no)
                rows = [r for part_ in vi[i].split(' / ') for r in textwrap.wrap(part_, 37)][:3]
                for j, r in enumerate(rows):
                    dr.text((x + 3, y + H + 2 + j * 15), r, fill='white', font=f_txt)
            img.save(os.path.join(d, f'review-{n // per + 1:02d}.jpg'), quality=82)
        print(name, len(vi), 'lines,', len(pick), 'to check,', -(-len(pick) // per), 'sheets', flush=True)


if __name__ == '__main__':
    main()
