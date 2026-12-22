"""Run from tools/subsync:  python3.11 -m unittest discover -s tests -v"""
import json
import os
import random
import sys
import tempfile
import unittest

import pysubs2

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from subsync.textnorm import kana, bigrams                       # noqa: E402
from subsync.fit import fit_segments, late_cut, assign, build, cut, join_parts, quality, longest_gap, doubtful_windows  # noqa: E402
from subsync.matching import anchors                              # noqa: E402
from subsync import config as C                                   # noqa: E402


def ev(start_s, dur_s, text):
    return pysubs2.SSAEvent(start=int(start_s * 1000), end=int((start_s + dur_s) * 1000), text=text)


def broadcast(n_a=50, n_b=50, start=130.0, step=3.0, cm=150.0):
    """Two halves of captions; a cm-second caption-free break (CM) between them."""
    lines = [ev(start + i * step, step, f'A{i}') for i in range(n_a)]
    t = start + n_a * step + cm
    lines += [ev(t + i * step, step, f'B{i}') for i in range(n_b)]
    return lines


class TextNorm(unittest.TestCase):
    def test_speaker_tag_removed(self):
        self.assertEqual(kana('（のび太）ドラえもん'), kana('ドラえもん'))

    def test_whisper_and_caption_spelling_meet(self):
        # Whisper often hears トラエモン; captions write ドラえもん
        self.assertEqual(kana('トラエモン'), kana('ドラえもん'))
        self.assertEqual(kana('ちょっと'), kana('ちよつと'))

    def test_kanji_to_kana(self):
        self.assertIn('しゆくたい', kana('宿題'))

    def test_bigrams(self):
        self.assertEqual(bigrams('あいう'), {'あい', 'いう'})


