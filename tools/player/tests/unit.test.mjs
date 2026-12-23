// Unit tests for the web player's logic. Run: node --test tools/player/tests/
import test from 'node:test';
import assert from 'node:assert/strict';
import { loadPage, loadServiceWorker, mockFetch, readFixture, MemoryCaches } from './harness.mjs';

const PAGE = ['config.js', 'drive.js', 'app.js', 'practice.js', 'edits.js', 'home.js'];
const ep1 = readFixture('Demo-0001.sub.json');

// ---------- app.js ----------
test('merge: newest entry wins in each direction, deletions sync as tombstones', () => {
  const { ev } = loadPage(PAGE);
  const merge = ev('merge');
  const a = { words: { x: { b: 'old', ts: 1 }, y: { b: 'mine', ts: 5 } }, shifts: { 'D/1': { v: 1, ts: 9 } } };
  const b = { words: { x: { b: 'new', ts: 2 }, y: { del: 1, ts: 3 }, z: { b: 'z', ts: 1 } }, progress: { 'D/1': { t: 5, ts: 1 } } };
  const m = merge(a, b);
  assert.equal(m.words.x.b, 'new');          // remote newer
  assert.equal(m.words.y.b, 'mine');         // local newer than the remote deletion
  assert.equal(m.words.z.b, 'z');
  assert.equal(m.shifts['D/1'].v, 1);
  assert.equal(m.progress['D/1'].t, 5);
  assert.deepEqual(Object.keys(m).sort(), ['edits', 'history', 'learn', 'lines', 'progress', 'shifts', 'words']);
  assert.equal(merge({ later: { a: { v: 1, ts: 1 } } }, b).later.a.v, 1);          // a collection this version does not know
  assert.equal(merge(null, b).words.z.b, 'z');
  assert.equal(merge({ words: { y: { b: 'mine', ts: 1 } } }, b).words.y.del, 1);   // newer deletion wins
});

test('pitch accent: high morae get the line, the last one before the fall gets the step', () => {
  const { ev } = loadPage(PAGE);
  const show = (kana, n) => [...ev('pitchHtml')(kana, n).matchAll(/<i class="([^"]*)">([^<]*)/g)].map(([, c, x]) => x + (c.includes('hi') ? '¯' : '') + (c.includes('fall') ? '\\' : '')).join('');
  assert.equal(show('あめ', 1), 'あ¯\\め');              // rain
  assert.equal(show('はし', 2), 'はし¯\\');              // bridge: falls on what follows
  assert.equal(show('ともだち', 0), 'とも¯だ¯ち¯');
  assert.equal(show('だいじょうぶ', 3), 'だい¯じょ¯\\うぶ');     // じょ is one mora
  assert.equal(show('テーブル', 0), 'テー¯ブ¯ル¯');
  assert.match(ev('pitchHtml')('たべる', 2), /xuống giọng sau べ/);
  assert.equal(ev('pitchHtml')('め', 3), '');             // an accent that cannot be: nothing rather than nonsense
  assert.equal(ev('pitchHtml')('', 0), '');
});

test('fixes to Vietnamese lines: laid over the file, follow a renumbered line, vanish once the file says the same', () => {
  const { ctx, ev } = loadPage(PAGE);
  const load = () => { ctx.__d = JSON.parse(JSON.stringify(ep1)); return ev('applyEdits(__d)'); };
  const fix = { v: 'Làm giúp tớ bài tập với.', o: ep1.lines[1].vi, s: 'Demo', ep: '0001', i: 1, at: 2.2, ts: 1 };
  ctx.__fix = fix;
  ctx.__line = ep1.lines[1]; fix.ja = ev('plain(__line)');
  ev("state.edits['Demo/0001/1'] = __fix");
  let d = load();
  assert.deepEqual([d.lines[1].vi, d.lines[1].vi0, d.lines[1].ek], [fix.v, ep1.lines[1].vi, 'Demo/0001/1']);
  assert.equal(d.lines[0].vi, ep1.lines[0].vi);
  fix.i = 3;                                                // the line has another number in a rebuilt file
  assert.equal(load().lines[1].vi, fix.v);
  fix.ja = `(ﾏﾏ) ${ev('plain(__line)')}`; assert.equal(load().lines[1].vi, fix.v);   // written before the speaker names were marked
  fix.ja = 'もうない'; assert.equal(load().lines[1].vi, ep1.lines[1].vi);      // the line is gone: never put on another one
  fix.ja = ev('plain(__line)'); fix.v = ep1.lines[1].vi;    // the fix has been written into the file
  assert.equal(load().lines[1].ek, undefined);
  assert.equal(ev("state.edits['Demo/0001/1'].del"), 1);
});

test('fixes made before the caption marks were removed still sit on their line', () => {
  const { ctx, ev } = loadPage(PAGE);
  ctx.__d = JSON.parse(JSON.stringify(ep1));
  const ja = ev('plain(__d.lines[1])');
  ctx.__fix = { v: '⚞Giúp với! →', o: 'x →', ja: `⚞${ja}→`, s: 'Demo', ep: '0001', i: 1, at: 2.2, ts: 1 };
  ev("state.edits['Demo/0001/1'] = __fix; applyEdits(__d)");
  assert.equal(ctx.__d.lines[1].vi, 'Giúp với!');
  assert.equal(ev("noMarks('Này! →\\nCậu ≫ kia')"), 'Này!\nCậu kia');
  ctx.__fix.v = `${ep1.lines[1].vi} →`;                     // only the mark differs: nothing left to fix
  ev('applyEdits(__d)');
  assert.equal(ev("state.edits['Demo/0001/1'].del"), 1);
});

test('rows of a TV caption: a sentence cut in the middle becomes one row, two speakers stay two', () => {
  const { ctx, ev } = loadPage(PAGE);
  const t = (s, x = {}) => ({ p: [[s, '']], c: '名詞', ...x }), br = { br: 1 };
  const rows = (toks) => { ctx.__l = { t: toks, vi: '' }; ev('joinRows(__l)'); assert.equal(ctx.__l.t.length, toks.length); return ev("plain(__l, '|')"); };
  assert.equal(rows([t('だからって'), br, t('笑う事はないわ'), t('！')]), 'だからって 笑う事はないわ！');
  assert.equal(rows([t('ええ'), t('｡'), br, t('スネ夫も')]), 'ええ｡|スネ夫も');
  assert.equal(rows([t('あのね'), br, t('(ママ)', { sp: 1 }), t('なに')]), 'あのね|なに');
  const vi = (s) => { ctx.__s = s; return ev('joinVi(__s)'); };
  assert.equal(vi('Dù thế\ncũng đâu cần cười đến vậy!'), 'Dù thế cũng đâu cần cười đến vậy!');
  assert.equal(vi('Ừ.\nTớ nghĩ Suneo cũng'), 'Ừ.\nTớ nghĩ Suneo cũng');
  assert.equal(vi('Này\n(Mẹ) Gì thế?'), 'Này\n(Mẹ) Gì thế?');
  assert.equal(vi('"Thôi!"\nCậu ấy nói vậy'), '"Thôi!"\nCậu ấy nói vậy');
  assert.equal(vi('chữ "zu"\nbị ngược rồi'), 'chữ "zu" bị ngược rồi');
  assert.equal(vi(undefined), '');
});

