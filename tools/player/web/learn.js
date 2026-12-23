// "Học": learn the words and grammar of an episode before watching it, a JLPT level, or the saved words.
// 1. skim: twelve at a time, tap the ones you do not know; the rest count as known and lose their label under the subtitles
// 2. cards: ten unknown words and two grammar patterns a round, the ones heard most first
// 3. review: a card comes back after 1, 3, 7, 16, 35, 90 days, then it is known
// Uses globals from app.js, gloss.js and home.js.
// state.learn: word key (lemma|reading) or 'g:' + grammar id ->
//   {k: 1} known | {n: 1} not known, waiting | {p: step, d: day, f: first day, s, ep, i} being learned, asked again on day d, sentence i of episode ep
const STEPS = [1, 3, 7, 16, 35, 90];
const PAGE_SIZE = 12, NEW_WORDS = 10, NEW_GRAMMAR = 2;
const isGrammar = (k) => k.startsWith('g:');
function statusOf(k) {
  const e = learnEntry(k);
  if (!e) return state.words[k] && !state.words[k].del ? 'new' : 'unseen';        // ☆ = wants to learn it
  return e.k ? 'known' : e.n ? 'new' : 'learning';
}
function answer(it, ok) {
  const e = learnEntry(it.k), p = ok ? (e?.p || 0) + 1 : 0;
  if (p > STEPS.length) { setLearn([[it.k, { k: 1 }]]); return; }
  setLearn([[it.k, { p, d: dayNo() + (p ? STEPS[p - 1] : 0), s: it.s, ep: it.ep, i: it.i, f: e?.p != null ? e.f : dayNo() }]]);
}
const learnedToday = () => live('learn').filter(([, e]) => e.f === dayNo()).length;
const MANY = 50;               // so many reviews are enough for a day: no new cards on top

// ---------- pools: what can be learned from an episode, a level, the saved words ----------
// item: {k, s, b: word, r: reading, m: meaning, hv: Sino-Vietnamese, lv: 'N4' | '', n: times heard, ep, i: a sentence with it}
const episodesOf = (v) => v.e ?? v.ex?.length ?? 0;           // files made before `e` was added: up to 3 examples, each from another episode
function wordItem(s, k) {
  const v = vocab[s]?.[k] || {}, w = state.words[k] || {};
  return { k, s, b: v.b || w.b || k.split('|')[0], r: hasKanji(v.b || w.b || k) ? v.r || w.r || '' : '', m: v.m || w.m || '', hv: hanViet(v.hv), lv: v.lv ? LEVELS[5 - v.lv] : '', n: v.n || 0 };
}
function grammarItem(s, k) {
  const d = seriesList.find((x) => x.series === s)?.grammar?.[k.slice(2)];
  return d && { k, s, b: d.name, r: '', m: d.short || d.vi, vi: d.vi, lv: d.level, n: d.n || 0 };
}
// the sentence shown on a card: translated, neither one word nor a speech
function sentenceCost(line) {
  const n = plain(line, '').length;
  return Math.abs(n - 14) + (line.vi ? 0 : 60) + (/[♪♬]/.test(plain(line, '')) ? 20 : 0);
}
function episodePool(s, data) {
  const v = vocab[s] || {}, defs = seriesList.find((x) => x.series === s)?.grammar || {}, min = rank(settings.level);
  const total = seriesList.find((x) => x.series === s)?.episodes.length || 1, found = new Map();
  const hit = (k, i) => {
    const f = found.get(k) || { n: 0, i, cost: Infinity }, c = sentenceCost(data.lines[i]);
    f.n++; if (c < f.cost) { f.cost = c; f.i = i; }
    found.set(k, f);
  };
  data.lines.forEach((line, i) => {
    const quiet = grammarWords(line);
    line.t.forEach((t, ti) => { if (v[t.l]?.m && isStudyWord(t) && !quiet.has(ti)) hit(t.l, i); });
    for (const id of new Set((line.gs || []).map((g) => g[0]))) if (defs[id]) hit('g:' + id, i);
  });
  const out = [];
  for (const [k, f] of found) {
    const it = isGrammar(k) ? grammarItem(s, k) : wordItem(s, k), all = isGrammar(k) ? 0 : episodesOf(v[k]);
    if (it.lv && rank(it.lv) < min) continue;
    // a word of one episode, or on no JLPT list, is only worth a card when this episode keeps saying it
    if (!isGrammar(k) && !((it.lv && all >= 2) || f.n >= 4 || statusOf(k) === 'new')) continue;
    out.push({ ...it, n: f.n, ep: data.id, i: f.i, score: f.n * 3 + (30 * all) / total });
  }
  return out.sort((a, b) => b.score - a.score);
}
function levelPool(s, level) {
  const out = [];
  for (const [k, v] of Object.entries(vocab[s] || {})) {
    if (v.lv !== 5 - rank(level) || !v.m || !v.e) continue;
    out.push({ ...wordItem(s, k), exs: v.ex, score: v.e + v.n / 1e5 });
  }
  for (const [id, d] of Object.entries(seriesList.find((x) => x.series === s)?.grammar || {})) {
    if (d.level === level && d.n) out.push({ ...grammarItem(s, 'g:' + id), exs: d.ex || [], score: d.n });
  }
  return out.sort((a, b) => b.score - a.score);
}
const savedPool = () => live('words').sort((a, b) => b[1].ts - a[1].ts)
  .map(([k, w]) => ({ ...wordItem(w.s, k), ep: w.ep, i: w.i }));