class Fit(unittest.TestCase):
    def setUp(self):
        random.seed(0)
        self.ev = broadcast()
        # video: part A shifted by 130 s, part B by 130 + 150 (the CM is gone)
        self.true = [130.0] * 50 + [280.0] * 50

    def noisy_anchors(self, n=30, outliers=4):
        A = []
        for _ in range(n):
            i = random.randrange(len(self.ev))
            A.append((i, self.true[i] + random.uniform(-0.8, 0.8)))
        for _ in range(outliers):
            A.append((random.randrange(len(self.ev)), random.uniform(-500, 900)))
        return A

    def test_two_segments_found(self):
        segs = fit_segments(self.noisy_anchors())
        offs = [round(s[2]) for s in segs if s[3] >= 3]
        self.assertEqual(offs, [130, 280])

    def test_boundary_at_cm_gap_and_all_lines_kept(self):
        A = self.noisy_anchors()
        segs = fit_segments(A)
        offs = assign(self.ev, segs, A)
        self.assertTrue(all(abs(o - t) < 1.0 for o, t in zip(offs, self.true)))
        lines = build(self.ev, offs, vdur=320)
        self.assertEqual(len(lines), 100)
        self.assertAlmostEqual(lines[0][0], 0.0, delta=1.0)        # first caption at video start
        self.assertAlmostEqual(lines[50][0], 150.0, delta=1.0)     # part B follows A directly
        inl, mad = quality(A, offs)
        self.assertGreater(inl, 0.8)
        self.assertLess(longest_gap(self.ev, A, offs, 320), 0.4 * 320)

    def test_missed_part_shows_as_a_long_gap(self):
        # only part B has anchors: nobody confirms the first half of the video
        A = [(i, 280.0) for i in range(50, 100, 4)]
        offs = assign(self.ev, fit_segments(A), A)
        self.assertGreater(longest_gap(self.ev, A, offs, 320), 0.4 * 320)

    def test_small_jump_found_after_listening_again(self):
        # 4 s were cut one minute into the story; one sparse anchor cannot show it
        true = [130.0] * 20 + [134.0] * 30 + [284.0] * 50
        sparse = [(i, true[i]) for i in (10, 25, 30, 38, 45, 52, 60, 70, 80, 90)]
        offs = assign(self.ev, fit_segments(sparse), sparse)
        self.assertGreater(abs(offs[5] - 130.0), 3)
        heard = [5, 95, 185, 275]
        again = doubtful_windows(self.ev, sparse, offs, 320, heard)
        self.assertTrue({25, 45, 65} <= set(again))
        self.assertFalse(set(again) & set(heard))
        self.assertLess(len(again), 16)     # not the whole video again
        more = sparse + [(i, true[i]) for i in range(100)
                         if any(t <= self.ev[i].start / 1000 - true[i] < t + 20 for t in again)]
        offs = assign(self.ev, fit_segments(more), more)
        self.assertLess(max(abs(o - t) for o, t in zip(offs, true)), 1.0)

    def test_last_cut_with_only_unclear_words(self):
        # three captions of part B are left in the video, each heard badly
        strong = [(i, 130.0) for i in range(0, 50, 5)]
        weak = strong + [(52, 279.0, 0.4), (53, 281.0, 0.45), (55, 280.2, 0.5)]
        segs = late_cut(self.ev, fit_segments(strong), weak, vdur=175)
        self.assertEqual([round(s[2]) for s in segs], [130, 280])
        lines = build(self.ev, assign(self.ev, segs, strong), vdur=175)
        self.assertIn('B0', [t for *_, t in lines])
        self.assertAlmostEqual(min(s for s, _, t in lines if t == 'B0'), 150, delta=1)

    def test_no_late_cut_without_a_reason(self):
        strong = [(i, 130.0) for i in range(0, 50, 5)]
        one = strong + [(52, 279.0), (52, 279.5), (52, 280.0)]              # one line only
        self.assertEqual(len(late_cut(self.ev, fit_segments(strong), one, vdur=175)), 1)
        weak = strong + [(52, 279.0), (53, 281.0), (55, 280.2)]
        self.assertEqual(len(late_cut(self.ev, fit_segments(strong), weak, vdur=700)), 1)   # the subtitle fits the video

    def test_a_few_late_cries_are_not_a_step_back(self):
        # Whisper hears short cries late: 5 anchors 4.7 s lower in the middle of a steady stretch
        A = [(i, 133.3) for i in range(0, 40, 2)] + [(i, 128.6) for i in range(41, 51, 2)] + [(i, 133.4) for i in range(52, 90, 2)]
        self.assertEqual([round(s[2]) for s in fit_segments(A)], [133])

    def test_a_long_step_back_is_kept(self):
        A = [(i, 140.0) for i in range(0, 40, 2)] + [(i, 131.0) for i in range(40, 80, 2)]
        self.assertEqual([round(s[2]) for s in fit_segments(A)], [140, 131])
        # one wrong anchor in between must not become a stretch of its own
        A.insert(20, (39, -83.0))
        A.insert(21, (39, -90.0))
        self.assertTrue(all(s[3] for s in fit_segments(A)))

    def test_line_after_a_short_cut_is_kept(self):
        lines = [ev(10, 3, 'A'), ev(14, 3, 'B'), ev(30, 3, 'C')]
        out = build(lines, [5.0, 8.0, 8.0], vdur=60)             # A 5-8 s, B 6-9 s
        self.assertEqual([(s, e, t) for s, e, t in out], [(5.0, 6.0, 'A'), (6.0, 9.0, 'B'), (22.0, 25.0, 'C')])

    def test_line_that_starts_before_the_video(self):
        self.assertEqual([t for *_, t in build([ev(10, 3, 'A'), ev(14, 3, 'B')], [12.0, 12.0], vdur=60)], ['B'])

    def test_line_from_material_cut_out_is_still_dropped(self):
        lines = [ev(10, 5, 'A'), ev(112, 3, 'B'), ev(130, 3, 'C')]
        self.assertEqual([t for *_, t in build(lines, [5.0, 105.0, 105.0], vdur=60)], ['A', 'C'])

    def test_reordered_stories_keep_every_line(self):
        # the video shows part B first, then part A
        true = [130.0 - 150.0] * 50 + [280.0 + 150.0] * 50
        A = [(i, true[i] + random.uniform(-0.5, 0.5)) for i in range(0, 100, 3)]
        segs = fit_segments(A)
        offs = assign(self.ev, segs, A)
        lines = build(self.ev, offs, vdur=320)
        self.assertEqual(len(lines), 100)
        self.assertEqual(lines[0][2], 'B0')
        self.assertEqual(lines[50][2], 'A0')

    def test_a_special_with_one_file_for_each_part(self):
        one = [ev(i * 5, 3, f'A{i}') for i in range(20)]                     # video 10-110 s
        two = [ev(i * 5, 3, f'B{i}') for i in range(20)]                     # video 120-220 s
        A1 = [(i, -10.0) for i in range(0, 20, 2)] + [(3, -150.0)]           # A3 is also said in part two
        A2 = [(i, -120.0) for i in range(0, 20, 2)] + [(4, -10.0), (5, 0.0)] # B4, B5 are also said in part one
        fits = [(f, e, a, [(0, 19, o, 10)], [o] * 20) for f, e, a, o in (('two', two, A2, -120.0), ('one', one, A1, -10.0))]
        files, lines, A, segs, offs, inlier, _ = join_parts(fits)
        self.assertEqual((files, [s[:3] for s in segs]), ('one|two', [(0, 19, -10.0), (20, 39, -120.0)]))
        self.assertEqual((len(A), inlier), (20, 1.0))
        self.assertEqual([t for *_, t in build(lines, offs, vdur=230)], [e.text for e in one + two])

    def test_an_older_story_in_the_middle_of_a_special(self):
        special = [ev(i * 5, 3, f'S{i}') for i in range(20)]                 # video 0-50 s and, after the old story, 150-200 s
        old = cut([ev(i * 5, 3, f'O{i}') for i in range(40)], 0, 100)        # video 50-150 s; the file goes on with another story
        so, oo = [0.0] * 10 + [-100.0] * 10, [-50.0] * 20
        A1 = [(i, so[i]) for i in range(0, 20, 2)] + [(1, -60.0)]            # S1 is also said in the old story
        A2 = [(i, oo[i]) for i in range(0, 20, 2)]
        fits = [('old', old, A2, [(0, 19, -50.0, 10)], oo), ('special', special, A1, [(0, 9, 0.0, 5), (10, 19, -100.0, 5)], so)]
        _, lines, A, _, offs, inlier, _ = join_parts(fits)
        self.assertEqual((len(A), inlier), (20, 1.0))
        self.assertEqual([t for *_, t in build(lines, offs, vdur=210)],
                         [e.text for e in special[:10] + old + special[10:]])

    def test_lines_before_and_after_video_dropped(self):
        offs = [130.0] * 100
        lines = build(self.ev, offs, vdur=100)
        self.assertTrue(all(0 <= s < t <= 100 for s, t, _ in lines))


