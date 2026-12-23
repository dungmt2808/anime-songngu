"""Tests for the data builder: JLPT levels, grammar patterns and where they sit in a line.
Run from tools/player:  python3.11 -m unittest discover -s tests
"""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import build_data  # noqa: E402
import find_broken  # noqa: E402
import grammar  # noqa: E402

JLPT = os.path.join(os.path.dirname(HERE), 'meanings', 'jlpt.tsv')


class CaptionMarks(unittest.TestCase):
    def test_marks_go_and_text_stays(self):
        self.assertEqual(build_data.clean('⚞のび太！⚟→'), 'のび太！')
        self.assertEqual(build_data.clean('≫ Này! →\nCậu kia ≪'), 'Này!\nCậu kia')
        self.assertEqual(build_data.clean('♬～《夢》〈昔〉'), '♬～《夢》〈昔〉')      # these say something

    def test_every_caption_keeps_its_place(self):
        with tempfile.NamedTemporaryFile('w', suffix='.srt', delete=False, encoding='utf-8') as f:
            f.write('1\n00:00:01,000 --> 00:00:02,000\n→\n\n2\n00:00:03,000 --> 00:00:04,000\nはい→\n')
        try:
            self.assertEqual(build_data.load_srt(f.name), [(1.0, 2.0, ''), (3.0, 4.0, 'はい')])
        finally:
            os.unlink(f.name)


class OnlyTranslated(unittest.TestCase):
    def build(self, *extra):
        cue = '1\n00:00:01,000 --> 00:00:02,000\n'
        with tempfile.TemporaryDirectory() as d:
            for name, text in (('Demo-0001.ja', 'はい'), ('Demo-0001.vi', 'Vâng'), ('Demo-0002.ja', '猫だ')):
                with open(os.path.join(d, name + '.srt'), 'w', encoding='utf-8') as f:
                    f.write(cue + text + '\n')
            with contextlib.redirect_stdout(io.StringIO()):
                build_data.main([d, '--series', 'Demo', *extra])
            with open(os.path.join(d, 'Demo.index.json'), encoding='utf-8') as f:
                index = [e['id'] for e in json.load(f)['episodes']]
            with open(os.path.join(d, 'Demo.vocab.json'), encoding='utf-8') as f:
                return index, '猫' in f.read()

    def test_all_episodes_by_default(self):
        self.assertEqual(self.build(), (['0001', '0002'], True))

    def test_untranslated_ones_and_their_words_stay_out(self):
        self.assertEqual(self.build('--only-vi'), (['0001'], False))


class StudyFields(unittest.TestCase):
    def test_episode_count_usual_spelling_and_grammar_examples(self):
        with tempfile.TemporaryDirectory() as d:
            for n, texts in ((1, ['すっごいね', 'すごい人だ', 'すごい雨だ']), (2, ['すごい猫だよ', '猫を食べてしまった'])):
                with open(os.path.join(d, f'Demo-000{n}.ja.srt'), 'w', encoding='utf-8') as f:
                    f.write('\n'.join(f'{i}\n00:00:0{i},000 --> 00:00:0{i},900\n{t}\n' for i, t in enumerate(texts, 1)))
            with contextlib.redirect_stdout(io.StringIO()):
                build_data.main([d, '--series', 'Demo'])
            with open(os.path.join(d, 'Demo.vocab.json'), encoding='utf-8') as f:
                v = {w['b']: w for w in json.load(f).values()}
            with open(os.path.join(d, 'Demo.index.json'), encoding='utf-8') as f:
                g = json.load(f)['grammar']
        self.assertEqual((v['すごい']['e'], v['すごい']['n']), (2, 4))
        self.assertEqual(v['猫']['e'], 1)
        self.assertNotIn('e', v['を'])                                 # a particle is nothing to learn as a word
        self.assertEqual(g['te_shimau']['ex'], [['0002', 1]])


