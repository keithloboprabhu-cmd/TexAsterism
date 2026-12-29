// The star button and where a watchlist is kept: this browser only, never sent anywhere. When storage is refused the
// list lives as long as the page does, and can still be carried as a link.
const KEY = 'asterism-watch', esc = s => String(s ?? '').replace(/[&<>"']/g, m => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[m]));
let memory = null, refused = false;
const sane = l => Array.isArray(l) ? l.filter(x => x && (x.k === 'startup' || x.k === 'investor') && typeof x.id === 'string') : [];
// each entry: { k: 'startup' | 'investor', id, base: { d, f } | null, now: { d, f } } ; see watch.js for d and f
export function load() { if (memory) return memory; try { memory = sane(JSON.parse(localStorage.getItem(KEY) || '[]')); } catch (e) { if (!(e instanceof SyntaxError)) refused = true; memory = []; } return memory; }
export function save(list) { memory = list; try { localStorage.setItem(KEY, JSON.stringify(list)); refused = false; } catch { refused = true; } return !refused; }
export const kept = () => { load(); try { localStorage.setItem(KEY + '-try', '1'); localStorage.removeItem(KEY + '-try'); refused = false; } catch { refused = true; } return !refused; };
export const has = (k, id) => load().some(x => x.k === k && x.id === id);
export const drop = (k, id) => save(load().filter(x => x.k !== k || x.id !== id));

const MARK = '<svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true"><path d="M10 1.8l2.4 5.3 5.8.6-4.3 3.9 1.2 5.7L10 14.4l-5.1 2.9 1.2-5.7L1.8 7.7l5.8-.6z"/></svg>';
const inner = (k, id, name) => { const on = has(k, id); return `<button class="btn star" data-star="${esc(k)}:${esc(id)}" data-name="${esc(name)}" aria-pressed="${on}" aria-label="Star ${esc(name)}">${MARK}${on ? 'Starred' : 'Star'}</button>${on ? '<a class="seelist" href="#/watch">Watchlist</a>' : ''}`; };
export const starBtn = (k, id, name) => `<span class="starwrap">${inner(k, id, name)}</span>`;
document.addEventListener?.('click', async e => {
  const b = e.target.closest?.('[data-star]'); if (!b) return; const [k, ...r] = b.dataset.star.split(':'), id = r.join(':'), name = b.dataset.name;
  if (has(k, id)) drop(k, id); else { const w = await import('./watch.js'); w.add([{ k, id }]); }
  for (const x of document.querySelectorAll(`[data-star="${CSS.escape(b.dataset.star)}"]`)) x.parentNode.innerHTML = inner(k, id, name);
  document.querySelector(`[data-star="${CSS.escape(b.dataset.star)}"]`)?.focus({ preventScroll: true });
});
