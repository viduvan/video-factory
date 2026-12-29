// Phim tư liệu: Hình, Nhạc & chữ, Xuất phim. Mọi thay đổi gửi về phim.json qua PUT …/phim kèm etag.
import { $, S, h, vn, clock, toast, api, act, dialog, stopPlay, drawPlayer, playBtn, cur, media, frame, loadProject, keep, jobs, progress, radio, base, player, quiet } from './lib.js';
import { publishPage, SEE } from './publish.js';

let B = null;
const UI = { ch: null, E: null, T: null, scope: 'all', a: 0, b: 0, name: '', mood: 'history', extra: '' };
export async function loadFilm() {
  const b = await api(cur() + '/phim');
  if (B?.slug !== b.slug) { const L = S.p.lines, c = Object.keys(b.chapters).map(Number); Object.assign(UI, { ch: L.length > 40 ? c[0] : null, E: null, T: null, scope: 'all', a: c[0] ?? 0, b: c[0] ?? 0, name: '', extra: '' }); }
  B = b; if (UI.ch != null && !(UI.ch in B.chapters)) UI.ch = null;
}
const reload = draw => async () => { await loadProject(S.p.slug); if (S.p.kind !== 'tulieu') return; await loadFilm(); draw = FILM[location.hash.split('/')[3]]; if (draw) keep(draw); };      // người dùng có thể đã sang bước khác
let line = Promise.resolve();              // ghi lần lượt: sửa ô này rồi bấm ngay ô khác thì không đè nhau
const patch = (sua, draw) => (line = line.catch(() => {}).then(() => put(sua, draw)));
const put = async (sua, draw) => { try { await api(cur() + '/phim', { etag: B.etag, sua }, 'PUT'); } catch (e) { if (e.status === 409) { S.dirty = false; UI.E = UI.T = null; await reload(draw)(); } throw e; } S.dirty = false; await reload(draw)(); };
const live = (fn, draw) => act(async () => { try { await patch(fn(), draw); } catch (e) { await reload(draw)(); throw e; } });      // ô lưu ngay khi đổi; sai thì trả về giá trị cũ
const send = (draw, body) => api(cur() + '/phim/viec', body).then(async () => { toast('Đã đưa vào hàng đợi'); await S.poll(); });
const chapters = () => Object.entries(B.chapters).map(([c, t]) => [+c, B.phim.chuong[c]?.ten || t]);
const f = (t, e, hint) => h('label', { className: 'f' }, h('span', {}, t), e, hint ? h('span', { className: 'small mute', style: 'font-weight:400;margin-top:4px' }, hint) : null);
const ck = (t, e) => h('label', { className: 'ck' }, e, h('span', {}, t));
const dirty = () => { S.dirty = true; };
const num = (v, p = {}) => h('input', { type: 'number', step: 'any', min: 0, value: v ?? '', oninput: dirty, ...p });
const opt = (L, val) => L.map(([v, t]) => h('option', { value: v, selected: String(v) === String(val ?? '') }, t));
const srcName = k => B.nguon[k]?.ten || k;
const upload = (kind, accept, draw, label) => { const i = h('input', { type: 'file', accept, multiple: true, hidden: true, onchange: act(async () => { try { for (const x of i.files) { toast(`Đang chép ${x.name}…`); const d = new FormData(); d.append('file', x); await api(`${cur()}/phim/file/${kind}`, d); } toast('Đã thêm'); } finally { await reload(draw)(); } }) }); return [i, h('button', { onclick: () => i.click() }, label)]; };
const thumb = (k, giay = 0, cat) => { const n = B.nguon[k]; if (!n || n.loai === 'thieu') return h('div', { className: 'blank small mute' }, 'Thiếu file'); return h('img', { alt: '', loading: 'lazy', src: `/api${cur()}/phim/khung?${new URLSearchParams({ nguon: k, giay, cat: cat || n.cat || '', v: n.canh ? JSON.stringify([n.canh, n.kieu, B.phim.kieu_do_hoa]).length + '-' + B.etag : '' })}` }); };

// ---------- lời đọc, bấm được từng từ ----------
const wordsOf = t => [...t.matchAll(/\S+/g)].map(m => [m.index, m[0]]);
const words = (x, marks, pick) => h('div', { className: 't' }, x.goc ? h('i', { className: 'mute' }, x.t || 'Tiếng gốc của phim') : wordsOf(x.t).map(([p, w]) => [h('button', { className: 'w' + (marks.has(p) ? ' cut' : ''), tabIndex: -1, disabled: B.locked, onclick: () => pick(p) }, w), ' ']));
const chBar = draw => { const n = Object.keys(B.chapters).length; if (n < 2) return null; const s = h('select', { 'aria-label': 'Chương', 'data-k': 'chsel', onchange: () => { UI.ch = s.value === '' ? null : +s.value; s.blur(); draw(); scrollTo(0, 0); } }, opt([['', 'Cả phim'], ...chapters().map(([c, t]) => [c, `${c ? c + '. ' : ''}${t}`])], UI.ch)); return s; };
const shown = () => S.p.lines.filter(x => UI.ch == null || x.ch === UI.ch);
function goto(id, draw) { const x = S.p.lines.find(y => y.id === id); if (!x) return; if (UI.ch != null && x.ch !== UI.ch) UI.ch = x.ch; draw(); const e = document.getElementById('c' + id); e?.scrollIntoView({ block: 'center' }); }
const problems = draw => { const L = B.bad; if (!L.length) return null; const hard = L.filter(x => !x.nhe).length; return h('details', { className: 'note', open: hard > 0 && hard < 6 }, h('summary', {}, hard ? `${hard} chỗ cần sửa${L.length > hard ? `, ${L.length - hard} chỗ nên xem` : ''}` : `${L.length} chỗ nên xem`),
  h('ul', { className: 'bads' }, L.map(x => h('li', {}, x.id && x.id !== 'KET' ? h('button', { className: 'quiet', onclick: () => goto(x.id, draw) }, `Câu ${x.id}`) : null, ' ', x.msg.replace(`Câu ${x.id}: `, ''))))); };
const span = id => B.moc?.O[id] ? h('span', { className: 'num' }, clock(B.moc.O[id][0])) : null;

