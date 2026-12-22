"""Build the data files the web player reads, next to the videos.

For every  <Series>-NNNN.ja.srt  in MEDIA_DIR it writes  <Series>-NNNN.sub.json  (lines split into
words with furigana), plus  <Series>.index.json  (episode list) and  <Series>.vocab.json
(word -> how often it appears in the whole series, with a few example lines).

  python3.11 build_data.py ../../Doraemon-SongNgu --series Doraemon [--report ../../.subsync-cache/doraemon-2005/report.json]

Upload the whole MEDIA_DIR (videos + .sub.json + .index.json + .vocab.json) to Google Drive.
Optional  <Series>-NNNN.vi.srt  files are merged in as the Vietnamese line.
"""
import argparse
import glob
import json
import os
import re
import sys
from collections import defaultdict

import fugashi
import pysubs2

import grammar

KANJI = re.compile(r'[㐀-鿿々〆ヵヶ]')
SPEAKER = re.compile(r'（[^（）]{1,15}）')
SKIP_POS = {'補助記号', '空白', '記号'}


def hira(s):
    return ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in s)


def ruby_pieces(surface, reading):
    """[[text, ruby], ...] with ruby only over the kanji part: 仲良く/なかよく -> [[仲良, なかよ], [く, '']]."""
    if not KANJI.search(surface) or not reading or reading == '*':
        return [[surface, '']]
    r = hira(reading)
    s = hira(surface)
    a = 0                                   # common kana prefix
    while a < len(s) and a < len(r) and s[a] == r[a] and not KANJI.match(surface[a]):
        a += 1
    b = 0                                   # common kana suffix (okurigana)
    while (b < len(s) - a and b < len(r) - a and s[-1 - b] == r[-1 - b]
           and not KANJI.match(surface[-1 - b])):
        b += 1
    mid, rmid = surface[a:len(surface) - b], r[a:len(r) - b]
    if not rmid:
        return [[surface, '']]
    out = []
    if a:
        out.append([surface[:a], ''])
    out.append([mid, rmid])
    if b:
        out.append([surface[len(surface) - b:], ''])
    return out


class Tokenizer:
    def __init__(self):
        self.t = fugashi.Tagger()

    def line(self, text):
        """-> list of tokens. A token is {"p": pieces, "l": lemma, "c": pos} or {"br": 1}.
        Speaker names in （ ） get "sp": 1 so the player can colour them and skip them in the vocab."""
        toks, gram, at = [], [], []          # at[k] = place in toks of gram[k]
        for k, row in enumerate(text.split('\n')):
            if k:
                toks.append({'br': 1})
            spans = [(m.start(), m.end()) for m in SPEAKER.finditer(row)]
            pos = 0
            for w in self.t(row):
                if w.white_space:                          # half-width spaces are not tokens
                    toks.append({'p': [[' ', '']], 'c': '空白'})
                start = row.find(w.surface, pos)
                start = pos if start < 0 else start
                pos = start + len(w.surface)
                f = w.feature
                tok = {'p': ruby_pieces(w.surface, getattr(f, 'kana', None)), 'c': f.pos1}
                lemma = getattr(f, 'lemma', None)
                if lemma and lemma != '*' and f.pos1 not in SKIP_POS:
                    tok['r'] = hira(getattr(f, 'lForm', '') or '') if getattr(f, 'lForm', '*') != '*' else ''
                    # word key = lemma|reading: 君 read キミ (you) and 君 read クン (suffix) are different words
                    tok['l'] = lemma.split('-')[0] + '|' + tok['r']   # 'ドラえもん-固有名' -> 'ドラえもん|どらえもん'
                    base = getattr(f, 'orthBase', None)          # dictionary form as written: する, not 為る
                    tok['b'] = base if base and base != '*' else tok['l']
                form = getattr(f, 'cForm', None)
                if form and form != '*':
                    tok['f'] = form                             # conjugation form, e.g. 連用形-促音便
                if any(a <= start < b for a, b in spans):
                    tok['sp'] = 1
                if getattr(f, 'pos2', '') == '固有名詞':
                    tok['pn'] = 1                               # a name: the player shows no meaning under it
                at.append(len(toks))
                toks.append(tok)
                gram.append((w.surface, (lemma or '*').split('-')[0], f.pos1, form or '*'))
        found = grammar.spans(gram)
        # where each grammar pattern sits: [id, first token, last token + 1] in toks
        return toks, list(dict.fromkeys(g for g, _, _ in found)), [[g, at[a], at[b - 1] + 1] for g, a, b in found]


