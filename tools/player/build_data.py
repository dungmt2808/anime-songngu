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
import unicodedata
from concurrent.futures import ProcessPoolExecutor
from collections import Counter, defaultdict

import fugashi
import pysubs2

import grammar
from find_broken import read_broken

KANJI = re.compile(r'[㐀-鿿々〆ヵヶ]')
SPEAKER = re.compile(r'（[^（）]{1,15}）|\([^()]{1,15}\)')
SKIP_POS = {'補助記号', '空白', '記号'}
CONTENT_POS = {'名詞', '動詞', '形容詞', '形状詞', '副詞', '連体詞', '接続詞', '代名詞'}      # words to learn: same as isStudyWord() in gloss.js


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


# Names the tokenizer cuts up or takes for a common word (ハナ夫 = nose + husband, しずか = quiet).
# しずかに / しずかな stay the ordinary word.
NAMES = re.compile(r'ドラえ[ー～〜]*も[ー～〜]*ん|ドラ(?=え|ちゃ|たち)|のび(?:太|作|助|犬)|のび(?=ちゃ|選手)|スネ(?:夫|丸|太郎)|スネ(?=ちゃ)'
                   r'|スネツグ|ハリマキシ|[ァ-ヶー]{1,8}夫|もて夫|はる夫|(?:しずか|シズカ)(?![にな])')
# words UniDic cuts in two and the JLPT lists do not have
COMPOUNDS = {'ドラ焼き': 'どらやき', 'どら焼き': 'どらやき', 'タイムマシン': 'たいむましん', 'タケコプター': 'たけこぷたー',
             'ザマス': 'ざます', '一昨年': 'おととし'}
HALF_KANA = re.compile(r'[\uff66-\uff9f]+')
NOUNISH = {'名詞', '接尾辞', '接頭辞', '代名詞', '形状詞'}


class Tokenizer:
    def __init__(self, jlpt=None):
        self.t = fugashi.Tagger()
        # word -> reading, for words of two or more tokens: 誕生|日 -> 誕生日 たんじょうび
        self.compounds = dict(COMPOUNDS)
        for w, rs in (jlpt or {}).get('w', {}).items():
            if len(w) > 1 and len(rs) == 1 and KANJI.search(w):
                self.compounds.setdefault(w, next(iter(rs)))

    def words(self, row):
        """UniDic's tokens for one row, as dicts, with its known mistakes for this kind of dialogue put right."""
        out, pos = [], 0
        for w in self.t(row):
            f = w.feature
            start = row.find(w.surface, pos)
            start = pos if start < 0 else start
            pos = start + len(w.surface)
            get = lambda k: getattr(f, k, None) or '*'
            out.append({'s': w.surface, 'at': start, 'ws': bool(w.white_space), 'kana': get('kana'), 'lemma': get('lemma').split('-')[0],
                        'lf': get('lForm'), 'c': f.pos1, 'c2': get('pos2'), 'base': get('orthBase'), 'form': get('cForm')})
        out = self._join(out)
        for m in NAMES.finditer(row):
            for w in out:
                if m.start() <= w['at'] < m.end() and w['c'] not in SKIP_POS:
                    w['c2'] = '固有名詞'
                    if w['s'] == '夫':
                        w['kana'] = w['lf'] = 'オ'
        for i, w in enumerate(out):
            _reading(w, out[i - 1] if i else None, out[i + 1] if i + 1 < len(out) else None)
        return out

    def _join(self, ws):
        """誕生|日 -> 誕生日, ドラ|焼き -> ドラ焼き: one word with its own reading and meaning."""
        out, i = [], 0
        while i < len(ws):
            for n in (4, 3, 2):
                part = ws[i:i + n]
                if len(part) < n or any(w['c'] not in NOUNISH or w['c2'] == '数詞' for w in part) or any(w['ws'] for w in part[1:]) \
                        or (out and out[-1]['c2'] == '数詞'):              # 一|日|中 is not 日中
                    continue
                s = ''.join(w['s'] for w in part)
                if s in self.compounds:
                    r = self.compounds[s]
                    lemma = 'どら焼き' if s == 'ドラ焼き' else s
                    out.append({**part[0], 's': s, 'kana': r, 'lf': r, 'lemma': lemma, 'base': s, 'c': '名詞', 'c2': '普通名詞', 'form': '*'})
                    i += n
                    break
            else:
                out.append(ws[i])
                i += 1
        return out

    def line(self, text):
        """-> list of tokens. A token is {"p": pieces, "l": lemma, "c": pos} or {"br": 1}.
        Speaker names in （ ） get "sp": 1 so the player can colour them and skip them in the vocab."""
        text = HALF_KANA.sub(lambda m: unicodedata.normalize('NFKC', m.group()), text)      # ｽﾈ夫 -> スネ夫
        toks, gram, at = [], [], []          # at[k] = place in toks of gram[k]
        for k, row in enumerate(text.split('\n')):
            if k:
                toks.append({'br': 1})
            spans = [(m.start(), m.end()) for m in SPEAKER.finditer(row)]
            for w in self.words(row):
                if w['ws']:                                # half-width spaces are not tokens
                    toks.append({'p': [[' ', '']], 'c': '空白'})
                tok = {'p': ruby_pieces(w['s'], w['kana']), 'c': w['c']}
                if w['lemma'] != '*' and w['c'] not in SKIP_POS:
                    tok['r'] = hira(w['lf']) if w['lf'] != '*' else ''
                    # word key = lemma|reading: 君 read キミ (you) and 君 read クン (suffix) are different words
                    tok['l'] = w['lemma'] + '|' + tok['r']
                    tok['b'] = w['base'] if w['base'] != '*' else tok['l']      # dictionary form as written: する, not 為る
                if w['form'] != '*':
                    tok['f'] = w['form']                    # conjugation form, e.g. 連用形-促音便
                if any(a <= w['at'] < b for a, b in spans):
                    tok['sp'] = 1
                if w['c2'] == '固有名詞':
                    tok['pn'] = 1                           # a name: the player shows no meaning under it
                at.append(len(toks))
                toks.append(tok)
                gram.append((w['s'], w['lemma'], w['c'], w['form']))
        found = grammar.spans(gram)
        # where each grammar pattern sits: [id, first token, last token + 1] in toks
        return toks, list(dict.fromkeys(g for g, _, _ in found)), [[g, at[a], at[b - 1] + 1] for g, a, b in found]