const dueItems = () => dueKeys().map((k) => {
  const { s, ep: id, i } = state.learn[k], it = isGrammar(k) ? grammarItem(s, k) : wordItem(s, k);
  return it && { ...it, ep: id, i };
}).filter(Boolean);
// one round of new cards, a pattern after every few words
function newRound(items) {
  const wait = items.filter((x) => statusOf(x.k) === 'new');
  const words = wait.filter((x) => !isGrammar(x.k)).slice(0, NEW_WORDS), gram = wait.filter((x) => isGrammar(x.k)).slice(0, NEW_GRAMMAR);
  gram.forEach((g, i) => words.splice(Math.min(words.length, 4 + i * 5), 0, g));
  return words;
}
function tally(items) {
  const c = { known: 0, learning: 0, new: 0, unseen: 0 };
  for (const it of items) c[statusOf(it.k)]++;
  return c;
}

// the line of a card and where the word sits in it. Files get rebuilt and lines move: look the word up again when it did.
async function sentenceOf(it) {
  const inLine = (line) => (!line ? -1 : isGrammar(it.k) ? (line.gs || []).findIndex((g) => g[0] === it.k.slice(2)) : line.t.findIndex((t) => t.l === it.k && !t.sp));
  const exs = it.exs || (isGrammar(it.k) ? seriesList.find((x) => x.series === it.s)?.grammar?.[it.k.slice(2)]?.ex : vocab[it.s]?.[it.k]?.ex) || [];
  for (const [id, i] of [...(it.ep ? [[it.ep, it.i]] : []), ...exs]) {
    let d; try { d = await getEpisode(it.s, id); } catch { continue; }          // not on this device and no Google session, or no network: another example, else a card without one
    let at = i;
    if (inLine(d.lines[at]) < 0) at = d.lines.findIndex((l) => inLine(l) >= 0);
    if (at < 0) continue;
    const line = d.lines[at], x = inLine(line);
    Object.assign(it, { ep: id, i: at });
    const [from, to] = isGrammar(it.k) ? line.gs[x].slice(1) : [x, x + 1];
    return { d, line, from, to };
  }
  return null;
}
function sentenceHTML({ line, from, to }, furi) {
  return line.t.map((t, i) => {
    if (t.br) return '<br>';
    if (t.sp) return '';
    const h = furi ? t.p.map(([x, rb]) => (rb ? `<ruby>${esc(x)}<rt>${esc(rb)}</rt></ruby>` : esc(x))).join('') : esc(surf(t));
    return i >= from && i < to ? `<mark>${h}</mark>` : h;
  }).join('');
}

// ---------- pages ----------
// #hoc | #hoc/on (review) | #hoc/<series>/<id> | #hoc/cap/N4 | #hoc/luu, each pool also with /luot, /luot-np (skim) and /the (cards)
let studyRun = 0, page = null;        // page: what #study shows {kind: 'home' | 'pool' | 'skim' | 'cards' | 'end', …}
const study = $('#study');
function goStudy(path) { history.pushState({ study: 1 }, '', '#hoc' + path); route(); }
function studyUp() {
  if (history.state?.study) { history.back(); return; }
  history.replaceState(null, '', '#hoc' + (page?.kind === 'pool' || !page?.base ? '' : page.base)); route();
}
function leaveStudy() { clipStop(true); page = null; }
const refreshStudy = () => { if (view === 'study' && (!page || page.kind === 'home' || page.kind === 'pool')) route(); };
function draw(html, top = true) { study.innerHTML = html; if (top) study.scrollTop = 0; fillPics(study); }
const backBtn = (x) => `<button class="ib" data-do="up" title="${x ? 'Dừng' : 'Quay lại'}"><svg><use href="#i-${x ? 'close' : 'back'}"/></svg></button>`;

