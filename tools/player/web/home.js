// Home screen: a big picture of what to watch now, what is under way, the series to choose from; the page of a series
// with all its episodes; search, the episode card, and the "next episode" card at the end of a video.
// Uses globals from app.js. Names and descriptions come from <Series>.index.json (name, desc),
// pictures from <Series>.thumbs.json (made by build_thumbs.py); both are optional.

// ---------- pictures ----------
const thumbSets = {};            // series -> promise of { episode id: data URL }
const thumbBlobs = new Map();    // 'series/id' -> blob URL
function thumbSet(s) {
  thumbSets[s] ||= src.json(`${s}.thumbs.json`).catch(() => { delete thumbSets[s]; return {}; });
  return thumbSets[s];
}
async function thumbURL(s, id) {
  const k = key(s, id);
  if (thumbBlobs.has(k)) return thumbBlobs.get(k);
  const data = (await thumbSet(s))[id];
  if (!data) return null;
  if (thumbBlobs.has(k)) return thumbBlobs.get(k);
  const [head, b64] = data.split(',');
  const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
  const url = URL.createObjectURL(new Blob([bytes], { type: head.slice(5, head.indexOf(';')) }));
  thumbBlobs.set(k, url);
  return url;
}
function forgetThumbs(s) {
  delete thumbSets[s];
  for (const [k, u] of thumbBlobs) if (k.startsWith(s + '/')) { URL.revokeObjectURL(u); thumbBlobs.delete(k); }
}
// a place for the picture; fillPics() puts it in once loaded. Without one the episode number shows.
const picHTML = (s, id) => `<span class="pic" data-pic="${esc(s)}/${esc(id)}"><b>${+id || esc(id)}</b></span>`;
function fillPics(root) {
  for (const el of root.querySelectorAll('[data-pic]')) {
    const [s, id] = el.dataset.pic.split('/');
    thumbURL(s, id).then((u) => {
      if (!u || el.querySelector('img')) return;
      const im = new Image(); im.alt = ''; im.decoding = 'async'; im.src = u; el.prepend(im);
    });
  }
}

// ---------- series facts ----------
// <Series>.index.json may say more than its short name: name ("Chibi Maruko-chan"), kind 'movie' (each "episode" is a film
// of its own, without a number) and cover, a picture for the home screen: the thumbs file of a series weighs megabytes.
const seriesTitle = (s) => s.name || s.series;
const isMovies = (s) => s.kind === 'movie';
const epNo = (s, e) => (isMovies(s) ? '' : `tập ${+e.id || e.id}`);
const epTitle = (s, e) => (isMovies(s) ? epName(s, e) : `${+e.id || e.id}. ${epName(s, e)}`);
const countOf = (s) => `${s.episodes.length} ${isMovies(s) ? 'phim' : 'tập'}`;
const lastSeen = (s) => Math.max(0, ...s.episodes.map((e) => epProgress(s.series, e.id).ts));
const recentFirst = () => seriesList.map((s) => [s, lastSeen(s)]).sort((a, b) => b[1] - a[1]).map(([s]) => s);

// ---------- episode facts ----------
const epName = (s, e) => e.name || e.title || `${s.series} ${e.id}`;
const DONE = 0.92;               // the ending song is not worth finishing
function epProgress(s, id) {
  const p = state.progress[key(s, id)];
  if (!p || p.del || !p.d) return { at: 0, max: 0, ts: 0, left: 0 };
  return { at: p.t / p.d, max: (p.max || p.t) / p.d, ts: p.ts || 0, left: Math.ceil((p.d - p.t) / 60) };
}
const started = (p) => p.at > 0.01 && p.at < DONE;
const minutes = (e) => (e.dur ? `${Math.max(1, Math.round(e.dur / 60))} phút` : `${e.lines} câu`);

// what the big picture offers: the episode in progress, else the one after the last finished, else the first
function upNext(s) {
  const eps = s.episodes;
  const seen = eps.map((e, i) => ({ e, i, p: epProgress(s.series, e.id) })).filter((x) => x.p.ts && x.p.at > 0.01).sort((a, b) => b.p.ts - a.p.ts);
  if (!seen.length) return { e: eps[0], resume: false };
  if (started(seen[0].p)) return { e: seen[0].e, resume: true };
  return { e: eps[seen[0].i + 1] || eps[0], resume: false };
}
const nextOf = (s, id) => s.episodes[s.episodes.findIndex((e) => e.id === id) + 1] || null;