class Matching(unittest.TestCase):
    def test_whisper_text_finds_its_caption(self):
        e = [ev(140, 2, '（ドラえもん）まったく\\Nのび太くんは～！'),
             ev(142, 3, 'いつも　ちらかしっぱなし\\Nなんだからぁ。'),
             ev(150, 2, 'スロー用は　その逆。')]
        asr = [(12.0, 14.0, 'いつも散らかしっぱなしなんだかな'), (20.0, 22.0, 'スロー用はその逆…')]
        A = anchors(asr, e)
        self.assertEqual([a[0] for a in A], [1, 2])
        self.assertAlmostEqual(A[0][1], 130.0)


class Listening(unittest.TestCase):
    def test_extra_windows_are_added_to_the_old_transcript(self):
        import numpy as np
        from unittest import mock
        from types import SimpleNamespace as NS
        from subsync import asr
        cfg = {'whisper': {'nice': 0}, 'language': 'ja'}
        model = NS(transcribe=lambda clip, **k: ([NS(words=[], start=1.0, end=3.0, text='x')], None))
        with tempfile.TemporaryDirectory() as d, mock.patch.object(asr, '_MODEL', model), \
                mock.patch.object(asr, 'read_audio', lambda p: np.zeros(asr.SR * 200, dtype=np.float32)):
            cache = os.path.join(d, 'a.json')
            asr.transcribe_file('a.mp4', cache, cfg)
            with open(cache) as f:
                first = json.load(f)
            self.assertEqual(first['heard'], [5, 95])
            del first['heard']                       # caches written before this feature
            with open(cache, 'w') as f:
                json.dump(first, f)
            self.assertEqual(asr.transcribe_file('a.mp4', cache, cfg), 'cached')
            asr.transcribe_file('a.mp4', cache, cfg, extra=[25, 95])
            with open(cache) as f:
                both = json.load(f)
        self.assertEqual(both['heard'], [5, 25, 95])
        self.assertEqual([s[0] for s in both['segments']], [6.0, 26.0, 96.0])


    def test_lost_audio_does_not_shift_the_clock(self):
        import subprocess
        from unittest import mock
        from subsync import asr
        with tempfile.TemporaryDirectory() as d:
            v, cache = os.path.join(d, 'v.mkv'), os.path.join(d, 'v.json')
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'sine=duration=10:sample_rate=48000',
                            '-af', "aselect='not(between(t,4,6))'", '-c:a', 'pcm_s16le', v], check=True)
            self.assertAlmostEqual(len(asr.read_audio(v)) / asr.SR, 10, delta=0.1)
            gaps = [g for g in asr.audio_gaps(v) if g[1] > 0.1]
            self.assertEqual(len(gaps), 1)
            self.assertAlmostEqual(gaps[0][0], 4, delta=0.1)
            self.assertAlmostEqual(gaps[0][1], 2, delta=0.1)
            with open(cache, 'w') as f:                     # a transcript made with the audio squeezed together
                json.dump({'duration': 8.0, 'segments': [[1.0, 2.0, 'a'], [5.0, 6.0, 'b']], 'heard': [0, 5]}, f)
            asr.fix_clock(v, cache, {'whisper': {}})
            with open(cache) as f:
                data = json.load(f)
            self.assertEqual([round(s[0]) for s in data['segments']], [1, 7])
            self.assertEqual((round(data['duration']), data['heard']), (10, [0, 7]))
            with mock.patch.object(asr, 'audio_gaps', side_effect=AssertionError('corrected twice')):
                asr.fix_clock(v, cache, {'whisper': {}})


