// Two places the player can read episodes from:
//   LocalSource - serve.py on this computer (or over Wi-Fi with --lan)
//   DriveSource - the user's own Google Drive (sign in with Google, read-only)
// Both expose: list() -> [index file names], json(name), videoURL(name), ready()

// serve.py is plain http on this computer or the home network; a hosted copy (GitHub Pages, https)
// has no media/ folder, so don't probe it there (it would only log a 404).
const isLocalServer = (loc) => loc.protocol === 'http:' || /^(localhost|127\.|\[::1\])/.test(loc.hostname);

class LocalSource {
  constructor() { this.kind = 'local'; }
  async available() {
    if (!isLocalServer(location)) return false;
    try { return (await fetch('media/_list')).ok; } catch { return false; }
  }
  async ready() { return true; }
  async list() { return (await fetch('media/_list')).json(); }
  async json(name) {
    const r = await fetch('media/' + encodeURIComponent(name));
    if (!r.ok) throw new Error(`${name}: ${r.status}`);
    return r.json();
  }
  async videoURL(name) { return 'media/' + encodeURIComponent(name); }
}

class DriveSource {
  constructor(cfg) {
    this.kind = 'drive';
    this.clientId = cfg.googleClientId;
    this.folder = cfg.driveFolderId;
    this.token = null;
    this.expires = 0;
    this.old = false;               // the last list() came from this device, not from Drive
    this.ids = JSON.parse(localStorage.getItem('driveIds') || '{}');   // file name -> {id, size}
    // Google gives a 1-hour access token. Keep it in localStorage (not sessionStorage) so closing and
    // reopening the app within that hour does not ask to sign in again.
    const saved = JSON.parse(localStorage.getItem('driveToken') || 'null');
    if (saved && saved.expires > Date.now() + 60e3) Object.assign(this, saved);
  }
  configured() { return !!this.clientId; }
  signedIn() { return !!this.token && this.expires > Date.now() + 60e3; }
  // signed in on this device before: a new token needs one tap, no consent screen
  usedBefore() { return localStorage.getItem('driveUsed') === '1'; }
  minutesLeft() { return this.token ? (this.expires - Date.now()) / 60e3 : 0; }
  _shareToken() {   // the service worker streams the video with the newest token
    navigator.serviceWorker?.controller?.postMessage({ token: this.token });
  }