async function renderStudy(parts) {
  const me = ++studyRun, old = page;
  clipStop(); $('#empty').hidden = true;
  const s = (series || seriesList[0]).series;
  if (!old) draw('<div class="st"><p class="muted">Đang tải…</p></div>');
  try {
    if (!parts.length) { await needVocab(s); if (me === studyRun) homePage(s, old?.kind !== 'home'); return; }
    if (parts[0] === 'on') {
      await Promise.all([...new Set(dueKeys().map((k) => state.learn[k].s))].map(needVocab));
      if (me === studyRun) startCards({ base: '', title: 'Ôn tập', items: dueItems(), review: true });
      return;
    }
    const pool = await loadPool(s, parts);
    if (me !== studyRun) return;
    const act = parts[pool.base.split('/').length - 1];
    if (act === 'luot' || act === 'luot-np') startSkim(pool, act === 'luot-np');
    else if (act === 'the') startCards({ ...pool, all: pool.items, items: newRound(pool.items) });
    else poolPage(pool, old?.kind !== 'pool' || old.base !== pool.base);
  } catch (e) {
    if (me !== studyRun) return;
    page = null;
    draw('<div class="st end"><p class="muted">Chưa tải được dữ liệu từ vựng.</p><div class="row0"><button class="btn soft" data-do="retry">Thử lại</button></div></div>');
    handleError(e);
  }
}
async function loadPool(s, [a, b]) {
  if (a === 'luu') {
    await Promise.all([...new Set(live('words').map(([, w]) => w.s))].filter((x) => seriesList.some((S) => S.series === x)).map(needVocab));
    return { base: '/luu', title: 'Từ đã lưu', items: savedPool(), saved: true };
  }
  if (a === 'cap' && LEVELS.includes(b)) { await needVocab(s); return { base: `/cap/${b}`, title: `Cấp ${b}`, items: levelPool(s, b), level: b }; }
  const S = seriesList.find((x) => x.series === a), e = S?.episodes.find((x) => x.id === b);
  if (!e) throw new Error(`Không có tập ${a} ${b}`);
  const [data] = await Promise.all([getEpisode(a, b), needVocab(a)]);
  return { base: `/${a}/${b}`, title: isMovies(S) ? seriesTitle(S) : `Tập ${+b || b}`, name: epName(S, e), items: episodePool(a, data), s: a, id: b };
}

function homePage(s, top) {
  page = { kind: 'home' };
  const due = dueKeys().length, S = seriesList.find((x) => x.series === s), first = S.episodes.indexOf(upNext(S).e);
  const next = live('learn').filter(([, e]) => e.d > dayNo()).map(([, e]) => e.d), day = next.length ? Math.min(...next) : 0;
  const rowAt = study.querySelector('.row-in')?.scrollLeft || 0;
  const bar = (items) => { const c = tally(items), n = items.length || 1; return `<i class="mix"><i class="k" style="width:${(100 * c.known) / n}%"></i><i class="l" style="width:${(100 * c.learning) / n}%"></i></i><small>${c.known}/${items.length} đã biết</small>`; };
  const levels = LEVELS.map((lv) => [lv, levelPool(s, lv)]).filter(([, x]) => x.length), saved = savedPool();
  draw(`<div class="st">
    <section class="st-due ${due ? '' : 'none'}"><div><h1>${due ? `${due} thẻ cần ôn hôm nay` : 'Hôm nay không có thẻ cần ôn'}</h1>
      <p class="muted">${due > MANY ? 'Hôm nay nhiều thẻ, chỉ cần ôn thôi, từ mới để mai.' : due ? 'Ôn trước rồi hãy học từ mới.' : day ? `Lượt ôn tới: ${day - dayNo() === 1 ? 'ngày mai' : `${day - dayNo()} ngày nữa`}, ${next.filter((x) => x === day).length} thẻ.` : 'Chọn một tập để bắt đầu. Thẻ đã học sẽ tự quay lại đây để ôn.'}</p></div>
      ${due ? '<button class="btn play" data-go="/on">Ôn ngay</button>' : ''}</section>
    ${seriesList.length > 1 ? `<div class="series-pick">${seriesList.map((x) => `<button data-series="${esc(x.series)}" class="${x === S ? 'on' : ''}">${esc(seriesTitle(x))}</button>`).join('')}</div>` : ''}</div>
    <section class="ep-row"><h2>Học theo ${isMovies(S) ? 'phim' : 'tập'}</h2><div class="row-wrap"><div class="row-in">${S.episodes.slice(first, first + 24).map((e) => cardHTML(S, e)).join('')}</div></div></section>
    <div class="st"><p class="muted small st-tip">Tập khác: mở tập đó ở trang Phim rồi bấm “Học từ”.</p>
    <h2>Bộ từ riêng</h2><div class="st-decks">
      <button data-go="/luu"><b>☆</b><span>Từ đã lưu</span>${saved.length ? bar(saved) : '<small>Chưa có từ nào</small>'}</button>
      ${levels.map(([lv, x]) => `<button data-go="/cap/${lv}"><b>${lv}</b><span>Mọi từ và ngữ pháp trong phim</span>${bar(x)}</button>`).join('')}</div></div>`, top);
  const row = study.querySelector('.row-in'); if (row) row.scrollLeft = rowAt;
}