// ---------- Hình ----------
function drawHinh() {
  const me = drawHinh, ro = B.locked;
  if (!B.co_phim && (B.nhap_duoc || ro)) return frame('hinh', B.nhap_duoc ? h('div', { className: 'panel' }, h('h2', {}, 'Phim này được làm bằng script riêng'), h('p', {}, 'Chuyển sang VF Studio sẽ tạo một dự án mới có đủ lời, giọng, hình, nhạc và chữ. Phim cũ giữ nguyên, không bị ghi vào.'), progress('nhap'),
    (() => { const j = S.jobs.filter(x => x.kind === 'nhap' && x.project === B.slug && x.status === 'xong').at(-1); return j?.res?.slug ? h('p', {}, h('a', { href: `#/p/${encodeURIComponent(j.res.slug)}/hinh` }, `Mở ${j.res.slug}`), h('span', { className: 'mute small' }, ` ${j.msg}`)) : null; })(),
    h('button', { className: 'go', disabled: jobs('nhap').length > 0, 'data-k': 'nhap', onclick: act(() => send(me, { kind: 'nhap' })) }, 'Chuyển sang VF Studio')) : h('div', { className: 'list empty' }, 'Phim này không có dữ liệu hình để xem.'));
  const row = x => {
    const C = B.phim.canh[x.id] || [], P = B.vi_tri.canh[x.id] || [], on = new Set(P.filter(p => p >= 0)), open = (i, p) => act(async () => { if (await leave()) { UI.E = { id: x.id, i, p, c: i == null ? { nguon: lastSource(x.id), giay: [0] } : structuredClone(C[i]) }; keep(me); narrow(); } })();
    return h('div', { className: 'line' + (UI.E?.id === x.id ? ' cur' : ''), id: 'c' + x.id }, h('div', { className: 'm' }, h('span', {}, x.id === 'KET' ? '' : x.id), span(x.id)), h('div', {}, x.id === 'KET' ? h('div', { className: 't' }, h('i', { className: 'mute' }, `Đoạn kết ${vn(B.phim.ket, 0)} giây, không có lời`)) : words(x, on, p => { const i = P.indexOf(p); open(i < 0 ? null : i, p); }),
      x.goc ? h('div', { className: 'bar' }, B.phim.goc[x.id] ? h('span', { className: 'small mute' }, `${srcName(B.phim.goc[x.id].nguon)}, từ ${clock(B.phim.goc[x.id].tu)}, dài ${vn(B.phim.goc[x.id].dai)} giây`) : h('span', { className: 'chip warn' }, 'Chưa chọn đoạn'), ro ? null : h('button', { 'data-k': 'g' + x.id, onclick: act(() => gocDialog(x)) }, B.phim.goc[x.id] ? 'Sửa đoạn' : 'Chọn đoạn tiếng gốc')) :
      h('div', { className: 'cards' }, C.map((c, i) => { const lost = P[i] < 0, d = B.moc ? B.moc.S.filter(s => s[0] === x.id && s[1] === i).reduce((a, s) => a + s[3] - s[2], 0) / B.moc.fps : 0;
        return h('button', { className: 'card' + (UI.E?.id === x.id && UI.E.i === i ? ' on' : '') + (lost ? ' lost' : ''), 'data-k': `s${x.id}/${i}`, onclick: () => open(i, lost ? null : P[i]) }, thumb(c.nguon, c.giay?.[0] || 0, c.cat), h('span', { className: 'cap' }, lost ? `Gắn lại: mất “${c.tu}”` : c.tu ? `“${c.tu}”` : 'Đầu câu'), h('span', { className: 'small mute num' }, [d ? `${vn(d)} giây` : '', c.do_hoa ? `lớp ${c.do_hoa}` : ''].filter(Boolean).join(' · '))); }),
        ro ? null : h('button', { className: 'quiet', 'data-k': 'a' + x.id, onclick: () => open(null, C.length ? null : 0) }, '+ Cảnh'))));
  };
  const rows = shown().map(row); if (B.phim.ket && (UI.ch == null || UI.ch === S.p.lines.at(-1)?.ch)) rows.push(row({ id: 'KET', t: '' }));
  frame('hinh', h('div', {}, progress('tai'), problems(me), h('div', { className: 'bar', style: 'margin-bottom:12px' }, chBar(me), h('span', { className: 'small mute grow' }, ro ? null : 'Bấm vào một từ để đổi hình đúng lúc từ đó được đọc.'), B.moc ? h('span', { className: 'small mute num' }, `${clock(B.moc.T)} · ${Object.values(B.phim.canh).flat().length} cảnh`) : null),
    h('div', { className: 'two film' }, S.p.lines.length ? h('div', { className: 'list' }, rows) : h('div', { className: 'list empty' }, h('p', {}, 'Phim chưa có lời đọc.'), h('a', { href: `#/p/${encodeURIComponent(B.slug)}/loi` }, 'Sang bước Kịch bản')), h('div', { className: 'panel stick', id: 'side' }, UI.E ? sceneForm(UI.E) : sources()))));
  drawPlayer();
}
const leave = async () => !S.dirty || (await dialog('Bỏ thay đổi đang làm?', h('p', {}, 'Phần đang sửa ở khung bên phải chưa được lưu.'), [['Ở lại', null, 'go'], ['Bỏ thay đổi', true]]) && (S.dirty = false, true));
const lastSource = id => { let k = ''; for (const x of S.p.lines) { const C = B.phim.canh[x.id]; if (C?.length) k = C.at(-1).nguon; if (x.id === id) break; } return k || Object.keys(B.nguon)[0] || ''; };
const narrow = () => { if (innerWidth <= 900) $('#side').scrollIntoView({ block: 'start' }); };      // màn hẹp: khung sửa nằm dưới danh sách
const side = (...kids) => $('#side')?.replaceChildren(...kids.flat(9).filter(Boolean));

