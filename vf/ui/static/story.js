// Ba bước cuối của truyện audio: Hình & nhạc, Xuất video, Kiểm tra & đăng.
import { $, S, P, h, vn, clock, toast, api, act, dialog, play, stopPlay, drawPlayer, playBtn, cur, media, frame, loadProject, keep, jobs, progress, radio, base, player, quiet } from './lib.js';
import { publishPage, SEE } from './publish.js';
import { deleteVersion } from './edit.js';

let B = null, seq = '';                 // B: dữ liệu dựng của truyện đang mở (GET …/dung)
const UI = { scope: 'all', chs: new Set(), per: 5, loai: 'video', name: '', ch: '', mood: '', extra: '' }; let toc = '';
export async function loadStory() { const b = await api(cur() + '/dung'); if (B?.slug !== b.slug) Object.assign(UI, { scope: 'all', chs: new Set(), name: '', ch: '', mood: b.mood, extra: '' }); const k = b.slug + JSON.stringify(b.chapters); if (k !== toc) { toc = k; UI.chs.clear(); UI.ch = ''; UI.scope = Object.keys(b.chapters).length > 1 ? 'pick' : 'all'; } B = b; seq = JSON.stringify(b); }
const redraw = () => async () => { await loadProject(S.p.slug); if (S.p.kind !== 'truyen') return; await loadStory(); const draw = STORY[location.hash.split('/')[3]]; if (draw) keep(draw); };      // vẽ bước đang mở, không phải bước đã bấm nút
const send = body => api(cur() + '/viec', body).then(async r => { toast('Đã đưa vào hàng đợi'); await S.poll(); return r; });
const set = (body, draw) => act(async () => { try { await api(cur() + '/dung', body, 'PUT'); } finally { await redraw(draw)(); } });
const chapters = () => Object.entries(B.chapters).map(([c, t]) => [+c, t]);

const upload = (kind, accept, draw) => { const f = h('input', { type: 'file', accept, multiple: true, hidden: true, onchange: act(async () => { try { for (const x of f.files) { toast(`Đang chép ${x.name}…`); const d = new FormData(); d.append('file', x); await api(`${cur()}/file/${kind}`, d); } toast('Đã thêm'); } finally { await redraw(draw)(); } }) }); return [f, h('button', { onclick: () => f.click() }, '+ Thêm file từ máy')]; };

// ---------- bước Truyện, Giọng ----------
export function presetPicker() {
  const s = h('select', { disabled: B.locked, 'data-k': 'preset', onchange: act(async () => { await api(cur() + '/preset', { name: s.value }, 'PUT'); await loadStory(); toast('Đã đổi kiểu truyện'); }) }, Object.entries(B.presets).map(([k, t]) => h('option', { value: k, selected: k === B.preset }, t)));
  return h('label', { className: 'f' }, h('span', {}, 'Kiểu truyện'), s, h('span', { className: 'small mute', style: 'font-weight:400;margin-top:4px' }, 'Chỉ đổi khoảng nghỉ, tốc độ và mức nhạc. Không phải thu lại.'));
}
export async function guessRoles() {
  if (await dialog('Đoán vai bằng Qwen3?', h('p', {}, 'Qwen3 đọc truyện và gán nhân vật cho các câu thoại mở đầu bằng dấu ngoặc kép hoặc gạch ngang. Vai bạn đã tự chọn và thẻ [Vai] trong văn bản được giữ nguyên. Hãy xem lại kết quả trước khi thu.'), [['Bỏ qua', null], ['Đoán vai', true, 'go']])) await send({ kind: 'vai' });
}