test('a fix written on two rows follows the joined rows, a break typed later stays', () => {
  const { ctx, ev } = loadPage(PAGE);
  const load = () => { ctx.__d = JSON.parse(JSON.stringify(ep1)); ctx.__d.lines[1].vi = 'Giúp tớ\nlàm bài.'; return ev('__d.lines.forEach(joinRows); applyEdits(__d)').lines[1]; };
  ctx.__line = ep1.lines[1];
  ctx.__fix = { v: 'Giúp mình\nlàm bài.', o: 'Giúp tớ\nlàm bài.', ja: ev('plain(__line)'), s: 'Demo', ep: '0001', i: 1, ts: 1 };
  ev("state.edits['Demo/0001/1'] = __fix");
  assert.equal(load().vi, 'Giúp mình làm bài.');
  Object.assign(ctx.__fix, { v: 'Giúp mình\nlàm bài.', o: 'Giúp tớ làm bài.' });
  assert.equal(load().vi, 'Giúp mình\nlàm bài.');
});

test('stop after each line: once per line, also when a frame comes late, not after a jump', () => {
  const { ctx, ev } = loadPage(PAGE);
  ctx.__ep = { series: 'D', id: '1', lines: [{ s: 1, e: 3 }, { s: 3, e: 5 }, { s: 8, e: 9 }] };
  ev('ep = __ep');
  const ended = (a, b) => { ctx.__a = a; ctx.__b = b; return ev('lineEnded(__a, __b)'); };
  assert.equal(ended(2.90, 2.93), 0);
  assert.equal(ended(2.93, 2.96), -1);                      // play again: goes on
  assert.equal(ended(2.90, 3.05), 0);                       // line 1 has begun already: still stop for line 0
  assert.equal(ended(4.95, 5.2), -1);                       // in the silence after line 1
  assert.equal(ended(4.90, 5.0), 1);
  assert.equal(ended(null, 2.93), -1);
  assert.equal(ended(1, 8.5), -1);
});

test('practice skips lines without speech', () => {
  const { ctx, ev } = loadPage(PAGE);
  const w = (x, sp) => ({ p: [[x]], c: '名詞', ...(sp ? { sp: 1 } : {}) });
  ctx.__e = { series: 'D', id: '1', lines: [{ t: [w('はい')] }, { t: [w('（ドアの音）', 1)] }, { t: [w('♬～')] }, { t: [w('うん')] }].map((l, i) => ({ ...l, s: i, e: i + 1 })) };
  assert.deepEqual(ev('ep = __e; JSON.stringify([speechFrom(0, 1), speechFrom(3, -1), speechFrom(3, 1), ep.lines.map(hasSpeech)])'),
    '[3,0,null,[true,false,false,true]]');
});

test('saved words show the newest meaning, or the saved one until the word list is there', () => {
  const { ev } = loadPage(PAGE);
  ev("var w = { s: 'D', m: 'cũ' }");
  assert.equal(ev("meaningOf('x|x', w)"), 'cũ');
  assert.equal(ev("vocab.D = { 'x|x': { m: 'mới' } }; meaningOf('x|x', w)"), 'mới');
});

const LEARN = [...PAGE, 'gloss.js', 'learn.js'];
test('learning: a card comes back later and later, a forgotten one starts again, a word known by heart leaves', () => {
  const { ctx, ev } = loadPage(LEARN);
  ctx.__it = { k: '余計|よけい', s: 'D', ep: '0001', i: 3 };
  const today = ev('dayNo()'), at = () => { const e = ev("state.learn['余計|よけい']"); return e.k ? 'known' : [e.p, e.d - today]; };
  assert.equal(ev('statusOf(__it.k)'), 'unseen');
  ev("state.words[__it.k] = { b: '余計', ts: 1 }"); assert.equal(ev('statusOf(__it.k)'), 'new');      // ☆ wants to be learned
  const seen = [];
  for (let n = 0; n < 7; n++) { ev('answer(__it, true)'); seen.push(at()); }
  assert.deepEqual(seen, [[1, 1], [2, 3], [3, 7], [4, 16], [5, 35], [6, 90], 'known']);
  ev('setLearn([[__it.k, { p: 4, d: 0 }]]); answer(__it, false)');
  assert.deepEqual(at(), [0, 0]);
  assert.deepEqual([...ev('dueKeys()')], ['余計|よけい']);
  ev('answer(__it, true)'); assert.deepEqual([at(), ev('dueKeys().length')], [[1, 1], 0]);
  ev("setLearn([['b|b', { n: 1 }]]); answer({ k: 'b|b', s: 'D' }, false)"); assert.equal(ev('learnedToday()'), 1);         // a review is not a new card
  ev("state.learn['b|b'].f = 1; answer({ k: 'b|b', s: 'D' }, true)"); assert.equal(ev("state.learn['b|b'].f + learnedToday()"), 1);
  const t = (h, m) => new Date(2026, 11, 22, h, m).getTime();
  assert.equal(ev('dayNo')(t(3, 30)), ev('dayNo')(t(3, 30) - 5 * 36e5));         // 3:30 at night is still yesterday evening's day
  assert.equal(ev('dayNo')(t(4, 30)), ev('dayNo')(t(3, 30)) + 1);
});

test('learning: what an episode offers, the most useful first', () => {
  const { ctx, ev } = loadPage(LEARN);
  const w = (l, c = '名詞', x = {}) => ({ p: [[l, '']], l, c, ...x });
  const line = (...t) => ({ s: 0, e: 1, t, vi: 'x' });
  ctx.__v = { 毎度: { m: 'mọi khi', lv: 3, e: 80 }, 易しい: { m: 'dễ', lv: 5, e: 80 }, 稀: { m: 'hiếm', lv: 1, e: 1 }, 大蛇: { m: 'rắn khổng lồ', e: 1 },
    ジャイアン: { m: 'Jaian', e: 90 }, 無: { lv: 2, e: 9 }, 手: { m: 'tay', lv: 4, e: 2 } };
  ctx.__d = { series: 'D', id: '0001', lines: [line(w('毎度'), w('易しい', '形容詞'), w('稀'), w('無')), line(w('大蛇'), w('ジャイアン', '名詞', { pn: 1 })),
    ...Array.from({ length: 3 }, () => line(w('大蛇'))), { ...line(w('手', '動詞'), w('て', '助詞'), w('いる', '動詞')), gs: [['te_iru', 0, 3], ['te_iru', 0, 3], ['nn_da', 1, 2]] }] };
  ctx.__s = [{ series: 'D', episodes: Array(100).fill({}), grammar: { te_iru: { name: '～ている', level: 'N5', short: 'đang…', vi: 'x' }, nn_da: { name: '～んだ', level: 'N4', short: 'y', vi: 'y' } } }];
  ev("seriesList = __s; vocab = { D: __v }; settings.level = 'N4'");
  const pool = () => JSON.parse(ev("JSON.stringify(episodePool('D', __d).map((x) => [x.k, x.n]))"));
  // out: easier than N4, in this episode only, a name, no meaning. In: on no list but said four times
  assert.deepEqual(pool(), [['毎度', 1], ['大蛇', 4], ['手', 1], ['g:nn_da', 1]]);
  ev("state.words['稀'] = { b: '稀', ts: 1 }"); assert.ok(pool().some(([k]) => k === '稀'));            // saved: wanted all the same
  ev("setLearn([['毎度', { k: 1 }], ['大蛇', { n: 1 }], ['手', { n: 1 }], ['g:nn_da', { n: 1 }]])");
  assert.deepEqual([...ev("newRound(episodePool('D', __d)).map((x) => x.k)")].sort(), ['g:nn_da', '大蛇', '手', '稀'].sort());
  assert.equal(ev("JSON.stringify(tally(episodePool('D', __d)))"), '{"known":1,"learning":0,"new":4,"unseen":0}');
  // under the subtitles: a known word has no meaning, one being learned always has
  ev("ep = { series: 'D' }; setLearn([['易しい', { p: 1, d: 9e9 }]])");
  const g = (l, c) => ev('wordGloss')(w(l, c));
  assert.deepEqual([g('毎度'), g('大蛇'), g('易しい', '形容詞')], ['', 'rắn khổng lồ', 'dễ']);
  ctx.__l = ctx.__d.lines[5];
  assert.equal(ev('glossGroups(__l).length'), 1);
  ev("setLearn([['g:nn_da', { k: 1 }]])"); assert.equal(ev('glossGroups(__l).length'), 0);
});

