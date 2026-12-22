"""Write the lines fixed in the player into the subtitle files for good.

In the player: Sổ tay -> Đã sửa -> Tải danh sách gives  phu-de-da-sua-YYYY-MM-DD.tsv  (ep, line, ja, old, new).

  python3.11 import_edits.py phu-de-da-sua-2026-12-23.tsv
  then for each episode it names: apply.py, and once: ../player/build_data.py, and upload the .sub.json files.

A line is only replaced when vi.tsv still holds the old text the user saw (same number, or the only line with
that text). Everything else is reported and left alone.
"""
import argparse
import csv
import os
import re
import shutil


def norm(s):
    # the player does not show the marks of TV captions (build_data.py, MARKS)
    return re.sub(r'\s+', ' ', re.sub(r'[/→⚞⚟≫≪]', ' ', s)).strip()


def import_rows(rows, work):
    """-> (changed episode names, list of rows that could not be placed)"""
    by_ep, left = {}, []
    for r in rows:
        by_ep.setdefault(r['ep'], []).append(r)
    changed = []
    for ep, items in sorted(by_ep.items()):
        path = os.path.join(work, ep, 'vi.tsv')
        if not re.fullmatch(r'[\w-]+', ep) or not os.path.exists(path):
            left += items
            continue
        with open(path, encoding='utf-8') as f:
            lines = f.read().split('\n')
        at = {ln.split('\t', 1)[0]: n for n, ln in enumerate(lines) if '\t' in ln}
        text = lambda n: lines[n].split('\t', 1)[1]
        done = 0
        for r in items:
            n = at.get(r['line'])
            if n is None or norm(text(n)) != norm(r['old']):
                same = [k for k in at.values() if norm(text(k)) == norm(r['old'])]
                n = same[0] if len(same) == 1 else None
            if n is None or not r['new'].strip():
                left.append(r)
                continue
            lines[n] = lines[n].split('\t', 1)[0] + '\t' + r['new'].strip()
            done += 1
        if done:
            shutil.copy(path, path + '.before-edits')
            with open(path, 'w', encoding='utf-8') as f:
                f.write('\n'.join(lines))
            changed.append((ep, done))
    return changed, left


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('tsv')
    p.add_argument('--work', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '.translate-work'))
    a = p.parse_args()
    with open(a.tsv, encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE))
    changed, left = import_rows(rows, a.work)
    for ep, n in changed:
        print(f'{ep}: {n} lines')
    for r in left:
        print(f"NOT PLACED {r['ep']} line {r['line']}: {r['old']!r} -> {r['new']!r}")


if __name__ == '__main__':
    main()
