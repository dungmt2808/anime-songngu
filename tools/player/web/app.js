// Song Ngữ player — core: playback, subtitles, analysis, word popup, notebook, sync.
// practice.js adds the dictation and shadowing modes on top of this.
const $ = (s) => document.querySelector(s);
const $$ = (s) => [...document.querySelectorAll(s)];
const video = $('#video');

const POS_VI = {
  名詞: 'Danh từ', 動詞: 'Động từ', 形容詞: 'Tính từ đuôi i', 形状詞: 'Tính từ đuôi na', 副詞: 'Phó từ',
  助詞: 'Trợ từ', 助動詞: 'Trợ động từ', 代名詞: 'Đại từ', 感動詞: 'Thán từ', 接尾辞: 'Hậu tố',
  接頭辞: 'Tiền tố', 連体詞: 'Liên thể từ', 接続詞: 'Liên từ',
};
const FORM_VI = {
  連用形: 'dạng liên dụng (nối ます / て / た)', 未然形: 'dạng ない (phủ định, bị động)', 終止形: 'dạng từ điển',
  連体形: 'dạng bổ nghĩa cho danh từ', 仮定形: 'dạng điều kiện (ば)', 命令形: 'dạng mệnh lệnh',
  意志推量形: 'dạng ý chí (う / よう)', 語幹: 'gốc từ',
};
const CONTENT_POS = new Set(['名詞', '動詞', '形容詞', '形状詞', '副詞', '連体詞', '接続詞', '感動詞', '代名詞']);
const FUNCTION_POS = new Set(['助詞', '助動詞', '接尾辞', '接頭辞']);

// ---------- persistent state (localStorage, synced to Drive app-data when signed in) ----------
const store = {
  get(k, d) { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch { return d; } },
  set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { console.warn('storage', e); } },   // full: keep going
};
// subtitle look (⚙ → Phụ đề). Sizes are % of the screen's own base size (smaller on phones).
// subPos: height above the bottom of the picture, in %, when subtitles sit over the video (sideways / fullscreen)
// subBox: 'auto' = a dark backing only over the picture, 'off', 'soft', 'solid'
const SUB_DEFAULTS = { subScale: 100, viScale: 100, jaColor: '#eef3fa', viColor: '#c9d6e8', subBox: 'auto', subOutline: false, subPos: 10, barCollapsed: false };
const JA_COLORS = ['#eef3fa', '#f5c84b', '#8cc8f5', '#ffb4c2', '#a8e6a1'];
const VI_COLORS = ['#c9d6e8', '#eef3fa', '#f5c84b', '#8cc8f5', '#a8e6a1'];
const settings = Object.assign({ ja: true, furi: true, vi: true, gloss: false, level: 'N4', gramStyle: 'bubble', cardSound: 'word', autopause: false, rate: 1, source: null,
  pausePopup: true, mode: 'watch', nb: 'words', ...SUB_DEFAULTS }, store.get('settings', {}));
delete settings.gram;            // the first version of gramStyle: saved as 'label' on every start, so it says nothing about the person's choice
if (settings.subBox === 'none') settings.subBox = 'auto';          // the first default: saved on every start, so nobody chose it
if (settings.cardSound === 'both') settings.cardSound = 'word';       // was: the word, then the sentence
const saveSettings = () => store.set('settings', settings);

// Every entry carries ts (last change). Deleting keeps {del: 1, ts} so the deletion syncs too.
const COLLECTIONS = ['words', 'history', 'lines', 'shifts', 'progress', 'edits', 'learn'];     // edits: see edits.js, learn: see learn.js
let state = Object.assign(Object.fromEntries(COLLECTIONS.map((c) => [c, {}])), store.get('state', {}));
const live = (coll) => Object.entries(state[coll]).filter(([, v]) => !v.del);
function put(coll, k, v) { state[coll][k] = { ...v, ts: Date.now() }; changed(); }
function del(coll, k) { state[coll][k] = { del: 1, ts: Date.now() }; changed(); }
function merge(a, b) {
  const out = {};
  // every key found, not only the known ones: an older open page must not drop what a newer one added
  for (const c of new Set([...COLLECTIONS, ...Object.keys(a || {}), ...Object.keys(b || {})])) {
    out[c] = { ...(a?.[c] || {}) };
    for (const [k, v] of Object.entries(b?.[c] || {})) if (!out[c][k] || (v.ts || 0) > (out[c][k].ts || 0)) out[c][k] = v;
  }
  return out;
}
// what the learner knows (learn.js). A day starts at 4 in the morning: late at night is still today.
const dayNo = (t = Date.now()) => Math.floor((t - new Date(t).getTimezoneOffset() * 6e4 - 4 * 36e5) / 864e5);
const learnEntry = (k) => { const e = state.learn[k]; return e && !e.del ? e : null; };
const isKnown = (k) => !!learnEntry(k)?.k;
const isLearning = (k) => learnEntry(k)?.p != null;
// a card whose series or pattern is no longer there cannot be asked, so it is not counted either
const canAsk = (k, e) => { const S = seriesList.find((x) => x.series === e.s); return !seriesList.length || (!!S && (!k.startsWith('g:') || !!S.grammar?.[k.slice(2)])); };
const dueKeys = () => live('learn').filter(([k, e]) => e.p != null && e.d <= dayNo() && canAsk(k, e)).sort((a, b) => a[1].d - b[1].d || a[1].ts - b[1].ts).map(([k]) => k);
function setLearn(pairs) { for (const [k, v] of pairs) state.learn[k] = { ...v, ts: Date.now() }; changed(); }
const showDue = () => { $('#due').textContent = dueKeys().length || ''; };
let syncTimer = null, dirty = false, pushing = false;
function changed() {
  store.set('state', state); showDue();
  dirty = true;
  clearTimeout(syncTimer);
  syncTimer = setTimeout(pushState, 4000);
}
function adopt(merged) { state = merged; store.set('state', state); refreshEdits(); showDue(); }
// read, merge, then write: a tablet left open must not overwrite what the phone saved meanwhile
async function pushState() {
  if (!dirty || pushing || src?.kind !== 'drive' || !drive.signedIn()) return;
  pushing = true;
  try {
    const remote = await drive.loadState();
    adopt(merge(state, remote));
    dirty = false;
    await drive.saveState(state);
    if (dirty) { clearTimeout(syncTimer); syncTimer = setTimeout(pushState, 4000); }      // changed while saving
  } catch (e) { dirty = true; syncError(e); } finally { pushing = false; }
}
async function pullState() {
  if (!drive.signedIn()) return;
  try {
    const remote = await drive.loadState();
    const merged = merge(state, remote);
    const differs = JSON.stringify(merged) !== JSON.stringify(remote);
    adopt(merged);
    if (differs) { dirty = true; pushState(); }
    renderNotebook(); applyShiftLabel();
    if (seriesList.length) { renderSeries(); if (view === 'home') renderHome(); if (view === 'study') refreshStudy(); }
  } catch (e) { syncError(e); }
}
function syncError(e) {
  console.warn('sync', e);
  if (/403/.test(e.message)) toast('Chưa đồng bộ được. Thử đăng xuất rồi đăng nhập lại.', 7000);
}
document.addEventListener('visibilitychange', () => {
  if (document.hidden) { saveProgress(true); pushState(); } else pullState();
});

// ---------- runtime state ----------
let src = null;                 // LocalSource | DriveSource
let seriesList = [];            // [{series, episodes, grammar, file}]
let series = null;              // series index being browsed
let ep = null;                  // current episode {series, id, video, lines, hasVi}
let loaded = null;              // 'series/id' whose video is in the player (ep is set a moment earlier)
let cur = -1;                   // highlighted line
let lastT = null;               // autopause: video time of the frame before, null after a jump
let segment = null;             // {end, cb}: stop playback at `end` (used by practice modes)
let vocab = {};                 // series -> vocab json
let view = 'home';              // home | study | notebook | watch (what the page shows, see route())
let pending = null;             // episode asked for while the Google session was over: opened after sign-in
const epCache = new Map();
const key = (s, id) => `${s}/${id}`;
const epKey = () => key(ep.series, ep.id);
const shift = () => (ep && state.shifts[epKey()]?.v) || 0;      // seconds; negative = subtitles earlier
const grammarDefs = (name = ep?.series) => seriesList.find((s) => s.series === name)?.grammar || {};