const LOOKS = [['known', 'đã biết'], ['learning', 'đang học'], ['new', 'chưa biết'], ['unseen', 'chưa lướt']];
function poolPage(pool, top) {
  page = { kind: 'pool', ...pool };
  const { items } = pool, c = tally(items), n = items.length || 1, round = newRound(items);
  const left = (g) => items.filter((x) => isGrammar(x.k) === g && statusOf(x.k) === 'unseen').length, w = left(false), g = left(true);
  const due = dueKeys().length;
  const list = items.filter((x) => ['learning', 'new'].includes(statusOf(x.k)));
  const step = (title, text, btns) => `<li><div><b>${title}</b><p class="muted">${text}</p></div><div class="row0">${btns}</div></li>`;
  draw(`<div class="st">
    <header class="st-head">${backBtn()}${pool.id ? picHTML(pool.s, pool.id) : ''}<div><h1>${esc(pool.title)}</h1>${pool.name ? `<p class="muted">${esc(pool.name)}</p>` : ''}</div></header>
    ${items.length ? `<div class="mix big">${LOOKS.map(([k]) => `<i class="${k[0]}" style="width:${(100 * c[k]) / n}%"></i>`).join('')}</div>
    <p class="mix-key">${LOOKS.filter(([k]) => c[k]).map(([k, t]) => `<span class="${k[0]}">${c[k]} ${t}</span>`).join('')}</p>
    ${pool.id ? `<p class="muted small">Từ và ngữ pháp ${settings.level} trở lên. Đổi cấp trong ⚙.</p>` : ''}
    <ol class="st-steps">
      ${pool.saved ? '' : step('Lướt qua', w + g ? `Chạm những gì chưa biết. Còn ${[w && `${w} từ`, g && `${g} mẫu ngữ pháp`].filter(Boolean).join(' và ')}, dừng lúc nào cũng được.` : 'Đã lướt hết.',
        `${w ? `<button class="btn ${round.length ? 'soft' : 'play'}" data-go="${pool.base}/luot">Lướt từ</button>` : ''}${g ? `<button class="btn soft" data-go="${pool.base}/luot-np">Lướt ngữ pháp</button>` : ''}`)}
      ${step('Học thẻ', round.length ? `${c.new} mục chưa biết, mục hay gặp học trước. Mỗi ngày một lượt là đủ, không cần học hết mới xem phim.` : w + g && !pool.saved ? 'Lướt qua trước để biết cần học gì.' : 'Không còn mục nào chưa biết.',
        `${round.length ? `<button class="btn play" data-go="${pool.base}/the">Học ${round.length} thẻ</button>` : ''}${due ? `<button class="btn soft" data-go="/on">Ôn ${due} thẻ đến hạn</button>` : ''}`)}
      ${pool.id ? step('Xem phim', 'Từ đã biết không hiện nghĩa nữa, từ đang học có màu vàng.', `<button class="btn soft" data-do="watch"><svg><use href="#i-play"/></svg>Xem tập này</button>`) : ''}
    </ol>
    <div class="st-list-h"><h2>${list.length ? 'Chưa biết và đang học' : ''}</h2>${c.known < items.length ? `<button class="btn small" data-do="anki" title="Mọi mục chưa thuộc, kèm câu trong phim"><svg><use href="#i-down"/></svg>Anki: ${items.length - c.known} mục</button>` : ''}</div>
    <ul class="st-list">${list.slice(0, 300).map((x) => `<li><button data-k="${esc(x.k)}"><span class="nw">${esc(x.b)}</span><span class="nr">${esc(x.r)}</span><span class="hv">${esc(x.hv)}</span><span class="nm">${esc(x.m)}</span>
      ${statusOf(x.k) === 'learning' ? '<i title="Đang học"></i>' : ''}</button></li>`).join('')}</ul>`
    : `<p class="muted">${pool.saved ? 'Chưa có từ nào. Đang xem phim, bấm một từ rồi bấm ☆.' : 'Không có từ nào ở cấp này.'}</p>`}</div>`, top);
}