def load_srt(path):
    subs = pysubs2.load(path, encoding='utf-8')
    return [(e.start / 1000, e.end / 1000, e.plaintext.strip()) for e in subs if e.plaintext.strip()]


def story_title(video_name):
    m = re.search(r'\[(Story [^\]]+)\]', video_name or '')
    return m.group(1).replace('Story', 'Truyện') if m else ''


def read_titles(path):
    """titles TSV: id<TAB>name<TAB>one-sentence description; '#' lines are comments."""
    out = {}
    if os.path.exists(path):
        with open(path, encoding='utf-8') as f:
            for ln in f:
                p = ln.rstrip('\n').split('\t')
                if not ln.startswith('#') and len(p) >= 2:
                    out[p[0]] = {'name': p[1], 'desc': p[2] if len(p) > 2 else ''}
    return out


def read_meanings(path):
    """meanings TSV: 'lemma|reading<TAB>Vietnamese meaning'; '#' lines are comments."""
    out = {}
    if path and os.path.exists(path):
        with open(path, encoding='utf-8') as f:
            for ln in f:
                if ln.startswith('#') or '\t' not in ln:
                    continue
                k, m = ln.rstrip('\n').split('\t', 1)
                if k and m.strip():
                    out[k] = m.strip()
    return out


def kana(s):
    return hira(s).replace('〜', '～')


def read_jlpt(path):
    """jlpt TSV: word<TAB>readings ('; ' between them)<TAB>level (5 = N5 … 1 = N1).
    -> {'w': {word: {reading: level}}, 'r': {reading: level}}; listed twice = the easier level."""
    out = {'w': defaultdict(dict), 'r': {}, 'k': {}}
    if path and os.path.exists(path):
        with open(path, encoding='utf-8') as f:
            for ln in f:
                p = ln.rstrip('\n').split('\t')
                if ln.startswith('#') or len(p) < 3:
                    continue
                w, n = (p[0] if KANJI.search(p[0]) else kana(p[0])), int(p[2])
                for r in (kana(x.strip()) for x in p[1].split(';') if x.strip()):
                    if not w.endswith('する'):                   # 勉強 べんきょう (する), 心配 しんぱいする
                        r = re.sub(r'\s*[(（]?する[)）]?$', '', r) or r
                    for ww, rr in {(w, r), (w[:-1], r[:-1]) if w.endswith('に') and r.endswith('に') else (w, r)}:   # すぐに -> すぐ
                        out['w'][ww][rr] = max(out['w'][ww].get(rr, 0), n)
                        out['r'][rr] = max(out['r'].get(rr, 0), n)
                        if KANJI.search(ww):                   # 終る = 終わる: same reading, same first kanji
                            kk = (rr, KANJI.search(ww).group())
                            out['k'][kk] = max(out['k'].get(kk, 0), n)
    return out


