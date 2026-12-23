// End-to-end test: real headless Chrome + serve.py on a tiny fixture series (tests/fixture, 2 short
// episodes). Drives the page over the Chrome DevTools Protocol, no npm packages needed.
// Run: node --experimental-websocket --test tools/player/tests/      (Node 22+: flag not needed)
// Skipped when no Chrome/Chromium is installed. Set CHROME=/path/to/chrome to choose one.
import test from 'node:test';
import assert from 'node:assert/strict';
import { spawn, execFileSync } from 'node:child_process';
import fs from 'node:fs';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const SERVE = path.join(HERE, '..', 'serve.py');
const FIXTURE = path.join(HERE, 'fixture');

function findChrome() {
  for (const c of [process.env.CHROME, 'google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser'].filter(Boolean)) {
    try { return execFileSync('which', [c]).toString().trim() || (fs.existsSync(c) ? c : null); } catch {}
    if (fs.existsSync(c)) return c;
  }
  return null;
}
const freePort = () => new Promise((ok) => { const s = net.createServer().listen(0, () => { const p = s.address().port; s.close(() => ok(p)); }); });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function waitHttp(url, ms = 10000) {
  const end = Date.now() + ms;
  while (Date.now() < end) { try { if ((await fetch(url)).ok) return; } catch {} await sleep(100); }
  throw new Error('server did not start: ' + url);
}

// minimal DevTools Protocol client
class CDP {
  constructor(ws) {
    this.ws = ws; this.id = 0; this.pending = new Map(); this.handlers = {};
    ws.onmessage = (m) => {
      const msg = JSON.parse(m.data);
      if (msg.id && this.pending.has(msg.id)) {
        const { ok, fail } = this.pending.get(msg.id); this.pending.delete(msg.id);
        msg.error ? fail(new Error(msg.error.message)) : ok(msg.result);
      } else if (msg.method) (this.handlers[msg.method] || []).forEach((h) => h(msg.params));
    };
  }
  static async connect(url) {
    const ws = new WebSocket(url);
    await new Promise((ok, fail) => { ws.onopen = ok; ws.onerror = () => fail(new Error('CDP connect failed')); });
    return new CDP(ws);
  }
  send(method, params = {}) {
    const id = ++this.id;
    return new Promise((ok, fail) => { this.pending.set(id, { ok, fail }); this.ws.send(JSON.stringify({ id, method, params })); });
  }
  on(method, fn) { (this.handlers[method] ||= []).push(fn); }
  async eval(expression) {
    const r = await this.send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true, userGesture: true });
    if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
    return r.result.value;
  }
  async waitFor(expression, what, ms = 8000) {
    const end = Date.now() + ms;
    let last;
    while (Date.now() < end) {
      try { last = await this.eval(expression); if (last) return last; } catch (e) { last = e.message; }
      await sleep(100);
    }
    throw new Error(`timed out waiting for ${what} (${expression}) -> ${JSON.stringify(last)}`);
  }
  close() { this.ws.close(); }
}

const chrome = findChrome();
const hasWS = typeof WebSocket !== 'undefined';

