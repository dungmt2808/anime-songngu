// Practice modes: dictation (chép chính tả) and shadowing. Uses globals from app.js.
let pi = 0;                      // line being practised
const solved = new Set();        // dictation: lines checked or revealed in this session (index in current episode)
let dictChecked = false;

function setMode(m, initial = false) {
  settings.mode = m; saveSettings();
  document.body.classList.remove('mode-watch', 'mode-dictation', 'mode-shadow');
  document.body.classList.add('mode-' + m);
  $$('.modes button').forEach((b) => b.classList.toggle('on', b.dataset.mode === m));
  $('#btn-autopause').hidden = m !== 'watch';
  stopRecording();
  if (m !== 'shadow') { $('#sh-auto').checked = false; hushMine(); closeMic(); }
  if (m === 'watch') { segment = null; shown = -2; return; }
  if (!initial && ep) enterPractice();
}
$('.modes').addEventListener('click', (e) => { const b = e.target.closest('[data-mode]'); if (b) setMode(b.dataset.mode); });

function enterPractice(t = video.currentTime) {
  if (!ep) return;
  solved.clear();
  $$('#lines li.solved').forEach((li) => li.classList.remove('solved'));
  let i = Math.max(0, cur, lineAt(t));
  if (!hasSpeech(ep.lines[i])) i = speechFrom(i, 1) ?? i;
  video.pause();
  practiceGoto(i, false);
}
// previous / next line that has something to say: skips music and sounds, (ドアの音) or ♬～
const hasSpeech = (line) => !!targets(line).surface;
function speechFrom(i, dir) {
  for (let k = i + dir; k >= 0 && k < ep.lines.length; k += dir) if (hasSpeech(ep.lines[k])) return k;
  return null;
}
const practiceStep = (dir, play = true) => ep && practiceGoto(speechFrom(pi, dir) ?? pi, play);

function practiceGoto(i, play = true) {
  if (!ep) return;
  pi = Math.max(0, Math.min(ep.lines.length - 1, i));
  userScrolledAt = 0;
  setCurrent(pi, true);
  stopRecording(); hushMine();
  if (settings.mode === 'dictation') renderDictation();
  if (settings.mode === 'shadow') renderShadow();
  if (play) practicePlay();
}
// automatic shadowing goes on from the line picked
function practicePlay() { stopRecording(); hushMine(); if ($('#sh-auto').checked) autoStep(); else playSegment(pi); }

// ---------- dictation ----------
const hira = (s) => s.replace(/[ァ-ヶ]/g, (c) => String.fromCharCode(c.charCodeAt(0) - 0x60));
// keep only what you can hear: kana, kanji, latin, digits (no punctuation, no long-vowel marks)
const norm = (s) => hira(s.normalize('NFKC').toLowerCase()).replace(/[^ぁ-ゖ々〆㐀-鿿a-z0-9]/g, '');
function targets(line) {
  const toks = line.t.filter((t) => !t.br && !t.sp && t.c !== '補助記号' && t.c !== '空白');
  return {
    reading: norm(toks.map((t) => t.p.map(([x, rb]) => rb || x).join('')).join('')),
    surface: norm(toks.map(surf).join('')),
  };
}
// longest common subsequence alignment -> which target chars were typed
function align(target, input) {
  const n = target.length, m = input.length;
  const dp = Array.from({ length: n + 1 }, () => new Uint16Array(m + 1));
  for (let i = n - 1; i >= 0; i--)
    for (let j = m - 1; j >= 0; j--)
      dp[i][j] = target[i] === input[j] ? dp[i + 1][j + 1] + 1 : Math.max(dp[i + 1][j], dp[i][j + 1]);
  const ok = new Array(n).fill(false);
  let i = 0, j = 0;
  while (i < n && j < m) {
    if (target[i] === input[j]) { ok[i] = true; i++; j++; } else if (dp[i + 1][j] >= dp[i][j + 1]) i++; else j++;
  }
  return { ok, score: n ? (dp[0][0] / Math.max(n, m)) : 1 };
}