def _reading(w, prev, nxt):
    """Readings UniDic gets wrong in everyday speech (it prefers the bookish one). Changes w in place."""
    s, after = w['s'], nxt['s'] if nxt and not nxt['ws'] else ''
    if s == '何' and w['c'] == '代名詞':                      # 何だ 何で 何の 何と = なん, 何を 何が 何も 何か 何？ = なに
        w['kana'] = 'ナン' if after[:1] and after[0] in 'だでとなのてたっ' else 'ナニ'
    elif w['lf'] == 'アリ' and s == 'アリ' and after[:1] not in ('エ', 'え', '得'):       # アリの怪力: ants, not 有り
        w['lemma'], w['base'] = '蟻', 'アリ'
    elif s in ('つまら', 'つまん', '詰まら') and after[:1] == 'な':                      # つまらない, not つまる + ない
        w['lemma'] = w['lf'] = w['base'] = 'つまらない'
    elif s == 'だき' and w['lf'] == 'タキ':                                        # いっただきまーす
        w['lemma'], w['lf'], w['base'] = '頂く', 'イタダク', 'いただく'
    elif s == 'で' and w['lemma'] == 'だ' and prev and prev['c'] in ('名詞', '代名詞') and not nxt:   # 大会で at the end of a caption
        w['lemma'], w['lf'], w['c'], w['base'], w['form'] = 'で', 'デ', '助詞', 'で', '*'
    elif s == '大勢':
        w['kana'] = w['lf'] = 'オオゼイ'
    elif s == '帰' and after[:1] in ('ッ', '～'):                                     # 帰ッテ, 帰～ろ
        w['kana'] = 'カエ'
    elif s == '明日':
        w['kana'] = w['lf'] = 'アシタ'
    elif w['lf'] == 'ワタクシ' and s == '私':
        w['kana'] = w['lf'] = 'ワタシ'
    elif w['lf'] == 'エガク' and s.startswith('描'):
        w['kana'], w['lf'] = re.sub('^エガ', 'カ', w['kana']), 'カク'
    elif w['lf'] == 'オビヤカス':
        w['kana'], w['lf'] = re.sub('^オビヤカ', 'オドカ', w['kana']), 'オドカス'
    elif s in ('開く', '開い') and w['lf'] == 'ヒラク' and prev and prev['s'] in ('が', 'の'):       # ドアが開く: opens by itself
        w['kana'], w['lf'] = re.sub('^ヒラ', 'ア', w['kana']), 'アク'


# Marks of TV captions: → "goes on in the next caption", ⚞⚟≫≪ "voice from off screen". Noise when reading.
# ♬ (music), 《》 (thoughts) and 〈〉 (narrator) say something, so they stay.
MARKS = re.compile(r'[→⚞⚟≫≪]')


def clean(text):
    return '\n'.join(MARKS.sub('', row).strip() for row in text.split('\n')).strip()


