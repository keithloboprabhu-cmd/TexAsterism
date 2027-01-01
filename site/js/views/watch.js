// The watchlist: what is starred in this browser, or carried in a link, and what is new on each record since the data
// it was last seen on.
import { D, dateText, day, esc, indName, num } from '../core.js';
import { SKY, loadSky } from '../sky.js';
import { fullCam, stage, starTip } from '../stage.js';
import { bare, openRec, recKey, records, shut } from '../records.js';
import { renew } from '../forward.js';
import { drop, has, kept, load, save } from '../star.js';
import { add, changes, current, find, fromLink, sinceText, toLink } from '../watch.js';

let root, list = [], shared = false, was = '', open = {};
const src = u => /^https?:/.test(u || '') ? ` <a class="src" href="${esc(u)}" target="_blank" rel="noopener">source</a>` : '', where = (k, x) => k === 'startup' ? [x.city, indName(x.inds[0])].filter(Boolean).join(', ') : ['Investor', [x.city, x.state || x.country].filter(Boolean).join(', ')].filter(Boolean).join(', ');
const line = f => `<span>${f.go ? `<a href="${esc(f.go)}">${esc(f.text)}</a>` : esc(f.text)}${f.date ? `, ${dateText(f)}` : ''}${src(f.url)}</span>`;
function page() {
  open = {}; list = shared ? fromLink(shared) : current(); const rows = list.map(x => ({ ...x, x: find(x.k, x.id), new: changes(x) })), here = rows.filter(r => r.x), gone = rows.length - here.length, fresh = here.filter(r => r.new.length).sort((a, b) => (b.new[0].date || '').localeCompare(a.new[0].date || '') || a.x.name.localeCompare(b.x.name)), still = here.filter(r => !r.new.length).sort((a, b) => a.x.name.localeCompare(b.x.name)), based = here.filter(r => r.base), n = here.length, ok = kept(), many = new Set(based.map(r => r.base.d)).size > 1;
  const li = r => { const k = `w${r.k}:${r.id}`, cap = 8; open[k] = [`${r.x.name}: new on its record`, r.new.map(f => ({ name: f.text, href: f.go, meta: f.date ? dateText(f) : 'no date', amount: '', url: f.url })), up(sinceText(r.base || { d: D.meta.as_of })) + '.']; return `<li><div class="mwho"><a href="#/${r.k}/${esc(r.id)}">${esc(r.x.name)}</a><span>${esc(where(r.k, r.x))}</span></div><div class="mcos">${r.new.slice(0, cap).map(line).join('')}${r.new.length > cap ? `<span><button class="num ${r.k === 'investor' ? 'b' : ''}" data-rec="${esc(k)}">All ${num(r.new.length)}</button></span>` : ''}${!r.new.length ? `<span class="soft">${r.base ? `Nothing new ${sinceText(r.base)}` : `Starred on the data of ${day(D.meta.as_of)}`}</span>` : many ? `<span class="soft">New ${sinceText(r.base)}</span>` : ''}</div><div class="mn">${shared ? '' : `<button class="plain" data-drop="${esc(r.k)}:${esc(r.id)}" aria-label="Remove ${esc(r.x.name)}">Remove</button>`}</div></li>`; };
  const mine = shared && here.every(r => has(r.k, r.id));
  root.querySelector('.who').innerHTML = `<p class="dateline">Data of ${day(D.meta.as_of)}</p><h1 tabindex="-1">${shared ? 'A watchlist from a link' : 'Watchlist'}</h1>
    <p class="lead">${!n ? 'Star a startup or investor to see what is new on it.' : `${num(n)} starred. ${!based.length ? 'Nothing new yet.' : fresh.length ? `${num(fresh.length)} ${fresh.length === 1 ? 'has' : 'have'} something new ${sinceText({ d: based.map(r => r.base.d).sort()[0] })}.` : `Nothing new ${sinceText({ d: based.map(r => r.base.d).sort()[0] })}.`}`}</p>
    <div class="acts">${n ? `${shared && !mine ? '<button class="btn primary" data-keep>Keep it in this browser</button>' : ''}${shared ? '<a class="btn" href="#/watch">My watchlist</a>' : '<button class="btn" data-link aria-expanded="false">Copy as a link</button>'}` : '<a class="btn primary" href="#/explore">Explore startups</a><a class="btn" href="#/investors">Investors</a>'}</div>
    <p class="lead small">${!ok ? 'This browser does not allow saving, so the list lasts until the page is closed. Copy it as a link to keep it.' : shared ? 'Not saved yet.' : 'Kept in this browser.'}</p>`;
  root.querySelector('.dbody').hidden = !n && !gone; root.querySelector('.dbody').innerHTML = `${fresh.length ? `<section class="wide"><h2>New on the record</h2><ol class="mlist">${fresh.map(li).join('')}</ol></section>` : ''}${still.length ? `<section class="wide"><h2>${fresh.length ? 'No change' : 'Starred'}</h2><ol class="mlist">${still.map(li).join('')}</ol></section>` : ''}
    <section class="wide"><p class="soft">${gone ? ` ${num(gone)} starred ${gone === 1 ? 'record is' : 'records are'} not in this build; ${gone === 1 ? 'it' : 'they'} may have been merged with another.` : ''}</p></section>`;
  const cos = here.filter(r => r.k === 'startup'), lit = cos.length ? new Set(cos.map(r => SKY.byId.get(r.id)?.n).filter(v => v != null)) : null; root.querySelector('.figcap').textContent = lit?.size ? `Lit: the ${lit.size === 1 ? 'startup' : 'startups'} on this list.` : '';
  const small = stage.T.W < 860, s = root.querySelector('.sheet').getBoundingClientRect(), w = root.querySelector('.who').getBoundingClientRect();
  stage.show({ mode: 'sky', full: small ? .92 : .7, rect: (W, H) => W < 860 ? { l: 14, r: W - 56, t: 30, b: H - 46 } : { l: 40, r: W - 92, t: 44, b: H - 52 }, cam: fullCam(), lit, faint: lit ? .2 : .42, boost: 1.8, quiet: small ? null : [w.left - s.left - 24, w.top - s.top - 20, w.width + 40, w.height + 20], names: small ? 5 : 12, tip: starTip, onsize: () => {}, onpick: x => { if (x) location.hash = `#/startup/${x.id}`; } }, 0);
}
const up = s => s[0].toUpperCase() + s.slice(1);
function showRec() { const k = recKey(), o = k && open[k]; if (!o || !o[1].length) return shut(); records(o[0], '', o[1], { key: k, note: o[2] }); }
async function carry(btn) {
  const row = btn.closest('.acts'), old = root.querySelector('.cited'); if (old) { old.remove(); btn.setAttribute('aria-expanded', 'false'); return; } const text = location.href.split('#')[0] + toLink(list), box = document.createElement('div'); box.className = 'cited'; box.innerHTML = `<div class="chead"><p role="status"></p></div><textarea readonly rows="3" aria-label="The watchlist as a link">${esc(text)}</textarea>`; row.after(box); btn.setAttribute('aria-expanded', 'true'); const ta = box.querySelector('textarea');
  let ok = false; try { await navigator.clipboard.writeText(text); ok = true; } catch { /* selected instead */ } if (!box.isConnected) return; ta.focus({ preventScroll: true }); ta.select(); box.querySelector('p').textContent = ok ? 'Copied. The link holds the names and today’s data date; opened later, it shows what has been dated since.' : 'Selected below. Copy it with Ctrl C, or Cmd C on a Mac.';
}
export async function render(main, id, q) {
  await loadSky(); const now = await renew(D, load()); if (now) save(now); shared = fromLink(q) ? new URLSearchParams(q) : false; was = bare(); document.title = 'Watchlist · TexAsterism';
  main.innerHTML = '<article class="dossier watch"><header class="dhead"><div class="sheet"></div><div class="who"></div><p class="figcap"></p></header><div class="dbody"></div></article>'; root = main.firstElementChild;
  root.onclick = e => { const t = e.target.closest('button'); if (!t) return; if (t.dataset.rec) openRec(t.dataset.rec); else if ('link' in t.dataset) carry(t); else if ('keep' in t.dataset) { add(list); location.hash = '#/watch'; } else if (t.dataset.drop) { const [k, ...r] = t.dataset.drop.split(':'); drop(k, r.join(':')); page(); root.querySelector('h1').focus({ preventScroll: true }); } };
  stage.mount(root.querySelector('.sheet'), 'The sky with the starred startups lit. The same names are listed below.'); page(); showRec();
}
export function update(main, id, q) { if (root && bare() === was) return showRec(); return render(main, id, q); }
export function leave() { root = null; shut(); stage.leave(); }