function sceneForm(E) {
  const me = drawHinh, x = S.p.lines.find(y => y.id === E.id) || { t: '' }, n = B.nguon[E.c.nguon], again = () => side(sceneForm(E)), close = () => { S.dirty = false; UI.E = null; keep(me); };
  if (!Object.keys(B.nguon).length) return [h('h2', {}, 'Chưa có nguồn hình'), h('p', {}, 'Hãy thêm phim, ảnh hoặc đồ hoạ trước.'), h('button', { onclick: close }, 'Thêm nguồn')];
  const W = wordsOf(x.t), where = h('select', { 'data-k': 'where', onchange: () => { E.p = where.value === '' ? null : +where.value; dirty(); } }, opt([...(E.p == null ? [['', 'Chọn từ…']] : []), [0, 'Đầu câu'], ...W.slice(1).map(([p], i) => [p, W.slice(i + 1, i + 5).map(w => w[1]).join(' ')])], E.p));
  const src = h('select', { 'data-k': 'src', onchange: () => { E.c.nguon = src.value; E.c.giay = [0]; delete E.c.cat; delete E.c.san; dirty(); again(); } }, opt(Object.keys(B.nguon).map(k => [k, srcName(k)]), E.c.nguon));
  const vid = n?.loai === 'phim' && n.url ? h('video', { controls: true, muted: true, preload: 'metadata', src: '/media/' + n.url.split('/').map(encodeURIComponent).join('/'), onloadedmetadata: () => { vid.currentTime = E.c.giay[0] || 0; } }) : null;
  const starts = n?.loai === 'phim' ? h('div', { className: 'f' }, h('span', { className: 'lab' }, 'Lấy từ giây'), E.c.giay.map((g, i) => { const e = num(g, { 'aria-label': `Đoạn ${i + 1}, giây bắt đầu`, 'data-k': 'gs' + i, style: 'width:110px', oninput: () => { E.c.giay[i] = +e.value; dirty(); } }); return h('div', { className: 'bar', style: 'margin-bottom:6px' }, e, vid ? h('button', { onclick: () => { E.c.giay[i] = Math.round(vid.currentTime * 100) / 100; dirty(); again(); } }, 'Lấy chỗ đang xem') : null, vid ? h('button', { className: 'quiet', onclick: () => { vid.currentTime = E.c.giay[i]; } }, 'Tới đó') : null, E.c.giay.length > 1 ? h('button', { className: 'quiet', onclick: () => { E.c.giay.splice(i, 1); dirty(); again(); } }, 'Bỏ') : null); }),
    h('button', { className: 'quiet', onclick: () => { E.c.giay.push(vid ? Math.round(vid.currentTime * 100) / 100 : 0); dirty(); again(); } }, '+ Nối thêm một đoạn')) : null;
  const toc = num(E.c.toc ?? 1, { min: .1, max: 4, step: .05, 'data-k': 'toc', oninput: () => { E.c.toc = +toc.value; dirty(); } }), mo = h('input', { type: 'checkbox', checked: !!E.c.mo, 'data-k': 'mo', onchange: () => { E.c.mo = mo.checked; dirty(); } });
  const ghi = h('input', { maxLength: 160, value: E.c.ghi ?? '', placeholder: n?.ghi || 'Theo nguồn', 'data-k': 'ghi', oninput: () => { if (ghi.value) E.c.ghi = ghi.value; else delete E.c.ghi; dirty(); } });
  const lop = B.lop.length ? h('select', { 'data-k': 'lop', onchange: () => { E.c.do_hoa = lop.value; dirty(); } }, opt([['', 'Không'], ...B.lop.map(k => [k, k])], E.c.do_hoa)) : null;
  const save = act(async () => { if (E.p == null) throw Error('Hãy chọn từ bắt đầu cảnh'); const L = [...(B.phim.canh[E.id] || [])], c = { ...E.c, p: E.p }; if (E.i == null) L.push(c); else L[E.i] = c; const keepE = UI.E; UI.E = null; try { await patch({ canh: { [E.id]: L } }, me); } catch (e) { if (e.status !== 409) UI.E = keepE; throw e; } toast('Đã lưu cảnh'); });
  const drop = act(async () => { UI.E = null; await patch({ canh: { [E.id]: B.phim.canh[E.id].filter((_, i) => i !== E.i) } }, me); toast('Đã bỏ cảnh. Hình trước đó sẽ kéo dài'); });
  const ro = B.locked;
  return [h('div', { className: 'bar', style: 'margin-bottom:12px' }, h('h2', { className: 'grow', style: 'margin:0' }, E.i == null ? 'Cảnh mới' : 'Sửa cảnh'), h('button', { className: 'quiet', 'data-k': 'close', onclick: act(async () => { if (await leave()) close(); }) }, 'Đóng')),
    E.id === 'KET' ? null : f('Bắt đầu từ', where), f('Nguồn hình', src), vid || (n ? h('div', { className: 'pic' }, thumb(E.c.nguon, 0, E.c.cat)) : null), starts,
    n?.loai === 'phim' ? h('div', { className: 'half' }, f('Tốc độ', toc), h('div', { style: 'padding-top:30px' }, ck('Làm mờ (nền)', mo))) : null, lop ? f('Lớp chữ riêng của phim', lop) : null, n?.canh ? null : f('Dòng nguồn riêng cho cảnh này', ghi),
    ro ? null : h('div', { className: 'bar end' }, h('button', { className: 'go', 'data-k': 'ssave', onclick: save }, 'Lưu cảnh'), E.i == null ? null : h('button', { className: 'quiet', onclick: drop }, 'Bỏ cảnh này'))].filter(Boolean);
}

function sources() {
  const me = drawHinh, ro = B.locked, used = {}; for (const c of Object.values(B.phim.canh).flat()) used[c.nguon] = (used[c.nguon] || 0) + 1;
  const link = h('input', { placeholder: 'https://www.youtube.com/watch?v=…', 'aria-label': 'Link YouTube', 'data-k': 'yt' });
  return [h('h2', {}, 'Nguồn hình'), ro ? null : [h('div', { className: 'bar', style: 'margin-bottom:10px' }, upload('nguon', 'video/*,image/*', me, '+ Phim, ảnh từ máy'), h('button', { 'data-k': 'gfx', onclick: act(() => graphicDialog()) }, '+ Đồ hoạ')),
    h('div', { className: 'ytadd' }, link, h('button', { 'data-k': 'ytgo', onclick: act(async () => { await send(me, { kind: 'tai', link: link.value }); link.value = ''; link.blur(); }) }, 'Tải')), h('p', { className: 'small mute' }, 'Video tải về vẫn thuộc chủ kênh. Bạn tự bảo đảm quyền dùng; VF Studio chỉ lưu link, kênh và ngày tải để ghi nguồn.')],
    Object.keys(B.nguon).length ? h('div', { className: 'srcs' }, Object.entries(B.nguon).map(([k, n]) => h('button', { className: 'src', 'data-k': 'n' + k, onclick: act(() => n.canh ? graphicDialog(k) : sourceDialog(k)) }, thumb(k, Math.min(5, (n.dai || 0) / 2)), h('span', {}, h('b', {}, srcName(k)), h('span', { className: 'small mute' }, n.canh ? 'Đồ hoạ' : n.ghi || (n.khong_ghi ? 'Không ghi trên hình' : ''), used[k] ? ` · ${used[k]} cảnh` : ' · chưa dùng'), !n.canh && !n.ghi && !n.khong_ghi ? h('span', { className: 'chip bad' }, 'Chưa ghi nguồn') : null, n.loai === 'thieu' ? h('span', { className: 'chip bad' }, 'Thiếu file') : null)))) : h('p', { className: 'mute' }, 'Chưa có nguồn nào.')].flat(9).filter(Boolean);
}

