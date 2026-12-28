// Bảng điều khiển docu, motion, puppet: Dựng, Nội dung, Cấu hình, Giọng AI Studio, Kiểm tra. Máy chủ: vf/ui/panel_api.py.
import { S, main, h, vn, clock, toast, api, act, dialog, stopPlay, drawPlayer, playBtn, cur, media, keep, KIND, progress, player } from './lib.js';

let B = null, FILE = null;                         // FILE: nội dung đang mở ở mục Nội dung
export const loadPanel = async slug => { const b = await api(`/p/${encodeURIComponent(slug)}/vf`); if (B?.slug !== b.slug) FILE = null; B = b; S.p = { slug: b.slug, title: b.title, kind: b.kind, lines: [], panel: true }; };
const url = (p = '') => cur() + '/vf' + p;
const reload = async () => { const s = S.p.slug; await loadPanel(s); if (S.p.slug === s) keep(PANEL[location.hash.split('/')[3]] || PANEL.dung); };
const send = viec => act(async () => { await api(url('/viec'), { viec }); toast('Đã đưa vào hàng đợi'); await S.poll(); await reload(); });
const f = (t, e, hint) => h('label', { className: 'f' }, h('span', {}, t), e, hint ? h('span', { className: 'small mute hint' }, hint) : null);
const opt = (L, val) => L.map(([v, t]) => h('option', { value: v, selected: String(v) === String(val ?? '') }, t));
const missing = () => B.giong.filter(x => !x.file).length;

function frame(tab, body) {
  document.title = `${B.title} · VF Studio`; const n = missing();
  const st = (id, t) => h('li', {}, h('a', { href: `#/p/${encodeURIComponent(B.slug)}/${id}`, 'aria-current': tab === id ? 'step' : null }, t));
  main.replaceChildren(h('div', { className: 'bar' }, h('h1', {}, B.title), h('span', { className: 'mute' }, KIND[B.kind])),
    h('ol', { className: 'steps' }, st('dung', 'Dựng phim'), st('noidung', 'Nội dung'), st('cauhinh', 'Cấu hình'), B.nhap || B.giong.length ? st('aistudio', n ? `Giọng AI Studio (thiếu ${n})` : 'Giọng AI Studio') : null, st('kiemtra', 'Kiểm tra & đăng')),
    B.loi ? h('div', { className: 'note' }, B.loi, ' ', h('a', { href: `#/p/${encodeURIComponent(B.slug)}/noidung` }, 'Mở project.yaml để sửa')) : '', body);
  drawPlayer();
}

// ---------- Dựng ----------
const ST = { chua: ['Chưa chạy', ''], pending: ['Chưa tới', ''], running: ['Đang làm', 'ok'], done: ['Đạt', 'ok'], failed: ['Không đạt', 'bad'], waiting_human: ['Đang chờ bạn', 'warn'] };
function drawBuild() {
  if (B.loi) return frame('dung', h('div'));
  const v = B.versions[0] || (B.phim ? { file: B.phim, n: 0 } : null), busy = B.dang_chay, docu = B.kind === 'docu', lack = B.canh.filter(x => docu && !x.co).length;
  frame('dung', h('div', {}, progress('vf'),
    h('div', { className: 'bar', style: 'margin-bottom:18px' },
      docu ? null : h('button', { 'data-k': 'mau', disabled: busy, onclick: send('anh_mau') }, B.anh.length ? 'Tạo lại ảnh mẫu' : 'Tạo ảnh mẫu'),
      h('button', { className: B.cho ? '' : 'go', 'data-k': 'dung', disabled: busy || lack > 0, onclick: send('dung') }, 'Dựng phim'),
      lack ? h('span', { className: 'small mute' }, `Còn ${lack} cảnh thiếu clip`) : docu ? null : h('span', { className: 'small mute' }, 'Ảnh mẫu tạo nhanh, để xem hình trước khi dựng cả phim.')),
    B.cho ? approval() : null,
    h('div', { className: docu || v ? 'two film' : '' }, h('div', {}, docu ? clips() : sheet()),
      !docu && !v ? null : h('div', {}, v ? h('div', { className: 'panel', style: 'margin-bottom:18px' }, h('h2', {}, v.n ? `Bản v${v.n}` : 'Phim đã có'), player(v.file, v.n), h('p', { className: 'small mute', style: 'margin:8px 0 0' }, v.luc ? `${clock(v.giay)} · ${v.luc}` : 'Dựng từ trước khi có VF Studio'), B.versions.length > 1 ? versions() : null) : null,
        docu ? team() : null))));
}
const versions = () => h('details', { style: 'margin-top:8px' }, h('summary', { className: 'small' }, `${B.versions.length - 1} bản trước`), h('ul', { className: 'plain small' }, B.versions.slice(1).map(x => h('li', {}, h('a', { href: media(x.file, x.n), target: '_blank', rel: 'noopener' }, `v${x.n}: ${x.ten}`), h('span', { className: 'mute' }, ` ${clock(x.giay)} · ${x.luc}`)))));
const zoom = (src, alt) => dialog(alt, h('img', { src, alt, className: 'big' }), [['Đóng', null]]);
const pic = (x, alt) => h('button', { className: 'pic', onclick: () => zoom(media(x.file, x.v), alt), 'aria-label': `Phóng to: ${alt}` }, h('img', { src: media(x.file, x.v), alt: '', loading: 'lazy' }));