/** Ô chọn chương, dùng ở bước Xuất và “Làm nhanh”. on: gọi lại sau mỗi lần đổi. */
function chapterPicks(chs, on) {
  const all = chapters(), done = t => B.versions.find(v => v.moc.some(([, n]) => n === t)), sec = c => S.p.lines.reduce((a, x) => a + (x.ch === c && x.dai || 0), 0), pick = all.filter(([c]) => chs.has(c));
  const from = h('select', { 'aria-label': 'Từ chương', 'data-k': 'pfrom' }, all.map(([c, t]) => h('option', { value: c, selected: c === pick[0]?.[0] }, t))), to = h('select', { 'aria-label': 'Đến chương', 'data-k': 'pto' }, all.map(([c, t]) => h('option', { value: c, selected: c === (pick.at(-1) || all[0])[0] }, t)));
  const range = () => { const [a, z] = [+from.value, +to.value].sort((x, y) => x - y); chs.clear(); all.forEach(([c]) => c >= a && c <= z && chs.add(c)); on(); }; from.onchange = to.onchange = range;
  const quick = (t, k, f) => h('button', { className: 'quiet', 'data-k': k, onclick: () => { chs.clear(); all.filter(f).forEach(([c]) => chs.add(c)); on(); } }, t), s = pick.reduce((a, [c]) => a + sec(c), 0);
  return h('div', {}, all.length > 3 ? h('div', { className: 'range' }, 'Từ', from, 'đến', to) : null,
    h('div', { className: 'bar', style: 'gap:2px;margin:10px 0 0 -9px' }, quick('Chọn hết', 'pall', () => true), quick('Chưa xuất', 'pnew', ([, t]) => !done(t)), quick('Bỏ chọn', 'pnone', () => false)),
    h('div', { className: 'picks' }, all.map(([c, t]) => h('label', { className: 'ck' }, h('input', { type: 'checkbox', checked: chs.has(c), 'data-k': 'pk' + c, onchange: ev => { ev.target.checked ? chs.add(c) : chs.delete(c); on(); } }), h('span', {}, t, h('span', { className: 'mute small num' }, ' ', [B.todo[c] ? `còn ${B.todo[c]} câu chưa thu` : clock(sec(c)), done(t) ? `đã xuất ở v${done(t).n}` : ''].filter(Boolean).join(' · ')))))),
    h('p', { className: 'small mute num', style: 'margin:0' }, pick.length ? `Đã chọn ${pick.length}/${all.length} chương${s ? ` · ${clock(s)} tiếng đọc đã thu` : ''}` : 'Chưa chọn chương nào.'));
}
/** Làm nhanh: hỏi vài điều rồi thu, kiểm và xuất trong một việc. */
export async function quickMake() {
  if (S.dirty) throw Error('Hãy lưu phần đang sửa trước');
  await loadStory(); const { nen, nhac } = B.settings, use = nen.files.filter(f => isVid(f) === (nen.kieu === 'clip')), now = ['anh', 'clip'].includes(nen.kieu) && use.length ? `${use.length} ${nen.kieu === 'clip' ? 'clip' : 'ảnh'} đang chọn` : 'một màu, có logo kênh';
  let loai = 'video'; const many = chapters().length > 1, chs = new Set(S.ch != null ? [S.ch] : []), box = h('div', {}), drawBox = () => keep(() => box.replaceChildren(chapterPicks(chs, drawBox))); if (many) drawBox(); const pic = h('input', { type: 'file', accept: 'image/*' }), seg = h('div', {}), draw = () => seg.replaceChildren(radio('nhanh', [['video', 'Video MP4'], ['am_thanh', 'Chỉ âm thanh M4A']], loai, v => { loai = v; draw(); })); draw();
  const go = async () => {
    if (many && !chs.size) throw Error('Hãy chọn ít nhất một chương');
    if (pic.files[0] && loai === 'video') { toast('Đang chép ảnh…'); const d = new FormData(); d.append('file', pic.files[0]); const { file } = await api(`${cur()}/file/nen`, d); await api(cur() + '/dung', { nen: { kieu: 'anh', files: [file] } }, 'PUT'); }
    return true;
  };
  if (await dialog(many ? 'Làm nhanh: chọn chương cho video này' : 'Làm nhanh cả truyện?', h('div', {}, h('p', {}, 'Máy thu các câu còn thiếu, nghe kiểm từng câu rồi xuất luôn. Nếu còn câu khớp thấp, máy dừng lại để bạn nghe.'), many ? box : null, h('div', { style: 'height:14px' }), seg,
    h('label', { className: 'f', style: 'margin-top:14px' }, h('span', {}, 'Ảnh nền (không bắt buộc)'), pic, h('span', { className: 'small mute', style: 'font-weight:400' }, `Bỏ trống thì dùng ${now}. Không vẽ ảnh AI.`)),
    h('p', { className: 'small mute' }, nhac.bat && nhac.files.length ? `Nhạc nền: ${nhac.files.length} bản đang chọn.` : 'Không có nhạc nền. Muốn có, thêm ở bước Hình & nhạc trước.')), [['Bỏ qua', null], ['Bắt đầu', go, 'go']])) await send({ kind: 'nhanh', loai, chs: many ? [...chs] : null });
}
/** Tiến độ và kết quả của “Làm nhanh” trên bước Giọng. */
export function quickState() {
  const last = S.jobs.filter(j => j.project === S.p.slug).at(-1);
  return last?.kind === 'nhanh' && last.status === 'xong' ? h('div', { className: 'note' }, last.msg + '. ', h('a', { href: `#/p/${encodeURIComponent(S.p.slug)}/dang` }, 'Nghe và kiểm tra')) : last?.kind === 'nhanh' || jobs('nhanh').length ? progress('nhanh') : null;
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
function drawExport() {
  const me = drawExport, all = chapters(), pick = UI.scope === 'pick' ? all.filter(([c]) => UI.chs.has(c)) : all, todo = pick.reduce((a, [c]) => a + (B.todo[c] || 0), 0), lack = B.settings.nen.kieu === 've' && UI.loai === 'video' ? pick.filter(([c]) => !B.pics.ch[c]?.file).length : 0;
  const nofile = ['anh', 'clip'].includes(B.settings.nen.kieu) && UI.loai === 'video' && !B.settings.nen.files.some(f => isVid(f) === (B.settings.nen.kieu === 'clip')), to = (id, t) => h('a', { href: `#/p/${encodeURIComponent(B.slug)}/${id}` }, t);
  const why = !pick.length ? ['Chọn chương muốn đưa vào video.'] : todo ? [`Còn ${todo} câu chưa thu hoặc cần thu lại. `, to('thu', 'Sang bước Giọng')] : lack ? [`Còn ${lack} chương chưa có ảnh. `, to('hinh', 'Sang bước Hình & nhạc')] : nofile ? ['Chưa chọn ảnh hoặc clip nền. ', to('hinh', 'Sang bước Hình & nhạc')] : null;
  const per = h('input', { type: 'number', min: 1, max: 500, value: UI.per, style: 'width:80px', 'data-k': 'per', onchange: () => { UI.per = Math.max(1, Math.min(500, Math.floor(+per.value) || 1)); keep(me); } }), name = h('input', { value: UI.name, maxLength: 80, placeholder: UI.scope === 'pick' ? `${B.title} – tên các chương đã chọn` : B.title, 'data-k': 'name', oninput: () => { UI.name = name.value; } });
  const ch = h('select', { 'data-k': 'chsel', 'aria-label': 'Chương xem thử', onchange: () => { UI.ch = ch.value; } }, all.map(([c, t]) => h('option', { value: c, selected: String(c) === UI.ch }, t)));
  const ro = B.locked, tap = Math.ceil(all.length / UI.per);
  frame('xuat', h('div', {}, progress('xem_thu', 'xuat'), h('div', { className: 'two' }, h('div', {},
    ro ? h('div', { className: 'note' }, 'Truyện đã chốt. Muốn làm tiếp, tạo bản sao ở bước Kiểm tra & đăng.') : [h('h2', {}, 'Xuất bản đầy đủ'), h('div', { className: 'panel' },
      radio('loai', [['video', 'Video MP4'], ['am_thanh', 'Chỉ âm thanh M4A']], UI.loai, v => { UI.loai = v; keep(me); }), h('div', { style: 'height:14px' }),
      radio('scope', [['all', 'Cả truyện'], ['pick', 'Chọn chương'], ['tap', 'Chia thành tập']], UI.scope, v => { UI.scope = v; keep(me); }),
      UI.scope === 'pick' ? chapterPicks(UI.chs, () => keep(me)) : null,
      UI.scope === 'tap' ? h('div', { className: 'bar', style: 'margin:14px 0' }, 'Mỗi tập', per, `chương, được ${tap} tập`) : null,
      h('label', { className: 'f', style: 'margin-top:14px' }, h('span', {}, 'Tên bản xuất'), name), why ? h('p', { className: 'small', style: 'color:var(--warn)' }, why) : null,
      h('button', { className: 'go', disabled: !!why, 'data-k': 'export', onclick: act(() => send({ kind: 'xuat', loai: UI.loai, name: UI.name, chs: UI.scope === 'pick' ? pick.map(([c]) => c) : null, tap: UI.scope === 'tap' ? UI.per : 0 })) }, UI.scope === 'tap' && tap > 1 ? `Xuất ${tap} tập` : 'Xuất'))],
    h('h2', { style: 'margin-top:26px' }, 'Các bản đã xuất'), B.versions.length ? h('div', { className: 'list' }, B.versions.map(v => { const bad = v.do.filter(x => !x.ok).length; return h('div', { className: 'ver' }, h('b', { className: 'num' }, 'v' + v.n), h('div', {}, h('div', {}, v.ten, ' ', B.chot?.n === v.n ? h('span', { className: 'chip ok' }, 'Bản chốt') : null), h('div', { className: 'small mute num' }, `${clock(v.giay)} · ${v.loai === 'video' ? 'video' : 'âm thanh'} · ${v.luc}`)), h('span', { className: 'chip ' + (bad ? 'bad' : 'ok') }, bad ? `${bad} mục chưa đạt` : 'Đạt'), h('a', { href: `#/p/${encodeURIComponent(B.slug)}/dang`, onclick: () => { SEE.n = v.n; } }, 'Kiểm tra'), ro ? h('span') : h('button', { className: 'quiet', 'aria-label': `Xoá bản v${v.n}`, 'data-k': 'vx' + v.n, onclick: act(async () => { if (await deleteVersion(v)) await redraw(me)(); }) }, 'Xoá')); })) : h('div', { className: 'list empty' }, 'Chưa xuất bản nào.')),
    h('div', { className: 'panel' }, h('h2', {}, 'Xem thử 1 phút'), h('p', { className: 'small mute' }, 'Nghe nhạc dưới giọng, xem hình và chữ trước khi xuất cả truyện.'), ro ? null : h('div', { className: 'bar', style: 'margin-bottom:12px' }, ch, h('button', { disabled: jobs('xem_thu').length > 0, 'data-k': 'prev', onclick: act(() => send({ kind: 'xem_thu', chs: [+ch.value] })) }, 'Dựng thử')), B.xem_thu ? player('ban_xuat/xem_thu.mp4', B.xem_thu) : null))));
  drawPlayer();
}

// ---------- Kiểm tra & đăng ----------
const drawPublish = () => publishPage(B, { redraw: redraw(drawPublish), again: drawPublish, send });

/** Trang → hàm vẽ. refresh() trả về false khi chưa nên vẽ lại (đang gõ, đang xem). */
export const STORY = { hinh: drawPictures, xuat: drawExport, dang: drawPublish };
Object.defineProperty(STORY, 'refresh', { value: async tab => {
  if (!S.p || S.p.kind !== 'truyen') return true;
  if (!quiet()) return false;
  await redraw(STORY[tab])(); return true;
} });