/** Dòng nguồn, khung cắt (kéo chuột trên hình). */
async function sourceDialog(k) {
  const n = B.nguon[k], ro = B.locked, ten = h('input', { value: n.ten || k, maxLength: 80 }), ghi = h('input', { value: n.ghi || '', maxLength: 160, placeholder: 'Ví dụ: Hà Nội, 1983 · tên kênh (YouTube)' }), no = h('input', { type: 'checkbox', checked: !!n.khong_ghi });
  let cat = n.cat ? n.cat.split(':').map(Number) : null; const giay = Math.min(5, (n.dai || 0) / 2), box = h('div', { className: 'cropbox' }), info = h('span', { className: 'small mute num' }), at = h('input', { type: 'range', min: 0, max: n.dai || 1, step: .1, value: giay, 'aria-label': 'Xem khung ở giây', onchange: () => { img.src = src(at.value); } });
  const src = g => `/api${cur()}/phim/khung?${new URLSearchParams({ nguon: k, giay: g, goc: true })}`, img = n.loai === 'thieu' ? null : h('img', { src: src(giay), alt: 'Khung hình của nguồn', ondragstart: e => e.preventDefault() });
  const show = () => { box.hidden = !cat; if (cat) box.style.cssText = `left:${100 * cat[2] / n.w}%;top:${100 * cat[3] / n.h}%;width:${100 * cat[0] / n.w}%;height:${100 * cat[1] / n.h}%`; info.textContent = cat ? `Giữ ${cat[0]}×${cat[1]} trong ${n.w}×${n.h}` : 'Dùng cả khung hình. Kéo trên hình để cắt bỏ mép hoặc logo.'; };
  const wrap = img ? h('div', { className: 'crop' }, img, box) : null;
  if (wrap && !ro) wrap.onpointerdown = ev => { const r = wrap.getBoundingClientRect(), X = v => Math.round(Math.max(0, Math.min(1, (v - r.left) / r.width)) * n.w), Y = v => Math.round(Math.max(0, Math.min(1, (v - r.top) / r.height)) * n.h), a = [X(ev.clientX), Y(ev.clientY)]; wrap.setPointerCapture(ev.pointerId);
    wrap.onpointermove = e => { const w = Math.floor(Math.abs(X(e.clientX) - a[0]) / 2) * 2, hh = Math.min(n.h, Math.floor(w * 9 / 32) * 2); if (w < 64) return; const x = X(e.clientX) < a[0] ? a[0] - w : a[0], y = Y(e.clientY) < a[1] ? Math.max(0, a[1] - hh) : Math.min(a[1], n.h - hh); cat = [w, hh, x, y]; show(); }; wrap.onpointerup = () => { wrap.onpointermove = null; }; };
  if (img) show();
  let done = false; const pickNew = h('input', { type: 'file', accept: 'video/*,image/*', hidden: true, onchange: act(async () => {
    const x = pickNew.files[0]; if (!x) return; toast(`Đang chép ${x.name}…`); const d = new FormData(); d.append('file', x); const r = await api(`${cur()}/phim/nguon/${encodeURIComponent(k)}/file`, d);
    done = true; pickNew.closest('dialog').close(); await reload(drawHinh)(); toast(r.bo_cat ? 'Đã đổi file. Hình mới có cỡ khác nên khung cắt cũ đã bỏ, hãy cắt lại' : 'Đã đổi file. Hãy xem lại các cảnh dùng nguồn này');
  }) }), change = ro ? null : [pickNew, h('button', { 'data-k': 'thay', onclick: () => pickNew.click() }, n.loai === 'thieu' ? 'Chọn lại file' : 'Đổi file khác')];
  const yt = n.yt, ok = await dialog(srcName(k), h('div', {}, wrap, n.loai === 'phim' ? at : null, img ? h('div', { className: 'bar', style: 'margin:6px 0 14px' }, info, ro ? null : h('button', { className: 'quiet', onclick: () => { cat = null; show(); } }, 'Lấy cả khung')) : h('div', { className: 'note' }, `Không tìm thấy file ${n.file}. Đưa file về chỗ cũ, hoặc chọn lại file ở đây.`), change ? h('div', { className: 'bar', style: 'margin:0 0 14px' }, change, h('span', { className: 'small mute' }, 'Các cảnh đã gắn được giữ nguyên.')) : null,
    f('Tên gọi', ten), f('Dòng nguồn hiện góc trái dưới', ghi), ck('Không ghi trên hình (hình của tôi hoặc không cần ghi)', no), yt ? h('p', { className: 'small mute' }, `Kênh ${yt.kenh}${yt.ngay_dang ? `, đăng ${yt.ngay_dang}` : ''}, tải ${yt.ngay_tai}. `, h('a', { href: yt.link, target: '_blank', rel: 'noreferrer' }, 'Mở trên YouTube')) : null),
    ro ? [['Đóng', null]] : [['Bỏ qua', null], ['Lưu', async () => { if (!ghi.value.trim() && !no.checked) throw Error('Hãy nhập dòng nguồn, hoặc chọn “Không ghi trên hình”'); return { ten: ten.value, ghi: ghi.value, khong_ghi: no.checked, ...(img ? { cat: cat ? cat.join(':') : '' } : {}) }; }, 'go']]);
  if (ok && !done) { await patch({ nguon: { [k]: ok } }, drawHinh); toast('Đã lưu nguồn'); }
}

