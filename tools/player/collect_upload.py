"""Put every file that has to go to Google Drive into one folder, so nothing has to be looked for.

  python3.11 collect_upload.py ../../Doraemon-SongNgu ../../Upload-Drive --series Doraemon          add to this batch
  python3.11 collect_upload.py ../../Doraemon-SongNgu ../../Upload-Drive --series Doraemon --new    start the next batch

The episodes are those in <Series>.index.json (run build_data.py --only-vi first). Only files that are new or
changed since the last batch go in. --new says that the last batch is on Drive: it empties the folder first.
Videos are hard links: they take no disk space, and deleting them there leaves the original alone.
What was handed over is remembered in <upload folder>.state.json, next to the folder.
"""
import argparse
import hashlib
import json
import os
import shutil


def signature(path):
    if not path.endswith('.json'):
        return str(os.path.getsize(path))              # videos never change, and are big
    with open(path, 'rb') as f:
        return hashlib.sha1(f.read()).hexdigest()


def wanted(media, series):
    with open(os.path.join(media, f'{series}.index.json'), encoding='utf-8') as f:
        episodes = json.load(f)['episodes']
    names = [n for e in episodes for n in (e['video'], e['sub'])]
    names += [f'{series}.{kind}.json' for kind in ('index', 'vocab', 'thumbs')]
    return [n for n in names if os.path.exists(os.path.join(media, n))]    # old videos live on Drive only


def place(src, dst):
    if os.path.lexists(dst):
        os.remove(dst)                                 # never write into a hard link: that would change the original
    if src.endswith('.json'):
        shutil.copy2(src, dst)
        return
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)                         # another disk


def collect(media, folder, series, new=False):
    """-> names of the files in the folder for this batch."""
    memo = folder.rstrip('/') + '.state.json'
    state = {'done': {}, 'batch': {}}
    if os.path.exists(memo):
        with open(memo, encoding='utf-8') as f:
            state = json.load(f)
    os.makedirs(folder, exist_ok=True)
    if new:
        state['done'].update(state['batch'])
        state['batch'] = {}
        for n in os.listdir(folder):
            if n.startswith((series + '-', series + '.')) and os.path.isfile(os.path.join(folder, n)):
                os.remove(os.path.join(folder, n))
    for n in wanted(media, series):
        src, dst = os.path.join(media, n), os.path.join(folder, n)
        sig = signature(src)
        if state['done'].get(n) == sig and n not in state['batch']:
            continue
        if state['batch'].get(n) != sig or not os.path.exists(dst):
            place(src, dst)
        state['batch'][n] = sig
    with open(memo, 'w', encoding='utf-8') as f:
        json.dump(state, f, indent=0, sort_keys=True)
    return sorted(state['batch'])


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('media_dir')
    p.add_argument('upload_dir')
    p.add_argument('--series', required=True)
    p.add_argument('--new', action='store_true', help='the last batch is on Drive: empty the folder and start the next one')
    a = p.parse_args(argv)
    names = collect(a.media_dir, a.upload_dir, a.series, a.new)
    size = sum(os.path.getsize(os.path.join(a.upload_dir, n)) for n in names)
    videos = [n for n in names if not n.endswith('.json')]
    print(f'{len(names)} files to upload ({len(videos)} videos), {size / 1e9:.1f} GB, in {os.path.abspath(a.upload_dir)}')


if __name__ == '__main__':
    main()
