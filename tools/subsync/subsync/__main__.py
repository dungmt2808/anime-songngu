"""subsync — align broadcast Japanese subtitles to CM-cut anime videos.

  python3.11 -m subsync CONFIG asr    [--only ID ...]   # step 1: sparse Whisper (slow, cached)
  python3.11 -m subsync CONFIG align  [--only ID ...]   # step 2: match + align + write (fast)
  python3.11 -m subsync CONFIG all    [--only ID ...]   # both
  python3.11 -m subsync CONFIG refine [--only ID ...]   # step 3: listen again to the doubtful parts, re-align
  python3.11 -m subsync CONFIG clock  [--only ID ...]   # once, for transcripts older than 2026-12-22: correct their times
"""
import argparse
import json
import os
import shutil
import sys
from concurrent.futures import ProcessPoolExecutor

from . import config as C


def _asr_one(args):
    vid, video, cache, cfg, extra = args
    from .asr import transcribe_file
    try:
        return vid, transcribe_file(video, cache, cfg, extra)
    except Exception as e:  # keep going with the other videos
        return vid, f'ERROR {e}'


def cmd_asr(cfg, ids, extra=None):
    """extra: {id: [window start, ...]} to add to transcripts that already exist (refine step)."""
    vids = C.videos(cfg)
    os.makedirs(os.path.join(cfg['work_dir'], 'asr'), exist_ok=True)
    jobs = [(i, vids[i], os.path.join(cfg['work_dir'], 'asr', f'{i}.json'), cfg, (extra or {}).get(i))
            for i in sorted(vids) if (not ids or i in ids) and (extra is None or i in extra)]
    todo = [j for j in jobs if j[4] or not os.path.exists(j[2])]
    print(f'{len(jobs)} videos, {len(jobs) - len(todo)} already transcribed', flush=True)
    with ProcessPoolExecutor(cfg['whisper']['workers']) as ex:
        for vid, msg in ex.map(_asr_one, todo):
            print(vid, msg, flush=True)


def _clock_one(args):
    from .asr import fix_clock
    return os.path.basename(args[1])[:-5], fix_clock(*args)


def cmd_clock(cfg, ids):
    vids = C.videos(cfg)
    jobs = [(vids[i], os.path.join(cfg['work_dir'], 'asr', f'{i}.json'), cfg) for i in sorted(vids) if not ids or i in ids]
    with ProcessPoolExecutor(4) as ex:
        for vid, msg in ex.map(_clock_one, [j for j in jobs if os.path.exists(j[1])]):
            print(vid, msg, flush=True)


def cmd_refine(cfg, ids):
    def report():
        with open(os.path.join(cfg['work_dir'], 'report.json'), encoding='utf-8') as f:
            return [r for r in json.load(f) if not ids or r['id'] in ids]
    old = {r['id'] for r in report() if r.get('subtitle') and 'doubt' not in r}
    if old:                       # reports from before this step do not say what to listen to
        cmd_align(cfg, old)
    extra = {r['id']: r['doubt'] for r in report() if r.get('doubt') and not r.get('refined')}
    gone = sorted(set(extra) - set(C.videos(cfg)))
    if gone:                      # must not be marked as refined
        print('video deleted, cannot listen again:', *gone, flush=True)
        extra = {i: w for i, w in extra.items() if i not in gone}
    cmd_asr(cfg, set(extra), extra)
    if extra:
        cmd_align(cfg, set(extra), refined=True)


def _place_video(src, dst, mode):
    if mode == 'none' or os.path.exists(dst):
        return
    if mode == 'hardlink':
        try:
            os.link(src, dst); return
        except OSError:
            mode = 'symlink'   # different filesystem
    if mode == 'symlink':
        os.symlink(src, dst)
    elif mode == 'copy':
        shutil.copy2(src, dst)


