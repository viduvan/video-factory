// Sửa dự án: đổi tên, xoá dự án và bản xuất; thêm, sửa, đổi chỗ, xoá chương của truyện.
import { S, h, vn, toast, api, act, dialog, stopPlay, cur, loadProject } from './lib.js';

const size = b => b > 1e9 ? `${vn(b / 1e9)} GB` : `${Math.max(1, Math.round(b / 1e6))} MB`;
const field = (t, e, hint) => h('label', { className: 'f' }, h('span', {}, t), e, hint ? h('span', { className: 'small mute hint' }, hint) : null);

// ---------- dự án ----------
export async function renameProject(x) {
  const t = h('input', { value: x.title, maxLength: ['truyen', 'tulieu'].includes(x.kind) ? 120 : 100 }); queueMicrotask(() => t.select());
  return dialog('Đổi tên dự án', field('Tên', t, `Thư mục trên đĩa vẫn là ${x.slug}.`), [['Bỏ qua', null], ['Lưu', async () => { await api(`/p/${encodeURIComponent(x.slug)}/ten`, { ten: t.value }, 'PUT'); toast('Đã đổi tên'); return true; }, 'go']]);
}
export async function deleteProject(x) {
  const url = `/p/${encodeURIComponent(x.slug)}/xoa`, d = await api(url);
  if (d.dang_dung.length) { await dialog(`Chưa xoá được “${d.ten}”`, h('p', {}, `${d.dang_dung.join(', ')} đang lấy hình hoặc nhạc từ thư mục của dự án này. Xoá sẽ làm hỏng phim đó, nên hãy xoá phim đó trước.`), [['Đã hiểu', null, 'go']]); return false; }
  const what = [d.luot ? `${d.luot} lượt thu` : '', d.ban_xuat ? `${d.ban_xuat} bản đã xuất` : '', d.kho ? `${d.kho} mục trong cơ sở dữ liệu` : ''].filter(Boolean), t = h('input', { autocomplete: 'off' });
  return dialog(`Xoá “${d.ten}”?`, h('div', {}, d.chot ? h('div', { className: 'note' }, 'Dự án này đã chốt.') : null,
    h('p', {}, `Xoá hẳn thư mục projects/${x.slug}, gồm lời, hình, nhạc${what.length ? ', ' + what.join(', ') : ''}. Trả lại khoảng ${size(d.byte)}. Không lấy lại được.`),
    h('p', { className: 'small mute' }, 'Giọng nhân bản và tư liệu mà dự án khác cũng dùng thì vẫn còn.'), d.go_ten ? field(`Gõ tên dự án để xác nhận: ${d.ten}`, t) : null),
    [['Giữ lại', null], ['Xoá dự án', async () => { await api(url, { ten: t.value }); stopPlay(); toast(`Đã xoá ${d.ten}`); return true; }, 'danger']]);
}
export async function deleteVersion(v) {
  return dialog(`Xoá bản v${v.n}?`, h('p', {}, `Xoá hẳn “${v.ten}” cùng phụ đề của bản này. Lời, giọng đã thu và các bản khác vẫn còn, bạn xuất lại được.`), [['Giữ lại', null], ['Xoá bản này', async () => { stopPlay(); await api(`${cur()}/ban_xuat/${v.n}`, undefined, 'DELETE'); toast(`Đã xoá bản v${v.n}`); return true; }, 'danger']]);
}

// ---------- chương ----------
const saved = () => { if (S.dirty) throw Error('Hãy bấm “Lưu lời” trước'); };
const change = async body => { const r = await api(cur() + '/chuong', { etag: S.p.etag, ...body }); await loadProject(S.p.slug); return r; };
const names = () => Object.entries(S.p.chapters).map(([c, t]) => [+c, t]);
export const canEdit = () => S.p.kind === 'truyen' && !S.p.locked && !S.p.chi_doc;