// Mỗi mẫu: tên, các ô chữ, danh sách [khoá, nhãn, cột]
const KW = 'cụm từ trong lời để hiện đúng lúc';
const MAU = {
  title: ['Con số hoặc tựa lớn', { title: 'Chữ lớn, ví dụ: 774%', subtitle: 'Dòng dưới', kicker: 'Dòng nhỏ phía trên' }], quote: ['Trích dẫn', { quote: 'Câu trích', by: 'Của ai, ở đâu' }],
  compare: ['So sánh hai bên', { heading: 'Tiêu đề', kicker: 'Dòng nhỏ phía trên' }], timeline: ['Mốc thời gian nối tiếp', { heading: 'Tiêu đề', kicker: 'Dòng nhỏ phía trên' }, ['steps', 'Các mốc (2–5)', ['title', 'desc', 'kw'], '1966 | Nghị quyết 68 | Tháng 9']],
  dateline: ['Một năm, một sự kiện', { year: 'Năm', date: 'Ngày tháng', place: 'Nơi', headline: 'Sự kiện', kicker: 'Dòng nhỏ phía trên' }], cards: ['Các ý ngang hàng', { heading: 'Tiêu đề', kicker: 'Dòng nhỏ phía trên' }, ['items', 'Các ý (3–5)', ['label', 'icon', 'kw'], 'Lấy dân làm gốc | team | dân']],
  map: ['Bản đồ', { heading: 'Tiêu đề', kicker: 'Dòng nhỏ phía trên', note: 'Ghi chú (mặc định: Sơ đồ minh hoạ)' }, ['pins', 'Địa điểm', ['name', 'label', 'lat', 'lon', 'kw'], 'Vĩnh Yên | Vĩnh Phúc | 21,31 | 105,6 | Vĩnh Phúc']], document: ['Trang văn bản', { title: 'Tên văn bản', kicker: 'Cơ quan', source: 'Nguồn' }, ['lines', 'Từng dòng', ['text', 'kw'], 'Giao ruộng cho hộ | hộ']] };
const COT = { title: 'tên', desc: 'mô tả', label: 'chữ', icon: 'hình (book, flag, team…)', kw: KW, name: 'nơi', lat: 'vĩ độ', lon: 'kinh độ', text: 'nội dung' };
const plain = s => String(s ?? '').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');
async function graphicDialog(k) {
  const old = k ? B.nguon[k] : null, ro = B.locked, G = { type: old?.canh.type || 'title', d: old?.canh.data || {} }, ten = h('input', { value: old ? srcName(k) : '', maxLength: 80, placeholder: 'Để bạn dễ tìm lại' }), body = h('div'); let get = null;
  const kieu = h('select', {}, opt([['', 'Theo cả phim'], ...Object.entries(B.styles)], old?.kieu)), type = h('select', { disabled: !!old, onchange: () => { G.type = type.value; form(); } }, opt(Object.entries(MAU).map(([v, m]) => [v, m[0]]), G.type));
  function form() {
    const [, texts, list] = MAU[G.type], I = Object.fromEntries(Object.entries(texts).map(([n, t]) => [n, h('input', { value: plain(G.d[n]), maxLength: 200, 'aria-label': t })])); let L = null, two = null;
    if (list) L = h('textarea', { rows: 5, placeholder: list[3], value: (G.d[list[0]] || []).map(r => list[2].map(c => plain(r[c])).join(' | ').replace(/( \| )+$/, '')).join('\n') });
    if (G.type === 'compare') two = ['left', 'right'].map(s => ({ s, t: h('input', { value: plain(G.d[s]?.title), maxLength: 80 }), p: h('textarea', { rows: 4, value: (G.d[s]?.points || []).map(plain).join('\n') }), kw: h('input', { value: G.d[s]?.kw || '', placeholder: KW }) }));
    body.replaceChildren(...Object.entries(texts).map(([n, t]) => f(t, I[n])), ...(L ? [f(list[1], L, `Mỗi dòng một mục, các phần cách nhau dấu |: ${list[2].map(c => COT[c]).join(' | ')}`)] : []), ...(two ? [h('div', { className: 'half' }, two.map((x, i) => h('div', {}, f(i ? 'Bên phải' : 'Bên trái', x.t), f('Các ý, mỗi dòng một ý', x.p), f('Hiện khi đọc tới', x.kw))))] : []));
    get = () => ({ type: G.type, data: { ...Object.fromEntries(Object.entries(I).map(([n, e]) => [n, e.value])), ...(L ? { [list[0]]: L.value.split('\n').filter(s => s.trim()).map(s => Object.fromEntries(s.split('|').map((v, i) => [list[2][i], v.trim()]).filter(([c]) => c))) } : {}), ...(two ? Object.fromEntries(two.map(x => [x.s, { title: x.t.value, points: x.p.value.split('\n'), kw: x.kw.value }])) : {}) } });
  }
  form();
  const ok = await dialog(old ? 'Sửa đồ hoạ' : 'Đồ hoạ mới', h('div', {}, old ? h('div', { className: 'pic' }, thumb(k)) : null, f('Mẫu', type), body, f('Phong cách', kieu), f('Tên gọi', ten), h('p', { className: 'small mute' }, 'Chỉ đưa số liệu, tên, ngày có nguồn. Đồ hoạ dài đúng bằng cảnh bạn gắn.')),
    ro ? [['Đóng', null]] : [['Bỏ qua', null], ['Lưu', async () => { const name = ten.value.trim() || MAU[G.type][0]; if (old) await patch({ nguon: { [k]: { ten: name, canh: get(), kieu: kieu.value } } }, drawHinh); else { await api(cur() + '/phim/do_hoa', { ten: name, canh: get(), kieu: kieu.value }); await reload(drawHinh)(); } return true; }, 'go']]);
  if (ok) toast('Đã lưu đồ hoạ. Ảnh xem thử hiện sau vài giây');
}