// in fullscreen only the fullscreen element is drawn: overlays must live inside it
function showLayer(id) {
  const el = document.getElementById(id), host = document.fullscreenElement || document.body;
  if (el.parentElement !== host) host.appendChild(el);
  if (el.hidden && CLOSE[id]) catchBack(el, CLOSE[id]);
  el.hidden = false;
}
// Android's Back closes the card on top; without this it leaves the episode behind the card
const CLOSE = { popup: () => closePopup(), edit: () => closeEdit(), gram: () => closeGrammar(), detail: () => closeDetail(), settings: () => { $('#settings').hidden = true; } };
function catchBack(el, close) {
  if (!('CloseWatcher' in window)) return;
  const w = new CloseWatcher();
  w.oncancel = (e) => { if (el.id === 'edit' && edChanged().length) { e.preventDefault(); toast('Bấm Lưu, hoặc ✕ để bỏ chữ vừa gõ.'); } };
  w.onclose = () => { if (!el.hidden) close(); };
  new MutationObserver((_, o) => { if (el.hidden) { o.disconnect(); w.destroy(); } }).observe(el, { attributes: true, attributeFilter: ['hidden'] });
}
function toast(msg, ms = 3500) {
  const t = $('#toast'); t.textContent = msg; showLayer('toast');
  clearTimeout(toast.h); toast.h = setTimeout(() => (t.hidden = true), ms);
}
function esc(s) { return String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c])); }
function fmt(t) { const m = Math.floor(t / 60); return `${m}:${String(Math.floor(t % 60)).padStart(2, '0')}`; }
const surf = (tok) => tok.p.map((p) => p[0]).join('');
const plain = (line, sep = ' ') => line.t.map((t) => (t.br ? sep : t.sp ? '' : surf(t))).join('').trim();
const hanViet = (hv) => String(hv || '').toLocaleUpperCase('vi');          // miễn cưỡng -> MIỄN CƯỠNG, the way kanji books write it
// the melody of a word: a line over the high morae, a step down where the voice falls. n = the last high mora, 0 = no fall
const moras = (kana) => kana.match(/[^ゃゅょぁぃぅぇぉゎャュョァィゥェォヮ][ゃゅょぁぃぅぇぉゎャュョァィゥェォヮ]?/g) || [];
function pitchHtml(kana, n) {
  const m = moras(kana);
  if (!m.length || n > m.length) return '';
  const high = (i) => (n === 1 ? i === 0 : i > 0 && (!n || i < n));
  const say = !n ? (m.length > 1 ? 'lên rồi giữ giọng, không xuống' : 'giọng thấp, từ đi sau lên cao') : n === m.length ? 'xuống giọng ở từ đi sau' : `xuống giọng sau ${m[n - 1]}`;
  return `<span class="pitch" lang="ja">${m.map((x, i) => `<i class="${high(i) ? 'hi' : ''}${i === n - 1 ? ' fall' : ''}">${esc(x)}</i>`).join('')}</span> <small>${say}</small>`;
}
const hasKanji = (s) => /[㐀-鿿々]/.test(s);
const formVi = (f) => (f ? FORM_VI[f.split('-')[0]] || '' : '');

// TV captions break a row after some fifteen letters, in the middle of a sentence too. Such a break becomes a space
// and the screen decides where to cut; a row that ends a sentence, or is followed by another speaker, stays a row.
const ROW_ENDS = /[。｡.！!？?…‥~～〜♪♬」』）)》〉]"?\s*$/;
function joinRows(line) {
  line.t.forEach((t, i) => {
    if (!t.br || !i || !line.t[i + 1] || line.t[i + 1].sp || line.t[i - 1].sp || ROW_ENDS.test(surf(line.t[i - 1]))) return;
    line.t[i] = { p: [[' ', '']], c: '空白' };           // same place in the list: grammar spans count tokens
  });
  line.vi = joinVi(line.vi);
}
const joinVi = (s) => (s || '').split('\n').reduce((a, r) => a + (ROW_ENDS.test(a) || /^\s*[(（–—-]/.test(r) ? '\n' : ' ') + r.trim());

// ---------- rendering a line ----------
function lineHTML(line, li, words = true) {
  let out = '';
  line.t.forEach((tok, ti) => {
    if (tok.br) { out += '<br>'; return; }
    const inner = tok.p.map(([txt, rb]) => (rb ? `<ruby>${esc(txt)}<rt>${esc(rb)}</rt></ruby>` : esc(txt))).join('');
    if (tok.sp) out += `<span class="sp">${inner}</span>`;
    else if (words && tok.l) out += `<span class="w" data-l="${li}" data-t="${ti}">${inner}</span>`;
    else out += inner;
  });
  return out;
}
// Anki furigana syntax: " 宿題[しゅくだい]なら". `mark` = token index to wrap in <b>.
function ankiFuri(line, mark = -1) {
  return line.t.map((t, ti) => {
    if (t.br) return ' ';
    if (t.sp) return '';
    const s = t.p.map(([txt, rb]) => (rb ? ` ${txt}[${rb}]` : txt)).join('');
    return ti === mark ? `<b>${s}</b>` : s;
  }).join('').trim();
}
function htmlMark(line, mark) {
  return line.t.map((t, ti) => (t.br ? ' ' : t.sp ? '' : ti === mark ? `<b>${esc(surf(t))}</b>` : esc(surf(t)))).join('').trim();
}

function applyView() {
  const b = document.body;
  b.classList.toggle('noja', !settings.ja);
  b.classList.toggle('nofuri', !settings.furi);
  b.classList.toggle('novi', !settings.vi);
  b.classList.toggle('gloss', settings.gloss);
  $('#btn-gloss').classList.toggle('on', settings.gloss);
  $('#btn-ja').classList.toggle('on', settings.ja);
  $('#btn-furi').classList.toggle('on', settings.furi);
  $('#btn-vi').classList.toggle('on', settings.vi);
  $('#btn-autopause').classList.toggle('on', settings.autopause);
  $('#sel-rate').value = String(settings.rate);
  video.playbackRate = settings.rate;
  const root = document.documentElement.style;
  root.setProperty('--sub-scale', settings.subScale / 100);
  root.setProperty('--vi-scale', settings.viScale / 100);
  root.setProperty('--sub-ja-color', settings.jaColor);
  root.setProperty('--sub-vi-color', settings.viColor);
  root.setProperty('--sub-pos', settings.subPos);
  for (const k of ['ja', 'furi', 'gloss', 'vi']) $(`#ovl-bar [data-o=${k}]`).classList.toggle('on', settings[k]);
  $('#ovl-bar').classList.toggle('collapsed', !!settings.barCollapsed);
  b.classList.toggle('box-auto', settings.subBox === 'auto');
  b.classList.toggle('box-soft', settings.subBox === 'soft');
  b.classList.toggle('box-solid', settings.subBox === 'solid');
  b.classList.toggle('sub-outline', !!settings.subOutline);
  placeLabels(); fitSubs();      // the letters may have another size now
  buildTrack();
}

// Subtitles as a real text track too. Our own overlay (#subs) only covers fullscreen of the whole
// stage (⛶ button). When the <video> alone goes fullscreen — the player's own button in some
// browsers, or the native player on iPhone — only a text track can show on top of the picture.
let track = null;
const videoAloneFullscreen = () => document.fullscreenElement === video || !!video.webkitDisplayingFullscreen;
function trackText(line) {
  const parts = [];
  if (settings.ja) parts.push(plain(line, '\n'));
  if (settings.vi && line.vi) parts.push(line.vi);
  return parts.join('\n');
}
function buildTrack() {
  if (!ep || typeof VTTCue === 'undefined' || !video.addTextTrack) return;
  if (!track) track = video.addTextTrack('subtitles', 'Song ngữ', 'ja');
  for (const c of [...(track.cues || [])]) track.removeCue(c);
  ep.lines.forEach((line, i) => {
    const text = trackText(line);
    if (text) track.addCue(new VTTCue(Math.max(0, vStart(i)), Math.max(0, vEnd(i)), text));
  });
  syncTrackMode();
}
function syncTrackMode() { if (track) track.mode = videoAloneFullscreen() ? 'showing' : 'hidden'; }
document.addEventListener('fullscreenchange', syncTrackMode);
video.addEventListener('webkitbeginfullscreen', () => { if (track) track.mode = 'showing'; });
video.addEventListener('webkitendfullscreen', () => { if (track) track.mode = 'hidden'; });
// double-click on the picture = our fullscreen (with subtitles), not the browser's video-only one
video.addEventListener('dblclick', (e) => { e.preventDefault(); $('#btn-full').click(); });
function applyShiftLabel() {
  const v = shift();
  const l = $('#off-label');
  l.innerHTML = `<span class="lg">Phụ đề </span>${v ? `${v > 0 ? '+' : '−'}${Math.abs(v).toFixed(1)}s` : '±0s'}`;
  l.classList.toggle('set', !!v);
  buildTrack();
}

function renderLines() {
  const saved = favKeys();
  $('#lines').innerHTML = ep.lines.map((l, i) => `<li data-i="${i}" class="${l.ek ? 'edited' : ''}">
      <span class="t">${fmt(l.s)}</span>
      <div><div class="ja" lang="ja">${lineHTML(l, i)}</div><div class="vi">${esc(l.vi)}</div></div>
      <div class="acts"><button class="fav ${saved.has(i) ? 'on' : ''}" data-fav="${i}" title="Lưu câu vào sổ tay"><svg><use href="#i-heart${saved.has(i) ? '-f' : ''}"/></svg></button>
        <button class="pen" data-edit="${i}" title="Sửa tiếng Việt"><svg><use href="#i-pen"/></svg></button></div>
    </li>`).join('');
}

function showLine(i, dim = false) {
  const l = ep?.lines[i];
  closeBubble(false);                                          // it points at words that are going away
  $('#sub-ja').innerHTML = !l ? '' : settings.gloss ? glossHTML(l, i) : lineHTML(l, i);
  $('#sub-vi').textContent = l?.vi || '';
  $('#subs').classList.toggle('dim', dim);
  if (l && settings.gloss) placeLabels();
  fitSubs();
}
// The panel under the video keeps its height. A caption of three rows, or big letters on a phone, would be cut off
// there: that caption gets smaller letters.
function fitSubs() {
  const box = $('#subs'), ja = $('#sub-ja'), vi = $('#sub-vi'), cs = getComputedStyle(box);
  box.style.removeProperty('--fit');
  if (!box.clientHeight) return;
  const room = box.clientHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom) - (parseFloat(cs.rowGap) || 0);
  for (let f = 95; f >= 50 && ja.offsetHeight + vi.offsetHeight > room + 1; f -= 5) box.style.setProperty('--fit', f / 100);
}
window.addEventListener('resize', fitSubs);