function sheet() {
  const w = B.kiem?.warnings || [], warn = w.length ? h('details', { className: 'note', open: w.length < 6 }, h('summary', {}, `${w.length} điều nên xem lại`), h('ul', { className: 'bads' }, w.map(x => h('li', {}, x)))) : null;
  if (B.kind === 'puppet') return h('div', {}, warn, h('h2', {}, 'Ảnh mẫu từng cảnh'), B.anh.length ? B.anh.map((x, i) => pic(x, `Bảng ảnh mẫu ${i + 1}`)) : h('div', { className: 'list empty' }, 'Chưa có ảnh mẫu. Bấm “Tạo ảnh mẫu”: máy kiểm bảng cảnh và vẽ thử từng cảnh.'),
    B.kiem ? h('details', { style: 'margin-top:14px' }, h('summary', {}, 'Bảng câu và cảnh'), h('pre', { className: 'full' }, B.kiem.table.join('\n'))) : null);
  return h('div', {}, h('h2', {}, `${B.canh.length} cảnh`), B.canh.length ? h('div', { className: 'list' }, B.canh.map((x, i) => { const P = B.anh.filter(a => a.canh === i); return h('div', { className: 'scene' }, h('div', {}, P.length ? P.map((a, k) => pic(a, `Cảnh ${i + 1}${P.length > 1 ? `, góc ${k + 1}` : ''}`)) : h('div', { className: 'blank small mute' }, 'Chưa có ảnh mẫu')), h('div', {}, h('div', { className: 'small mute' }, `Cảnh ${i + 1} · ${x.loai}`), h('p', { className: 'say' }, x.loi.join(' ')))); }))
    : h('div', { className: 'list empty' }, 'Kịch bản cảnh đang trống hoặc sai. Xem mục Nội dung.'));
}