async function gocDialog(x) {
  const g = B.phim.goc[x.id] || {}, L = Object.entries(B.nguon).filter(([, n]) => n.loai === 'phim' || g.nguon); if (!L.length) throw Error('Hãy thêm phim có tiếng ở khung Nguồn hình trước');
  const src = h('select', { onchange: () => set() }, opt(L.map(([k]) => [k, srcName(k)]), g.nguon)), vid = h('video', { controls: true, preload: 'metadata' }), a = num(g.tu ?? 0), d = num(g.dai ?? 5, { min: .5 }), sub = h('textarea', { rows: 4, value: (g.phu_de || []).map(([p, q, t]) => `${p} - ${q} | ${t}`).join('\n'), placeholder: '0 - 2,5 | Hỡi đồng bào cả nước' });
  const set = () => { const n = B.nguon[src.value]; if (n?.url) { vid.hidden = false; vid.src = '/media/' + n.url.split('/').map(encodeURIComponent).join('/'); vid.onloadedmetadata = () => { vid.currentTime = +a.value || 0; }; } else vid.hidden = true; }; set();
  const mark = (e, fn) => h('button', { onclick: () => { e.value = Math.round(fn() * 100) / 100; } }, 'Lấy chỗ đang xem'), n = v => +String(v).trim().replace(',', '.');
  const ok = await dialog('Đoạn tiếng gốc', h('div', {}, f('Phim', src), vid, h('div', { className: 'half', style: 'margin-top:12px' }, h('div', {}, f('Từ giây', a), mark(a, () => vid.currentTime)), h('div', {}, f('Dài (giây)', d), mark(d, () => Math.max(.5, vid.currentTime - a.value)))), h('div', { style: 'height:12px' }), f('Phụ đề của đoạn này', sub, 'Mỗi dòng: từ giây - tới giây | chữ. Giây tính từ đầu đoạn.')),
    [['Bỏ qua', null], ['Lưu', () => { const P = sub.value.split('\n').filter(s => s.trim()).map(s => { const m = s.match(/^\s*([\d.,]+)\s*[-–]\s*([\d.,]+)\s*\|\s*(.+)$/); if (!m) throw Error(`Dòng “${s}” cần có dạng: 0 - 2,5 | chữ`); return [n(m[1]), n(m[2]), m[3]]; }); return { nguon: src.value, tu: +a.value, dai: +d.value, phu_de: P }; }, 'go']]);
  S.dirty = false; if (ok) { await patch({ goc: { [x.id]: ok } }, drawHinh); toast('Đã lưu đoạn tiếng gốc'); }
}

