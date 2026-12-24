"""Piecewise-constant offset fitting.

The video is the broadcast with some parts removed (CMs, channel promos) and sometimes with its
stories in a different order. So the subtitle offset is constant over long stretches and jumps
at a few places. offset = subtitle_time - video_time.
"""
import numpy as np

CAP = 3.0       # an anchor further than this from its segment counts as an outlier
PENALTY = 6.0   # cost of opening a new segment (in seconds of anchor error)
BACK = 20.0     # extra cost of a small step back: cuts only ever make the offset grow, and short cries
                # ("うわー！") that Whisper hears late look like one. Big steps back = stories reordered.
BACK_RANGE = (1.5, 60.0)
STEPS_GAIN = 0.2 # share of all anchors that must be won before small steps back are believed after all
BUMPER = 45.0   # a trailer or bumper beside the CMs is no longer than this
PROGRAMME = 100.0  # film adverts and a gymnastics corner around the CMs: still not a story
UNIT = 15.0     # Japanese TV sells and fills its breaks in units of 15 s
SMALL = 10.0    # a jump up to this many seconds is a short cut inside a scene


def fit_segments(anchors):
    """anchors: [(line_index, offset)]. Returns [[first_line, last_line, offset, n_inliers]].

    A few videos are longer than the subtitle's recording at every CM break (0224: 5 s each time), so the offset
    does go down in small steps. That is believed only when it explains many more anchors."""
    anchors = sorted(anchors)
    if not anchors:
        return []
    segs, free = _fit(anchors, BACK), _fit(anchors, 0.0)
    gain = sum(s[3] for s in free) - sum(s[3] for s in segs)
    return free if gain >= STEPS_GAIN * len(anchors) else segs


def _fit(anchors, back_cost):
    """Dynamic programming over anchors sorted by line index."""
    idx = np.array([a[0] for a in anchors]); off = np.array([a[1] for a in anchors], dtype=float)
    grid = np.unique(np.round(off, 1))
    cost = np.minimum(np.abs(off[:, None] - grid[None, :]), CAP)
    n, K = cost.shape
    drop = grid[:, None] - grid[None, :]                      # from row j to column k
    step = np.where((drop > BACK_RANGE[0]) & (drop < BACK_RANGE[1]), PENALTY + back_cost, PENALTY)
    np.fill_diagonal(step, 0.0)
    dp = cost[0].copy(); back = np.zeros((n, K), dtype=int)
    for t in range(1, n):
        total = dp[:, None] + step
        back[t] = np.argmin(total, axis=0)
        dp = total[back[t], np.arange(K)] + cost[t]
    k = int(np.argmin(dp)); states = np.zeros(n, dtype=int)
    for t in range(n - 1, -1, -1):
        states[t] = k; k = back[t, k]
    segs = []
    t = 0
    while t < n:
        u = t
        while u + 1 < n and states[u + 1] == states[t]:
            u += 1
        o = off[t:u + 1]; s = grid[states[t]]
        inl = o[np.abs(o - s) < 1.5]
        segs.append([int(idx[t]), int(idx[u]), float(np.median(inl)) if len(inl) else float(s), int(len(inl))])
        t = u + 1
    return [s for s in segs if s[3]] or segs      # a stretch nobody confirms is only a detour around BACK


def late_cut(ev, segs, weak, vdur, min_gap=60, need=3):
    """Add the last cut when nobody but a few unclear words confirms it.

    After the last CM break there may be two or three minutes of video, too little for fit_segments. The
    sign is that the subtitle then runs on past the end of the video. Look for a caption gap as long as a
    CM break after which `need` anchors, weak ones included, agree on an offset that much larger."""
    last = segs[-1] if segs else None
    if not last or ev[-1].start / 1000 - last[2] < vdur:
        return segs
    best = None
    for j in range(last[0] + 1, len(ev)):
        gap = (ev[j].start - ev[j - 1].end) / 1000
        if gap < min_gap:
            continue
        after = [(i, o) for i, o, *_ in weak if i >= j]
        for _, c in after:
            if not min_gap / 2 < c - last[2] <= gap + 5:
                continue
            near = [(i, o) for i, o in after if abs(o - c) < 2.5]
            stay = sum(abs(o - last[2]) < 2.5 for _, o in after)
            lines = {i for i, _ in near}
            if len(near) >= need and len(lines) >= 2 and len(near) > stay and (best is None or len(near) > best[3]):
                best = [j, max(lines), float(np.median([o for _, o in near])), len(near)]
    if not best:
        return segs
    return segs[:-1] + [[last[0], min(last[1], best[0] - 1), last[2], last[3]], best]