class Config(unittest.TestCase):
    def test_relative_paths_and_defaults(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'x.json')
            json.dump({'name': 'x', 'video_dir': 'v', 'video_id_regex': r'(\d+)', 'sub_dir': 's',
                       'output_dir': 'o', 'work_dir': 'w', 'whisper': {'every_s': 60}}, open(p, 'w'))  # noqa
            cfg = C.load(p)
            self.assertEqual(cfg['video_dir'], os.path.join(d, 'v'))
            self.assertEqual(cfg['whisper']['every_s'], 60)
            self.assertEqual(cfg['whisper']['model'], 'base')


DORAEMON_CFG = os.path.join(os.path.dirname(HERE), 'configs', 'doraemon-2005.json')


@unittest.skipUnless(os.path.exists(DORAEMON_CFG) and os.path.isdir(C.load(DORAEMON_CFG)['work_dir']),
                     'Doraemon cache not present')
class DoraemonRegression(unittest.TestCase):
    """End-to-end on real cached Whisper output (no Whisper run needed, ~1 min)."""

    def test_known_episodes(self):
        from subsync.__main__ import cmd_align
        cfg = C.load(DORAEMON_CFG)
        with tempfile.TemporaryDirectory() as d:
            cfg.update(output_dir=os.path.join(d, 'out'), video_output='none',
                       work_dir=self._copy_cache(cfg['work_dir'], d, ['0107', '0084', '0039']))
            cmd_align(cfg, {'0107', '0084', '0039'})
            with open(os.path.join(cfg['work_dir'], 'report.json'), encoding='utf-8') as f:
                rep = {r['id']: r for r in json.load(f)}
        self.assertEqual(rep['0107']['subtitle'], 'Doraemon_(2007.11.16).srt')
        self.assertEqual(rep['0084']['subtitle'], 'Doraemon_(2007.03.16).srt')   # not shincaps 084!
        self.assertEqual(rep['0039']['status'], 'no subtitle found')             # special, not in the library
        for k in ('0107', '0084'):
            kept, total = map(int, rep[k]['lines_kept'].split('/'))
            self.assertGreaterEqual(kept / total, 0.95)
            self.assertGreaterEqual(rep[k]['inlier'], 0.6)

    @staticmethod
    def _copy_cache(src, d, ids):
        import shutil
        dst = os.path.join(d, 'work')
        os.makedirs(os.path.join(dst, 'asr'))
        for i in ids:
            shutil.copy(os.path.join(src, 'asr', f'{i}.json'), os.path.join(dst, 'asr'))
        if os.path.exists(os.path.join(src, 'subgrams.json')):
            shutil.copy(os.path.join(src, 'subgrams.json'), dst)
        return dst


if __name__ == '__main__':
    unittest.main()