let userScrolledAt = 0;
['wheel', 'touchmove'].forEach((ev) => $('#tab-lines').addEventListener(ev, () => (userScrolledAt = Date.now()), { passive: true }));

function setCurrent(i, force) {
  if (i === cur && !force) return;
  $('#lines li.cur')?.classList.remove('cur');
  cur = i;
  const li = $('#lines').children[i];
  if (li) {
    li.classList.add('cur');
    if (Date.now() - userScrolledAt > 4000) li.scrollIntoView({ block: 'center', behavior: force ? 'auto' : 'smooth' });
  }
  if ($('#tab-analysis').classList.contains('active')) renderAnalysis();
}

// line at video time t: the last line that started before t (subtitle time = video time - shift)
function lineAt(t) {
  if (!ep) return -1;
  const L = ep.lines, x = t - shift() + 0.05;
  let lo = 0, hi = L.length - 1, ans = -1;
  while (lo <= hi) { const m = (lo + hi) >> 1; if (L[m].s <= x) { ans = m; lo = m + 1; } else hi = m - 1; }
  return ans;
}
const vStart = (i) => ep.lines[i].s + shift();
const vEnd = (i) => ep.lines[i].e + shift();

// autopause: a line is over just before its end, or before the next one starts
const stopAt = (i) => Math.min(vEnd(i), i + 1 < ep.lines.length ? vStart(i + 1) : Infinity) - 0.08;
// the line whose end was passed between two frames, -1 = none. Playing on after the stop passes no end, so it does not stop again
function lineEnded(from, to) {
  if (from === null || to - from > 1.5) return -1;            // a long step: the page was in the background
  for (let i = lineAt(to); i >= 0 && stopAt(i) > from; i--) if (stopAt(i) <= to) return i;
  return -1;
}

// ---------- broken parts of the file ----------
// ep.skip: [[from, to]] seconds that cannot be decoded (find_broken.py). Chrome stops there for good, so they are jumped over,
// a little before: sound and picture are decoded ahead of what is seen.
const pastBroken = (t, skip = ep?.skip) => { for (const [a, b] of skip || []) if (t > a - 0.7 && t < b) return b + 0.02; return t; };
function jumpBroken() {
  const t = video.currentTime, to = ep && loaded === epKey() ? pastBroken(t) : t;
  if (to === t || video.error) return t;
  video.currentTime = to;
  toast(`Video gốc hỏng ở đoạn này, nhảy qua ${Math.max(1, Math.round(to - t))} giây.`);
  return to;
}
for (const ev of ['timeupdate', 'seeking']) video.addEventListener(ev, jumpBroken);       // timeupdate: also with the screen off

// ---------- playback loop ----------
let shown = -2, shownLook = '';
function tick() {
  if (ep) {
    let t = jumpBroken();
    if (segment && t >= segment.end) {
      const cb = segment.cb; segment = null; video.pause(); cb?.();
    }
    if (settings.mode === 'watch') {
      const stop = settings.autopause && !segment && !video.paused ? lineEnded(lastT, t) : -1;
      if (stop >= 0) {
        video.pause();
        // a slow device draws the next frame when the next line has begun: back to the one just heard
        if (lineAt(t) !== stop) video.currentTime = t = stopAt(stop) + 0.01;
      }
      lastT = video.seeking ? null : t;
      const i = lineAt(t);
      const active = i >= 0 && t < vEnd(i) + 0.3;
      if (i !== cur) setCurrent(i);
      // a short gap keeps the last line, dimmed; after 3 s of silence it goes
      const look = active ? 'on' : i >= 0 && t < vEnd(i) + 3 ? 'dim' : 'off';
      if (i !== shown || look !== shownLook) {
        if (i === shown && look === 'dim' && shownLook === 'on') $('#subs').classList.add('dim');     // same words: nothing to draw again
        else showLine(look === 'off' ? -1 : i, look === 'dim');
        shown = i; shownLook = look;
      }
    }
  }
  requestAnimationFrame(tick);
}

// play one line and stop at its end (practice modes)
function playSegment(i, cb, pad = 0.25) {
  if (!ep || i < 0) return;
  segment = { end: vEnd(i) + pad, cb };
  video.currentTime = Math.max(0, vStart(i) - 0.15);
  playSafe();
}

function seekLine(i, play = true) {
  if (!ep || i < 0 || i >= ep.lines.length) return;
  lastT = null; segment = null;
  video.currentTime = vStart(i);
  userScrolledAt = 0; setCurrent(i, true);
  shown = -2;
  if (play) playSafe();
}
function prevLine() {
  let i = lineAt(video.currentTime);
  i = i >= 0 && video.currentTime - vStart(i) > 1.2 ? i : i - 1;
  while (i > 0 && pastBroken(vStart(i)) !== vStart(i)) i--;        // it would only land behind the broken part again
  seekLine(i);
}
const nextLine = () => seekLine(lineAt(video.currentTime) + 1);
const replayLine = () => seekLine(Math.max(0, lineAt(video.currentTime)));

function nudgeShift(d) {
  if (!ep) return;
  const v = Math.round((shift() + d) * 10) / 10;
  if (v) put('shifts', epKey(), { v }); else del('shifts', epKey());
  applyShiftLabel(); shown = -2;
}

// ---------- loading ----------
async function loadSeriesList() {
  const names = await src.list();
  // all at once: with many series one after another is slow from Drive. An index without episodes has nothing to show
  const got = await Promise.all(names.map((n) => src.json(n).then((x) => Object.assign(x, { file: n }), (e) => { console.warn(n, e); return null; })));
  const list = got.filter((x) => x?.episodes?.length);
  if (list.length || !seriesList.length) seriesList = list;          // read again and nothing came: keep what is on screen
}

function renderSeries() {
  $('#series').innerHTML = seriesList.length > 1
    ? seriesList.map((s) => `<button data-series="${esc(s.series)}" class="${s === series ? 'on' : ''}">${esc(seriesTitle(s))}</button>`).join('') : '';
  const s = series || seriesList[0];
  if (!s) { $('#episodes').innerHTML = ''; return; }
  $('#ep-count').textContent = s.episodes.length;
  $('#episodes').innerHTML = s.episodes.map((e) => {
    const p = state.progress[key(s.series, e.id)];
    const pct = p && p.d ? Math.min(100, (100 * (p.max || p.t)) / p.d) : 0;
    const isCur = ep && ep.series === s.series && ep.id === e.id;
    return `<li data-ep="${e.id}" data-s="${esc(s.series)}" class="${isCur ? 'cur' : ''}">
      ${picHTML(s.series, e.id)}
      <div class="info"><div class="nm">${isMovies(s) ? '' : `<span class="num">${+e.id}</span> `}${esc(epName(s, e))}</div>
        <div class="muted small">${e.lines} câu${e.vi ? '' : ', chưa có tiếng Việt'}</div>
        ${pct ? `<div class="bar"><i style="width:${pct}%"></i></div>` : ''}</div></li>`;
  }).join('');
  fillPics($('#episodes'));
}

async function getEpisode(seriesName, id) {
  const k = key(seriesName, id);
  if (epCache.has(k)) return epCache.get(k);
  return (loadingJson[k] ||= loadEpisode(seriesName, id, k).finally(() => delete loadingJson[k]));
}
const loadingJson = {};         // downloads under way: a second caller waits for the same one
async function loadEpisode(seriesName, id, k) {
  const s = seriesList.find((x) => x.series === seriesName);
  const e = s?.episodes.find((x) => x.id === id);
  if (!e) throw new Error(`Không có tập ${k}`);
  const raw = await src.json(e.sub);
  raw.lines.forEach(joinRows);
  const data = applyEdits(raw);
  data.hasVi = data.lines.some((l) => l.vi);
  data.skip = e.skip;
  epCache.set(k, data);
  return data;
}

