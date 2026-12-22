"""Carry a translation over to a re-timed .ja.srt whose lines changed (after `subsync refine` or `align`).

  python3.11 remap.py ../../Doraemon-SongNgu/Doraemon-0120.ja.srt [more.ja.srt ...]

vi.tsv is numbered by line, so one line more or less in the .ja.srt shifts everything after it.
This compares lines.tsv (the lines vi.tsv was written for) with the .ja.srt, renumbers vi.tsv, rewrites
lines.tsv, and lists new lines that need a translation (left empty: fill them in, then run apply.py).
Translations of lines that went away are kept in .translate-work/<Name>/dropped.tsv and used again when the line returns.
"""
import argparse
import difflib
import os
import re
import unicodedata

from apply import read_vi
from prep import load_lines


def remap(old, new, vi, dropped=None):
    """old/new: Japanese lines. vi: {index in old: text}. dropped: {Japanese line: text} from earlier runs.
    -> ({index in new: text}, [new indexes without a translation], {Japanese line: text} no longer used)"""
    dropped = dict(dropped or {})
    out, new_lines = {}, []
    keys = [clean(x) for x in old], [clean(x) for x in new]
    for op, a, b, c, d in difflib.SequenceMatcher(None, *keys, autojunk=False).get_opcodes():
        if op == 'equal':
            for k in range(b - a):
                out[c + k] = vi[a + k]
            continue
        dropped.update((old[i], vi[i]) for i in range(a, b) if vi[i])
        new_lines += range(c, d)
    # looked up only now: a line that moved up is met before the place it left
    missing = []
    for j in sorted(new_lines + [j for j in out if not out[j]]):
        known = next((k for k in dropped if clean(k) == keys[1][j]), None)
        out[j] = dropped.pop(known) if known is not None else ''
        if not out[j]:
            missing.append(j)
    return out, missing, dropped


def clean(s):
    """The words alone: the same episode from another source has other spaces, line breaks, half-width 「｡･(」 and marks."""
    s = unicodedata.normalize('NFKC', s)
    return re.sub(r'[\s/⚟⚞≪≫《》<>→⮥]', '', s) or s


def read_tsv(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding='utf-8') as f:
        return [ln.rstrip('\n').split('\t') for ln in f if ln.strip()]


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('srt', nargs='+')
    p.add_argument('--work', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '.translate-work'))
    a = p.parse_args(argv)
    for srt in a.srt:
        name = os.path.basename(srt).split('.')[0]
        d = os.path.join(a.work, name)
        lines = load_lines(srt)
        new = [t.replace('\n', ' / ') for _, _, t in lines]
        old = [r[-1] for r in read_tsv(os.path.join(d, 'lines.tsv'))]
        vi = read_vi(os.path.join(d, 'vi.tsv'))
        if sorted(vi) != list(range(len(old))):
            print(f'{name}: vi.tsv ({len(vi)}) and lines.tsv ({len(old)}) do not match, skipped')
            continue
        had = {r[0]: r[1] for r in read_tsv(os.path.join(d, 'dropped.tsv')) if len(r) == 2}
        out, missing, dropped = remap(old, new, vi, had)
        for fn, rows in (('vi.tsv', [(i, out[i]) for i in range(len(new))]),
                         ('lines.tsv', [(i, f'{s:.1f}', t) for i, ((s, _, _), t) in enumerate(zip(lines, new))]),
                         ('dropped.tsv', list(dropped.items()))):
            if rows or fn != 'dropped.tsv':
                with open(os.path.join(d, fn), 'w', encoding='utf-8') as f:
                    f.writelines('\t'.join(map(str, r)) + '\n' for r in rows)
        print(f'{name}: {len(old)} -> {len(new)} lines, {len(missing)} to translate')
        for j in missing:
            for k in range(max(0, j - 2), min(len(new), j + 3)):
                print(f'   {"*" if k == j else " "} {k}\t{new[k]}\t{out[k]}')


if __name__ == '__main__':
    main()