// ---------- skim ----------
function startSkim(pool, gram) {
  const list = pool.items.filter((x) => isGrammar(x.k) === gram && statusOf(x.k) === 'unseen');
  // a word looked up before is most likely not known: already ticked, one tap takes it back
  page = { kind: 'skim', ...pool, list, at: 0, gram, pick: new Set(list.filter((x) => state.history[x.k] && !state.history[x.k].del).map((x) => x.k)), show: false };
  drawSkim();
}
function drawSkim() {
  const p = page, part = p.list.slice(p.at, p.at + PAGE_SIZE), what = p.gram ? 'mẫu' : 'từ';
  const got = p.gram ? 0 : p.list.slice(0, p.at).filter((x) => p.pick.has(x.k)).length;      // enough for a round: say so, 300 words in one go is no fun
  if (!part.length) { skimEnd(); return; }
  draw(`<div class="st skim"><header class="st-head">${backBtn(true)}<div><h1>Chạm ${what} cậu chưa biết</h1>
      <p class="muted">${got >= NEW_WORDS ? `Đã có ${got} từ chưa biết, đủ cho hôm nay. <button class="known" data-do="learn">Học luôn</button>` : `${what[0].toUpperCase() + what.slice(1)} không chạm được tính là đã biết.`}</p></div>
      <button class="btn small ${p.show ? 'on' : ''}" data-do="show" aria-pressed="${p.show}">Hiện nghĩa</button></header>
    <div class="tiles ${p.gram ? 'g' : ''} ${p.show ? 'show' : ''}">${part.map((x) => `<button class="tile" data-pick="${esc(x.k)}" aria-pressed="${p.pick.has(x.k)}">
      <span class="tr">${esc(x.r)}</span><b lang="ja">${esc(x.b)}</b><span class="tm">${esc(isGrammar(x.k) ? x.m : shortMeaning(x.m))}</span>${x.hv ? `<span class="tm hv">${esc(x.hv)}</span>` : ''}</button>`).join('')}</div>
    <footer class="st-foot"><button class="btn ghost" data-do="skim-prev" ${p.at ? '' : 'disabled'}>Trang trước</button>
      <span class="muted small">${p.at / PAGE_SIZE + 1}/${Math.ceil(p.list.length / PAGE_SIZE)}</span>
      <button class="btn play" data-do="skim-next"></button></footer></div>`);
  skimCount();
}
const skimPart = () => page.list.slice(page.at, page.at + PAGE_SIZE);
function skimCount() {
  const n = skimPart().filter((x) => page.pick.has(x.k)).length;
  study.querySelector('[data-do=skim-next]').textContent = n ? `Tiếp, ${n} chưa biết` : 'Biết hết, tiếp';
}
function skimEnd() {
  const p = page, n = p.pick.size, gram = p.gram ? 0 : p.items.filter((x) => isGrammar(x.k) && statusOf(x.k) === 'unseen').length;
  page = { ...p, kind: 'end' };
  draw(`<div class="st end"><h1>Đã lướt xong ${p.list.length} ${p.gram ? 'mẫu ngữ pháp' : 'từ'}</h1><p class="muted">${n ? `${n} ${p.gram ? 'mẫu' : 'từ'} chưa biết.${n > NEW_WORDS ? ' Không cần học hết mới xem phim: mỗi ngày một lượt, từ hay gặp học trước.' : ''}` : 'Cậu biết hết rồi.'}</p>
    <div class="row0">${newRound(p.items).length ? `<button class="btn play" data-do="learn">Học luôn ${newRound(p.items).length} thẻ</button>` : ''}${gram ? `<button class="btn soft" data-do="skim-gram">Lướt ${gram} mẫu ngữ pháp</button>` : ''}<button class="btn soft" data-do="up">Quay lại</button></div></div>`);
}

