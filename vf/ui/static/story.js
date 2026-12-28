// Ba bước cuối của truyện audio: Hình & nhạc, Xuất video, Kiểm tra & đăng.
import { $, S, P, h, vn, clock, toast, api, act, dialog, play, stopPlay, drawPlayer, playBtn, cur, media, frame, loadProject, keep } from './lib.js';

let B = null, seq = '';                 // B: dữ liệu dựng của truyện đang mở (GET …/dung)
const UI = { scope: 'all', chs: new Set(), per: 5, loai: 'video', name: '', ch: '', n: null, mood: '', extra: '' };
export async function loadStory() { const b = await api(cur() + '/dung'); if (B?.slug !== b.slug) Object.assign(UI, { scope: 'all', chs: new Set(), name: '', ch: '', n: null, mood: b.mood, extra: '' }); B = b; seq = JSON.stringify(b); }
const redraw = draw => async () => { await loadProject(S.p.slug); await loadStory(); keep(draw); };
const jobs = (...kinds) => S.jobs.filter(j => j.project === S.p.slug && kinds.includes(j.kind) && ['cho', 'chay'].includes(j.status));
const send = body => api(cur() + '/viec', body).then(async r => { toast('Đã đưa vào hàng đợi'); await S.poll(); return r; });
const set = (body, draw) => act(async () => { try { await api(cur() + '/dung', body, 'PUT'); } finally { await redraw(draw)(); } });
const chapters = () => Object.entries(B.chapters).map(([c, t]) => [+c, t]);

/** Việc đang chạy của trang này: thanh tiến độ và nút dừng. */
function progress(...kinds) {
  const L = jobs(...kinds); if (!L.length) { const last = S.jobs.filter(j => j.project === S.p.slug && kinds.includes(j.kind)).at(-1); return last && ['loi', 'ngat'].includes(last.status) ? h('div', { className: 'note' }, `${last.title}: ${last.msg}`) : null; }
  return h('div', { className: 'panel', style: 'margin-bottom:18px' }, L.map(j => h('div', { className: 'prog' }, h('div', { className: 'bar' }, h('b', { className: 'grow' }, j.title), h('span', { className: 'small mute' }, j.status === 'cho' ? j.msg || 'Đang chờ tới lượt' : j.msg),
    h('button', { 'data-k': 'stop' + j.id, onclick: act(async () => { await api(`/jobs/${j.id}/stop`, {}); await S.poll(); }) }, j.status === 'cho' ? 'Bỏ' : 'Dừng')), h('div', { className: 'meter', style: 'margin-top:8px' }, h('i', { style: `width:${100 * j.done / j.total}%` })))));
}
const radio = (name, items, val, on) => h('div', { className: 'seg', role: 'radiogroup', 'aria-label': name }, items.map(([v, t]) => h('button', { role: 'radio', 'aria-checked': String(v === val), className: v === val ? 'on' : '', 'data-k': name + v, onclick: ev => on(v, ev) }, t)));
const upload = (kind, accept, draw) => { const f = h('input', { type: 'file', accept, multiple: true, hidden: true, onchange: act(async () => { try { for (const x of f.files) { toast(`Đang chép ${x.name}…`); const d = new FormData(); d.append('file', x); await api(`${cur()}/file/${kind}`, d); } toast('Đã thêm'); } finally { await redraw(draw)(); } }) }); return [f, h('button', { onclick: () => f.click() }, '+ Thêm file từ máy')]; };
const base = f => f.split('/').pop();

// ---------- bước Truyện, Giọng ----------
export function presetPicker() {
  const s = h('select', { disabled: B.locked, 'data-k': 'preset', onchange: act(async () => { await api(cur() + '/preset', { name: s.value }, 'PUT'); await loadStory(); toast('Đã đổi kiểu truyện'); }) }, Object.entries(B.presets).map(([k, t]) => h('option', { value: k, selected: k === B.preset }, t)));
  return h('label', { className: 'f' }, h('span', {}, 'Kiểu truyện'), s, h('span', { className: 'small mute', style: 'font-weight:400;margin-top:4px' }, 'Chỉ đổi khoảng nghỉ, tốc độ và mức nhạc. Không phải thu lại.'));
}
export async function guessRoles() {
  if (await dialog('Đoán vai bằng Qwen3?', h('p', {}, 'Qwen3 đọc truyện và gán nhân vật cho các câu thoại mở đầu bằng dấu ngoặc kép hoặc gạch ngang. Vai bạn đã tự chọn và thẻ [Vai] trong văn bản được giữ nguyên. Hãy xem lại kết quả trước khi thu.'), [['Bỏ qua', null], ['Đoán vai', true, 'go']])) await send({ kind: 'vai' });
}

