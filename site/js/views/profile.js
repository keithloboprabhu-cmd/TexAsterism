// Startup and investor profiles.
import { miniSky } from '../minisky.js';
import { companyFacts } from '../insights.js';
const context = fs => fs.length ? `<section class="context"><h2>In context</h2><ul>${fs.map(x => `<li>${esc(x)}</li>`).join('')}</ul></section>` : '';
import { D, HASH, REPO, badge, coLink, dateText, day, detail, esc, group, href, indName, invLink, metroName, notVenture, num, safeUrl, signalLabel, stageName, statusLabel, sum, typeLabel, usd } from '../core.js';
import { bare, openRec, recKey, records, report, shut } from '../records.js';
import { starBtn } from '../star.js';
import { usable } from '../path.js';
import { benchHtml, benchOpen } from '../bench.js';
import { climb } from '../card.js';
import { bars, dataTable, openLedger, opener } from '../ui.js';

let was = '', here = null;
const src = (u, t = 'source') => u ? `<a href="${safeUrl(u)}" target="_blank" rel="noopener">${esc(t)}</a>` : '';
const REL = { portfolio: 'Portfolio page', cohort: 'Program', round_participant: 'Joined a round', round_lead: 'Led a round' };
const BASIS = { stated_hq: 'stated headquarters', listing: 'listed on a page', award_address: 'award address', filing_address: 'SEC filing address' };
// "series-b extension" is written "Series B extension"; "seed" is written "Seed round"
const stageText = k => { const t = k.replace(/\b(pre-)?series-([a-z])(?![a-z])-?/g, (m, p, x) => `${p || ''}series ${x.toUpperCase()}`).replace(/([A-Z])plus/, '$1+').replace('series-', 'series ').replace(/^\w/, m => m.toUpperCase()); return /extension|close|facility|loan|debt|placement|investment|phase|crowdfunding|follow|pipe|track/i.test(t) ? t : t + ' round'; };
export async function render(main, id) {
  const page = document.createElement('div'); page.className = 'page'; main.append(page);
  const c = D.byId.get(id); if (!c) { page.innerHTML = '<div class="empty">That company is not in this build. It may have been merged with another record or no longer meets the definition.</div>'; return; }
  document.title = `${c.name} · TexAsterism`; const d = await detail('company', id), open = opener(page);
  const raw = u => u && !/^https?:/.test(u) ? 'https://' + u : u;
  const ev = [
    ...d.rounds.map(r => ({ date: r.date, exact: r.exact, k: 'equity', t: r.kind === 'equity' || r.kind === 'undisclosed' ? (r.stage ? stageText(r.stage) : r.basis === 'form_d_total_sold' ? 'Raise reported on Form D' : 'Announced round') : notVenture[r.kind] || r.kind[0].toUpperCase() + r.kind.slice(1) + ' financing', amt: usd(r.amount),
      s: [r.investors.length ? r.investors.map(([i, n, rel]) => D.invById.has(i) ? `<a href="${href('investor/' + i)}">${esc(n)}</a>${rel === 'round_lead' ? ' (lead)' : ''}` : esc(n)).join(', ') : 'Investors not named', r.sources.map(x => `${src(x.url || x.source_url, x.type === 'formd' ? 'Form D' : 'announcement')}${r.sources.length > 1 && x.amount ? ` ${usd(x.amount)}` : ''}`).join(', ') + (r.sources.length > 1 ? '. Same money, counted once' : ''), r.why ? `Not counted as equity raised. ${esc(r.why)} (${src(r.why_url, 'why')})` : ''] })),
    ...d.grants.map(g => ({ date: g.date, exact: g.exact, k: 'grant', t: g.label, amt: usd(g.amount), s: [esc(g.title || ''), src(g.url)] })),
    ...d.programs.map(p => ({ date: p.year ? p.year + '-01-01' : null, exact: 2, k: 'program', t: p.label, s: [src(p.url)] })),
    ...d.exits.map(x => ({ date: x.date, exact: x.exact, k: 'exit', t: x.label, amt: x.amount ? usd(x.amount) : '', s: [src(x.url)] })),
  ].sort((a, b) => (b.date || '').localeCompare(a.date || ''));
  const moved = d.locations.filter((l, i, a) => l.dated && (!i || a[i - 1].state !== l.state));
  const now = d.current && d.current.state && d.current.state !== 'TX' ? [d.current.city, d.current.state.length === 2 && !/^(LV|FI|GB|UK|CH|SE|DK|FR|NL|IE|SG|JP|KR|AU)$/.test(d.current.state) ? d.current.state : new Intl.DisplayNames('en', { type: 'region' }).of(d.current.state)].filter(Boolean).join(', ') : '';
  const sim = similar(c), kind = group(d.investors.filter(x => x.id), x => x.id);
  page.innerHTML = `<div class="crumbs"><a href="${href('startups')}">Startups</a> / ${esc(metroName(c.metroKey))}</div>
  <div class="profile"><div>
    <h1>${esc(c.name)}</h1><div class="where">${c.addr ? `${esc(c.addr)} <a href="#/map?at=${c.id}">Show on map</a> <span class="src">(${src(c.addr_url, c.addr_src)})</span>` : c.labelName === 'LEFT_TEXAS' ? esc(`${now ? `${now}. ` : ''}Earlier in ${[c.city, 'Texas'].filter(Boolean).join(', ')}`) : esc([c.city, 'Texas'].filter(Boolean).join(', '))}${!c.addr && c.was && c.labelName !== 'LEFT_TEXAS' ? ` <span class="src">Last filed from ${esc(c.was[2])} (${src(c.was[4], c.was[3])}). <a href="#/map?at=${c.id}">Show on map</a></span>` : ''} ${badge(c)} ${c.status && !(c.labelName === 'LEFT_TEXAS' && c.statusName === 'moved_out') ? `<span class="tag">${esc(statusLabel[c.statusName])}</span>` : ''}${c.moved_in ? '<span class="tag">Moved to Texas</span>' : ''}${D.also.has(c.id) ? ` <span class="src">Also ${esc(D.also.get(c.id).join(', '))}</span>` : ''}</div>
    <div class="starrow">${starBtn('startup', c.id, c.name)}</div>
    ${d.description ? `<p class="desc">${esc(tidy(d.description))}</p><div class="src">${{ federal_awards: 'Title of a federal award', read: 'Summary of' }[d.description_family] || 'As described on'} ${src(d.description_source, d.description_family === 'federal_awards' ? 'see award data' : 'this page')}</div>` : '<p class="src" style="margin-top:12px">No public description found yet.</p>'}
    <div style="margin-top:10px">${c.inds.map(i => `<a class="tag" href="${href('industries', { i: D.industries[i].key })}">${esc(indName(i))}</a>`).join('')}</div>
    ${c.labelName === 'LEFT_TEXAS' ? '' : context(companyFacts(c))}
    ${climb(c, innerWidth < 700 ? {} : { w: 640, h: 190 })}
    ${benchHtml(c, (k, t) => `<button class="num" data-rec="bench.${k}">${t}</button>`, innerWidth < 700 ? innerWidth - 32 : 800)}
    <figure class="minisky" hidden><div data-sky></div></figure>
    <section><h2>Timeline <span class="c">${ev.length} dated fact${ev.length === 1 ? '' : 's'}</span></h2><ol class="tl">${ev.map(e => `<li><span class="when">${dateText(e)}</span><span class="mk ${e.k}"></span><span class="what"><b>${esc(e.t)}</b><span class="sub"> ${e.s.filter(Boolean).join(' · ')}</span></span><span class="amt">${esc(e.amt || '')}</span></li>`).join('') || '<li><span></span><span></span><span class="what">No dated events in the sources read so far.</span></li>'}</ol></section>
    ${d.investors.length ? `<section><h2>Investors and programs <span class="c">${kind.size}</span></h2><div class="kv-list">${[...kind].map(([i, xs]) => `<a href="${href('investor/' + i)}"><b>${esc(xs[0].name)}</b><span>${[...new Set(xs.map(x => REL[x.relation]))].join(', ')}</span></a>`).join('')}</div>${c.rounds.some(usable) ? `<p class="more"><a href="#/path/startup:${encodeURIComponent(c.id)}">Trace a path from here to an investor or another startup</a></p>` : ''}</section>` : ''}
    <section><h2>Where it has been <span class="c">as stated in filings, awards and listings</span></h2><ol class="tl">${d.locations.slice(-8).reverse().map(l => `<li><span class="when">${l.dated ? day(l.date) : 'undated'}</span><span class="mk loc"></span><span class="what">${esc([l.city, l.state].filter(Boolean).join(', '))}<span class="sub"> ${BASIS[l.basis] || ''} · ${src(l.url, l.source)}</span></span></li>`).join('')}</ol></section>
  </div><aside>
    <div class="side-card"><dl><dt>Equity raised</dt><dd>${c.equity ? usd(c.equity) : d.undated?.equity ? 'none with a date' : 'none found'}</dd>${d.undated?.equity ? `<dt>Equity with no date, not in the total</dt><dd>${usd(d.undated.equity)}</dd>` : ''}${c.unstated ? `<dt>Kind not stated</dt><dd>${usd(c.unstated)}</dd>` : ''}${d.undated?.unstated ? `<dt>Kind and date not stated</dt><dd>${usd(d.undated.unstated)}</dd>` : ''}<dt>Awards</dt><dd>${c.grants ? usd(c.grants) : 'none found'}</dd><dt>Founded</dt><dd>${c.founded || 'not known'}</dd><dt>First seen here</dt><dd>${c.first_seen || 'undated'}</dd><dt>Website</dt><dd>${c.domain ? src('https://' + c.domain, c.domain) : 'not known'}</dd></dl></div>
    <div class="side-card"><h3>Why it is here</h3><ul>${d.reasons.map(r => `<li>${esc(plain(r).replace(/\bsec\b/g, 'SEC filing').replace(/\bform d\b/gi, 'Form D').replace(/\bsbir\b/gi, 'SBIR'))}</li>`).join('')}</ul></div>
    <details class="side-card"><summary><h3>Records merged into this profile <span class="muted">${d.evidence.length}</span></h3></summary><ul>${d.evidence.map(e => `<li>${src(e.url, e.source)}: “${esc(e.seen_as)}”${e.where ? ', ' + esc(e.where) : ''}</li>`).join('')}</ul></details>
    ${d.conflicts.length ? `<div class="side-card"><h3>Sources disagree</h3><ul>${d.conflicts.map(k => `<li>${{ hq: 'Headquarters', founded_year: 'Founding year', website: 'Website' }[k.attribute] || esc(k.attribute)}: showing <b>${esc(k.shown)}</b>. Also seen: ${[...new Set(k.candidates.map(x => String(x.value)))].filter(v => v !== String(k.shown)).slice(0, 4).map(esc).join('; ') || 'older entries'}.</li>`).join('')}</ul></div>` : ''}
    <div class="side-card"><h3>Similar tracked startups</h3><div class="kv-list">${sim.map(x => `<a href="${href('startup/' + x.id)}"><b>${esc(x.name)}</b><span>${esc(x.city || '')}</span></a>`).join('')}</div></div>
    <p class="citerow"><a class="btn" href="${esc(report(c.name, c.id))}" target="_blank" rel="noopener">Suggest a correction</a></p></aside></div>`;
  here = c; was = bare(); page.addEventListener('click', e => { const b = e.target.closest('[data-rec]'); if (b) openRec(b.dataset.rec); }); showRec();
  sky(page, { company: c });
}
// its place in the night sky; the figure stays hidden when there is nothing to draw
function sky(page, what) { const f = page.querySelector('.minisky'); if (!f) return; f.hidden = false; if (!miniSky(f.querySelector('[data-sky]'), what)) f.hidden = true; }
// a description cut off mid-word ends at its last whole sentence, or failing that its last whole word
const tidy = s => { s = (s || '').trim(); if (!/(\.\.\.|…)$/.test(s)) return s; const body = s.replace(/(\.\.\.|…)$/, ''), stop = Math.max(body.lastIndexOf('. '), body.lastIndexOf('! '), body.lastIndexOf('? ')); return stop > 80 ? body.slice(0, stop + 1) : body.replace(/[\s,;:]+\S*$/, '') + '…'; };
const plain = r => r.replace(/^T1 pass: Texas HQ supported by .*?: (.*)$/, (_, f) => 'Texas HQ stated by: ' + f.replace(/_/g, ' ')).replace(/^T1 inferred: /, 'Texas HQ inferred: ').replace(/^T2 pass: founded/, 'Founded').replace(/^T2 pass: first seen/, 'First seen').replace(/^T2 unknown: /, 'Age: ').replace(/^T3 pass: /, 'Operating company: ').replace(/^T4 pass: (.*)$/, (_, s) => 'Signals: ' + s.split(', ').map(x => (signalLabel[x] || x).toLowerCase()).join('; ')).replace(/^Label: \w+ (—|because) ?/, (m, w) => w === '—' ? 'Label: ' : 'Label: unconfirmed because ');
function similar(c) {
  const words = s => new Set((s || '').toLowerCase().match(/[a-z]{5,}/g) || []); const w = words(c.desc);
  return D.companies.filter(x => x !== c && x.label < 2 && x.inds.some(i => c.inds.includes(i))).map(x => { let s = x.inds.filter(i => c.inds.includes(i)).length * 2 + (x.inds[0] === c.inds[0] ? 2 : 0) + (x.metro === c.metro ? 1 : 0); for (const t of words(x.desc)) if (w.has(t)) s += 1.5; s += x.investors.filter(i => c.investors.includes(i)).length * 1.5; return [s, x]; }).sort((a, b) => b[0] - a[0] || b[1].equity - a[1].equity).slice(0, 6).map(x => x[1]);
}
function showRec() { const k = recKey(), o = k?.startsWith('bench.') && here && benchOpen(here, k.slice(6)); if (!o) return shut(); records(o[0], here.name, o[1], { key: k, note: o[2], groups: o[3] }); }
export function leave() { here = null; shut(); }
export const update = async (main, id) => { if (here?.id === id && bare() === was) return showRec(); const y = main.scrollTop; main.innerHTML = ''; await render(main, id); main.scrollTop = y; };
