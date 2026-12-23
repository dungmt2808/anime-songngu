// Fixing a Vietnamese line while watching. The subtitle files on Drive stay as they are (the app may only
// read them): a fix is kept in state.edits, synced like the notebook, and laid over the line when shown.
// state.edits['Doraemon/0051/139'] = {v: new text, o: text before, ja: Japanese line, s, ep, i, at, ts}
let edIdx = -1;                  // line in the sheet
let edDrafts = {};               // line index -> text typed but not saved yet
let edResume = null;             // {t, play}: where the video was when the sheet opened

// The Japanese line as a key: a rebuilt file may mark speaker names or write ｽﾈ夫 as スネ夫, still the same line.
// The marks of TV captions (→ ⚞ ≫) are gone from newer files too.
const noMarks = (s) => String(s || '').replace(/[ \u3000]*[→⚞⚟≫≪]+/g, '').trim();
const sameJa = (s) => noMarks(s).normalize('NFKC').replace(/\([^()]{1,15}\)/g, '').replace(/\s+/g, '');

// a rebuilt file can number its lines differently: look for the same Japanese line close by. -1 = gone
function findLine(L, at, text) {
  const ja = sameJa(text);
  for (let d = 0; d <= 30; d++) for (const j of [at - d, at + d]) if (L[j] && sameJa(plain(L[j])) === ja) return j;
  return -1;
}
// hearts of the open episode: line index -> key in state.lines
function favKeys() {
  const pre = epKey() + '/', out = new Map();
  for (const [k, w] of live('lines')) {
    if (!k.startsWith(pre)) continue;
    const at = w.i ?? +k.slice(pre.length), i = w.text ? findLine(ep.lines, at, w.text) : at;
    if (i >= 0) out.set(i, k);
  }
  return out;
}

// Put the fixes on an episode's lines. line.vi0 = text from the file, line.vi = text to show, line.ek = key of its fix.
function applyEdits(data) {
  const pre = key(data.series, data.id) + '/', L = data.lines;
  for (const l of L) { if (!('vi0' in l)) l.vi0 = l.vi || ''; l.vi = l.vi0; delete l.ek; }
  for (const [k, e] of live('edits')) {
    if (!k.startsWith(pre)) continue;
    const i = findLine(L, e.i, e.ja);
    if (i < 0) continue;
    const v = joinVi(e.o) === e.o ? noMarks(e.v) : joinVi(noMarks(e.v));     // fixed when the rows of the TV caption were still shown
    if (noMarks(L[i].vi0) === v) { del('edits', k); continue; }      // the file now says the same: nothing left to fix
    L[i].vi = v; L[i].ek = k;
  }
  return data;
}

let edSeen = '';
// after a sync: another device may have added, changed or undone a fix
function refreshEdits() {
  const sig = JSON.stringify(state.edits);
  if (sig === edSeen) return;
  edSeen = sig;
  for (const d of new Set([...epCache.values(), ...(ep ? [ep] : [])])) applyEdits(d);          // ep: on screen, maybe no longer the newest file
  paintEdits();
}
function paintEdits() {
  if (ep) {
    const rows = $('#lines').children;
    ep.lines.forEach((l, i) => {
      const li = rows[i]; if (!li) return;
      li.querySelector('.vi').textContent = l.vi || '';
      li.classList.toggle('edited', !!l.ek);
    });
    shown = -2; buildTrack();
    if (settings.mode === 'shadow') $('#sh-vi').textContent = ep.lines[pi]?.vi || '';
    if ($('#tab-analysis').classList.contains('active')) renderAnalysis();
  }
  renderNotebook();
}

function saveEdit(i, text) {
  const l = ep.lines[i], v = text.replace(/[ \t]+$/gm, '').trim();
  if (v === (l.vi || '')) return false;
  const k = l.ek || `${epKey()}/${i}`;
  if (v === l.vi0) del('edits', k);
  else put('edits', k, { v, o: l.vi0, ja: plain(l), s: ep.series, ep: ep.id, i, at: Math.round(l.s * 10) / 10 });
  const fav = favKeys().get(i);                                // the same line saved in the notebook
  if (fav) state.lines[fav] = { ...state.lines[fav], vi: v, ts: Date.now() };
  return true;
}

