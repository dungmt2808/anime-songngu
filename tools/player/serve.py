"""Local server for the player: the web app at /, your media folders at /media/<file name>.

  python3.11 serve.py ../../Doraemon-SongNgu [../../Maruko-SongNgu ...] [--port 8765] [--lan]

Open http://localhost:8765 . With --lan, phones on the same Wi-Fi can open http://<this-PC-ip>:8765
(Google sign-in does not work over a LAN address; LAN mode plays the files from this PC instead).
Supports HTTP Range requests, so seeking in the video works.
"""
import argparse
import glob
import json
import mimetypes
import os
import re
import socket
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import unquote, urlparse

WEB = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'web')
mimetypes.add_type('application/json', '.json')
mimetypes.add_type('text/javascript', '.js')


def make_handler(media_dirs):
    class H(SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=WEB, **k)

        def log_message(self, fmt, *args):
            pass

        def end_headers(self):
            self.send_header('Cache-Control', 'no-cache')
            super().end_headers()

        def do_GET(self):
            path = unquote(urlparse(self.path).path)
            if path == '/media/_list':
                names = sorted({os.path.basename(p) for d in media_dirs
                                for p in glob.glob(os.path.join(glob.escape(d), '*.index.json'))})
                return self._send_bytes(json.dumps(names).encode(), 'application/json')
            if path.startswith('/media/'):
                name = os.path.basename(path[len('/media/'):])      # no sub-paths, no '..'
                for d in media_dirs:
                    f = os.path.join(d, name)
                    if os.path.isfile(f):
                        return self._send_file(f)
                return self.send_error(404)
            return super().do_GET()

        def _send_bytes(self, data, ctype):
            self.send_response(200)
            self.send_header('Content-Type', ctype)
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _send_file(self, f):
            size = os.path.getsize(f)
            ctype = mimetypes.guess_type(f)[0] or 'application/octet-stream'
            m = re.match(r'bytes=(\d*)-(\d*)', self.headers.get('Range', ''))
            start, end = 0, size - 1
            if m and (m.group(1) or m.group(2)):
                if m.group(1):
                    start = int(m.group(1))
                    end = int(m.group(2)) if m.group(2) else size - 1
                else:                                  # bytes=-N : last N bytes
                    start = max(0, size - int(m.group(2)))
                end = min(end, size - 1)
                if start > end:
                    self.send_response(416)
                    self.send_header('Content-Range', f'bytes */{size}')
                    return self.end_headers()
                self.send_response(206)
                self.send_header('Content-Range', f'bytes {start}-{end}/{size}')
            else:
                self.send_response(200)
            self.send_header('Content-Type', ctype)
            self.send_header('Accept-Ranges', 'bytes')
            self.send_header('Content-Length', str(end - start + 1))
            self.end_headers()
            try:
                with open(f, 'rb') as fh:
                    fh.seek(start)
                    left = end - start + 1
                    while left > 0:
                        chunk = fh.read(min(1 << 20, left))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        left -= len(chunk)
            except (BrokenPipeError, ConnectionResetError):
                pass                                   # the browser cancelled (normal when seeking)
    return H


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('media_dirs', nargs='+')
    p.add_argument('--port', type=int, default=8765)
    p.add_argument('--lan', action='store_true', help='also listen on the local network (Wi-Fi)')
    a = p.parse_args()
    dirs = [os.path.abspath(d) for d in a.media_dirs]
    host = '0.0.0.0' if a.lan else '127.0.0.1'
    srv = ThreadingHTTPServer((host, a.port), make_handler(dirs))
    print(f'player: http://localhost:{a.port}')
    if a.lan:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(('10.255.255.255', 1)); ip = s.getsockname()[0]
        except OSError:
            ip = '<this-PC-ip>'
        finally:
            s.close()
        print(f'phone on the same Wi-Fi: http://{ip}:{a.port}')
    srv.serve_forever()


if __name__ == '__main__':
    main()