function clips() {
  const put = async files => { const ids = [...B.canh.map(x => x.id)].sort((a, b) => b.length - a.length), bad = []; for (const x of files) { const id = ids.find(i => new RegExp(`(^|[^A-Za-z0-9])${i}([^A-Za-z0-9]|$)`, 'i').test(x.name)); if (!id) { bad.push(x.name); continue; } await one(id, x); } await reload(); if (bad.length) toast(`Tên file không có mã cảnh: ${bad.join(', ')}`, true); };
  const one = async (id, x) => { toast(`Đang chép ${x.name}…`); const d = new FormData(); d.append('file', x); await api(url(`/clip/${encodeURIComponent(id)}`), d); };
  const pick = (multi, fn, t, k) => { const i = h('input', { type: 'file', accept: 'video/*', multiple: multi, hidden: true, onchange: act(async () => { try { await fn(i.files); } finally { i.value = ''; } }) }); return h('span', {}, i, h('button', { 'data-k': k, disabled: B.dang_chay, onclick: () => i.click() }, t)); };
  return h('div', {}, h('div', { className: 'bar', style: 'margin-bottom:10px' }, h('h2', { className: 'grow', style: 'margin:0' }, `${B.canh.length} cảnh`), pick(true, put, 'Đưa nhiều clip lên', 'many'), h('button', { 'data-k': 'allp', onclick: act(async () => { await navigator.clipboard.writeText(B.canh.map(x => `### ${x.id}\n${x.prompt}`).join('\n\n')); toast('Đã chép prompt của mọi cảnh'); }) }, 'Chép mọi prompt')),
    h('p', { className: 'small mute' }, 'Tạo clip trên Google Flow bằng prompt của từng cảnh rồi đưa lên. Khi đưa nhiều clip, tên file cần có mã cảnh, ví dụ S01.mp4.'),
    B.canh.length ? h('div', { className: 'list' }, B.canh.map(x => h('div', { className: 'scene' }, x.clip ? h('video', { src: media(x.clip, x.v), controls: true, preload: 'metadata', onplay: stopPlay }) : h('div', { className: 'blank small mute' }, x.co ? 'Clip ở ngoài thư mục dự án' : 'Chưa có clip'),
      h('div', {}, h('div', { className: 'small mute' }, `${x.id} · ${x.loai}`), x.loi.map(t => h('p', { className: 'say' }, t)), x.chu.length ? h('p', { className: 'small mute' }, 'Chữ trên hình: ', x.chu.join(' · ')) : null,
        h('div', { className: 'bar' }, pick(false, async F => { await one(x.id, F[0]); await reload(); }, x.co ? 'Đổi clip' : 'Đưa clip lên', 'c' + x.id), h('button', { className: 'quiet', 'data-k': 'p' + x.id, onclick: act(async () => { await navigator.clipboard.writeText(x.prompt); toast(`Đã chép prompt ${x.id}`); }) }, 'Chép prompt'))))))
      : h('div', { className: 'list empty' }, 'Chưa có kịch bản phân cảnh. Nhập tài liệu nguồn ở mục Nội dung rồi cho đội agent chạy.'));
}

function team() {
  const started = B.buoc.some(x => x.tt !== 'chua');
  return h('div', { className: 'panel' }, h('h2', {}, 'Đội agent'), h('p', { className: 'small mute' }, 'Từ tài liệu nguồn, Qwen3 tổng hợp dữ kiện, viết kịch bản, dịch phụ đề. Bạn duyệt ở các bước quan trọng.'),
    h('ol', { className: 'todo' }, B.buoc.map(x => h('li', {}, h('div', { className: 'bar' }, h('span', { className: 'grow' }, x.ten), h('span', { className: 'chip ' + ST[x.tt][1] }, ST[x.tt][0])), x.ghi ? h('div', { className: 'small mute' }, x.ghi) : null, x.sua.length && x.tt !== 'done' ? h('div', { className: 'small mute' }, `Lần ${x.lan}, cần sửa: ${x.sua.join(' ')}`) : null))),
    h('button', { 'data-k': 'doi', disabled: B.dang_chay || !!B.cho, onclick: act(async () => { if (B.canh.length && !started && !await dialog('Cho đội agent chạy?', h('p', {}, 'Đội agent sẽ viết lại kịch bản phân cảnh từ tài liệu nguồn. Kịch bản đang có sẽ bị thay.'), [['Bỏ qua', null], ['Chạy', true, 'go']])) return; await api(url('/viec'), { viec: 'doi' }); toast('Đã đưa vào hàng đợi'); await S.poll(); await reload(); }) }, started ? 'Chạy tiếp' : 'Chạy từ tài liệu nguồn'));
}