// ---------- the sheet ----------
const edChanged = () => Object.entries(edDrafts).filter(([i, v]) => v.trim() !== (ep.lines[i].vi || ''));
function openEdit(i) {
  if (!ep || !ep.lines[i]) return;
  edDrafts = {}; edResume = { t: video.currentTime, play: !video.paused };
  video.pause();
  showEditLine(i);
  showLayer('edit');
  if (matchMedia('(hover: hover)').matches) { const t = $('#e-text'); t.focus(); t.setSelectionRange(t.value.length, t.value.length); }
}
function showEditLine(i) {
  edIdx = Math.max(0, Math.min(ep.lines.length - 1, i));
  const l = ep.lines[edIdx];
  $('#e-no').textContent = `${edIdx + 1}`;
  $('#e-ja').innerHTML = lineHTML(l, edIdx, false);
  $('#e-text').value = edDrafts[edIdx] ?? l.vi ?? '';
  $('#e-prev').disabled = edIdx === 0; $('#e-next').disabled = edIdx === ep.lines.length - 1;
  edButtons();
}
function edButtons() {
  const l = ep.lines[edIdx], n = edChanged().length, off = $('#e-text').value.trim() !== l.vi0;
  $('#e-save').disabled = !n;
  $('#e-save').textContent = n > 1 ? `Lưu ${n} câu` : 'Lưu';
  $('#e-orig').hidden = $('#e-reset').hidden = !off;
  $('#e-orig').textContent = `Bản gốc: ${l.vi0 ? l.vi0.replace(/\n/g, ' / ') : 'chưa có'}`;
}
function closeEdit() {
  if ($('#edit').hidden) return;
  $('#edit').hidden = true;
  segment = null; edDrafts = {};
  const r = edResume; edResume = null;
  if (!r) return;
  if (Math.abs(video.currentTime - r.t) > 0.05) video.currentTime = r.t;     // "Nghe" moved it
  if (r.play) playSafe(); else video.pause();
}
function commitEdit() {
  const list = edChanged();
  if (!list.length) return;
  const n = list.filter(([i, v]) => saveEdit(+i, v)).length;
  store.set('state', state);
  applyEdits(ep); edSeen = JSON.stringify(state.edits);
  paintEdits();
  closeEdit();
  const offline = src?.kind === 'drive' && !drive.signedIn();
  toast(offline ? 'Đã lưu trên máy này. Sẽ đồng bộ khi đăng nhập lại.' : n > 1 ? `Đã lưu ${n} câu` : 'Đã lưu', offline ? 4000 : 1600);
  pushState();                                                 // don't wait: the other device may be next
}

$('#e-text').addEventListener('input', () => { edDrafts[edIdx] = $('#e-text').value; edButtons(); });
$('#e-text').addEventListener('keydown', (e) => {
  if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); commitEdit(); }
});
$('#edit').addEventListener('keydown', (e) => { if (e.key === 'Escape') { e.stopPropagation(); closeEdit(); } });
$('#e-prev').onclick = () => showEditLine(edIdx - 1);
$('#e-next').onclick = () => showEditLine(edIdx + 1);
$('#e-listen').onclick = () => playSegment(edIdx);
$('#e-reset').onclick = () => { $('#e-text').value = edDrafts[edIdx] = ep.lines[edIdx].vi0; edButtons(); };
$('#e-save').onclick = commitEdit;
$('#e-close').onclick = closeEdit;
// a tap beside the card closes it, unless that would throw away typing
$('#edit').addEventListener('click', (e) => { if (e.target.id === 'edit' && !edChanged().length) closeEdit(); });
$('#sub-edit').onclick = (e) => { e.stopPropagation(); openEdit(Math.max(0, cur)); };
$('#lines').addEventListener('click', (e) => {
  const b = e.target.closest('[data-edit]'); if (!b) return;
  e.stopImmediatePropagation(); openEdit(+b.dataset.edit);
}, true);
// phones draw the keyboard over the page: lift the card above it
window.visualViewport?.addEventListener('resize', () => {
  const vv = window.visualViewport;
  $('#edit').style.setProperty('--kb', `${Math.max(0, Math.round(window.innerHeight - vv.height - vv.offsetTop))}px`);
});

// ---------- list in the notebook ----------
const editRow = ([k, e]) => `<li data-k="${esc(k)}"><div class="ed"><del>${esc(e.o || 'chưa có')}</del><b>${esc(e.v || '(bỏ trống)')}</b></div>
  <button class="del" data-del="${esc(k)}" title="Về bản gốc"><svg><use href="#i-replay"/></svg></button>
  <div class="ns"><div>${esc(e.ja)}</div><span class="src">${esc(e.s)} ${esc(e.ep)}, ${fmt(e.at || 0)}</span></div></li>`;
// for tools/translate/import_edits.py, which writes the fixes into the subtitle files for good
const EDIT_COLS = ['ep', 'line', 'ja', 'old', 'new'];
const oneRow = (s) => String(s ?? '').replace(/\t/g, ' ').replace(/\s*\n\s*/g, ' / ');
const editsTSV = (list) => [EDIT_COLS, ...list.map((e) => [`${e.s}-${e.ep}`, e.i, e.ja, e.o, e.v])]
  .map((r) => r.map(oneRow).join('\t')).join('\n') + '\n';
$('#nb-edits').onclick = () => {
  const list = live('edits').map(([, e]) => e).sort((a, b) => (a.s + a.ep).localeCompare(b.s + b.ep) || a.i - b.i);
  if (!list.length) { toast('Chưa có câu nào được sửa.'); return; }
  download(`phu-de-da-sua-${today()}.tsv`, editsTSV(list), 'text/tab-separated-values;charset=utf-8');
};
