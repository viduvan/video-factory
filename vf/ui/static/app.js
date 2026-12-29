// VF Studio – các trang. Dữ liệu luôn lấy từ máy chủ; trang chỉ giữ thứ đang mở và thứ đang gõ dở.
import { pageHelp } from './help.js';
import { $, main, S, P, KIND, PLAY, h, vn, clock, toast, api, act, dialog, audio, play, stopPlay, drawPlayer, playBtn, cur, media, frame, loadProject, keep, quiet, pace } from './lib.js';
import { STORY, loadStory, presetPicker, guessRoles, quickMake, quickState } from './story.js';
import { FILM, loadFilm } from './film.js';
import { PANEL, loadPanel, panelRefresh } from './panel.js';
import { pageStore } from './kho.js';
import { renameProject, deleteProject, chapterDialog, chapterList, canEdit } from './edit.js';

// ---------- dự án ----------
async function pageProjects(live = () => true) {
  const L = await api('/projects'); if (!live()) return;
  const ours = L.filter(x => KIND[x.kind]), rest = L.filter(x => !KIND[x.kind]);
  document.title = 'Dự án · VF Studio';
  main.replaceChildren(h('div', { className: 'bar', style: 'margin-bottom:20px' }, h('h1', { className: 'grow' }, 'Dự án'),
    h('button', { className: 'go', onclick: () => newProject('truyen') }, '+ Truyện audio'), h('button', { className: 'go', onclick: () => newProject('tulieu') }, '+ Phim tư liệu'), h('button', { onclick: act(newPanel) }, '+ Loại khác')),
    ours.length ? h('div', { className: 'list' }, ours.map(x => h('div', { className: 'proj' },
      h('div', {}, h('a', { className: 'open', href: `#/p/${encodeURIComponent(x.slug)}/${isPanel(x.kind) ? 'dung' : 'thu'}` }, x.title), h('span', { className: 'small mute' }, x.slug)),
      h('div', {}, x.locked ? h('span', { className: 'chip ok' }, 'Đã chốt') : h('span', { className: 'small mute' }, KIND[x.kind])),
      isPanel(x.kind) ? h('div', { className: 'small mute' }, x.trang_thai) : h('div', {}, h('div', { className: 'meter' }, h('i', { style: `width:${100 * x.ok / (x.total || 1)}%` }), h('i', { className: 'low', style: `width:${100 * x.low / (x.total || 1)}%` })),
        h('div', { className: 'small mute num', style: 'margin-top:5px' }, x.total ? `${x.ok}/${x.total} câu đạt${x.low ? `, ${x.low} khớp thấp` : ''} · ${clock(x.seconds)}` : 'Chưa có lời')),
      h('div', { className: 'tools' }, x.locked ? null : h('button', { className: 'quiet', 'aria-label': `Đổi tên ${x.title}`, onclick: act(async () => { if (await renameProject(x)) await pageProjects(); }) }, 'Đổi tên'),
        h('button', { className: 'quiet', 'aria-label': `Xoá ${x.title}`, onclick: act(async () => { if (await deleteProject(x)) await pageProjects(); }) }, 'Xoá')))))
      : h('div', { className: 'list empty' }, h('p', {}, 'Chưa có dự án nào. Bấm “+ Truyện audio” hoặc “+ Phim tư liệu” để bắt đầu.'), h('p', {}, h('a', { href: '#/huong-dan' }, 'Xem hướng dẫn từng bước'))),
    rest.length ? h('details', { style: 'margin-top:22px' }, h('summary', { className: 'mute' }, `${rest.length} thư mục chưa mở được trong phòng thu`),
      h('ul', { className: 'mute small' }, rest.map(x => h('li', {}, x.title, x.msg ? `: ${x.msg}` : '')))) : '');
}
const isPanel = k => ['docu', 'motion', 'puppet'].includes(k);
async function newPanel() {
  const title = h('input', { required: true, maxLength: 100 }), L = [['motion/general', 'Đồ hoạ chuyển động: giới thiệu, giải thích'], ['motion/history', 'Đồ hoạ chuyển động: lịch sử'], ['motion/3d', 'Đồ hoạ chuyển động: có cảnh 3D'], ['puppet/general', 'Hoạt hình nhân vật 2D lịch sử'], ['docu/general', 'Phim docu: đội agent viết, hình từ clip Google Flow']], kind = h('select', {}, L.map(([v, t]) => h('option', { value: v }, t)));
  const slug = await dialog('Dự án mới', h('div', {}, h('label', { className: 'f' }, h('span', {}, 'Tên'), title), h('label', { className: 'f' }, h('span', {}, 'Loại'), kind), h('p', { className: 'small mute' }, 'Dự án mở ra với nội dung mẫu để bạn thay dần. Bạn cũng có thể nhờ Claude Code viết kịch bản vào đúng các file đó.')),
    [['Bỏ qua', null], ['Tạo', async () => { if (!title.value.trim()) throw Error('Hãy đặt tên'); const [k, mau] = kind.value.split('/'); return (await api('/projects', { kind: k, mau, title: title.value })).slug; }, 'go']]);
  if (slug) location.hash = `#/p/${encodeURIComponent(slug)}/dung`;
}
async function newProject(kind) {
  const title = h('input', { required: true, maxLength: 120 }), text = h('textarea', { rows: 10 }), story = kind === 'truyen';
  const file = h('input', { type: 'file', accept: '.txt,.docx', onchange: act(async () => { const f = file.files[0]; if (!f) return; const d = new FormData(); d.append('file', f); text.value = (await api('/convert', d)).text; if (!title.value) title.value = f.name.replace(/\.(txt|docx)$/i, ''); }) });
  const slug = await dialog(story ? 'Truyện audio mới' : 'Phim tư liệu mới', h('div', {}, h('label', { className: 'f' }, h('span', {}, 'Tên'), title),
    h('label', { className: 'f' }, h('span', {}, 'Mở file .txt hoặc .docx'), file),
    h('label', { className: 'f' }, h('span', {}, story ? 'Hoặc dán truyện' : 'Hoặc dán lời đọc'), text),
    h('p', { className: 'small mute' }, story ? 'Mỗi đoạn cách nhau một dòng trống. Dòng “Chương 1: …” mở chương mới. Viết [Mẹ] ở đầu đoạn để đoạn đó dùng giọng của Mẹ.' : 'Mỗi dòng là một câu. Dòng trống sang phần mới. Có thể để trống và thêm sau.')),
    [['Bỏ qua', null], ['Tạo', async () => { if (!title.value.trim()) throw Error('Hãy đặt tên'); return (await api('/projects', { kind, title: title.value, text: text.value })).slug; }, 'go']]);
  if (slug) location.hash = `#/p/${encodeURIComponent(slug)}/${text.value.trim() ? 'thu' : 'loi'}`;
}