def load_srt(path):
    subs = pysubs2.load(path, encoding='utf-8')
    # every caption with text keeps its place, so line numbers stay the same as in vi.tsv
    return [(e.start / 1000, e.end / 1000, clean(e.plaintext)) for e in subs if e.plaintext.strip()]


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


def series_facts(series, media_dir):
    """What the home screen says of a series (titles/series.tsv): full name, kind, and a cover: the picture of the
    episode named there, else of the first one."""
    out, cover = {}, ''
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'titles', 'series.tsv'), encoding='utf-8') as f:
        for ln in f:
            p = ln.rstrip('\n').split('\t') + [''] * 3
            if p[0] == series:
                out['name'], cover = p[1], p[3]
                if p[2]:
                    out['kind'] = p[2]
    thumbs = os.path.join(media_dir, f'{series}.thumbs.json')
    if os.path.exists(thumbs):
        with open(thumbs, encoding='utf-8') as f:
            pics = json.load(f)
        if pics:
            out['cover'] = pics.get(cover) or pics[min(pics)]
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


def read_pitch(path):
    """pitch TSV: word<TAB>reading<TAB>accents. -> {(word, reading) in hiragana: [accent, ...], word as written in kana: the same}"""
    out = {}
    if path and os.path.exists(path):
        with open(path, encoding='utf-8') as f:
            for ln in f:
                p = ln.rstrip('\n').split('\t')
                if not ln.startswith('#') and len(p) == 3:
                    out[kana(p[0]), kana(p[1])] = a = [int(x) for x in p[2].split(',')]
                    if p[0] == p[1]:
                        out[p[0]] = a
    return out


def pitch(table, key, base):
    """Pitch accents of a word: the mora after which the voice falls, 0 = it does not fall. [] = not known.
    The word must match with its reading: はし is bridge, chopsticks or edge, each with its own melody.
    -> (accents of the reading in the key, accents of the word as it is mostly said when that differs: みな, みんな)"""
    lemma, _, reading = key.partition('|')
    other = not KANJI.search(base) and kana(base) != kana(reading)
    # これ alone could also be "hey": the lemma 此れ tells
    ways = [lemma, reading] if other else [base, lemma] if KANJI.search(base) else [lemma, base]
    own = next((table[kana(w), kana(reading)] for w in ways if (kana(w), kana(reading)) in table), [])
    return own, table.get(base, []) if other else []        # exactly as written: なん (what) is not ナン (bread)


def han_viet(table, word):
    """Sino-Vietnamese reading of a word written with kanji: 勉強 -> miễn cưỡng, 食べ物 -> thực vật. '' = none."""
    if word in table:
        return table[word]
    out = []
    for ch in word:
        hv = out[-1] if ch == '々' and out else table.get(ch)
        if hv:
            out.append(hv)
    return ' '.join(out)


_tk = None


def _start(jlpt):
    global _tk
    _tk = Tokenizer(jlpt)