let opening = 0;                // number of the newest openEpisode call
let startAt = 0;                // where the episode in the player was asked to start
// The time of a line, asked once its file is here: matching an episode again moves its lines, so a time noted down
// earlier (`at`) is only the last resort. ja: the Japanese of the line, when it was noted
const timeOfLine = (i, ja, at = 0) => () => { const n = ja ? findLine(ep.lines, i, ja) : i; return ep.lines[n] ? Math.max(0, vStart(n)) : at; };
// t: seconds, or what timeOfLine() gives; null = where the person stopped
async function openEpisode(seriesName, id, t = null, play = false) {
  const me = ++opening;           // Drive is slow: another episode picked meanwhile wins, this one must stop
  askGoogle();
  try {
    saveProgress(true);
    hideNextUp();
    const url = `#${seriesName}/${id}`;
    if (decodeURIComponent(location.hash) !== url) {          // from the home screen: Back returns there
      if (view === 'watch') history.replaceState(history.state, '', url); else history.pushState({ inApp: true }, '', url);
    }
    if (view === 'notebook') switchTab('lines');
    setView('watch');
    const changing = loaded !== key(seriesName, id);
    if (changing) showLoading(seriesName, id);
    series = seriesList.find((x) => x.series === seriesName) || series;
    const data = await getEpisode(seriesName, id);
    if (me !== opening) return;
    const same = loaded === key(seriesName, id) && ep === data;             // not the same: its file was replaced on Drive meanwhile
    ep = data; cur = -1; shown = -2; lastT = null; segment = null;
    if (typeof t === 'function') t = t();
    if (!same) {
      renderLines();
      buildTrack();
      $('#empty').hidden = true;
      loaded = null;
      const url = await src.videoURL(data.video);
      if (me !== opening) return;
      video.src = url;
      loaded = epKey();
      const p = state.progress[epKey()];
      const start = startAt = pastBroken(t ?? (p && p.d && p.t < p.d - 30 ? p.t : 0));
      recs.clear();                                              // recordings belong to the episode before
      video.addEventListener('loadedmetadata', () => {
        if (me !== opening) return;
        video.currentTime = start; video.playbackRate = settings.rate; if (play) playSafe();
      }, { once: true });
    } else { if (t != null) video.currentTime = t; if (play) playSafe(); }
    const info = series.episodes.find((e) => e.id === id), title = info ? epName(series, info) : '';
    $('#ep-title').innerHTML = `<b>Tập ${+ep.id || esc(ep.id)}</b>${title ? `<span>${esc(title)}</span>` : ''}`;
    document.title = `${ep.series} ${ep.id} · Song Ngữ`;
    if ('mediaSession' in navigator) {
      navigator.mediaSession.metadata = new MediaMetadata({ title: `${ep.series} ${ep.id}`, artist: title || 'Song Ngữ',
        artwork: [{ src: 'icon.svg', sizes: 'any', type: 'image/svg+xml' }] });
    }
    store.set('last', [ep.series, ep.id]);
    applyShiftLabel(); renderSeries(); getVocab(ep.series);
    if ($('#tab-episodes').classList.contains('active')) switchTab('lines');
    if (settings.mode !== 'watch') enterPractice(same ? t ?? video.currentTime : startAt);
  } catch (e) {
    if (me !== opening) return;
    $('#stage').classList.remove('loading');
    if (e.message === 'signin') pending = [seriesName, id, t, play];
    handleError(e);
  }
}

// the browser may refuse to start with sound when the tap was too long ago: then it simply stays paused
// (and nothing starts if the person went back home while it was loading)
const playSafe = () => { if (view === 'watch') video.play()?.catch?.(() => {}); };
// picture of the episode and a spinner until the video can start (Drive takes a few seconds)
function showLoading(s, id) {
  video.pause();
  $('#loading').style.backgroundImage = '';
  $('#stage').classList.add('loading');
  thumbURL(s, id).then((u) => { if (u) $('#loading').style.backgroundImage = `url("${u}")`; });
}
for (const ev of ['loadedmetadata', 'error']) video.addEventListener(ev, () => $('#stage').classList.remove('loading'));

// ---------- views: home, notebook, watch ----------
function setView(v) {
  if (view === 'watch' && v !== 'watch') {
    saveProgress(true); segment = null; video.pause(); hideNextUp();
    $('#sh-auto').checked = false; stopRecording(); closeMic();
    if (document.fullscreenElement) document.exitFullscreen();
    hushMine(); pending = null;
  }
  if (v !== view && seriesList.length) $('#empty').hidden = true;       // left instead of signing in: the other pages work without
  if (view === 'study' && v !== 'study') leaveStudy();
  view = v;
  for (const x of ['home', 'study', 'notebook', 'watch']) document.body.classList.toggle('view-' + x, x === v);
  $$('.nav [data-view]').forEach((b) => b.classList.toggle('on', b.dataset.view === v));
  if (v !== 'watch') document.title = 'Song Ngữ';
  showConnect();
}
// the address decides the view: '' = home, #phim/Doraemon = all its episodes (home.js), #so-tay = notebook, #hoc… = learn.js, #Doraemon/0050 = that episode
function route() {
  if (!seriesList.length) return;
  const h = decodeURIComponent(location.hash.slice(1)), [hs, hid] = h.split('/');
  if (hs && hid && seriesList.some((s) => s.series === hs && s.episodes.some((e) => e.id === hid))) {
    if (view !== 'watch' || !(ep && ep.series === hs && ep.id === hid)) openEpisode(hs, hid);
  } else if (hs === 'hoc') { setView('study'); renderStudy(h.split('/').slice(1).filter(Boolean)); }
  else if (h === 'so-tay') { setView('notebook'); switchTab('notebook'); }
  else { setView('home'); renderHome(); }
}
function go(v) {
  if (v === 'home' && view === 'watch' && history.state?.inApp) { history.back(); return; }
  history.pushState(null, '', v === 'notebook' ? '#so-tay' : v === 'study' ? '#hoc' : location.pathname + location.search);
  route();
}
window.addEventListener('popstate', route);
window.addEventListener('hashchange', route);

function handleError(e) {
  if (e.message === 'signin') { showSignIn(); return; }     // not an error: just not signed in yet
  if (/popup/i.test(e.message)) { console.warn(e); toast('Cửa sổ Google đã đóng nên chưa nối được. Bấm lại để thử.', 4500); return; }
  console.error(e);
  // fetch() without a network: "Failed to fetch" (Chrome), "Load failed" (Safari)
  toast(!navigator.onLine || /failed to fetch|load failed|networkerror/i.test(e.message)
    ? 'Mất mạng. Kiểm tra Wi-Fi hoặc 4G rồi thử lại.' : 'Lỗi: ' + e.message, 6000);
}
window.addEventListener('online', () => { if (src && !seriesList.length) start(); else if (src?.old && drive.signedIn()) freshList().then(pullState); });      // opened without a network

function saveProgress(force) {
  if (!ep || loaded !== epKey() || !video.duration || (video.paused && !force)) return;      // not the last episode's time
  const k = epKey(), old = state.progress[k] || {};
  const t = Math.floor(video.currentTime), d = Math.floor(video.duration);
  if (old.t === t) return;
  // progress changes every few seconds: keep it local and let the next sync carry it
  state.progress[k] = { t, d, max: Math.max(old.max || 0, t), ts: Date.now() };
  store.set('state', state); dirty = true;
}
setInterval(saveProgress, 5000);
setInterval(pushState, 60000);

// Load the video again and go on at the same spot. Needed when the address in the player is stale: its token is
// over an hour old, or the file on Drive was replaced (new id).
async function reloadVideo(play) {
  const me = opening, t = pastBroken(video.duration ? video.currentTime : startAt);
  startAt = t;                       // a second try keeps the spot too
  if (src.ids) delete src.ids[ep.video];
  const url = await src.videoURL(ep.video);
  if (me !== opening) return;
  video.src = url;
  video.addEventListener('loadedmetadata', () => {
    if (me !== opening) return;
    video.currentTime = t; video.playbackRate = settings.rate; if (play) playSafe();
  }, { once: true });
}
let retriedAt = 0;
video.addEventListener('error', () => {
  if (!ep || !video.src) return;
  if (src.kind === 'drive' && !src.signedIn()) { showSignIn(); return; }
  if (video.error?.code === 3 && pastBroken(video.currentTime) !== video.currentTime) {       // moved into a broken part by hand: go on behind it
    reloadVideo(!video.paused).catch(handleError); return;
  }
  if (src.kind === 'drive' && Date.now() - retriedAt > 20e3) {
    retriedAt = Date.now(); reloadVideo(!video.paused).catch(handleError); return;
  }
  toast(navigator.onLine ? 'Không phát được video. Bấm nút phát để thử lại.' : 'Mất mạng. Có mạng lại thì video tự tải tiếp.', 6000);
  console.warn('video', video.error?.message);
});
window.addEventListener('online', () => { if (ep && view === 'watch' && video.error) reloadVideo(false).catch(handleError); });
const syncPlayIcon = () => $('#btn-play use').setAttribute('href', video.paused ? '#i-play' : '#i-pause');
video.addEventListener('play', syncPlayIcon);
video.addEventListener('pause', syncPlayIcon);

