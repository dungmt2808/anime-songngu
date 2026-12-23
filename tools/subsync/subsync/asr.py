"""Sparse Whisper transcription of a video: short windows spread over the whole file.

Only anchors are needed, not a full transcript, so transcribing ~22% of the audio
(20 s every 90 s by default) is enough and keeps CPU time reasonable.
"""
import json
import os
import re
import subprocess

import numpy as np

SR = 16000


def read_audio(path):
    """Mono 16 kHz samples on the clock of the video. Damaged audio packets are common in these files and decode to
    nothing, so each stretch between two gaps is put where its own time says. (ffmpeg's `aresample=async` does that
    too, but a damaged packet with another sample rate makes it start again and add minutes of silence: 0260.)"""
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', path, '-vn', '-af', 'ashowinfo',
                        '-ac', '1', '-ar', str(SR), '-f', 's16le', '-'], capture_output=True, check=True)
    pcm = np.frombuffer(r.stdout, dtype=np.int16).astype(np.float32) / 32768
    out = np.zeros(int(duration(path) * SR) + 1, dtype=np.float32)
    parts = [(0.0, 0.0)] + _gaps(r.stderr.decode(errors='replace'))
    for (t, missing), end in zip(parts, [t for t, _ in parts[1:]] + [len(pcm) / SR]):
        a, at = round(t * SR), round((t + missing) * SR)
        piece = pcm[a:round(end * SR)][max(0, -at):]
        at = max(at, 0)
        out[at:at + len(piece)] = piece[:max(0, len(out) - at)]
    return out


def audio_gaps(path):
    """[(t, missing)]: from second t of the audio decoded without its gaps, `missing` seconds are lost so far."""
    return _gaps(subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', path, '-vn', '-af', 'ashowinfo', '-f', 'null', '-'],
                                capture_output=True, text=True, errors='replace').stderr)


def _gaps(log):
    t, missing, out = 0.0, 0.0, []
    for m in re.finditer(r'pts_time:(\S+).*?rate:(\d+) nb_samples:(\d+)', log):
        if abs(float(m[1]) - t - missing) > 0.02:
            missing = float(m[1]) - t
            out.append((t, missing))
        t += int(m[3]) / int(m[2])
    return out


def to_video_clock(data, gaps):
    """Move a transcript made before read_audio kept the gaps onto the clock of the video."""
    def at(t):
        return t + next((m for g, m in reversed(gaps) if g <= t), 0.0)
    return {**data, 'clock': 'video', 'duration': at(data['duration']),
            'segments': [(at(s), at(e), text) for s, e, text in data['segments']],
            'heard': [round(at(t)) for t in data['heard']]}


def fix_clock(video, cache_path, cfg):
    """Correct one saved transcript in place, without listening again. Does nothing the second time."""
    with open(cache_path, encoding='utf-8') as f:
        data = json.load(f)
    if data.get('clock') == 'video':
        return 'already right'
    gaps = audio_gaps(video)
    save(to_video_clock({**data, 'heard': heard_windows(data, cfg)}, gaps), cache_path)
    return f'{gaps[-1][1] if gaps else 0:.1f} s were missing'


def save(data, cache_path):
    tmp = cache_path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, cache_path)


def duration(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                          '-of', 'csv=p=0', path], capture_output=True, check=True, text=True).stdout
    return float(out.strip())


def window_starts(dur, win=20, every=90):
    return [int(t) for t in np.arange(5, max(6, dur - win), every)]


def transcribe_windows(model, audio, starts, win=20, language='ja'):
    """Returns [(video_start_s, video_end_s, text)] for each Whisper segment found."""
    out = []
    for t0 in starts:
        clip = audio[int(t0 * SR):int((t0 + win) * SR)]
        segs, _ = model.transcribe(clip, language=language, beam_size=1,
                                   condition_on_previous_text=False,
                                   word_timestamps=True, vad_filter=False)
        for s in segs:
            words = [w for w in (s.words or []) if w.word.strip()]
            st = words[0].start if words else s.start
            out.append((float(t0 + st), float(t0 + s.end), s.text))
    return out


_MODEL = None


def heard_windows(data, cfg):
    """Start times already transcribed (older caches do not list them)."""
    w = cfg['whisper']
    return data.get('heard') or window_starts(data['duration'], w.get('window_s', 20), w.get('every_s', 90))


def transcribe_file(video, cache_path, cfg, extra=None):
    """Transcribe one video into cache_path (JSON). Skips files already cached.
    extra: window start times to add to an existing transcript (see fit.doubtful_windows)."""
    global _MODEL
    old = None
    if os.path.exists(cache_path):
        if not extra:
            return 'cached'
        fix_clock(video, cache_path, cfg)
        with open(cache_path, encoding='utf-8') as f:
            old = json.load(f)
        extra = [t for t in extra if t not in heard_windows(old, cfg)]
        if not extra:
            return 'cached'
    from faster_whisper import WhisperModel
    w = cfg['whisper']
    if _MODEL is None:
        _MODEL = WhisperModel(w.get('model', 'base'), device='cpu', compute_type='int8',
                              cpu_threads=w.get('threads_per_worker', 6))
    os.nice(w.get('nice', 15))  # keep the machine usable while this runs
    audio = read_audio(video)
    win = w.get('window_s', 20)
    dur = len(audio) / SR
    starts = extra if old else window_starts(dur, win, w.get('every_s', 90))
    segs = transcribe_windows(_MODEL, audio, starts, win, cfg.get('language', 'ja'))
    data = {'duration': dur, 'segments': segs, 'heard': starts, 'clock': 'video'}
    if old:
        data['segments'] = sorted([tuple(x) for x in old['segments']] + segs)
        data['heard'] = sorted(heard_windows(old, cfg) + starts)
    save(data, cache_path)
    return f'{len(segs)} segments'