def _words(path):
    """The slow part, one episode per process: every line of an episode cut into words."""
    return [_tk.line(text) for _, _, text in load_srt(path)]


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('media_dir')
    p.add_argument('--series', required=True, help='file prefix, e.g. Doraemon')
    p.add_argument('--report', help='subsync report.json, used for episode titles')
    p.add_argument('--only-vi', action='store_true', help='leave out episodes that have no .vi.srt yet')
    p.add_argument('--examples', type=int, default=4, help='example lines kept per word')
    p.add_argument('--meanings', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'meanings', 'vi.tsv'),
                   help='TSV of Vietnamese word meanings merged into the vocab (field m)')
    p.add_argument('--jlpt', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'meanings', 'jlpt.tsv'),
                   help='TSV of JLPT word levels merged into the vocab (field lv: 5 = N5 … 1 = N1)')
    p.add_argument('--hanviet', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'meanings', 'hanviet.tsv'),
                   help='TSV of Sino-Vietnamese readings merged into the vocab (field hv)')
    p.add_argument('--pitch', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'meanings', 'pitch.tsv'),
                   help='TSV of pitch accents merged into the vocab (field pa)')
    a = p.parse_args(argv)
    accents = read_pitch(a.pitch)
    meanings, hanviet = read_meanings(a.meanings), read_meanings(a.hanviet)
    jlpt = read_jlpt(a.jlpt)
    titles = read_titles(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'titles', a.series + '.tsv'))
    broken = read_broken(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'titles', a.series + '.broken.tsv'))

    report = {}
    if a.report and os.path.exists(a.report):
        with open(a.report, encoding='utf-8') as f:
            report = {r['id']: r for r in json.load(f)}

    srts = sorted(glob.glob(os.path.join(glob.escape(a.media_dir), f'{a.series}-*.ja.srt')))
    if a.only_vi:
        srts = [x for x in srts if os.path.exists(x[:-len('.ja.srt')] + '.vi.srt')]
    if not srts:
        sys.exit(f'no {a.series}-*.ja.srt in {a.media_dir}')
    episodes = []
    vocab = defaultdict(lambda: {'n': 0, 'r': '', 'b': '', 'ex': []})
    gcount, gex = defaultdict(int), defaultdict(list)
    bases = defaultdict(Counter)
    pool = ProcessPoolExecutor(min(8, os.cpu_count() or 1, len(srts)), initializer=_start, initargs=(jlpt,))
    for path, words in zip(srts, pool.map(_words, srts)):
        name = os.path.basename(path)[:-len('.ja.srt')]          # Doraemon-0002
        ep_id = name[len(a.series) + 1:]
        ja = load_srt(path)
        vi_path = path[:-len('.ja.srt')] + '.vi.srt'
        vi = load_srt(vi_path) if os.path.exists(vi_path) else []
        lines, content = [], set()
        for idx, (s, e, text) in enumerate(ja):
            toks, gids, gspans = words[idx]
            line = {'s': round(s, 2), 'e': round(e, 2), 't': toks}
            if gids:
                line['g'] = gids
                line['gs'] = gspans
                for g in gids:
                    gcount[g] += 1
                    if len(gex[g]) < a.examples and all(x[0] != ep_id for x in gex[g]) and 6 <= len(text.replace('\n', '')) <= 30:
                        gex[g].append([ep_id, idx])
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
                if not lem or t.get('sp'):
                    continue
                if t['c'] in CONTENT_POS and 'pn' not in t:
                    content.add(lem)
                if lem in seen:
                    continue
                seen.add(lem)
                v = vocab[lem]
                v['n'] += 1
                v['r'] = v['r'] or t.get('r', '')
                bases[lem][t.get('b', '')] += 1
                if len(v['ex']) < a.examples and all(x[0] != ep_id for x in v['ex']):   # spread over episodes
                    v['ex'].append([ep_id, idx])
        for lem in content:
            vocab[lem]['e'] = vocab[lem].get('e', 0) + 1          # episodes with it, as a word to learn (no particle, no name)
        video = next((os.path.basename(v) for v in glob.glob(os.path.join(glob.escape(a.media_dir), name + '.*'))
                      if os.path.splitext(v)[1].lower() in ('.mp4', '.mkv', '.webm', '.m4v')),
                     name + '.mp4')     # not on this computer any more: it is still on Drive under this name
        rec = report.get(ep_id, {})
        out = {'series': a.series, 'id': ep_id, 'video': video, 'lines': lines}
        with open(os.path.join(a.media_dir, name + '.sub.json'), 'w', encoding='utf-8') as f:
            json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
        episodes.append({'id': ep_id, 'video': video, 'sub': name + '.sub.json',
                         'title': story_title(rec.get('video')), 'lines': len(lines), 'vi': bool(vi),
                         'dur': round(ja[-1][1]) if ja else 0, **titles.get(ep_id, {}),
                         **({'skip': broken[ep_id]} if ep_id in broken else {})})
        print(name, len(lines), 'lines', '+vi' if vi else '', flush=True)

    pool.shutdown()
    with open(os.path.join(a.media_dir, f'{a.series}.index.json'), 'w', encoding='utf-8') as f:
        defs = grammar.definitions()
        for g, d in defs.items():
            d['n'] = gcount.get(g, 0)
            d['ex'] = gex.get(g, [])
        json.dump({'series': a.series, **series_facts(a.series, a.media_dir), 'episodes': episodes, 'grammar': defs}, f, ensure_ascii=False, indent=0)
    for k, v in vocab.items():
        v['b'] = bases[k].most_common(1)[0][0]             # as it is mostly written: すごい, not the すっごい of the first line
        if k in meanings:
            v['m'] = meanings[k]
        hv = han_viet(hanviet, v['b'])
        if hv:
            v['hv'] = hv
        lv = jlpt_level(jlpt, k, v['b'])
        if lv:
            v['lv'] = lv
        if v.get('e'):                                     # a particle has no melody of its own
            v.update({f: a for f, a in zip(('pa', 'pb'), pitch(accents, k, v['b'])) if a})
    with open(os.path.join(a.media_dir, f'{a.series}.vocab.json'), 'w', encoding='utf-8') as f:
        json.dump(vocab, f, ensure_ascii=False, separators=(',', ':'))
    print(f'{len(episodes)} episodes, {len(vocab)} words, {sum(1 for v in vocab.values() if "m" in v)} with meaning')


if __name__ == '__main__':
    main()