function approval() {
  const c = B.cho, note = h('textarea', { rows: 3, 'data-k': 'note', placeholder: 'Ví dụ: S14 lúc 2:31, chữ “Tháng 3/1907” còn hiện sang cảnh S15, cần tắt trước 2:33', oninput: () => { S.dirty = !!note.value; } });
  const say = ok => act(async () => { await api(url('/duyet'), { ok, ghi_chu: note.value, hash: c.hash }); S.dirty = false; toast(ok ? 'Đã duyệt, đội agent làm tiếp' : 'Đã trả về để làm lại'); await S.poll(); await reload(); });
  return h('section', { className: 'panel ask', 'aria-label': 'Chờ bạn duyệt' }, h('h2', {}, `Chờ bạn duyệt: ${c.ten}`), h('ul', {}, c.can.map(x => h('li', {}, x))),
    c.cu ? h('div', { className: 'note' }, 'Nội dung đã bị sửa sau khi trình duyệt. Đội agent cần chạy lại trước khi bạn duyệt.') : null,
    c.du_kien ? h('div', { className: 'scroll' }, h('table', { className: 'do' }, h('thead', {}, h('tr', {}, [`${c.du_kien.length} dữ kiện`, 'Nguồn', 'Trích dẫn'].map(t => h('th', { scope: 'col' }, t)))), h('tbody', {}, c.du_kien.map(x => h('tr', {}, h('td', {}, x.claim, x.uncertain ? h('span', { className: 'chip warn', style: 'margin-left:6px' }, 'Nguồn mâu thuẫn') : null), h('td', {}, x.source), h('td', { className: 'mute' }, x.quote)))))) : null,
    c.buoc === 'script' || c.buoc === 'clips' ? h('p', { className: 'small mute' }, 'Xem lời, chữ và clip của từng cảnh ở danh sách bên dưới.') : null, c.phim ? player(c.phim, c.hash) : null,
    f('Cần sửa gì (bắt buộc khi trả về)', note), h('div', { className: 'bar' }, h('button', { className: 'go', 'data-k': 'ok', disabled: B.dang_chay || c.cu, onclick: say(true) }, 'Duyệt'), h('button', { 'data-k': 'no', disabled: B.dang_chay, onclick: say(false) }, 'Trả về để sửa')));
}

// ---------- Nội dung ----------
async function drawFiles() {
  const L = B.tep; FILE ??= await api(url('/tep?ten=' + encodeURIComponent(L[0].ten))); const slug = B.slug; if (S.p.slug !== slug || !location.hash.endsWith('/noidung')) return;
  const t = h('textarea', { className: 'code', value: FILE.chu, spellcheck: false, 'data-k': 'src', 'aria-label': FILE.ten, oninput: () => { S.dirty = true; FILE.chu = t.value; d.textContent = 'Có thay đổi chưa lưu'; } }), d = h('span', { className: 'small mute grow' }, S.dirty ? 'Có thay đổi chưa lưu' : 'Đã lưu');
  const open = async name => { if (S.dirty && !await dialog('Bỏ phần chưa lưu?', h('p', {}, `Phần vừa sửa trong ${FILE.ten} sẽ mất.`), [['Ở lại', null, 'go'], ['Bỏ thay đổi', true]])) return; S.dirty = false; FILE = await api(url('/tep?ten=' + encodeURIComponent(name))); await drawFiles(); };
  frame('noidung', h('div', { className: 'studio' }, h('div', { className: 'chs', role: 'group', 'aria-label': 'File' }, L.map(x => h('button', { className: 'quiet' + (x.ten === FILE.ten ? ' on' : ''), 'data-k': 'f' + x.ten, onclick: act(() => open(x.ten)) }, h('span', {}, x.nhan, h('span', { className: 'small mute', style: 'display:block' }, x.ten)), x.co === false ? h('span', { className: 'chip' }, 'Trống') : null))),
    h('div', {}, h('div', { className: 'bar', style: 'margin-bottom:10px' }, d, h('button', { className: 'go', 'data-k': 'save', disabled: B.dang_chay, onclick: act(async () => { const r = await api(url('/tep'), { ten: FILE.ten, etag: FILE.etag, chu: t.value }, 'PUT'); FILE = { ...FILE, etag: r.etag, chu: t.value }; S.dirty = false; toast('Đã lưu'); await reload(); }) }, 'Lưu')),
      B.kind === 'docu' && /scenes/.test(FILE.ten) ? h('p', { className: 'small mute' }, 'Nếu cho đội agent chạy, kịch bản này sẽ được viết lại. Muốn giữ phần tự sửa thì bấm thẳng “Dựng phim”.') : null, t,
      h('p', { className: 'small mute', style: 'margin-top:8px' }, 'Khi lưu, máy kiểm cú pháp và giữ lại 20 bản cũ gần nhất. Claude Code cũng sửa được các file này.'))));
}