// ---------- analysis tab ----------
function renderAnalysis() {
  const box = $('#analysis');
  const i = cur >= 0 ? cur : 0;
  const line = ep?.lines[i];
  if (!line) { box.innerHTML = '<p class="muted">Chọn một câu.</p>'; return; }
  if (settings.mode === 'dictation' && !solved.has(i)) {
    box.innerHTML = '<p class="muted">Làm xong câu này rồi xem phân tích.</p>'; return;
  }
  const v = vocab[ep.series] || {};
  const words = line.t.map((t, ti) => ({ t, ti })).filter(({ t }) => t.l && !t.sp);
  const g = (line.g || []).map((id) => ({ id, ...grammarDefs()[id] })).filter((x) => x.name);
  box.innerHTML = `
    <div class="an-line">
      <div class="an-meta"><span>Câu ${i + 1}/${ep.lines.length}</span><span>${fmt(vStart(i))}</span>
        <span class="grow"></span><button class="btn small ghost" id="an-replay"><svg><use href="#i-replay"/></svg>Nghe</button></div>
      <div class="ja" lang="ja">${lineHTML(line, i)}</div>${line.vi ? `<div class="vi">${esc(line.vi)}</div>` : ''}
    </div>
    ${g.length ? `<div class="an-h">Ngữ pháp</div>${g.map((x) => `<div class="gram">
        <span class="gn">${esc(x.name)}</span><span class="lv">${esc(x.level)}</span>
        <div class="gv">${esc(x.vi)}</div><div class="gc">Gặp ${x.n} câu trong ${esc(ep.series)}</div></div>`).join('')}` : ''}
    <div class="an-h">Từng từ</div>
    <ul class="an-words">${words.map(({ t, ti }) => {
      const info = v[t.l] || {};
      const base = t.b || t.l.split('|')[0];
      const saved = state.words[t.l] && !state.words[t.l].del;
      const desc = [
        base !== surf(t) ? `<b>${esc(base)}</b>` : '',
        t.r && t.r !== base ? esc(t.r) : '',
        hanViet(info.hv),
        POS_VI[t.c] || esc(t.c),
        formVi(t.f),
        info.m ? `<b>${esc(info.m)}</b>` : '',
      ].filter(Boolean).join(' · ');
      return `<li data-l="${i}" data-t="${ti}" class="${FUNCTION_POS.has(t.c) ? 'fn' : ''}">
        <span class="wj">${t.p.map(([x, rb]) => (rb ? `<ruby>${esc(x)}<rt>${esc(rb)}</rt></ruby>` : esc(x))).join('')}</span>
        <span class="wd">${desc}</span>
        <button class="fav ${saved ? 'on' : ''}" data-star="${ti}" title="Lưu từ"><svg><use href="#i-star${saved ? '-f' : ''}"/></svg></button></li>`;
    }).join('')}</ul>`;
  $('#an-replay').onclick = () => (settings.mode === 'watch' ? seekLine(i) : playSegment(i));
}
$('#analysis').addEventListener('click', (e) => {
  const star = e.target.closest('[data-star]');
  const li = e.target.closest('li[data-t]');
  if (star) { toggleSave(cur, +star.dataset.star); renderAnalysis(); return; }
  if (li) openWordAt(+li.dataset.l, +li.dataset.t, li);
  else wordClick(e);
});

// ---------- word popup ----------
let popupWasPlaying = false, popupCtx = null;
function wordEntry(lineIdx, ti) {
  const line = ep.lines[lineIdx], t = line.t[ti];
  const v = vocab[ep.series]?.[t.l] || {};
  return {
    b: t.b || t.l.split('|')[0], r: t.r || v.r || '', c: t.c, m: v.m || '', s: ep.series, ep: ep.id, i: lineIdx,
    at: Math.round(vStart(lineIdx) * 10) / 10, surface: surf(t),
    ja: htmlMark(line, ti), furi: ankiFuri(line, ti), vi: line.vi || '',
  };
}
function toggleSave(lineIdx, ti) {
  const t = ep.lines[lineIdx].t[ti];
  if (state.words[t.l] && !state.words[t.l].del) { del('words', t.l); toast('Đã bỏ khỏi sổ tay', 1500); }
  else { put('words', t.l, wordEntry(lineIdx, ti)); toast(`Đã lưu ${t.b || surf(t)} vào sổ tay`, 1500); }
  renderNotebook();
}
function openWordAt(lineIdx, ti, el) {
  const t = ep.lines[lineIdx].t[ti];
  $$('.w.sel').forEach((x) => x.classList.remove('sel')); el?.classList.add('sel');
  put('history', t.l, wordEntry(lineIdx, ti));        // every looked-up word is remembered
  renderNotebook();
  openWord(t.l, { ...wordEntry(lineIdx, ti), f: t.f }, { lineIdx, ti });
}
// ---------- a word said aloud, by the Japanese voice of the device ----------
const tts = window.speechSynthesis;
tts?.getVoices();                // Chrome fills the list only after it is asked for
// the reading, so that 明日 is said as in the film. One kana alone could be taken for a particle (歯 は = "wa"): then the kanji
const sayable = (b, r) => (hasKanji(b) && [...(r || '')].length > 1 ? r : b);
let saying = null;               // kept: Chrome forgets the end of an utterance nobody holds
function hush() { if (tts && (tts.speaking || tts.pending)) tts.cancel(); }
const hasVoice = () => { const all = tts?.getVoices(); return !!all && (!all.length || all.some(isJa)); };       // an empty list only means: not known yet
const isJa = (v) => /^ja\b/i.test(v.lang.replace('_', '-'));
// resolves when it was said; false: no Japanese voice here, or it was cut short
function say(text) {
  if (!text || !hasVoice()) return Promise.resolve(false);
  hush();
  const ja = tts.getVoices().filter(isJa);
  return new Promise((done) => {
    const t0 = Date.now(), u = saying = new SpeechSynthesisUtterance(text);
    u.lang = 'ja-JP'; u.rate = 0.9;
    const voice = ja.find((v) => /google|natural|kyoko|o-ren/i.test(v.name)) || ja[0]; if (voice) u.voice = voice;
    const stuck = setTimeout(() => { hush(); done(false); }, 5000);
    u.onend = () => { clearTimeout(stuck); done(!!ja.length || Date.now() - t0 > 80); };       // no voice at all: Chrome "ends" at once, silent
    u.onerror = () => { clearTimeout(stuck); done(false); };
    tts.speak(u);
  });
}
$('#w-say').onclick = async () => {
  const { info, lemma } = popupCtx, v = vocab[info.s || ep?.series]?.[lemma] || {};
  if (!await say(sayable(info.b || v.b || lemma.split('|')[0], info.r || v.r))) noVoice();
};
function noVoice() { if (!tts?.getVoices().some(isJa)) toast('Máy này chưa có giọng đọc tiếng Nhật.'); }
async function openWord(lemma, info, ctx = null) {
  const mine = popupCtx = { lemma, info, ctx }, s = info.s || ep?.series;
  popupWasPlaying = !video.paused;
  if (settings.pausePopup) video.pause();
  $('#w-ex').innerHTML = '<li class="muted">Đang tải…</li>';
  fillWord(vocab[s]?.[lemma]);              // at once with what is known: the first word of a visit waits for the list of words
  showLayer('popup');
  const v = (await getVocab(s))[lemma] || { ex: [] };
  if (popupCtx !== mine || $('#popup').hidden) return;
  fillWord(v);
  const items = await Promise.all(v.ex.map(async ([id, li]) => {      // all at once: one after another is slow from Drive
    try {
      const d = await getEpisode(s, id);
      const line = d.lines[li];
      const html = line.t.map((t) => (t.br ? ' ' : t.sp ? '' : t.l === lemma ? `<mark>${esc(surf(t))}</mark>` : esc(surf(t)))).join('');
      return `<li data-s="${esc(s)}" data-ep="${id}" data-line="${li}"><div>${html}</div>${line.vi ? `<div class="muted small">${esc(line.vi)}</div>` : ''}<div class="src">${esc(s)} ${id} · ${fmt(line.s)}</div></li>`;
    } catch (e) { console.warn(e); return ''; }
  }));
  if (popupCtx === mine) $('#w-ex').innerHTML = items.join('') || `<li class="muted">${v.ex.length && src.kind === 'drive' && !drive.signedIn() ? 'Nối Google để tải câu ví dụ.' : '—'}</li>`;
}
// kanji.json: { kanji: [Sino-Vietnamese reading, meaning, mnemonic] }, fetched with the first word card
const BUILD = new URL(document.currentScript?.src || location.href, location.href).search;       // ?v=<commit>: kept on the device like the scripts
let kanjiFile = null;
const kanjiTable = () => (kanjiFile ||= fetch(`kanji.json${BUILD}`).then((r) => { if (!r.ok) throw Error(r.status); return r.json(); })
  .catch((e) => { console.warn(e); kanjiFile = null; return {}; }));