test('home with many series: what is under way from all of them, the one watched last first', () => {
  const { ctx, ev } = loadPage(PAGE);
  const eps = (n, dur = 1300) => Array.from({ length: n }, (_, i) => ({ id: String(i + 1).padStart(4, '0'), name: `T${i + 1}`, lines: 300 - i, dur, vi: true }));
  ctx.__s = [{ series: 'Doraemon', episodes: eps(121) }, { series: 'Maruko', name: 'Chibi Maruko-chan', episodes: eps(700) }, { series: 'Movie', name: 'Phim điện ảnh', kind: 'movie', episodes: eps(12, 6000) }];
  ev("seriesList = __s; state.progress = { 'Doraemon/0003': { t: 100, d: 1300, max: 100, ts: 5 }, 'Maruko/0010': { t: 1290, d: 1300, max: 1290, ts: 9 }, 'Movie/0002': { t: 600, d: 6000, max: 600, ts: 7 } }");
  const rows = () => JSON.parse(ev("JSON.stringify(homeRows(recentFirst()).map((r) => [r.title, r.list.slice(0, 2).map((x) => x.s.series + x.e.id)]))"));
  assert.deepEqual(rows(), [['Xem tiếp', ['Movie0002', 'Doraemon0003']], ['Chibi Maruko-chan, chưa xem', ['Maruko0011', 'Maruko0012']],
    ['Phim điện ảnh, chưa xem', ['Movie0003', 'Movie0004']], ['Doraemon, chưa xem', ['Doraemon0004', 'Doraemon0005']]]);
  const parts = (i) => JSON.parse(ev(`JSON.stringify(partsOf(__s[${i}]).map((x) => x.title))`));
  assert.deepEqual(parts(0), ['1–24', '25–48', '49–72', '73–96', '97–121', 'Chưa xem', 'Ít thoại, dễ nghe']);
  assert.deepEqual(parts(1), ['1–100', '101–200', '201–300', '301–400', '401–500', '501–600', '601–700', 'Chưa xem', 'Đã xem', 'Ít thoại, dễ nghe']);
  assert.deepEqual(parts(2), ['Tất cả', 'Chưa xem']);
  assert.deepEqual([ev('epTitle(__s[0], __s[0].episodes[2])'), ev('epTitle(__s[2], __s[2].episodes[2])')], ['3. T3', 'T3']);      // a film has no number
  assert.equal(ev("searchEpisodes(__s[2], '2').length"), 0);
  ev('state.progress = {}'); assert.deepEqual(rows(), [['Doraemon, chưa xem', ['Doraemon0001', 'Doraemon0002']]]);
});

test('a word is said by its reading, by a Japanese voice only', async () => {
  const { ev } = loadPage(PAGE);
  const s = ev('sayable');
  assert.deepEqual([s('明日', 'あした'), s('歯', 'は'), s('すごい', 'すごい'), s('うわぁ', 'うわ'), s('人形', '')], ['あした', '歯', 'すごい', 'うわぁ', '人形']);
  assert.equal(await ev("say('あした')"), false);               // no speech on this device
});

test('learning: a sentence is found again when its line moved', async () => {
  const { ctx, ev } = loadPage(LEARN);
  ctx.__d = JSON.parse(JSON.stringify(ep1)); ctx.__d.id = '0001';
  ev("epCache.set('Demo/0001', __d)");
  const at = await ev("sentenceOf({ k: '手伝う|てつだう', s: 'Demo', ep: '0001', i: 3 }).then((x) => [x.line.s, x.from, x.to])");
  assert.deepEqual([...at], [2.2, 2, 3]);
  assert.equal(await ev("sentenceOf({ k: 'ない|x', s: 'Demo', ep: '0001', i: 0 })"), null);
});

test('full storage does not stop the player', () => {
  const { ev } = loadPage(PAGE);
  ev("console = { ...console, warn() {} }; localStorage.setItem = () => { throw new Error('QuotaExceededError'); }");
  ev("put('words', 'a|a', { b: 'a' })");
  assert.equal(ev("state.words['a|a'].b"), 'a');
});

test('list of fixes: one row each, line breaks written as " / "', () => {
  const { ev } = loadPage(PAGE);
  assert.equal(ev("editsTSV([{ s: 'Demo', ep: '0001', i: 1, ja: 'あ\\tい', o: 'a\\nb', v: 'c\\nd' }])"),
    'ep\tline\tja\told\tnew\nDemo-0001\t1\tあ い\ta / b\tc / d\n');
});

test('saving to Drive first takes in what another device saved', async () => {
  const { ctx, ev } = loadPage(PAGE);
  ctx.__remote = { edits: { 'Demo/0001/0': { v: 'từ điện thoại', ts: 50, i: 0, ja: 'x' } }, progress: { 'Demo/0001': { t: 1, ts: 1 } } };
  ev(`src = drive; drive.token = 't'; drive.expires = Date.now() + 3600e3;
    drive.loadState = async () => __remote; drive.saveState = async (s) => { __saved = JSON.parse(JSON.stringify(s)); };
    var __saved; state.progress['Demo/0001'] = { t: 9, ts: 9 }; dirty = true`);
  await ev('pushState()');
  assert.equal(ev("__saved.edits['Demo/0001/0'].v"), 'từ điện thoại');
  assert.equal(ev("__saved.progress['Demo/0001'].t"), 9);
  assert.equal(ev('dirty'), false);
  ev("drive.saveState = async () => { throw new Error('offline'); }; dirty = true; console = { ...console, warn() {} }");
  await ev('pushState()');
  assert.equal(ev('dirty'), true);                          // tried again later
});

