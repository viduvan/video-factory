// Nền sáng/tối. Nạp trước style.css để trang không nháy màu; chưa chọn thì theo máy.
(() => {
  const root = document.documentElement, dark = matchMedia('(prefers-color-scheme:dark)');
  const saved = () => { try { return localStorage.getItem('vf-nen'); } catch { return null; } };
  const show = () => {
    const t = saved() || (dark.matches ? 'dark' : 'light'), b = document.querySelector('#nen'); root.dataset.theme = t;
    if (b) b.textContent = t === 'dark' ? 'Nền sáng' : 'Nền tối';
  };
  show(); dark.addEventListener('change', show); addEventListener('storage', show);
  document.addEventListener('DOMContentLoaded', () => {
    show(); document.querySelector('#nen').addEventListener('click', () => { const t = root.dataset.theme === 'dark' ? 'light' : 'dark'; try { localStorage.setItem('vf-nen', t); } catch { /* không lưu được thì chỉ đổi lần này */ } show(); root.dataset.theme = t; });
  });
})();