// ---------- Nhạc & chữ ----------
const LOAI = { moc: ['Mốc ngày', x => x.ngay], chu_lon: ['Chữ lớn', x => x.to], chu: ['Chữ trên cảnh', x => x.chu], hieu_ung: ['Tiếng động', x => base(x.file)] };
function drawChu() {
  const me = drawChu, ro = B.locked;
  const row = x => {
    const T = Object.keys(LOAI).flatMap(k => B.phim[k].map((y, i) => ({ k, i, y, p: B.vi_tri[k][i] })).filter(z => z.y.cau === x.id)), open = (k, i, p, y) => act(async () => { if (await leave()) { UI.T = { cau: x.id, k, i, p, y: structuredClone(y) }; keep(me); narrow(); } })();
    return h('div', { className: 'line' + (UI.T?.cau === x.id ? ' cur' : ''), id: 'c' + x.id }, h('div', { className: 'm' }, h('span', {}, x.id), span(x.id)), h('div', {}, words(x, new Set(T.map(z => z.p)), p => { const z = T.find(y => y.p === p); z ? open(z.k, z.i, z.p, z.y) : open(UI.T?.i == null && UI.T ? UI.T.k : 'moc', null, p, {}); }),
      T.length ? h('div', { className: 'bar', style: 'gap:6px' }, T.map(z => h('button', { className: 'tag' + (z.p < 0 ? ' lost' : ''), 'data-k': `t${z.k}${z.i}`, onclick: () => open(z.k, z.i, z.p < 0 ? null : z.p, z.y) }, h('span', { className: 'mute' }, LOAI[z.k][0]), ' ', LOAI[z.k][1](z.y), z.p < 0 ? ' (gắn lại)' : ''))) : null));
  };
  frame('chu', h('div', {}, progress('nhac'), problems(me), h('div', { className: 'bar', style: 'margin-bottom:12px' }, chBar(me), h('span', { className: 'small mute' }, ro ? null : 'Bấm vào một từ để hiện ngày, chữ hoặc tiếng động đúng lúc từ đó được đọc.')),
    h('div', { className: 'two film' }, h('div', { className: 'list' }, shown().map(row)), h('div', { className: 'panel stick', id: 'side' }, UI.T ? textForm(UI.T) : musicPanel()))));
  drawPlayer();
}
function textForm(T) {
  const me = drawChu, x = S.p.lines.find(y => y.id === T.cau) || { t: '' }, y = T.y, W = wordsOf(x.t), again = () => side(textForm(T)), phrase = i => W.slice(i, i + 4).map(w => w[1]).join(' '), ro = B.locked;
  const inp = (k, t, max, p = {}) => { const e = h('input', { value: y[k] ?? '', maxLength: max, 'data-k': 'x' + k, oninput: () => { y[k] = e.value; dirty(); }, ...p }); return f(t, e); }, n = (k, t, def, p = {}) => { const e = num(y[k] ?? def, { 'data-k': 'x' + k, oninput: () => { y[k] = e.value === '' ? def : +e.value; dirty(); }, ...p }); return f(t, e); };
  const where = h('select', { onchange: () => { T.p = where.value === '' ? null : +where.value; dirty(); } }, opt([...(T.p == null ? [['', 'Chọn từ…']] : []), ...W.map(([p], i) => [p, phrase(i)])], T.p));
  const isNum = typeof y.het === 'number', het = h('select', { onchange: () => { delete y.het; delete y.het_p; if (het.value !== '') y.het_p = +het.value; dirty(); } }, opt([['', isNum ? `Sau ${vn(y.het)} giây` : y.het ? `Trước “${y.het}”` : 'Hết câu'], ...W.filter(([p]) => p > (T.p ?? 0)).map(([p]) => [p, 'Trước “' + phrase(W.findIndex(w => w[0] === p)) + '”'])], ''));
  const file = h('select', { onchange: () => { y.file = file.value; dirty(); } }, opt([['', 'Chọn file…'], ...B.tieng_co.map(z => [z, base(z)])], y.file));
  const forms = { moc: () => [inp('ngay', 'Ngày, ví dụ 10.09.1966', 30), inp('dia', 'Nơi', 60), inp('chu', 'Chú thích', 60), f('Giữ tới', het)], chu_lon: () => [inp('to', 'Chữ lớn', 40), inp('nho', 'Dòng nhỏ bên dưới', 60)], chu: () => [inp('chu', 'Chữ', 80), h('div', { className: 'half' }, n('co', 'Cỡ chữ', 110), n('y', 'Cách đỉnh (0–1080)', 920)), f('Giữ tới', het)], hieu_ung: () => [f('File tiếng', file), ro ? null : h('div', { className: 'bar', style: 'margin-bottom:14px' }, upload('tieng_dong', 'audio/*', me, '+ Thêm file')), h('div', { className: 'half' }, n('db', 'To, nhỏ (dB)', 0, { min: -40, max: 12 }), n('lech', 'Lệch (giây)', 0, { min: -10, max: 10 }))] };
  const list = (sec, fn) => { const L = [...B.phim[sec]]; fn(L); return { [sec]: L }; }, done = async (sua, msg) => { const t = UI.T; UI.T = null; try { await patch(sua, me); } catch (e) { if (e.status !== 409) UI.T = t; throw e; } toast(msg); };
  return [h('div', { className: 'bar', style: 'margin-bottom:12px' }, h('h2', { className: 'grow', style: 'margin:0' }, T.i == null ? 'Thêm vào câu này' : LOAI[T.k][0]), h('button', { className: 'quiet', 'data-k': 'close', onclick: act(async () => { if (await leave()) { UI.T = null; keep(me); } }) }, 'Đóng')),
    T.i == null ? h('div', { style: 'margin-bottom:14px' }, radio('loai', Object.entries(LOAI).map(([k, v]) => [k, v[0]]), T.k, k => { T.k = k; again(); })) : null, f('Hiện khi đọc tới', where), forms[T.k](),
    ro ? null : h('div', { className: 'bar end' }, h('button', { className: 'go', 'data-k': 'tsave', onclick: act(async () => { if (T.p == null) throw Error('Hãy chọn từ để đặt chữ'); const it = { ...y, cau: T.cau, p: T.p }; await done(list(T.k, L => { if (T.i == null) L.push(it); else L[T.i] = it; }), 'Đã lưu'); }) }, 'Lưu'), T.i == null ? null : h('button', { className: 'quiet', onclick: act(() => done(list(T.k, L => L.splice(T.i, 1)), 'Đã bỏ')) }, 'Bỏ mục này'))].flat(9).filter(Boolean);
}
function musicPanel() {
  const me = drawChu, ro = B.locked, P = B.phim;
  const one = ([c, t]) => {
    const k = P.chuong[c], m = P.nhac[c], ten = h('input', { value: k?.ten || t, maxLength: 80, disabled: ro, 'aria-label': `Tên chương ${c}`, 'data-k': 'ct' + c, onchange: live(() => ({ chuong: { [c]: { ten: ten.value } } }), me) });
    const show = h('select', { disabled: ro, 'aria-label': 'Thẻ chương', 'data-k': 'cs' + c, onchange: live(() => ({ chuong: { [c]: { ten: ten.value, hien: show.value !== '', phai: show.value === 'p' } } }), me) }, opt([['', 'Không hiện thẻ'], ['t', 'Thẻ góc trái trên'], ['p', 'Thẻ góc phải dưới']], !k || k.hien === false ? '' : k.phai ? 'p' : 't'));
    const nh = h('select', { disabled: ro, 'aria-label': 'Nhạc', 'data-k': 'cn' + c, onchange: live(() => ({ nhac: { [c]: nh.value ? { file: nh.value, tu: 0 } : null } }), me) }, opt([['', 'Nhạc chạy tiếp từ chương trước'], ...B.nhac_co.map(x => [x, base(x)])], m?.file));
    const tu = m ? num(m.tu || 0, { disabled: ro, oninput: null, 'aria-label': 'Lấy nhạc từ giây', title: 'Lấy nhạc từ giây', 'data-k': 'cu' + c, style: 'width:80px', onchange: live(() => ({ nhac: { [c]: { file: m.file, tu: +tu.value } } }), me) }) : null;
    return h('div', { className: 'chap' }, ten, show, h('div', { className: 'bar', style: 'flex-wrap:nowrap' }, m ? playBtn(media(m.file), m.file, base(m.file)) : null, nh, tu));
  };
  const slide = (k, t, hint) => { const o = h('output', { className: 'num' }, `${P.am[k]} dB`), i = h('input', { type: 'range', min: -40, max: 0, step: 1, value: P.am[k], disabled: ro, 'data-k': 'am' + k, oninput: () => { o.textContent = `${i.value} dB`; }, onchange: live(() => ({ am: { [k]: +i.value } }), me) }); return h('label', { className: 'f' }, h('span', {}, t, ' ', o), i, h('span', { className: 'small mute', style: 'font-weight:400' }, hint)); };
  const logo = h('input', { type: 'checkbox', checked: P.logo, disabled: ro, 'data-k': 'logo', onchange: live(() => ({ logo: logo.checked }), me) }), ket = num(P.ket, { disabled: ro, oninput: null, 'data-k': 'ket', onchange: live(() => ({ ket: +ket.value }), me) }), kieu = h('select', { disabled: ro, 'data-k': 'kieu', onchange: live(() => ({ kieu_do_hoa: kieu.value }), me) }, opt(Object.entries(B.styles), P.kieu_do_hoa));
  const mood = h('select', { 'data-k': 'mood', onchange: () => { UI.mood = mood.value; } }, opt(Object.entries(B.moods), UI.mood)), extra = h('input', { value: UI.extra, maxLength: 200, 'data-k': 'extra', placeholder: 'slow strings, bamboo flute', oninput: () => { UI.extra = extra.value; } });
  return [h('h2', {}, 'Chương và nhạc'), chapters().map(one), ro ? null : h('div', { className: 'bar', style: 'margin:12px 0 18px' }, upload('nhac', 'audio/*', me, '+ Thêm nhạc từ máy')), slide('nhac', 'Mức nhạc', 'Càng thấp nhạc càng nhỏ.'), slide('ha', 'Hạ thêm khi có giọng', 'Nghe thử ở bước Xuất phim.'),
    h('h2', { style: 'margin-top:20px' }, 'Chung cả phim'), ck('Logo kênh góc phải dưới', logo), f('Đoạn kết sau câu cuối (giây)', ket, 'Gắn hình cho đoạn này ở bước Hình.'), f('Phong cách đồ hoạ', kieu), h('p', { className: 'small mute' }, 'Phụ đề được tạo từ lời đọc, nằm riêng trong file .srt và trong video để bật tắt.'),
    ro ? null : h('details', {}, h('summary', {}, 'Tạo nhạc bằng Stable Audio'), h('div', { style: 'height:12px' }), f('Không khí', mood), f('Thêm mô tả (tiếng Anh, không bắt buộc)', extra), h('button', { disabled: jobs('nhac').length > 0, 'data-k': 'compose', onclick: act(() => send(me, { kind: 'nhac', mood: mood.value, extra: extra.value })) }, 'Tạo một bản 2 phút'))].flat(9).filter(Boolean);
}