def assign(ev, segs, anchors=()):
    """Offset for every subtitle line.

    A jump of D seconds means D seconds of broadcast were cut, so the boundary should sit at a
    caption gap of at least ~D. Among possible boundaries pick the one contradicting the fewest
    anchors, preferring gaps big enough for the cut, then the widest gap."""
    st = np.array([e.start for e in ev]) / 1000; en = np.array([e.end for e in ev]) / 1000
    offs = np.zeros(len(ev))
    if not segs:
        return offs
    bounds = [0]
    for a, b in zip(segs[:-1], segs[1:]):
        lo, hi = max(a[0] + 1, bounds[-1] + 1), b[1]
        D = b[2] - a[2]
        best = None
        for j in range(lo, hi + 1):
            gap = st[j] - en[j - 1]
            cost = 0.0
            for i, o, *_ in anchors:
                if a[0] <= i <= b[1]:
                    cost += min(abs(o - (a[2] if i < j else b[2])), CAP)
            if gap < D - 1.0:
                cost += 5.0
            key = (cost, -gap)
            if best is None or key < best[0]:
                best = (key, j)
        bounds.append(best[1] if best else b[0])
    bounds.append(len(ev))
    for k, s in enumerate(segs):
        offs[bounds[k]:bounds[k + 1]] = s[2]
    return offs


def drop_bumpers(ev, offs, heard):
    """Offsets with NaN for the captions of a trailer or bumper that was cut together with the CMs.

    The cut is then longer than the caption gap it is placed in: the 15 s before (or after) the CMs carry captions
    that are not in the video, and they land on the lines of the next part. The side Whisper heard stays; when it
    heard neither, the lines before the CMs go, that is where the broadcaster puts them.
    heard: anchors, weak ones included."""
    offs = np.array(offs, dtype=float); src = offs.copy()
    st = np.array([e.start for e in ev]) / 1000; en = np.array([e.end for e in ev]) / 1000
    for j in range(1, len(ev)):
        d = src[j] - src[j - 1]
        if d <= SMALL:
            continue
        a = j - 1
        while a > 0 and src[a - 1] == src[j - 1]:
            a -= 1
        b = j
        while b + 1 < len(ev) and src[b + 1] == src[j]:
            b += 1
        head_start = st[j] - src[j]; tail_end = en[j - 1] - src[j - 1]
        # only where the parts follow each other in the video too: with its stories swapped they do not meet here
        if not 0.5 < tail_end - head_start < PROGRAMME or st[a] - src[a] > head_start or en[b] - src[b] < tail_end:
            continue
        tail = [i for i in range(a, j) if en[i] - src[i] > head_start + 0.5]
        head = [i for i in range(j, b + 1) if st[i] - src[i] < tail_end - 0.5]
        good = {i for i, o, *_ in heard if abs(o - src[i]) < 1.5}
        if tail_end - head_start >= BUMPER:
            # too long to guess: only between the last line heard before the CMs and the first one heard after them,
            # each story reaches as far as its next pause
            before = [i for i in good if a <= i < j]; after = [i for i in good if j <= i <= b]
            if len(good.intersection(tail)) < 3 or not after:
                continue
            t, h = max(before), min(after)
            if st[t] - src[t] > st[h] - src[h]:
                continue
            t = next((i for i in range(t + 1, j) if st[i] - en[i - 1] >= 2), j)
            h = next((i for i in range(h, j, -1) if st[i] - en[i - 1] >= 2), j)
            offs[t:h] = np.nan
            continue
        # a cut two units too long: a bumper on both sides, an ad after the first part and a trailer before the next
        last = [i for i in range(a, j) if st[i] - src[i] >= tail_end - UNIT - 0.5]
        first = [i for i in range(j, b + 1) if st[i] - src[i] < head_start + UNIT]
        if tail_end - head_start > 1.5 * UNIT and not good.intersection(last + first) and first[-1] < b \
                and st[first[-1] + 1] - st[first[-1]] >= 4:
            offs[last + first] = np.nan
            continue
        n = [len(good.intersection(part)) for part in (tail, head)]
        if n[0] > n[1]:
            i = head[-1] + 1        # its last caption may come just after the overlap; a pause follows it
            if i < b and i not in good and st[i] - src[i] < head_start + UNIT + 3 and st[i + 1] - st[i] >= 4:
                head.append(i)
            offs[head] = np.nan
            continue
        # its first lines may fall in the silence before the overlap: a bumper is one TV unit of 15 s
        if tail_end - head_start >= 4 and not good.intersection(last):
            tail = sorted({*tail, *last})
        while tail and tail[0] > a and ev[tail[0] - 1].text.rstrip().endswith("→"):
            tail.insert(0, tail[0] - 1)     # the first half of the same sentence
        offs[tail] = np.nan
    return offs


