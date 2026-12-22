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
function wordGloss(t) {
  if (!t.l || t.sp || t.pn || !CONTENT_POS.has(t.c) || NO_GLOSS.has(t.c)) return '';
  const v = vocab[ep?.series]?.[t.l];
  if (!v?.m) return '';
  if (v.lv && 5 - v.lv < rank(settings.level)) return '';      // lv 5 = N5: easier than the chosen level
  return shortMeaning(v.m);
}
// grammar patterns to underline: at or above the level, no two on the same word (harder, then longer wins)
function glossGroups(line) {
  const defs = grammarDefs(), min = rank(settings.level);
  const cand = (line.gs || []).map(([id, a, b]) => ({ id, a, b, d: defs[id] }))
    .filter((g) => g.d && rank(g.d.level) >= min && !line.t.slice(g.a, g.b).some((t) => t.br))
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
function glossHTML(line, li) {
  const groups = glossGroups(line), start = new Map(groups.map((g) => [g.a, g])), ends = new Map(groups.map((g) => [g.b - 1, g]));
  const quiet = grammarWords(line);
  let out = '';
  line.t.forEach((tok, ti) => {
    if (tok.br) { out += '<i class="gbr"></i>'; return; }
    if (start.has(ti)) out += `<span class="gg" data-g="${esc(start.get(ti).id)}"><span class="ggt">`;
    const inner = tok.p.map(([txt, rb]) => (rb ? `<ruby>${esc(txt)}<rt>${esc(rb)}</rt></ruby>` : esc(txt))).join('');
    const word = tok.sp ? `<span class="sp">${inner}</span>` : tok.l ? `<span class="w" data-l="${li}" data-t="${ti}">${inner}</span>` : inner;
    const m = quiet.has(ti) ? '' : wordGloss(tok);
    out += `<span class="gt${tok.sp ? ' gsp' : ''}"><span class="gw">${word}</span>${m ? `<span class="gm">${esc(m)}</span>` : ''}</span>`;
    if (ends.has(ti)) { const g = ends.get(ti); out += `</span><span class="ggm">${esc(g.d.short || g.d.name)}</span></span>`; }
  });
  return out;
}

// ---------- grammar card ----------
let gramWasPlaying = false;
function openGrammar(id) {
  const d = grammarDefs()[id]; if (!d) return;
  $('#g-name').textContent = d.name;
  $('#g-level').textContent = d.level;
  $('#g-short').textContent = d.short || '';
  $('#g-vi').textContent = d.vi;
  $('#g-count').textContent = d.n ? `Gặp ${d.n} câu trong ${ep.series}` : '';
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
  const g = e.target.closest('.ggm'); if (!g) return;
  e.stopPropagation(); openGrammar(g.parentElement.dataset.g);
}, true);

// ---------- level picker (⚙) ----------
function renderLevel() {
  $$('#s-level [data-v]').forEach((b) => b.classList.toggle('on', b.dataset.v === settings.level));
  const i = rank(settings.level);
  $('#s-level-hint').textContent = i === 0 ? 'Hiện nghĩa mọi từ.'
    : `Ẩn từ và ngữ pháp ${LEVELS.slice(0, i).join(', ')}, hiện từ ${settings.level} trở lên.`;
}
$('#s-level').onclick = (e) => {
  const b = e.target.closest('[data-v]'); if (!b) return;
  settings.level = b.dataset.v; saveSettings(); renderLevel(); shown = -2;
};
