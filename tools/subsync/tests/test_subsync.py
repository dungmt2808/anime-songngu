"""Run from tools/subsync:  python3.11 -m unittest discover -s tests -v"""
import json
import os
import random
import sys
import tempfile
import unittest

import numpy as np
import pysubs2

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from subsync.textnorm import kana, bigrams                       # noqa: E402
from subsync.fit import drop_bumpers, fit_segments, late_cut, assign, build, cut, join_parts, quality, longest_gap, off_stretch, doubtful_windows  # noqa: E402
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

    def test_a_video_longer_at_every_break_goes_down_in_steps(self):
        A = [(i, 21.4 - 5 * (i // 20) + random.uniform(-.4, .4)) for i in range(0, 100, 3)]
        segs = fit_segments(A)
        self.assertEqual(len(segs), 5)
        for s, true in zip(segs, (21.4, 16.4, 11.4, 6.4, 1.4)):
            self.assertAlmostEqual(s[2], true, delta=.4)

    def test_anchors_that_contradict_a_stretch_are_reported(self):
        A = [(i, self.true[i]) for i in range(0, 100, 5)]
        self.assertFalse(off_stretch(self.ev, A, self.true))
        late = [(i, o + (2.2 if 20 <= i <= 35 else 0)) for i, o in A]
        self.assertTrue(off_stretch(self.ev, late, self.true))
        mixed = [(i, o + (2.2 if i % 2 else -2.2)) for i, o in A]       # one early, one late: only noise
        self.assertFalse(off_stretch(self.ev, mixed, self.true))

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

    def bumper(self, heard=()):
        """20 story lines to 60 s, a 15 s bumper cut out of the video with the CMs, the next part from 62 s on."""
        evs = [ev(3 * i, 3, f"a{i}") for i in range(20)]
        evs += [ev(62, 2, "nazo"), ev(70, 3, "quiz"), ev(74, 3, "answer")]
        evs += [ev(200 + 3 * i, 3, f"b{i}") for i in range(20)]
        offs = np.array([0.0] * 23 + [132.0] * 20)      # next part starts at 68 s of the video
        return evs, drop_bumpers(evs, offs, [(i, offs[i]) for i in heard])

    def test_a_bumper_cut_with_the_cms_does_not_replace_the_next_part(self):
        evs, offs = self.bumper(heard=[23, 25])
        texts = [x[2] for x in build(evs, offs, 500)]
        self.assertEqual(texts, [f"a{i}" for i in range(20)] + [f"b{i}" for i in range(20)])

    def test_a_bumper_that_whisper_heard_stays(self):
        evs, offs = self.bumper(heard=[21, 22])
        texts = [x[2] for x in build(evs, offs, 500)]
        self.assertIn("quiz", texts); self.assertIn("answer", texts); self.assertNotIn("b0", texts)

    def test_the_first_half_of_a_dropped_sentence_goes_too(self):
        # the bumper starts in a pause of the video: only its second caption overlaps the next part
        evs = [ev(3 * i, 3, f"a{i}") for i in range(20)] + [ev(64, 3, "tonight→"), ev(67, 3, "a song")]
        evs += [ev(200 + 3 * i, 3, f"b{i}") for i in range(20)]
        offs = np.array([0.0] * 22 + [132.0] * 20)      # next part starts at 68 s of the video
        texts = [x[2] for x in build(evs, drop_bumpers(evs, offs, [(23, 132.0)]), 500)]
        self.assertEqual(texts, [f"a{i}" for i in range(20)] + [f"b{i}" for i in range(20)])

    def test_a_bumper_on_both_sides_of_the_cms(self):
        # ad after part a (62-77 s), trailer before part b: only the story lines are in the video
        evs = [ev(3 * i, 3, f"a{i}") for i in range(20)] + [ev(62, 4, "ad1"), ev(66, 4, "ad2"), ev(71, 4, "ad3")]
        evs += [ev(180, 3, "t1"), ev(184, 3, "t2"), ev(190, 3, "t3")] + [ev(200 + 3 * i, 3, f"b{i}") for i in range(20)]
        offs = np.array([0.0] * 23 + [132.0] * 23)      # the trailer lands on the last lines of part a
        texts = [x[2] for x in build(evs, drop_bumpers(evs, offs, [(18, 0.0), (28, 132.0)]), 500)]
        self.assertEqual(texts, [f"a{i}" for i in range(20)] + [f"b{i}" for i in range(20)])

    def test_the_last_caption_of_a_trailer_goes_with_it(self):
        evs = [ev(3 * i, 3, f"a{i}") for i in range(20)]
        evs += [ev(200, 3, "t1"), ev(204, 3, "t2"), ev(209, 3, "t3"), ev(214, 2, "t4")] + [ev(222 + 3 * i, 3, f"b{i}") for i in range(20)]
        offs = np.array([0.0] * 20 + [153.0] * 24)      # trailer at 47-63 s of the video, part a ends at 60 s
        texts = [x[2] for x in build(evs, drop_bumpers(evs, offs, [(18, 0.0), (19, 0.0)]), 500)]
        self.assertEqual(texts, [f"a{i}" for i in range(20)] + [f"b{i}" for i in range(20)])

    def test_a_whole_programme_corner_between_two_stories(self):
        # film advert and gymnastics corner of 60 s before part b, one more advert after part a: neither is in the video
        evs = [ev(3 * i, 3, f"a{i}") for i in range(40)] + [ev(125, 3, "ad1"), ev(128, 3, "ad2")]
        evs += [ev(300 + 5 * i, 3, f"t{i}") for i in range(11)] + [ev(372 + 3 * i, 3, f"b{i}") for i in range(20)]
        offs = np.array([0.0] * 42 + [242.0] * 31)      # the corner lands on 58-111 s of the video, b starts at 130 s
        heard = [(i, 0.0) for i in range(0, 38, 4)] + [(i, 242.0) for i in range(54, 73, 3)]
        texts = [x[2] for x in build(evs, drop_bumpers(evs, offs, heard), 500)]
        self.assertEqual(texts, [f"a{i}" for i in range(40)] + [f"b{i}" for i in range(20)])
        # nothing heard after the corner: too long to guess, nothing goes
        self.assertFalse(np.isnan(drop_bumpers(evs, offs, heard[:10])).any())

    def test_swapped_stories_are_not_a_bumper(self):
        evs = [ev(3 * i, 3, f"a{i}") for i in range(40)] + [ev(300 + 3 * i, 3, f"b{i}") for i in range(40)]
        offs = [-120.0] * 40 + [300.0] * 40             # the video shows b first
        self.assertFalse(np.isnan(drop_bumpers(evs, offs, [])).any())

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


    def test_a_short_caption_before_the_heard_one_does_not_take_the_anchor(self):
        for short in ('え？', 'ううー！', 'それ！'):                      # no, one or two pairs of kana
            lines = [ev(10, 2, 'まったく違う言葉ですよ'), ev(20, 2, short), ev(22, 3, 'お風呂に入ろう！')]
            self.assertEqual([(i, o) for i, o, _ in anchors([(5.0, 8.0, 'お風呂に入ろう!')], lines)], [(2, 17.0)], short)

    def test_a_sentence_over_two_captions_is_timed_by_the_first(self):
        lines = [ev(10, 2, 'それにしても'), ev(12, 3, '全然見つからないなあ')]
        self.assertEqual([(i, o) for i, o, _ in anchors([(5.0, 9.0, 'それにしても全然見つからないな')], lines)], [(0, 5.0)])


class Commands(unittest.TestCase):
    """align and refine for an episode whose video was deleted after it had been heard."""
    TALK = ['お風呂に入ろう', '宿題がまだ終わらない', '空を自由に飛びたいな', '先生に叱られてしまった', '野球の試合に負けたんだ',
            'おやつを食べに帰ろう', '新しい漫画を貸してよ', '裏山まで競争しよう', '静かな場所で眠りたい', '明日は遠足の日だね']

    def test_deleted_video(self):
        from subsync.__main__ import cmd_align, cmd_refine
        with tempfile.TemporaryDirectory() as d:
            for x in ('v', 's', 'w/asr', 'o'):
                os.makedirs(os.path.join(d, x))
            subs = pysubs2.SSAFile(); subs.events = [ev(130 + 10 * i, 3, t) for i, t in enumerate(self.TALK)]
            subs.save(os.path.join(d, 's', 'a.srt'))
            with open(os.path.join(d, 'w/asr/0001.json'), 'w', encoding='utf-8') as f:
                json.dump({'duration': 400, 'segments': [[10 * i, 10 * i + 3, t] for i, t in enumerate(self.TALK)]}, f)
            with open(os.path.join(d, 'w/report.json'), 'w', encoding='utf-8') as f:
                json.dump([{'id': '0001', 'video': 'one.mp4', 'subtitle': 'a.srt', 'status': 'ok'}], f)    # an old record: no "doubt"
            with open(os.path.join(d, 'c.json'), 'w') as f:
                json.dump({'name': 't', 'series': 'T', 'video_dir': 'v', 'video_id_regex': r'(\d+)', 'sub_dir': 's',
                           'output_dir': 'o', 'work_dir': 'w'}, f)
            cfg = C.load(os.path.join(d, 'c.json'))

            def read():
                with open(os.path.join(d, 'w/report.json'), encoding='utf-8') as f:
                    return json.load(f)[0]
            cmd_align(cfg, set())
            self.assertEqual((read()['video'], read()['lines_kept']), ('one.mp4', '10/10'))
            self.assertEqual(pysubs2.load(os.path.join(d, 'o/T-0001.ja.srt'))[1].start, 10000)
            self.assertTrue(read()['doubt'])                    # nobody spoke in the last five minutes
            cmd_refine(cfg, set())
            self.assertFalse(read()['refined'])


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

    def test_a_damaged_frame_with_another_rate_does_not_add_silence(self):
        import subprocess
        import numpy as np
        from subsync import asr
        with tempfile.TemporaryDirectory() as d:
            def mp3(name, rate, sec, tone):
                subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', f'sine=frequency={tone}:duration={sec}:sample_rate={rate}',
                                '-c:a', 'libmp3lame', '-write_xing', '0', '-id3v2_version', '0', os.path.join(d, name)], check=True)
                with open(os.path.join(d, name), 'rb') as f:
                    return f.read()
            v = os.path.join(d, 'v.mp3')
            with open(v, 'wb') as f:
                f.write(mp3('a.mp3', 44100, 6, 300) + mp3('b.mp3', 48000, 0.1, 300) + mp3('c.mp3', 44100, 4, 2000))
            a = asr.read_audio(v)
            self.assertAlmostEqual(len(a) / asr.SR, 10, delta=0.5)
            high = [np.abs(np.fft.rfft(a[t * asr.SR:(t + 1) * asr.SR])).argmax() > 1000 for t in range(9)]
            self.assertEqual(high, [False] * 6 + [high[6]] + [True] * 2)      # the second tone starts at 6 s, not later

    def test_a_broken_sample_does_not_silence_the_rest(self):
        import subprocess
        import numpy as np
        from subsync import asr
        with tempfile.TemporaryDirectory() as d:
            x = np.sin(np.arange(4 * 16000) / 5).astype(np.float32) * .5
            x[16000:16010] = [np.nan, np.inf, -np.inf, 1e30, -1e30] * 2
            v = os.path.join(d, 'v.wav')
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'f32le', '-ar', '16000', '-ac', '1', '-i', '-', '-c:a', 'pcm_f32le', v],
                           input=x.tobytes(), check=True)
            a = asr.read_audio(v)
            self.assertTrue(np.isfinite(a).all() and np.abs(a).max() < 1.5)
            self.assertAlmostEqual(float(np.abs(a[3 * 16000:]).max()), .5, delta=.05)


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
