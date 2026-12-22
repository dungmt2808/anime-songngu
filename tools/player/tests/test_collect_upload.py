"""Tests for the upload folder. Run from tools/player:  python3.11 -m unittest discover -s tests"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import collect_upload  # noqa: E402


class CollectUpload(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.media, self.up = os.path.join(self.tmp.name, 'media'), os.path.join(self.tmp.name, 'up')
        os.mkdir(self.media)
        self.episodes(1)

    def write(self, name, text):
        with open(os.path.join(self.media, name), 'w', encoding='utf-8') as f:
            f.write(text)

    def episodes(self, n):
        eps = [{'id': f'{i:04d}', 'video': f'Demo-{i:04d}.mp4', 'sub': f'Demo-{i:04d}.sub.json'} for i in range(1, n + 1)]
        self.write('Demo.index.json', json.dumps({'episodes': eps}))
        for e in eps:
            self.write(e['video'], 'video ' + e['id'])
            self.write(e['sub'], '{}')

    def run_it(self, **kw):
        names = collect_upload.collect(self.media, self.up, 'Demo', **kw)
        self.assertEqual(sorted(os.listdir(self.up)), names)       # the folder holds exactly this batch
        return names

    def test_first_batch_has_everything(self):
        self.write('Demo-0009.mp4', 'not translated yet')
        self.assertEqual(self.run_it(), ['Demo-0001.mp4', 'Demo-0001.sub.json', 'Demo.index.json'])

    def test_next_batch_has_only_new_and_changed_files(self):
        self.run_it()
        self.episodes(2)
        self.assertEqual(self.run_it(new=True), ['Demo-0002.mp4', 'Demo-0002.sub.json', 'Demo.index.json'])
        self.write('Demo-0001.sub.json', '{"fixed": 1}')
        self.assertEqual(self.run_it(new=True), ['Demo-0001.sub.json'])
        self.assertEqual(self.run_it(new=True), [])

    def test_without_new_nothing_waiting_is_lost(self):
        self.run_it()
        self.episodes(2)
        self.assertEqual(len(self.run_it()), 5)

    def test_originals_survive_emptying_and_refreshing(self):
        self.run_it()
        self.write('Demo-0001.sub.json', '{"fixed": 1}')
        self.run_it()
        with open(os.path.join(self.up, 'Demo-0001.sub.json'), encoding='utf-8') as f:
            self.assertEqual(f.read(), '{"fixed": 1}')
        self.run_it(new=True)
        with open(os.path.join(self.media, 'Demo-0001.mp4'), encoding='utf-8') as f:
            self.assertEqual(f.read(), 'video 0001')

    def test_other_files_in_the_folder_are_left_alone(self):
        self.run_it()
        with open(os.path.join(self.up, 'note.txt'), 'w', encoding='utf-8') as f:
            f.write('mine')
        collect_upload.collect(self.media, self.up, 'Demo', new=True)
        self.assertEqual(os.listdir(self.up), ['note.txt'])


if __name__ == '__main__':
    unittest.main()
