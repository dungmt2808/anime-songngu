// "Nghĩa" mode: furigana above each word, its short Vietnamese meaning below, and grammar patterns
// underlined with their meaning. Only from the level the learner picks (N4 = N4, N3, N2, N1 and words not
// on the JLPT lists), so easy words stay clean. Uses globals from app.js.
const LEVELS = ['N5', 'N4', 'N3', 'N2', 'N1'];
const rank = (lv) => LEVELS.indexOf(lv);                         // N5 = 0 … N1 = 4
const NO_GLOSS = new Set(['感動詞']);
// one short meaning: the first one, cut at a comma or a bracket. "(bụng) đói" -> "đói", "(đuôi quá khứ)" -> "đuôi quá khứ"
function shortMeaning(m) {
  let s = String(m || '').split(/[;；]/)[0].trim();
  const lead = s.match(/^[(（]([^)）]*)[)）]\s*(.*)$/);
  if (lead) s = lead[2] || lead[1].split(/[:：]/).pop().trim();
  s = s.split(/[,，、]|\s*[(（]/)[0].trim();
  if (s.length > 18) s = s.slice(0, s.lastIndexOf(' ', 17) > 6 ? s.lastIndexOf(' ', 17) : 17) + '…';
  return s;
}
const isStudyWord = (t) => !!t.l && !t.sp && !t.pn && CONTENT_POS.has(t.c) && !NO_GLOSS.has(t.c);
function wordGloss(t) {
  if (!isStudyWord(t) || isKnown(t.l)) return '';
  const v = vocab[ep?.series]?.[t.l];
  if (!v?.m) return '';
  if (v.lv && 5 - v.lv < rank(settings.level) && !isLearning(t.l)) return '';      // lv 5 = N5: easier than the chosen level
  return shortMeaning(v.m);
}
// grammar patterns to underline: at or above the level, no two on the same word (harder, then longer wins)
function glossGroups(line) {
  const defs = grammarDefs(), min = rank(settings.level);
  const cand = (line.gs || []).map(([id, a, b]) => ({ id, a, b, d: defs[id] }))
    .filter((g) => g.d && (rank(g.d.level) >= min || isLearning('g:' + g.id)) && !isKnown('g:' + g.id) && !line.t.slice(g.a, g.b).some((t) => t.br))
    .sort((x, y) => rank(y.d.level) - rank(x.d.level) || (y.b - y.a) - (x.b - x.a) || x.a - y.a);
  const used = new Set(), out = [];
  for (const g of cand) {
    if (Array.from({ length: g.b - g.a }, (_, k) => g.a + k).some((k) => used.has(k))) continue;
    for (let k = g.a; k < g.b; k++) used.add(k);
    out.push(g);
  }
  return out.sort((x, y) => x.a - y.a);
}
const LEXICAL = new Set(['動詞', '形容詞', '形状詞']);
// words that are part of a grammar pattern (しまう in ～てしまう, なさい, くせ in くせに): their dictionary meaning
// would mislead, whether or not the pattern itself is shown at this level. The verb or adjective a pattern
// starts with keeps its meaning (食べよう), and so does what stands between しか and ない.
function grammarWords(line) {
  const out = new Set();
  for (const [id, a, b] of line.gs || []) {
    for (let k = a; k < b; k++) {
      if (k === a && id !== 'nasai' && LEXICAL.has(line.t[k].c)) continue;
      if (id === 'shika_nai' && k > a && k < b - 1) continue;
      out.add(k);
    }
  }
  return out;
}
// Words that stay attached to the one before them (particles, endings, the inside of a pattern): 入って + きた + の.
// The line may only be cut, or opened up, between the pieces this leaves.
const OPENING = /^[「『（(〈《【♬♪]+$/;
function gluedWords(line, groups) {
  const L = line.t, out = new Set();
  const spans = [...(line.gs || []).filter(([, a, b]) => b - a <= 4), ...groups.map((g) => [g.id, g.a, g.b])];
  for (const [, a, b] of spans) for (let k = a + 1; k < b; k++) out.add(k);
  L.forEach((t, k) => {
    const p = L[k - 1];
    if (!p || p.br || t.br) return;
    if (t.sp || p.sp) { if (t.sp && p.sp) out.add(k); return; }
    if (p.c === '接頭辞' || OPENING.test(surf(p))) out.add(k);
    else if (['助詞', '助動詞', '接尾辞', '補助記号', '記号'].includes(t.c) && !OPENING.test(surf(t))) out.add(k);
  });
  return out;
}
// The Japanese is set as ordinary text. Each label hangs from an anchor without width, so a label longer
// than its word never pushes the letters apart; placeLabels() then keeps the labels off each other.
const label = (cls, text) => `<i class="an"><span class="${cls}">${esc(text)}</span></i>`;
function glossHTML(line, li) {
  const groups = glossGroups(line), start = new Map(groups.map((g) => [g.a, g])), ends = new Set(groups.map((g) => g.b - 1));
  const quiet = grammarWords(line), glued = gluedWords(line, groups);
  let out = '', open = false;
  const close = () => { if (open) out += '</span>'; open = false; };
  line.t.forEach((tok, ti) => {
    if (tok.br) { close(); out += '<br>'; return; }
    if (!glued.has(ti)) close();
    if (!open && !surf(tok).trim()) { out += esc(surf(tok)); return; }      // a space stands between the pieces: inside one it would shrink
    if (!open) { out += '<span class="gc">'; open = true; }
    const g = start.get(ti);
    if (g) out += `<span class="gg" data-g="${esc(g.id)}">${settings.gramStyle === 'bubble' ? '' : label('ggm', g.d.short || g.d.name)}`;
    const inner = tok.p.map(([txt, rb]) => (rb ? `<ruby>${esc(txt)}<rt>${esc(rb)}</rt></ruby>` : esc(txt))).join('');
    const word = tok.sp ? `<span class="sp">${inner}</span>` : tok.l ? `<span class="w" data-l="${li}" data-t="${ti}">${inner}</span>` : inner;
    const m = quiet.has(ti) ? '' : wordGloss(tok);
    out += `<span class="gt">${m ? label(isLearning(tok.l) ? 'gm lrn' : 'gm', m) : ''}${word}</span>`;
    if (ends.has(ti)) out += '</span>';
  });
  close();
  return out;
}

// ---------- where the labels go ----------
// One row of text. items, left to right: {x0, x1: the word, w: label width, g: grammar}. Each label is centred
// under its word when there is room; else it and its neighbour slide, as long as each still covers most of its word;
// else the grammar label goes one row down (or two). Sets left and lane on every item.
// Returns null, or {item, by} when nothing fits: the word needs `by` more room before it.
function arrangeRow(items, L, R, gap) {
  const lanes = [[], [], []];
  const fit = (it, lane) => {          // room missing (0 = placed)
    const row = lanes[lane], prev = row.at(-1), before = row.at(-2);
    const max = Math.max(L, R - it.w), want = Math.min(max, Math.max(L, (it.x0 + it.x1 - it.w) / 2));
    const hi = Math.min(max, Math.max(want, it.x0 + (it.x1 - it.x0) / 4));
    const need = prev ? prev.left + prev.w + gap - want : 0;
    if (need > 0) {
      const lo = Math.max(L, before ? before.left + before.w + gap : L, Math.min(prev.left, prev.x1 - (prev.x1 - prev.x0) / 4 - prev.w));
      const slack = Math.max(0, prev.left - lo), own = hi - want;
      if (need > slack + own + 0.01) return need - slack - own;
      const mine = Math.max(need - slack, Math.min(own, need / 2));
      prev.left -= need - mine; it.left = want + mine;
    } else it.left = want;
    it.lane = lane; row.push(it);
    return 0;
  };
  for (const it of items) {
    let by = fit(it, 0);
    if (!by) continue;
    if (it.g) { if (!fit(it, 1) || !fit(it, 2)) continue; } else if (lanes[0].at(-1).g) {
      const g = lanes[0].pop();        // a grammar label is in the way of a word's meaning: it moves down
      if (!fit(g, 1) || !fit(g, 2)) { by = fit(it, 0); if (!by) continue; } else lanes[0].push(g);
    }
    return { item: it, by };
  }
  return null;
}
function placeLabels() {
  const box = $('#sub-ja');
  if (!settings.gloss || !box.offsetWidth) return;
  const marks = [...box.querySelectorAll('.an')];
  for (const e of box.querySelectorAll('.nl')) e.remove();
  for (const e of box.querySelectorAll('.gc, .gt, .gg')) e.style.marginLeft = '';
  if (!marks.length) return;
  const area = $('#subs'), cs = getComputedStyle(area), r = area.getBoundingClientRect();
  const L = r.left + parseFloat(cs.paddingLeft), R = r.right - parseFloat(cs.paddingRight);
  const items = marks.map((an) => ({ an, el: an.firstElementChild, host: an.parentElement, g: an.firstElementChild.className === 'ggm' }));
  for (const it of items) it.w = it.el.getBoundingClientRect().width;
  const gap = parseFloat(getComputedStyle(items[0].el).fontSize) * 0.55;
  for (let round = 0; round < 30; round++) {
    const rows = [];
    for (const it of items) {
      const a = it.an.getBoundingClientRect(), t = it.host.getClientRects();
      // a word cut over two rows: the part on the anchor's row
      const on = [...t].filter((q) => q.top <= a.top + 1 && q.bottom >= a.top - 1);
      it.ax = a.left; it.x0 = a.left; it.x1 = Math.max(a.left + 1, ...on.map((q) => q.right));
      const row = rows.at(-1);
      if (row && Math.abs(row.top - a.top) < 4) row.items.push(it); else rows.push({ top: a.top, items: [it] });
    }
    let push = null;
    for (const row of rows) if ((push = arrangeRow(row.items, L, R, gap))) break;
    if (!push) break;
    // open the line before the word's piece; inside a piece only when both labels sit in the same one
    const { item, by } = push, piece = item.host.closest('.gc');
    const at = items[items.indexOf(item) - 1]?.host.closest('.gc') === piece ? item.host : piece;
    at.style.marginLeft = `${(parseFloat(at.style.marginLeft) || 0) + by + 0.5}px`;
    const before = piece.previousElementSibling;
    if (at === piece && before?.className === 'gc' && before.getBoundingClientRect().bottom <= piece.getBoundingClientRect().top + 4) {
      piece.style.marginLeft = '';                   // it moved to the next row anyway: start that row clean
      piece.insertAdjacentHTML('beforebegin', '<br class="nl">');
    }
  }
  for (const it of items) {
    it.el.style.left = `${((it.left ?? it.x0) - it.ax).toFixed(1)}px`;
    it.an.style.setProperty('--n', it.lane || 0);
  }
}
// other width, other letters: measure again
let glossWidth = 0;
if (typeof ResizeObserver !== 'undefined') {
  new ResizeObserver(([e]) => { if (e.contentRect.width !== glossWidth) { glossWidth = e.contentRect.width; placeLabels(); } }).observe($('#subs'));
}
document.fonts?.addEventListener?.('loadingdone', placeLabels);

// ---------- grammar card ----------
let gramWasPlaying = false;
function openGrammar(id, s = ep?.series) {
  const d = grammarDefs(s)[id]; if (!d) return;
  $('#gram').dataset.g = id;
  $('#g-known').textContent = isKnown('g:' + id) ? 'Hiện nghĩa lại' : 'Đã thuộc';
  $('#g-name').textContent = d.name;
  $('#g-level').textContent = d.level;
  $('#g-short').textContent = d.short || '';
  $('#g-vi').textContent = d.vi;
  $('#g-count').textContent = d.n ? `Gặp ${d.n} câu trong ${s}` : '';
  gramWasPlaying = !video.paused;
  if (settings.pausePopup) video.pause();
  showLayer('gram');
}
function closeGrammar() {
  if ($('#gram').hidden) return;
  $('#gram').hidden = true;
  if (settings.pausePopup && gramWasPlaying) playSafe();
}
$('#g-close').onclick = closeGrammar;
$('#gram').addEventListener('click', (e) => { if (e.target.id === 'gram') closeGrammar(); });
$('#subs').addEventListener('click', (e) => {
  const g = e.target.closest(settings.gramStyle === 'bubble' ? '.gg' : '.ggm'); if (!g) return;
  e.stopPropagation();
  if (settings.gramStyle === 'bubble') openBubble(g, e.target.closest('.w')); else openGrammar(g.closest('[data-g]').dataset.g);
}, true);

// ---------- grammar bubble (⚙ → Ngữ pháp → Bong bóng): only the underline stays on screen, a tap shows the meaning ----------
let bubWasPlaying = false, bubWord = null;
function openBubble(g, tapped) {
  const d = grammarDefs()[g.dataset.g]; if (!d) return;
  closeBubble();
  // the word to look up: the one tapped, or the pattern's own (くる in てくる); a particle alone has nothing to look up
  const token = (w) => ep.lines[+w.dataset.l].t[+w.dataset.t];
  const word = [tapped, ...g.querySelectorAll('.w')].find((w) => w && CONTENT_POS.has(token(w).c));
  const b = $('#bubble'), stage = $('#stage');
  bubWord = word;
  $('#b-name').textContent = d.name; $('#b-level').textContent = d.level; $('#b-short').textContent = d.short || d.vi;
  b.dataset.g = g.dataset.g;
  $('#b-word').hidden = !word;
  if (word) { const t = token(word); $('#b-word').textContent = `Tra ${t.b || surf(t)}`; }
  bubWasPlaying = !video.paused;
  if (settings.pausePopup) video.pause();
  g.classList.add('open'); b.hidden = false;
  // above the words, its tip on them, never past the edge of the stage
  const s = stage.getBoundingClientRect(), r = g.getClientRects()[0], mid = (r.left + r.right) / 2 - s.left;
  const left = Math.max(8, Math.min(s.width - b.offsetWidth - 8, mid - b.offsetWidth / 2));
  b.style.left = `${left}px`;
  b.style.top = `${Math.max(8, r.top - s.top - b.offsetHeight - 12)}px`;
  b.style.setProperty('--tip', `${mid - left}px`);
}
function closeBubble(resume = true) {
  if ($('#bubble').hidden) return;
  $('#bubble').hidden = true; bubWord = null;
  $$('.gg.open').forEach((x) => x.classList.remove('open'));
  if (resume && settings.pausePopup && bubWasPlaying) playSafe();
}
$('#b-more').onclick = () => { const id = $('#bubble').dataset.g; closeBubble(); openGrammar(id); };
$('#b-word').onclick = () => { const w = bubWord; closeBubble(); if (w) openWordAt(+w.dataset.l, +w.dataset.t, w); };
document.addEventListener('pointerdown', (e) => {
  if ($('#bubble').hidden || e.target.closest('#bubble')) return;
  if (e.target === video) {            // the player's own controls may start it with this same tap: only help when they did not
    const go = settings.pausePopup && bubWasPlaying;
    closeBubble(false);
    if (go) setTimeout(() => { if (video.paused) playSafe(); }, 300);
  } else closeBubble(!e.target.closest('#controls'));      // ▶ there does the starting itself
}, true);

// ---------- level picker (⚙) ----------
function renderLevel() {
  $$('#s-gram [data-v]').forEach((b) => b.classList.toggle('on', b.dataset.v === settings.gramStyle));
  $('#s-gram-hint').textContent = settings.gramStyle === 'bubble' ? 'Chỉ gạch chân tím. Bấm vào chỗ gạch để xem nghĩa.' : 'Nghĩa ngữ pháp luôn hiện dưới câu.';
  $$('#s-level [data-v]').forEach((b) => b.classList.toggle('on', b.dataset.v === settings.level));
  const i = rank(settings.level);
  $('#s-level-hint').textContent = i === 0 ? 'Hiện nghĩa mọi từ.'
    : `Ẩn từ và ngữ pháp ${LEVELS.slice(0, i).join(', ')}, hiện từ ${settings.level} trở lên.`;
}
$('#s-gram').onclick = (e) => {
  const b = e.target.closest('[data-v]'); if (!b) return;
  settings.gramStyle = b.dataset.v; saveSettings(); renderLevel(); shown = -2;
};
$('#s-level').onclick = (e) => {
  const b = e.target.closest('[data-v]'); if (!b) return;
  settings.level = b.dataset.v; saveSettings(); renderLevel(); shown = -2; refreshStudy();
};
