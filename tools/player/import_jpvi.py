"""Take pitch accents and kanji mnemonics out of the JPVI dictionary (the Anki add-on jpvi_dict.ankiaddon).

  python3.11 import_jpvi.py /path/to/jpvi_dict.ankiaddon        (or the data/jpvi.db inside it)

Writes  meanings/pitch.tsv  (read by build_data.py -> field "pa" of a word)  and  web/kanji.json  (read by the word card).
Only needed again when a newer add-on comes out. Its code is never run, only the database is read.
The data is CC BY-SA 4.0: pitch accents from Kanjium (mifunetoshiro), kanji meanings and mnemonics by JPVI.
"""
import argparse
import json
import os
import sqlite3
import tempfile
import zipfile
from collections import defaultdict

from build_data import read_meanings

HERE = os.path.dirname(os.path.abspath(__file__))
HEAD = """# Trọng âm (cao độ): từ<TAB>cách đọc<TAB>số phách mà sau đó giọng xuống (0 = không xuống). Nhiều cách: cách nhau bằng dấu phẩy.
# Nguồn: Kanjium (mifunetoshiro), lấy qua từ điển JPVI, giấy phép CC BY-SA 4.0. Tạo bằng import_jpvi.py, đừng sửa tay.
"""


def pitch_rows(db):
    """-> sorted [(word, reading, 'accents')], only words that wordfreq knows (the others are never met in a film)."""
    words = defaultdict(list)
    for e, w in db.execute('SELECT entry_id, text FROM kanji_writings ORDER BY entry_id, seq'):
        words[e].append(w)
    out, owner = defaultdict(list), {}
    for e, r, a, kana_word in db.execute(
            'SELECT p.entry_id, p.reading, p.accent, e.usually_kana FROM pitch_accent p JOIN entries e ON e.id = p.entry_id '
            'LEFT JOIN jlpt_vocab j ON j.entry_id = e.id WHERE p.entry_id IN (SELECT entry_id FROM frequency) '
            'ORDER BY j.level IS NULL, e.is_common DESC, p.id'):          # これ "this" before これ "hey!"
        for w in words[e] + ([r] if kana_word or not words[e] else []):
            if owner.setdefault((w, r), e) == e and a not in out[w, r]:         # two words that look the same: the common one
                out[w, r].append(a)
    return sorted((w, r, ','.join(map(str, a))) for (w, r), a in out.items())


def kanji_table(db, hanviet):
    """-> {kanji: [Sino-Vietnamese reading, meaning, mnemonic]}. The reading is the one the web already uses, when it has one."""
    first = {}
    for k, r in db.execute('SELECT literal, reading FROM kanji_hanviet ORDER BY literal, rank'):
        first.setdefault(k, r.lower())
    return {k: [hanviet.get(k) or first.get(k, ''), m, tip] for k, m, tip in db.execute(
        'SELECT t.literal, n.nghia, t.meo_nho FROM kanji_meo_nho t JOIN kanji_nghia_chinh n USING (kanji_id) ORDER BY t.literal')}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('source')
    a = p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        path = a.source
        if zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as z:
                path = z.extract('data/jpvi.db', tmp)
        db = sqlite3.connect(f'file:{os.path.abspath(path)}?mode=ro', uri=True)
        rows = pitch_rows(db)
        kanji = kanji_table(db, read_meanings(os.path.join(HERE, 'meanings', 'hanviet.tsv')))
        db.close()
    with open(os.path.join(HERE, 'meanings', 'pitch.tsv'), 'w', encoding='utf-8') as f:
        f.write(HEAD + ''.join('\t'.join(r) + '\n' for r in rows))
    with open(os.path.join(HERE, 'web', 'kanji.json'), 'w', encoding='utf-8') as f:
        json.dump(kanji, f, ensure_ascii=False, separators=(',', ':'))
    print(f'{len(rows)} pitch accents, {len(kanji)} kanji')


if __name__ == '__main__':
    main()