// ---------- Cấu hình ----------
const CHAINS = { vieneu: 'VieNeu trên máy này', 'gemini,vieneu': 'Gemini, hết lượt thì VieNeu', 'aistudio,vieneu': 'File từ AI Studio, thiếu thì VieNeu', aistudio: 'Chỉ file từ AI Studio', edge: 'Edge, bản nháp', dummy: 'Tiếng bíp, để thử nhanh' };
const GEN = { pool: 'File nhạc có sẵn', stableaudio: 'Stable Audio tạo', acestep: 'ACE-Step tạo', dummy: 'Nhạc giả, để thử nhanh' };
function drawConfig() {
  if (B.loi) return frame('cauhinh', h('div'));
  const c = B.cau_hinh, E = {}, touch = () => { S.dirty = true; }, has = k => k in c;
  const text = (k, p = {}) => E[k] = h('input', { value: c[k], 'data-k': k, oninput: touch, ...p }), sel = (k, L) => E[k] = h('select', { 'data-k': k, onchange: touch }, opt(L.some(x => String(x[0]) === String(c[k])) ? L : [[c[k], c[k]], ...L], c[k])), ck = (k, t) => { E[k] = h('input', { type: 'checkbox', checked: c[k], 'data-k': k, onchange: touch }); return h('label', { className: 'ck' }, E[k], h('span', {}, t)); };
  const vo = 'tts.narrator.voice', V = B.giong_co, known = V.some(x => x.gia_tri === c[vo]), voice = E[vo] = h('select', { 'data-k': vo, onchange: act(async () => { touch(); if (voice.value !== '+') return; const i = h('input', { maxLength: 80 }), n = await dialog('Tên giọng khác', f('Tên giọng', i, 'Dùng cho giọng của Gemini hoặc Edge, ghi đúng tên như trên trang của họ.'), [['Bỏ qua', null], ['Dùng', () => i.value.trim() || undefined, 'go']]); if (n) voice.prepend(h('option', { value: n }, n)); voice.value = n || c[vo]; }) },
    known ? null : h('option', { value: c[vo], selected: true }, c[vo]), ['clone', 'co_san'].map(g => h('optgroup', { label: g === 'clone' ? 'Giọng nhân bản' : 'Giọng có sẵn của VieNeu' }, V.filter(x => x.nhom === g).map(x => h('option', { value: x.gia_tri, selected: x.gia_tri === c[vo] }, x.ten)))), h('option', { value: '+' }, 'Tên khác…'));
  const save = async () => { const d = {}; for (const [k, e] of Object.entries(E)) { const v = e.type === 'checkbox' ? e.checked : e.value; if (String(v) !== String(c[k])) d[k] = v; } if (Object.keys(d).length) await api(url(), { etag: B.etag, doi: d }, 'PUT'); S.dirty = false; FILE = null; await reload(); toast('Đã lưu'); };
  frame('cauhinh', h('div', { className: 'form' }, f('Tên phim', text('publish.title', { maxLength: 100 })), has('docu.topic') ? [f('Chủ đề', text('docu.topic', { maxLength: 200 })), f('Số cảnh đội agent nên viết', text('docu.target_scenes', { type: 'number', min: 1, max: 80 }))] : null,
    has('motion.style') ? [f('Kiểu hình', sel('motion.style', B.kieu.map(k => [k, B.ten_kieu[k] || k]))), ck('motion.watermark', 'Hiện logo kênh')] : null, has('puppet.res') ? f('Cỡ hình', sel('puppet.res', [[1080, '1080p'], [720, '720p, dựng nhanh hơn']])) : null,
    h('h2', {}, 'Giọng đọc'), f('Máy đọc', sel('tts.narrator.provider', Object.entries(CHAINS))), f('Giọng', voice), f('Cách đọc', text('tts.narrator.style', { maxLength: 400 }), 'Gemini và AI Studio đọc theo mô tả này.'), f('Tốc độ', text('tts.narrator.speed', { type: 'number', step: .05, min: .5, max: 2 })),
    h('h2', {}, 'Nhạc nền'), ck('music.enabled', 'Có nhạc nền'), has('music.generator') ? [f('Lấy nhạc từ', sel('music.generator', Object.entries(GEN))), f('Không khí', sel('music.mood', Object.entries(B.moods)))] : null, f('Mức nhạc khi không có lời (dB)', text('music.gain_db', { type: 'number', step: 1, min: -40, max: 0 })),
    h('div', { className: 'bar' }, h('button', { className: 'go', 'data-k': 'save', disabled: B.dang_chay, onclick: act(save) }, 'Lưu cấu hình'), h('span', { className: 'small mute' }, 'Các mục khác nằm trong Nội dung → Cấu hình đầy đủ.'))));
}