// ---------- Xuất phim ----------
function drawXuat() {
  const me = drawXuat, all = chapters(), ro = B.locked, hard = B.bad.filter(x => x.nang), soft = B.bad.length - hard.length, pick = UI.scope === 'all' ? null : all.map(([c]) => c).filter(c => c >= Math.min(UI.a, UI.b) && c <= Math.max(UI.a, UI.b));
  const to = (id, t) => h('a', { href: `#/p/${encodeURIComponent(B.slug)}/${id}` }, t), todo = S.p.lines.filter(x => ['chua', 'cu', 'giong'].includes(x.tt)).length;
  const why = !S.p.lines.length ? ['Phim chưa có lời đọc. ', to('loi', 'Sang bước Kịch bản')] : todo ? [`Còn ${todo} câu chưa thu hoặc cần thu lại. `, to('thu', 'Sang bước Giọng')] : !B.moc || !B.moc.S.length ? [`${B.bad[0]?.msg || 'Phim chưa có hình nào'}. `, to('hinh', 'Sang bước Hình')] : hard.length ? [`${hard[0].msg}. `, to('hinh', 'Sang bước Hình')] : null;
  const sel = k => { const s = h('select', { 'data-k': 'c' + k, 'aria-label': k === 'a' ? 'Từ chương' : 'Tới chương', onchange: () => { UI[k] = +s.value; keep(me); } }, opt(all.map(([c, t]) => [c, `${c ? c + '. ' : ''}${t}`]), UI[k])); return s; };
  const name = h('input', { value: UI.name, maxLength: 80, placeholder: B.title, 'data-k': 'name', oninput: () => { UI.name = name.value; } }), len = pick && B.moc ? S.p.lines.filter(x => pick.includes(x.ch)).reduce((a, x) => a + (B.moc.O[x.id] ? B.moc.O[x.id][1] - B.moc.O[x.id][0] : 0), 0) : B.moc?.T;
  frame('xuat', h('div', {}, progress('xem_thu', 'xuat'), h('div', { className: 'two' }, h('div', {}, ro ? h('div', { className: 'note' }, 'Phim đã chốt. Muốn làm tiếp, tạo bản sao ở bước Kiểm tra & chốt.') : h('div', { className: 'panel' },
      radio('scope', [['all', 'Cả phim'], ['pick', 'Vài chương']], UI.scope, v => { UI.scope = v; keep(me); }), pick ? h('div', { className: 'bar', style: 'margin-top:14px' }, 'Từ', sel('a'), 'tới', sel('b')) : null, len ? h('p', { className: 'small mute num', style: 'margin:12px 0' }, `Dài ${clock(len)}`) : h('div', { style: 'height:14px' }),
      f('Tên bản xuất', name), why ? h('p', { className: 'small', style: 'color:var(--warn)' }, why) : soft ? h('p', { className: 'small', style: 'color:var(--warn)' }, `Còn ${soft} chỗ nên xem lại. `, to('hinh', 'Xem ở bước Hình')) : null,
      h('div', { className: 'bar' }, h('button', { 'data-k': 'prev', disabled: !!why || jobs('xem_thu').length > 0, onclick: act(() => send(me, { kind: 'xem_thu', chs: pick })) }, 'Xem thử 540p'), h('button', { className: 'go', 'data-k': 'export', disabled: !!why, onclick: act(() => send(me, { kind: 'xuat', chs: pick, name: UI.name })) }, 'Xuất bản đầy đủ')), h('p', { className: 'small mute', style: 'margin-top:10px' }, 'Lần đầu phải cắt mọi cảnh nên lâu. Lần sau chỉ làm lại cảnh đã đổi.')),
    h('h2', { style: 'margin-top:26px' }, 'Các bản đã xuất'), B.versions.length ? h('div', { className: 'list' }, B.versions.map(v => { const bad = v.do.filter(x => !x.ok).length; return h('div', { className: 'ver' }, h('b', { className: 'num' }, 'v' + v.n), h('div', {}, h('div', {}, v.ten, ' ', B.chot?.n === v.n ? h('span', { className: 'chip ok' }, 'Bản chốt') : v.ca_phim ? null : h('span', { className: 'chip' }, 'Vài chương')), h('div', { className: 'small mute num' }, `${clock(v.giay)} · ${v.luc}`)), h('span', { className: 'chip ' + (bad ? 'bad' : 'ok') }, bad ? `${bad} mục chưa đạt` : 'Đạt'), h('a', { href: `#/p/${encodeURIComponent(B.slug)}/dang`, onclick: () => { Object.assign(SEE, { slug: B.slug, n: v.n }); } }, 'Kiểm tra')); })) : h('div', { className: 'list empty' }, 'Chưa xuất bản nào.')),
    h('div', { className: 'panel' }, h('h2', {}, 'Bản xem thử'), B.xem_thu ? player('ban_xuat/xem_thu.mp4', B.xem_thu) : h('p', { className: 'mute' }, 'Chưa có. Chọn một chương rồi bấm “Xem thử 540p”.')))));
  drawPlayer();
}
const drawDang = () => publishPage(B, { redraw: reload(drawDang), again: drawDang, send: b => send(drawDang, b) });

export const FILM = { hinh: drawHinh, chu: drawChu, xuat: drawXuat, dang: drawDang };
Object.defineProperty(FILM, 'refresh', { value: async tab => { if (!S.p || S.p.kind !== 'tulieu') return true; if (!quiet()) return false; await reload(FILM[tab])(); return true; } });
