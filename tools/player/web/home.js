// Home screen: a big picture of what to watch now, rows of episodes to flick through, search,
// the episode card, and the "next episode" card at the end of a video.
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

function rowsOf(s) {
  const eps = s.episodes, P = new Map(eps.map((e) => [e, epProgress(s.series, e.id)]));
  const rows = [];
  const add = (title, list, kind = '') => list.length && rows.push({ title, list, kind });
  add('Xem tiếp', eps.filter((e) => started(P.get(e))).sort((a, b) => P.get(b).ts - P.get(a).ts).slice(0, 15), 'resume');
  const first = eps.indexOf(upNext(s).e);
  add('Chưa xem', eps.slice(first).filter((e) => !P.get(e).ts).slice(0, 12));
  const SIZE = 24;
  if (eps.length > 12) {
    for (let i = 0; i < eps.length; i += SIZE) {
      const part = eps.slice(i, i + SIZE);
      add(`Tập ${+part[0].id} đến ${+part.at(-1).id}`, part);
    }
    add('Ít thoại, dễ nghe', eps.filter((e) => (e.dur || 0) < 2000).sort((a, b) => a.lines - b.lines).slice(0, 12));
    add('Tập đặc biệt dài', eps.filter((e) => e.dur > 2000));
  } else add('Tất cả các tập', eps);
  add('Đã xem xong', eps.filter((e) => P.get(e).max >= DONE && !started(P.get(e))));
  return rows;
}

// ---------- drawing ----------
function cardHTML(s, e, kind = '') {
  const p = epProgress(s.series, e.id), bar = started(p) ? p.at : p.max >= DONE ? 1 : 0;
  const note = kind === 'resume' ? `Còn ${p.left} phút` : p.max >= DONE && !started(p) ? 'Đã xem' : minutes(e);
  return `<button class="ep-card" data-s="${esc(s.series)}" data-ep="${esc(e.id)}"${kind ? ` data-kind="${kind}"` : ''}>
    <span class="pic-box">${picHTML(s.series, e.id)}${kind === 'resume' ? '<svg class="go"><use href="#i-play"/></svg>' : ''}
      ${bar ? `<i class="pbar"><i style="width:${Math.round(bar * 100)}%"></i></i>` : ''}</span>
    <span class="cap"><b>${+e.id || esc(e.id)}. ${esc(epName(s, e))}</b><small>${note}</small></span></button>`;
}
const storyLines = (name) => name.split(' / ').map((x) => `<span>${esc(x)}</span>`).join('');

function renderHome() {
  const s = series || seriesList[0], box = $('#home');
  if (!s) return;
  const q = $('#search').value.trim();
  if (q) { renderSearch(s, q); return; }
  const top = box.dataset.series === s.series ? box.scrollTop : 0;      // redrawn after a sync: stay where we are
  const offs = [...box.querySelectorAll('.row-in')].map((r) => r.scrollLeft);
  const { e, resume } = upNext(s), p = epProgress(s.series, e.id);
  box.innerHTML = `
    <section class="hero" data-s="${esc(s.series)}" data-ep="${esc(e.id)}">
      <div class="hero-pic">${picHTML(s.series, e.id)}</div>
      <div class="hero-in">
        <p class="hero-no">${esc(s.series)}, tập ${+e.id || esc(e.id)}</p>
        <h1>${storyLines(epName(s, e))}</h1>
        ${e.desc ? `<p class="hero-desc">${esc(e.desc)}</p>` : ''}
        ${resume ? `<div class="hero-prog"><i class="pbar"><i style="width:${Math.round(p.at * 100)}%"></i></i><small>Còn ${p.left} phút</small></div>` : ''}
        <div class="row0"><button class="btn play" data-hero="play"><svg><use href="#i-play"/></svg>${resume ? 'Xem tiếp' : 'Xem'}</button>
          <button class="btn soft" data-hero="info"><svg><use href="#i-info"/></svg>Chi tiết</button></div>
      </div>
    </section>
    ${seriesList.length > 1 ? `<div class="series-pick">${seriesList.map((x) => `<button data-series="${esc(x.series)}" class="${x === s ? 'on' : ''}">${esc(x.series)}</button>`).join('')}</div>` : ''}
    ${rowsOf(s).map((r) => `<section class="ep-row"><h2>${esc(r.title)}</h2>
      <div class="row-wrap"><button class="arrow prev" tabindex="-1" aria-hidden="true"><svg><use href="#i-back"/></svg></button>
        <div class="row-in">${r.list.map((x) => cardHTML(s, x, r.kind)).join('')}</div>
        <button class="arrow next" tabindex="-1" aria-hidden="true"><svg><use href="#i-fwd"/></svg></button></div></section>`).join('')}`;
  box.dataset.series = s.series;
  fillPics(box);
  box.scrollTop = top;
  box.querySelectorAll('.row-in').forEach((r, i) => { r.scrollLeft = offs[i] || 0; });
}

// "bua tiec" finds "Bữa tiệc": compare without accents
const fold = (t) => t.normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/đ/g, 'd').replace(/Đ/g, 'D').toLowerCase();
function searchEpisodes(s, q) {
  const words = fold(q).split(/\s+/).filter(Boolean);
  if (words.length === 1 && /^\d+$/.test(words[0])) {
    const n = String(+words[0]);
    return s.episodes.filter((e) => String(+e.id).startsWith(n)).sort((a, b) => (+a.id === +n ? -1 : +b.id === +n ? 1 : +a.id - +b.id));
  }
  return s.episodes.filter((e) => { const t = fold(`${epName(s, e)} ${e.desc || ''}`); return words.every((w) => t.includes(w)); });
}
function renderSearch(s, q) {
  const hits = searchEpisodes(s, q), box = $('#home');
  box.innerHTML = `<section class="found"><h2>${hits.length ? `${hits.length} tập` : `Không có tập nào khớp “${esc(q)}”.`}</h2>
    ${hits.length ? '' : '<p class="muted">Thử tên bảo bối, tên nhân vật hoặc số tập, ví dụ: khăn thời gian, Dorami, 62.</p>'}
    <div class="grid">${hits.map((e) => cardHTML(s, e)).join('')}</div></section>`;
  delete box.dataset.series;
  fillPics(box);
  box.scrollTop = 0;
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
  $('#d-meta').textContent = [`Tập ${+e.id || e.id}`, going ? `còn ${p.left} phút` : minutes(e), `${e.lines} câu thoại`,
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
  const pick = ev.target.closest('[data-series]');
  if (pick) { series = seriesList.find((x) => x.series === pick.dataset.series); renderSeries(); renderHome(); }
});
$('#home').addEventListener('scroll', () => $('#topbar').classList.toggle('solid', $('#home').scrollTop > 40), { passive: true });
$('#btn-home').onclick = () => go('home');
// over the picture: leave fullscreen first when in it, else go home
$('#ovl-back').onclick = () => (document.fullscreenElement ? document.exitFullscreen() : go('home'));
$('#brand').onclick = (ev) => { ev.preventDefault(); $('#search').value = ''; go('home'); $('#home').scrollTop = 0; };
$('.nav').addEventListener('click', (ev) => { const b = ev.target.closest('[data-view]'); if (b && b.dataset.view !== view) go(b.dataset.view); });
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
  $('#nu-name').textContent = `${+e.id || e.id}. ${epName(s, e)}`;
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
