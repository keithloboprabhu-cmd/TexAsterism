// Startup and investor profiles.
import { miniSky } from './sky.js';
import { companyFacts, investorFacts } from '../insights.js';
const context = fs => fs.length ? `<section class="context"><h2>In context</h2><ul>${fs.map(x => `<li>${esc(x)}</li>`).join('')}</ul></section>` : '';
import { D, HASH, REPO, badge, coLink, day, detail, esc, group, href, indName, invLink, metroName, notVenture, num, safeUrl, signalLabel, stageName, statusLabel, sum, typeLabel, usd } from '../core.js';
import { bars, dataTable, openLedger, opener } from '../ui.js';

const src = (u, t = 'source') => u ? `<a href="${safeUrl(u)}" target="_blank" rel="noopener">${esc(t)}</a>` : '';
const REL = { portfolio: 'Portfolio page', cohort: 'Program', round_participant: 'Joined a round', round_lead: 'Led a round' };
const BASIS = { stated_hq: 'stated headquarters', listing: 'listed on a page', award_address: 'award address', filing_address: 'SEC filing address' };
export function report(name, id) {
  const body = `Record: ${name} (${id})\nPage: ${location.href}\n\nWhat is wrong:\n\nWhat it should say:\n\nPublic source (link):\n`;
  return `${REPO}/issues/new?title=${encodeURIComponent('Correction: ' + name)}&labels=correction&body=${encodeURIComponent(body)}`;
}
export async function render(main, id) {
  const page = document.createElement('div'); page.className = 'page'; main.append(page);
  if (HASH().path.startsWith('investor/')) return investor(page, id);
  const c = D.byId.get(id); if (!c) { page.innerHTML = '<div class="empty">That company is not in this build. It may have been merged with another record or no longer meets the definition.</div>'; return; }
  document.title = `${c.name} · Asterism`; const d = await detail('company', id), open = opener(page);
  const raw = u => u && !/^https?:/.test(u) ? 'https://' + u : u;
  const ev = [
    ...d.rounds.map(r => ({ date: r.date, k: 'equity', t: r.kind === 'equity' || r.kind === 'undisclosed' ? (r.stage ? r.stage.replace(/-/g, ' ').replace(/^\w/, m => m.toUpperCase()) + ' round' : r.basis === 'form_d_total_sold' ? 'Raise reported on Form D' : 'Announced round') : notVenture[r.kind] || r.kind[0].toUpperCase() + r.kind.slice(1) + ' financing', amt: usd(r.amount),
      s: [r.investors.length ? r.investors.map(([i, n, rel]) => D.invById.has(i) ? `<a href="${href('investor/' + i)}">${esc(n)}</a>${rel === 'round_lead' ? ' (lead)' : ''}` : esc(n)).join(', ') : 'Investors not named', r.sources.map(x => `${src(x.url || x.source_url, x.type === 'formd' ? 'Form D' : 'announcement')}${r.sources.length > 1 && x.amount ? ` ${usd(x.amount)}` : ''}`).join(', ') + (r.sources.length > 1 ? '. Same money, counted once' : ''), r.why ? `Not counted as equity raised. ${esc(r.why)} (${src(r.why_url, 'why')})` : ''] })),
    ...d.grants.map(g => ({ date: g.date, k: 'grant', t: g.label, amt: usd(g.amount), s: [esc(g.title || ''), src(g.url)] })),
    ...d.programs.map(p => ({ date: p.year ? p.year + '-01-01' : null, yearOnly: true, k: 'program', t: p.label, s: [src(p.url)] })),
    ...d.exits.map(x => ({ date: x.date, k: 'exit', t: x.label, amt: x.amount ? usd(x.amount) : '', s: [src(x.url)] })),
  ].sort((a, b) => (b.date || '').localeCompare(a.date || ''));
  const moved = d.locations.filter((l, i, a) => l.dated && (!i || a[i - 1].state !== l.state));
  const sim = similar(c), kind = group(d.investors.filter(x => x.id), x => x.id);
  page.innerHTML = `<div class="crumbs"><a href="${href('startups')}">Startups</a> / ${esc(metroName(c.metroKey))}</div>
  <div class="profile"><div>
    <h1>${esc(c.name)}</h1><div class="where">${c.addr ? `${esc(c.addr)} <a href="#/map?at=${c.id}">Show on map</a> <span class="src">(${src(c.addr_url, c.addr_src)})</span>` : esc([c.city, 'Texas'].filter(Boolean).join(', '))}${!c.addr && c.was ? ` <span class="src">Last filed from ${esc(c.was[2])} (${src(c.was[4], c.was[3])}). <a href="#/map?at=${c.id}">Show on map</a></span>` : ''} ${badge(c)} ${c.status ? `<span class="tag">${esc(statusLabel[c.statusName])}</span>` : ''}${c.moved_in ? '<span class="tag">Moved to Texas</span>' : ''}</div>
    ${d.description ? `<p class="desc">${esc(tidy(d.description))}</p><div class="src">${d.description_family === 'federal_awards' ? 'Title of a federal award' : 'As described on'} ${src(d.description_source, d.description_family === 'federal_awards' ? 'see award data' : 'this page')}</div>` : '<p class="src" style="margin-top:12px">No public description found yet.</p>'}
    <div style="margin-top:10px">${c.inds.map(i => `<a class="tag" href="${href('industries', { i: D.industries[i].key })}">${esc(indName(i))}</a>`).join('')}</div>
    ${context(companyFacts(c))}
    <figure class="minisky" hidden><div data-sky></div><figcaption>Where it sits among tracked startups: metros west to east, higher for more equity raised. <a href="${href('sky')}">Open the night sky</a></figcaption></figure>
    <section><h2>Timeline <span class="c">${ev.length} dated facts</span></h2><ol class="tl">${ev.map(e => `<li><span class="when">${e.yearOnly && e.date ? e.date.slice(0, 4) : day(e.date)}</span><span class="mk ${e.k}"></span><span class="what"><b>${esc(e.t)}</b><span class="sub"> ${e.s.filter(Boolean).join(' · ')}</span></span><span class="amt">${esc(e.amt || '')}</span></li>`).join('') || '<li><span></span><span></span><span class="what">No dated events in the sources read so far.</span></li>'}</ol></section>
    ${d.investors.length ? `<section><h2>Investors and programs <span class="c">${kind.size}</span></h2><div class="kv-list">${[...kind].map(([i, xs]) => `<a href="${href('investor/' + i)}"><b>${esc(xs[0].name)}</b><span>${[...new Set(xs.map(x => REL[x.relation]))].join(', ')}</span></a>`).join('')}</div></section>` : ''}
    <section><h2>Where it has been <span class="c">as stated in filings, awards and listings</span></h2><ol class="tl">${d.locations.slice(-8).reverse().map(l => `<li><span class="when">${l.dated ? day(l.date) : 'undated'}</span><span class="mk loc"></span><span class="what">${esc([l.city, l.state].filter(Boolean).join(', '))}<span class="sub"> ${BASIS[l.basis] || ''} · ${src(l.url, l.source)}</span></span></li>`).join('')}</ol></section>
  </div><aside>
    <div class="side-card"><dl><dt>Equity raised</dt><dd>${c.equity ? usd(c.equity) : d.undated?.equity ? 'none with a date' : 'none found'}</dd>${d.undated?.equity ? `<dt>Equity with no date, not in the total</dt><dd>${usd(d.undated.equity)}</dd>` : ''}${c.unstated ? `<dt>Kind not stated</dt><dd>${usd(c.unstated)}</dd>` : ''}${d.undated?.unstated ? `<dt>Kind and date not stated</dt><dd>${usd(d.undated.unstated)}</dd>` : ''}<dt>Awards</dt><dd>${c.grants ? usd(c.grants) : 'none found'}</dd><dt>Founded</dt><dd>${c.founded || 'not known'}</dd><dt>First seen here</dt><dd>${c.first_seen || 'undated'}</dd><dt>Website</dt><dd>${c.domain ? src('https://' + c.domain, c.domain) : 'not known'}</dd></dl></div>
    <div class="side-card"><h3>Why it is here</h3><ul>${d.reasons.map(r => `<li>${esc(plain(r).replace(/\bsec\b/g, 'SEC filing').replace(/\bform d\b/gi, 'Form D').replace(/\bsbir\b/gi, 'SBIR'))}</li>`).join('')}</ul></div>
    <details class="side-card"><summary><h3>Records merged into this profile <span class="muted">${d.evidence.length}</span></h3></summary><ul>${d.evidence.map(e => `<li>${src(e.url, e.source)}: “${esc(e.seen_as)}”${e.where ? ', ' + esc(e.where) : ''}</li>`).join('')}</ul></details>
    ${d.conflicts.length ? `<div class="side-card"><h3>Sources disagree</h3><ul>${d.conflicts.map(k => `<li>${{ hq: 'Headquarters', founded_year: 'Founding year', website: 'Website' }[k.attribute] || esc(k.attribute)}: showing <b>${esc(k.shown)}</b>. Also seen: ${[...new Set(k.candidates.map(x => String(x.value)))].filter(v => v !== String(k.shown)).slice(0, 4).map(esc).join('; ') || 'older entries'}.</li>`).join('')}</ul></div>` : ''}
    <div class="side-card"><h3>Similar tracked startups</h3><div class="kv-list">${sim.map(x => `<a href="${href('startup/' + x.id)}"><b>${esc(x.name)}</b><span>${esc(x.city || '')}</span></a>`).join('')}</div></div>
    <a class="btn" href="${esc(report(c.name, c.id))}" target="_blank" rel="noopener">Suggest a correction</a></aside></div>`;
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
async function investor(page, id) {
  const v = D.invById.get(id); if (!v) { page.innerHTML = '<div class="empty">That investor is not in this build.</div>'; return; }
  document.title = `${v.name} · Asterism`; const d = await detail('investor', id), open = opener(page);
  const cos = [...new Set(v.links.map(l => l.co))].filter(c => c.label < 2), rounds = [...new Set(v.links.map(l => l.roundRow).filter(Boolean))].sort((a, b) => (b.date || '').localeCompare(a.date || ''));
  const co = new Map(); cos.forEach(c => c.links.forEach(l => { if (l.inv !== v) { if (!co.has(l.inv)) co.set(l.inv, new Set()); co.get(l.inv).add(c); } }));
  const mates = [...co].sort((a, b) => b[1].size - a[1].size || a[0].name.localeCompare(b[0].name)).slice(0, 10);
  const byI = [...group(cos.flatMap(c => c.inds.map(i => [i, c])), x => x[0])].sort((a, b) => b[1].length - a[1].length).slice(0, 7), byM = [...group(cos, c => c.metroKey)].sort((a, b) => b[1].length - a[1].length).slice(0, 7);
  const listed = d.portfolio.length, known = d.portfolio.filter(p => p.hq).length;
  page.innerHTML = `<div class="crumbs"><a href="${href('investors')}">Investors</a> / ${esc(v.tx ? metroName(v.metroKey) : v.region === 'Unknown' ? 'Headquarters not known' : v.region)}</div>
  <div class="profile"><div><h1>${esc(v.name)}</h1><div class="where">${esc(typeLabel[v.typeName])}${v.addr ? ` · ${esc(v.addr)} <a href="#/map?at=${v.id}">Show on map</a> <span class="src">(${src(v.addr_url, v.addr_src)})</span>` : v.city ? ` · ${esc([v.city, v.state || v.country].filter(Boolean).join(', '))}` : ''} ${d.hq_url ? `<span class="src">(${src(d.hq_url, d.hq_basis === 'form_adv' ? 'SEC Form ADV' : 'own site')})</span>` : ''}</div>
    ${v.desc ? `<p class="desc">${esc(v.desc)}</p>` : ''}
    ${context(investorFacts(v))}
    <figure class="minisky" hidden><div data-sky></div><figcaption>Its tracked Texas startups, joined as a constellation: metros west to east, higher for more equity raised. <a href="${href('sky', { pin: v.id })}">Open in the night sky</a></figcaption></figure>
    <section><h2>Tracked Texas startups <span class="c">${cos.length}</span></h2><div data-t></div></section>
    ${rounds.length ? `<section><h2>Dated rounds <span class="c">${rounds.length}</span></h2><ol class="tl">${rounds.slice(0, 20).map(r => `<li><span class="when">${day(r.date)}</span><span class="mk equity"></span><span class="what"><b>${coLink(r.co)}</b><span class="sub"> ${r.stage === 'unstated' ? '' : esc(stageName(r.stage)) + ' · '}${r.leads.includes(v.i) ? 'led' : 'joined'} · ${src(r.url)}</span></span><span class="amt">${usd(r.amount)}</span></li>`).join('')}</ol><p class="src">Amounts are the size of the whole round, not this investor’s part.</p></section>` : ''}
  </div><aside><div class="side-card"><dl><dt>Stages</dt><dd>${esc(d.stages.join(', ').replace(/-/g, ' ')) || 'not stated'}</dd><dt>Sectors</dt><dd>${esc(d.sectors.slice(0, 6).join(', ')) || 'not stated'}</dd><dt>Founded</dt><dd>${d.founded_year || 'not known'}</dd><dt>Website</dt><dd>${v.website ? src(v.website, v.website.replace(/^https?:\/\/(www\.)?/, '').replace(/\/$/, '')) : 'not known'}</dd></dl></div>
    <div class="side-card"><h3>Coverage</h3><p class="src" style="font-size:12.5px">${d.portfolio_url ? `We read its portfolio page and found ${num(listed)} companies. ${num(known)} have a known headquarters, and ${num(cos.length)} are tracked Texas startups. The rest may include Texas companies we could not place.` : `We know this investor from news of rounds, so its real list of Texas deals is probably longer.`}</p></div>
    ${byI.length ? `<div class="side-card"><h3>By industry</h3>${bars(open, byI.map(([i, xs]) => ({ l: indName(i), v: xs.length, t: num(xs.length), open: () => openLedger('companies', xs.map(x => x[1]), `${v.name}: ${indName(i)}`) })), 'b')}</div><div class="side-card"><h3>By metro</h3>${bars(open, byM.map(([m, xs]) => ({ l: metroName(m), v: xs.length, t: num(xs.length), open: () => openLedger('companies', xs, `${v.name}: ${metroName(m)}`) })), 'b')}</div>` : ''}
    ${mates.length ? `<div class="side-card"><h3>Most often alongside</h3><div class="kv-list">${mates.map(([m, xs]) => `<a href="${href('investor/' + m.id)}"><b>${esc(m.name)}</b><span>${xs.size} shared</span></a>`).join('')}</div><p class="src">Backed the same company, not always in the same round.</p></div>` : ''}
    <a class="btn" href="${href('network/' + v.id)}">See its co-investors</a> <a class="btn" href="${esc(report(v.name, v.id))}" target="_blank" rel="noopener">Suggest a correction</a></aside></div>`;
  sky(page, { investors: [v] });
  dataTable(page.querySelector('[data-t]'), { name: 'portfolio-' + v.id, page: 25, sort: 2, rows: cos, cols: [{ label: 'Company', val: c => c.name, html: c => `${coLink(c)}<div class="d">${esc(c.desc || '')}</div>` }, { label: 'Where', val: c => c.city }, { label: 'Equity raised', val: c => c.equity, html: c => c.equity ? usd(c.equity) : '', num: true }, { label: 'First seen', val: c => c.first_seen, num: true, hide: true }] });
}
export const update = async (main, id) => { const y = main.scrollTop; main.innerHTML = ''; await render(main, id); main.scrollTop = y; };