def jlpt_level(jlpt, key, base):
    """Level of a word (5 = N5 … 1 = N1), 0 when not on the lists.
    key is UniDic's lemma|reading (為る|する), base the word as written in the subtitles (する).
    The written form must match with the same reading; a word written in kana only matches by reading."""
    lemma, reading = key.split('|')[0], kana(key.split('|', 1)[1]) if '|' in key else ''
    found = []
    for w in {lemma, base} - {''}:
        rs = jlpt['w'].get(w if KANJI.search(w) else kana(w), {})
        found += [n for r, n in rs.items() if r == reading or not reading]
    if not found and reading:
        k = KANJI.search(base or lemma)                   # written in kana: any word with this reading
        found.append(jlpt['k'].get((reading, k.group()), 0) if k else jlpt['r'].get(reading, 0))
    return max(found) if found else 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('media_dir')
    p.add_argument('--series', required=True, help='file prefix, e.g. Doraemon')
    p.add_argument('--report', help='subsync report.json, used for episode titles')
    p.add_argument('--examples', type=int, default=4, help='example lines kept per word')
    p.add_argument('--meanings', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'meanings', 'vi.tsv'),
                   help='TSV of Vietnamese word meanings merged into the vocab (field m)')
    p.add_argument('--jlpt', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'meanings', 'jlpt.tsv'),
                   help='TSV of JLPT word levels merged into the vocab (field lv: 5 = N5 … 1 = N1)')
    a = p.parse_args(argv)
    meanings = read_meanings(a.meanings)
    jlpt = read_jlpt(a.jlpt)
    titles = read_titles(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'titles', a.series + '.tsv'))

    report = {}
    if a.report and os.path.exists(a.report):
        with open(a.report, encoding='utf-8') as f:
            report = {r['id']: r for r in json.load(f)}

    tk = Tokenizer()
    srts = sorted(glob.glob(os.path.join(glob.escape(a.media_dir), f'{a.series}-*.ja.srt')))
    if not srts:
        sys.exit(f'no {a.series}-*.ja.srt in {a.media_dir}')
    episodes = []
    vocab = defaultdict(lambda: {'n': 0, 'r': '', 'b': '', 'ex': []})
    gcount = defaultdict(int)
    for path in srts:
        name = os.path.basename(path)[:-len('.ja.srt')]          # Doraemon-0002
        ep_id = name[len(a.series) + 1:]
        ja = load_srt(path)
        vi_path = path[:-len('.ja.srt')] + '.vi.srt'
        vi = load_srt(vi_path) if os.path.exists(vi_path) else []
        lines = []
        for idx, (s, e, text) in enumerate(ja):
            toks, gids, gspans = tk.line(text)
            line = {'s': round(s, 2), 'e': round(e, 2), 't': toks}
            if gids:
                line['g'] = gids
                line['gs'] = gspans
                for g in gids:
                    gcount[g] += 1
            # Vietnamese line: the vi.srt cue that overlaps this line the most
            best, best_ov = None, 0.2
            for vs, ve, vt in vi:
                ov = min(e, ve) - max(s, vs)
                if ov > best_ov:
                    best, best_ov = vt, ov
            if best:
                line['vi'] = best
            lines.append(line)
            seen = set()
            for t in line['t']:
                lem = t.get('l')
                if not lem or t.get('sp') or lem in seen:
                    continue
                seen.add(lem)
                v = vocab[lem]
                v['n'] += 1
                v['r'] = v['r'] or t.get('r', '')
                v['b'] = v['b'] or t.get('b', '')
                if len(v['ex']) < a.examples and all(x[0] != ep_id for x in v['ex']):   # spread over episodes
                    v['ex'].append([ep_id, idx])
        video = next((os.path.basename(v) for v in glob.glob(os.path.join(glob.escape(a.media_dir), name + '.*'))
                      if os.path.splitext(v)[1].lower() in ('.mp4', '.mkv', '.webm', '.m4v')),
                     name + '.mp4')     # not on this computer any more: it is still on Drive under this name
        rec = report.get(ep_id, {})
        out = {'series': a.series, 'id': ep_id, 'video': video, 'lines': lines}
        with open(os.path.join(a.media_dir, name + '.sub.json'), 'w', encoding='utf-8') as f:
            json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
        episodes.append({'id': ep_id, 'video': video, 'sub': name + '.sub.json',
                         'title': story_title(rec.get('video')), 'lines': len(lines), 'vi': bool(vi),
                         'dur': round(ja[-1][1]) if ja else 0, **titles.get(ep_id, {})})
        print(name, len(lines), 'lines', '+vi' if vi else '', flush=True)

    with open(os.path.join(a.media_dir, f'{a.series}.index.json'), 'w', encoding='utf-8') as f:
        defs = grammar.definitions()
        for g, d in defs.items():
            d['n'] = gcount.get(g, 0)
        json.dump({'series': a.series, 'episodes': episodes, 'grammar': defs}, f, ensure_ascii=False, indent=0)
    for k, v in vocab.items():
        if k in meanings:
            v['m'] = meanings[k]
        lv = jlpt_level(jlpt, k, v['b'])
        if lv:
            v['lv'] = lv
    with open(os.path.join(a.media_dir, f'{a.series}.vocab.json'), 'w', encoding='utf-8') as f:
        json.dump(vocab, f, ensure_ascii=False, separators=(',', ':'))
    print(f'{len(episodes)} episodes, {len(vocab)} words, {sum(1 for v in vocab.values() if "m" in v)} with meaning')


if __name__ == '__main__':
    main()
