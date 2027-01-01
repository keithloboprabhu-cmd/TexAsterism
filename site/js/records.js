// Every number opens its records: one dialog, used by every page. It holds focus, closes on Escape, gives a CSV,
// and has its own address (`rec=` in the link), so a list can be sent to someone and Back closes it.
const esc = s => String(s ?? '').replace(/[&<>"']/g, m => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[m]));
const safe = u => /^https?:\/\//i.test(u || '') ? esc(u) : '', num = n => Math.round(n).toLocaleString('en-US');
export const usd = n => { const a = Math.abs(n); return a >= 1e9 ? `$${(n / 1e9).toFixed(1).replace(/\.0$/, '')}B` : a >= 1e6 ? `$${(n / 1e6).toFixed(a >= 1e8 ? 0 : 1).replace(/\.0$/, '')}M` : a >= 1e3 ? `$${Math.round(n / 1e3)}K` : `$${Math.round(n)}`; };
let box, quiet = false, pushed = null, shownKey = null, SRC;

// ---- the address of a list ---------------------------------------------------------------------------
const split = () => { const [p, q] = location.hash.split('?'); return [p || '#/explore', new URLSearchParams(q || '')]; };
const join = (p, q) => { const s = q.toString().replace(/%7C/g, '|').replace(/%2C/g, ',').replace(/%3A/g, ':'); return p + (s ? '?' + s : ''); };
export const recKey = () => split()[1].get('rec');
export function openRec(key) { const [p, q] = split(); if (q.get('rec') === key && box?.open) return; q.set('rec', key); location.hash = join(p, q); pushed = location.hash; }
// the same address without the list: what a view compares to know that nothing else changed
export const bare = (hash = location.hash) => { const [p, s] = hash.split('?'), q = new URLSearchParams(s || ''); q.delete('rec'); return join(p, q); };
export function shut() { if (box?.open) { quiet = true; box.close(); quiet = false; } shownKey = null; }
function closed() {
  if (quiet) return; shownKey = null; const [p, q] = split(); if (!q.has('rec')) return;
  // step back only when this very list was opened from the page: a list opened by its link has some other page behind it
  if (pushed === location.hash && history.length > 1) { pushed = null; history.back(); } else { q.delete('rec'); history.replaceState(null, '', join(p, q)); }
}

// ---- which source a figure came from ------------------------------------------------------------------
// A round can rest on a filing and on a news item that state different sums. The link beside a figure must be the
// source that states it; the other source follows as a second link with its own figure.
export const sources = () => SRC ||= fetch('data/round_sources.json').then(r => r.ok ? r.json() : {}).catch(() => ({}));
const KIND = { formd: 'Form D', news: 'announcement' };
export function sourced(S, rk, amount, url) {
  const e = S?.[rk]; if (!e) return url ? [{ url, label: /sec\.gov/.test(url) ? 'Form D' : 'source' }] : [];
  const list = e[2].map(([k, u, a]) => ({ url: u, label: KIND[k] || 'source', a })), near = (a, b) => a != null && b != null && Math.abs(a - b) <= Math.max(1, Math.abs(b) * .005);
  const i = amount != null ? list.findIndex(x => near(x.a, amount)) : -1, first = i >= 0 ? list[i] : null, rest = list.filter(x => x !== first);
  return [...(first ? [{ ...first, a: null }] : []), ...rest.map(x => ({ ...x, a: near(x.a, amount) ? null : x.a, other: !!first || amount != null }))];
}
const links = ls => ls.map(l => safe(l.url) ? `<a href="${safe(l.url)}" target="_blank" rel="noopener"${l.other ? ' class="also"' : ''}>${esc(l.label)}${l.other && l.a != null ? `, which says ${usd(l.a)}` : ''}</a>` : '').join('');

// items: { name, href, meta, amount, n (the amount as a number), url, rk (company|date of a round), group }
// groups: [[label, note]] in the order to show them, when items carry `group`
export function records(title, sub, items, { csv, key, note, groups } = {}) {
  if (!box) {
    box = document.createElement('dialog'); box.className = 'records'; document.body.append(box); box.addEventListener('close', closed);
    addEventListener('hashchange', () => { if (!recKey()) { shut(); pushed = null; } });
  }
  if (key && shownKey === key && box.open) return; shownKey = key || null;
  let n = 100, q = '', S = null; const hasRounds = items.some(x => x.rk);
  box.setAttribute('aria-label', title);
  box.innerHTML = `<header><div><h2 tabindex="-1">${esc(title)}</h2><p>${esc(sub || '')}</p></div><button class="plain" data-x aria-label="Close records">Close</button></header>
    ${note ? `<p class="rnote">${esc(note)}</p>` : ''}<div class="rtools"><input type="search" placeholder="Find in these ${num(items.length)}" aria-label="Find in these ${num(items.length)} records"><button class="plain" data-csv>CSV</button><button class="plain" data-link>Copy link</button></div><ol></ol><div class="rmore"></div>`;
  const list = box.querySelector('ol'), row = x => { const ls = x.rk || x.url ? sourced(S, x.rk, x.n, x.url) : []; return `<li><div><b>${x.href ? `<a href="${esc(x.href)}">${esc(x.name)}</a>` : esc(x.name)}</b>${x.meta ? `<span>${esc(x.meta)}</span>` : ''}</div><div class="ramt">${esc(x.amount || '')}${links(ls)}</div></li>`; };
  const draw = () => {
    const hit = q ? items.filter(x => (x.name + ' ' + (x.meta || '')).toLowerCase().includes(q)) : items, part = hit.slice(0, n); let html = '';
    if (groups) for (const [g, gnote] of groups) { const all = hit.filter(x => x.group === g), mine = part.filter(x => x.group === g); if (!all.length) continue; html += `<li class="rgroup"><b>${esc(g)}</b><em>${num(all.length)}</em>${gnote ? `<span>${esc(gnote)}</span>` : ''}</li>` + mine.map(row).join(''); }
    else html = part.map(row).join('');
    list.innerHTML = html || '<li class="none">No record here has that in its name.</li>'; box.querySelector('.rmore').innerHTML = hit.length > n ? `<button class="btn" data-more>Show ${Math.min(200, hit.length - n)} more of ${num(hit.length)}</button>` : '';
  };
  box.querySelector('input').oninput = e => { q = e.target.value.trim().toLowerCase(); n = 100; draw(); };
  box.onclick = e => {
    if (e.target === box || e.target.closest('[data-x]')) box.close(); else if (e.target.closest('ol a[href^="#"]')) { quiet = true; box.close(); quiet = false; shownKey = null; }
    else if (e.target.closest('[data-more]')) { n += 200; draw(); }
    else if (e.target.closest('[data-link]')) { const b = e.target.closest('[data-link]'), u = location.href; (navigator.clipboard?.writeText(u) || Promise.reject()).then(() => { b.textContent = 'Link copied'; }, () => { b.outerHTML = `<input class="rlink" readonly value="${esc(u)}" aria-label="The address of this list">`; const i = box.querySelector('.rlink'); i.focus(); i.select(); }); }
    else if (e.target.closest('[data-csv]')) save(title, csv || [['name', 'detail', 'group', 'amount', 'source', 'other source', 'page'], ...items.map(x => { const ls = sourced(S, x.rk, x.n, x.url); return [x.name, x.meta, x.group || '', x.n ?? x.amount, ls[0]?.url || '', ls.slice(1).map(l => l.url).join(' '), x.href ? location.origin + location.pathname + x.href : '']; })]);
  };
  draw(); if (!box.open) box.showModal(); box.scrollTop = 0;
  if (hasRounds) sources().then(s => { S = s; if (box.open && shownKey === (key || null)) draw(); });
}
export function save(title, rows) {
  const q = v => { const s = String(v ?? ''); return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : (/^[=+\-@]/.test(s) && Number.isNaN(+s) ? "'" + s : s); };
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob(['\ufeff' + rows.map(r => r.map(q).join(',')).join('\n')], { type: 'text/csv' })); a.download = `texasterism-${title.toLowerCase().replace(/[^a-z0-9]+/g, '-').slice(0, 60)}.csv`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}
export const LEGAL = [['privacy', 'Privacy'], ['terms', 'Terms'], ['disclaimer', 'Disclaimer']].map(([k, l]) => `<a href="#/${k}">${l}</a>`).join('');
const REPO = 'https://github.com/keithloboprabhu-cmd/TexAsterism';
// a correction opens as an issue with the record already named
export function report(name, id) {
  const body = `Record: ${name} (${id})\nPage: ${location.href}\n\nWhat is wrong:\n\nWhat it should say:\n\nPublic source (link):\n`;
  return `${REPO}/issues/new?title=${encodeURIComponent('Correction: ' + name)}&labels=correction&body=${encodeURIComponent(body)}`;
}