class SeriesFacts(unittest.TestCase):
    def test_name_kind_and_cover(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(build_data.series_facts('Demo', d), {})
            self.assertEqual(build_data.series_facts('Movie', d), {'name': 'Phim điện ảnh', 'kind': 'movie'})
            with open(os.path.join(d, 'Maruko.thumbs.json'), 'w') as f:
                json.dump({'0002': 'data:b', '0001': 'data:a'}, f)
            self.assertEqual(build_data.series_facts('Maruko', d), {'name': 'Chibi Maruko-chan', 'cover': 'data:a'})
            with open(os.path.join(d, 'Doraemon.thumbs.json'), 'w') as f:
                json.dump({'0001': 'data:a', '0005': 'data:e'}, f)
            self.assertEqual(build_data.series_facts('Doraemon', d)['cover'], 'data:e')       # the one chosen in series.tsv


class HanViet(unittest.TestCase):
    def test_reading_of_a_word(self):
        path = os.path.join(os.path.dirname(JLPT), 'hanviet.tsv')
        t = build_data.read_meanings(path)
        hv = lambda w: build_data.han_viet(t, w)
        self.assertEqual([hv(w) for w in ('宿題', '食べ物', '人々', 'する')], ['túc đề', 'thực vật', 'nhân nhân', ''])
        self.assertEqual([hv(w) for w in ('音楽', '楽しい', '社長', '長い', '使う', '天使')],       # the reading depends on the word
                         ['âm nhạc', 'lạc', 'xã trưởng', 'trường', 'sử', 'thiên sứ'])
        self.assertEqual(hv('申し込み'), 'thân')                      # 込 was made in Japan: no reading
        with open(path, encoding='utf-8') as f:
            rows = [ln.split('\t')[0] for ln in f if not ln.startswith('#')]
        self.assertEqual(len(rows), len(set(rows)))


class Pitch(unittest.TestCase):
    def test_accent_of_a_word(self):
        t = build_data.read_pitch(os.path.join(os.path.dirname(JLPT), 'pitch.tsv'))
        pa = lambda key, base: build_data.pitch(t, key, base)[0]
        self.assertEqual([pa('橋|はし', '橋'), pa('箸|はし', '箸'), pa('端|はし', '端')], [[2], [1], [0]])      # same sound, three melodies
        self.assertEqual([pa('食べる|たべる', '食べる'), pa('テレビ|てれび', 'テレビ'), pa('友達|ともだち', 'ともだち')], [[2], [1], [0]])
        self.assertEqual([pa('此れ|これ', 'これ'), pa('為る|する', 'する')], [[0], [0]])                          # not これ "hey", not 擦る
        self.assertEqual([build_data.pitch(t, k, b) for k, b in (('皆|みな', '皆'), ('皆|みな', 'みんな'), ('何|なに', 'なん'))],
                         [([2], []), ([2], [3]), ([1], [])])                                                      # the form that is said has its own
        self.assertEqual(pa('のび太|のびた', 'のび太'), [])

    def test_every_accent_falls_inside_the_word(self):
        small = 'ゃゅょぁぃぅぇぉゎャュョァィゥェォヮ'
        with open(os.path.join(os.path.dirname(JLPT), 'pitch.tsv'), encoding='utf-8') as f:
            rows = [ln.rstrip('\n').split('\t') for ln in f if not ln.startswith('#')]
        self.assertGreater(len(rows), 70000)
        bad = [r for r in rows if max(map(int, r[2].split(','))) > sum(c not in small for c in r[1])]
        self.assertLess(len(bad), 20, bad[:5])


class BrokenParts(unittest.TestCase):
    # one second of picture = 100 bytes, its sound right behind it; a keyframe every 4 s
    video = [(float(t), t * 120, 100, t % 4 == 0) for t in range(20)]
    audio = [(float(t), t * 120 + 100, 20, True) for t in range(20)]

    def test_from_the_first_damage_to_the_next_clean_keyframe(self):
        f = lambda *seconds: find_broken.parts(self.video, self.audio, {t * 120 for t in seconds})
        self.assertEqual(f(), [])
        self.assertEqual(f(5, 6), [(4.0, 8.0)])                  # the sound between the last good picture and the damage is not sure
        self.assertEqual(f(2, 13), [(1.0, 4.0), (12.0, 16.0)])
        self.assertEqual(f(5, 7, 9), [(4.0, 12.0)])              # one jump, not two in a row
        self.assertEqual(f(18), [])                              # no clean picture after it

    def test_nal_units_must_fill_the_packet(self):
        good, bad = b'\0\0\0\3abc\0\0\0\1d', b'\0\0\0\3abc\0\0\1\1d'
        self.assertTrue(find_broken.whole(io.BytesIO(b'xx' + good), 2, len(good)))
        self.assertFalse(find_broken.whole(io.BytesIO(bad), 0, len(bad)))


class JlptLevel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.j = build_data.read_jlpt(JLPT)

    def lv(self, key, base):
        return build_data.jlpt_level(self.j, key, base)

    def test_words_on_the_lists(self):
        self.assertEqual(self.lv('食べる|たべる', '食べる'), 5)
        self.assertEqual(self.lv('手伝う|てつだう', '手伝う'), 4)
        self.assertEqual(self.lv('宿題|しゅくだい', '宿題'), 5)

    def test_unidic_writes_it_another_way(self):
        self.assertEqual(self.lv('為る|する', 'する'), 5)            # lemma 為る, written する
        self.assertEqual(self.lv('御前|おまえ', 'お前'), self.lv('お前|おまえ', 'お前'))
        self.assertGreater(self.lv('終る|おわる', '終わる'), 0)       # same reading, same first kanji
        self.assertEqual(self.lv('直ぐ|すぐ', 'すぐ'), 5)            # listed as すぐに

    def test_same_kanji_other_reading_is_not_that_word(self):
        self.assertEqual(self.lv('君|くん', '君'), 0)                # the suffix, not きみ

    def test_not_on_the_lists(self):
        self.assertEqual(self.lv('ドラえもん|どらえもん', 'ドラえもん'), 0)
        self.assertEqual(self.lv('', ''), 0)

    def test_listed_twice_keeps_the_easier_level(self):
        with tempfile.NamedTemporaryFile('w', suffix='.tsv', delete=False, encoding='utf-8') as f:
            f.write('# comment\n勉強\tべんきょう (する)\t3\n勉強\tべんきょう\t5\n心配\tしんぱいする\t4\n')
        try:
            j = build_data.read_jlpt(f.name)
        finally:
            os.unlink(f.name)
        self.assertEqual(build_data.jlpt_level(j, '勉強|べんきょう', '勉強'), 5)
        self.assertEqual(build_data.jlpt_level(j, '心配|しんぱい', '心配'), 4)   # する cut off the reading
        self.assertEqual(build_data.read_jlpt(None)['r'], {})


class Grammar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tk = build_data.Tokenizer(build_data.read_jlpt(JLPT))

    def line(self, text):
        return self.tk.line(text)

    def where(self, text, gid):
        toks, ids, gs = self.line(text)
        text_of = lambda a, b: ''.join(p[0] for t in toks[a:b] if 'p' in t for p in t['p'])
        return [text_of(a, b) for g, a, b in gs if g == gid]

    def test_every_pattern_has_a_level_a_short_meaning_and_an_explanation(self):
        d = grammar.definitions()
        self.assertEqual(len(d), len(grammar.PATTERNS))
        for gid, x in d.items():
            self.assertIn(x['level'], ('N5', 'N4', 'N3', 'N2', 'N1'), gid)
            self.assertTrue(x['short'] and len(x['short']) <= 18, gid)          # fits under two words on a phone
            self.assertTrue(x['vi'], gid)
        self.assertEqual(len(set(d)), len(grammar.PATTERNS), 'two patterns with the same id')

    def test_spans_point_at_the_words_of_the_pattern(self):
        self.assertEqual(self.where('ドラ焼き食べよう！', 'volitional'), ['食べよう'])
        self.assertEqual(self.where('宿題をやらなきゃ。', 'nakereba'), ['なきゃ'])     # the verb keeps its own meaning
        self.assertTrue(any('ないで' in s for s in self.where('行かないで！', 'naide')))

    def test_new_patterns(self):
        for text, gid in [('勝つために練習する。', 'tame'), ('ご飯を食べてから遊ぶ。', 'te_kara'),
                          ('寝る前に歯を磨く。', 'mae_ni'), ('百円しかない。', 'shika_nai'),
                          ('早く寝たほうがいい。', 'hou_ga_ii'), ('泳げるようになった。', 'you_ni_naru'),
                          ('行くかどうか分からない。', 'ka_douka'), ('雨が降っても行く。', 'temo'),
                          ('のび太のくせに生意気だ。', 'kuse_ni'), ('君のせいだ。', 'sei'),
                          ('明日は休みだっけ？', 'kke'), ('負けるもんか！', 'mono_ka'),
                          ('出かけようとした。', 'you_to_suru'), ('嬉しくてたまらない。', 'tamaranai')]:
            with self.subTest(text):
                self.assertIn(gid, self.line(text)[1])

    def test_a_longer_pattern_hides_the_one_inside(self):
        ids = self.line('宿題をやらなきゃ。')[1]
        self.assertIn('nakereba', ids)
        self.assertNotIn('nai', ids)
        ids = self.line('出かけようとした。')[1]
        self.assertNotIn('volitional', ids)

    def test_spans_and_find_agree(self):
        toks = [('食べ', '食べる', '動詞', '連用形-一般'), ('て', 'て', '助詞', '*'), ('いる', '居る', '動詞', '終止形-一般')]
        self.assertEqual(grammar.find(toks), list(dict.fromkeys(g for g, _, _ in grammar.spans(toks))))
        self.assertIn(('te_iru', 1, 3), grammar.spans(toks))                  # ている, not the verb

    def test_line_break_and_speaker_tokens_are_counted(self):
        toks, ids, gs = self.line('（のび太）待って\nドラ焼き食べよう！')
        self.assertTrue(toks[0].get('sp'))
        br = next(i for i, t in enumerate(toks) if t.get('br'))
        vol = [x for x in gs if x[0] == 'volitional'][0]
        self.assertGreater(vol[1], br)
        self.assertEqual(''.join(p[0] for t in toks[vol[1]:vol[2]] for p in t['p']), '食べよう')

    def furi(self, text):
        return [tuple(p) for t in self.line(text)[0] for p in t.get('p', []) if p[1]]

    def test_everyday_readings(self):
        for text, want in [('何をしてるの？', ('何', 'なに')), ('何だ？', ('何', 'なん')), ('何で？', ('何', 'なん')), ('何も', ('何', 'なに')),
                           ('何回も', ('何', 'なん')), ('明日行く', ('明日', 'あした')), ('私は', ('私', 'わたし')), ('絵を描いた', ('描', 'か')),
                           ('脅かすな', ('脅', 'おど')), ('ドアの開く音', ('開', 'あ')), ('口を開く', ('開', 'ひら')), ('ハナ夫！', ('夫', 'お')),
                           ('私の夫です', ('夫', 'おっと')), ('誕生日だ', ('誕生日', 'たんじょうび')), ('図書館へ', ('図書館', 'としょかん'))]:
            with self.subTest(text):
                self.assertIn(want, self.furi(text))

    def test_end_of_a_caption(self):
        def last(text):
            t = self.tk.line(text)[0][-1]
            return t['l'], t['c']
        self.assertEqual(last('みんなの大会で'), ('で|で', '助詞'))
        words = lambda text: {''.join(p[0] for p in t['p']): t for t in self.tk.line(text)[0]}
        self.assertEqual(words('人が大勢')['大勢']['r'], 'おおぜい')
        self.assertEqual(words('帰～ろ！')['帰']['p'], [['帰', 'かえ']])

    def test_words_kept_whole(self):
        for text, key in [('お母さん', 'お母さん|おかあさん'), ('ドラ焼き', 'どら焼き|どらやき'), ('自転車', '自転車|じてんしゃ'),
                          ('つまらない', 'つまらない|つまらない'), ('アリの怪力', '蟻|あり')]:
            with self.subTest(text):
                self.assertIn(key, [t.get('l') for t in self.line(text)[0]])
        self.assertNotIn('日中', [''.join(p[0] for p in t['p']) for t in self.line('一日中')[0]])

    def test_speakers_in_plain_brackets_and_half_width_kana(self):
        toks = self.line('(ｽﾈ夫)おい')[0]
        self.assertEqual(''.join(p[0] for t in toks if t.get('sp') for p in t['p']), '(スネ夫)')
        self.assertFalse(toks[-1].get('sp'))

    def test_look_alikes_are_not_patterns(self):
        for text, gid in [('そうだ そうだ！', 'sou_hear'), ('なんだ そうだったのか', 'sou_hear'), ('あら そうなの？', 'sou_look'), ('おいしそうだ', 'sou_hear'), ('そ～れ！', 'passive'), ('一度にたくさん', 'tabi'), ('目が前についている', 'ni_tsuite'),
                          ('石のようにする', 'you_ni_suru'), ('ウッフ～ン', 'nai'), ('相談したい事がある', 'koto_aru'), ('こう暗くちゃしょうがない', 'tamaranai')]:
            with self.subTest(text):
                self.assertNotIn(gid, self.line(text)[1])
        for text, gid in [('雨が降るそうだ', 'sou_hear'), ('悪いそうです', 'sou_hear'), ('元気だそうだ', 'sou_hear'), ('言ってられない', 'passive'), ('誰かにかわいがられる', 'passive'), ('会うたびに', 'tabi'), ('歴史について話す', 'ni_tsuite'),
                          ('食べないようにする', 'you_ni_suru'), ('行ったことがある', 'koto_aru'), ('しょうがないなあ', 'shouganai')]:
            with self.subTest(text):
                self.assertIn(gid, self.line(text)[1])

    def test_no_meaning_is_cut_to_nothing(self):
        for k, m in build_data.read_meanings(os.path.join(os.path.dirname(HERE), 'meanings', 'vi.tsv')).items():
            self.assertTrue(m.strip(), k)

    def test_names_are_marked(self):
        toks = self.line('しずかちゃん、静かに')[0]
        self.assertEqual([bool(t.get('pn')) for t in toks if t.get('r') == 'しずか'], [True, False])
        toks = self.line('ドラえもんとのび太。')[0]
        self.assertTrue(all(t.get('pn') for t in toks if t.get('b') in ('ドラえもん', 'のび太')))
        self.assertFalse(any(t.get('pn') for t in toks if t.get('c') == '助詞'))


if __name__ == '__main__':
    unittest.main()