def cmd_align(cfg, ids, refined=False):
    from .matching import SubtitleLibrary, anchors, GOOD_SIM
    from .asr import heard_windows
    from .fit import fit_segments, late_cut, assign, drop_bumpers, build, cut, join_parts, quality, longest_gap, off_stretch, doubtful_windows
    from .subs import write_srt
    vids = C.videos(cfg)
    lib = SubtitleLibrary(C.subtitle_files(cfg), os.path.join(cfg['work_dir'], 'subgrams.json'))
    os.makedirs(cfg['output_dir'], exist_ok=True)
    report_path = os.path.join(cfg['work_dir'], 'report.json')
    report = {}
    if os.path.exists(report_path):
        with open(report_path, encoding='utf-8') as f:
            report = {r['id']: r for r in json.load(f)}
    # an episode whose video was deleted since can still be aligned: only its transcript is needed
    heard = {fn[:-5] for fn in os.listdir(os.path.join(cfg['work_dir'], 'asr')) if fn.endswith('.json')}
    for vid in sorted(heard | set(vids)):
        if ids and vid not in ids:
            continue
        cache = os.path.join(cfg['work_dir'], 'asr', f'{vid}.json')
        if not os.path.exists(cache):
            print(vid, 'no ASR yet - run the asr step first'); continue
        with open(cache, encoding='utf-8') as f:
            data = json.load(f)
        asr, vdur = [tuple(s) for s in data['segments']], data['duration']
        rec = {'id': vid, 'video': os.path.basename(vids[vid]) if vid in vids else report.get(vid, {}).get('video', '')}
        if vid in cfg['overrides']:
            ov = cfg['overrides'][vid]
            cands = [os.path.join(cfg['sub_dir'], ov)] if isinstance(ov, str) else []
        else:
            cands = lib.shortlist(asr, cfg['shortlist'])
            before = os.path.join(cfg['sub_dir'], report.get(vid, {}).get('subtitle') or '')
            if before in lib.files and before not in cands:
                cands.append(before)
        parts = isinstance(cfg['overrides'].get(vid), list)      # a special whose parts are separate subtitle files
        if parts:
            contenders = []
            for part in cfg['overrides'][vid]:               # "file.srt" or {"file": ..., "from_s": ..., "to_s": ...}
                part = {'file': part} if isinstance(part, str) else part
                f = os.path.join(cfg['sub_dir'], part['file'])
                ev = cut(lib.events(f), part.get('from_s', 0), part.get('to_s', float('inf')))
                A = anchors(asr, ev)
                if A:
                    contenders.append((sum(a[2] >= GOOD_SIM for a in A), f, A, ev))
            best_good = sum(c[0] for c in contenders)
        else:
            contenders, best_good = lib.contenders(asr, cands) if cands else ([], 0)
        rec.update(best_good_anchors=best_good)
        if not contenders:
            rec['status'] = 'no subtitle found'
            report[vid] = rec; print(vid, rec['status'], flush=True); continue
        # fit every contender; keep the one whose anchors agree best with a few clean jumps
        fits = []
        for good, f, A, *own in contenders:
            ev = own[0] if own else lib.events(f)
            segs = fit_segments([(i, o) for i, o, _ in A])
            segs = late_cut(ev, segs, anchors(asr, ev, 0.35), vdur)
            offs = assign(ev, segs, A)
            inl, mad = quality(A, offs)
            # small penalty per extra segment: a clean single offset beats a staircase fitted to clock drift
            fits.append(((-(inl - 0.03 * (len(segs) - 1)), mad), f, ev, A, segs, offs, inl, mad))
        if parts:
            fits = [((0, 0), *join_parts([x[1:6] for x in fits]))]
        # two sources of one episode are often equally good: stay with the file used before, its words are translated already
        before = report.get(vid, {}).get('subtitle')
        fits.sort(key=lambda x: (x[0][0] - (0.05 if os.path.basename(x[1]) == before else 0), x[0][1]))
        _, sub, ev, A, segs, offs, inl, mad = fits[0]
        rec['alternatives'] = [os.path.basename(x[1]) for x in fits[1:]]
        lines = build(ev, drop_bumpers(ev, offs, A if parts else anchors(asr, ev, 0.35)), vdur)
        name = cfg['output_name'].format(series=cfg['series'], id=vid)
        write_srt(lines, os.path.join(cfg['output_dir'], f"{name}.{cfg['language']}.srt"))
        if vid in vids:
            ext = os.path.splitext(vids[vid])[1]
            _place_video(vids[vid], os.path.join(cfg['output_dir'], name + ext), cfg['video_output'])
        gap = longest_gap(ev, A, offs, vdur)
        # lines lost, a long stretch nobody confirms, or one that several anchors contradict = a jump was
        # probably missed there: run refine
        off = off_stretch(ev, A, offs)
        warn = inl < 0.6 or len(lines) < 0.95 * len(ev) or gap > 0.4 * vdur or off
        rec.update(status='CHECK' if warn else 'ok', subtitle=' + '.join(os.path.basename(f) for f in sub.split('|')),
                   segments=[[a, b, round(o, 2), k] for a, b, o, k in segs],
                   lines_kept=f'{len(lines)}/{len(ev)}', inlier=round(inl, 2), gap_s=round(gap), off=off,
                   median_err_s=round(mad, 2) if mad is not None else None)
        rec['doubt'] = doubtful_windows(ev, A, offs, vdur, heard_windows(data, cfg), cfg['whisper'].get('window_s', 20))
        rec['refined'] = refined or bool(report.get(vid, {}).get('refined'))
        report[vid] = rec
        print(vid, rec['status'], rec['subtitle'], rec['lines_kept'], 'inlier', rec['inlier'], flush=True)
    lib.save_cache()
    rows = [report[k] for k in sorted(report)]
    with open(report_path, 'w', encoding='utf-8') as f:
        json.dump(rows, f, ensure_ascii=False, indent=1)
    write_markdown(rows, os.path.join(cfg['work_dir'], 'report.md'), cfg)
    n_ok = sum(r['status'] == 'ok' for r in rows)
    print(f"\n{n_ok}/{len(rows)} ok, report: {os.path.join(cfg['work_dir'], 'report.md')}")


def write_markdown(rows, path, cfg):
    with open(path, 'w', encoding='utf-8') as f:
        f.write(f"# subsync report — {cfg['name']}\n\n")
        f.write('| id | status | subtitle | lines | inlier | median err (s) | segments (offset s) |\n')
        f.write('|---|---|---|---|---|---|---|\n')
        for r in rows:
            segs = ', '.join(str(s[2]) for s in r.get('segments', []))
            f.write(f"| {r['id']} | {r['status']} | {r.get('subtitle', '')} | {r.get('lines_kept', '')} | "
                    f"{r.get('inlier', '')} | {r.get('median_err_s', '')} | {segs} |\n")


def main(argv=None):
    p = argparse.ArgumentParser(prog='subsync', description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('config')
    p.add_argument('step', choices=['asr', 'align', 'all', 'refine', 'clock'])
    p.add_argument('--only', nargs='*', default=[], help='video ids, e.g. 0002 0084')
    a = p.parse_args(argv)
    cfg = C.load(a.config)
    ids = {i.zfill(cfg['id_width']) for i in a.only}
    if a.step in ('asr', 'all'):
        cmd_asr(cfg, ids)
    if a.step in ('align', 'all'):
        cmd_align(cfg, ids)
    if a.step == 'clock':
        cmd_clock(cfg, ids)
    if a.step == 'refine':
        cmd_refine(cfg, ids)


if __name__ == '__main__':
    sys.exit(main())
