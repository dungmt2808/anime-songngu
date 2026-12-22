"""python3.11 -m unittest discover -s tests -v   (from tools/translate)"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import apply  # noqa: E402
import prep  # noqa: E402

SRT = """1
00:00:01,000 --> 00:00:02,500
（のび太）ドラえも～ん。

2
00:00:03,000 --> 00:00:05,000
宿題なら　ダメ！
うーん…。

3
00:00:06,000 --> 00:00:07,000
はーい。
"""


class Translate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.srt = os.path.join(self.tmp, 'Show-0001.ja.srt')
        with open(self.srt, 'w', encoding='utf-8') as f:
            f.write(SRT)

    def test_lines_tsv(self):
        lines = prep.load_lines(self.srt)
        out = os.path.join(self.tmp, 'lines.tsv')
        prep.write_tsv(lines, out)
        rows = open(out, encoding='utf-8').read().splitlines()
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[1], '1\t3.0\t宿題なら　ダメ！ / うーん…。')

    def test_check_catches_missing_and_leftover_kana(self):
        self.assertEqual(apply.check(2, {0: 'A', 1: 'B'}), [])
        problems = apply.check(3, {0: 'A', 1: 'Còn ダメ'})
        self.assertIn('missing line 2', problems)
        self.assertTrue(any('kana' in p for p in problems))

    def test_write_srt_keeps_timing_and_breaks(self):
        work = os.path.join(self.tmp, 'work', 'Show-0001')
        os.makedirs(work)
        with open(os.path.join(work, 'vi.tsv'), 'w', encoding='utf-8') as f:
            f.write('# comment\n0\tDoraemon ơi!\n1\tBài tập thì không! / Ưmm...\n2\tVâng!\n')
        apply.main([self.srt, '--work', os.path.join(self.tmp, 'work')])
        import pysubs2
        vi = pysubs2.load(self.srt.replace('.ja.srt', '.vi.srt'))
        self.assertEqual([e.start for e in vi], [1000, 3000, 6000])
        self.assertEqual(vi[1].plaintext, 'Bài tập thì không!\nƯmm...')

    def test_apply_refuses_incomplete(self):
        work = os.path.join(self.tmp, 'work', 'Show-0001')
        os.makedirs(work)
        with open(os.path.join(work, 'vi.tsv'), 'w', encoding='utf-8') as f:
            f.write('0\tDoraemon ơi!\n')
        with self.assertRaises(SystemExit):
            apply.main([self.srt, '--work', os.path.join(self.tmp, 'work')])
        self.assertFalse(os.path.exists(self.srt.replace('.ja.srt', '.vi.srt')))

    def test_drift_detects_shifted_numbering(self):
        ja = ['（のび太）あ', 'うん', '♬～', '（ママ）こら', 'はい']
        good = {0: '(Nobita) A', 1: 'Ừ', 2: '♬～', 3: '(Mẹ) Này', 4: 'Vâng'}
        self.assertEqual(apply.drift(ja, good), [])
        self.assertEqual(apply.drift(['⚟（ママ）のび太！', '≫（パパ）おい'], {0: '(Mẹ) Nobita!', 1: '(Bố) Này'}), [])
        shifted = {0: 'Ừ', 1: '♬～', 2: '(Mẹ) Này', 3: 'Vâng', 4: 'Vâng'}
        self.assertEqual(apply.drift(ja, shifted), [0, 1, 2, 3])

    def test_frames_of_moved_lines_are_cut_again(self):
        with tempfile.TemporaryDirectory() as d:
            jobs = lambda *ts: [(i, t, os.path.join(d, f'{i:04d}.jpg')) for i, t in enumerate(ts)]
            def cut(js):
                for *_, path in js:
                    open(path, 'w').close()
            cut(jobs(1, 2, 3))
            prep.forget_moved(d, jobs(1, 2, 3))                      # frames of unknown age: all again
            self.assertEqual([f for f in os.listdir(d) if f.endswith('.jpg')], [])
            cut(jobs(1, 2, 3))
            prep.forget_moved(d, jobs(1, 5))
            self.assertEqual([f for f in os.listdir(d) if f.endswith('.jpg')], ['0000.jpg'])

    def test_sheets_group_frames(self):
        from PIL import Image
        frames = []
        for i in range(45):
            p = os.path.join(self.tmp, f'{i}.jpg')
            Image.new('RGB', (prep.TW, prep.TH), (i, 0, 0)).save(p)
            frames.append((i, p))
        out = prep.sheets(frames, self.tmp)
        self.assertEqual(len(out), 2)                       # 40 + 5
        self.assertEqual(Image.open(out[1]).size, (prep.COLS * prep.TW, prep.TH + prep.LABEL))


if __name__ == '__main__':
    unittest.main()
