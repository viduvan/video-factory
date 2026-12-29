// Phần dùng chung của giao diện VF Studio: gọi API, hộp thoại, máy nghe, khung một dự án.
export const $ = s => document.querySelector(s), main = $('#main');
export const S = { jobs: [], gpu: null, p: null, voices: null, ch: null, filter: 'all', open: null, takes: [], dirty: false, seq: '' };

export function h(tag, props = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v == null || v === false) continue;
    if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (k in e && !['list', 'style', 'width'].includes(k)) e[k] = v;
    else e.setAttribute(k, v === true ? '' : v);
  }
  e.append(...kids.flat(9).filter(x => x != null && x !== false).map(x => x instanceof Node ? x : String(x)));
  return e;
}
export const icon = d => { const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); s.setAttribute('viewBox', '0 0 14 14'); s.setAttribute('aria-hidden', 'true'); const p = document.createElementNS(s.namespaceURI, 'path'); p.setAttribute('d', d); s.append(p); return s; };
export const PLAY = 'M3 1l10 6-10 6z', PAUSE = 'M2 1h4v12H2zM8 1h4v12H8z';
export const vn = (x, n = 1) => Number(x).toLocaleString('vi-VN', { minimumFractionDigits: n, maximumFractionDigits: n });
export const clock = s => { s = Math.round(s || 0); const m = Math.floor(s / 60); return (m >= 60 ? Math.floor(m / 60) + ':' + String(m % 60).padStart(2, '0') : m) + ':' + String(s % 60).padStart(2, '0'); };
export function toast(msg, err) { const d = h('div', { className: err ? 'err' : '' }, msg); $('#toast').replaceChildren(d); setTimeout(() => d.remove(), err ? 7000 : 3000); }

export async function api(path, body, method) {
  const o = { method: method || (body !== undefined ? 'POST' : 'GET'), headers: { 'X-VF': '1' } };
  if (body instanceof FormData) o.body = body;
  else if (body !== undefined) { o.body = JSON.stringify(body); o.headers['Content-Type'] = 'application/json'; }
  let r;
  try { r = await fetch('/api' + path, o); } catch { throw Error('Mất kết nối. VF Studio còn chạy trong terminal không?'); }
  const d = await r.json().catch(() => ({}));
  if (!r.ok) { const e = Error(typeof d.detail === 'string' ? d.detail : 'Thông tin nhập chưa hợp lệ'); e.status = r.status; throw e; }
  return d;
}
/** Bọc thao tác bấm nút: khoá nút khi đang chạy, báo lỗi bằng chữ. */
export const act = fn => async ev => {
  const b = ev?.currentTarget; if (b && 'disabled' in b) b.disabled = true;
  try { await fn(ev); } catch (e) { toast(e.message, true); } finally { if (b && 'disabled' in b) b.disabled = false; }
};
export function dialog(title, body, buttons) {
  return new Promise(done => {
    let out = null;
    const d = h('dialog', { 'aria-label': title, onclose: () => { d.remove(); done(out); } }, h('h2', {}, title), body,
      h('div', { className: 'bar', style: 'justify-content:flex-end;margin-top:16px' }, buttons.map(([t, val, cls]) =>
        h('button', { className: cls || '', onclick: act(async () => { const v = typeof val === 'function' ? await val() : val; if (v !== undefined) { out = v; d.close(); } }) }, t))));
    document.body.append(d); d.showModal();
  });
}