// ---------- Giọng AI Studio ----------
function drawVoices() {
  if (B.loi) return frame('aistudio', h('div'));
  const L = B.giong, up = async files => { const bad = []; for (const x of files) { const d = new FormData(); d.append('file', x); try { await api(url('/giong'), d); } catch (e) { bad.push(e.message); } } await reload(); bad.length ? toast(bad.join('\n'), true) : toast(`Đã nhận ${files.length} file`); };
  const i = h('input', { type: 'file', accept: '.wav,.mp3,.m4a,.ogg,.flac', multiple: true, hidden: true, onchange: act(async () => { try { await up(i.files); } finally { i.value = ''; } }) });
  const one = x => { const j = h('input', { type: 'file', accept: '.wav,.mp3,.m4a,.ogg,.flac', hidden: true, onchange: act(async () => { const s = j.files[0]; if (s) await up([new File([s], x.id + s.name.slice(s.name.lastIndexOf('.')))]); }) }); return [j, h('button', { 'data-k': 'v' + x.id, disabled: B.dang_chay, onclick: () => j.click() }, x.file ? 'Đổi file' : 'Chọn file')]; };
  frame('aistudio', h('div', {}, progress('vf'), h('div', { className: 'bar', style: 'margin-bottom:12px' }, i, h('button', { className: 'go', 'data-k': 'many', disabled: B.dang_chay || !L.length, onclick: () => i.click() }, 'Đưa nhiều file lên'), h('a', { href: 'https://aistudio.google.com/generate-speech', target: '_blank', rel: 'noopener noreferrer' }, 'Mở AI Studio'), h('span', { className: 'grow' }), h('span', { className: 'small mute num' }, `Đã có ${L.length - missing()}/${L.length} câu`)),
    h('p', { className: 'small mute' }, 'Chép lời từng câu sang AI Studio, tải file về rồi đưa lên đây. Khi đưa nhiều file, tên file cần kết thúc bằng mã câu, ví dụ m03.wav. Sửa lời của câu nào thì câu đó cần file mới.'),
    L.length ? h('div', { className: 'list' }, L.map(x => h('div', { className: 'voice' }, x.file ? playBtn(media(x.file, x.id), x.id, x.chu) : h('span'), h('div', {}, h('div', { className: 'say' }, x.chu), h('div', { className: 'small mute' }, `${x.id} · ${x.giong}${x.kieu ? ' · ' + x.kieu : ''}`)),
      h('div', { className: 'bar' }, h('span', { className: 'chip ' + (x.file ? 'ok' : 'warn') }, x.file ? 'Đã có' : 'Còn thiếu'), h('button', { className: 'quiet', 'data-k': 'cp' + x.id, onclick: act(async () => { await navigator.clipboard.writeText(x.chu); toast(`Đã chép lời ${x.id}`); }) }, 'Chép lời'), one(x)))))
      : h('div', { className: 'list empty' }, 'Chưa có câu nào. Bấm “Dựng phim”: máy sẽ liệt kê các câu cần giọng ở đây.')));
}