test('Nghĩa mode: short meanings, only from the chosen level, names and easy words left clean', () => {
  const { ctx, ev } = loadPage([...PAGE, 'gloss.js']);
  const shortMeaning = ev('shortMeaning');
  assert.equal(shortMeaning('bài tập về nhà'), 'bài tập về nhà');
  assert.equal(shortMeaning('đói; (chỗ) vắng'), 'đói');
  assert.equal(shortMeaning('cách làm (しょうがない: hết cách)'), 'cách làm');
  assert.equal(shortMeaning('giúp đỡ, phụ giúp'), 'giúp đỡ');
  assert.ok(shortMeaning('một nghĩa rất là dài dòng không vừa chỗ').length <= 19);
  assert.equal(shortMeaning('(bụng) đói; (chỗ) vắng'), 'đói');
  assert.equal(shortMeaning('(đuôi quá khứ)'), 'đuôi quá khứ');
  assert.equal(shortMeaning('(かもしれない: có lẽ)'), 'có lẽ');
  assert.equal(shortMeaning('(trong もったいない) phí, uổng'), 'phí');
  assert.equal(shortMeaning(''), '');
  ctx.__v = { 宿題: { m: 'bài tập về nhà', lv: 5 }, 手伝う: { m: 'giúp đỡ', lv: 4 }, 余計: { m: 'thừa', lv: 2 },
    口出し: { m: 'xen vào' }, のび太: { m: 'Nobita' }, ああ: { m: 'à', lv: 5 } };
  ev("ep = { series: 'Demo' }; vocab = { Demo: __v }");
  const g = (l, c = '名詞', x = {}) => ev('wordGloss')({ l, c, p: [[l, '']], ...x });
  ev("settings.level = 'N5'");
  assert.deepEqual([g('宿題'), g('手伝う', '動詞'), g('余計')], ['bài tập về nhà', 'giúp đỡ', 'thừa']);
  ev("settings.level = 'N4'");
  assert.deepEqual([g('宿題'), g('手伝う', '動詞'), g('余計'), g('口出し')], ['', 'giúp đỡ', 'thừa', 'xen vào']);
  ev("settings.level = 'N1'");
  assert.deepEqual([g('手伝う', '動詞'), g('余計'), g('口出し')], ['', '', 'xen vào']);   // not on the lists = always shown
  assert.equal(g('のび太', '名詞', { pn: 1 }), '');                    // a name
  assert.equal(g('のび太', '名詞', { sp: 1 }), '');                    // speaker tag
  assert.equal(g('ああ', '感動詞'), '');
  assert.equal(g('を', '助詞'), '');
  assert.equal(g('無い'), '');                                          // no meaning in the vocab
});

test('Nghĩa mode: grammar underlines from the level, never two on one word, inside one row', () => {
  const { ctx, ev } = loadPage([...PAGE, 'gloss.js']);
  ctx.__s = [{ series: 'Demo', grammar: {
    te_iru: { name: '～ている', level: 'N5', short: 'đang…', vi: 'x' },
    te_shimau: { name: '～てしまう', level: 'N4', short: '…mất rồi', vi: 'x' },
    kuse_ni: { name: '～くせに', level: 'N3', short: 'vậy mà còn…', vi: 'x' },
    ne: { name: '～ね', level: 'N5', short: '…nhỉ', vi: 'x' } } }];
  ev("seriesList = __s; ep = { series: 'Demo' }; vocab = { Demo: {} }");
  const tok = (s) => ({ p: [[s, '']], c: '助詞' });
  ctx.__line = { t: ['食べ', 'て', 'しまっ', 'て', 'いる', 'くせ', 'に', { br: 1 }, 'ね', 'よ'].map((x) => (typeof x === 'string' ? tok(x) : x)),
    gs: [['te_iru', 3, 5], ['te_shimau', 1, 3], ['kuse_ni', 4, 7], ['ne', 6, 9], ['nope', 0, 1]] };
  const groups = () => JSON.parse(ev('JSON.stringify(glossGroups(__line).map((x) => [x.id, x.a, x.b]))'));
  ev("settings.level = 'N5'");
  // くせに (N3) beats ている (N5) on いる; ね crosses the line break: dropped; unknown id dropped
  assert.deepEqual(groups(), [['te_shimau', 1, 3], ['kuse_ni', 4, 7]]);
  ev("settings.level = 'N3'");
  assert.deepEqual(groups(), [['kuse_ni', 4, 7]]);
  ev("settings.level = 'N2'");
  assert.deepEqual(groups(), []);
  ev("settings.level = 'N5'; settings.gramStyle = 'label'");
  const html = ev('glossHTML(__line, 0)');
  assert.equal((html.match(/class="gg"/g) || []).length, 2);
  assert.match(html, /<span class="ggm">vậy mà còn…<\/span>/);
  assert.match(html, /<br>/);
  assert.equal(ev('glossHTML({ t: [] }, 0)'), '');
  // くせ in くせに is grammar: no "thói quen" under it; 食べよう keeps "ăn"
  ctx.__v2 = { 癖: { m: 'thói quen', lv: 3 }, 食べる: { m: 'ăn', lv: 5 }, 子: { m: 'đứa trẻ', lv: 4 } };
  ev('vocab = { Demo: __v2 }');
  ctx.__l2 = { t: [{ p: [['子', 'こ']], c: '名詞', l: '子' }, { p: [['の', '']], c: '助詞' }, { p: [['くせ', '']], c: '名詞', l: '癖' }, { p: [['に', '']], c: '助詞' },
    { p: [['食べよう', '']], c: '動詞', l: '食べる' }], gs: [['kuse_ni', 1, 4], ['volitional_x', 4, 5]] };
  ev("seriesList[0].grammar.volitional_x = { name: '～よう', level: 'N4', short: '…nhé', vi: 'x' }");
  const h2 = ev('glossHTML(__l2, 0)');
  assert.match(h2, /đứa trẻ/);
  assert.doesNotMatch(h2, /thói quen/);
  assert.match(h2, /<span class="gm">ăn<\/span>/);
});

test('Nghĩa mode: helper words of a pattern stay clean even when the pattern is below the level', () => {
  const { ctx, ev } = loadPage([...PAGE, 'gloss.js']);
  ctx.__s = [{ series: 'Demo', grammar: { te_shimau: { name: 'x', level: 'N4', short: '…mất rồi', vi: 'x' }, nasai: { name: 'x', level: 'N5', short: '…đi!', vi: 'x' } } }];
  ctx.__v = { 仕舞う: { m: 'cất' }, 為さる: { m: 'làm', lv: 4 }, 壊れる: { m: 'hỏng', lv: 2 }, 相手: { m: 'đối phương', lv: 3 } };
  ev("seriesList = __s; ep = { series: 'Demo' }; vocab = { Demo: __v }; settings.level = 'N3'");
  const w = (l, c = '動詞') => ({ p: [[l, '']], c, l });
  const gm = (line) => { ctx.__l = line; return (ev('glossHTML(__l, 0)').match(/class="gm">[^<]*/g) || []).map((x) => x.slice(11)); };
  assert.deepEqual(gm({ t: [w('壊れる'), { p: [['て', '']], c: '助詞' }, w('仕舞う')], gs: [['te_shimau', 1, 3]] }), ['hỏng']);
  ev("settings.level = 'N4'");
  assert.deepEqual(gm({ t: [w('為さる')], gs: [['nasai', 0, 1]] }), []);
  assert.deepEqual(gm({ t: [{ p: [['しか', '']], c: '助詞' }, w('相手', '名詞'), w('無い', '形容詞')], gs: [['shika_nai', 0, 3]] }), ['đối phương']);
});