// ---------- cards ----------
function startCards(o) {
  page = { kind: 'cards', ...o, queue: [...o.items], total: o.items.length, done: 0, again: new Set(), open: false, undo: null };
  if (!page.total) { cardsEnd(); return; }
  drawCard();
}
const undoBtn = (p) => (p.undo ? '<button class="btn small" data-do="undo" title="Lấy lại thẻ vừa chấm (phím Z)">Hoàn tác</button>' : '');
// a wrong tap on the last card: the card comes back, open, as it was before
function undo() {
  const p = page, u = p?.undo; if (!u) return;
  state.learn[u.k] = u.entry ? { ...u.entry, ts: Date.now() } : { del: 1, ts: Date.now() }; changed();
  page = { ...p, kind: 'cards', queue: u.queue, done: u.done, again: u.again, undo: null };
  drawCard().then(() => { if (page?.kind === 'cards' && page.queue[0]?.k === u.k) flip(); });
}
async function drawCard() {
  const p = page, it = p.queue[0], me = studyRun;
  if (!it) { cardsEnd(); return; }
  clipStop();
  p.open = false; p.sent = null;
  draw(`<div class="st cards"><header class="st-head">${backBtn(true)}<div class="bar"><i style="width:${(100 * p.done) / p.total}%"></i></div><span class="muted small">${p.done}/${p.total}</span>${undoBtn(p)}</header>
    <article class="fc" data-do="flip"><p class="fc-top">${it.lv ? `<span class="chip">${it.lv}</span>` : ''}${isGrammar(it.k) ? '<span class="chip dim">Ngữ pháp</span>' : ''}</p>
      <div class="fc-w ${isGrammar(it.k) ? 'g' : ''}" lang="ja"><span class="fc-r"></span><b>${esc(it.b)}</b><span class="hv"></span></div>
      <div class="fc-m"></div><div class="fc-s ja" lang="ja"></div><div class="fc-v vi"></div><div class="fc-clip"><div class="row0" hidden>${isGrammar(it.k) ? '' : '<button class="btn small" data-do="sound" title="Phím R"><svg><use href="#i-volume"/></svg>Nghe từ</button>'}<button class="btn small" data-do="clip" title="Phím V" hidden><svg><use href="#i-play"/></svg>Nghe ví dụ</button></div></div></article>
    <footer class="st-foot"><button class="btn play wide" data-do="flip">Lật thẻ</button></footer></div>`);
  let sent = null;
  p.load = sentenceOf(it).catch((e) => { handleError(e); return null; });
  sent = await p.load;
  if (page !== p || p.queue[0] !== it || me !== studyRun) return;
  p.sent = sent;
  fillCard();
  if (sent && !p.open) loadClip(true).catch(() => {});      // the picture is there when the card is turned
}
function fillCard() {
  const p = page, it = p.queue[0], q = (c) => study.querySelector(c);
  if (p.sent) q('.fc-s').innerHTML = sentenceHTML(p.sent, p.open);
  if (!p.open) return;
  q('.fc').classList.add('open'); q('.fc-clip .row0').hidden = false;
  q('.fc-r').textContent = it.r; q('.fc-w .hv').textContent = it.hv || '';
  q('.fc-m').innerHTML = `${esc(it.m)}${it.vi && it.vi !== it.m ? `<small>${esc(it.vi)}</small>` : ''}`;
  if (!p.sent) return;
  q('.fc-v').textContent = p.sent.line.vi || '';
  if (q('.fc-clip video')) return;
  q('[data-do=clip]').hidden = false;
  q('.fc-clip').append(clip); loadClip(true).catch(() => {});
}
function flip() {
  if (page?.kind !== 'cards' || page.open) return;
  page.open = true; fillCard(); if (settings.cardSound !== 'off') sayWord();
  const it = page.queue[0], step = (learnEntry(it.k)?.p || 0) + 1, days = STEPS[step - 1];
  study.querySelector('.st-foot').innerHTML = `<button class="btn soft" data-do="no" title="Phím 1">Quên<small>hỏi lại ngay</small></button>
    <button class="btn play" data-do="yes" title="Phím 2">Nhớ<small>${days ? (days === 1 ? 'mai hỏi lại' : `${days} ngày nữa`) : 'đã thuộc'}</small></button>
    <button class="btn ghost" data-do="known" title="Phím 3">Đã thuộc<small>không hỏi nữa</small></button>`;
}
// the word alone; the example has its own button
async function sayWord(asked) {
  const it = page.queue[0]; if (isGrammar(it.k)) return;
  clipStop();
  if (!await say(sayable(it.b, it.r)) && asked) noVoice();
}
function grade(how) {
  const p = page; if (p?.kind !== 'cards' || !p.open) return;
  p.undo = { k: p.queue[0].k, entry: state.learn[p.queue[0].k], queue: [...p.queue], done: p.done, again: new Set(p.again) };
  const it = p.queue.shift();
  if (how === 'known') setLearn([[it.k, { k: 1 }]]); else answer(it, how === 'yes');
  if (how === 'no') { p.again.add(it.k); p.queue.splice(Math.min(3, p.queue.length), 0, it); } else p.done++;
  drawCard();
}
function cardsEnd() {
  const p = page, more = p.review ? 0 : newRound(p.all).length, today = learnedToday();
  page = { ...p, kind: 'end' };
  draw(`<div class="st end"><h1>${p.total ? `Xong ${p.total} thẻ` : p.review ? 'Hôm nay không còn thẻ cần ôn' : 'Chưa có thẻ nào để học'}</h1>
    <p class="muted">${!p.total ? (p.review ? 'Thẻ đã học sẽ quay lại khi đến hạn.' : 'Lướt qua trước rồi chạm những từ chưa biết.') : `${p.again.size ? `${p.again.size} thẻ phải hỏi lại. ` : ''}${p.review ? 'Mai lại ghé nhé.' : `Mai web sẽ hỏi lại các thẻ này.${today >= NEW_WORDS ? ` Hôm nay đã học ${today} thẻ mới, đủ rồi, xem phim thôi.` : ''}`}`}</p>
    <div class="row0">${p.id && p.total ? '<button class="btn play" data-do="watch"><svg><use href="#i-play"/></svg>Xem tập này</button>' : ''}${more ? `<button class="btn soft" data-do="learn">Học thêm ${more} thẻ</button>` : ''}
      <button class="btn soft" data-do="up">Quay lại</button>${undoBtn(p)}</div></div>`);
}