// ---------- máy nghe ----------
export const audio = new Audio();
export const P = { key: null, label: '', next: null };
/** Câu đã thu được phát theo tốc độ đang chọn của phim, giống lúc xuất; mẫu giọng và nhạc phát nguyên. */
export const pace = url => { audio.defaultPlaybackRate = audio.playbackRate = /\/giong\/(cau|luot)\//.test(url) ? S.p?.toc || 1 : 1; };
export function play(url, key, label, next = null) {
  if (P.key === key && audio.src) { P.next = next || P.next; audio.paused ? audio.play() : audio.pause(); return; }
  Object.assign(P, { key, label, next }); pace(url); audio.src = url;
  audio.play().catch(e => { if (e.name !== 'AbortError') toast('Không phát được file này', true); });
}
export function stopPlay() { audio.pause(); audio.removeAttribute('src'); Object.assign(P, { key: null, next: null }); drawPlayer(); }
export const seek = h('input', { type: 'range', min: 0, max: 1, step: 0.01, 'aria-label': 'Vị trí phát', oninput: () => { audio.currentTime = seek.value; } });
export const time = h('span', { className: 'num small mute' });
export function drawPlayer() {
  const f = $('#player'); f.hidden = !P.key;
  if (P.key) f.replaceChildren(h('button', { className: 'play go', 'aria-label': audio.paused ? 'Phát' : 'Tạm dừng', onclick: () => audio.paused ? audio.play() : audio.pause() }, icon(audio.paused ? PLAY : PAUSE)),
    h('div', {}, h('div', { className: 'txt' }, P.label), seek), h('div', { className: 'bar' }, time, h('button', { className: 'quiet', onclick: stopPlay }, 'Đóng')));
  for (const v of document.querySelectorAll('main video,main audio')) if (!audio.paused) v.pause();
  document.querySelectorAll('[data-play]').forEach(b => {
    const on = b.dataset.play === P.key; b.replaceChildren(icon(on && !audio.paused ? PAUSE : PLAY)); b.setAttribute('aria-label', on && !audio.paused ? 'Tạm dừng' : 'Nghe');
    b.closest('.row')?.classList.toggle('playing', on && !b.closest('.takes'));
  });
}
for (const e of ['play', 'pause', 'loadedmetadata']) audio.addEventListener(e, drawPlayer);
audio.addEventListener('timeupdate', () => { seek.max = audio.duration || 1; seek.value = audio.currentTime; time.textContent = `${clock(audio.currentTime)} / ${clock(audio.duration)}`; });
audio.addEventListener('ended', () => { drawPlayer(); const n = P.next, k = P.key; if (n) setTimeout(() => { if (P.key === k && audio.ended) n(); }, 400); });
export const playBtn = (url, key, label, next) => h('button', { className: 'play', 'data-play': key, 'aria-label': 'Nghe', onclick: () => play(url, key, label, next) }, icon(PLAY));

// ---------- một phim ----------
export const cur = () => `/p/${encodeURIComponent(S.p.slug)}`;
export const media = (rel, v = '') => `/media/${encodeURIComponent(S.p.slug)}/${rel.split('/').map(encodeURIComponent).join('/')}?v=${v}`;
export const KIND = { tulieu: 'Phim tư liệu', truyen: 'Truyện audio', docu: 'Phim docu', motion: 'Đồ hoạ chuyển động', puppet: 'Hoạt hình nhân vật' };
export function frame(tab, body) {
  const p = S.p, voiced = p.lines.filter(x => x.tt !== 'goc'), ok = voiced.filter(x => x.tt === 'dat').length;
  document.title = `${p.title} · VF Studio`;
  const st = (id, t) => h('li', {}, h('a', { href: `#/p/${encodeURIComponent(p.slug)}/${id}`, 'aria-current': tab === id ? 'step' : null }, t));
  main.replaceChildren(h('div', { className: 'bar' }, h('h1', {}, p.title), p.locked ? h('span', { className: 'chip ok' }, 'Đã chốt, chỉ xem') : null, h('span', { className: 'mute' }, KIND[p.kind])),
    h('ol', { className: 'steps' }, st('loi', p.kind === 'truyen' ? 'Truyện' : 'Kịch bản'), st('thu', `Giọng ${ok}/${voiced.length}`), p.kind === 'truyen' ? [st('hinh', 'Hình & nhạc'), st('xuat', 'Xuất video'), st('dang', 'Kiểm tra & đăng')] : [st('hinh', 'Hình'), st('chu', 'Nhạc & chữ'), st('xuat', 'Xuất phim'), st('dang', 'Kiểm tra & chốt')]), body);
}
export async function loadProject(slug) { S.p = await api('/p/' + encodeURIComponent(slug)); S.seq = JSON.stringify(S.p); }

/** Vẽ lại trang mà giữ chỗ cuộn và ô đang chọn. */
export function keep(draw) {
  const y = scrollY, k = document.activeElement?.dataset?.k; draw(); scrollTo(0, y);
  if (k) document.querySelector(`[data-k="${CSS.escape(k)}"]`)?.focus({ preventScroll: true });
}

// ---------- dùng chung cho các bước dựng ----------
export const jobs = (...kinds) => S.jobs.filter(j => j.project === S.p.slug && kinds.includes(j.kind) && ['cho', 'chay'].includes(j.status));
/** Việc đang chạy của trang này: thanh tiến độ và nút dừng. */
export function progress(...kinds) {
  const L = jobs(...kinds); if (!L.length) { const last = S.jobs.filter(j => j.project === S.p.slug && kinds.includes(j.kind)).at(-1); return last && ['loi', 'ngat'].includes(last.status) ? h('div', { className: 'note' }, `${last.title}: ${last.msg}`) : null; }
  return h('div', { className: 'panel', style: 'margin-bottom:18px' }, L.map(j => h('div', { className: 'prog' }, h('div', { className: 'bar' }, h('b', { className: 'grow' }, j.title), h('span', { className: 'small mute' }, j.status === 'cho' ? j.msg || 'Đang chờ tới lượt' : j.msg),
    h('button', { 'data-k': 'stop' + j.id, onclick: act(async () => { await api(`/jobs/${j.id}/stop`, {}); await S.poll(); }) }, j.status === 'cho' ? 'Bỏ' : 'Dừng')), h('div', { className: 'meter', style: 'margin-top:8px' }, h('i', { style: `width:${100 * j.done / j.total}%` })))));
}
export const radio = (name, items, val, on) => h('div', { className: 'seg', role: 'radiogroup', 'aria-label': name }, items.map(([v, t]) => h('button', { role: 'radio', 'aria-checked': String(v === val), className: v === val ? 'on' : '', 'data-k': name + v, onclick: ev => on(v, ev) }, t)));
export const base = f => f.split('/').pop();
export const player = (rel, ver) => h(/\.m4a$/.test(rel) ? 'audio' : 'video', { controls: true, preload: 'metadata', src: media(rel, ver), onplay: stopPlay });
/** Trang có thể vẽ lại lúc này: không gõ dở, không mở hộp thoại, không xem phim. */
export function quiet() {
  const a = document.activeElement;
  return !(S.dirty || document.querySelector('dialog') || (a && a.matches('main textarea, main input:not([type=checkbox]):not([type=range]), main select')) || [...document.querySelectorAll('main video,main audio')].some(e => !e.paused));
}