// ---------- Hình & nhạc ----------
const KIEU = [['mau', 'Một màu'], ['anh', 'Ảnh của bạn'], ['clip', 'Clip lặp'], ['ve', 'AI vẽ từng chương']];
const isVid = f => /\.(mp4|mov|mkv|webm)$/i.test(f);
function drawPictures() {
  const { nen, nhac } = B.settings, ro = B.locked, me = drawPictures, tick = (g, f, on) => set({ [g]: { files: on ? [...B.settings[g].files, f] : B.settings[g].files.filter(x => x !== f) } }, me);
  const pool = B.assets.nen.filter(f => isVid(f) === (nen.kieu === 'clip')), busy = jobs('anh').length > 0;
  const mau = h('input', { type: 'color', value: nen.mau, disabled: ro, 'aria-label': 'Màu nền', onchange: ev => set({ nen: { mau: mau.value } }, me)(ev) });
  const tile = f => h('label', { className: 'tile' }, isVid(f) ? h('video', { src: media(f), preload: 'metadata', muted: true }) : h('img', { src: media(f), alt: '', loading: 'lazy' }), h('span', { className: 'ck' }, h('input', { type: 'checkbox', checked: nen.files.includes(f), disabled: ro, 'data-k': f, onchange: ev => tick('nen', f, ev.target.checked)(ev) }), h('span', {}, base(f))));
  const lack = chapters().filter(([c]) => !B.pics.ch[c]?.file).length;
  const card = ([c, t]) => {
    const p = B.pics.ch[c] || {}, a = h('textarea', { rows: 3, value: p.prompt || '', maxLength: 600, disabled: ro, 'data-k': 'pr' + c, 'aria-label': `Mô tả ảnh: ${t}`, placeholder: 'Để trống thì Qwen3 tự nghĩ (tiếng Anh)', onchange: act(async () => { await api(cur() + '/canh', { ch: c, prompt: a.value }, 'PUT'); await loadStory(); toast('Đã lưu mô tả') }) });
    return h('div', { className: 'scene' }, p.file ? h('a', { href: media(p.file), target: '_blank' }, h('img', { src: media(p.file), alt: `Ảnh ${t}`, loading: 'lazy' })) : h('div', { className: 'blank mute small' }, 'Chưa có ảnh'),
      h('div', {}, h('b', {}, t), a, ro ? null : h('button', { 'data-k': 'dr' + c, disabled: busy, onclick: act(async () => { if (a.value !== (p.prompt || '')) await api(cur() + '/canh', { ch: c, prompt: a.value }, 'PUT'); await send({ kind: 'anh', chs: [c], redo: true }); }) }, p.file ? 'Vẽ lại' : 'Vẽ')));
  };
  const style = h('input', { value: B.pics.style, maxLength: 400, disabled: ro, 'data-k': 'style', onchange: act(async () => { await api(cur() + '/style', { style: style.value }, 'PUT'); await loadStory(); toast('Đã lưu phong cách. Ảnh vẽ sau này sẽ theo phong cách mới'); }) });
  const slide = (k, t, min, max, hint) => { const o = h('output', { className: 'num' }, `${nhac[k]} dB`), i = h('input', { type: 'range', min, max, step: 1, value: nhac[k], disabled: ro, 'data-k': k, oninput: () => { o.textContent = `${i.value} dB`; }, onchange: ev => set({ nhac: { [k]: +i.value } }, me)(ev) }); return h('label', { className: 'f' }, h('span', {}, t, ' ', o), i, h('span', { className: 'small mute', style: 'font-weight:400' }, hint)); };
  const mood = h('select', { 'data-k': 'mood', onchange: () => { UI.mood = mood.value; } }, Object.entries(B.moods).map(([k, t]) => h('option', { value: k, selected: k === UI.mood }, t))), extra = h('input', { value: UI.extra, maxLength: 200, 'data-k': 'extra', placeholder: 'rain, slow piano', oninput: () => { UI.extra = extra.value; } });
  frame('hinh', h('div', {}, progress('anh', 'nhac'), h('div', { className: 'two' },
    h('div', {}, h('h2', {}, 'Hình nền'), ro ? null : radio('nen', KIEU, nen.kieu, (v, ev) => set({ nen: { kieu: v } }, me)(ev)),
      nen.kieu === 'mau' ? h('label', { className: 'bar', style: 'margin-top:14px' }, mau, h('span', { className: 'mute' }, 'Cả video một màu, có logo kênh.')) :
      nen.kieu === 've' ? [h('label', { className: 'f', style: 'margin-top:14px' }, h('span', {}, 'Phong cách chung (tiếng Anh)'), style),
        ro ? null : h('div', { className: 'bar', style: 'margin-bottom:14px' }, h('button', { className: 'go', disabled: !lack || busy, 'data-k': 'drall', onclick: act(() => send({ kind: 'anh' })) }, lack ? `Vẽ ${lack} chương còn thiếu` : 'Đã đủ ảnh'), h('span', { className: 'small mute' }, 'Khoảng 10 giây mỗi ảnh, chưa kể lúc nạp model')),
        h('div', { className: 'list' }, chapters().map(card))] :
      [h('p', { className: 'small mute', style: 'margin-top:14px' }, nen.kieu === 'anh' ? 'Ảnh được phóng chậm và lặp lại theo thứ tự chọn.' : 'Clip được lặp lại tới hết truyện, bỏ tiếng gốc.'), pool.length ? h('div', { className: 'tiles' }, pool.map(tile)) : h('div', { className: 'list empty' }, 'Chưa có file nào.'), ro ? null : h('div', { className: 'bar', style: 'margin-top:12px' }, upload('nen', nen.kieu === 'anh' ? 'image/*' : 'video/*', me))]),
    h('div', { className: 'panel' }, h('h2', {}, 'Nhạc nền'), h('label', { className: 'ck' }, h('input', { type: 'checkbox', checked: nhac.bat, disabled: ro, 'data-k': 'bat', onchange: ev => set({ nhac: { bat: ev.target.checked } }, me)(ev) }), h('span', {}, 'Dùng nhạc nền')),
      nhac.bat ? [B.assets.nhac.length ? h('div', { className: 'tracks' }, B.assets.nhac.map(f => h('div', { className: 'track' }, playBtn(media(f), f, base(f)), h('label', { className: 'ck' }, h('input', { type: 'checkbox', checked: nhac.files.includes(f), disabled: ro, 'data-k': f, onchange: ev => tick('nhac', f, ev.target.checked)(ev) }), h('span', {}, base(f)))))) : h('p', { className: 'mute small' }, 'Chưa có bản nhạc nào.'),
        slide('gain', 'Mức nhạc', -40, 0, 'Càng thấp nhạc càng nhỏ.'), slide('duck', 'Hạ thêm khi có giọng', -30, 0, 'Nghe thử ở bước Xuất video.'),
        ro ? null : [h('div', { className: 'bar', style: 'margin-bottom:18px' }, upload('nhac', 'audio/*', me)), h('h2', {}, 'Tạo nhạc bằng Stable Audio'), h('label', { className: 'f' }, h('span', {}, 'Không khí'), mood), h('label', { className: 'f' }, h('span', {}, 'Thêm mô tả (tiếng Anh, không bắt buộc)'), extra),
          h('button', { disabled: jobs('nhac').length > 0, 'data-k': 'compose', onclick: act(() => send({ kind: 'nhac', mood: mood.value, extra: extra.value, count: 1 })) }, 'Tạo một bản 2 phút')]] : null))));
  drawPlayer();
}