  // called early too: the sign-in window must open right in the tap, not after a download
  _loadGis() {
    if (window.google?.accounts?.oauth2) return Promise.resolve();
    return (this.gis ||= new Promise((ok, fail) => {
      const s = document.createElement('script');
      s.src = 'https://accounts.google.com/gsi/client';
      s.onload = ok; s.onerror = () => { this.gis = null; fail(new Error('Không tải được Google Sign-In')); };
      document.head.appendChild(s);
    }));
  }
  // Must be called from a click (browsers block the sign-in popup otherwise).
  // prompt '' = only show Google's screens when needed: after the first consent the popup closes by
  // itself (and the "unverified app" warning, which belongs to the consent screen, is not shown).
  async signIn(prompt = '') {
    await this._loadGis();
    return new Promise((ok, fail) => {
      const client = google.accounts.oauth2.initTokenClient({
        client_id: this.clientId,
        // readonly: read the videos/subtitles you uploaded; appdata: a private hidden file where the
        // player keeps your notebook, subtitle shifts and progress (synced between PC and phone)
        scope: 'https://www.googleapis.com/auth/drive.readonly https://www.googleapis.com/auth/drive.appdata',
        callback: (r) => {
          if (r.error) return fail(new Error(r.error));
          this.token = r.access_token;
          this.expires = Date.now() + (r.expires_in - 30) * 1000;
          localStorage.setItem('driveToken', JSON.stringify({ token: this.token, expires: this.expires }));
          localStorage.setItem('driveUsed', '1');
          this._shareToken();
          ok();
        },
        error_callback: (e) => fail(new Error(e.message || e.type)),
      });
      client.requestAccessToken({ prompt });
    });
  }
  signOut() {
    if (this.token && window.google?.accounts?.oauth2) google.accounts.oauth2.revoke(this.token);
    this.token = null; this.expires = 0;
    localStorage.removeItem('driveToken'); localStorage.removeItem('driveUsed');
  }
  _indexes() { return Object.keys(this.ids).filter((n) => n.endsWith('.index.json')).sort(); }
  // Google's hour is over, but this device has the lists, words and pictures of the last visit: enough to
  // look around, learn and write in the notebook. Only a video, or an episode never opened here, needs Google.
  canBrowse() { return this.usedBefore() && this._indexes().length > 0; }
  async ready() {
    if (!this.signedIn() && !this.canBrowse()) throw new Error('signin');
    if ('serviceWorker' in navigator) {
      await navigator.serviceWorker.register('sw.js');
      await navigator.serviceWorker.ready;
      this._shareToken();
    }
    return true;
  }
  async _api(path, params = {}) {
    if (!this.signedIn()) throw new Error('signin');
    const u = new URL('https://www.googleapis.com/drive/v3/' + path);
    for (const [k, v] of Object.entries(params)) u.searchParams.set(k, v);
    const r = await fetch(u, { headers: { Authorization: 'Bearer ' + this.token } });
    if (r.status === 401) { this._expired(); throw new Error('signin'); }
    if (!r.ok) throw new Error(`Drive ${r.status}: ${(await r.text()).slice(0, 200)}`);
    return r;
  }
  _q(extra) {
    return `${extra} and trashed = false` + (this.folder ? ` and '${this.folder}' in parents` : '');
  }
  // One listing of every JSON file (index, vocab, sub) refreshes the cached ids at each start.
  // Drive's "name contains" only matches word prefixes, so filter by type and check names here.
  // Newest first: if a file was uploaded twice ("keep both"), the newer copy wins.
  async list() {
    this.old = !this.signedIn();
    if (this.old) return this._indexes();
    try { return await this._list(); } catch (e) {
      if (!this.canBrowse() || /^Drive \d/.test(e.message)) throw e;
      this.old = true; return this._indexes();        // no network, or Google ended the session early
    }
  }
  async _list() {
    const json = {};
    let pageToken = '';
    do {
      // uploaders label .json differently (Drive web: application/json, some tools: text/plain)
      const q = "(mimeType = 'application/json' or mimeType = 'text/plain' or mimeType = 'application/octet-stream')";
      const params = { q: this._q(q), fields: 'nextPageToken,files(id,name,size,modifiedTime)',
        pageSize: 1000, orderBy: 'modifiedTime desc', spaces: 'drive' };
      if (pageToken) params.pageToken = pageToken;
      const page = await (await this._api('files', params)).json();
      for (const f of page.files) {
        if (f.name.endsWith('.json') && !json[f.name]) json[f.name] = { id: f.id, size: Number(f.size), m: f.modifiedTime };
      }
      pageToken = page.nextPageToken || '';
    } while (pageToken);
    for (const n of Object.keys(this.ids)) if (n.endsWith('.json') && !json[n]) delete this.ids[n];
    Object.assign(this.ids, json);
    this._save();
    return this._indexes();
  }
  async find(name) {
    if (this.ids[name]) return this.ids[name];
    const safe = name.replace(/\\/g, '\\\\').replace(/'/g, "\\'");
    const r = await this._api('files', { q: this._q(`name = '${safe}'`), fields: 'files(id,name,size,modifiedTime)',
      orderBy: 'modifiedTime desc', pageSize: 5 });
    const { files } = await r.json();
    if (!files.length) throw new Error(`Không thấy "${name}" trên Drive`);
    this.ids[name] = { id: files[0].id, size: Number(files[0].size), m: files[0].modifiedTime };
    this._save();
    return this.ids[name];
  }
  _save() { localStorage.setItem('driveIds', JSON.stringify(this.ids)); }
  _expired() { this.token = null; this.expires = 0; localStorage.removeItem('driveToken'); }

  // ---- synced state: one JSON file in the hidden app-data folder of the user's Drive ----
  async loadState() {
    const r = await this._api('files', { spaces: 'appDataFolder', q: "name = 'songngu-state.json'", fields: 'files(id)' });
    const { files } = await r.json();
    if (!files.length) { this.stateId = null; return null; }
    this.stateId = files[0].id;
    return (await this._api('files/' + this.stateId, { alt: 'media' })).json();
  }
  async saveState(obj) {
    const body = JSON.stringify(obj);
    const auth = { Authorization: 'Bearer ' + this.token };
    let r;
    if (this.stateId) {
      r = await fetch(`https://www.googleapis.com/upload/drive/v3/files/${this.stateId}?uploadType=media`,
        { method: 'PATCH', headers: { ...auth, 'Content-Type': 'application/json' }, body });
    } else {
      const meta = { name: 'songngu-state.json', parents: ['appDataFolder'] };
      const fd = new FormData();
      fd.append('metadata', new Blob([JSON.stringify(meta)], { type: 'application/json' }));
      fd.append('file', new Blob([body], { type: 'application/json' }));
      r = await fetch('https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart&fields=id',
        { method: 'POST', headers: auth, body: fd });
      if (r.ok) this.stateId = (await r.clone().json()).id;
    }
    if (r.status === 401) { this._expired(); throw new Error('signin'); }
    if (!r.ok) throw new Error(`Drive ${r.status}: ${(await r.text()).slice(0, 160)}`);
  }
  async json(name) {
    let f = await this.find(name);
    const hit = await this._cacheGet(f);
    if (hit) return hit;
    let data;
    try {
      data = await (await this._api('files/' + f.id, { alt: 'media' })).json();
    } catch (e) {                    // file was re-uploaded -> stale id; look it up again once
      if (!/^Drive \d/.test(e.message)) throw e;       // not signed in, no network: the id is still good
      delete this.ids[name];
      f = await this.find(name);
      data = await (await this._api('files/' + f.id, { alt: 'media' })).json();
    }
    this._cachePut(f, data);
    return data;
  }

  // Subtitle/vocab JSON is kept on the device (Cache Storage), keyed by Drive file id + modified time:
  // reopening the app or an episode needs no download, and a re-uploaded file is fetched again.
  _cacheKey(f) { return f?.m ? `https://songngu.cache/${f.id}?m=${encodeURIComponent(f.m)}` : null; }
  async _cacheGet(f) {
    const k = this._cacheKey(f);
    if (!k || typeof caches === 'undefined') return null;
    try { const r = await (await caches.open('songngu-data')).match(k); return r ? await r.json() : null; } catch { return null; }
  }
  async _cachePut(f, data) {
    const k = this._cacheKey(f);
    if (!k || typeof caches === 'undefined') return;
    const body = JSON.stringify(data);          // now: the page adds its own fields to the object right after
    try {
      const c = await caches.open('songngu-data');
      for (const req of await c.keys()) if (req.url.startsWith(`https://songngu.cache/${f.id}?`)) await c.delete(req);
      await c.put(k, new Response(body, { headers: { 'Content-Type': 'application/json' } }));
    } catch { /* storage full or unavailable: just don't cache */ }
  }
  async videoURL(name) {
    if (!this.signedIn()) throw new Error('signin');
    const f = await this.find(name);
    if (navigator.serviceWorker?.controller) {
      return `gdrive/${f.id}?t=${encodeURIComponent(this.token)}&size=${f.size}`;
    }
    // no service worker (e.g. private browsing): Drive also accepts the token as a URL parameter
    return `https://www.googleapis.com/drive/v3/files/${f.id}?alt=media&access_token=${encodeURIComponent(this.token)}`;
  }
}
