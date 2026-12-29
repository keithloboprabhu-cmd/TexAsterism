// Every number opens its records: one dialog, used by every page. It holds focus, closes on Escape and gives a CSV.
const esc = s => String(s ?? '').replace(/[&<>"']/g, m => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[m]));
const safe = u => /^https?:\/\//i.test(u || '') ? esc(u) : '';
let box;
// items: { name, href, meta, amount, url }
export function records(title, sub, items, { csv } = {}) {
  if (!box) { box = document.createElement('dialog'); box.className = 'records'; document.body.append(box); box.addEventListener('click', e => { if (e.target === box) box.close(); }); addEventListener('hashchange', () => box.close()); }
  let n = 100, q = '';
  box.innerHTML = `<header><div><h2>${esc(title)}</h2><p>${esc(sub || '')}</p></div><button class="plain" data-x aria-label="Close records">Close</button></header>
    <div class="rtools"><input type="search" placeholder="Find in these ${items.length.toLocaleString('en-US')} records" aria-label="Find in these records"><button class="plain" data-csv>Download CSV</button></div><ol></ol><div class="rmore"></div>`;
  const list = box.querySelector('ol'), draw = () => { const hit = q ? items.filter(x => (x.name + ' ' + (x.meta || '')).toLowerCase().includes(q)) : items; list.innerHTML = hit.slice(0, n).map(x => `<li><div><b>${x.href ? `<a href="${esc(x.href)}">${esc(x.name)}</a>` : esc(x.name)}</b>${x.meta ? `<span>${esc(x.meta)}</span>` : ''}</div><div class="ramt">${esc(x.amount || '')}${safe(x.url) ? `<a href="${safe(x.url)}" target="_blank" rel="noopener">source</a>` : ''}</div></li>`).join('') || '<li class="none">No record has that in its name.</li>'; box.querySelector('.rmore').innerHTML = hit.length > n ? `<button class="btn" data-more>Show ${Math.min(200, hit.length - n)} more of ${hit.length.toLocaleString('en-US')}</button>` : ''; };
  box.querySelector('input').oninput = e => { q = e.target.value.trim().toLowerCase(); n = 100; draw(); };
  box.onclick = e => { if (e.target === box || e.target.closest('[data-x]') || e.target.closest('ol a[href^="#"]')) box.close(); else if (e.target.closest('[data-more]')) { n += 200; draw(); } else if (e.target.closest('[data-csv]')) save(title, csv || [['name', 'detail', 'amount', 'source'], ...items.map(x => [x.name, x.meta, x.amount, x.url])]); };
  draw(); if (!box.open) box.showModal(); box.scrollTop = 0;
}
export function save(title, rows) {
  const q = v => { const s = String(v ?? ''); return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : (/^[=+\-@]/.test(s) && Number.isNaN(+s) ? "'" + s : s); };
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob(['\ufeff' + rows.map(r => r.map(q).join(',')).join('\n')], { type: 'text/csv' })); a.download = `asterism-${title.toLowerCase().replace(/[^a-z0-9]+/g, '-').slice(0, 60)}.csv`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}
const REPO = 'https://github.com/keithloboprabhu-cmd/wildcatter';
// a correction opens as an issue with the record already named
export function report(name, id) {
  const body = `Record: ${name} (${id})\nPage: ${location.href}\n\nWhat is wrong:\n\nWhat it should say:\n\nPublic source (link):\n`;
  return `${REPO}/issues/new?title=${encodeURIComponent('Correction: ' + name)}&labels=correction&body=${encodeURIComponent(body)}`;
}