const isDone = (p) => p.max >= DONE && !started(p);
// the home screen: what is under way in any series, then the next episodes of the series watched lately
function homeRows(order) {
  const rows = [], going = seriesList.flatMap((s) => s.episodes.map((e) => ({ s, e, p: epProgress(s.series, e.id) }))).filter((x) => started(x.p));
  if (going.length) rows.push({ title: 'Xem tiếp', kind: 'resume', list: going.sort((a, b) => b.p.ts - a.p.ts).slice(0, 15) });
  const lately = order.filter(lastSeen).slice(0, 3);
  for (const s of lately.length ? lately : order.slice(0, 1)) {
    const list = s.episodes.slice(s.episodes.indexOf(upNext(s).e)).filter((e) => !epProgress(s.series, e.id).ts).slice(0, 12);
    if (list.length) rows.push({ title: `${seriesTitle(s)}, chưa xem`, more: s, list: list.map((e) => ({ s, e })) });
  }
  return rows;
}
// the page of a series: its episodes in parts of a size that suits their number, then a few picks
function partsOf(s) {
  const eps = s.episodes, n = eps.length, P = new Map(eps.map((e) => [e, epProgress(s.series, e.id)])), parts = [];
  const add = (title, list, pick = true) => list.length && parts.push({ title, list, pick });
  const size = n <= 30 || isMovies(s) ? n : n <= 150 ? 24 : n <= 500 ? 50 : 100;
  for (let i = 0, to; i < n; i = to) {
    to = n - i < size * 1.5 ? n : i + size;            // a few left over belong to the last part
    const x = eps.slice(i, to); add(size === n ? 'Tất cả' : `${+x[0].id}–${+x.at(-1).id}`, x, false);
  }
  const left = eps.filter((e) => !P.get(e).ts), done = eps.filter((e) => isDone(P.get(e)));
  if (left.length < n) add('Chưa xem', left);
  add('Đã xem', done);
  if (n > 12 && !isMovies(s)) {
    const mid = eps.map((e) => e.dur || 0).sort((a, b) => a - b)[n >> 1] * 1.5;
    add('Ít thoại, dễ nghe', eps.filter((e) => (e.dur || 0) <= mid).sort((a, b) => a.lines - b.lines).slice(0, 24));
    add('Tập dài', eps.filter((e) => e.dur > mid));
  }
  return parts;
}

// ---------- drawing ----------
function cardHTML(s, e, kind = '', withSeries = false) {
  const p = epProgress(s.series, e.id), bar = started(p) ? p.at : p.max >= DONE ? 1 : 0;
  const note = kind === 'resume' ? `Còn ${p.left} phút` : isDone(p) ? 'Đã xem' : minutes(e);
  return `<button class="ep-card" data-s="${esc(s.series)}" data-ep="${esc(e.id)}"${kind ? ` data-kind="${kind}"` : ''}>
    <span class="pic-box">${picHTML(s.series, e.id)}${kind === 'resume' ? '<svg class="go"><use href="#i-play"/></svg>' : ''}
      ${bar ? `<i class="pbar"><i style="width:${Math.round(bar * 100)}%"></i></i>` : ''}</span>
    <span class="cap"><b>${esc(epTitle(s, e))}</b><small>${withSeries && seriesList.length > 1 ? `${esc(seriesTitle(s))}, ${note.toLowerCase()}` : note}</small></span></button>`;
}
function seriesCard(s) {
  const seen = s.episodes.filter((e) => epProgress(s.series, e.id).max >= DONE).length, first = s.episodes[0];
  return `<button class="s-card" data-show="${esc(s.series)}">${s.cover ? `<span class="pic"><img alt="" src="${esc(s.cover)}"></span>` : first ? picHTML(s.series, first.id) : '<span class="pic"></span>'}
    <span class="s-cap"><b>${esc(seriesTitle(s))}</b><small>${countOf(s)}${seen ? `, đã xem ${seen}` : ''}</small></span></button>`;
}
const storyLines = (name) => name.split(' / ').map((x) => `<span>${esc(x)}</span>`).join('');