// ---------- Xuất video ----------
const player = (v, rel, ver) => { const e = h(/\.m4a$/.test(rel) ? 'audio' : 'video', { controls: true, preload: 'metadata', src: media(rel, ver), onplay: stopPlay }); return e; };
function drawExport() {
  const me = drawExport, all = chapters(), pick = UI.scope === 'pick' ? all.filter(([c]) => UI.chs.has(c)) : all, todo = pick.reduce((a, [c]) => a + (B.todo[c] || 0), 0), lack = B.settings.nen.kieu === 've' && UI.loai === 'video' ? pick.filter(([c]) => !B.pics.ch[c]?.file).length : 0;
  const nofile = ['anh', 'clip'].includes(B.settings.nen.kieu) && UI.loai === 'video' && !B.settings.nen.files.some(f => isVid(f) === (B.settings.nen.kieu === 'clip')), to = (id, t) => h('a', { href: `#/p/${encodeURIComponent(B.slug)}/${id}` }, t);
  const why = !pick.length ? ['Chưa chọn chương nào.'] : todo ? [`Còn ${todo} câu chưa thu hoặc cần thu lại. `, to('thu', 'Sang bước Giọng')] : lack ? [`Còn ${lack} chương chưa có ảnh. `, to('hinh', 'Sang bước Hình & nhạc')] : nofile ? ['Chưa chọn ảnh hoặc clip nền. ', to('hinh', 'Sang bước Hình & nhạc')] : null;
  const per = h('input', { type: 'number', min: 1, max: 500, value: UI.per, style: 'width:80px', 'data-k': 'per', onchange: () => { UI.per = Math.max(1, Math.min(500, Math.floor(+per.value) || 1)); keep(me); } }), name = h('input', { value: UI.name, maxLength: 80, placeholder: B.title, 'data-k': 'name', oninput: () => { UI.name = name.value; } });
  const ch = h('select', { 'data-k': 'chsel', 'aria-label': 'Chương xem thử', onchange: () => { UI.ch = ch.value; } }, all.map(([c, t]) => h('option', { value: c, selected: String(c) === UI.ch }, t)));
  const ro = B.locked, tap = Math.ceil(all.length / UI.per);
  frame('xuat', h('div', {}, progress('xem_thu', 'xuat'), h('div', { className: 'two' }, h('div', {},
    ro ? h('div', { className: 'note' }, 'Truyện đã chốt. Muốn làm tiếp, tạo bản sao ở bước Kiểm tra & đăng.') : [h('h2', {}, 'Xuất bản đầy đủ'), h('div', { className: 'panel' },
      radio('loai', [['video', 'Video MP4'], ['am_thanh', 'Chỉ âm thanh M4A']], UI.loai, v => { UI.loai = v; keep(me); }), h('div', { style: 'height:14px' }),
      radio('scope', [['all', 'Cả truyện'], ['pick', 'Chọn chương'], ['tap', 'Chia thành tập']], UI.scope, v => { UI.scope = v; keep(me); }),
      UI.scope === 'pick' ? h('div', { className: 'picks' }, all.map(([c, t]) => h('label', { className: 'ck' }, h('input', { type: 'checkbox', checked: UI.chs.has(c), 'data-k': 'pk' + c, onchange: ev => { ev.target.checked ? UI.chs.add(c) : UI.chs.delete(c); keep(me); } }), h('span', {}, t, B.todo[c] ? h('span', { className: 'mute small' }, ` còn ${B.todo[c]} câu`) : null)))) : null,
      UI.scope === 'tap' ? h('div', { className: 'bar', style: 'margin:14px 0' }, 'Mỗi tập', per, `chương, được ${tap} tập`) : null,
      h('label', { className: 'f', style: 'margin-top:14px' }, h('span', {}, 'Tên bản xuất'), name), why ? h('p', { className: 'small', style: 'color:var(--warn)' }, why) : null,
      h('button', { className: 'go', disabled: !!why, 'data-k': 'export', onclick: act(() => send({ kind: 'xuat', loai: UI.loai, name: UI.name, chs: UI.scope === 'pick' ? pick.map(([c]) => c) : null, tap: UI.scope === 'tap' ? UI.per : 0 })) }, UI.scope === 'tap' && tap > 1 ? `Xuất ${tap} tập` : 'Xuất'))],
    h('h2', { style: 'margin-top:26px' }, 'Các bản đã xuất'), B.versions.length ? h('div', { className: 'list' }, B.versions.map(v => { const bad = v.do.filter(x => !x.ok).length; return h('div', { className: 'ver' }, h('b', { className: 'num' }, 'v' + v.n), h('div', {}, h('div', {}, v.ten, ' ', B.chot?.n === v.n ? h('span', { className: 'chip ok' }, 'Bản chốt') : null), h('div', { className: 'small mute num' }, `${clock(v.giay)} · ${v.loai === 'video' ? 'video' : 'âm thanh'} · ${v.luc}`)), h('span', { className: 'chip ' + (bad ? 'bad' : 'ok') }, bad ? `${bad} mục chưa đạt` : 'Đạt'), h('a', { href: `#/p/${encodeURIComponent(B.slug)}/dang`, onclick: () => { UI.n = v.n; } }, 'Kiểm tra')); })) : h('div', { className: 'list empty' }, 'Chưa xuất bản nào.')),
    h('div', { className: 'panel' }, h('h2', {}, 'Xem thử 1 phút'), h('p', { className: 'small mute' }, 'Nghe nhạc dưới giọng, xem hình và chữ trước khi xuất cả truyện.'), ro ? null : h('div', { className: 'bar', style: 'margin-bottom:12px' }, ch, h('button', { disabled: jobs('xem_thu').length > 0, 'data-k': 'prev', onclick: act(() => send({ kind: 'xem_thu', chs: [+ch.value] })) }, 'Dựng thử')), B.xem_thu ? player(null, 'ban_xuat/xem_thu.mp4', B.xem_thu) : null))));
  drawPlayer();
}