// --- giọng ---
const TT = { chua: ['Chưa thu', ''], cu: ['Lời đã sửa, cần thu lại', 'warn'], giong: ['Đã đổi giọng, cần thu lại', 'warn'], thap: ['Khớp thấp', 'bad'], dat: ['Đạt', 'ok'], goc: ['Tiếng gốc của phim', ''] };
const FILTER = { all: ['Tất cả', () => true], todo: ['Cần thu', x => ['chua', 'cu', 'giong'].includes(x.tt)], low: ['Khớp thấp', x => x.tt === 'thap'], unheard: ['Chưa nghe', x => x.wav && !x.da_nghe] };
const shown = () => S.p.lines.filter(x => (S.ch == null || x.ch === S.ch) && FILTER[S.filter][1](x));
const playLine = (x, chain) => play(media(x.wav, x.v), x.id, x.t, chain ? () => { const L = shown().filter(y => y.wav), n = L[L.findIndex(y => y.id === x.id) + 1]; if (n) { playLine(n, true); document.getElementById('c' + n.id)?.scrollIntoView({ block: 'center', behavior: matchMedia('(prefers-reduced-motion:reduce)').matches ? 'auto' : 'smooth' }); } } : null);
const record = body => act(async () => { await api(cur() + '/record', body); toast('Đã đưa vào hàng đợi'); await poll(); });
async function refresh() { await loadProject(S.p.slug); keep(drawVoice); }