// #phim/<series>: the page of one series. It shares the home screen's place, search box and scrolling
const shownSeries = () => { const [a, b] = decodeURIComponent(location.hash.slice(1)).split('/'); return (a === 'phim' && seriesList.find((s) => s.series === b)) || null; };
function showSeries(name) { delete pageTop['phim/' + name]; history.pushState({ shelf: 1 }, '', `#phim/${name}`); route(); }
function renderHome() {
  if (!seriesList.length) return;
  const q = $('#search').value.trim(), one = shownSeries();
  if (q) renderSearch(q); else if (one) renderSeriesPage(one); else renderShelves();
}
// redrawn after a sync, or come back to: each page stays where it was left
const pageTop = {};
function drawHome(name, html) {
  const box = $('#home'), same = box.dataset.page === name, top = pageTop[name] || 0;
  const offs = same ? [...box.querySelectorAll('.row-in')].map((r) => r.scrollLeft) : [];
  box.innerHTML = html;
  box.dataset.page = name;
  fillPics(box);
  box.scrollTop = top;
  box.querySelectorAll('.row-in').forEach((r, i) => { r.scrollLeft = offs[i] || 0; });
}
function renderShelves() {
  const order = recentFirst(), s = order[0], { e, resume } = upNext(s), p = epProgress(s.series, e.id);
  const row = (r) => `<section class="ep-row"><h2>${esc(r.title)}${r.more ? `<button class="more" data-show="${esc(r.more.series)}">Tất cả ${countOf(r.more)}</button>` : ''}</h2>
      <div class="row-wrap"><button class="arrow prev" tabindex="-1" aria-hidden="true"><svg><use href="#i-back"/></svg></button>
        <div class="row-in">${r.list.map((x) => cardHTML(x.s, x.e, r.kind, !r.more)).join('')}</div>
        <button class="arrow next" tabindex="-1" aria-hidden="true"><svg><use href="#i-fwd"/></svg></button></div></section>`;
  const rows = homeRows(order), going = rows.filter((r) => r.kind), next = rows.filter((r) => !r.kind);
  drawHome('home', `
    <section class="hero" data-s="${esc(s.series)}" data-ep="${esc(e.id)}">
      <div class="hero-pic">${picHTML(s.series, e.id)}</div>
      <div class="hero-in">
        <p class="hero-no">${esc([seriesTitle(s), epNo(s, e)].filter(Boolean).join(', '))}</p>
        <h1>${storyLines(epName(s, e))}</h1>
        ${e.desc ? `<p class="hero-desc">${esc(e.desc)}</p>` : ''}
        ${resume ? `<div class="hero-prog"><i class="pbar"><i style="width:${Math.round(p.at * 100)}%"></i></i><small>Còn ${p.left} phút</small></div>` : ''}
        <div class="row0"><button class="btn play" data-hero="play"><svg><use href="#i-play"/></svg>${resume ? 'Xem tiếp' : 'Xem'}</button>
          <button class="btn soft" data-hero="info"><svg><use href="#i-info"/></svg>Chi tiết</button></div>
      </div>
    </section>
    ${going.map(row).join('')}
    <section class="ep-row"><h2>Chọn phim</h2><div class="shelf">${order.map(seriesCard).join('')}</div></section>
    ${next.map(row).join('')}`);
}
const partPicked = {};           // series -> title of the part looked at, until the page is closed
function renderSeriesPage(s) {
  const parts = partsOf(s), { e, resume } = upNext(s), seen = s.episodes.filter((x) => epProgress(s.series, x.id).max >= DONE).length;
  const part = parts.find((x) => x.title === partPicked[s.series]) || parts.find((x) => !x.pick && x.list.includes(e)) || parts[0];
  drawHome('phim/' + s.series, `<section class="found s-page">
    <header class="s-head"><button class="ib" data-shelf="back" title="Mọi phim"><svg><use href="#i-back"/></svg></button>
      <div><h1>${esc(seriesTitle(s))}</h1><p class="muted">${countOf(s)}${seen ? `, đã xem ${seen}` : ''}</p></div>
      <button class="btn play" data-shelf="play" data-s="${esc(s.series)}" data-ep="${esc(e.id)}"><svg><use href="#i-play"/></svg>${resume ? 'Xem tiếp' : 'Xem'} ${epNo(s, e)}</button></header>
    ${parts.length > 1 ? `<div class="row-in parts">${parts.map((x, i) => `${x.pick && !parts[i - 1]?.pick && i ? '<i></i>' : ''}<button data-part="${esc(x.title)}" aria-pressed="${x === part}">${esc(x.title)}</button>`).join('')}</div>` : ''}
    <div class="grid">${part.list.map((x) => cardHTML(s, x)).join('')}</div></section>`);
}