// ---------- Kiểm tra & đăng ----------
function drawCheck() {
  if (B.loi) return frame('kiemtra', h('div'));
  const r = B.review, d = B.dang, copy = (t, v) => h('button', { 'data-k': 'c' + t, onclick: act(async () => { await navigator.clipboard.writeText(v); toast(`Đã chép ${t}`); }) }, `Chép ${t}`);
  frame('kiemtra', h('div', {}, progress('vf'), h('div', { className: 'bar', style: 'margin-bottom:16px' }, h('button', { className: r && !r.cu ? '' : 'go', 'data-k': 'rv', disabled: B.dang_chay || !B.phim, onclick: send('review') }, r ? 'Đo lại' : 'Đo và chụp khung hình'), h('span', { className: 'small mute' }, !B.phim ? 'Hãy dựng phim trước.' : r?.cu ? 'Phim đã dựng lại sau lần đo này.' : '')),
    h('div', { className: 'two film' }, h('div', {}, r ? r.video.map(v => h('section', { style: 'margin-bottom:24px' }, h('h2', {}, v.ten), h('table', { className: 'do' }, h('tbody', {}, v.do.map(x => h('tr', {}, h('td', {}, h('span', { className: 'chip ' + (x.ok ? 'ok' : 'bad') }, x.ok ? 'Đạt' : 'Chưa đạt')), h('th', { scope: 'row' }, x.ten), h('td', { className: 'num' }, x.gia_tri, x.cho?.length ? h('div', { className: 'small mute' }, x.cho.map(([t, w]) => `${clock(t)} ${w}`).join(', ')) : null), h('td', { className: 'mute num' }, x.can))))),
      v.to.map((x, i) => pic({ file: x, v: r.v }, `${v.ten}, bảng khung hình ${i + 1}`)))) : h('div', { className: 'list empty' }, 'Chưa đo. Máy sẽ đo âm lượng, khoảng lặng, nghe lại lời đọc và chụp các khung hình để bạn xem nhanh.'),
      r ? h('p', {}, h('b', {}, 'Khớp lời khi máy nghe lại: '), r.khop != null ? h('span', { className: 'chip ' + (r.khop >= .85 ? 'ok' : 'bad') }, vn(r.khop, 2)) : h('span', { className: 'mute' }, 'không đo được')) : null,
      r?.lam_lai.length ? h('details', {}, h('summary', {}, `Đội agent đã làm lại ${r.lam_lai.length} lần`), h('ul', { className: 'bads small' }, r.lam_lai.map(x => h('li', {}, `${B.buoc.find(b => b.id === x.buoc)?.ten || x.buoc}: ${x.ly_do.join(' ')}`)))) : null,
      h('p', { className: 'small mute' }, 'Máy không đánh giá được giọng có hay, có đúng giọng Bắc hay không. Hãy tự nghe hết trước khi đăng.')),
    h('div', {}, B.versions[0] ? h('div', { className: 'panel', style: 'margin-bottom:18px' }, h('h2', {}, `Bản v${B.versions[0].n}`), player(B.versions[0].file, B.versions[0].n), h('p', { className: 'small mute', style: 'margin:8px 0 0;overflow-wrap:anywhere' }, `projects/${B.slug}/${B.versions[0].file}`), B.versions.length > 1 ? versions() : null) : null,
      d ? h('div', { className: 'panel' }, h('h2', {}, 'Nội dung đăng YouTube'), h('p', {}, d.title, ' ', h('span', { className: 'small mute num' }, `${d.title.length}/100`)), h('pre', { className: 'full' }, d.description), d.tags ? h('p', { className: 'small mute' }, 'Thẻ: ', d.tags) : null, h('div', { className: 'bar' }, copy('tiêu đề', d.title), copy('mô tả', d.description), d.tags ? copy('thẻ', d.tags) : null), h('p', { className: 'small mute', style: 'margin-top:12px' }, 'VF Studio không tự đăng.')) : null))));
}

export const PANEL = { dung: drawBuild, noidung: drawFiles, cauhinh: drawConfig, aistudio: drawVoices, kiemtra: drawCheck };
export const panelRefresh = async idle => { if (!idle) return false; await reload(); return true; };