// ---------- the scene of a sentence: one small video, kept while the cards stay in the same episode ----------
const clip = document.createElement('video');
clip.playsInline = true; clip.preload = 'auto'; clip.dataset.do = 'clip';
// clipQuiet: only shown, nobody asked to play it, so no message when it fails. soundRun: goes up when what is heard must stop
let clipEnd = 0, clipOf = '', clipQuiet = false, soundRun = 0;
clip.addEventListener('timeupdate', () => { if (clip.currentTime >= clipEnd) clip.pause(); });
clip.addEventListener('error', () => { if (!clipOf) return; clipOf = ''; clip.remove(); if (!clipQuiet) toast('Không mở được cảnh này.'); });
function clipStop(unload) {
  soundRun++; clip.pause(); hush();
  if (unload && clipOf) { clipOf = ''; clip.removeAttribute('src'); clip.load(); }
}
// the video of this card, at its sentence. false: another card has come meanwhile
async function loadClip(quiet) {
  const p = page, it = p.queue[0], { d, line } = p.sent, of = key(it.s, it.ep), sh = state.shifts[of]?.v || 0;
  clipQuiet = quiet;
  if (clipOf !== of) {
    const url = await src.videoURL(d.video);
    if (page !== p || p.queue[0] !== it) return false;
    if (clipOf !== of) { clipOf = of; clip.src = url; }
  }
  if (pastBroken(line.s + sh, d.skip) !== line.s + sh || pastBroken(line.e + sh, d.skip) !== line.e + sh) {      // this scene is lost in the file
    clipOf = ''; clip.remove(); if (!quiet) toast('Cảnh này bị hỏng trong video gốc.');
    return false;
  }
  clipEnd = line.e + sh + 0.25;
  clip.currentTime = Math.max(0, line.s + sh - 0.15);
  return true;
}
async function playClip() {
  const box = study.querySelector('.fc-clip');
  clipStop(); askGoogle();
  const me = soundRun;
  try {
    if (clip.parentElement !== box) box.append(clip);           // taken away when it could not be opened: try again
    if (!await loadClip(false) || me !== soundRun) return;
    clip.play()?.catch?.(() => {});
    clip.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  } catch (e) { handleError(e); }
}
function renderCardSound() { $$('#s-sound [data-v]').forEach((b) => b.classList.toggle('on', b.dataset.v === settings.cardSound)); }
$('#s-sound').onclick = (e) => { const b = e.target.closest('[data-v]'); if (b) { settings.cardSound = b.dataset.v; saveSettings(); renderCardSound(); } };

// ---------- Anki ----------
async function poolToAnki(pool, btn) {
  const items = pool.items.filter((x) => statusOf(x.k) !== 'known'), used = new Set();
  // fewer episodes to download: a word with several examples takes one from an episode already needed
  for (const it of items) {
    if (!it.ep && it.exs?.length) [it.ep, it.i] = it.exs.find(([id]) => used.has(id)) || it.exs[0];
    if (it.ep) used.add(it.ep);
  }
  const label = btn.lastChild, rows = [];
  btn.disabled = true;
  try {
    const ids = [...new Map(items.filter((x) => x.ep).map((x) => [key(x.s, x.ep), [x.s, x.ep]])).values()];
    let done = 0;
    const work = async () => { for (let j; (j = ids.pop());) { await getEpisode(...j).catch((e) => { if (e.message === 'signin') throw e; }); label.textContent = `Đang gom câu ${++done}…`; } };
    await Promise.all(Array.from({ length: 6 }, work));
    for (const it of items) {
      const x = await sentenceOf(it), g = isGrammar(it.k), mark = x && !g ? x.from : -1;
      rows.push([it.b, it.r, g && it.vi !== it.m ? `${esc(it.m)}<br>${esc(it.vi)}` : it.m, g ? 'Ngữ pháp' : POS_VI[x?.line.t[mark]?.c] || '',
        x ? htmlMark(x.line, mark) : '', x ? ankiFuri(x.line, mark) : '', x?.line.vi || '', x ? `${it.s} ${it.ep} ${fmt(x.line.s)}` : it.s, it.hv || '']);
    }
    exportList('anki', rows, WORD_COLS, `hoc${pool.base.replace(/\//g, '-')}`);
  } catch (e) { handleError(e); } finally { btn.disabled = false; label.textContent = `Anki: ${items.length} mục`; }
}