// "bua tiec" finds "Bữa tiệc": compare without accents
const fold = (t) => t.normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/đ/g, 'd').replace(/Đ/g, 'D').toLowerCase();
function searchEpisodes(s, q) {
  const words = fold(q).split(/\s+/).filter(Boolean);
  if (words.length === 1 && /^\d+$/.test(words[0])) {
    if (isMovies(s)) return [];
    const n = String(+words[0]);
    return s.episodes.filter((e) => String(+e.id).startsWith(n)).sort((a, b) => (+a.id === +n ? -1 : +b.id === +n ? 1 : +a.id - +b.id));
  }
  return s.episodes.filter((e) => { const t = fold(`${epName(s, e)} ${e.desc || ''}`); return words.every((w) => t.includes(w)); });
}
function renderSearch(q) {
  const hits = recentFirst().flatMap((s) => searchEpisodes(s, q).map((e) => cardHTML(s, e, '', true)));
  const named = seriesList.filter((s) => fold(`${seriesTitle(s)} ${s.series}`).includes(fold(q)));       // "maruko": the series itself
  drawHome('search', `<section class="found"><h2>${hits.length ? `${hits.length} kết quả` : named.length ? 'Phim' : `Không có tập nào khớp “${esc(q)}”.`}</h2>
    ${hits.length || named.length ? '' : '<p class="muted">Thử tên phim, tên bảo bối, tên nhân vật hoặc số tập, ví dụ: khăn thời gian, Dorami, 62.</p>'}
    ${named.length ? `<div class="shelf">${named.map(seriesCard).join('')}</div>` : ''}
    <div class="grid">${hits.join('')}</div></section>`);
  $('#home').scrollTop = 0;
}

// ---------- episode card (details) ----------
let detail = null;               // { s, e }
function openDetail(sName, id) {
  const s = seriesList.find((x) => x.series === sName), e = s?.episodes.find((x) => x.id === id);
  if (!e) return;
  detail = { s, e };
  const p = epProgress(sName, id), going = started(p);
  $('#d-pic').removeAttribute('src');
  thumbURL(sName, id).then((u) => { if (u && detail?.e === e) $('#d-pic').src = u; });
  $('#d-name').innerHTML = storyLines(epName(s, e));
  $('#d-play span').textContent = going ? 'Xem tiếp' : 'Xem';
  $('#d-again').hidden = !going;
  $('#d-prog').hidden = !going;
  $('#d-prog i').style.width = `${Math.round(p.at * 100)}%`;
  $('#d-meta').textContent = [isMovies(s) ? '' : `Tập ${+e.id || e.id}`, going ? `còn ${p.left} phút` : minutes(e), `${e.lines} câu thoại`,
    e.vi ? 'có phụ đề Việt' : 'chưa có phụ đề Việt', p.max >= DONE ? 'đã xem' : ''].filter(Boolean).join(', ');
  $('#d-desc').textContent = e.desc || '';
  showLayer('detail');
  $('#detail .card').scrollTop = 0;
  $('#d-play').focus({ preventScroll: true });
}
const closeDetail = () => { $('#detail').hidden = true; detail = null; };
function watch(sName, id, { mode = 'watch', t = null } = {}) {
  closeDetail();
  setMode(mode, true);
  openEpisode(sName, id, t, mode === 'watch');
}
$('#detail').addEventListener('click', (ev) => {
  if (ev.target.id === 'detail' || ev.target.closest('#d-close')) { closeDetail(); return; }
  const go = ev.target.closest('[data-go]');
  if (!detail) return;
  const { s, e } = detail;
  if (ev.target.closest('#d-learn')) { closeDetail(); goStudy(`/${s.series}/${e.id}`); return; }
  if (go) watch(s.series, e.id, { mode: go.dataset.go });
  else if (ev.target.closest('#d-play')) watch(s.series, e.id);
  else if (ev.target.closest('#d-again')) watch(s.series, e.id, { t: 0 });
});

