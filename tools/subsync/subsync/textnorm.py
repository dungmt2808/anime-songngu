"""Japanese text normalisation so Whisper output and subtitle text can be compared.

Whisper and broadcast captions write the same words differently (kanji vs kana, ドラえもん vs
トラエモン, small kana, voiced marks). Everything is reduced to plain unvoiced hiragana and
compared as character bigram sets.
"""
import re
import unicodedata
from functools import lru_cache

_kakasi = None

_SMALL = str.maketrans('ぁぃぅぇぉっゃゅょゎ', 'あいうえおつやゆよわ')


def _converter():
    global _kakasi
    if _kakasi is None:
        import pykakasi
        _kakasi = pykakasi.kakasi()
    return _kakasi


@lru_cache(maxsize=100_000)      # the slow part of `align`: the same captions are asked for again and again
def kana(text: str) -> str:
    """Reduce text to unvoiced, full-size hiragana. Speaker tags like （のび太） are removed."""
    t = unicodedata.normalize('NFKC', text)
    t = t.replace('\\N', ' ').replace('\\n', ' ')
    t = re.sub(r'[（(][^）)]*[）)]', '', t)
    h = ''.join(x['hira'] for x in _converter().convert(t))
    h = re.sub(r'[^ぁ-ゖ]', '', h).translate(_SMALL)
    h = unicodedata.normalize('NFKD', h).replace('゙', '').replace('゚', '')
    return unicodedata.normalize('NFC', h)


def bigrams(h: str) -> set:
    return {h[i:i + 2] for i in range(len(h) - 1)}