async function fillKanji(base) {
  const all = [...new Set(base)].filter(hasKanji), box = $('#w-kanji');
  const same = box.dataset.of === all.join(''); box.dataset.of = all.join('');
  if (same) return;                            // the card is filled twice: at once, and when the words are there
  box.innerHTML = ''; box.hidden = true;
  const table = all.length ? await kanjiTable() : {}, known = all.filter((k) => table[k]);
  if (box.dataset.of !== all.join('')) return;        // another word meanwhile
  if (all.length && !Object.keys(table).length) box.dataset.of = '';                 // could not be had: tried again next time
  box.innerHTML = known.map((k) => { const [hv, m, tip] = table[k]; return `<li><b lang="ja">${k}</b><div><span class="hv">${esc(hanViet(hv))}</span> ${esc(m)}<div class="muted small">${esc(tip)}</div></div></li>`; }).join('');
  box.hidden = !known.length;
}
function fillWord(v = {}) {
  const { lemma, info } = popupCtx, s = info.s || ep?.series;
  const base = info.b || v.b || lemma.split('|')[0];
  const reading = info.r || v.r || '';
  $('#w-word').innerHTML = esc(base) + (reading && reading !== base && hasKanji(base) ? `<rt>${esc(reading)}</rt>` : '');
  $('#w-pos').textContent = POS_VI[info.c] || info.c || '';
  $('#w-form').textContent = formVi(info.f);
  $('#w-count').textContent = v.n ? `${v.n} câu trong ${s}` : ''; $('#w-count').hidden = !v.n;
  // pa: melody of the dictionary reading (みな), pb: of the form mostly said (みんな). Another form has none we know; a particle has none of its own
  const dictKana = lemma.split('|')[1] || reading, kana = hasKanji(base) ? dictKana : base;
  const falls = /^助/.test(info.c) ? null : hira(kana) === hira(dictKana) ? v.pa : hira(kana) === hira(v.b || '') ? v.pb : null;
  const tunes = (falls || []).slice(0, 2).map((n) => pitchHtml(kana, n)).filter(Boolean);
  $('#w-pitch').innerHTML = tunes.map((t) => `<div>${t}</div>`).join(''); $('#w-pitch').hidden = !tunes.length;
  fillKanji(base);
  $('#w-hv').textContent = hanViet(v.hv); $('#w-hv').hidden = !v.hv;
  $('#w-meaning').textContent = v.m || info.m || '';
  const root = lemma.split('|')[0], parts = [];
  if (info.surface && info.surface !== base) parts.push(`Trong câu: ${info.surface}`);
  if (root !== base) parts.push(`Gốc: ${root}`);
  if (reading && !hasKanji(base) && reading !== base) parts.push(`Đọc: ${reading}`);
  $('#w-surface').textContent = parts.join(' · ');
  $('#w-mazii').href = `https://mazii.net/vi-VN/search/word/javi/${encodeURIComponent(base)}`;
  $('#w-jisho').href = `https://jisho.org/search/${encodeURIComponent(base)}`;
  updateStar();
}
function updateStar() {
  const on = popupCtx && state.words[popupCtx.lemma] && !state.words[popupCtx.lemma].del;
  $('#w-star').classList.toggle('on', !!on);
  $('#w-star use').setAttribute('href', on ? '#i-star-f' : '#i-star');
  const known = !!popupCtx && isKnown(popupCtx.lemma);
  $('#w-known').classList.toggle('on', known); $('#w-known').setAttribute('aria-pressed', known);
}
function vocabReady() {
  if (settings.nb !== 'lines' && settings.nb !== 'edits') renderNotebook();
  if (ep && $('#tab-analysis').classList.contains('active')) renderAnalysis();
}
let vocabError = null;
// for pages that are wrong without the words (learn.js): fails when the file cannot be had
async function needVocab(s) { await getVocab(s); if (!vocab[s]) throw vocabError; }
async function getVocab(s) {
  if (vocab[s]) return vocab[s];
  const name = `${s}.vocab.json`;  // a failed download is not remembered: the next word tapped tries again
  return (loadingJson[name] ||= src.json(name)
    .then((v) => { vocab[s] = v; shown = -2; vocabReady(); return v; }, (e) => { console.warn(e); vocabError = e; return {}; })
    .finally(() => delete loadingJson[name]));
}
function closePopup() {
  if ($('#popup').hidden) return;
  $('#popup').hidden = true; hush();
  $$('.w.sel').forEach((x) => x.classList.remove('sel'));
  if (settings.pausePopup && popupWasPlaying) playSafe();
}
$('#w-star').addEventListener('click', () => {
  const { lemma, info, ctx } = popupCtx;
  if (state.words[lemma] && !state.words[lemma].del) del('words', lemma);
  else if (ctx && ep) put('words', lemma, wordEntry(ctx.lineIdx, ctx.ti));
  else put('words', lemma, { ...info });
  updateStar(); renderNotebook();
  if ($('#tab-analysis').classList.contains('active')) renderAnalysis();
});

// ---------- notebook (saved words, looked-up words, saved lines) + export ----------
// meaning of a saved word: from the newest file, so a corrected meaning also reaches words saved before
const meaningOf = (k, w) => vocab[w.s]?.[k]?.m || w.m || '';
function nbItems(which = settings.nb) {
  return live(which).sort((a, b) => b[1].ts - a[1].ts);
}
function renderNotebook() {
  $('#nb-wc').textContent = live('words').length || '';
  $('#nb-hc').textContent = live('history').length || '';
  $('#nb-lc').textContent = live('lines').length || '';
  $('#nb-ec').textContent = live('edits').length || '';
  document.body.classList.toggle('nb-edits', settings.nb === 'edits');
  $('#nb-count').textContent = live('words').length + live('lines').length || '';
  $$('[data-nb]').forEach((b) => b.classList.toggle('on', b.dataset.nb === settings.nb));
  $('#nb-learn').hidden = settings.nb !== 'words' || !live('words').length;
  if (!$('#tab-notebook').classList.contains('active')) return;       // every word looked up comes by here: no list of thousands nobody sees
  const items = nbItems();
  const ul = $('#notebook');
  if (!items.length) {
    ul.innerHTML = `<li class="nb-empty">${{
      words: 'Chưa có từ nào. Bấm một từ rồi bấm ☆.',
      history: 'Từ đã tra sẽ hiện ở đây.',
      lines: 'Chưa có câu nào. Bấm ♡ cạnh một câu.',
      edits: 'Chưa sửa câu nào. Đang xem mà thấy sai, bấm bút chì cạnh phụ đề.' }[settings.nb]}</li>`;
    return;
  }
  ul.innerHTML = settings.nb === 'edits' ? items.map(editRow).join('') : items.map(([k, w]) => settings.nb === 'lines'
    ? `<li data-k="${esc(k)}"><div class="nw" style="font-size:15px">${esc(w.text)}</div>
         <button class="del" data-del="${esc(k)}" title="Xoá"><svg><use href="#i-close"/></svg></button>
         <div class="ns">${w.vi ? `<div>${esc(w.vi)}</div>` : ''}<span class="src">${esc(w.s)} ${esc(w.ep)}, ${fmt(w.at || 0)}</span></div></li>`
    : `<li data-k="${esc(k)}"><div><span class="nw">${esc(w.b)}</span><span class="nr">${esc(w.r !== w.b ? w.r : '')}</span>${vocab[w.s]?.[k]?.hv ? `<span class="hv">${esc(hanViet(vocab[w.s][k].hv))}</span>` : ''}
         ${meaningOf(k, w) ? `<span class="nr">${esc(meaningOf(k, w))}</span>` : ''}</div>
         <button class="del" data-del="${esc(k)}" title="Xoá"><svg><use href="#i-close"/></svg></button>
         <div class="ns">${(w.ja || '').replace(/<\/?b>/g, '')} <span class="src">${esc(w.s)} ${esc(w.ep)}</span></div></li>`).join('');
  const watched = live('progress').filter(([, p]) => p.max > 0).length;
  $('#nb-watched-info').textContent = watched ? `Đã xem ${watched} tập.` : '';
}
$('#notebook').addEventListener('click', (e) => {
  const d = e.target.closest('[data-del]');
  if (d) { del(settings.nb, d.dataset.del); refreshEdits(); renderNotebook(); if (settings.nb === 'lines' && ep) renderLines(); return; }
  const li = e.target.closest('li[data-k]'); if (!li) return;
  const w = state[settings.nb][li.dataset.k];
  if (settings.nb === 'lines' || settings.nb === 'edits') openEpisode(w.s, w.ep, timeOfLine(w.i ?? parseInt(li.dataset.k.split('/')[2], 10), w.text || w.ja, w.at), true);
  else openWord(li.dataset.k, w);
});
$$('[data-nb]').forEach((b) => (b.onclick = () => { settings.nb = b.dataset.nb; saveSettings(); renderNotebook(); }));

function download(name, text, type) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([text], { type }));
  a.download = name; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}
const tsvCell = (s) => String(s ?? '').replace(/[\t\n\r]+/g, ' ');
const csvCell = (s) => `"${String(s ?? '').replace(/"/g, '""')}"`;
const today = () => new Date(Date.now() - new Date().getTimezoneOffset() * 6e4).toISOString().slice(0, 10);     // the date here, not in London
const WORD_COLS = ['Từ', 'Cách đọc', 'Nghĩa', 'Từ loại', 'Câu ví dụ', 'Câu (furigana)', 'Dịch câu', 'Nguồn', 'Hán Việt'];       // new columns go last: Anki decks made before keep their fields
const wordRow = (w) => [w.b, w.r, w.m, POS_VI[w.c] || w.c || '', w.ja, w.furi, w.vi, `${w.s} ${w.ep} ${fmt(w.at || 0)}`, hanViet(w.hv)];
const LINE_COLS = ['Câu', 'Câu (furigana)', 'Dịch', 'Ngữ pháp', 'Nguồn'];
const lineRow = (l) => [l.text, l.furi, l.vi, l.g || '', `${l.s} ${l.ep} ${fmt(l.at || 0)}`];

function exportList(kind, rows, cols, name) {
  if (!rows.length) { toast('Danh sách trống, chưa có gì để xuất.'); return; }
  if (kind === 'anki') {
    // Anki ≥ 2.1.55 reads these header lines: tab-separated, HTML allowed (<b> marks the word)
    const head = `#separator:tab\n#html:true\n#columns:${cols.join('\t')}\n`;
    download(`${name}-anki-${today()}.txt`, head + rows.map((r) => r.map(tsvCell).join('\t')).join('\n') + '\n', 'text/plain;charset=utf-8');
  } else {
    const strip = (s) => String(s ?? '').replace(/<\/?b>/g, '');
    download(`${name}-${today()}.csv`, '﻿' + [cols, ...rows].map((r) => r.map((c) => csvCell(strip(c))).join(',')).join('\r\n'), 'text/csv;charset=utf-8');
  }
  toast(`Đã xuất ${rows.length} mục.`);
}
function exportCurrent(kind) {
  const items = nbItems().map(([k, v]) => (settings.nb === 'lines' ? v : { ...v, m: meaningOf(k, v), hv: vocab[v.s]?.[k]?.hv }));
  if (settings.nb === 'lines') exportList(kind, items.map(lineRow), LINE_COLS, 'cau-da-luu');
  else exportList(kind, items.map(wordRow), WORD_COLS, settings.nb === 'words' ? 'tu-da-luu' : 'tu-da-tra');
}
$('#nb-anki').onclick = () => exportCurrent('anki');
$('#nb-csv').onclick = () => exportCurrent('csv');
$('#nb-learn').onclick = () => goStudy('/luu');