function renderDictation() {
  const line = ep.lines[pi];
  $('#dict-pos').textContent = `Câu ${pi + 1}/${ep.lines.length}`;
  $('#dict-hint').textContent = settings.vi && line.vi ? `Gợi ý: ${line.vi}` : '';
  $('#dict-input').value = '';
  $('#dict-result').innerHTML = '';
  $('#dict-score').textContent = ''; $('#dict-score').className = 'badge';
  dictChecked = false;
  setTimeout(() => $('#dict-input').focus({ preventScroll: true }), 0);
}

function checkDictation(reveal = false) {
  const line = ep.lines[pi];
  const input = norm($('#dict-input').value);
  const tg = targets(line);
  // compare with both the kana reading and the written form, keep whichever the user was closer to
  const a = align(tg.reading, input), b = align(tg.surface, input);
  const best = b.score > a.score ? { ...b, text: tg.surface } : { ...a, text: tg.reading };
  const pct = Math.round(best.score * 100);
  const marked = [...best.text].map((c, k) => `<span class="${best.ok[k] ? 'ok' : 'miss'}">${esc(c)}</span>`).join('');
  $('#dict-result').innerHTML = (reveal && !input ? '' : `<div>${marked}</div>`) + `<div class="answer ja" lang="ja">${lineHTML(line, pi)}</div>`;
  if (!(reveal && !input)) {
    $('#dict-score').textContent = pct >= 95 ? `${pct}% Chuẩn!` : `${pct}%`;
    $('#dict-score').className = 'badge ' + (pct >= 80 ? 'good' : 'bad');
  }
  dictChecked = true;
  solved.add(pi);
  $('#lines').children[pi]?.classList.add('solved');
  if ($('#tab-analysis').classList.contains('active')) renderAnalysis();
}

$('#dict-input').addEventListener('keydown', (e) => {
  if (e.key !== 'Enter' || e.isComposing) return;          // Enter inside the Japanese IME = confirm kanji, not submit
  e.preventDefault();
  if (e.ctrlKey || e.metaKey) { playSegment(pi); return; }
  if (dictChecked) practiceStep(1); else checkDictation();
});
$('#dict-check').onclick = () => (dictChecked ? practiceStep(1) : checkDictation());
$('#dict-reveal').onclick = () => checkDictation(true);
$('#dict-listen').onclick = () => { playSegment(pi); $('#dict-input').focus(); };
$('#dict-prev').onclick = () => practiceStep(-1);
$('#dict-next').onclick = () => practiceStep(1);

// ---------- shadowing ----------
const recs = new Map();          // line index -> blob URL of the user's recording
let mic = null, micCtx = null, recorder = null, recTimer = null, levelRaf = null, analyser = null;

function renderShadow() {
  const line = ep.lines[pi];
  $('#sh-pos').textContent = `Câu ${pi + 1}/${ep.lines.length}`;
  $('#sh-ja').innerHTML = lineHTML(line, pi);
  $('#sh-vi').textContent = line.vi || '';
  const has = recs.has(pi);
  $('#sh-mine').disabled = !has; $('#sh-compare').disabled = !has;
  $('#sh-status').textContent = has ? 'Đã có bản ghi của cậu cho câu này.' : 'Nghe mẫu rồi bấm "Nói theo".';
}

async function getMic() {
  if (mic) return mic;
  if (!navigator.mediaDevices?.getUserMedia) throw new Error('Trình duyệt không cho ghi âm.');
  mic = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
  const ctx = micCtx = new (window.AudioContext || window.webkitAudioContext)();
  analyser = ctx.createAnalyser(); analyser.fftSize = 512;
  ctx.createMediaStreamSource(mic).connect(analyser);
  return mic;
}
function closeMic() {              // otherwise the phone keeps showing "recording" after leaving
  mic?.getTracks().forEach((x) => x.stop());
  micCtx?.close(); mic = micCtx = analyser = null;
}
function meter(on) {
  cancelAnimationFrame(levelRaf);
  const bar = $('#sh-level');
  if (!on || !analyser) { bar.style.width = '0'; return; }
  const buf = new Uint8Array(analyser.fftSize);
  const loop = () => {
    analyser.getByteTimeDomainData(buf);
    let peak = 0; for (const v of buf) peak = Math.max(peak, Math.abs(v - 128));
    bar.style.width = Math.min(100, peak * 1.6) + '%';
    levelRaf = requestAnimationFrame(loop);
  };
  loop();
}

