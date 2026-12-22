import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from import_edits import import_rows  # noqa: E402


class ImportEdits(unittest.TestCase):
    def test_places_checks_and_reports(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, 'Show-0001'))
            path = os.path.join(d, 'Show-0001', 'vi.tsv')
            with open(path, 'w', encoding='utf-8') as f:
                f.write('0\tXin chào / cậu\n1\tỪ.\n2\tTạm biệt\n3\tỪ.\n')
            row = lambda line, old, new, ep='Show-0001': {'ep': ep, 'line': line, 'ja': '', 'old': old, 'new': new}
            changed, left = import_rows([
                row('0', 'Xin chào / cậu', 'Chào / cậu'),
                row('9', 'Tạm biệt', 'Hẹn gặp lại'),        # renumbered, but the text is unique
                row('9', 'Ừ.', 'Vâng.'),                    # renumbered and not unique
                row('1', 'Khác rồi', 'x'),                  # changed since
                row('0', 'a', 'b', ep='../etc'),
            ], d)
            self.assertEqual(changed, [('Show-0001', 2)])
            self.assertEqual(len(left), 3)
            with open(path, encoding='utf-8') as f:
                self.assertEqual(f.read(), '0\tChào / cậu\n1\tỪ.\n2\tHẹn gặp lại\n3\tỪ.\n')
            self.assertTrue(os.path.exists(path + '.before-edits'))


    def test_marks_the_player_hides_do_not_get_in_the_way(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, 'Show-0001'))
            path = os.path.join(d, 'Show-0001', 'vi.tsv')
            with open(path, 'w', encoding='utf-8') as f:
                f.write('0\t⚞Này! / Cậu kia →\n')
            changed, left = import_rows([{'ep': 'Show-0001', 'line': '0', 'ja': '', 'old': 'Này! / Cậu kia', 'new': 'Ê! / Cậu kia'}], d)
            self.assertEqual((changed, left), ([('Show-0001', 1)], []))


if __name__ == '__main__':
    unittest.main()
