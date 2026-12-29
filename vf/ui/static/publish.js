// Bước kiểm tra, chốt và nội dung đăng: truyện audio và phim tư liệu dùng chung.
import { S, h, clock, toast, api, act, dialog, stopPlay, drawPlayer, cur, frame, jobs, progress, player } from './lib.js';

export const SEE = { slug: '', n: null };          // bản xuất đang xem
/** B: dữ liệu của phim hoặc truyện đang mở; ctx: {redraw, again, send}. */
export async function publishPage(B, { redraw, again: me, send }) {
  if (SEE.slug !== B.slug) Object.assign(SEE, { slug: B.slug, n: null });
  const film0 = S.p.kind === 'tulieu', V = B.versions, v = V.find(x => x.n === SEE.n) || V.find(x => x.n === B.chot?.n) || V[0], ro = B.locked;
  if (!v) { frame('dang', h('div', { className: 'list empty' }, h('p', {}, 'Chưa có bản xuất nào để kiểm tra.'), h('a', { href: `#/p/${encodeURIComponent(B.slug)}/xuat` }, 'Sang bước Xuất'))); return; }
  const slug = B.slug, full = await api(`${cur()}/dang/${v.n}`); if (S.p.slug !== slug || !location.hash.endsWith('/dang')) return;
  const film = player(v.file, v.n), bad = v.do.filter(x => !x.ok), p = B.publish, part = film0 && !v.ca_phim;
  const count = (e, max) => { const o = h('span', { className: 'mute small num' }), f = () => { o.textContent = `${e.value.length}/${max}`; o.style.color = e.value.length > max ? 'var(--rec)' : ''; }; e.addEventListener('input', f); f(); return o; };
  const touch = () => { S.dirty = true; }, title = h('input', { value: p.title, maxLength: 100, 'data-k': 'pt', oninput: touch }), desc = h('textarea', { rows: 6, value: p.description, maxLength: 4000, 'data-k': 'pd', oninput: touch }), tags = h('textarea', { rows: 2, value: p.tags.join(', '), 'data-k': 'pg', oninput: touch }), hash = h('input', { value: p.hashtags.map(x => '#' + x).join(' '), 'data-k': 'ph', oninput: touch });
  const save = async () => { await api(cur() + '/dang', { title: title.value, description: desc.value, tags: tags.value.split(',').map(s => s.trim()).filter(Boolean), hashtags: hash.value.split(/[\s,]+/).map(s => s.replace(/^#/, '')).filter(Boolean) }, 'PUT'); S.dirty = false; };
  const copy = (t, k) => h('button', { 'data-k': 'cp' + k, onclick: act(async () => { if (S.dirty) await save(); const d = await api(`${cur()}/dang/${v.n}`); await navigator.clipboard.writeText(d[k]); toast(`Đã chép ${t}`); }) }, `Chép ${t}`);
  const lock = async () => {
    const ck = h('input', { type: 'checkbox' });
    if (await dialog(`Chốt bản v${v.n}?`, h('div', {}, h('p', {}, `Chốt xong thì ${film0 ? 'phim' : 'truyện'} chỉ xem được. Muốn sửa tiếp phải tạo bản sao.`), h('label', { className: 'ck' }, ck, h('span', {}, 'Tôi đã nghe và xem hết bản này'))), [['Chưa chốt', null], ['Chốt', async () => { await api(cur() + '/chot', { n: v.n, da_nghe: ck.checked }); return true; }, 'go']])) { toast('Đã chốt'); await redraw(); }
  };
  frame('dang', h('div', {}, progress('dang'), h('div', { className: 'two' }, h('div', {},
    h('div', { className: 'bar', style: 'margin-bottom:12px' }, (() => { const s = h('select', { 'aria-label': 'Bản xuất', 'data-k': 'ver', onchange: () => { SEE.n = +s.value; me(); } }, V.map(x => h('option', { value: x.n, selected: x.n === v.n }, `v${x.n}: ${x.ten}`))); return s; })(), h('span', { className: 'mute small num' }, `${clock(v.giay)} · ${v.luc}`)), film,
    h('h2', { style: 'margin-top:22px' }, 'Đo chất lượng'), h('table', { className: 'do' }, h('tbody', {}, v.do.map(x => h('tr', {}, h('td', {}, h('span', { className: 'chip ' + (x.ok ? 'ok' : 'bad') }, x.ok ? 'Đạt' : 'Chưa đạt')), h('th', { scope: 'row' }, x.ten), h('td', { className: 'num' }, x.gia_tri, x.cho ? h('div', { className: 'spots' }, x.cho.map(([t, why]) => h('button', { className: 'quiet', onclick: () => { film.currentTime = Math.max(0, t - 1); film.play(); film.scrollIntoView({ block: 'nearest' }); } }, h('span', { className: 'num' }, clock(t)), ' ', why))) : null), h('td', { className: 'mute small num' }, 'cần ' + x.can))))),
    h('p', { className: 'small mute', style: 'margin-top:8px' }, 'Máy không đánh giá được giọng có hay, có đúng giọng Bắc hay không. Hãy tự nghe hết trước khi đăng.'),
    v.moc.length ? [h('h2', { style: 'margin-top:22px' }, 'Chương'), h('div', { className: 'bar' }, v.moc.map(([t, n]) => h('button', { className: 'quiet', onclick: () => { film.currentTime = t; film.play(); } }, h('span', { className: 'num' }, clock(t)), ' ', n)))] : null,
    h('div', { className: 'bar', style: 'margin-top:22px' }, ro ? null : h('button', { className: 'go', disabled: bad.length > 0 || part, 'data-k': 'lock', onclick: act(lock) }, 'Chốt bản này'), h('button', { 'data-k': 'dup', onclick: act(async () => { const d = await api(cur() + '/ban_sao', {}); toast('Đã tạo bản sao'); location.hash = `#/p/${encodeURIComponent(d.slug)}/thu`; }) }, 'Tạo bản sao để sửa'), (bad.length || part) && !ro ? h('span', { className: 'small mute' }, part ? 'Đây là bản xuất vài chương. Chỉ chốt được bản cả phim.' : 'Chỉ chốt được khi mọi mục đều đạt.') : null)),
  h('div', { className: 'panel' }, h('div', { className: 'bar', style: 'margin-bottom:12px' }, h('h2', { className: 'grow', style: 'margin:0' }, 'Nội dung đăng YouTube'), ro ? null : h('button', { disabled: jobs('dang').length > 0, 'data-k': 'ai', onclick: act(async () => { if (await dialog('Để Qwen3 soạn?', h('p', {}, 'Tiêu đề, mô tả và thẻ hiện tại sẽ được thay. Hãy đọc lại vì Qwen3 có thể viết sai chi tiết.'), [['Bỏ qua', null], ['Soạn', true, 'go']])) { S.dirty = false; await send({ kind: 'dang' }); } }) }, 'Qwen3 soạn')),
    h('label', { className: 'f' }, h('span', {}, 'Tiêu đề ', count(title, 100)), title), h('label', { className: 'f' }, h('span', {}, 'Mô tả'), desc), h('label', { className: 'f' }, h('span', {}, 'Thẻ, cách nhau dấu phẩy ', count(tags, 500)), tags), h('label', { className: 'f' }, h('span', {}, 'Hashtag'), hash),
    h('div', { className: 'bar' }, h('button', { className: 'go', 'data-k': 'psave', onclick: act(async () => { await save(); await redraw(); toast('Đã lưu'); }) }, 'Lưu'), copy('tiêu đề', 'title'), copy('mô tả', 'description'), copy('thẻ', 'tags')),
    h('details', { style: 'margin-top:14px' }, h('summary', { className: 'mute' }, 'Mô tả đầy đủ khi chép'), h('pre', { className: 'full' }, full.description)),
    h('p', { className: 'small mute', style: 'margin-top:14px;overflow-wrap:anywhere' }, `Video: projects/${B.slug}/${v.file}`, h('br'), `Phụ đề: projects/${B.slug}/${v.srt}`), h('p', { className: 'small mute' }, 'VF Studio không tự đăng. Bạn tải file lên YouTube và dán nội dung ở trên.')))));
  drawPlayer();
}