// every content word in the parts of episodes already watched, one example sentence each
$('#nb-watched').onclick = async () => {
  const btn = $('#nb-watched'); btn.disabled = true;
  try {
    const seen = new Map();
    for (const [k, p] of live('progress')) {
      if (!(p.max > 0)) continue;
      const [s, id] = k.split('/');
      let d; try { d = await getEpisode(s, id); } catch { continue; }
      const v = await getVocab(s);
      const sh = state.shifts[k]?.v || 0;
      d.lines.forEach((line, li) => {
        if (line.s + sh > p.max) return;
        line.t.forEach((t, ti) => {
          if (!t.l || t.sp || !CONTENT_POS.has(t.c) || seen.has(t.l)) return;
          seen.set(t.l, { b: t.b || t.l.split('|')[0], r: t.r, c: t.c, m: v[t.l]?.m || '', hv: v[t.l]?.hv, s, ep: id, at: line.s + sh,
            ja: htmlMark(line, ti), furi: ankiFuri(line, ti), vi: line.vi || '' });
        });
      });
    }
    exportList('anki', [...seen.values()].map(wordRow), WORD_COLS, 'tu-vung-da-xem');
  } finally { btn.disabled = false; }
};

// ---------- events ----------
function switchTab(name) {
  $$('.tabs button').forEach((b) => b.classList.toggle('active', b.dataset.tab === name));
  $$('.tab').forEach((t) => t.classList.toggle('active', t.id === 'tab-' + name));
  if (name === 'lines') setCurrent(cur, true);
  if (name === 'analysis') renderAnalysis();
  if (name === 'notebook') renderNotebook();
  if (name === 'episodes') $('#episodes li.cur')?.scrollIntoView({ block: 'center' });
}
$('.tabs').addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) switchTab(b.dataset.tab); });

function wordClick(e) {
  const w = e.target.closest('.w');
  if (!w || !ep) return false;
  e.stopPropagation();
  openWordAt(+w.dataset.l, +w.dataset.t, w);
  return true;
}
$('#subs').addEventListener('click', wordClick);
$('#shadow').addEventListener('click', wordClick);
$('#lines').addEventListener('click', (e) => {
  const fav = e.target.closest('[data-fav]');
  if (fav) {
    const i = +fav.dataset.fav, line = ep.lines[i], old = favKeys().get(i);
    let k = `${epKey()}/${i}`;
    if (!old && state.lines[k] && !state.lines[k].del) k += 'b';      // this number still belongs to a line that moved
    if (old) del('lines', old);
    else put('lines', k, { s: ep.series, ep: ep.id, i, at: Math.round(vStart(i) * 10) / 10, text: plain(line),
      furi: ankiFuri(line), vi: line.vi || '', g: (line.g || []).map((g) => grammarDefs()[g]?.name).filter(Boolean).join('; ') });
    const on = !old;
    fav.classList.toggle('on', on); fav.querySelector('use').setAttribute('href', on ? '#i-heart-f' : '#i-heart');
    renderNotebook();
    return;
  }
  if (settings.mode === 'watch' && wordClick(e)) return;
  const li = e.target.closest('li[data-i]');
  if (!li) return;
  if (settings.mode === 'watch') seekLine(+li.dataset.i); else practiceGoto(+li.dataset.i);
});
$('#episodes').addEventListener('click', (e) => { const li = e.target.closest('li[data-ep]'); if (li) openEpisode(li.dataset.s, li.dataset.ep); });
$('#series').addEventListener('click', (e) => {
  const b = e.target.closest('[data-series]'); if (!b) return;
  series = seriesList.find((s) => s.series === b.dataset.series); renderSeries();
});
$('#w-ex').addEventListener('click', (e) => {
  const li = e.target.closest('li[data-ep]'); if (!li) return;
  popupWasPlaying = false; closePopup();
  openEpisode(li.dataset.s, li.dataset.ep, timeOfLine(+li.dataset.line), true);
});
$('#w-close').addEventListener('click', closePopup);
$('#popup').addEventListener('click', (e) => { if (e.target.id === 'popup') closePopup(); });

const playPause = () => (video.error && ep ? (askGoogle(), reloadVideo(true)).catch(handleError) : video.paused ? playSafe() : video.pause());
$('#btn-play').onclick = playPause;
$('#btn-prev').onclick = () => (settings.mode === 'watch' ? prevLine() : practiceStep(-1));
$('#btn-next').onclick = () => (settings.mode === 'watch' ? nextLine() : practiceStep(1));
$('#btn-replay').onclick = () => (settings.mode === 'watch' ? replayLine() : practicePlay());
$('#off-earlier').onclick = () => nudgeShift(-0.5);
$('#off-later').onclick = () => nudgeShift(0.5);
const toggle = (k) => { settings[k] = !settings[k]; saveSettings(); applyView(); };
$('#btn-autopause').onclick = () => { toggle('autopause'); toast(settings.autopause ? 'Video sẽ dừng sau mỗi câu' : 'Video chạy liên tục', 1600); };
$('#btn-ja').onclick = () => toggle('ja');
$('#btn-furi').onclick = () => toggle('furi');
$('#btn-vi').onclick = () => toggle('vi');
$('#btn-gloss').onclick = () => { toggle('gloss'); shown = -2; if (ep) getVocab(ep.series).then(() => (shown = -2)); };     // shown = -2: draw the line again
$('#sel-rate').onchange = (e) => { settings.rate = +e.target.value; saveSettings(); applyView(); };
$('#btn-full-ph').onclick = () => $('#btn-full').click();
$('#btn-full').onclick = () => {
  const st = $('#stage');
  if (document.fullscreenElement) document.exitFullscreen();
  else if (st.requestFullscreen) st.requestFullscreen();
  else if (video.webkitEnterFullscreen) video.webkitEnterFullscreen();   // iPhone: video only
};
// lock screen / notification / headset buttons: previous and next line instead of skipping the episode
if ('mediaSession' in navigator) {
  const ms = navigator.mediaSession;
  const set = (action, fn) => { try { ms.setActionHandler(action, fn); } catch {} };
  set('play', playSafe);
  set('pause', () => video.pause());
  set('previoustrack', () => $('#btn-prev').click());
  set('nexttrack', () => $('#btn-next').click());
}
for (const ev of ['seeking', 'seeked']) video.addEventListener(ev, () => { lastT = null; });

document.addEventListener('keydown', (e) => {
  if (e.target.matches('input, select, textarea') || e.ctrlKey || e.metaKey || e.altKey) return;     // Ctrl+F is the browser's
  if (!$('#popup').hidden || !$('#settings').hidden || !$('#detail').hidden || !$('#edit').hidden || !$('#gram').hidden) {
    if (e.key === 'Escape') { closePopup(); closeEdit(); closeGrammar(); $('#settings').hidden = true; $('#detail').hidden = true; }
    return;
  }
  if (e.key === 'Escape') closeBubble();
  const k = e.key.toLowerCase(), watch = settings.mode === 'watch';
  const act = {
    ' ': playPause,
    a: () => $('#btn-prev').click(), arrowleft: () => $('#btn-prev').click(),
    e: () => watch && openEdit(Math.max(0, cur)),
    d: () => $('#btn-next').click(), arrowright: () => $('#btn-next').click(),
    s: () => $('#btn-replay').click(), arrowdown: () => $('#btn-replay').click(),
    j: () => (video.currentTime -= 5), l: () => (video.currentTime += 5),
    p: () => watch && toggle('autopause'), f: () => toggle('furi'), v: () => toggle('vi'), g: () => $('#btn-gloss').click(),
    '[': () => nudgeShift(-0.5), ']': () => nudgeShift(0.5),
    r: () => settings.mode === 'shadow' && $('#sh-rec').click(),
  }[k];
  if (act && ep && view === 'watch') { e.preventDefault(); act(); }
});

// ---------- settings / sources ----------
$('#btn-settings').onclick = () => { renderSettings(); showLayer('settings'); };
$('#s-close').onclick = () => ($('#settings').hidden = true);
$('#settings').addEventListener('click', (e) => { if (e.target.id === 'settings') $('#settings').hidden = true; });
$('#s-pause-popup').onchange = (e) => { settings.pausePopup = e.target.checked; saveSettings(); };
const setSub = (k, v) => { settings[k] = v; saveSettings(); applyView(); renderSubSettings(); };
$('#s-size').oninput = (e) => setSub('subScale', +e.target.value);
$('#s-vi-size').oninput = (e) => setSub('viScale', +e.target.value);
$('#s-pos').oninput = (e) => setSub('subPos', +e.target.value);

