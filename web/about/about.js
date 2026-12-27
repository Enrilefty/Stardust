// Small helpers for the About page: move grades, copy buttons, and the
// contents list following along. The page reads fine without them.
import { icon } from '/review.js';

document.querySelectorAll('[data-grade]').forEach(el => el.insertAdjacentHTML('afterbegin', icon(el.dataset.grade)));

document.querySelectorAll('.code').forEach(box => {
  const b = document.createElement('button');
  b.className = 'copy';
  b.textContent = 'Copy';
  b.onclick = async () => {
    try { await navigator.clipboard.writeText(box.querySelector('code').textContent); b.textContent = 'Copied'; } catch { b.textContent = 'Copy blocked'; }
    setTimeout(() => b.textContent = 'Copy', 1500);
  };
  box.append(b);
});

const links = [...document.querySelectorAll('.toc a')], toc = document.querySelector('.toc');
const parts = links.map(a => document.getElementById(a.hash.slice(1)));
let current = null;
function follow() {
  // The last section that has passed the top of the page; at the very end, the last one.
  const end = innerHeight + scrollY >= document.documentElement.scrollHeight - 4;
  const i = end ? parts.length - 1 : Math.max(0, parts.findLastIndex(p => p.getBoundingClientRect().top < 160));
  if (current === links[i]) return;
  current?.removeAttribute('aria-current');
  current = links[i];
  current.setAttribute('aria-current', 'true');
  if (toc.scrollWidth > toc.clientWidth) toc.scrollTo({ left: current.offsetLeft - 16 });
}
addEventListener('scroll', follow, { passive: true });
follow();