test('player end to end (headless Chrome)', { skip: !chrome ? 'no Chrome/Chromium found' : !hasWS ? 'needs WebSocket: node --experimental-websocket' : false, timeout: 90000 }, async (t) => {
  const port = await freePort();
  const python = process.env.PYTHON || 'python3';
  const server = spawn(python, [SERVE, FIXTURE, '--port', String(port)], { stdio: 'ignore' });
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'songngu-e2e-'));
  const browser = spawn(chrome, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profile}`,
    '--no-first-run', '--no-default-browser-check', '--autoplay-policy=no-user-gesture-required', '--mute-audio',
    '--no-sandbox', '--window-size=1280,900', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'], detached: true });
  t.after(async () => {
    server.kill();
    if (browser.exitCode === null) {
      const gone = new Promise((r) => browser.once('exit', r));
      try { process.kill(-browser.pid, 'SIGKILL'); } catch { browser.kill('SIGKILL'); }   // Chrome and its helper processes
      await gone;
    }
    try { fs.rmSync(profile, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 }); } catch {}   // temp dir: best effort
  });

  const debugPort = await new Promise((ok, fail) => {
    let buf = '';
    browser.stderr.on('data', (d) => { buf += d; const m = buf.match(/DevTools listening on ws:\/\/[^:]+:(\d+)\//); if (m) ok(m[1]); });
    browser.on('exit', () => fail(new Error('Chrome exited: ' + buf.slice(-500))));
  });
  const base = `http://127.0.0.1:${port}/`;
  await waitHttp(base + 'media/_list');
  const pages = await (await fetch(`http://127.0.0.1:${debugPort}/json/list`)).json();
  const cdp = await CDP.connect(pages.find((p) => p.type === 'page').webSocketDebuggerUrl);
  t.after(() => cdp.close());

  const errors = [];
  cdp.on('Runtime.exceptionThrown', (p) => errors.push(p.exceptionDetails.exception?.description || p.exceptionDetails.text));
  cdp.on('Runtime.consoleAPICalled', (p) => { if (p.type === 'error') errors.push(p.args.map((a) => a.value ?? a.description).join(' ')); });
  cdp.on('Log.entryAdded', (p) => { if (p.entry.level === 'error') errors.push(`${p.entry.text} ${p.entry.url || ''}`); });
  await cdp.send('Runtime.enable'); await cdp.send('Log.enable'); await cdp.send('Page.enable');

  // fullscreen needs a real user click (not script); retry once if the layout was still settling
  async function clickFullscreen(sel) {
    for (let attempt = 0; attempt < 2; attempt++) {
      await sleep(200);
      const b = await cdp.eval(`(() => { const r = document.querySelector('${sel}').getBoundingClientRect(); return { x: r.x + r.width / 2, y: r.y + r.height / 2 }; })()`);
      for (const type of ['mousePressed', 'mouseReleased']) await cdp.send('Input.dispatchMouseEvent', { type, x: b.x, y: b.y, button: 'left', clickCount: 1 });
      try { return await cdp.waitFor("document.fullscreenElement?.id === 'stage'", 'fullscreen', 2500); } catch (e) { if (attempt) throw e; }
    }
  }

  await cdp.send('Page.navigate', { url: base + '#Demo/0001' });
  await cdp.waitFor("document.title.startsWith('Demo 0001')", 'episode 0001 to open');
  await cdp.waitFor('video.readyState >= 1', 'video metadata');   // the page seeks to the saved position on load

  await t.test('episode list and lines are shown', async () => {
    await cdp.waitFor("document.querySelectorAll('#episodes li[data-ep]').length === 2", 'two episodes');
    assert.equal(await cdp.eval("document.querySelectorAll('#lines li').length"), 4);
    assert.equal(await cdp.eval("document.querySelector('#btn-signin').hidden"), true);
  });

  await t.test('a long line in the list wraps, it does not widen the list', async () => {
    const wide = await cdp.eval(`(() => { const ja = document.querySelector('#lines .ja'), old = ja.innerHTML; ja.textContent = '食べさせられていたらしいんだけどねえ'.repeat(3);
      const li = [...document.querySelectorAll('#lines li')], box = document.querySelector('#tab-lines');
      const r = [box.scrollWidth - box.clientWidth, li[0].querySelector('.fav').getBoundingClientRect().left - li[1].querySelector('.fav').getBoundingClientRect().left]; ja.innerHTML = old; return r; })()`);
    assert.deepEqual(wide, [0, 0]);
  });

  await t.test('bilingual subtitle follows the video time', async () => {
    await cdp.eval("video.pause(); video.currentTime = 3.0; true");
    // text without the furigana (<rt>) that sits inside the Japanese line
    const ja = "(() => { const d = document.querySelector('#sub-ja').cloneNode(true); d.querySelectorAll('rt').forEach((r) => r.remove()); return d.textContent; })()";
    await cdp.waitFor(`${ja} === '宿題を手伝ってよ。'`, 'Japanese line 2');
    assert.match(await cdp.eval("document.querySelector('#sub-ja').innerHTML"), /<ruby>宿題<rt>しゅくだい<\/rt><\/ruby>/);
    assert.equal(await cdp.eval("document.querySelector('#sub-vi').textContent.trim()"), 'Giúp tớ làm bài tập đi.');
  });

  await t.test('a finished line stays dimmed in a short gap and goes after 3 s of silence', async () => {
    const look = "(() => { const s = document.querySelector('#subs'); return [!!document.querySelector('#sub-ja').textContent, s.classList.contains('dim')].join(); })()";
    await cdp.eval("ep.__l = ep.lines; ep.lines = ep.lines.slice(0, 2); ep.lines[1] = { ...ep.lines[1], e: 2.5 }; video.currentTime = 2.4; true");
    await cdp.waitFor(`${look} === 'true,false'`, 'line on screen');
    await cdp.eval('video.currentTime = 4; true');
    await cdp.waitFor(`${look} === 'true,true'`, 'dimmed');
    await cdp.eval('video.currentTime = 6; true');
    await cdp.waitFor(`${look} === 'false,false'`, 'gone');
    await cdp.eval('ep.lines = ep.__l; delete ep.__l; shown = -2; video.currentTime = 3; true');
  });

  await t.test('subtitle shift moves the subtitles and the text track', async () => {
    await cdp.eval("document.querySelector('#off-later').click(); document.querySelector('#off-later').click(); true");
    assert.equal(await cdp.eval("document.querySelector('#off-label').textContent"), 'Phụ đề +1.0s');
    await cdp.waitFor("document.querySelector('#sub-vi').textContent.includes('(Nobita) Doraemon!')", 'line 1 after +1 s');
    assert.equal(await cdp.eval('video.textTracks[0].cues[1].startTime'), 3.2);
    await cdp.eval("document.querySelector('#off-earlier').click(); document.querySelector('#off-earlier').click(); true");
    assert.equal(await cdp.eval("document.querySelector('#off-label').textContent"), 'Phụ đề ±0s');
    await cdp.waitFor("document.querySelector('#sub-vi').textContent.includes('bài tập')", 'line 2 again');
  });

  await t.test('subtitles are also a text track (fullscreen of the video alone, iPhone)', async () => {
    const cues = await cdp.eval('[...video.textTracks[0].cues].map((c) => [c.startTime, c.text])');
    assert.equal(cues.length, 4);
    assert.deepEqual(cues[1], [2.2, '宿題を手伝ってよ。\nGiúp tớ làm bài tập đi.']);
    assert.equal(await cdp.eval('video.textTracks[0].mode'), 'hidden');      // our overlay is used outside fullscreen
    assert.equal(await cdp.eval("video.getAttribute('controlslist')"), 'nofullscreen');
  });

  await t.test('word card shows the Vietnamese meaning and saves to the notebook', async () => {
    await cdp.eval("[...document.querySelectorAll('#subs .w')].find((w) => w.textContent.includes('宿題')).click(); true");
    await cdp.waitFor("!document.querySelector('#popup').hidden", 'word popup');
    assert.equal(await cdp.eval("document.querySelector('#w-meaning').textContent"), 'bài tập về nhà');
    assert.equal(await cdp.eval("[...document.querySelectorAll('#w-pitch i.hi')].map((x) => x.textContent).join('') + '|' + document.querySelectorAll('#w-pitch .fall').length"), 'くだい|0');       // しゅくだい, flat
    await cdp.waitFor("document.querySelectorAll('#w-kanji li').length === 2", 'the two kanji of 宿題');
    assert.match(await cdp.eval("document.querySelector('#w-kanji').textContent"), /宿TÚC .+題ĐỀ /);
    // the same word tapped again before the kanji file has come
    await cdp.eval(`(async () => { const real = window.fetch; kanjiFile = null; document.querySelector('#w-kanji').dataset.of = '';
      window.fetch = (u, ...a) => (String(u).startsWith('kanji.json') ? new Promise((r) => setTimeout(r, 300)) : Promise.resolve()).then(() => real(u, ...a));
      const { lemma, info } = popupCtx; openWord(lemma, info); closePopup(); openWord(lemma, info); window.fetch = real; })(); true`);
    await cdp.waitFor("document.querySelectorAll('#w-kanji li').length === 2 && !document.querySelector('#w-kanji').hidden", 'the kanji after a second tap');
    await cdp.eval("document.querySelector('#w-star').click(); document.querySelector('#w-close').click(); true");
    await cdp.eval("document.querySelector('.tabs button[data-tab=notebook]').click(); true");
    await cdp.waitFor("document.querySelector('#notebook').textContent.includes('宿題')", 'saved word in notebook');
  });

  await t.test('Anki export contains the saved word with meaning and furigana', async () => {
    await cdp.eval('download = (name, text) => { window.__dl = { name, text }; }; document.querySelector("#nb-anki").click(); true');
    const dl = await cdp.waitFor('window.__dl', 'export');
    const rows = dl.text.trim().split('\n');
    assert.equal(rows[0], '#separator:tab');
    const cols = rows[3].split('\t');
    assert.deepEqual(cols.slice(0, 3), ['宿題', 'しゅくだい', 'bài tập về nhà']);
    assert.match(cols[5], /宿題\[しゅくだい\]/);
    assert.equal(cols[6], 'Giúp tớ làm bài tập đi.');
  });

  await t.test('analysis tab explains the line word by word', async () => {
    await cdp.eval("document.querySelector('.tabs button[data-tab=analysis]').click(); true");
    await cdp.waitFor("document.querySelector('#analysis').textContent.includes('giúp đỡ')", 'meaning of 手伝う');
  });

  await t.test('dictation grades a correct kana answer as 100%', async () => {
    await cdp.eval("document.querySelector('[data-mode=dictation]').click(); practiceGoto(1, false); true");
    await cdp.eval(`const i = document.querySelector('#dict-input'); i.value = 'しゅくだいをてつだってよ';
      i.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true })); true`);
    await cdp.waitFor("document.querySelector('#dict-score').textContent.includes('100%')", 'dictation score');
    await cdp.eval("document.querySelector('[data-mode=watch]').click(); true");
  });

  await t.test('editing the #episode in the address bar switches episode', async () => {
    await cdp.eval("location.hash = '#Demo/0002'; true");
    await cdp.waitFor("document.title.startsWith('Demo 0002')", 'episode 0002');
    assert.equal(await cdp.eval("document.querySelectorAll('#lines li').length"), 2);
    assert.equal(await cdp.eval('video.textTracks[0].cues.length'), 2);
  });

  await t.test('video streams from the local server and plays', async () => {
    await cdp.eval('video.muted = true; video.currentTime = 0; video.play(); true');
    await cdp.waitFor('video.currentTime > 0.5', 'playback');
    await cdp.eval('video.pause(); true');
  });

  await t.test('stop after each line: stops once at the end of a line, play goes on into the next', async () => {
    await cdp.eval("settings.autopause = true; applyView(); seekLine(0); true");
    await cdp.waitFor('video.paused && !video.seeking && video.currentTime > 2.3', 'stop after line 1');
    assert.ok(await cdp.eval('video.currentTime < 2.5 && cur === 0'), 'stopped too late');
    await cdp.eval('video.play(); true');                                  // half a second of silence follows
    await cdp.waitFor('cur === 1', 'the next line', 3000);
    await cdp.waitFor('video.paused && video.currentTime > 4.8', 'stop after line 2', 4000);
    await cdp.eval("settings.autopause = false; applyView(); seekLine(0, false); true");
  });

  await t.test('a part of the file that cannot be decoded is jumped over, also backwards and when opened inside it', async () => {
    const r = await cdp.eval(`(async () => { const wait = (f) => new Promise((ok) => { const t0 = Date.now(); (function look() { f() || Date.now() - t0 > 5000 ? ok() : setTimeout(look, 20); })(); });
      const out = {}, base = shift(), from = 3 + base, to = 5.4 + base; ep.skip = [[from, to]]; seekLine(0); const seen = [];
      const note = () => seen.push(video.currentTime); video.addEventListener('timeupdate', note);
      await wait(() => video.currentTime > to + 0.3); video.pause(); video.removeEventListener('timeupdate', note);
      out.inside = seen.filter((x) => x > from && x < to).length; out.toast = document.querySelector('#toast').textContent; out.after = cur;
      video.currentTime = to + 0.1; await wait(() => !video.seeking); prevLine(); video.pause(); out.back = cur;           // line 2 begins in the broken part
      out.start = pastBroken(from + 1) - to; out.error = video.error;
      delete ep.skip; seekLine(0, false); return out; })()`);
    assert.deepEqual([r.inside, r.after, r.back, r.error], [0, 1, 0, null], JSON.stringify(r));
    assert.ok(r.start > 0 && r.start < 0.1 && /nhảy qua \d giây/.test(r.toast), JSON.stringify(r));
  });

  await t.test('a caption of three rows is made smaller, not cut off; the next one has its size again', async () => {
    await cdp.send('Emulation.setDeviceMetricsOverride', { width: 390, height: 844, deviceScaleFactor: 2, mobile: true });
    await sleep(300);
    const r = await cdp.eval(`(() => { const L = ep.lines[1], keep = [L.t, L.vi], q = (s) => document.querySelector(s);
      const size = () => parseFloat(getComputedStyle(q('#sub-ja')).fontSize);
      showLine(0); const normal = size();
      const w = { p: [['なにかいいものないかな', '']], c: '名詞' }; L.t = [w, { br: 1 }, w, { br: 1 }, w]; L.vi = 'Một\\nHai\\nBa'; showLine(1);
      const box = q('#subs').getBoundingClientRect(), a = q('#sub-ja').getBoundingClientRect(), b = q('#sub-vi').getBoundingClientRect();
      const out = { normal, small: size(), fits: a.top >= box.top - 1 && b.bottom <= box.bottom + 1 };
      [L.t, L.vi] = keep; showLine(0); out.again = size(); shown = -2; return out; })()`);
    assert.ok(r.fits && r.small < r.normal, JSON.stringify(r));
    assert.equal(r.again, r.normal);
    await cdp.send('Emulation.clearDeviceMetricsOverride');
  });

  await t.test('phone layout: no sideways scrolling, subtitles visible', async () => {
    await cdp.send('Emulation.setDeviceMetricsOverride', { width: 375, height: 812, deviceScaleFactor: 2, mobile: true });
    await sleep(300);
    assert.ok(await cdp.eval('document.documentElement.scrollWidth <= 375'), 'page wider than the phone');
    assert.ok(await cdp.eval("document.querySelector('#subs').getBoundingClientRect().height > 40"));
    await cdp.send('Emulation.clearDeviceMetricsOverride');
  });

  await t.test('subtitle settings: size, colour, box and outline apply and are kept', async () => {
    const ja = "getComputedStyle(document.querySelector('#sub-ja'))";
    const size0 = await cdp.eval(`parseFloat(${ja}.fontSize)`);
    await cdp.eval(`document.querySelector('#btn-settings').click();
      const r = document.querySelector('#s-size'); r.value = 150; r.dispatchEvent(new Event('input'));
      document.querySelector('#s-ja-color [data-c="#f5c84b"]').click();
      document.querySelector('#s-box [data-v=solid]').click();
      document.querySelector('#s-outline [data-v="1"]').click(); true`);
    assert.ok(Math.abs(await cdp.eval(`parseFloat(${ja}.fontSize)`) - size0 * 1.5) < 1);
    assert.equal(await cdp.eval(`${ja}.color`), 'rgb(245, 200, 75)');
    assert.equal(await cdp.eval(`${ja}.backgroundColor`), 'rgba(4, 10, 20, 0.9)');
    assert.notEqual(await cdp.eval(`${ja}.textShadow`), 'none');
    // the preview in the settings card follows too
    assert.equal(await cdp.eval("getComputedStyle(document.querySelector('#s-preview .ja')).color"), 'rgb(245, 200, 75)');
    const saved = await cdp.eval("JSON.parse(localStorage.getItem('settings'))");
    assert.deepEqual([saved.subScale, saved.jaColor, saved.subBox, saved.subOutline], [150, '#f5c84b', 'solid', true]);
    await cdp.eval("document.querySelector('#s-sub-reset').click(); document.querySelector('#s-close').click(); true");
    assert.equal(await cdp.eval(`${ja}.color`), 'rgb(238, 243, 250)');
    assert.equal(await cdp.eval(`${ja}.backgroundColor`), 'rgba(0, 0, 0, 0)');
  });

  await t.test('fullscreen on an upright phone: subtitles below the picture, not over it', async () => {
    await cdp.send('Emulation.setDeviceMetricsOverride', { width: 390, height: 844, deviceScaleFactor: 2, mobile: true });
    await cdp.eval('video.currentTime = 3.0; true');
    await sleep(300);
    await clickFullscreen('#btn-full-ph');
    await sleep(300);
    const r = await cdp.eval(`(() => { const v = document.querySelector('.video-wrap').getBoundingClientRect(), s = document.querySelector('#subs').getBoundingClientRect();
      return { vBottom: v.bottom, sTop: s.top, sBottom: s.bottom, h: innerHeight, pos: getComputedStyle(document.querySelector('#subs')).position }; })()`);
    assert.equal(r.pos, 'static');
    assert.ok(r.sTop >= r.vBottom - 1, JSON.stringify(r));
    assert.ok(r.sBottom <= r.h, JSON.stringify(r));
    await cdp.eval('document.exitFullscreen()');
    await cdp.send('Emulation.clearDeviceMetricsOverride');
  });

  await t.test('phone held sideways: subtitles over the picture, mini bar toggles and moves them', async () => {
    await cdp.send('Emulation.setDeviceMetricsOverride', { width: 844, height: 390, deviceScaleFactor: 2, mobile: true });
    await cdp.eval('video.pause(); video.currentTime = 3.0; true');
    await sleep(400);
    const box = "(() => { const s = document.querySelector('#subs').getBoundingClientRect(); return { pos: getComputedStyle(document.querySelector('#subs')).position, h: s.height, bottom: s.bottom }; })()";
    const before = await cdp.eval(box);
    assert.equal(before.pos, 'absolute');
    assert.ok(before.h < 390 * 0.35, `subtitles take ${before.h}px of 390`);
    assert.equal(await cdp.eval("getComputedStyle(document.querySelector('#ovl-bar')).display"), 'flex');
    assert.equal(await cdp.eval("getComputedStyle(document.querySelector('#controls')).display"), 'none');
    await cdp.eval("{ const b = document.querySelector('#ovl-bar'); b.querySelector('[data-o=vi]').click(); b.querySelector('[data-o=up]').click(); } true");
    await sleep(200);
    const after = await cdp.eval(box);
    assert.equal(await cdp.eval("getComputedStyle(document.querySelector('#sub-vi')).display"), 'none');
    assert.ok(after.h < before.h, 'only Japanese -> smaller');
    assert.ok(after.bottom < before.bottom - 10, 'moved up');
    await cdp.eval("{ const b = document.querySelector('#ovl-bar'); b.querySelector('[data-o=vi]').click(); b.querySelector('[data-o=down]').click(); } true");
    // paused: the player's seek bar is on screen, subtitles sit higher than while playing
    const gap = () => cdp.eval("innerHeight - document.querySelector('#subs').getBoundingClientRect().bottom");
    await cdp.eval("document.querySelector('#stage').classList.remove('ui'); true");
    await sleep(300);
    const pausedGap = await gap();
    await cdp.eval("document.querySelector('#stage').classList.remove('paused'); true");
    await sleep(300);
    assert.ok(pausedGap > (await gap()) + 40, 'subtitles lifted while paused');
    // the bar folds into one small "Aa" button, remembered
    await cdp.eval("document.querySelector('#ovl-bar [data-o=hide]').click(); true");
    assert.deepEqual(await cdp.eval("[...document.querySelectorAll('#ovl-bar button')].filter((b) => getComputedStyle(b).display !== 'none').map((b) => b.textContent)"), ['Aa']);
    assert.equal(await cdp.eval("JSON.parse(localStorage.getItem('settings')).barCollapsed"), true);
    await cdp.eval("document.querySelector('#ovl-bar [data-o=open]').click(); true");
    assert.ok(await cdp.eval("[...document.querySelectorAll('#ovl-bar button')].filter((b) => getComputedStyle(b).display !== 'none').length") > 5);
    await cdp.send('Emulation.clearDeviceMetricsOverride');
  });

  await t.test('in fullscreen the word card opens inside the fullscreen picture', async () => {
    await cdp.eval('video.pause(); video.currentTime = 3.0; true');
    await sleep(300);
    await clickFullscreen('#btn-full');
    await cdp.waitFor("document.querySelector('#subs .w')", 'a word on screen');
    await cdp.eval("document.querySelector('#subs .w').click(); true");
    await cdp.waitFor("!document.querySelector('#popup').hidden", 'word card');
    assert.equal(await cdp.eval("document.fullscreenElement.contains(document.querySelector('#popup'))"), true);
    await cdp.eval("document.querySelector('#w-close').click(); document.exitFullscreen()");
    await cdp.waitFor("!document.fullscreenElement && document.querySelector('#popup').parentElement === document.body", 'card back in the page');
  });

  const vis = (sel) => cdp.eval(`(() => { const e = document.querySelector('${sel}'); return !!e && e.getClientRects().length > 0; })()`);

  await t.test('Nghĩa mode: meanings under the words and grammar from the chosen level, on every screen', async () => {
    await cdp.eval("openEpisode('Demo', '0002'); true");
    await cdp.waitFor("ep.id === '0002' && loaded === 'Demo/0002' && video.readyState >= 1", 'episode 2');
    const at = async (sec) => { await cdp.eval(`video.pause(); video.currentTime = ${sec}; shown = -2; true`); await sleep(300); };
    const texts = (sel) => cdp.eval(`[...document.querySelectorAll('#subs ${sel}')].map((e) => e.textContent)`);
    assert.equal(await cdp.eval('settings.gramStyle'), 'bubble');       // what a new visitor gets; the labels first:
    await cdp.eval("document.querySelector('#s-gram [data-v=label]').click(); true");
    await cdp.eval("settings.level = 'N4'; saveSettings(); document.querySelector('#btn-gloss').click(); true");
    await cdp.waitFor("document.body.classList.contains('gloss') && document.querySelector('#btn-gloss').classList.contains('on')", 'Nghĩa on');
    await at(3.5);                                           // ドラ焼き食べよう！
    await cdp.waitFor("document.querySelector('#subs .ggm')", 'grammar under the words');
    assert.deepEqual(await texts('.gm'), ['bánh rán Dora']);  // ドラ焼き is one word; 食べる is N5: left clean at N4
    assert.deepEqual(await texts('.ggm'), ['…nhé, định…']);
    await at(1.0);                                           // おなかすいたね。
    assert.deepEqual([await texts('.gm'), await texts('.ggm')], [['đói'], []]);   // 空く N4; お腹, た, ね N5
    await at(3.5);
    assert.ok(await cdp.eval("document.querySelectorAll('#subs .w').length === 2"), 'words still open the word card');
    // tap the grammar label: its explanation
    await cdp.eval("video.play().catch(() => {}); true");
    await sleep(200);
    await cdp.eval("document.querySelector('#subs .ggm').click(); true");
    await cdp.waitFor("!document.querySelector('#gram').hidden", 'grammar card');
    assert.deepEqual(await cdp.eval("[document.querySelector('#g-level').textContent, document.querySelector('#g-short').textContent, !!document.querySelector('#g-vi').textContent, document.querySelector('#popup').hidden]"),
      ['N4', '…nhé, định…', true, true]);
    assert.equal(await cdp.eval('video.paused'), true);
    await cdp.eval("document.querySelector('#g-close').click(); video.pause(); true");
    assert.equal(await cdp.eval("document.querySelector('#gram').hidden"), true);
    // level N5 in ⚙: every word, kept after a reload of the settings
    await cdp.eval("document.querySelector('#s-level [data-v=N5]').click(); true");
    await at(3.5);
    assert.deepEqual(await texts('.gm'), ['bánh rán Dora', 'ăn']);
    assert.equal(await cdp.eval("JSON.parse(localStorage.getItem('settings')).level"), 'N5');
    assert.match(await cdp.eval("document.querySelector('#s-level-hint').textContent"), /mọi từ/);
    await at(1.0);                                           // おなかすいたね。 two N5 patterns, both shown at N5
    assert.deepEqual([await texts('.gm'), await texts('.ggm')], [['bụng', 'đói'], ['đã…', '…nhỉ']]);
    await cdp.eval("document.querySelector('#s-level [data-v=N2]').click(); true");
    await at(1.0);
    assert.deepEqual([await texts('.ggm'), await texts('.gm')], [[], []]);
    await cdp.eval("document.querySelector('#s-level [data-v=N5]').click(); true");
    // fits on a phone, a phone held sideways, a tablet and a computer
    for (const [w, h] of [[375, 812], [844, 390], [820, 1180], [1280, 900]]) {
      await cdp.send('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: 1, mobile: w < 1200 });
      await at(1.0);
      const r = await cdp.eval(`(() => { const s = document.querySelector('#subs'), b = s.getBoundingClientRect();
        const parts = [...s.querySelectorAll('.gt, .ggm')].map((e) => e.getBoundingClientRect());
        return { wide: document.documentElement.scrollWidth - innerWidth, inside: parts.every((p) => p.left >= -1 && p.right <= innerWidth + 1),
          h: b.height, shown: parts.length, gm: [...s.querySelectorAll('.gm')].every((e) => e.getClientRects().length > 0) }; })()`);
      assert.deepEqual([r.wide <= 0, r.inside, r.gm], [true, true, true], `${w}x${h}: ${JSON.stringify(r)}`);
      assert.ok(r.shown >= 4, `${w}x${h}: ${r.shown} parts`);
      assert.ok(r.h < h * 0.5, `${w}x${h}: subtitles take ${r.h}px`);
      // labels longer than their word must not tear the Japanese apart, nor cover each other
      const gap = await cdp.eval(`(() => { const box = (e) => { const g = document.createRange(); g.selectNodeContents(e.querySelector('.w') || e.lastChild); return g.getBoundingClientRect(); };
        let most = 0; for (const p of document.querySelectorAll('#subs .gc')) { const t = [...p.querySelectorAll('.gt')].map(box); for (let k = 1; k < t.length; k++) most = Math.max(most, t[k].left - t[k - 1].right); }
        return most / parseFloat(getComputedStyle(document.querySelector('#sub-ja')).fontSize); })()`);
      assert.ok(gap < 0.35, `${w}x${h}: a hole of ${gap} letters inside a word`);
      const clash = await cdp.eval(`(() => { const l = [...document.querySelectorAll('#subs :is(.gm, .ggm)')].map((e) => e.getBoundingClientRect());
        return l.some((a, i) => l.some((b, j) => i < j && a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 2 && b.top < a.bottom - 2)); })()`);
      assert.equal(clash, false, `${w}x${h}: labels overlap`);
      if (w === 844) assert.ok(await vis('#ovl-bar [data-o=gloss]'), 'Nghĩa in the sideways mini bar');
      else assert.ok(await vis('#btn-gloss'), `${w}x${h}: no Nghĩa button`);
    }
    await cdp.send('Emulation.clearDeviceMetricsOverride');
    await cdp.eval("document.querySelector('#s-level [data-v=N4]').click(); true");
    // bubble style: only the underline, a tap shows the meaning and stops the video, a tap elsewhere goes on
    await cdp.eval("document.querySelector('#s-gram [data-v=bubble]').click(); true");
    for (const [w, h] of [[375, 812], [844, 390], [1280, 900]]) {
      await cdp.send('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: 1, mobile: w < 1200 });
      await at(3.2);
      assert.deepEqual([(await texts('.gg')).length, (await texts('.ggm')).length], [1, 0]);
      await cdp.eval("video.play().catch(() => {}); true");
      await cdp.eval("document.querySelector('#subs .gg .w, #subs .gg').click(); true");
      const b = await cdp.eval(`(() => { const b = document.querySelector('#bubble').getBoundingClientRect(), g = document.querySelector('#subs .gg').getBoundingClientRect();
        return { hidden: document.querySelector('#bubble').hidden, text: document.querySelector('#b-short').textContent, inside: b.left >= 0 && b.right <= innerWidth && b.top >= 0, above: b.bottom <= g.top + 2, paused: video.paused, card: document.querySelector('#popup').hidden }; })()`);
      assert.deepEqual(b, { hidden: false, text: '…nhé, định…', inside: true, above: true, paused: true, card: true }, `${w}x${h}`);
      await cdp.eval("document.querySelector('#sub-vi').dispatchEvent(new PointerEvent('pointerdown', { bubbles: true })); true");
      assert.deepEqual(await cdp.eval("[document.querySelector('#bubble').hidden, video.paused]"), [true, false]);
    }
    await at(3.2);
    await cdp.eval("document.querySelector('#subs .gg').click(); document.querySelector('#b-word').click(); true");
    await cdp.waitFor("!document.querySelector('#popup').hidden && document.querySelector('#bubble').hidden", 'word card from the bubble');
    await cdp.eval("closePopup(); document.querySelector('#s-gram [data-v=label]').click(); true");
    await cdp.send('Emulation.clearDeviceMetricsOverride');
    // off again: the plain line with furigana comes back
    await cdp.eval("document.querySelector('#btn-gloss').click(); true");
    await at(3.5);
    assert.deepEqual([await cdp.eval("document.body.classList.contains('gloss')"), (await texts('.gm')).length, (await texts('.w')).length > 0], [false, 0, true]);
  });

  // ---------- home screen ----------

  await t.test('home: opens without an episode in the address, shows the one in progress first', async () => {
    await cdp.eval("localStorage.setItem('state', JSON.stringify({ progress: { 'Demo/0002': { t: 2, d: 5, max: 2, ts: Date.now() } } })); true");
    await cdp.send('Page.navigate', { url: 'about:blank' });
    await cdp.send('Page.navigate', { url: base });
    await cdp.waitFor("document.querySelector('.hero h1')?.textContent === 'Đi câu cá'", 'hero');
    assert.equal(await cdp.eval("document.querySelector('[data-hero=play]').textContent"), 'Xem tiếp');
    assert.deepEqual([await vis('#home'), await vis('#main'), await vis('#side'), await vis('#empty')], [true, false, false, false]);
    assert.deepEqual(await cdp.eval("[...document.querySelectorAll('.ep-row h2')].map((h) => h.textContent)"), ['Xem tiếp', 'Chọn phim']);
    await cdp.waitFor("document.querySelector('.ep-card img')?.naturalWidth > 0", 'pictures from Demo.thumbs.json');
  });

  await t.test('home: a series, a card opens the details, Play starts the video, Back returns to the series, then home', async () => {
    await cdp.eval("$('#home').scrollTop = 120; true");
    await cdp.waitFor('pageTop.home > 0', 'place on the home screen');
    const left = await cdp.eval('pageTop.home');
    await cdp.eval("document.querySelector('.s-card').click(); true");
    await cdp.waitFor("$('#home').scrollTop === 0 && document.querySelector('.s-page')", 'a series opens at its top');
    await cdp.waitFor("location.hash === '#phim/Demo' && document.querySelectorAll('.s-page .ep-card').length === 2", 'the page of the series');
    assert.match(await cdp.eval("document.querySelector('.s-head').textContent"), /Demo.*2 tập.*Xem tiếp tập 2/s);
    await cdp.eval("document.querySelector('.s-page .ep-card[data-ep=\"0001\"]').click(); true");
    await cdp.waitFor("!document.querySelector('#detail').hidden", 'details');
    assert.deepEqual(await cdp.eval("[...document.querySelectorAll('#d-name span')].map((x) => x.textContent)"), ['Bài tập về nhà', 'Bữa tiệc sinh nhật']);
    await cdp.eval("document.querySelector('#d-play').click(); true");
    await cdp.waitFor("location.hash === '#Demo/0001' && !video.paused && video.currentTime > 0.2", 'playing');
    assert.deepEqual([await vis('#home'), await vis('#main'), await vis('#btn-home')], [false, true, true]);
    await cdp.eval("document.querySelector('#btn-home').click(); true");
    await cdp.waitFor("location.hash === '#phim/Demo' && document.body.classList.contains('view-home') && document.querySelector('.s-page')", 'the series again');
    assert.equal(await cdp.eval('video.paused'), true);
    await cdp.eval('history.forward(); true');          // the browser's own buttons work as well
    await cdp.waitFor("document.body.classList.contains('view-watch') && location.hash === '#Demo/0001'", 'forward');
    await cdp.eval('history.back(); true');
    await cdp.waitFor("document.body.classList.contains('view-home')", 'back');
    await cdp.eval("document.querySelector('[data-shelf=back]').click(); true");
    await cdp.waitFor(`location.hash === '' && document.querySelector('.hero') && $('#home').scrollTop === ${left}`, 'home, where it was left');
  });

  await t.test('leaving while the video still loads: nothing plays behind the home screen', async () => {
    await cdp.eval("watch('Demo', '0002'); go('home'); true");
    await cdp.waitFor("document.body.classList.contains('view-home') && video.readyState >= 1 && video.src.includes('0002')", 'loaded behind');
    await sleep(500);
    assert.equal(await cdp.eval('video.paused'), true);
  });

  await t.test('home: search ignores accents and finds numbers', async () => {
    const find = async (q) => { await cdp.eval(`{ const i = document.querySelector('#search'); i.value = '${q}'; i.dispatchEvent(new Event('input')); } true`);
      return cdp.eval("[...document.querySelectorAll('.found .ep-card')].map((c) => c.dataset.ep)"); };
    assert.deepEqual(await find('bua tiec'), ['0001']);
    assert.deepEqual(await find('2'), ['0002']);
    assert.deepEqual(await find('khong co'), []);
    await find('');
    assert.ok(await vis('.hero'));
  });

  await t.test('several series: each on the shelf, found by name, and to choose from on the learning page', async () => {
    await cdp.eval("thumbSets.Movie = Promise.resolve({}); seriesList.push({ series: 'Movie', name: 'Phim điện ảnh', kind: 'movie', grammar: {}, episodes: [{ id: '0001', name: 'Bữa tiệc', lines: 9, dur: 6000 }] }); renderHome(); true");
    assert.deepEqual(await cdp.eval("[...document.querySelectorAll('.s-card b')].map((x) => x.textContent).filter((x) => !/^\\d+$/.test(x))"), ['Demo', 'Phim điện ảnh']);
    await cdp.eval("document.querySelector('#search').value = 'dien anh'; renderHome(); true");
    assert.equal(await cdp.eval("document.querySelectorAll('.s-card').length"), 1);
    await cdp.eval("document.querySelector('#search').value = ''; go('study'); true");
    await cdp.waitFor("document.querySelectorAll('#study .series-pick button').length === 2", 'choice of series');
    assert.ok(await cdp.eval("document.querySelector('#study .ep-row').getBoundingClientRect().top < innerHeight / 2"), 'the rest of the page follows at once');
    await cdp.eval("seriesList.pop(); go('home'); true");
  });

  await t.test('notebook has its own page', async () => {
    await cdp.eval("document.querySelector('.nav [data-view=notebook]').click(); true");
    assert.equal(await cdp.eval('location.hash'), '#so-tay');
    assert.deepEqual([await vis('#notebook'), await vis('#home'), await vis('#main'), await vis('#lines')], [true, false, false, false]);
    await cdp.eval("document.querySelector('.nav [data-view=home]').click(); true");
    assert.ok(await vis('.hero'));
  });

  await t.test('at the end of a video the next episode is offered and can be refused', async () => {
    await cdp.eval("location.hash = '#Demo/0001'; true");
    await cdp.waitFor("ep?.id === '0001' && video.readyState >= 1 && document.body.classList.contains('view-watch')", 'episode 1');
    await cdp.eval('video.muted = true; video.currentTime = video.duration - 0.3; video.play(); true');
    await cdp.waitFor("!document.querySelector('#nextup').hidden", 'offer');
    assert.equal(await cdp.eval("document.querySelector('#nu-name').textContent"), '2. Đi câu cá');
    await cdp.eval("document.querySelector('#nu-stop').click(); true");
    assert.equal(await cdp.eval("document.querySelector('#nextup').hidden"), true);
    await cdp.eval("video.dispatchEvent(new Event('ended')); document.querySelector('#nu-go').click(); true");
    await cdp.waitFor("ep.id === '0002' && location.hash === '#Demo/0002'", 'next episode');
  });

  await t.test('home fits every screen: phone, phone sideways, tablet both ways', async () => {
    await cdp.eval("location.hash = ''; true");
    await cdp.waitFor("document.body.classList.contains('view-home')", 'home');
    for (const [w, h] of [[360, 740], [390, 844], [844, 390], [768, 1024], [1180, 820], [1920, 1080]]) {
      await cdp.send('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: 1, mobile: w < 1300 });
      await sleep(200);
      const r = await cdp.eval(`(() => { const out = [...document.querySelectorAll('#topbar > *, .hero-in, .hero .btn')].filter((e) => e.getClientRects().length)
        .map((e) => e.getBoundingClientRect()).filter((b) => b.right > innerWidth + 1 || b.left < -1).length;
        const play = document.querySelector('[data-hero=play]').getBoundingClientRect();
        return { page: document.documentElement.scrollWidth, home: document.querySelector('#home').scrollWidth - document.querySelector('#home').clientWidth, out, playBottom: play.bottom, h: innerHeight }; })()`);
      assert.ok(r.page <= w && r.home <= 0 && r.out === 0, `${w}x${h}: ${JSON.stringify(r)}`);
      assert.ok(r.playBottom < r.h, `${w}x${h}: play button below the fold`);
    }
    await cdp.send('Emulation.clearDeviceMetricsOverride');
  });

  await t.test('phone sideways: a back button over the picture leads home', async () => {
    await cdp.eval("location.hash = '#Demo/0001'; true");
    await cdp.waitFor("document.body.classList.contains('view-watch')", 'watch');
    await cdp.send('Emulation.setDeviceMetricsOverride', { width: 844, height: 390, deviceScaleFactor: 1, mobile: true });
    await sleep(200);
    assert.ok(await vis('#ovl-back')); assert.equal(await vis('#topbar'), false);
    await cdp.eval("document.querySelector('#ovl-back').click(); true");
    await cdp.waitFor("document.body.classList.contains('view-home')", 'home');
    assert.ok(await vis('#topbar'));
    await cdp.send('Emulation.clearDeviceMetricsOverride');
  });

  await t.test('Google session over: sign-in covers the page, then the wanted episode opens', async () => {
    await cdp.eval(`Object.assign(drive, { json: (n) => local.json(n), list: () => local.list(), loadState: async () => null, saveState: async () => {}, configured: () => true,
      ready: async () => true, videoURL: async (n) => { if (!drive.signedIn()) throw new Error('signin'); return local.videoURL(n); },
      signIn: async () => { drive.token = 't'; drive.expires = Date.now() + 3600e3; } });
      src = drive; drive.token = null; openEpisode('Demo', '0002'); true`);
    await cdp.waitFor("!document.querySelector('#empty').hidden", 'sign-in screen');
    assert.ok(await vis('#btn-signin'));
    await cdp.eval("document.querySelector('#btn-signin').click(); true");
    await cdp.waitFor("document.querySelector('#empty').hidden && ep.id === '0002' && video.readyState >= 1 && video.src.includes('0002')", 'episode after sign-in');
  });

  await t.test('opened after the Google hour: home and cards from this device; the tap on an episode asks Google and opens it', async () => {
    await cdp.send('Network.enable');
    await cdp.send('Network.setBlockedURLs', { urls: ['*accounts.google.com*', '*googleapis.com/drive*', '*googleapis.com/upload*'] });
    await cdp.eval(`(async () => { const c = await caches.open('songngu-data'), ids = {};
      for (const n of ['Demo.index.json', 'Demo.vocab.json']) { ids[n] = { id: 'id-' + n, size: 1, m: '1' }; await c.put('https://songngu.cache/id-' + n + '?m=1', await fetch('media/' + n)); }
      localStorage.setItem('driveIds', JSON.stringify(ids)); localStorage.setItem('driveUsed', '1'); localStorage.removeItem('driveToken');
      settings.source = 'drive'; saveSettings(); const k = Object.keys(vocab.Demo || await local.json('Demo.vocab.json'))[0];
      state.learn = { [k]: { p: 1, d: dayNo() - 1, f: dayNo() - 2, s: 'Demo', ts: 1 } }; store.set('state', state); })()`);
    await cdp.send('Page.navigate', { url: 'about:blank' });
    await cdp.send('Page.navigate', { url: base });
    await cdp.waitFor("!!document.querySelector('.hero h1')", 'home without signing in');
    assert.deepEqual([await vis('#empty'), await vis('#connect')], [false, true]);
    await cdp.eval("goStudy('/on'); true");
    await cdp.waitFor("page?.kind === 'cards' && document.querySelector('.fc-w b')", 'a card to review');
    await cdp.eval('page.load.then(() => flip())');
    assert.equal(await cdp.eval("document.querySelector('.fc-m').textContent !== '' && document.querySelector('#empty').hidden"), true);       // no sentence here, but no sign-in page over it either
    // the window is closed: the page says so and lets the person go back
    await cdp.eval("drive.signIn = async () => { window.__asked = (window.__asked || 0) + 1; throw new Error('Popup window closed'); }; go('home'); document.querySelector('[data-hero=play]').click(); true");
    await cdp.waitFor("!document.querySelector('#empty').hidden && window.__asked === 1", 'asked in the same tap');
    await cdp.eval("document.querySelector('#empty-later button').click(); true");
    await cdp.waitFor("view === 'home' && document.querySelector('#empty').hidden && !pending", 'back home');
    // Google says yes: newer files are looked for before the episode opens
    await cdp.eval(`Object.assign(drive, { signIn: async () => { drive.token = 't'; drive.expires = Date.now() + 3600e3; }, _list: async () => { window.__listed = 1; return drive._indexes(); },
      json: (n) => local.json(n), loadState: async () => null, saveState: async () => {}, videoURL: async (n) => { if (!drive.signedIn()) throw new Error('signin'); return local.videoURL(n); } });
      document.querySelector('[data-hero=play]').click(); true`);
    await cdp.waitFor("view === 'watch' && ep && video.readyState >= 1 && window.__listed === 1 && document.querySelector('#empty').hidden", 'the episode');
    assert.equal(await vis('#connect'), false);
    // renewed while watching: the episode on screen stays, a file replaced on Drive is read the next time it is opened
    await cdp.eval(`window.__was = ep; drive._list = async () => { for (const e of seriesList[0].episodes) drive.ids[e.sub] = { id: 'n', m: '2' }; return drive._indexes(); }; signIn()`);
    await cdp.waitFor('!epCache.has(epKey()) && ep === __was', 'newer file noticed');
    await cdp.eval('openEpisode(ep.series, ep.id, 1); true');
    await cdp.waitFor("ep !== __was && loaded === epKey() && video.readyState >= 1 && document.querySelectorAll('#lines li').length === ep.lines.length", 'newer file on screen');
    await cdp.eval("['driveIds', 'driveUsed', 'driveToken'].forEach((k) => localStorage.removeItem(k)); caches.delete('songngu-data'); state.learn = {}; store.set('state', state); true");
    for (let i = errors.length; i--;) if (/accounts\.google\.com|BLOCKED/i.test(errors[i])) errors.splice(i, 1);      // blocked by this test
    await cdp.send('Network.setBlockedURLs', { urls: [] });
  });

  await t.test('fixing a Vietnamese line: shown everywhere, synced at once, kept after a reload, undone from the notebook', async () => {
    await cdp.eval(`window.__sent = []; drive.saveState = async (s) => { __sent.push(JSON.parse(JSON.stringify(s))); };
      openEpisode('Demo', '0001'); true`);
    await cdp.waitFor("ep.id === '0001' && loaded === 'Demo/0001' && video.readyState >= 1", 'episode 1');
    for (const [w, h] of [[375, 667], [844, 390], [820, 1180], [1280, 900]]) {
      await cdp.send('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: 1, mobile: w < 1200 });
      await cdp.eval('video.pause(); video.currentTime = 3.0; true');
      await cdp.waitFor("cur === 1 && document.querySelector('#sub-vi').textContent.startsWith('Giúp')", 'line 2');
      const btn = w === 844 ? '#ovl-bar [data-o=edit]' : '#sub-edit';
      assert.ok(await vis(btn), `${w}x${h}: no pencil`);
      await cdp.eval(`document.querySelector('${btn}').click(); true`);
      const r = await cdp.eval(`(() => { const c = document.querySelector('.card.edit'), b = c.getBoundingClientRect(), s = document.querySelector('#e-save').getBoundingClientRect();
        return { text: document.querySelector('#e-text').value, in: b.left >= -1 && b.right <= innerWidth + 1 && b.top >= -1 && b.bottom <= innerHeight + 1, save: s.bottom <= innerHeight, wide: c.scrollWidth - c.clientWidth, font: parseFloat(getComputedStyle(document.querySelector('#e-text')).fontSize) }; })()`);
      assert.deepEqual([r.text, r.in, r.save, r.wide], ['Giúp tớ làm bài tập đi.', true, true, 0], `${w}x${h}: ${JSON.stringify(r)}`);
      assert.ok(r.font >= 16, 'iPhone zooms into smaller fields');
      await cdp.eval("document.querySelector('#e-close').click(); true");
    }
    // typing in two lines, saved together; a tap beside the card must not throw it away
    const type = (v) => `{ const t = document.querySelector('#e-text'); t.value = ${JSON.stringify(v)}; t.dispatchEvent(new Event('input')); }`;
    await cdp.eval(`document.querySelector('#sub-edit').click(); ${type('Làm bài tập giúp tớ với!')} document.querySelector('#e-next').click(); ${type('Chịu cậu luôn.')} document.querySelector('#edit').click(); true`);
    assert.equal(await cdp.eval("document.querySelector('#edit').hidden"), false);
    assert.equal(await cdp.eval("document.querySelector('#e-save').textContent"), 'Lưu 2 câu');
    await cdp.eval("document.querySelector('#e-save').click(); true");
    await cdp.waitFor("document.querySelector('#sub-vi').textContent === 'Làm bài tập giúp tớ với!'", 'new text under the video');
    assert.equal(await cdp.eval("document.querySelectorAll('#lines li')[2].querySelector('.vi').textContent"), 'Chịu cậu luôn.');
    assert.match(await cdp.eval('video.textTracks[0].cues[1].text'), /Làm bài tập giúp tớ với!/);
    await cdp.waitFor("__sent.at(-1)?.edits['Demo/0001/1']?.v === 'Làm bài tập giúp tớ với!'", 'sent to Drive', 3000);
    // undo inside the sheet
    await cdp.eval("document.querySelector('#lines li:nth-child(3) .pen').click(); document.querySelector('#e-reset').click(); document.querySelector('#e-save').click(); true");
    assert.equal(await cdp.eval("document.querySelectorAll('#lines li')[2].querySelector('.vi').textContent"), 'Hết cách thật.');
    // a fix made on another device arrives with the next sync
    await cdp.eval(`drive.loadState = async () => ({ edits: { 'Demo/0001/3': { v: 'Cảm ơn cậu!', o: 'Cảm ơn!', ja: plain(ep.lines[3]), s: 'Demo', ep: '0001', i: 3, at: 6.2, ts: Date.now() } } }); pullState()`);
    assert.equal(await cdp.eval("document.querySelectorAll('#lines li')[3].querySelector('.vi').textContent"), 'Cảm ơn cậu!');
    // kept after a reload (now from the local server)
    await cdp.eval("settings.source = 'local'; saveSettings(); true");
    await cdp.send('Page.navigate', { url: 'about:blank' });
    await cdp.send('Page.navigate', { url: base + '#Demo/0001' });
    await cdp.waitFor("typeof ep !== 'undefined' && ep?.lines[1].vi === 'Làm bài tập giúp tớ với!'", 'fix after reload');
    await cdp.eval("document.querySelector('.tabs button[data-tab=notebook]').click(); document.querySelector('[data-nb=edits]').click(); true");
    assert.equal(await cdp.eval("document.querySelectorAll('#notebook li').length"), 2);
    assert.deepEqual([await vis('#nb-edits'), await vis('#nb-anki')], [true, false]);
    await cdp.eval("document.querySelector('#notebook [data-del=\"Demo/0001/1\"]').click(); true");
    assert.equal(await cdp.eval('ep.lines[1].vi'), 'Giúp tớ làm bài tập đi.');
    await cdp.send('Emulation.clearDeviceMetricsOverride');
  });

  await t.test('practice opened from an episode card starts where the person stopped', async () => {
    await cdp.eval("src = local; state.progress['Demo/0001'] = { t: 4.5, d: 60, max: 5, ts: Date.now() }; openEpisode('Demo', '0002'); true");
    await cdp.waitFor("loaded === 'Demo/0002' && video.readyState >= 1", 'episode 2');
    await cdp.eval("recs.set(0, 'blob:x'); state.progress['Demo/0001'] = { t: 4.5, d: 60, max: 5, ts: Date.now() }; watch('Demo', '0001', { mode: 'shadow' }); true");
    await cdp.waitFor("loaded === 'Demo/0001' && video.readyState >= 1 && pi === 2", 'line 3');
    assert.equal(await cdp.eval('recs.size'), 0);                          // not the voice recorded for episode 2
    await cdp.eval("setMode('watch'); true");
  });

  await t.test('shadowing: the film is silent while the learner speaks, one voice at a time', async () => {
    await cdp.eval(`setMode('shadow'); window.__rec = MediaRecorder; window.MediaRecorder = class { constructor() { this.state = 'inactive'; this.mimeType = 'audio/webm'; } start() { this.state = 'recording'; window.__film = !video.paused; }
      stop() { this.state = 'inactive'; setTimeout(() => { this.ondataavailable({ data: { size: 1 } }); this.onstop(); }); } };
      mic = {}; window.__voices = [];
      mic.getTracks = () => []; video.play(); true`);
    await cdp.waitFor('!video.paused', 'film playing');
    await cdp.eval("document.querySelector('#sh-rec').click(); true");
    await cdp.waitFor("recorder?.state === 'recording'", 'recording');
    assert.equal(await cdp.eval('window.__film'), false);
    await cdp.eval(`stopRecording(); window.Audio = class { constructor() { this.paused = true; __voices.push(this); } async play() { this.paused = false; } pause() { this.paused = true; } }; true`);
    await cdp.waitFor("!document.querySelector('#sh-mine').disabled", 'a recording');
    await cdp.eval("document.querySelector('#sh-mine').click(); document.querySelector('#sh-mine').click(); true");
    assert.deepEqual(await cdp.eval('__voices.map((a) => a.paused)'), [true, false]);
    await cdp.eval("document.querySelector('#sh-model').click(); true");
    assert.deepEqual(await cdp.eval('__voices.map((a) => a.paused)'), [true, true]);
    await cdp.eval("window.MediaRecorder = window.__rec; mic = null; recs.clear(); setMode('watch'); video.pause(); true");
  });

  await t.test('word card opens before the words are loaded; Back on Android closes it, not the episode', async () => {
    await cdp.eval(`window.__cw = window.CloseWatcher; window.CloseWatcher = class { constructor() { window.__w = this; } destroy() { this.gone = true; } };
      window.__v = vocab.Demo; delete vocab.Demo; window.__j = src.json; src.json = (n) => n.includes('vocab') ? new Promise((ok) => { window.__give = () => ok(window.__v); }) : local.json(n);
      video.play().catch(() => {}); openWordAt(1, ep.lines[1].t.findIndex((x) => x.l), null); true`);
    assert.deepEqual(await cdp.eval("[document.querySelector('#popup').hidden, video.paused, document.querySelector('#w-word').textContent !== '']"), [false, true, true]);
    await cdp.eval('__give(); true');
    await cdp.waitFor("document.querySelector('#w-meaning').textContent !== ''", 'its meaning');
    await cdp.eval('__w.onclose(); true');
    await cdp.waitFor("document.querySelector('#popup').hidden && __w.gone && view === 'watch'", 'closed, still watching');
    // typed text is not thrown away by Back
    await cdp.eval("openEdit(1); document.querySelector('#e-text').value = 'abc'; document.querySelector('#e-text').dispatchEvent(new Event('input')); true");
    assert.equal(await cdp.eval("(() => { let kept = false; __w.oncancel({ preventDefault() { kept = true; } }); return kept; })()"), true);
    await cdp.eval("closeEdit(); video.pause(); window.CloseWatcher = window.__cw; src.json = window.__j; true");
  });

  await t.test('a file replaced on Drive: the video is looked up again and goes on at the same spot', async () => {
    await cdp.eval(`src = drive; drive.token = 't'; drive.expires = Date.now() + 3600e3; Object.assign(drive, { json: (n) => local.json(n), loadState: async () => null, saveState: async () => {} });
      window.__asked = 0; drive.videoURL = async (n) => { __asked++; return drive.ids[n] ? 'media/gone.webm' : local.videoURL(n); };
      drive.ids['Demo-0001.webm'] = { id: 'old' }; loaded = null; openEpisode('Demo', '0001', 3); true`);
    await cdp.waitFor("__asked === 2 && video.readyState >= 1 && !video.error && Math.abs(video.currentTime - 3) < 0.5", 'second try');
    // the network drops for longer: the play button loads it again, still at the same spot
    await cdp.eval("retriedAt = Date.now(); video.currentTime = 4; drive.videoURL = async () => 'media/gone.webm'; reloadVideo(false); true");
    await cdp.waitFor('video.error', 'second failure');
    await cdp.eval("drive.videoURL = (n) => local.videoURL(n); document.querySelector('#btn-play').click(); true");
    await cdp.waitFor('!video.error && video.readyState >= 1 && video.currentTime >= 3.9', 'play button tries again');
    await cdp.eval("video.pause(); src = local; true");
    for (let i = errors.length; i--;) if (errors[i].includes('gone.webm')) errors.splice(i, 1);      // the 404 of this test
  });

  await t.test('learn: skim, cards, review, and what it changes under the subtitles', async () => {
    const q = (s) => `document.querySelector('${s}')`, click = (s) => cdp.eval(`${q(s)}.click(); true`);
    await cdp.eval("state.learn = {}; state.words = {}; state.history = {}; settings.level = 'N5'; settings.gloss = true; changed(); src = local; setMode('watch'); openEpisode('Demo', '0001', 3); true");
    await cdp.waitFor("video.readyState >= 1 && view === 'watch'", 'episode');
    // the fixture has two episodes: its words are saved ones, so that they count
    await cdp.eval("for (const l of ep.lines) l.t.forEach((t, ti) => { if (t.l === '宿題|しゅくだい' || t.l === '手伝う|てつだう') put('words', t.l, wordEntry(ep.lines.indexOf(l), ti)); }); go('study'); true");
    await cdp.waitFor("document.querySelector('.st-due')", 'study home');
    assert.equal(await cdp.eval("[getComputedStyle(document.querySelector('#home')).display, getComputedStyle(document.querySelector('#side')).display].join()"), 'none,none');
    await cdp.eval("document.querySelector('#study .ep-card[data-ep=\"0001\"], [data-go=\"/luu\"]').click(); true");
    await cdp.eval("goStudy('/Demo/0001'); true");
    await cdp.waitFor("page?.kind === 'pool' && location.hash === '#hoc/Demo/0001'", 'episode page');
    await cdp.eval("goStudy('/Demo/0001/luot-np'); true");
    await cdp.waitFor("document.querySelectorAll('.tile').length > 0", 'skim page');
    const [first, count] = await cdp.eval("[document.querySelector('.tile').dataset.pick, document.querySelectorAll('.tile').length]");
    await click('.tile');
    assert.match(await cdp.eval(`${q('[data-do=skim-next]')}.textContent`), /1 chưa biết/);
    await click('[data-do=skim-next]');
    assert.deepEqual(await cdp.eval(`[statusOf('${first}'), live('learn').filter(([, e]) => e.k).length, page.kind]`), ['new', count - 1, 'end']);
    await click('[data-do=learn]');
    await cdp.waitFor("page?.kind === 'cards' && page.sent && location.hash.endsWith('/the')", 'cards');
    assert.equal(await cdp.eval('page.total'), 3);
    assert.equal(await cdp.eval(`${q('.fc-m')}.textContent`), '');                          // the answer is not given away
    // turning the card: only the word is said. The scene of the example is there, still, and plays when asked
    await cdp.eval("window.__said = []; window.__say = say; say = (t) => { __said.push(t); return Promise.resolve(true); }; true");
    await click('.st-foot [data-do=flip]');
    assert.deepEqual(await cdp.eval('__said'), await cdp.eval('isGrammar(page.queue[0].k) ? [] : [sayable(page.queue[0].b, page.queue[0].r)]'));
    assert.notEqual(await cdp.eval(`${q('.fc-m')}.textContent`), '');
    await cdp.waitFor("clip.closest('.fc-clip') && clip.readyState >= 2 && Math.abs(clip.currentTime - page.sent.line.s) < 0.3", 'the scene is shown');
    assert.equal(await cdp.eval('clip.paused'), true);
    await click('.row0 [data-do=clip]');
    await cdp.waitFor('!clip.paused && clip.currentTime > page.sent.line.s', 'the example plays');
    await cdp.eval('sayWord(true); true');
    assert.equal(await cdp.eval('clip.paused || isGrammar(page.queue[0].k)'), true);         // never both at once
    const forgot = await cdp.eval('page.queue[0].k');
    await click('[data-do=no]');
    assert.deepEqual(await cdp.eval("[page.queue.at(-1).k, page.queue.length, page.done]"), [forgot, 3, 0]);
    for (let i = 0; i < 3; i++) { await cdp.eval("for (const key of [' ', '2']) document.body.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true })); true"); }
    assert.deepEqual(await cdp.eval('[page.kind, dueKeys().length]'), ['end', 0]);
    // a wrong tap: the last card comes back open, as it was
    const last = await cdp.eval('page.undo.k');
    await click('[data-do=undo]');
    await cdp.waitFor("page.kind === 'cards' && page.open && document.querySelector('[data-do=yes]')", 'the card is back');
    assert.deepEqual(await cdp.eval(`[page.queue.map((x) => x.k).join(), page.done, state.learn['${last}'].p, !!document.querySelector('[data-do=undo]')]`), [last, 2, 0, false]);
    await click('[data-do=yes]');
    assert.deepEqual(await cdp.eval(`[page.kind, page.done, state.learn['${last}'].p]`), ['end', 3, 1]);
    // enough unknown words for a round: the skim says so. Leaving keeps what was tapped, the rest is still to be skimmed
    await cdp.eval("window.__keep = JSON.stringify(state.learn); page = null; startSkim({ base: '/cap/N5', items: Array.from({ length: 30 }, (_, i) => ({ k: 'w' + i, s: 'Demo', b: 'w' + i, m: 'm', r: '', hv: '' })) }, false); true");
    assert.equal(await cdp.eval("!!document.querySelector('.st-head [data-do=learn]')"), false);
    await cdp.eval("document.querySelectorAll('.tile').forEach((x, i) => { if (i < 11) x.click(); }); document.body.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight', bubbles: true })); document.querySelector('.tile').click(); true");
    assert.match(await cdp.eval("document.querySelector('.st-head p').textContent"), /11 từ chưa biết/);
    await click('.st-head [data-do=learn]');
    assert.deepEqual(await cdp.eval("['w0', 'w11', 'w12', 'w13'].map(statusOf)"), ['new', 'known', 'new', 'unseen']);
    await cdp.eval("state.learn = JSON.parse(window.__keep); changed(); say = window.__say; true");
    await cdp.eval("for (const [k, e] of live('learn')) if (e.p) state.learn[k].d = dayNo(); changed(); true");
    assert.equal(await cdp.eval(`${q('#due')}.textContent`), '3');
    await cdp.eval("goStudy('/on'); true");
    await cdp.waitFor("page?.kind === 'cards' && page.review && page.total === 3", 'review');
    // back on the video: what is being learned is marked, "Đã thuộc" takes the meaning away
    await cdp.eval("watch('Demo', '0001', { t: 3 }); true");
    await cdp.waitFor("document.querySelectorAll('#sub-ja .lrn').length === 2", 'marked words');
    await cdp.eval("video.pause(); video.currentTime = 3; document.querySelector('#sub-ja .w').click(); true");
    await click('#w-known'); await cdp.eval('closePopup(); true');
    await cdp.waitFor("document.querySelectorAll('#sub-ja .lrn').length === 1", 'no meaning for a known word');
    // without the words there is nothing right to show or to grade: a message and a way to try again
    await cdp.eval("state.learn = { '宿題|しゅくだい': { p: 1, d: dayNo(), s: 'Demo', ep: '0001', i: 0, ts: 1 }, 'x|x': { p: 1, d: 0, s: 'Gone', ts: 1 } }; changed(); true");
    assert.equal(await cdp.eval('dueKeys().length'), 1);
    await cdp.eval("window.__v = vocab.Demo; window.__j = src.json; delete vocab.Demo; src.json = () => Promise.reject(new Error('Failed to fetch')); goStudy('/on'); true");
    await cdp.waitFor("document.querySelector('#study [data-do=retry]')", 'retry button');
    assert.equal(await cdp.eval("document.querySelectorAll('.fc').length"), 0);
    await cdp.eval("src.json = window.__j; true");
    await click('[data-do=retry]');
    await cdp.waitFor("page?.kind === 'cards' && page.queue.length === 1 && page.queue[0].m", 'cards after a retry');
    for (let i = errors.length; i--;) if (errors[i].includes('at src.json (<anonymous>')) errors.splice(i, 1);      // the failure made above
    await cdp.eval("state.learn = {}; state.words = {}; changed(); renderNotebook(); true");
  });

  await t.test('no network: said in plain words', async () => {
    await cdp.eval("{ const e = console.error; console.error = () => {}; handleError(new TypeError('Failed to fetch')); console.error = e; } true");
    assert.match(await cdp.eval("document.querySelector('#toast').textContent"), /^Mất mạng/);
  });

  await t.test('picking another episode while one is loading: the last one picked wins', async () => {
    await cdp.eval(`{ epCache.clear(); const j = src.json.bind(src);
      src.json = async (n) => { if (n.includes('0001.sub')) await new Promise((r) => setTimeout(r, 700)); return j(n); };
      openEpisode('Demo', '0001'); openEpisode('Demo', '0002'); } true`);
    await sleep(1500);
    assert.deepEqual(await cdp.eval("[ep.id, loaded, video.src.includes('0002'), location.hash, document.querySelector('#stage').classList.contains('loading')]"),
      ['0002', 'Demo/0002', true, '#Demo/0002', false]);
    await cdp.eval('delete src.json; true');
  });

  await t.test('no errors in the console', () => {
    assert.deepEqual(errors, []);
  });
});
