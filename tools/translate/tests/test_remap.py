"""Run from tools/translate:  python3.11 -m unittest discover -s tests"""
import contextlib
import io
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import remap  # noqa: E402

VI = {0: 'một', 1: 'hai', 2: 'ba'}


class Remap(unittest.TestCase):
    def test_new_line_shifts_the_rest(self):
        out, missing, _ = remap.remap(['a', 'b', 'c'], ['a', 'x', 'b', 'c'], VI)
        self.assertEqual((out, missing), ({0: 'một', 1: '', 2: 'hai', 3: 'ba'}, [1]))

    def test_line_gone_is_remembered_and_comes_back(self):
        out, missing, dropped = remap.remap(['a', 'b', 'c'], ['a', 'c'], VI)
        self.assertEqual((out, missing, dropped), ({0: 'một', 1: 'ba'}, [], {'b': 'hai'}))
        self.assertEqual(remap.remap(['a', 'c'], ['a', 'b', 'c'], out, dropped), (VI, [], {}))

    def test_other_spaces_are_the_same_line(self):
        self.assertEqual(remap.remap(['a', 'b\u3000', 'c'], ['a', 'b', 'c'], VI)[:2], (VI, []))

    def test_same_words_from_another_source(self):
        old = ['（ママ）はい　そう。', '⚞（のび太・しずか）なんだ！？', 'c']
        new = ['(ママ)はい そう｡', '≫(のび太･しずか)なんだ!?', 'c']
        self.assertEqual(remap.remap(old, new, VI)[:2], (VI, []))
        self.assertEqual(remap.remap(['c'], [new[0], 'c'], {0: 'ba'}, {old[0]: 'một'}), ({0: 'một', 1: 'ba'}, [], {}))

    def test_other_line_breaks_and_a_line_that_moved(self):
        self.assertEqual(remap.remap(['a / b。c', 'd', 'e'], ['a / b｡ / c', 'd', 'e'], VI)[:2], (VI, []))
        self.assertEqual(remap.remap(['a', 'b', 'c'], ['c', 'a', 'b'], VI)[:2], ({0: 'ba', 1: 'một', 2: 'hai'}, []))

    def test_line_left_empty_is_filled_when_known(self):
        self.assertEqual(remap.remap(['a', 'b'], ['a', 'b'], {0: 'một', 1: ''}, {'b': 'hai'}), ({0: 'một', 1: 'hai'}, [], {}))

    def test_files(self):
        cue = '{}\n00:00:0{},000 --> 00:00:0{},500\n{}\n\n'
        with tempfile.TemporaryDirectory() as d:
            srt, w = os.path.join(d, 'Show-0001.ja.srt'), os.path.join(d, 'Show-0001')
            os.mkdir(w)
            with open(srt, 'w', encoding='utf-8') as f:
                f.write(''.join(cue.format(i, i, i, t) for i, t in enumerate(('a', 'x\ny', 'b'), 1)))
            for fn, t in (('lines.tsv', '0\t1.0\ta\n1\t2.0\tb\n'), ('vi.tsv', '0\tmột\n1\thai\n')):
                with open(os.path.join(w, fn), 'w', encoding='utf-8') as f:
                    f.write(t)
            with contextlib.redirect_stdout(io.StringIO()):
                remap.main([srt, '--work', d])
                with open(os.path.join(w, 'vi.tsv'), encoding='utf-8') as f:
                    self.assertEqual(f.read(), '0\tmột\n1\t\n2\thai\n')
                with open(os.path.join(w, 'lines.tsv'), encoding='utf-8') as f:
                    self.assertEqual(f.read().split('\n')[1], '1\t2.0\tx / y')


if __name__ == '__main__':
    unittest.main()