// ---------- Kiểm tra & đăng ----------
async function drawPublish() {
  const me = drawPublish, V = B.versions, v = V.find(x => x.n === UI.n) || V.find(x => x.n === B.chot?.n) || V[0], ro = B.locked;
  if (!v) { frame('dang', h('div', { className: 'list empty' }, h('p', {}, 'Chưa có bản xuất nào để kiểm tra.'), h('a', { href: `#/p/${encodeURIComponent(B.slug)}/xuat` }, 'Sang bước Xuất video'))); return; }
  const slug = B.slug, full = await api(`${cur()}/dang/${v.n}`); if (S.p.slug !== slug || !location.hash.endsWith('/dang')) return;
  const film = player(null, v.file, v.n), bad = v.do.filter(x => !x.ok), p = B.publish;
  const count = (e, max) => { const o = h('span', { className: 'mute small num' }), f = () => { o.textContent = `${e.value.length}/${max}`; o.style.color = e.value.length > max ? 'var(--rec)' : ''; }; e.addEventListener('input', f); f(); return o; };
  const touch = () => { S.dirty = true; }, title = h('input', { value: p.title, maxLength: 100, 'data-k': 'pt', oninput: touch }), desc = h('textarea', { rows: 6, value: p.description, maxLength: 4000, 'data-k': 'pd', oninput: touch }), tags = h('textarea', { rows: 2, value: p.tags.join(', '), 'data-k': 'pg', oninput: touch }), hash = h('input', { value: p.hashtags.map(x => '#' + x).join(' '), 'data-k': 'ph', oninput: touch });
  const save = async () => { await api(cur() + '/dang', { title: title.value, description: desc.value, tags: tags.value.split(',').map(s => s.trim()).filter(Boolean), hashtags: hash.value.split(/[\s,]+/).map(s => s.replace(/^#/, '')).filter(Boolean) }, 'PUT'); S.dirty = false; };
  const copy = (t, k) => h('button', { 'data-k': 'cp' + k, onclick: act(async () => { if (S.dirty) await save(); const d = await api(`${cur()}/dang/${v.n}`); await navigator.clipboard.writeText(d[k]); toast(`Đã chép ${t}`); }) }, `Chép ${t}`);
  const lock = async () => {
    const ck = h('input', { type: 'checkbox' });
    if (await dialog(`Chốt bản v${v.n}?`, h('div', {}, h('p', {}, 'Chốt xong thì truyện chỉ xem được. Muốn sửa tiếp phải tạo bản sao.'), h('label', { className: 'ck' }, ck, h('span', {}, 'Tôi đã nghe và xem hết bản này'))), [['Chưa chốt', null], ['Chốt', async () => { await api(cur() + '/chot', { n: v.n, da_nghe: ck.checked }); return true; }, 'go']])) { toast('Đã chốt'); await redraw(me)(); }
  };
  frame('dang', h('div', {}, progress('dang'), h('div', { className: 'two' }, h('div', {},
    h('div', { className: 'bar', style: 'margin-bottom:12px' }, (() => { const s = h('select', { 'aria-label': 'Bản xuất', 'data-k': 'ver', onchange: () => { UI.n = +s.value; me(); } }, V.map(x => h('option', { value: x.n, selected: x.n === v.n }, `v${x.n}: ${x.ten}`))); return s; })(), h('span', { className: 'mute small num' }, `${clock(v.giay)} · ${v.luc}`)), film,
    h('h2', { style: 'margin-top:22px' }, 'Đo chất lượng'), h('table', { className: 'do' }, h('tbody', {}, v.do.map(x => h('tr', {}, h('td', {}, h('span', { className: 'chip ' + (x.ok ? 'ok' : 'bad') }, x.ok ? 'Đạt' : 'Chưa đạt')), h('th', { scope: 'row' }, x.ten), h('td', { className: 'num' }, x.gia_tri), h('td', { className: 'mute small num' }, 'cần ' + x.can))))),
    h('p', { className: 'small mute', style: 'margin-top:8px' }, 'Máy không đánh giá được giọng có hay, có đúng giọng Bắc hay không. Hãy tự nghe hết trước khi đăng.'),
    v.moc.length ? [h('h2', { style: 'margin-top:22px' }, 'Chương'), h('div', { className: 'bar' }, v.moc.map(([t, n]) => h('button', { className: 'quiet', onclick: () => { film.currentTime = t; film.play(); } }, h('span', { className: 'num' }, clock(t)), ' ', n)))] : null,
    h('div', { className: 'bar', style: 'margin-top:22px' }, ro ? null : h('button', { className: 'go', disabled: bad.length > 0, 'data-k': 'lock', onclick: act(lock) }, 'Chốt bản này'), h('button', { 'data-k': 'dup', onclick: act(async () => { const d = await api(cur() + '/ban_sao', {}); toast('Đã tạo bản sao'); location.hash = `#/p/${encodeURIComponent(d.slug)}/thu`; }) }, 'Tạo bản sao để sửa'), bad.length && !ro ? h('span', { className: 'small mute' }, 'Chỉ chốt được khi mọi mục đều đạt.') : null)),
  h('div', { className: 'panel' }, h('div', { className: 'bar', style: 'margin-bottom:12px' }, h('h2', { className: 'grow', style: 'margin:0' }, 'Nội dung đăng YouTube'), ro ? null : h('button', { disabled: jobs('dang').length > 0, 'data-k': 'ai', onclick: act(async () => { if (await dialog('Để Qwen3 soạn?', h('p', {}, 'Tiêu đề, mô tả và thẻ hiện tại sẽ được thay. Hãy đọc lại vì Qwen3 có thể viết sai chi tiết.'), [['Bỏ qua', null], ['Soạn', true, 'go']])) { S.dirty = false; await send({ kind: 'dang' }); } }) }, 'Qwen3 soạn')),
    h('label', { className: 'f' }, h('span', {}, 'Tiêu đề ', count(title, 100)), title), h('label', { className: 'f' }, h('span', {}, 'Mô tả'), desc), h('label', { className: 'f' }, h('span', {}, 'Thẻ, cách nhau dấu phẩy ', count(tags, 500)), tags), h('label', { className: 'f' }, h('span', {}, 'Hashtag'), hash),
    h('div', { className: 'bar' }, h('button', { className: 'go', 'data-k': 'psave', onclick: act(async () => { await save(); await redraw(me)(); toast('Đã lưu'); }) }, 'Lưu'), copy('tiêu đề', 'title'), copy('mô tả', 'description'), copy('thẻ', 'tags')),
    h('details', { style: 'margin-top:14px' }, h('summary', { className: 'mute' }, 'Mô tả đầy đủ khi chép'), h('pre', { className: 'full' }, full.description)),
    h('p', { className: 'small mute', style: 'margin-top:14px;overflow-wrap:anywhere' }, `Video: projects/${B.slug}/${v.file}`, h('br'), `Phụ đề: projects/${B.slug}/${v.srt}`), h('p', { className: 'small mute' }, 'VF Studio không tự đăng. Bạn tải file lên YouTube và dán nội dung ở trên.')))));
  drawPlayer();
}

/** Trang → hàm vẽ. refresh() trả về false khi chưa nên vẽ lại (đang gõ, đang xem). */
export const STORY = { hinh: drawPictures, xuat: drawExport, dang: drawPublish };
Object.defineProperty(STORY, 'refresh', { value: async tab => {
  if (!S.p || S.p.kind !== 'truyen') return true;
  const a = document.activeElement;
  if (S.dirty || document.querySelector('dialog') || (a && a.matches('main textarea, main input:not([type=checkbox]):not([type=range]), main select')) || [...document.querySelectorAll('main video,main audio')].some(e => !e.paused)) return false;
  await redraw(STORY[tab])(); return true;
} });