test('Nghĩa mode: labels never overlap, stay by their word, and open the line only when nothing else helps', () => {
  const { ev } = loadPage([...PAGE, 'gloss.js']);
  const arrange = ev('arrangeRow');
  const it = (x0, x1, w, g = false) => ({ x0, x1, w, g });
  const check = (items) => {
    for (const a of items) assert.ok(a.left <= a.x1 && a.left + a.w >= a.x0, `off its word: ${JSON.stringify(a)}`);
    for (const a of items) for (const b of items) if (a !== b && a.lane === b.lane) assert.ok(a.left + a.w <= b.left + 0.01 || b.left + b.w <= a.left + 0.01, 'overlap');
  };
  let r = [it(100, 120, 60, true)];                         // long label under a short word: centred, the word stays put
  assert.equal(arrange(r, 0, 500, 4), null); assert.equal(r[0].left, 80);
  r = [it(0, 20, 60)]; arrange(r, 0, 500, 4); assert.equal(r[0].left, 0);              // not past the edge
  r = [it(100, 140, 50), it(140, 180, 50)];                 // a little too close: both slide
  assert.equal(arrange(r, 0, 500, 4), null); check(r); assert.deepEqual(r.map((x) => x.lane), [0, 0]);
  // at the left edge the first label cannot move away: a grammar label gives way downwards, whichever comes first
  r = [it(100, 120, 60), it(120, 140, 80, true)];
  assert.equal(arrange(r, 100, 500, 4), null); check(r); assert.deepEqual(r.map((x) => x.lane), [0, 1]);
  r = [it(100, 120, 80, true), it(120, 140, 60)];
  assert.equal(arrange(r, 100, 500, 4), null); check(r); assert.deepEqual(r.map((x) => x.lane), [1, 0]);
  r = [it(100, 120, 60), it(120, 140, 60)];                 // two word meanings: the second word needs more room
  const more = arrange(r, 100, 500, 4);
  assert.ok(more.item === r[1] && more.by > 0);
  r = [it(100, 120, 60), it(120 + more.by, 140 + more.by, 60)];
  assert.equal(arrange(r, 100, 500, 4), null); check(r);
});

test('Nghĩa mode, bubble style: patterns are underlined, no grammar label on screen', () => {
  const { ctx, ev } = loadPage([...PAGE, 'gloss.js']);
  ctx.__s = [{ series: 'Demo', grammar: { te_kuru: { name: '～てくる', level: 'N4', short: '…đến', vi: 'x' } } }];
  ctx.__l = { t: [{ p: [['て', '']], c: '助詞' }, { p: [['き', '']], c: '動詞' }], gs: [['te_kuru', 0, 2]] };
  ev("seriesList = __s; ep = { series: 'Demo' }; vocab = { Demo: {} }; settings.level = 'N4'; settings.gramStyle = 'label'");
  assert.match(ev('glossHTML(__l, 0)'), /class="ggm"/);
  const html = ev("settings.gramStyle = 'bubble'; glossHTML(__l, 0)");
  assert.match(html, /class="gg" data-g="te_kuru"/); assert.doesNotMatch(html, /ggm/);
});

test('Nghĩa mode: a word stays in one piece with its particles and endings', () => {
  const { ctx, ev } = loadPage([...PAGE, 'gloss.js']);
  ctx.__s = [{ series: 'Demo', grammar: { te_kuru: { name: '～てくる', level: 'N4', short: '…đến / …dần', vi: 'x' } } }];
  ev("seriesList = __s; ep = { series: 'Demo' }; vocab = { Demo: {} }; settings.level = 'N4'");
  const w = (x, c) => ({ p: [[x, '']], c });
  ctx.__l = { t: [w('どこ', '代名詞'), w('から', '助詞'), w('　', '空白'), w('入っ', '動詞'), w('て', '助詞'), w('き', '動詞'), w('た', '助動詞'), w('の', '助詞'), w('！', '補助記号'),
    w('「', '補助記号'), w('家', '名詞'), w('」', '補助記号')], gs: [['te_kuru', 4, 6]] };
  const text = ev('glossHTML(__l, 0)').replace(/<i class="an">.*?<\/i>/g, '').replace(/<span class="gc">/g, '|').replace(/<[^>]*>/g, '');
  assert.equal(text, '|どこから　|入ってきたの！|「家」');
});

test('hearts follow their line when a rebuilt file numbers the lines differently', () => {
  const { ctx, ev } = loadPage(PAGE);
  ctx.__d = JSON.parse(JSON.stringify(ep1));
  ev("ep = __d; state.lines['Demo/0001/3'] = { s: 'Demo', ep: '0001', i: 3, text: plain(ep.lines[1]), ts: 1 }; state.lines['Demo/0001/0'] = { i: 0, text: 'もうない', ts: 1 }");
  assert.equal(ev('JSON.stringify([...favKeys()])'), '[[1,"Demo/0001/3"]]');
});

test('a file asked for twice at once is downloaded once', async () => {
  const { ev } = loadPage(PAGE);
  ev("var __c = []; src = { json: async (n) => { __c.push(n); return n.includes('vocab') ? { a: { m: 'x' } } : { series: 'D', id: '1', lines: [] }; } }; seriesList = [{ series: 'D', episodes: [{ id: '1', sub: 'D-1.sub.json' }] }]");
  await ev("Promise.all([getVocab('D'), getVocab('D'), getEpisode('D', '1'), getEpisode('D', '1')])");
  assert.equal(ev('JSON.stringify(__c)'), '["D.vocab.json","D-1.sub.json"]');
});

test('vocab: a failed download is tried again', async () => {
  const { ev } = loadPage(PAGE);
  ev("var __n = 0; src = { json: async () => { if (!__n++) throw new Error('offline'); return { a: { m: 'x' } }; } }; console = { ...console, warn() {} }");
  assert.equal((await ev("getVocab('Demo')")).a, undefined);
  assert.equal((await ev("getVocab('Demo')")).a.m, 'x');
});

test('lineAt finds the line on screen, honouring the per-episode subtitle shift', () => {
  const { ctx, ev } = loadPage(PAGE);
  ctx.__ep = ep1;
  ev('ep = __ep');
  const lineAt = ev('lineAt');
  assert.equal(lineAt(0.1), -1);             // before the first line
  assert.equal(lineAt(0.5), 0);
  assert.equal(lineAt(3.0), 1);
  assert.equal(lineAt(100), ep1.lines.length - 1);
  ev("state.shifts['Demo/0001'] = { v: 1.0, ts: 1 }");   // subtitles 1 s later
  assert.equal(lineAt(3.0), 0);
  assert.equal(lineAt(3.3), 1);
  ev("state.shifts['Demo/0001'] = { v: -1.0, ts: 1 }");  // 1 s earlier
  assert.equal(lineAt(1.3), 1);
});

test('text helpers: plain text, Anki furigana, HTML escaping, time format', () => {
  const { ev } = loadPage(PAGE);
  const line = ep1.lines[1];                   // 宿題を手伝ってよ。
  assert.equal(ev('plain')(line), '宿題を手伝ってよ。');
  const furi = ev('ankiFuri')(line);
  assert.match(furi, /宿題\[しゅくだい\]/);
  assert.match(furi, /手伝\[てつだ\]って/);
  assert.equal(ev('ankiFuri')(line, 0), '<b> 宿題[しゅくだい]</b>を 手伝[てつだ]ってよ。');
  assert.equal(ev('htmlMark')(line, 0), '<b>宿題</b>を手伝ってよ。');
  assert.equal(ev('esc')('<a href="x">&'), '&lt;a href=&quot;x&quot;&gt;&amp;');
  assert.equal(ev('fmt')(125.9), '2:05');
  // the speaker tag （のび太） is kept out of the clickable words
  assert.ok(ep1.lines[0].t.some((t) => t.sp));
  assert.equal(ev('plain')(ep1.lines[0]), 'ドラえもん！');
});

