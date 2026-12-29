// Kho tư liệu: tìm, xem, nghe, đưa vào phim khác. Máy chủ: vf/ui/kho_api.py.
import { main, h, vn, clock, toast, api, act, dialog, drawPlayer, playBtn, stopPlay } from './lib.js';

const Q = { nhom: 'phim', tim: '', du_an: '', bo: 0 }, NHOM = { phim: 'Bản phim', canh: 'Cảnh & đồ hoạ', anh: 'Ảnh', nhac: 'Nhạc', giong: 'Giọng' };
const size = b => b >= 1e9 ? `${vn(b / 1e9)} GB` : b >= 1e6 ? `${vn(b / 1e6, 0)} MB` : `${vn(b / 1e3, 0)} KB`;
const file = x => '/media/' + x.tep.split('/').map(encodeURIComponent).join('/');
export async function pageStore(live = () => true) {
  const R = await api('/kho?' + new URLSearchParams(Q)); if (!live()) return; document.title = 'Kho tư liệu · VF Studio';
  const again = () => pageStore(live), set = o => act(async () => { Object.assign(Q, { bo: 0 }, o); await again(); });
  const find = h('input', { type: 'search', value: Q.tim, placeholder: 'Tìm trong lời, mô tả, tên nguồn (không cần dấu)', 'aria-label': 'Tìm tư liệu', 'data-k': 'tim' });
  const use = async x => {
    const story = x.loai !== 'canh' && x.loai !== 'do_hoa', L = (await api('/projects')).filter(p => !p.locked && (p.kind === 'tulieu' || p.kind === 'truyen')); if (!L.length) throw Error('Chưa có phim tư liệu hoặc truyện nào đang mở để thêm vào');
    const s = h('select', {}, L.map(p => h('option', { value: p.slug }, p.title)));
    if (await dialog('Đưa vào phim khác', h('div', {}, h('label', { className: 'f' }, h('span', {}, 'Phim hoặc truyện'), s), h('p', { className: 'small mute' }, x.loai === 'music' ? 'Bản nhạc sẽ nằm trong danh sách nhạc của phim.' : story ? 'Ảnh sẽ nằm trong danh sách nguồn hình (phim tư liệu) hoặc nền (truyện).' : 'Cảnh sẽ nằm trong danh sách nguồn hình. Hãy ghi lại dòng nguồn của cảnh đó.')), [['Bỏ qua', null], ['Đưa vào', async () => { await api(`/kho/${x.id}/dung`, { slug: s.value }); return true; }, 'go']])) toast('Đã đưa vào phim');
  };
  const view = x => { stopPlay(); return dialog(x.mo_ta || 'Cảnh', h('video', { src: file(x), controls: true, autoplay: true }), [['Đóng', null]]); };
  const seen = x => x.mat ? h('div', { className: 'blank small mute' }, 'File đã bị xoá') : x.loai === 'img' ? h('img', { src: file(x), alt: '', loading: 'lazy' }) : h('button', { className: 'pic', 'aria-label': 'Xem: ' + (x.mo_ta || 'cảnh'), onclick: () => view(x) }, h('video', { src: file(x) + '#t=' + (x.giay ? Math.min(12, x.giay * 0.3).toFixed(1) : 1), preload: 'metadata', muted: true, tabIndex: -1 }));
  const meta = x => [x.giay ? clock(x.giay) : null, size(x.byte), x.luc.slice(0, 16), x.tt.may, x.tt.diem != null ? `khớp ${vn(x.tt.diem, 2)}` : null, x.tt.n ? `v${x.tt.n}` : null].filter(Boolean).join(' · ');
  const info = x => h('div', {}, h('div', { className: 'say' }, x.mo_ta || h('span', { className: 'mute' }, 'Chưa có mô tả')), h('div', { className: 'small mute num' }, meta(x)), h('div', { className: 'small mute' }, 'Dùng trong: ', x.du_an.map((p, i) => [i ? ', ' : '', h('a', { href: `#/p/${encodeURIComponent(p)}` }, p)])), x.dung_lai ? h('button', { 'data-k': 'u' + x.id, style: 'margin-top:8px', onclick: act(() => use(x)) }, 'Đưa vào phim khác') : null);
  const sound = ['giong', 'nhac'].includes(Q.nhom), more = Q.bo + 60 < R.tong_so;
  main.replaceChildren(h('h1', {}, 'Kho tư liệu'), h('p', { className: 'mute', style: 'margin-top:6px' }, 'Mọi giọng, nhạc, ảnh, cảnh và bản phim máy đã tạo. Phim nào cần thứ đã có thì máy lấy ở đây, không tạo lại.'),
    h('div', { className: 'seg', role: 'group', 'aria-label': 'Loại tư liệu' }, Object.entries(NHOM).map(([k, t]) => h('button', { className: Q.nhom === k ? 'on' : '', 'aria-pressed': String(Q.nhom === k), 'data-k': 'n' + k, onclick: set({ nhom: k }) }, t, ' ', h('span', { className: 'small mute num' }, R.nhom[k].n)))),
    h('form', { className: 'bar find', onsubmit: e => { e.preventDefault(); set({ tim: find.value })(); } }, find, h('select', { 'aria-label': 'Phim', 'data-k': 'da', onchange: e => set({ du_an: e.target.value })() }, h('option', { value: '' }, 'Mọi phim'), R.du_an.map(p => h('option', { value: p, selected: p === Q.du_an }, p))), h('button', {}, 'Tìm')),
    R.muc.length ? h('div', { className: 'list' }, R.muc.map(x => h('div', { className: sound ? 'voice' : 'scene' }, sound ? x.mat ? h('span') : playBtn(file(x), 'kho' + x.id, x.mo_ta || x.tep) : seen(x), info(x)))) : h('div', { className: 'list empty' }, Q.tim || Q.du_an ? 'Không tìm thấy tư liệu nào.' : 'Chưa có tư liệu loại này.'),
    h('div', { className: 'bar', style: 'margin:14px 0 26px' }, Q.bo ? h('button', { onclick: act(async () => { Q.bo = Math.max(0, Q.bo - 60); await again(); scrollTo(0, 0); }) }, 'Mới hơn') : null, more ? h('button', { onclick: act(async () => { Q.bo += 60; await again(); scrollTo(0, 0); }) }, 'Cũ hơn') : null, h('span', { className: 'small mute num' }, R.tong_so ? `${Q.bo + 1}–${Math.min(Q.bo + 60, R.tong_so)} trong ${R.tong_so}` : '')),
    h('h2', {}, 'Dung lượng'), h('p', { className: 'small' }, Object.entries(NHOM).map(([k, t]) => `${t} ${size(R.nhom[k].byte)}`).join(' · ')),
    h('div', { className: 'bar' }, h('span', { className: 'small mute' }, `Phần phụ để dựng nhanh hơn: ${size(R.phu.byte)}`), R.phu.byte ? h('button', { 'data-k': 'don', onclick: act(async () => { if (await dialog('Xoá phần phụ?', h('p', {}, `Trả lại ${size(R.phu.byte)}. Đây là các bước trung gian như nền đã co cỡ, bản trộn thử, ảnh thu nhỏ. Máy tạo lại khi cần, nên lần xuất tới sẽ chậm hơn. Giọng, nhạc, ảnh, cảnh và bản phim được giữ nguyên.`), [['Giữ lại', null, 'go'], ['Xoá phần phụ', true]])) { const r = await api('/kho/don', {}); toast(`Đã trả lại ${size(r.byte)}`); await again(); } }) }, 'Xoá phần phụ') : null));
  drawPlayer();
}