def build(ev, offs, vdur):
    """Map lines to video time -> [(start_s, end_s, text)].

    Lines are sorted by video time (the video may reorder stories). A line overlapping an
    already placed line from a different segment is material not in the video and is dropped;
    around a short cut the earlier line is shortened instead."""
    cand = []
    for e, o in zip(ev, offs):
        if np.isnan(o):
            continue
        s = e.start / 1000 - o; t = e.end / 1000 - o
        if t <= 0.2 or s >= vdur - 0.2:
            continue
        cand.append((s, t, e.text, o))
    cand.sort(key=lambda x: x[0])
    out = []; last_end = -1.0; last_off = None
    for s, t, text, o in cand:
        if s < last_end - 0.5 and o != last_off:
            # after a short cut the caption before it only stays up too long: shorten that one
            if not out or abs(o - last_off) > SMALL or s - out[-1][0] < 0.5:
                continue
            out[-1] = (out[-1][0], s, out[-1][2]); last_end = s
        s = max(s, 0.0, last_end); t = min(t, vdur)
        if t - s < 0.3:
            continue
        out.append((s, t, text))
        last_end = t; last_off = o
    return out


def quality(anchors, offs):
    """inlier share and median absolute residual of anchors against the final offsets."""
    if not anchors:
        return 0.0, None
    res = np.array([abs(o - offs[i]) for i, o, *_ in anchors])
    return float(np.mean(res < 1.5)), float(np.median(res))


def cut(ev, from_s, to_s):
    """The lines of one story in a subtitle file, by the times written in that file."""
    return [e for e in ev if from_s <= e.start / 1000 < to_s]


def join_parts(fits):
    """One fit out of the fits of several files that all belong to the same video.

    fits: [(file, ev, anchors, segs, offs)] -> (files joined with |, ev, anchors, segs, offs, inlier, median error).
    The parts may follow each other or lie inside each other (a special with older stories in the middle).
    Words are often said in more than one part: an anchor its own part disagrees with is no evidence against
    that part when it points to a moment another part covers, so it is left out."""
    fits = sorted(fits, key=lambda x: x[1][0].start / 1000 - x[4][0])
    span = [[(ev[a].start / 1000 - o, ev[min(b, len(ev) - 1)].end / 1000 - o) for a, b, o, *_ in segs]
            for _, ev, _, segs, _ in fits]
    ev, A, segs, offs = [], [], [], []
    for k, (_, e, a, s, o) in enumerate(fits):
        n = len(ev)
        for i, off, *r in a:
            t = e[i].start / 1000 - off
            if abs(off - o[i]) < 1.5 or not any(b <= t <= c for j, sp in enumerate(span) if j != k for b, c in sp):
                A.append((n + i, off, *r))
        segs += [(n + x, n + y, *r) for x, y, *r in s]
        ev += list(e); offs += list(o)
    offs = np.array(offs)
    return ('|'.join(f[0] for f in fits), ev, A, segs, offs, *quality(A, offs))


def longest_gap(ev, anchors, offs, vdur):
    """Longest stretch of the video (s) without an anchor that agrees with the final offsets."""
    ok = sorted(ev[i].start / 1000 - o for i, o, *_ in anchors if abs(o - offs[i]) < 1.5)
    pts = [0.0, *ok, vdur]
    return max(b - a for a, b in zip(pts, pts[1:]))


def off_stretch(ev, anchors, offs, by=1.7, need=3, span=20):
    """True when `need` anchors in a row, over at least `span` seconds, all say the captions there are early, or all
    say late. The share of inliers can still look fine then: the rest of the video is right."""
    r = sorted((ev[i].start / 1000 - o, o - offs[i]) for i, o, *_ in anchors if abs(o - offs[i]) < 10)
    return any(w[-1][0] - w[0][0] > span and (min(x[1] for x in w) > by or max(x[1] for x in w) < -by)
               for w in (r[k:k + need] for k in range(len(r) - need + 1)))


def doubtful_windows(ev, anchors, offs, vdur, heard, win=20, head=160, gap=100):
    """Start times (s) of windows worth listening to again.

    Small jumps (3-5 s) sit in the first minutes of a story, where the sparse windows give only one
    or two anchors. So: the first `head` seconds of every stretch with its own offset, plus every
    stretch longer than `gap` that no anchor confirms. `heard`: windows already transcribed."""
    spans = []
    for i, (e, o) in enumerate(zip(ev, offs)):
        if i == 0 or o != offs[i - 1]:
            t = e.start / 1000 - o
            spans.append((t, t + head))
    ok = sorted(ev[i].start / 1000 - o for i, o, *_ in anchors if abs(o - offs[i]) < 1.5)
    pts = [0.0, *ok, vdur]
    spans += [(a, b) for a, b in zip(pts, pts[1:]) if b - a > gap]
    out = []
    for t in range(5, int(vdur - win) + 1, win):
        if any(a < t + win and t < b for a, b in spans) and all(abs(t - h) >= win / 2 for h in heard):
            out.append(t)
    return out