test('Anki export: header lines, tab-separated, no tabs or newlines leaking from cells', () => {
  const { ctx, ev } = loadPage(PAGE);
  ev('download = (name, text, type) => { __dl = { name, text, type }; }');
  const row = ev('wordRow')({ b: '宿題', r: 'しゅくだい', hv: 'túc đề', m: 'bài tập\tvề nhà', c: '名詞', ja: '<b>宿題</b>を…', furi: 'f', vi: 'Giúp\ntớ', s: 'Demo', ep: '0001', at: 2.2 });
  ev('exportList')('anki', [row], ev('WORD_COLS'), 'tu');
  const lines = ctx.__dl.text.split('\n');
  assert.equal(lines[0], '#separator:tab');
  assert.equal(lines[1], '#html:true');
  assert.equal(lines[2], '#columns:Từ\tCách đọc\tNghĩa\tTừ loại\tCâu ví dụ\tCâu (furigana)\tDịch câu\tNguồn\tHán Việt');
  assert.deepEqual(lines[3].split('\t'), ['宿題', 'しゅくだい', 'bài tập về nhà', 'Danh từ', '<b>宿題</b>を…', 'f', 'Giúp tớ', 'Demo 0001 0:02', 'TÚC ĐỀ']);
  assert.match(ctx.__dl.name, /^tu-anki-\d{4}-\d\d-\d\d\.txt$/);
});

test('CSV export: BOM for Excel, quoted cells, <b> stripped', () => {
  const { ctx, ev } = loadPage(PAGE);
  ev('download = (name, text, type) => { __dl = { name, text, type }; }');
  ev('exportList')('csv', [['<b>宿題</b>', 'say "hi", ok']], ['A', 'B'], 'x');
  assert.equal(ctx.__dl.text, '﻿"A","B"\r\n"宿題","say ""hi"", ok"');
  ctx.__dl = null;
  ev('exportList')('csv', [], ['A'], 'x');      // nothing to export -> no file
  assert.equal(ctx.__dl, null);
});

// ---------- practice.js (dictation) ----------
test('dictation: normalisation, targets and scoring', () => {
  const { ev } = loadPage(PAGE);
  const norm = ev('norm'), targets = ev('targets'), align = ev('align');
  assert.equal(norm('ドラエモン！'), 'どらえもん');               // katakana -> hiragana, punctuation dropped
  assert.equal(norm('ＡＢＣ１２３　です。'), 'abc123です');       // full-width -> half-width
  const tg = targets(ep1.lines[1]);
  assert.equal(tg.reading, 'しゅくだいをてつだってよ');
  assert.equal(tg.surface, '宿題を手伝ってよ');
  assert.equal(align(tg.reading, norm('しゅくだいをてつだってよ')).score, 1);
  assert.equal(align(tg.surface, norm('宿題を手伝ってよ。')).score, 1);
  const half = align(tg.reading, 'しゅくだい');
  assert.ok(half.score > 0.3 && half.score < 0.6, String(half.score));
  assert.deepEqual([...half.ok.slice(0, 5)], [true, true, true, true, true]);   // copy: array from the vm realm
  assert.equal(align('', '').score, 1);
});

// ---------- drive.js ----------
const driveFile = (id, name, size = 10) => ({ id, name, size: String(size) });

test('local server is only probed over http or on localhost', async () => {
  const { ev } = loadPage(PAGE);
  const isLocal = ev('isLocalServer');
  assert.equal(isLocal({ protocol: 'http:', hostname: '192.168.1.5' }), true);
  assert.equal(isLocal({ protocol: 'https:', hostname: 'localhost' }), true);
  assert.equal(isLocal({ protocol: 'https:', hostname: 'dungmt2808.github.io' }), false);

  const fetch = mockFetch(() => ({ status: 404 }));
  const hosted = loadPage(PAGE, { location: 'https://dungmt2808.github.io/anime-songngu/', fetch });
  assert.equal(await hosted.ev('new LocalSource().available()'), false);
  assert.equal(fetch.calls.length, 0);
});

test('Drive list(): all pages read, newest copy of a name wins, stale cached ids dropped', async () => {
  const pages = {
    '': { nextPageToken: 'p2', files: [driveFile('NEW', 'Demo.index.json'), driveFile('S1', 'Demo-0001.sub.json'), driveFile('x', 'notes.txt')] },
    p2: { files: [driveFile('OLD', 'Demo.index.json'), driveFile('V', 'Demo.vocab.json')] },
  };
  const fetch = mockFetch((u) => ({ body: pages[u.searchParams.get('pageToken') || ''] }));
  const { ctx, ev } = loadPage(PAGE, { fetch });
  ctx.localStorage.setItem('driveIds', JSON.stringify({ 'Gone.sub.json': { id: 'gone' }, 'Demo-0001.mp4': { id: 'vid' } }));
  ev("__d = new DriveSource({ googleClientId: 'cid' }); __d.token = 'tok'; __d.expires = Date.now() + 3600e3");
  assert.deepEqual([...await ev('__d.list()')], ['Demo.index.json']);
  const ids = ev('__d.ids');
  assert.equal(ids['Demo.index.json'].id, 'NEW');
  assert.equal(ids['Demo.vocab.json'].id, 'V');
  assert.equal(ids['notes.txt'], undefined);
  assert.equal(ids['Gone.sub.json'], undefined);          // no longer on Drive
  assert.equal(ids['Demo-0001.mp4'].id, 'vid');           // videos are looked up on demand, keep them
  assert.deepEqual(JSON.parse(ctx.localStorage.getItem('driveIds'))['Demo.index.json'], { id: 'NEW', size: 10 });
  const first = fetch.calls[0];
  assert.equal(first.init.headers.Authorization, 'Bearer tok');
  assert.equal(first.url.searchParams.get('orderBy'), 'modifiedTime desc');
  assert.match(first.url.searchParams.get('q'), /mimeType = 'application\/json'.*and trashed = false$/);
  assert.equal(fetch.calls.length, 2);
});

test('Drive folder setting restricts every query to that folder', async () => {
  const fetch = mockFetch(() => ({ body: { files: [] } }));
  const { ev } = loadPage(PAGE, { fetch });
  ev("__d = new DriveSource({ googleClientId: 'cid', driveFolderId: 'FOLDER' }); __d.token = 't'; __d.expires = Date.now() + 3600e3");
  await ev('__d.list()');
  assert.match(fetch.calls[0].url.searchParams.get('q'), /and 'FOLDER' in parents$/);
});

