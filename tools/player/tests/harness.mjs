// Loads the player's browser scripts (plain <script> files, no modules) into a Node vm context
// with a do-nothing DOM, so their functions and classes can be unit-tested without a browser.
import fs from 'node:fs';
import vm from 'node:vm';

const WEB = new URL('../web/', import.meta.url);
export const FIXTURE = new URL('./fixture/', import.meta.url);
export const readFixture = (name) => JSON.parse(fs.readFileSync(new URL(name, FIXTURE), 'utf8'));

// Any property read gives another stub, any call returns a stub, iteration yields nothing.
// Values that the code assigns are remembered, so `el.textContent = 'x'` can be read back.
export function stub() {
  const vals = new Map();
  return new Proxy(function () {}, {
    get(_, k) {
      if (vals.has(k)) return vals.get(k);
      if (k === Symbol.iterator) return function* () {};
      if (k === Symbol.toPrimitive) return () => '';
      if (k === 'then') return undefined;               // not a promise
      const s = stub(); vals.set(k, s); return s;
    },
    set(_, k, v) { vals.set(k, v); return true; },
    apply() { return stub(); },
    construct() { return stub(); },
  });
}

class MemoryStorage {
  #m = new Map();
  getItem(k) { return this.#m.has(k) ? this.#m.get(k) : null; }
  setItem(k, v) { this.#m.set(k, String(v)); }
  removeItem(k) { this.#m.delete(k); }
  clear() { this.#m.clear(); }
}

// Cache Storage stand-in (caches.open / match / put / keys / delete), keyed by URL
export class MemoryCaches {
  stores = new Map();
  async open(name) {
    if (!this.stores.has(name)) {
      const m = new Map();
      const key = (r) => (typeof r === 'string' ? r : r.url);
      this.stores.set(name, {
        match: async (r, o = {}) => {
          const k = key(r); if (m.has(k)) return m.get(k).clone();
          if (o.ignoreSearch) for (const [kk, v] of m) if (kk.split('?')[0] === k.split('?')[0]) return v.clone();
          return undefined;
        },
        put: async (r, res) => { m.set(key(r), res); },
        keys: async () => [...m.keys()].map((url) => ({ url })),
        delete: async (r) => m.delete(key(r)),
        _map: m,
      });
    }
    return this.stores.get(name);
  }
}

// scripts: file names in web/, loaded in order like index.html does.
// Returns { ctx, ev } where ev(code) evaluates in the page's global scope (sees top-level let/const/class).
export function loadPage(scripts, { location = 'http://localhost:8765/', fetch = globalThis.fetch, navigator = {}, caches } = {}) {
  const loc = new URL(location);
  const ctx = vm.createContext({
    console, URL, URLSearchParams, Response, Headers, Blob, FormData, TextEncoder, TextDecoder,
    Uint8Array, Uint16Array, Map, Set, Promise, JSON, Math, Date, Error,
    fetch, navigator, caches,
    location: { href: loc.href, protocol: loc.protocol, hostname: loc.hostname, origin: loc.origin, hash: '', reload() {} },
    history: { replaceState() {} },
    document: stub(),
    localStorage: new MemoryStorage(),
    sessionStorage: new MemoryStorage(),
    setTimeout: () => 0, clearTimeout: () => {}, setInterval: () => 0, clearInterval: () => {},
    requestAnimationFrame: () => 0, cancelAnimationFrame: () => {},
    addEventListener() {}, removeEventListener() {},
  });
  ctx.window = ctx; ctx.self = ctx;
  for (const s of scripts) vm.runInContext(fs.readFileSync(new URL(s, WEB), 'utf8'), ctx, { filename: s });
  return { ctx, ev: (code) => vm.runInContext(code, ctx) };
}

// The service worker runs in its own global scope: capture its fetch listener.
export function loadServiceWorker({ origin = 'https://example.github.io', fetch, caches = new MemoryCaches() }) {
  const listeners = {};
  const ctx = vm.createContext({
    console, URL, Response, Headers, fetch, caches,
    self: { location: { origin }, addEventListener: (t, fn) => (listeners[t] = fn), skipWaiting() {}, clients: { claim() {} } },
  });
  vm.runInContext(fs.readFileSync(new URL('sw.js', WEB), 'utf8'), ctx, { filename: 'sw.js' });
  return { listeners, ev: (code) => vm.runInContext(code, ctx) };
}

// fetch mock: handler(url: URL, init) -> {status, body, headers} | Response. Records calls.
export function mockFetch(handler) {
  const calls = [];
  const fn = async (input, init = {}) => {
    const url = new URL(typeof input === 'string' ? input : input.url ?? String(input));
    calls.push({ url, init });
    const r = await handler(url, init);
    if (r instanceof Response) return r;
    const body = typeof r.body === 'string' || r.body == null ? r.body : JSON.stringify(r.body);
    return new Response(body ?? null, { status: r.status ?? 200, headers: r.headers });
  };
  fn.calls = calls;
  return fn;
}