// ---------- events ----------
study.addEventListener('click', (ev) => {
  const t = ev.target, card = t.closest('.ep-card');
  if (card) { goStudy(`/${card.dataset.s}/${card.dataset.ep}`); return; }
  const of = t.closest('[data-series]'); if (of) { series = seriesList.find((x) => x.series === of.dataset.series); renderSeries(); route(); return; }
  const to = t.closest('[data-go]'); if (to) { goStudy(to.dataset.go); return; }
  const tile = t.closest('[data-pick]');
  if (tile) {
    const k = tile.dataset.pick, on = !page.pick.has(k);
    if (on) page.pick.add(k); else page.pick.delete(k);
    tile.setAttribute('aria-pressed', on); skimCount(); return;
  }
  const row = t.closest('[data-k]');
  if (row) {
    const it = page.items.find((x) => x.k === row.dataset.k);
    if (isGrammar(it.k)) openGrammar(it.k.slice(2), it.s); else openWord(it.k, it);
    return;
  }
  const b = t.closest('[data-do]'), act = b?.dataset.do; if (!act) return;
  if (act === 'up') studyUp();
  else if (act === 'retry') route();
  else if (act === 'flip') flip();
  else if (act === 'no' || act === 'yes' || act === 'known') grade(act);
  else if (act === 'clip') { if (b === clip && !clip.paused) clip.pause(); else playClip(); }
  else if (act === 'sound') sayWord(true);
  else if (act === 'watch') watch(page.s, page.id);
  else if (act === 'anki') poolToAnki(page, b);
  else if (act === 'undo') undo();
  else if (act === 'skim-gram') { history.replaceState(history.state, '', `#hoc${page.base}/luot-np`); route(); }
  else if (act === 'learn') {
    if (page.kind === 'skim') setLearn(skimPart().filter((x) => page.pick.has(x.k)).map((x) => [x.k, { n: 1 }]));      // left in the middle of a page: only what was tapped
    history.replaceState(history.state, '', `#hoc${page.base}/the`); route();
  }
  else if (act === 'show') { page.show = !page.show; drawSkim(); }
  else if (act === 'skim-prev') { page.at = Math.max(0, page.at - PAGE_SIZE); drawSkim(); }
  else if (act === 'skim-next') {
    setLearn(skimPart().map((x) => [x.k, page.pick.has(x.k) ? { n: 1 } : { k: 1 }]));
    page.at += PAGE_SIZE; drawSkim();
  }
});
document.addEventListener('keydown', (e) => {
  if (view !== 'study' || e.target.matches('input, select, textarea') || e.ctrlKey || e.metaKey || e.altKey || document.querySelector('.sheet:not([hidden])')) return;
  const act = page?.kind === 'cards' ? { ' ': flip, enter: flip, 1: () => grade('no'), 2: () => grade('yes'), 3: () => grade('known'), z: undo, r: () => { if (page.open) sayWord(true); }, v: () => { if (page.open && page.sent) playClip(); } }[e.key.toLowerCase()]
    : page?.kind === 'skim' ? { arrowright: () => study.querySelector('[data-do=skim-next]').click(), arrowleft: () => study.querySelector('[data-do=skim-prev]').click() }[e.key.toLowerCase()]
      : page?.kind === 'end' && e.key.toLowerCase() === 'z' ? undo : null;
  if (act && !([' ', 'Enter'].includes(e.key) && e.target.closest('button'))) { e.preventDefault(); act(); }
  else if (e.key === 'Escape' && page?.kind !== 'home') studyUp();
});

// "Đã thuộc" on the word card, the grammar card and the bubble
const toggleKnown = (k) => { if (isKnown(k)) { del('learn', k); toast('Nghĩa sẽ hiện lại dưới phụ đề', 1800); } else { setLearn([[k, { k: 1 }]]); toast('Đã thuộc: không hiện nghĩa nữa', 1800); } shown = -2; refreshStudy(); };
$('#w-known').onclick = () => { toggleKnown(popupCtx.lemma); updateStar(); };
$('#g-known').onclick = () => { toggleKnown('g:' + $('#gram').dataset.g); closeGrammar(); };
$('#b-known').onclick = () => { const id = $('#bubble').dataset.g; closeBubble(); toggleKnown('g:' + id); };
