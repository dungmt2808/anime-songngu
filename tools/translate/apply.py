"""Turn a finished translation (vi.tsv) into  <name>.vi.srt  next to the .ja.srt, with the same timings.

  python3.11 apply.py ../../Doraemon-SongNgu/Doraemon-0002.ja.srt [more.ja.srt ...] [--work ../../.translate-work]

vi.tsv format: one line per subtitle,  idx <tab> vietnamese  ("/" = line break inside a subtitle).
The script refuses to write if a line is missing or still contains Japanese kana.
"""
import argparse
import os
import re
import sys

import pysubs2

KANA = re.compile(r'[぀-ヿ]')


def read_vi(path):
    out = {}
    with open(path, encoding='utf-8') as f:
        for n, row in enumerate(f, 1):
            row = row.rstrip('\n')
            if not row.strip() or row.startswith('#'):
                continue
            idx, _, text = row.partition('\t')
            if not idx.strip().isdigit():
                raise ValueError(f'{path}:{n}: expected "idx<TAB>text", got {row[:40]!r}')
            out[int(idx)] = text.strip()
    return out


def check(n_lines, vi):
    """-> list of problems (empty = ok)."""
    problems = [f'missing line {i}' for i in range(n_lines) if not vi.get(i)]
    problems += [f'line {i} out of range' for i in vi if i >= n_lines]
    problems += [f'line {i} still has kana: {t[:30]}' for i, t in vi.items() if KANA.search(t)]
    return problems


def markers(text):
    """Things that must survive translation in the same line: a leading speaker tag and music notes."""
    t = text.strip().lstrip('⚟⚞≪≫《 ')          # off-screen / inner-voice marks come before the speaker tag
    return (t.startswith(('（', '(')), '♬' in t)


def drift(ja_lines, vi):
    """Lines whose speaker tag / music marker differ between Japanese and Vietnamese.
    A run of these usually means the Vietnamese numbering slipped by one."""
    return [i for i, ja in enumerate(ja_lines) if i in vi and markers(ja) != markers(vi[i])]


def write_srt(ja_path, vi, out_path):
    subs = pysubs2.load(ja_path, encoding='utf-8')
    events = [e for e in subs if e.plaintext.strip()]
    for i, e in enumerate(events):
        e.text = '\\N'.join(part.strip() for part in vi[i].split(' / '))
    subs.events = events
    subs.save(out_path, encoding='utf-8')


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('srt', nargs='+')
    p.add_argument('--work', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '.translate-work'))
    a = p.parse_args(argv)
    failed = [x for x in (apply_one(srt, a.work) for srt in a.srt) if x]
    if failed:
        sys.exit('\n'.join(failed))


def apply_one(srt, work):
    """Write the .vi.srt of one episode. -> None, or why it was not written."""
    name = os.path.basename(srt).split('.')[0]
    vi = read_vi(os.path.join(work, name, 'vi.tsv'))
    ja = [e.plaintext for e in pysubs2.load(srt, encoding='utf-8') if e.plaintext.strip()]
    n = len(ja)
    problems = check(n, vi)
    bad = drift(ja, vi)
    if bad:
        print(f'{len(bad)} lines with a speaker tag / ♬ on one side only: {bad[:15]}')
        runs = [i for i in bad if i + 1 in bad and i + 2 in bad]
        if runs or len(bad) > max(5, n // 20):
            problems.append(f'numbering probably slipped near line {(runs or bad)[0]} (compare lines.tsv and vi.tsv there)')
    if problems:
        print('\n'.join(problems[:30]))
        return f'{name}: {len(problems)} problems, nothing written'
    out = srt.replace('.ja.srt', '.vi.srt')
    write_srt(srt, vi, out)
    print(f'{name}: {n} lines -> {out}')


if __name__ == '__main__':
    main()