// mini bar over the picture (sideways / fullscreen)
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
$('#ovl-bar').addEventListener('click', (e) => {
  const b = e.target.closest('[data-o]'); if (!b) return;
  e.stopPropagation();
  const o = b.dataset.o;
  if (o === 'ja' || o === 'furi' || o === 'vi') toggle(o);
  else if (o === 'gloss') $('#btn-gloss').click();
  else if (o === 'edit') openEdit(Math.max(0, cur));
  else if (o === 'hide' || o === 'open') { settings.barCollapsed = o === 'hide'; saveSettings(); applyView(); }
  else if (o === 'up' || o === 'down') setSub('subPos', clamp(settings.subPos + (o === 'up' ? 4 : -4), 0, 60));
  else {
    const d = o === 'bigger' ? 10 : -10;
    settings.viScale = clamp(settings.viScale + d, 60, 160);
    setSub('subScale', clamp(settings.subScale + d, 60, 160));
  }
  showUi();
});
// the bar appears on touch / mouse move and fades 3 s later (also when paused: it must not cover the picture)
let uiTimer = null;
function showUi() {
  const st = $('#stage');
  st.classList.add('ui');
  clearTimeout(uiTimer);
  uiTimer = setTimeout(() => st.classList.remove('ui'), 3000);
}
$('#stage').addEventListener('pointerdown', showUi);
$('#stage').addEventListener('mousemove', showUi);
// paused = the browser's own seek bar stays on screen: subtitles move up so they don't sit on it
const syncPaused = () => $('#stage').classList.toggle('paused', video.paused);
video.addEventListener('pause', () => { syncPaused(); showUi(); });
video.addEventListener('play', () => { syncPaused(); showUi(); });
video.addEventListener('loadedmetadata', syncPaused);   // a video that never played fires no 'pause'
// in fullscreen only the stage is visible: carry the word card, settings and toasts into it
document.addEventListener('fullscreenchange', () => {
  const host = document.fullscreenElement || document.body;
  for (const id of ['popup', 'settings', 'edit', 'gram', 'toast']) host.appendChild(document.getElementById(id));
});
$('#s-ja-color').onclick = (e) => { const c = e.target.closest('[data-c]'); if (c) setSub('jaColor', c.dataset.c); };
$('#s-vi-color').onclick = (e) => { const c = e.target.closest('[data-c]'); if (c) setSub('viColor', c.dataset.c); };
$('#s-box').onclick = (e) => { const b = e.target.closest('[data-v]'); if (b) setSub('subBox', b.dataset.v); };
$('#s-outline').onclick = (e) => { const b = e.target.closest('[data-v]'); if (b) setSub('subOutline', b.dataset.v === '1'); };
$('#s-sub-reset').onclick = () => { Object.assign(settings, SUB_DEFAULTS); saveSettings(); applyView(); renderSubSettings(); };
function renderSubSettings() {
  $('#s-size').value = settings.subScale;
  $('#s-vi-size').value = settings.viScale;
  $('#s-pos').value = settings.subPos;
  const sw = (list, cur) => list.map((c) => `<button data-c="${c}" class="${c === cur ? 'on' : ''}" style="--c:${c}" aria-label="${c}"></button>`).join('');
  $('#s-ja-color').innerHTML = sw(JA_COLORS, settings.jaColor);
  $('#s-vi-color').innerHTML = sw(VI_COLORS, settings.viColor);
  $$('#s-box [data-v]').forEach((b) => b.classList.toggle('on', b.dataset.v === settings.subBox));
  $$('#s-outline [data-v]').forEach((b) => b.classList.toggle('on', (b.dataset.v === '1') === !!settings.subOutline));
}
$('#s-source').onchange = (e) => { settings.source = e.target.value; saveSettings(); location.reload(); };
$('#s-signin').onclick = () => signIn();
$('#btn-signin').onclick = () => signIn();
$('#renew').onclick = () => signIn();
$('#connect').onclick = () => signIn();
// on the home screen, when it shows what this device remembers: what was watched on another one is not here yet
const showConnect = () => { $('#connect').hidden = !(view === 'home' && src?.kind === 'drive' && seriesList.length && !drive.signedIn() && navigator.onLine !== false); };
for (const ev of ['online', 'offline']) window.addEventListener(ev, showConnect);
// The Google hour is over and the person taps something that needs Drive: ask in this same tap. Browsers only let a tap
// open Google's window; when it stays shut, the sign-in page with its button is there anyway.
let asking = false;
function askGoogle() {
  if (asking || src?.kind !== 'drive' || drive.signedIn() || !drive.usedBefore() || navigator.onLine === false || !navigator.userActivation?.isActive) return;
  asking = true; signIn().finally(() => { asking = false; });
}
// Google tokens last 1 hour. A few minutes before the end, offer a one-tap renewal so the video
// does not stop (the popup needs a tap: browsers block it otherwise).
function updateRenew() {
  const b = $('#renew');
  const left = src?.kind === 'drive' && drive.token ? drive.minutesLeft() : Infinity;
  b.hidden = left > 5;
  if (!b.hidden) { b.textContent = left > 1 ? `Gia hạn Google (còn ${Math.floor(left)} phút)` : 'Gia hạn Google'; drive._loadGis().catch(() => {}); }
  showConnect();
}
setInterval(updateRenew, 30000);
$('#s-signout').onclick = () => { pushState().finally(() => { drive.signOut(); location.reload(); }); };

const drive = new DriveSource(window.PLAYER_CONFIG || {});
const local = new LocalSource();

function renderSettings() {
  $('#s-source').value = src?.kind || settings.source || 'local';
  $('#s-pause-popup').checked = settings.pausePopup;
  renderLevel(); renderCardSound();
  renderSubSettings();
  const st = $('#s-drive-status');
  if (!drive.configured()) st.textContent = 'Thiếu Google Client ID (config.js).';
  else st.textContent = drive.signedIn() ? 'Đã đăng nhập. Sổ tay và câu đã sửa được đồng bộ.' : 'Chưa đăng nhập Google Drive.';
  $('#s-signin').hidden = !drive.configured() || drive.signedIn();
  $('#s-signout').hidden = !drive.signedIn();
}

function showSignIn(msg) {
  const again = drive.usedBefore();
  if (document.fullscreenElement) document.exitFullscreen();
  $('#empty').hidden = false;
  $('#empty-msg').textContent = !drive.configured()
    ? 'Thiếu Google Client ID (config.js).'
    : msg || (again ? 'Phiên Google 1 giờ đã hết.' : 'Đăng nhập để xem phim trong Drive.');
  $('#btn-signin').textContent = again ? 'Tiếp tục với Google' : 'Đăng nhập Google Drive';
  $('#btn-signin').hidden = !drive.configured();
  $('#empty-later').hidden = !seriesList.length;               // the other pages work without
}
$('#empty-later').onclick = () => { $('#empty').hidden = true; if (view === 'watch') go('home'); };

async function signIn() {
  try {
    // the page is up already: only the token is renewed, the page and the video keep going
    const up = src?.kind === 'drive' && seriesList.length;
    await drive.signIn('');
    settings.source = 'drive'; saveSettings();
    updateRenew();
    if (!up) { await start(); return; }
    $('#empty').hidden = true;
    const fresh = freshList();
    if (video.error && ep && view === 'watch' && !pending) await reloadVideo(true);       // playback stopped on the old token
    pullState();
    if (!pending) return;
    $('#stage').classList.add('loading');
    await fresh;                                     // the episode may have been replaced since
    if (pending) { const p = pending; pending = null; openEpisode(...p); } else $('#stage').classList.remove('loading');
  } catch (e) { handleError(e); }
}
// The page was opened from the copies on this device, or hours ago: look what is new on Drive. What is on screen stays.
async function freshList() {
  const before = { ...drive.ids }, changed = (n) => before[n]?.m !== drive.ids[n]?.m;
  try {
    await loadSeriesList();
    if (drive.old) return;
    for (const s of seriesList) {
      for (const e of s.episodes) if (changed(e.sub)) epCache.delete(key(s.series, e.id));
      if (changed(`${s.series}.vocab.json`)) delete vocab[s.series];
      if (changed(`${s.series}.thumbs.json`)) forgetThumbs(s.series);
    }
    series = seriesList.find((s) => s.series === series?.series) || seriesList[0];
    renderSeries(); showDue(); getVocab(series.series);
    if (view === 'home') renderHome();
    if (view === 'study') refreshStudy();
  } catch (e) { console.warn('list', e); }
}

async function start() {
  // pick a source: the saved choice, else this computer if serve.py answers, else Drive
  const localOk = await local.available();
  src = settings.source === 'drive' || (!localOk && drive.configured()) ? drive : local;
  if (!localOk && src === local) {
    $('#empty').hidden = false;
    $('#empty-msg').textContent = drive.configured()
      ? 'Vào ⚙ chọn Google Drive.'
      : 'Không thấy serve.py, chưa có Google Drive.';
    return;
  }
  try {
    await src.ready();
    await loadSeriesList();
  } catch (e) { handleError(e); return; }
  if (!seriesList.length && src === drive && !drive.signedIn()) { showSignIn(); return; }       // the browser has thrown the copies away
  $('#btn-signin').hidden = true;
  if (!seriesList.length) { $('#empty').hidden = false; $('#empty-msg').textContent = 'Chưa có phim nào.'; return; }
  $('#empty').hidden = true;
  const last = store.get('last', null);
  series = seriesList.find((s) => s.series === last?.[0]) || seriesList[0];
  renderSeries(); showDue();
  route();
  if (src.kind === 'drive') {
    pullState(); updateRenew();
    if (!drive.signedIn()) drive._loadGis().catch(() => {});
    if (navigator.onLine === false) toast('Đang không có mạng: học thẻ và sổ tay vẫn dùng được, xem phim thì chưa.', 5000);
  }
  getVocab(series.series);
}

window.addEventListener('DOMContentLoaded', () => {
  applyView();
  applyShiftLabel();
  renderNotebook(); showDue();
  setMode(settings.mode, true);
  requestAnimationFrame(tick);
  start();
});