test("Drive find(): escapes quotes, prefers the newest file, caches the id", async () => {
  const fetch = mockFetch(() => ({ body: { files: [driveFile('A1', "Nobita's.mp4", 99)] } }));
  const { ev } = loadPage(PAGE, { fetch });
  ev("__d = new DriveSource({ googleClientId: 'cid' }); __d.token = 't'; __d.expires = Date.now() + 3600e3");
  assert.deepEqual({ ...await ev(`__d.find("Nobita's.mp4")`) }, { id: 'A1', size: 99, m: undefined });
  assert.match(fetch.calls[0].url.searchParams.get('q'), /^name = 'Nobita\\'s\.mp4'/);
  assert.equal(fetch.calls[0].url.searchParams.get('orderBy'), 'modifiedTime desc');
  await ev(`__d.find("Nobita's.mp4")`);
  assert.equal(fetch.calls.length, 1);
});

test('Drive json(): a re-uploaded file (stale id) is looked up again once', async () => {
  const fetch = mockFetch((u) => {
    if (u.pathname.endsWith('/files/OLD')) return { status: 404, body: 'gone' };
    if (u.pathname.endsWith('/files/NEW')) return { body: { ok: true } };
    return { body: { files: [driveFile('NEW', 'Demo.vocab.json')] } };
  });
  const { ctx, ev } = loadPage(PAGE, { fetch });
  ctx.localStorage.setItem('driveIds', JSON.stringify({ 'Demo.vocab.json': { id: 'OLD', size: 1 } }));
  ev("__d = new DriveSource({ googleClientId: 'cid' }); __d.token = 't'; __d.expires = Date.now() + 3600e3");
  assert.equal((await ev("__d.json('Demo.vocab.json')")).ok, true);
  assert.equal(ev('__d.ids')['Demo.vocab.json'].id, 'NEW');
});

test('Drive after the Google hour: lists, words and opened episodes come from this device, a video asks to sign in', async () => {
  const caches = new MemoryCaches(), store = await caches.open('songngu-data');
  let offline = false;
  const fetch = mockFetch(() => { if (offline) throw new TypeError('Failed to fetch'); return { status: 401, body: '' }; });
  const { ctx, ev } = loadPage(PAGE, { fetch, caches });
  const ids = { 'Demo.index.json': { id: 'I', size: 1, m: '1' }, 'Demo-0001.sub.json': { id: 'S', size: 1, m: '1' }, 'Demo-0001.mp4': { id: 'V', size: 9 } };
  ctx.localStorage.setItem('driveIds', JSON.stringify(ids));
  const make = () => ev("__d = new DriveSource({ googleClientId: 'cid' })");
  make(); await assert.rejects(ev('__d.ready()'), { message: 'signin' });            // never signed in here, or signed out
  ctx.localStorage.setItem('driveUsed', '1');
  await store.put('https://songngu.cache/I?m=1', new Response('{"series":"Demo"}'));
  make(); assert.equal(await ev('__d.ready()'), true);
  assert.deepEqual([...await ev('__d.list()')], ['Demo.index.json']);
  assert.equal(ev('__d.old'), true);
  assert.equal((await ev("__d.json('Demo.index.json')")).series, 'Demo');
  await assert.rejects(ev("__d.json('Demo-0001.sub.json')"), { message: 'signin' });      // never opened here
  await assert.rejects(ev("__d.videoURL('Demo-0001.mp4')"), { message: 'signin' });
  assert.equal(fetch.calls.length, 0);
  assert.equal(ev('__d.ids')['Demo-0001.sub.json'].id, 'S');                              // still known for later
  // signed in, but the network is gone
  offline = true; ev("__d.token = 't'; __d.expires = Date.now() + 3600e3");
  assert.deepEqual([...await ev('__d.list()')], ['Demo.index.json']);
  assert.equal(ev('__d.old'), true);
  await assert.rejects(ev("__d.json('Demo-0001.sub.json')"), /Failed to fetch/);
  assert.equal(ev('__d.ids')['Demo-0001.sub.json'].id, 'S');
});

test('a saved line is found by its words: matching the episode again moved it', () => {
  const { ctx, ev } = loadPage(PAGE);
  ctx.__d = JSON.parse(JSON.stringify(ep1));
  ev('ep = __d'); const ja = ev('plain(ep.lines[2])'), at = ep1.lines[2].s;
  ctx.__d.lines.forEach((l) => { l.s += 4; l.e += 4; });
  assert.equal(ev(`timeOfLine(2, ${JSON.stringify(ja)}, ${at})()`), at + 4);
  assert.equal(ev(`timeOfLine(0, ${JSON.stringify(ja)}, ${at})()`), at + 4);              // another number too
  assert.equal(ev(`timeOfLine(2, 'もうない', ${at})()`), at);                              // gone: the time noted then
  ev("state.shifts['Demo/0001'] = { v: 1.5, ts: 1 }");
  assert.equal(ev('timeOfLine(1)()'), ep1.lines[1].s + 4 + 1.5);                            // an example sentence, with the shift of its episode
});

test('Drive: an expired token turns into a sign-in request', async () => {
  const fetch = mockFetch(() => ({ status: 401, body: 'expired' }));
  const { ev } = loadPage(PAGE, { fetch });
  ev("__d = new DriveSource({ googleClientId: 'cid' }); __d.token = 't'; __d.expires = Date.now() + 3600e3");
  await assert.rejects(ev('__d.list()'), { message: 'signin' });
  assert.equal(ev('__d.signedIn()'), false);
});

test('Drive videoURL(): through the service worker when it controls the page, else a direct URL', async () => {
  const withSw = loadPage(PAGE, { navigator: { serviceWorker: { controller: {} } } });
  withSw.ev("__d = new DriveSource({ googleClientId: 'cid' }); __d.token = 'a b'; __d.expires = Date.now() + 3600e3; __d.ids['v.mp4'] = { id: 'VID', size: 123 }");
  assert.equal(await withSw.ev("__d.videoURL('v.mp4')"), 'gdrive/VID?t=a%20b&size=123');
  const noSw = loadPage(PAGE);
  noSw.ev("__d = new DriveSource({ googleClientId: 'cid' }); __d.token = 'tok'; __d.expires = Date.now() + 3600e3; __d.ids['v.mp4'] = { id: 'VID', size: 123 }");
  assert.equal(await noSw.ev("__d.videoURL('v.mp4')"), 'https://www.googleapis.com/drive/v3/files/VID?alt=media&access_token=tok');
});

test('Drive saveState(): creates the app-data file once, then updates it in place', async () => {
  const fetch = mockFetch((u, init) => (init.method === 'POST' ? { body: { id: 'STATE' } } : { body: {} }));
  const { ev } = loadPage(PAGE, { fetch });
  ev("__d = new DriveSource({ googleClientId: 'cid' }); __d.token = 't'; __d.expires = Date.now() + 3600e3");
  await ev('__d.saveState({ words: {} })');
  await ev('__d.saveState({ words: { a: 1 } })');
  assert.equal(fetch.calls[0].init.method, 'POST');
  assert.match(fetch.calls[0].url.href, /uploadType=multipart/);
  assert.equal(fetch.calls[1].init.method, 'PATCH');
  assert.match(fetch.calls[1].url.pathname, /\/files\/STATE$/);
  assert.equal(fetch.calls[1].init.body, '{"words":{"a":1}}');
});

// ---------- sw.js (video streaming proxy) ----------
function swWith(handler) {
  const fetch = mockFetch(handler);
  return { ...loadServiceWorker({ fetch }), fetch };
}
const videoBody = (n) => ({ status: 206, body: 'x'.repeat(n), headers: { 'content-type': 'video/mp4', 'content-length': String(n) } });

test('service worker forwards a byte range with the token and rebuilds Content-Range', async () => {
  const { ev, fetch } = swWith(() => videoBody(100));
  const res = await ev('streamDrive')('FILE', 'tok', 1000, new Request('https://example.github.io/gdrive/FILE', { headers: { range: 'bytes=100-199' } }));
  assert.equal(res.status, 206);
  assert.equal(res.headers.get('content-range'), 'bytes 100-199/1000');
  assert.equal(fetch.calls[0].init.headers.Authorization, 'Bearer tok');
  assert.equal(fetch.calls[0].init.headers.Range, 'bytes=100-199');
  assert.equal(fetch.calls[0].url.href, 'https://www.googleapis.com/drive/v3/files/FILE?alt=media');
});

test('service worker turns a suffix range (bytes=-N) into an absolute one', async () => {
  const { ev, fetch } = swWith(() => videoBody(100));
  const res = await ev('streamDrive')('F', 't', 1000, new Request('https://e/gdrive/F', { headers: { range: 'bytes=-100' } }));
  assert.equal(fetch.calls[0].init.headers.Range, 'bytes=900-');
  assert.equal(res.headers.get('content-range'), 'bytes 900-999/1000');
});

test('service worker: whole file, ignored range, and Drive errors', async () => {
  let r = await swWith(() => ({ status: 200, body: 'y'.repeat(1000) })).ev('streamDrive')('F', 't', 1000, new Request('https://e/gdrive/F'));
  assert.equal(r.status, 200);
  assert.equal(r.headers.get('content-length'), '1000');
  r = await swWith(() => ({ status: 200, body: 'y'.repeat(1000), headers: { 'content-length': '1000' } }))
    .ev('streamDrive')('F', 't', 1000, new Request('https://e/gdrive/F', { headers: { range: 'bytes=500-' } }));
  assert.equal(r.headers.get('content-range'), 'bytes 0-999/1000');     // server sent everything from 0
  r = await swWith(() => ({ status: 403, body: 'quota' })).ev('streamDrive')('F', 't', 1000, new Request('https://e/gdrive/F'));
  assert.equal(r.status, 403);
  assert.equal(await r.text(), 'quota');
});

test('service worker only answers its own gdrive/ URLs', () => {
  const { listeners } = swWith(() => videoBody(1));
  const answered = [];
  const send = (url) => listeners.fetch({ request: new Request(url), respondWith: (p) => answered.push(url) });
  send('https://example.github.io/anime-songngu/gdrive/ABC_d-1?t=x&size=5');
  send('https://example.github.io/anime-songngu/app.js');
  send('https://other.site/gdrive/ABC');
  assert.deepEqual(answered, ['https://example.github.io/anime-songngu/gdrive/ABC_d-1?t=x&size=5']);
});

// ---------- staying signed in ----------
test('the Google token survives closing and reopening the app (until it expires)', () => {
  const page = loadPage(PAGE);
  page.ctx.localStorage.setItem('driveToken', JSON.stringify({ token: 'tok', expires: Date.now() + 40 * 60e3 }));
  page.ev("__d = new DriveSource({ googleClientId: 'cid' })");
  assert.equal(page.ev('__d.signedIn()'), true);
  assert.ok(page.ev('__d.minutesLeft()') > 39);
  const old = loadPage(PAGE);
  old.ctx.localStorage.setItem('driveToken', JSON.stringify({ token: 'tok', expires: Date.now() + 30e3 }));
  old.ev("__d = new DriveSource({ googleClientId: 'cid' })");
  assert.equal(old.ev('__d.signedIn()'), false);                // nearly expired: treated as signed out
});

test('sign-in asks Google without forcing the consent screen, then remembers and shares the token', async () => {
  const posted = [];
  const { ctx, ev } = loadPage(PAGE, { navigator: { serviceWorker: { controller: { postMessage: (m) => posted.push(m) } } } });
  let asked = null;
  ctx.google = { accounts: { oauth2: { initTokenClient: (o) => ({ requestAccessToken: (r) => { asked = r; o.callback({ access_token: 'NEW', expires_in: 3599 }); } }), revoke() {} } } };
  ev("__d = new DriveSource({ googleClientId: 'cid' })");
  assert.equal(ev('__d.usedBefore()'), false);
  await ev('__d.signIn()');
  assert.deepEqual({ ...asked }, { prompt: '' });               // no 'consent': no "unverified app" page every time
  assert.equal(JSON.parse(ctx.localStorage.getItem('driveToken')).token, 'NEW');
  assert.equal(ev('__d.usedBefore()'), true);
  assert.deepEqual(posted.map((m) => m.token), ['NEW']);
  ev('__d.signOut()');
  assert.equal(ctx.localStorage.getItem('driveToken'), null);
  assert.equal(ev('__d.usedBefore()'), false);
});

test('a rejected token is forgotten, so the next start asks to continue', async () => {
  const { ctx, ev } = loadPage(PAGE, { fetch: mockFetch(() => ({ status: 401 })) });
  ctx.localStorage.setItem('driveToken', JSON.stringify({ token: 'tok', expires: Date.now() + 30 * 60e3 }));
  ev("__d = new DriveSource({ googleClientId: 'cid' })");
  await assert.rejects(ev('__d.list()'), { message: 'signin' });
  assert.equal(ctx.localStorage.getItem('driveToken'), null);
});

test('service worker streams with the newest token the page sent, not the stale one in the URL', async () => {
  const { ev, fetch, listeners } = swWith(() => videoBody(10));
  listeners.message({ data: { token: 'FRESH' } });
  await ev('streamDrive')('F', 'STALE', 100, new Request('https://e/gdrive/F', { headers: { range: 'bytes=0-9' } }));
  assert.equal(fetch.calls[0].init.headers.Authorization, 'Bearer FRESH');
});

// ---------- faster reopening: data and app shell kept on the device ----------
test('Drive JSON is cached by file id + modified time, and fetched again after a re-upload', async () => {
  let version = '2026-01-01T00:00:00Z', downloads = 0;
  const fetch = mockFetch((u) => {
    if (u.searchParams.get('alt') === 'media') { downloads++; return { body: { v: version } }; }
    return { body: { files: [{ id: 'VOC', name: 'Demo.vocab.json', size: '9', modifiedTime: version }] } };
  });
  const caches = new MemoryCaches();
  const page = () => { const p = loadPage(PAGE, { fetch, caches }); p.ev("__d = new DriveSource({ googleClientId: 'cid' }); __d.token = 't'; __d.expires = Date.now() + 3600e3"); return p; };
  let p = page(); await p.ev('__d.list()');
  assert.equal((await p.ev("__d.json('Demo.vocab.json')")).v, version);
  p = page(); await p.ev('__d.list()');                       // app reopened: no download
  assert.equal((await p.ev("__d.json('Demo.vocab.json')")).v, version);
  assert.equal(downloads, 1);
  version = '2026-02-01T00:00:00Z';                          // file replaced on Drive
  p = page(); await p.ev('__d.list()');
  assert.equal((await p.ev("__d.json('Demo.vocab.json')")).v, version);
  assert.equal(downloads, 2);
  assert.equal((await caches.open('songngu-data'))._map.size, 1);   // old copy removed
});

test('service worker: versioned scripts come from the cache, the page itself from the network', async () => {
  let n = 0;
  const { listeners } = swWith((u) => ({ body: `v${++n} ${u.pathname}` }));
  const get = async (url, mode = 'no-cors') => {
    let p = null;
    listeners.fetch({ request: { url, method: 'GET', mode }, respondWith: (x) => (p = x) });
    return p && (await p).text();
  };
  const A = 'https://example.github.io/anime-songngu/app.js?v=aaaa';
  assert.equal(await get(A), 'v1 /anime-songngu/app.js');
  assert.equal(await get(A), 'v1 /anime-songngu/app.js');        // cache hit, no new request
  assert.equal(await get('https://example.github.io/anime-songngu/app.js?v=bbbb'), 'v2 /anime-songngu/app.js');
  const page = 'https://example.github.io/anime-songngu/';
  assert.equal(await get(page, 'navigate'), 'v3 /anime-songngu/');
  assert.equal(await get(page, 'navigate'), 'v4 /anime-songngu/');   // always fresh when online
  assert.equal(await get('https://example.github.io/anime-songngu/icon.svg'), null);  // left to the browser
  assert.equal(await get('https://www.googleapis.com/drive/v3/files/x'), null);
});

test('service worker: the page still opens offline from the last copy', async () => {
  let online = true;
  const { listeners } = swWith(() => { if (!online) throw new TypeError('offline'); return { body: 'shell' }; });
  const nav = async () => { let p; listeners.fetch({ request: { url: 'https://example.github.io/anime-songngu/?x=1', method: 'GET', mode: 'navigate' }, respondWith: (x) => (p = x) }); return (await p).text(); };
  assert.equal(await nav(), 'shell');
  online = false;
  assert.equal(await nav(), 'shell');
});
