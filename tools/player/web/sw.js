// Service worker: lets the <video> element stream a private Google Drive file.
// A <video src> request cannot carry an Authorization header, so the page points the video at
//   ./gdrive/<fileId>?t=<access token>&size=<bytes>
// and this worker forwards the request (with its Range header) to the Drive API with the token.
// The URL never leaves the browser: the worker answers it.
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (e) => e.waitUntil(self.clients.claim()));
// The page sends each new token (sign-in, renewal). Using the newest one lets a video that is already
// playing keep streaming after the token in its URL expires. The URL token is the fallback when the
// worker was restarted and lost this variable.
let latestToken = null;
self.addEventListener('message', (e) => { if (e.data?.token) latestToken = e.data.token; });

self.addEventListener('fetch', (event) => {
  const req = event.request, url = new URL(req.url);
  const m = url.pathname.match(/\/gdrive\/([\w-]+)$/);
  if (m && url.origin === self.location.origin) {
    event.respondWith(streamDrive(m[1], url.searchParams.get('t'), Number(url.searchParams.get('size')), req));
    return;
  }
  if (req.method !== 'GET') return;
  // App shell, so the app opens fast: the page itself network-first (always the newest version when
  // online), scripts/styles tagged ?v=<commit> and Google Fonts cache-first (their URL changes when they do).
  if (url.origin === self.location.origin) {
    if (req.mode === 'navigate') event.respondWith(networkFirst(req));
    else if (url.searchParams.has('v')) event.respondWith(cacheFirst(req, url));
  } else if (url.hostname === 'fonts.googleapis.com' || url.hostname === 'fonts.gstatic.com') {
    event.respondWith(cacheFirst(req, url));
  }
});

const SHELL = 'songngu-shell';
async function cacheFirst(req, url) {
  const c = await caches.open(SHELL);
  const hit = await c.match(req);
  if (hit) return hit;
  const res = await fetch(req);
  if (res.ok || res.type === 'opaque') {
    if (url.searchParams.has('v')) {             // forget older versions of the same file
      for (const k of await c.keys()) { const u = new URL(k.url); if (u.pathname === url.pathname && u.search !== url.search) await c.delete(k); }
    }
    await c.put(req, res.clone());
  }
  return res;
}
async function networkFirst(req) {
  const c = await caches.open(SHELL);
  try {
    const res = await fetch(req);
    if (res.ok) await c.put(req, res.clone());
    return res;
  } catch (e) {
    const hit = await c.match(req, { ignoreSearch: true });
    if (hit) return hit;
    throw e;
  }
}

async function streamDrive(id, token, size, request) {
  const range = request.headers.get('range');
  const headers = { Authorization: 'Bearer ' + (latestToken || token) };
  let start = 0;
  if (range) {
    const r = range.match(/bytes=(\d*)-(\d*)/);
    if (r && r[1] === '' && r[2]) start = Math.max(0, size - Number(r[2]));   // bytes=-N
    else if (r) start = Number(r[1] || 0);
    headers.Range = r && r[1] === '' ? `bytes=${start}-` : range;
  }
  const res = await fetch(`https://www.googleapis.com/drive/v3/files/${id}?alt=media`, { headers });
  if (!res.ok) {
    return new Response(await res.text(), { status: res.status, headers: { 'Content-Type': 'text/plain' } });
  }
  if (res.status === 200) start = 0;            // server ignored the Range header
  // Content-Range is not readable on a cross-origin response, so rebuild it from what we know.
  const len = Number(res.headers.get('content-length')) || (size - start);
  const out = new Headers({
    'Content-Type': res.headers.get('content-type') || 'video/mp4',
    'Accept-Ranges': 'bytes',
    'Content-Length': String(len),
  });
  if (range) {
    out.set('Content-Range', `bytes ${start}-${start + len - 1}/${size}`);
    return new Response(res.body, { status: 206, headers: out });
  }
  return new Response(res.body, { status: 200, headers: out });
}
