"""Turn Whisper segments into anchors on subtitle lines, and pick the right subtitle file."""
import json
import os

from .textnorm import kana, bigrams
from . import subs as subio

MIN_SIM = 0.6        # anchors weaker than this are ignored
GOOD_SIM = 0.75      # "good" anchors are counted to decide which subtitle matches
FIRST_HEARD = 0.5    # share of the first line of a pair that must have been heard
MIN_GOOD = 8         # fewer good anchors than this -> no subtitle for this video


def anchors(asr_segments, ev, min_sim=MIN_SIM):
    """For each Whisper segment find the subtitle line (or line pair) with the most shared
    kana bigrams. Returns [(line_index, offset_s, similarity)] where
    offset = subtitle_time - video_time."""
    B1 = [bigrams(kana(e.plaintext)) for e in ev]
    # A pair is timed by its first line, so that line must have been heard too. Else "え？" before the sentence
    # that was heard makes a pair just as good as the sentence alone, and the anchor is 2-4 s wrong.
    out = []
    for vs, _ve, text in asr_segments:
        b = bigrams(kana(text))
        if len(b) < 5:          # too short ("え？", "うん") -> ambiguous
            continue
        best_sim, best_i = 0.0, -1
        for i, one in enumerate(B1):
            if not one:
                continue
            first = len(b & one)
            cand = [(first, len(one))]
            if i + 1 < len(B1) and first >= FIRST_HEARD * len(one):
                both = one | B1[i + 1]
                cand.append((len(b & both), len(both)))
            for inter, n in cand:
                sim = min(inter / len(b), inter / n * 1.5)
                if sim > best_sim:
                    best_sim, best_i = sim, i
        if best_sim >= min_sim:
            out.append((best_i, ev[best_i].start / 1000 - vs, best_sim))
    return out


class SubtitleLibrary:
    """All candidate subtitle files of a series, with a cache of their kana bigram sets."""

    def __init__(self, files, cache_path=None):
        self.files = list(files)
        self.cache_path = cache_path
        self._ev = {}
        self._grams = {}
        if cache_path and os.path.exists(cache_path):
            with open(cache_path, encoding='utf-8') as f:
                self._grams = {k: set(v) for k, v in json.load(f).items()}

    def events(self, path):
        if path not in self._ev:
            self._ev[path] = subio.load(path)
        return self._ev[path]

    def grams(self, path):
        if path not in self._grams:
            self._grams[path] = bigrams(''.join(kana(e.plaintext) for e in self.events(path)))
        return self._grams[path]

    def save_cache(self):
        if self.cache_path:
            os.makedirs(os.path.dirname(self.cache_path), exist_ok=True)
            with open(self.cache_path, 'w', encoding='utf-8') as f:
                json.dump({k: sorted(v) for k, v in self._grams.items()}, f, ensure_ascii=False)

    def shortlist(self, asr_segments, k=6):
        """Cheap prefilter: files sharing the most bigrams with everything Whisper heard."""
        heard = set().union(*[bigrams(kana(t)) for _, _, t in asr_segments]) if asr_segments else set()
        scored = []
        for f in self.files:
            try:
                g = self.grams(f)
            except Exception:
                continue
            if g:
                scored.append((len(heard & g) / len(g) ** 0.5, f))
        scored.sort(reverse=True)
        return [f for _, f in scored[:k]]

    def ranked(self, asr_segments, candidates):
        """[(good_count, file, anchors)] best first."""
        results = []
        for f in candidates:
            A = anchors(asr_segments, self.events(f))
            good = sum(1 for a in A if a[2] >= GOOD_SIM)
            results.append((good, f, A))
        results.sort(key=lambda r: -r[0])
        return results

    def contenders(self, asr_segments, candidates, ratio=0.8):
        """Files that clearly contain this episode. The library often holds the same episode from
        several sources (date-named, shincaps, NanakoRaws...) whose timing quality differs, so all
        files within `ratio` of the best anchor count are returned for the caller to fit and compare."""
        r = self.ranked(asr_segments, candidates)
        if not r or r[0][0] < MIN_GOOD:
            return [], (r[0][0] if r else 0)
        return [x for x in r if x[0] >= max(MIN_GOOD, ratio * r[0][0])], r[0][0]