/** ch: số chương cần sửa; bỏ trống là thêm chương mới. Trả về số chương, hoặc null. */
export async function chapterDialog(ch = null) {
  saved(); const old = ch == null ? null : await api(`${cur()}/chuong/${ch}`), L = names();
  const ten = h('input', { value: old?.ten || '', maxLength: 120, placeholder: 'Chương 2: Bến sông' }), text = h('textarea', { rows: 14, value: old?.text || '' });
  const file = h('input', { type: 'file', accept: '.txt,.docx', onchange: act(async () => { const f = file.files[0]; if (!f) return; const d = new FormData(); d.append('file', f); text.value = (await api('/convert', d)).text; }) });
  const sau = h('select', {}, h('option', { value: -1 }, 'Cuối truyện'), L.slice(0, -1).map(([c, t]) => h('option', { value: c }, `Sau ${t}`)));
  return dialog(old ? `Sửa ${S.p.chapters[ch]}` : 'Thêm chương', h('div', {},
    field('Tên chương', ten, old ? null : 'Để trống thì máy đánh số tiếp. Dán nhiều chương một lúc cũng được: dòng “Chương 5: …” tự mở chương mới.'),
    old ? null : field('Mở file .txt hoặc .docx', file), field(old ? 'Nội dung' : 'Hoặc dán nội dung', text), old || L.length < 2 ? null : field('Đặt ở', sau),
    old ? h('p', { className: 'small mute' }, 'Chỉ đoạn được sửa mới phải thu lại.') : null),
    [['Bỏ qua', null], [old ? 'Lưu chương' : 'Thêm', async () => { const r = await change({ viec: old ? 'sua' : 'them', ch: ch ?? -1, toi: +sau.value, ten: ten.value, text: text.value }); toast(old ? 'Đã lưu chương' : 'Đã thêm chương'); return r.ch; }, 'go']]);
}
export async function dropChapter(ch) {
  saved(); const L = S.p.lines.filter(x => x.ch === ch), n = L.filter(x => x.wav).length;
  return dialog(`Xoá ${S.p.chapters[ch]}?`, h('p', {}, `Bỏ ${L.length} câu của chương${n ? `, xoá hẳn giọng đã thu của ${n} câu cả trong cơ sở dữ liệu` : ''}. Các bản đã xuất vẫn còn.`), [['Giữ lại', null], ['Xoá chương', async () => { await change({ viec: 'xoa', ch }); toast('Đã xoá chương'); return true; }, 'danger']]);
}
/** Danh sách chương ở bước Truyện, có nút sửa. */
export function chapterList(redraw) {
  const L = names(), ok = canEdit(), run = fn => act(async () => { const r = await fn(); if (r != null && r !== false) redraw(); });
  const move = (c, to) => run(async () => { saved(); await change({ viec: 'doi', ch: c, toi: to }); return true; });
  const b = (t, label, k, fn, off) => h('button', { className: 'quiet', 'aria-label': label, title: label, 'data-k': k, disabled: off, onclick: fn }, t);
  return h('div', {}, h('h2', {}, 'Chương'), h('ol', { className: 'toc' }, L.map(([c, t], i) => h('li', {}, h('span', {}, t), h('span', { className: 'mute small num' }, `${S.p.lines.filter(x => x.ch === c).length} câu`),
    ok ? h('div', { className: 'bar' }, b('Sửa', `Sửa ${t}`, 'cs' + c, run(() => chapterDialog(c))), b('↑', `Đưa ${t} lên`, 'cu' + c, move(c, c - 1), !i), b('↓', `Đưa ${t} xuống`, 'cd' + c, move(c, c + 1), i === L.length - 1), b('Xoá', `Xoá ${t}`, 'cx' + c, run(() => dropChapter(c)))) : null))),
    ok ? h('button', { 'data-k': 'cadd', style: 'margin-bottom:18px', onclick: run(() => chapterDialog()) }, '+ Thêm chương') : null);
}