// ---------- events ----------
$('#home').addEventListener('click', (ev) => {
  const card = ev.target.closest('.ep-card');
  if (card) {
    if (card.dataset.kind === 'resume') watch(card.dataset.s, card.dataset.ep); else openDetail(card.dataset.s, card.dataset.ep);
    return;
  }
  const hero = ev.target.closest('[data-hero]');
  if (hero) {
    const { s, ep: id } = hero.closest('.hero').dataset;
    if (hero.dataset.hero === 'play') watch(s, id); else openDetail(s, id);
    return;
  }
  const arrow = ev.target.closest('.arrow');
  if (arrow) {
    const r = arrow.parentElement.querySelector('.row-in');
    r.scrollBy({ left: (arrow.classList.contains('next') ? 1 : -1) * r.clientWidth * 0.85, behavior: 'smooth' });
    return;
  }
  const show = ev.target.closest('[data-show]');
  if (show) { $('#search').value = ''; showSeries(show.dataset.show); return; }
  const part = ev.target.closest('[data-part]');
  if (part) { const { series: s } = shownSeries(); partPicked[s] = part.dataset.part; delete pageTop['phim/' + s]; renderHome(); return; }
  const shelf = ev.target.closest('[data-shelf]');
  if (!shelf) return;
  if (shelf.dataset.shelf === 'play') watch(shelf.dataset.s, shelf.dataset.ep);
  else if (history.state?.shelf) history.back(); else go('home');
});
$('#home').addEventListener('scroll', () => {
  const box = $('#home');
  $('#topbar').classList.toggle('solid', box.scrollTop > 40);
  if (view === 'home' && box.dataset.page) pageTop[box.dataset.page] = box.scrollTop;
}, { passive: true });
$('#btn-home').onclick = () => go('home');
// over the picture: leave fullscreen first when in it, else go home
$('#ovl-back').onclick = () => (document.fullscreenElement ? document.exitFullscreen() : go('home'));
$('#brand').onclick = (ev) => { ev.preventDefault(); $('#search').value = ''; delete pageTop.home; go('home'); };
$('.nav').addEventListener('click', (ev) => { const b = ev.target.closest('[data-view]'); if (b && (b.dataset.view !== view || shownSeries())) go(b.dataset.view); });
$('#search').addEventListener('input', () => { if (view !== 'home') go('home'); else renderHome(); });
$('#search').addEventListener('keydown', (ev) => { if (ev.key === 'Escape') { ev.target.value = ''; ev.target.blur(); renderHome(); } });

// ---------- next episode, offered when a video ends ----------
let nuTimer = null, nuNext = null;
function hideNextUp() { clearInterval(nuTimer); nuNext = null; $('#nextup').hidden = true; }
video.addEventListener('ended', () => {
  if (!ep || view !== 'watch' || settings.mode !== 'watch') return;
  const s = seriesList.find((x) => x.series === ep.series), e = s && nextOf(s, ep.id);
  if (!e) return;
  hideNextUp();
  nuNext = [s.series, e.id];
  $('#nu-name').textContent = epTitle(s, e);
  $('#nu-pic').removeAttribute('src');
  thumbURL(s.series, e.id).then((u) => { if (u) $('#nu-pic').src = u; });
  let left = 10;
  const say = () => { $('#nu-count').textContent = `Tập tiếp theo sau ${left} giây`; };
  say(); $('#nextup').hidden = false;
  nuTimer = setInterval(() => { left -= 1; if (left <= 0) playNext(); else say(); }, 1000);
});
function playNext() { const n = nuNext; hideNextUp(); if (n) openEpisode(n[0], n[1], null, true); }
$('#nu-go').onclick = playNext;
$('#nu-stop').onclick = hideNextUp;
video.addEventListener('play', hideNextUp);
video.addEventListener('seeking', () => { if (!video.ended) hideNextUp(); });