async function record(onDone) {
  segment = null; video.pause(); hushMine();              // the film must not be on the recording
  try { await getMic(); } catch (e) { toast('Không mở được micro: ' + e.message, 6000); $('#sh-auto').checked = false; return; }
  stopRecording();
  const i = pi, line = ep.lines[i], k = epKey();
  const secs = (line.e - line.s) / (settings.rate || 1) + 1.3;
  const chunks = [];
  recorder = new MediaRecorder(mic);
  recorder.ondataavailable = (e) => e.data.size && chunks.push(e.data);
  recorder.onstop = () => {
    meter(false);
    $('#sh-rec').classList.remove('rec'); $('#sh-rec span').textContent = 'Nói theo';
    if (!chunks.length || epKey() !== k) return;      // another episode was opened meanwhile
    if (recs.has(i)) URL.revokeObjectURL(recs.get(i));
    recs.set(i, URL.createObjectURL(new Blob(chunks, { type: recorder.mimeType })));
    if (i === pi) renderShadow();
    onDone?.(i);
  };
  recorder.start();
  meter(true);
  $('#sh-rec').classList.add('rec'); $('#sh-rec span').textContent = 'Dừng';
  let left = secs;
  $('#sh-status').textContent = `Đang ghi… ${left.toFixed(1)}s`;
  recTimer = setInterval(() => {
    left -= 0.1;
    if (left <= 0) stopRecording(); else $('#sh-status').textContent = `Đang ghi… ${left.toFixed(1)}s`;
  }, 100);
}
function stopRecording() {
  clearInterval(recTimer);
  if (recorder && recorder.state === 'recording') recorder.stop();
}
let mine = null;                 // the learner's own voice while it plays: one voice at a time
function hushMine() { mine?.pause(); mine = null; }
function playMine(i, cb) {
  hushMine(); segment = null; video.pause();
  const url = recs.get(i); if (!url) { cb?.(); return; }
  const a = mine = new Audio(url), over = () => { if (mine === a) { mine = null; cb?.(); } };
  a.onended = a.onerror = over;
  $('#sh-status').textContent = 'Đang phát giọng cậu…';
  a.play().catch(over);
}

$('#sh-model').onclick = practicePlay;
$('#sh-rec').onclick = () => (recorder?.state === 'recording' ? stopRecording() : record());
$('#sh-mine').onclick = () => playMine(pi, () => renderShadow());
$('#sh-compare').onclick = () => { const i = pi; hushMine(); playSegment(i, () => setTimeout(() => { if (i === pi && !segment && video.paused) playMine(i, () => renderShadow()); }, 250)); };
$('#sh-prev').onclick = () => practiceStep(-1);
$('#sh-next').onclick = () => practiceStep(1);

// auto: model -> record -> play back -> next line, until unticked. Another line picked meanwhile starts a new round there
let autoRun = 0;
function autoStep() {
  const me = ++autoRun, on = () => me === autoRun && $('#sh-auto').checked && settings.mode === 'shadow' && view === 'watch' && !!ep;
  if (!on()) return;
  playSegment(pi, () => on() && record((i) => on() && playMine(i, () => {
    if (!on()) return;
    if (speechFrom(pi, 1) === null) { $('#sh-auto').checked = false; renderShadow(); return; }
    practiceStep(1, false);
    setTimeout(() => on() && autoStep(), 400);
  })));
}
$('#sh-auto').onchange = (e) => { if (e.target.checked) autoStep(); else { autoRun++; stopRecording(); hushMine(); } };
