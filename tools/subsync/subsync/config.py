"""Series configuration (JSON). Relative paths are resolved against the config file's folder."""
import glob
import json
import os
import re

DEFAULTS = {
    'video_glob': '*.mp4',
    'id_width': 4,
    'sub_extensions': ['.srt'],
    'sub_include_regex': ['.*'],
    'output_name': '{series}-{id}',
    'video_output': 'hardlink',      # hardlink | symlink | copy | none
    'language': 'ja',
    'shortlist': 10,                 # files compared line by line; the right one was 8th for a long special
    'overrides': {},                 # {"0039": "file.srt"}, null to skip, or a list when parts come from several files (see README)
    'whisper': {'model': 'base', 'window_s': 20, 'every_s': 90,
                'workers': 2, 'threads_per_worker': 6, 'nice': 15},
}


def load(path):
    with open(path, encoding='utf-8') as f:
        cfg = json.load(f)
    base = os.path.dirname(os.path.abspath(path))
    out = json.loads(json.dumps(DEFAULTS))
    w = cfg.pop('whisper', {})
    out.update(cfg)
    out['whisper'].update(w)
    for k in ('video_dir', 'sub_dir', 'output_dir', 'work_dir'):
        out[k] = os.path.normpath(os.path.join(base, out[k]))
    out.setdefault('series', out['name'])
    return out


def videos(cfg):
    """{id: path} for every video whose filename matches video_id_regex."""
    rx = re.compile(cfg['video_id_regex'])
    found = {}
    for p in sorted(glob.glob(os.path.join(glob.escape(cfg['video_dir']), cfg['video_glob']))):
        m = rx.search(os.path.basename(p))
        if m:
            found[m.group(1).zfill(cfg['id_width'])] = p
    return found


def subtitle_files(cfg):
    rxs = [re.compile(r) for r in cfg['sub_include_regex']]
    out = []
    for f in sorted(os.listdir(cfg['sub_dir'])):
        if os.path.splitext(f)[1].lower() in cfg['sub_extensions'] and any(r.search(f) for r in rxs):
            out.append(os.path.join(cfg['sub_dir'], f))
    return out