function drawVoice() {
  const p = S.p, lines = p.lines.filter(x => x.tt !== 'goc'), all = lines.filter(FILTER.todo[1]), busy = new Set(p.busy), noVoice = lackVoice();
  const chs = [...new Set(p.lines.map(x => x.ch))]; if (S.ch != null && !chs.includes(S.ch)) S.ch = null;
  if (S.ch == null && p.lines.length > 300) S.ch = chs[0];
  const here = S.ch == null ? all : all.filter(x => x.ch === S.ch), todo = here.length;
  const count = c => { const L = lines.filter(x => c == null || x.ch === c); return `${L.filter(x => x.tt === 'dat').length}/${L.length}`; };
  const chBtn = (c, t) => h('button', { className: 'quiet' + (S.ch === c ? ' on' : ''), 'data-k': 'ch' + c, onclick: () => { S.ch = c; drawVoice(); } }, h('span', {}, t), h('span', { className: 'num small' }, count(c)));
  const rows = shown(), v = S.voices?.find(x => x.ref === p.config.voice);
  frame('thu', h('div', {}, p.kind === 'truyen' ? quickState() : null,
    noVoice && !p.locked && p.lines.length ? h('div', { className: 'note' }, 'Chưa chọn giọng đọc cho dự án này. Bấm “Giọng & cách đọc” để chọn trước khi thu.') : null,
    h('div', { className: 'bar', style: 'margin-bottom:16px' },
      p.locked ? null : [h('button', { className: noVoice ? 'go' : '', 'data-k': 'cfg', onclick: act(voiceDialog) }, 'Giọng & cách đọc'),
        p.kind === 'truyen' && p.lines.some(x => /^\s*["“«\-–—]/.test(x.t) && !x.the) ? h('button', { 'data-k': 'vai', onclick: act(guessRoles) }, 'Đoán vai bằng Qwen3') : null,
        h('button', { className: noVoice ? '' : 'go', 'data-k': 'rec', disabled: noVoice || !todo, onclick: record({ ids: here.map(x => x.id) }) }, S.ch == null ? (todo ? `Thu ${todo} câu còn thiếu` : 'Đã thu đủ') : todo ? `Thu ${todo} câu của chương này` : 'Chương này đã thu đủ'),
        all.length > todo ? h('button', { className: 'quiet', 'data-k': 'recall', disabled: noVoice, onclick: record({ mode: 'thieu' }) }, `Thu mọi chương (${all.length} câu)`) : null,
        p.kind === 'truyen' ? h('button', { 'data-k': 'nhanh', disabled: noVoice || !lines.length || S.jobs.some(j => j.project === p.slug && ['cho', 'chay'].includes(j.status)), title: 'Thu, nghe kiểm và xuất luôn trong một lần', onclick: act(quickMake) }, 'Làm nhanh') : null],
      h('button', { 'data-k': 'chain', onclick: () => { const x = shown().find(y => y.wav); x ? (P.key === x.id && stopPlay(), playLine(x, true)) : toast('Chưa có câu nào để nghe'); } }, 'Nghe liền mạch'),
      p.locked || noVoice || !rows.some(x => x.wav) ? null : h('button', { className: 'quiet', 'data-k': 'redo', onclick: act(redoShown) }, 'Thu lại các câu đang hiện'),
      h('span', { className: 'grow' }), h('span', { className: 'mute small num' }, `${v ? 'Giọng: ' + v.name + ' · ' : ''}${clock(lines.reduce((a, x) => a + (x.dai || 0), 0))} tiếng đọc · đã nghe ${lines.filter(x => x.da_nghe).length}/${lines.length}`)),
    p.lines.length ? speedBar() : null,
    h('div', { className: 'studio' },
      h('div', { className: 'side' }, h('div', { className: 'chs', role: 'group', 'aria-label': 'Chương' }, p.lines.length <= 300 ? chBtn(null, 'Tất cả') : null, chs.map(c => chBtn(c, p.chapters[c]))),
        canEdit() ? h('div', { className: 'sidebtn' }, S.ch == null ? null : h('button', { 'data-k': 'chedit', onclick: act(async () => { const r = await chapterDialog(S.ch); if (r != null) { S.ch = r; drawVoice(); } }) }, 'Sửa chương này'), h('button', { 'data-k': 'chadd', onclick: act(async () => { const r = await chapterDialog(); if (r != null) { S.ch = r; drawVoice(); } }) }, '+ Thêm chương')) : null),
      h('div', {}, h('div', { className: 'bar', style: 'margin-bottom:10px' }, Object.entries(FILTER).map(([k, [t]]) => h('button', { className: 'quiet' + (S.filter === k ? ' on' : ''), 'aria-pressed': String(S.filter === k), 'data-k': 'f' + k, onclick: () => { S.filter = k; drawVoice(); } }, t)),
        h('span', { className: 'grow' }), h('span', { className: 'small mute' }, h('kbd', {}, 'Cách'), ' nghe  ', h('kbd', {}, 'J'), ' ', h('kbd', {}, 'K'), ' câu sau, trước  ', h('kbd', {}, 'H'), ' đã nghe')),
        rows.length ? h('div', { className: 'list' }, rows.map(x => lineRow(x, busy))) : h('div', { className: 'list empty' }, p.lines.length ? 'Không có câu nào trong mục này.' : h('p', {}, 'Chưa có lời đọc. Sang bước đầu để nhập.'))))));
  drawPlayer();
}
/** Tốc độ đọc: nghe được ngay, áp dụng khi xuất, không phải thu lại. */
function speedBar() {
  const p = S.p, v = p.config.toc_do, base = p.toc / v, show = x => `${vn(x, 2)}×`, out = h('output', { className: 'num' }, show(v));
  const save = x => act(async () => { await api(cur() + '/config', { toc_do: x }, 'PUT'); await refresh(); toast(`Tốc độ đọc ${show(x)}. Bản xuất sau sẽ theo tốc độ này`); });
  const r = h('input', { type: 'range', min: 0.7, max: 1.5, step: 0.05, value: v, disabled: p.locked, 'data-k': 'toc', 'aria-label': 'Tốc độ đọc', oninput: () => { out.textContent = show(+r.value); p.toc = base * r.value; if (audio.src) pace(audio.src); }, onchange: ev => save(+r.value)(ev) });
  return h('div', { className: 'bar speed' }, h('b', {}, 'Tốc độ đọc'), h('span', { className: 'small mute' }, 'Chậm'), r, h('span', { className: 'small mute' }, 'Nhanh'), out, v !== 1 && !p.locked ? h('button', { className: 'quiet', 'data-k': 'toc1', onclick: ev => save(1)(ev) }, 'Về 1,00×') : null,
    h('span', { className: 'small mute' }, 'Nghe thử được ngay, không phải thu lại. Bản đã xuất giữ nguyên, muốn đổi thì xuất lại.'));
}
const lackVoice = () => !S.p.config.voice || !!S.voices && !S.voices.some(x => x.ref === S.p.config.voice);      // chưa chọn, hoặc giọng đã bị xoá
function lineRow(x, busy) {
  const ro = S.p.locked, wait = busy.has(x.id), [t, c] = wait ? ['Đang chờ thu', 'warn'] : TT[x.tt];
  return h('div', { className: 'row', id: 'c' + x.id }, x.wav ? playBtn(media(x.wav, x.v), x.id, x.t) : h('span'),
    h('div', {}, h('div', { className: 't' + (x.title ? ' title' : '') }, x.t || '(tiếng gốc của phim)'),
      h('div', { className: 'm' }, h('span', { className: 'chip ' + c }, t), S.p.kind === 'truyen' && !x.title ? rolePick(x) : null, x.dai ? h('span', { className: 'num' }, `${vn(x.dai)} giây`) : null,
        x.diem != null ? h('span', { className: 'num' }, `khớp ${vn(x.diem, 2)}`) : null, x.nguoi_chon ? h('span', {}, `bạn chọn lượt ${+x.luot}`) : null),
      x.diem != null && x.diem < 0.97 && !['cu', 'giong'].includes(x.tt) ? h('div', { className: 'small mute', style: 'margin-top:4px' }, 'Máy nghe ra: ', x.nghe_ra || '(không nghe được gì)') : null),
    x.tt === 'goc' ? h('span') : h('div', { className: 'acts' },
      x.wav ? h('button', { className: 'quiet', 'data-k': 't' + x.id, 'aria-expanded': String(S.open === x.id), onclick: act(() => toggleTakes(x.id)) }, 'Các lượt') : null,
      x.wav && !ro && !['cu', 'giong'].includes(x.tt) ? h('button', { className: 'quiet' + (x.da_nghe ? ' on' : ''), 'data-k': 'h' + x.id, 'aria-pressed': String(!!x.da_nghe), onclick: act(() => heard(x)) }, x.da_nghe ? '✓ Đã nghe' : 'Đã nghe') : null,
      ro ? null : h('button', { 'data-k': 'r' + x.id, disabled: wait || lackVoice(), onclick: record({ ids: [x.id] }) }, x.wav ? 'Thu lại' : 'Thu')),
    S.open === x.id ? h('div', { className: 'takes' }, S.takes.map(k => h('div', { className: 'take' }, playBtn(media(k.wav, k.n), `${x.id}/${k.n}`, x.t),
      h('div', {}, h('b', {}, k.n ? `Lượt ${+k.n}` : 'Lượt cũ'), h('span', { className: 'mute num' }, `  ${vn(k.dai / S.p.toc)} giây · khớp ${vn(k.diem, 2)}${k.luc ? ' · ' + k.luc.slice(0, 16) : ''}${k.t !== x.t ? ' · thu theo lời cũ' : ''}`),
        h('div', { className: 'small mute' }, k.nghe)),
      k.chon ? h('span', { className: 'chip ok' }, 'Đang dùng') : ro ? h('span') : h('button', { onclick: act(async () => { await api(`${cur()}/takes/${x.id}/select`, { n: k.n }); S.takes = await api(`${cur()}/takes/${x.id}`); await refresh(); toast('Đã đổi lượt') }) }, 'Dùng lượt này')))) : null);
}
/** Vai của câu. Câu có thẻ [Vai] trong văn bản thì sửa ở bước Truyện. */
function rolePick(x) {
  if (x.the || S.p.locked) return x.role === 'narrator' ? null : h('b', { title: x.the ? 'Vai ghi bằng thẻ trong văn bản' : null }, x.role);
  const s = h('select', { className: 'role' + (x.vai_nguon === 'may' && x.role !== 'narrator' ? ' guess' : ''), 'aria-label': 'Vai đọc câu này', 'data-k': 'v' + x.id, onchange: act(async () => {
    let v = s.value;
    if (v === '+') { const t = h('input', { maxLength: 30, 'aria-label': 'Tên vai' }); v = await dialog('Vai mới', h('label', { className: 'f' }, h('span', {}, 'Tên vai, ví dụ: Mẹ'), t), [['Bỏ qua', null], ['Thêm', () => { if (!t.value.trim()) throw Error('Hãy nhập tên vai'); return t.value.trim(); }, 'go']]); }
    if (v) await api(cur() + '/vai', { roles: { [x.id]: v } }, 'PUT'); await refresh();
  }) }, ['narrator', ...S.p.roles.filter(r => r !== 'narrator')].map(r => h('option', { value: r, selected: r === x.role }, r === 'narrator' ? 'Người dẫn' : r)), h('option', { value: '+' }, 'Vai mới…'));
  return s;
}
async function redoShown() {
  const ids = shown().filter(x => x.tt !== 'goc').map(x => x.id);
  if (await dialog(`Thu lại ${ids.length} câu đang hiện?`, h('p', {}, 'Dùng khi vừa đổi cách đọc từ khó hoặc muốn có lượt mới. Mọi lượt cũ được giữ. Câu bạn đã tự chọn lượt hoặc đánh dấu đã nghe vẫn dùng lượt đó; lượt mới nằm trong “Các lượt”.'), [['Bỏ qua', null], ['Thu lại', true, 'go']])) { await api(cur() + '/record', { ids }); toast('Đã đưa vào hàng đợi'); await poll(); }
}
async function toggleTakes(id) { S.open = S.open === id ? null : id; if (S.open) S.takes = await api(`${cur()}/takes/${id}`); await refresh(); }
async function heard(x) { await api(`${cur()}/takes/${x.id}/heard`, { ok: !x.da_nghe }); await refresh(); }

const pickVoice = (val, none) => { const L = S.voices, o = x => h('option', { value: x.ref, selected: x.ref === val }, x.name + (x.description ? `: ${x.description}` : x.owner ? ` (giọng của ${x.owner})` : ''));
  return h('select', {}, h('option', { value: '' }, none), h('optgroup', { label: 'Giọng nhân bản' }, L.filter(x => x.kind === 'clone').map(o)), h('optgroup', { label: 'Giọng có sẵn của VieNeu' }, L.filter(x => x.kind !== 'clone').map(o))); };
async function voiceDialog() {
  S.voices = await api('/voices'); const p = S.p, c = p.config, V = pickVoice(c.voice, 'Chọn giọng…'), R = Object.fromEntries(p.roles.filter(r => r !== 'narrator').map(r => [r, pickVoice(c.roles[r], 'Như người dẫn')]));
  const pron = h('textarea', { rows: 6, placeholder: 'VnExpress = Vi en ích prét' }, Object.entries(c.pron).map(([a, b]) => `${a} = ${b}`).join('\n'));
  const ok = await dialog('Giọng & cách đọc', h('div', {}, h('label', { className: 'f' }, h('span', {}, 'Người dẫn'), V),
    p.kind === 'truyen' ? Object.entries(R).map(([r, s]) => h('label', { className: 'f' }, h('span', {}, r), s)) : h('p', { className: 'small mute' }, 'Phim tư liệu chỉ dùng giọng AI cho người dẫn. Lời nhân vật dùng tiếng gốc hoặc do người dẫn đọc.'),
    h('p', { className: 'small mute' }, 'Muốn nhân bản giọng mới: ', h('a', { href: '#/giong', onclick: e => e.target.closest('dialog').close() }, 'mở Kho giọng'), '. Đổi giọng thì các câu đã thu bằng giọng cũ sẽ hiện “cần thu lại”.'),
    h('label', { className: 'f' }, h('span', {}, 'Từ khó, mỗi dòng một từ: chữ viết = cách đọc'), pron)),
    [['Bỏ qua', null], ['Lưu', async () => {
      const P2 = {}; for (const l of pron.value.split('\n')) { if (!l.trim()) continue; const i = l.indexOf('='); if (i < 1 || !l.slice(i + 1).trim()) throw Error(`Dòng “${l}” cần có dạng: chữ viết = cách đọc`); P2[l.slice(0, i).trim()] = l.slice(i + 1).trim(); }
      await api(cur() + '/config', { voice: V.value, roles: Object.fromEntries(Object.entries(R).map(([r, s]) => [r, s.value])), pron: P2 }, 'PUT'); return true;
    }, 'go']]);
  if (ok) { await refresh(); toast('Đã lưu'); }
}

// --- lời ---
function drawScript() { S.p.kind === 'truyen' ? drawStory() : drawLines(); }
const saveBar = save => h('div', { className: 'bar', style: 'position:sticky;top:52px;z-index:2;background:var(--bg);padding:8px 0;margin-bottom:8px' }, h('span', { className: 'mute small grow', id: 'dirty' }, S.dirty ? 'Có thay đổi chưa lưu' : 'Đã lưu'), S.p.locked ? null : h('button', { className: 'go', onclick: act(save) }, 'Lưu lời'));
const touch = () => { S.dirty = true; const d = $('#dirty'); if (d) d.textContent = 'Có thay đổi chưa lưu'; };
async function saved(draw) { S.dirty = false; await loadProject(S.p.slug); draw(); const n = S.p.lines.filter(FILTER.todo[1]).length; toast(n ? `Đã lưu. ${n} câu cần thu` : 'Đã lưu'); }
function drawStory() {
  const t = h('textarea', { className: 'story', value: S.p.text, readOnly: S.p.locked || S.p.chi_doc, oninput: touch, 'aria-label': 'Văn bản truyện' });
  const chs = Object.values(S.p.chapters);
  frame('loi', h('div', {}, saveBar(async () => { await api(cur() + '/text', { etag: S.p.etag, text: t.value }, 'PUT'); await saved(drawStory); }),
    h('p', { className: 'mute small' }, `${chs.length} chương, ${S.p.lines.length} câu. Mỗi đoạn cách nhau một dòng trống; “Chương 1: …” mở chương mới; [Mẹ] ở đầu đoạn để dùng giọng của Mẹ. Chỉ đoạn được sửa phải thu lại.`),
    S.p.chi_doc ? h('div', { className: 'note' }, 'Truyện này đọc từ file Word. Hãy sửa trong Word rồi tải lại trang.') : null,
    h('div', { className: 'write' }, t, h('div', {}, chapterList(() => keep(drawStory)), canEdit() ? h('button', { className: 'quiet', style: 'margin:0 0 14px -9px', onclick: () => cutHere(t) }, 'Tách chương tại con trỏ') : null, presetPicker(),
      h('p', { className: 'small mute' }, 'Viết [cười], [thở dài] hoặc [hắng giọng] ngay trong câu để giọng đọc làm theo. Ba thẻ này không hiện trong phụ đề.')))));
}
/** Chèn dòng tên chương vào đầu đoạn đang đặt con trỏ; chỉ thành thật khi bấm Lưu lời. */
function cutHere(t) {
  const v = t.value, k = t.selectionStart, m = [...v.slice(0, k).matchAll(/\n[^\S\n]*\n\s*/g)].at(-1), i = m ? m.index + m[0].length : 0;
  const n = Math.max(0, ...[...v.matchAll(/^\s*Chương\s+(\d+)/gim)].map(m => +m[1])) + 1, name = `Chương ${n}`;
  t.setRangeText(`${name}\n\n`, i, i); t.focus(); t.setSelectionRange(i, i + name.length); touch(); toast('Đã chèn tên chương. Sửa tên nếu cần rồi bấm “Lưu lời”');
}
function drawLines(L = S.p.lines.map(x => ({ ...x })), focus = null) {
  const ro = S.p.locked, re = f => { touch(); drawLines(L, f); }, rows = []; let ch = null;
  L.forEach((x, i) => {
    if (x.ch !== ch) { ch = x.ch; rows.push(h('div', { className: 'chhead' }, S.p.chapters[ch] || (ch ? `Chương ${ch}` : 'Mở đầu'))); }
    const t = h('textarea', { rows: 1, value: x.t || '', readOnly: ro, 'aria-label': `Câu ${i + 1}`, placeholder: x.goc ? 'Tiếng gốc của phim (không thu)' : '', oninput: () => { x.t = t.value; touch(); } });
    if (focus === i) queueMicrotask(() => t.focus());
    const b = (n, title, fn, off) => h('button', { className: 'quiet', title, 'aria-label': title, disabled: off, onclick: fn }, n);
    rows.push(h('div', { className: 'rowedit' }, h('span', { className: 'mute small num', style: 'padding-top:10px' }, x.id || 'mới'), t, ro ? h('span') : h('div', { className: 'bar', style: 'gap:0' },
      b('↑', 'Đưa lên', () => { const y = L[i - 1]; if (y.ch !== x.ch) x.ch = y.ch; else [L[i - 1], L[i]] = [x, y]; re(i - 1); }, !i),
      b('↓', 'Đưa xuống', () => { const y = L[i + 1]; if (y.ch !== x.ch) x.ch = y.ch; else [L[i + 1], L[i]] = [x, y]; re(i + 1); }, i === L.length - 1),
      b('Tách', 'Tách tại con trỏ', () => { const k = t.selectionStart, a = x.t.slice(0, k).trim(), z = x.t.slice(k).trim(); if (!a || !z) return toast('Đặt con trỏ vào giữa câu rồi bấm Tách'); x.t = a; L.splice(i + 1, 0, { ch: x.ch, t: z }); re(i + 1); }, !!x.goc),
      b('Gộp', 'Gộp với câu sau', () => { x.t = `${x.t.trim()} ${L[i + 1].t.trim()}`; L.splice(i + 1, 1); re(i); }, !L[i + 1] || !!x.goc || !!L[i + 1].goc || L[i + 1].ch !== x.ch),
      b('+', 'Thêm câu bên dưới', () => { L.splice(i + 1, 0, { ch: x.ch, t: '' }); re(i + 1); }),
      b(x.goc ? 'Người dẫn' : 'Tiếng gốc', x.goc ? 'Đổi thành câu người dẫn đọc' : 'Đổi thành tiếng gốc của phim, không thu', () => { x.goc = x.goc ? null : 'tiếng gốc của phim'; re(i); }),
      b('Bỏ', 'Bỏ câu này khỏi kịch bản (giọng đã thu vẫn được giữ)', () => { L.splice(i, 1); re(Math.min(i, L.length - 1)); }))));
  });
  const last = L.at(-1)?.ch ?? -1;
  frame('loi', h('div', {}, saveBar(async () => { await api(cur() + '/lines', { etag: S.p.etag, lines: L.map(({ id, ch, t, goc }) => ({ id, ch, t: t || '', goc })) }, 'PUT'); await saved(drawLines); }),
    L.length ? h('div', { className: 'list' }, rows) : h('div', { className: 'list empty' }, 'Chưa có câu nào.'),
    ro ? null : h('div', { className: 'bar', style: 'margin-top:14px' }, h('button', { onclick: () => { L.push({ ch: Math.max(0, last), t: '' }); re(L.length - 1); } }, '+ Câu'), h('button', { onclick: () => { L.push({ ch: last + 1, t: '' }); re(L.length - 1); } }, '+ Chương mới'),
      h('button', { onclick: act(async () => { const t = h('textarea', { rows: 12, 'aria-label': 'Lời đọc' }); if (await dialog('Dán nhiều câu', h('div', {}, h('p', { className: 'small mute' }, 'Mỗi dòng là một câu. Dòng trống sang chương mới.'), t), [['Bỏ qua', null], ['Thêm vào cuối', true, 'go']])) { let c = Math.max(0, last); for (const b of t.value.trim().split(/\n\s*\n/)) { const r = b.split('\n').map(s => s.trim()).filter(Boolean); r.forEach(s => L.push({ ch: c, t: s })); if (r.length) c++; } re(L.length - 1); } }) }, 'Dán nhiều câu'))));
}

// ---------- kho giọng ----------
async function tryVoice(ref, text) {
  const j = await api('/voices/try', { voice: ref, ...(text ? { text } : {}) }); toast('Đang đọc thử. Lần đầu phải nạp model nên lâu hơn');
  for (;;) { await new Promise(r => setTimeout(r, 700)); await poll(); const x = S.jobs.find(y => y.id === j.id); if (!x || ['loi', 'dung', 'ngat'].includes(x.status)) throw Error(x?.msg || 'Không đọc thử được'); if (x.status === 'xong') return play('/media/' + j.out, 'thu' + j.id, 'Nghe thử: ' + (S.voices.find(v => v.ref === ref)?.name || '')); }
}
async function dropVoice(v) {
  const yes = await dialog(`Xoá giọng “${v.name}”?`, h('div', {}, h('p', {}, 'Mẫu giọng, file đã tải lên và các bản nghe thử sẽ bị xoá hẳn, không lấy lại được. Các câu đã thu và phim đã xuất vẫn còn.'),
    v.dung.length ? h('div', { className: 'note' }, `Đang được chọn trong: ${v.dung.join(', ')}. Muốn thu thêm câu cho phim đó thì phải chọn giọng khác.`) : null), [['Giữ lại', null], ['Xoá giọng', true, 'danger']]);
  if (!yes) return; stopPlay(); await api('/voices/' + encodeURIComponent(v.ref), undefined, 'DELETE'); toast(`Đã xoá giọng ${v.name}`); await pageVoices();
}
async function pageVoices(live = () => true) {
  S.voices = await api('/voices'); if (!live()) return; document.title = 'Kho giọng · VF Studio';
  const clones = S.voices.filter(x => x.kind === 'clone'), pre = S.voices.filter(x => x.kind !== 'clone');
  const text = h('input', { placeholder: 'Câu đọc thử (để trống sẽ dùng câu mẫu)', maxLength: 400, style: 'width:100%', 'aria-label': 'Câu đọc thử' });
  const row = v => h('div', { className: 'voice' }, v.wav ? playBtn('/media/' + v.wav, v.ref, 'Mẫu gốc: ' + v.name) : h('span'), h('div', {}, h('b', {}, v.name), h('div', { className: 'small mute' }, v.kind === 'clone' ? `Giọng của ${v.owner}, đã đồng ý · mẫu ${vn(v.end - v.start)} giây từ ${v.source}` : v.description)), h('div', { className: 'bar' }, h('button', { onclick: act(() => tryVoice(v.ref, text.value.trim())) }, 'Đọc thử'), v.kind === 'clone' ? h('button', { 'aria-label': 'Xoá giọng ' + v.name, onclick: act(() => dropVoice(v)) }, 'Xoá') : null));
  let src = null; const aud = h('audio', { controls: true, style: 'width:100%' }), a = h('input', { type: 'number', min: 0, step: 0.1, value: 0 }), n = h('input', { type: 'number', min: 3, max: 8, step: 0.1, value: 6 }), name = h('input', { maxLength: 80 }), who = h('input', { maxLength: 80 }), ck = h('input', { type: 'checkbox' }), part = h('div', { hidden: true });
  const hear = () => { stopPlay(); aud.currentTime = +a.value; aud.play(); const end = +a.value + +n.value, f = () => { if (aud.currentTime >= end) { aud.pause(); } if (aud.paused) aud.removeEventListener('timeupdate', f); }; aud.addEventListener('timeupdate', f); };
  const file = h('input', { type: 'file', accept: 'audio/*,video/*', onchange: act(async () => { if (!file.files[0]) return; const f = new FormData(); f.append('file', file.files[0]); info.textContent = 'Đang chép file…'; try { src = await api('/voices/source', f); info.textContent = `Dài ${clock(src.seconds)}. Tua tới chỗ chỉ có một giọng nói rõ, không nhạc nền.`; aud.src = '/media/' + src.source.split('/').map(encodeURIComponent).join('/'); part.hidden = false; } catch (e) { info.textContent = ''; throw e; } }) });
  const info = h('p', { className: 'small mute' }, 'File âm thanh hoặc video có giọng cần nhân bản.');
  part.append(aud, h('div', { className: 'bar', style: 'margin:10px 0 14px' }, h('button', { onclick: () => { a.value = aud.currentTime.toFixed(1); } }, 'Bắt đầu từ chỗ đang phát'), h('button', { onclick: hear }, 'Nghe đoạn chọn')),
    h('div', { style: 'display:grid;grid-template-columns:1fr 1fr;gap:12px' }, h('label', { className: 'f' }, h('span', {}, 'Bắt đầu (giây)'), a), h('label', { className: 'f' }, h('span', {}, 'Dài (3–8 giây)'), n)),
    h('label', { className: 'f' }, h('span', {}, 'Tên giọng'), name), h('label', { className: 'f' }, h('span', {}, 'Giọng của ai'), who), h('label', { className: 'ck' }, ck, h('span', {}, 'Chủ giọng đã đồng ý cho nhân bản và dùng trong video')),
    h('button', { className: 'go', onclick: act(async () => { const v = await api('/voices', { source: src.source, start: +a.value, end: +a.value + +n.value, name: name.value, owner: who.value, consent: ck.checked }); toast(`Đã thêm giọng ${v.name}`); await pageVoices(); }) }, 'Thêm vào kho giọng'));
  main.replaceChildren(h('h1', { style: 'margin-bottom:20px' }, 'Kho giọng'), h('div', { className: 'two' }, h('div', {}, h('div', { style: 'margin-bottom:16px' }, text), h('h2', {}, 'Giọng nhân bản'),
    clones.length ? h('div', { className: 'list' }, clones.map(row)) : h('div', { className: 'list empty' }, 'Chưa có giọng nhân bản. Thêm giọng đầu tiên ở khung bên cạnh.'), h('h2', { style: 'margin-top:26px' }, 'Giọng có sẵn của VieNeu'), h('div', { className: 'list' }, pre.map(row))),
    h('div', { className: 'panel' }, h('h2', {}, 'Nhân bản giọng mới'), h('label', { className: 'f' }, h('span', {}, 'Chọn file'), file), info, part)));
  drawPlayer();
}

// ---------- hàng đợi ----------
const JS = { cho: ['Đang chờ', 'warn'], chay: ['Đang chạy', 'ok'], xong: ['Xong', 'ok'], loi: ['Lỗi', 'bad'], dung: ['Đã dừng', ''], ngat: ['Bị ngắt', 'warn'] };
function pageJobs() {
  document.title = 'Hàng đợi · VF Studio'; const act2 = p => act(async () => { await api('/jobs/' + p[0], p[1] || {}); await poll(); });
  const on = S.jobs.filter(j => ['cho', 'chay'].includes(j.status)).sort((a, b) => (b.status === 'chay') - (a.status === 'chay')), off = S.jobs.filter(j => !on.includes(j)).reverse();
  const row = j => h('div', { className: 'job' }, h('div', { className: 'bar' }, h('span', { className: 'chip ' + JS[j.status][1] }, JS[j.status][0]), h('b', { className: 'grow' }, j.project ? h('a', { href: `#/p/${encodeURIComponent(j.project)}/${j.trang || { vf: 'dung', nhanh: j.status === 'xong' ? 'dang' : 'thu', anh: 'hinh', nhac: 'hinh', tai: 'hinh', nhap: 'hinh', xem_thu: 'xuat', xuat: 'xuat', dang: 'dang' }[j.kind] || 'thu'}` }, j.title) : j.title), h('span', { className: 'mute small num' }, j.kind === 'thu' ? `${j.done}/${j.total} câu · ` : j.kind === 'anh' ? `${j.done}/${j.total} · ` : '', j.created.slice(5, 16)),
    j.status === 'cho' ? [h('button', { className: 'quiet', onclick: act2([j.id + '/move', { delta: -1 }]) }, 'Lên trước'), h('button', { className: 'quiet', onclick: act2([j.id + '/move', { delta: 1 }]) }, 'Lùi lại')] : null,
    ['cho', 'chay'].includes(j.status) ? h('button', { onclick: act2([j.id + '/stop']) }, j.status === 'chay' ? 'Dừng' : 'Bỏ') : null),
    j.status === 'chay' ? h('div', { className: 'meter', style: 'margin-top:10px' }, h('i', { style: `width:${100 * j.done / j.total}%` })) : null,
    j.msg ? h('div', { className: 'small mute', style: 'margin-top:6px' }, j.msg) : null,
    j.errors.length ? h('details', { className: 'small' }, h('summary', {}, `${j.errors.length} câu lỗi`), h('ul', {}, j.errors.map(e => h('li', {}, `${e.id}: ${e.msg}`)))) : null);
  main.replaceChildren(h('h1', { style: 'margin-bottom:8px' }, 'Hàng đợi'), h('p', { className: 'mute' }, 'Máy làm lần lượt từng việc. Đóng trình duyệt vẫn chạy; tắt terminal thì việc bị ngắt, thu tiếp sẽ bỏ qua câu đã xong.'),
    on.length ? h('div', { className: 'list' }, on.map(row)) : h('div', { className: 'list empty' }, 'Không có việc nào đang chạy.'), ...(off.length ? [h('h2', { style: 'margin-top:26px' }, 'Đã qua'), h('div', { className: 'list' }, off.map(row))] : []));
}

// ---------- khung chung ----------
const pages = () => S.p?.kind === 'truyen' ? STORY : S.p?.panel ? {} : FILM;
let route = [], lastJobs = '', shownHash = location.hash, token = 0;
async function poll() {
  const s = await api('/status'); S.jobs = s.jobs; S.gpu = s.gpu;
  $('#gpu').textContent = s.gpu ? `GPU ${vn(s.gpu.used / 1024)}/${vn(s.gpu.total / 1024, 0)} GB` : ''; const n = s.jobs.filter(j => ['cho', 'chay'].includes(j.status)).length; $('#njobs').textContent = n; $('#njobs').hidden = !n;
  const k = JSON.stringify(s.jobs); if (k === lastJobs) return;
  if (route[0] === 'p' && S.p?.panel) { if (await panelRefresh(quiet() && !S.dirty)) lastJobs = k; return; }
  if (route[0] === 'p' && pages()[route[2]]) { if (await pages().refresh(route[2])) lastJobs = k; return; }
  lastJobs = k;
  if (route[0] === 'viec') pageJobs();
  if (route[0] === 'p' && route[2] !== 'loi' && S.p && !document.querySelector('dialog')) { const d = await api('/p/' + encodeURIComponent(S.p.slug)); if (JSON.stringify(d) !== S.seq || (S.jobs.some(j => j.project === S.p.slug && j.kind === 'nhanh') && quiet())) { if (S.open) S.takes = await api(`${cur()}/takes/${S.open}`); await refresh(); } }
}
async function go() {
  if (S.dirty && location.hash !== shownHash) {
    const want = location.hash; history.replaceState(null, '', shownHash);
    if (!await dialog('Rời trang khi chưa lưu?', h('p', {}, 'Phần vừa sửa sẽ mất.'), [['Ở lại', null, 'go'], ['Bỏ thay đổi', true]])) return;
    S.dirty = false; location.hash = want; return;
  }
  shownHash = location.hash; const me = ++token; route = location.hash.replace(/^#\//, '').split('/').map(decodeURIComponent);
  document.querySelectorAll('#top nav a').forEach(a => { const k = a.getAttribute('href').slice(2); (k === route[0] || (!k && ['', 'p'].includes(route[0]))) ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'); });
  try {
    if (route[0] === 'p') { if (S.p?.slug !== route[1]) { S.ch = null; S.open = null; S.filter = 'all'; stopPlay(); } S.voices ??= await api('/voices'); await loadProject(route[1]); if (S.p.panel) await loadPanel(route[1]); if (me !== token) return; if (S.p.panel) { await (PANEL[route[2]] || PANEL.dung)(); if (me === token) scrollTo(0, 0); return; } if (S.p.kind === 'truyen' && route[2] !== 'thu') { await loadStory(); if (me !== token) return; }
      if (S.p.kind === 'tulieu' && FILM[route[2]]) { await loadFilm(); if (me !== token) return; }
      if (pages()[route[2]]) pages()[route[2]](); else route[2] === 'loi' ? drawScript() : drawVoice(); }
    else if (route[0] === 'giong') await pageVoices(() => me === token); else if (route[0] === 'viec') pageJobs(); else if (route[0] === 'huong-dan') pageHelp(route[1]); else if (route[0] === 'kho') await pageStore(() => me === token); else await pageProjects(() => me === token);
    if (me === token) scrollTo(0, 0);
  } catch (e) { if (me !== token) return; main.replaceChildren(h('div', { className: 'list empty' }, h('p', {}, e.message), h('a', { href: '#/' }, 'Về danh sách dự án'))); }
}
addEventListener('hashchange', go);
addEventListener('beforeunload', e => { if (S.dirty) e.preventDefault(); });
addEventListener('keydown', e => {
  if (route[0] !== 'p' || route[2] !== 'thu' || e.ctrlKey || e.metaKey || e.altKey || document.querySelector('dialog') || /INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return;
  const L = shown().filter(x => x.wav), i = L.findIndex(x => x.id === P.key?.split('/')[0]), k = e.key.toLowerCase(), to = x => { if (x) { if (P.key === x.id) stopPlay(); playLine(x); document.getElementById('c' + x.id)?.scrollIntoView({ block: 'center' }); } };
  if (k === ' ' && e.target.tagName !== 'BUTTON' && e.target.tagName !== 'A') { e.preventDefault(); P.key ? (audio.paused ? audio.play() : audio.pause()) : to(L[0]); }
  else if (k === 'j') to(L[i + 1]); else if (k === 'k') to(L[Math.max(0, i - 1)]);
  else if (k === 'h' && L[i] && !S.p.locked && !['cu', 'giong'].includes(L[i].tt)) heard(L[i]).catch(x => toast(x.message, true));
});
S.poll = poll;
await go(); await poll().catch(() => {});
let lost = false;
setInterval(async () => { if (document.hidden) return; try { await poll(); lost = false; } catch (e) { if (!lost) toast(e.message, true); lost = true; } }, 1500);
