// One startup, opened in place beside the sky: its raises climbing a dated line to where its star stands, the sums
// by kind, and who is on record. Used by Tonight, Explore and the startup page. Needs every record (core.js).
import { D, day, esc, indName, metroName, num, stageName, sum, usd } from './core.js';
import { LO, lv } from './sky.js';
import { py } from './stage.js';
import { sourced } from './records.js';
import { citeBtn } from './cite.js';
import { starBtn } from './star.js';

const STATUS = { active: 'No exit found', acquired: 'Acquired', public: 'Went public', shut_down: 'Closed', moved_out: 'HQ left Texas', exited: 'Listed as exited' };
const plural = (n, w) => `${num(n)} ${n === 1 ? w : w + 's'}`, site = u => /^https?:/.test(u || '') ? u : '';
const T = d => Date.parse(d + 'T00:00:00Z'), MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'], my = d => `${MON[+d.slice(5, 7) - 1]} ${d.slice(0, 4)}`;
// the equity raises that can be drawn: dated, with an amount, oldest first, each with the running total
export function steps(c) { let t = 0; return c.rounds.filter(r => r.kind === 'equity' && r.amount && r.date && r.date <= D.meta.as_of).sort((a, b) => a.date.localeCompare(b.date)).map(r => ({ r, date: r.date, amount: r.amount, total: t += r.amount })); }
export const kinds = c => { const rs = c.rounds.filter(r => !r.date || r.date <= D.meta.as_of); return { eq: rs.filter(r => r.kind === 'equity'), un: rs.filter(r => r.kind === 'undisclosed'), debt: rs.filter(r => r.kind === 'debt'), mixed: rs.filter(r => r.kind === 'mixed') }; };

// The climbing line: across is the date, up is equity raised so far on the sky's own log scale. Each step is one raise.
export function climb(c, { w = 352, h = 168 } = {}) {
  const st = steps(c); if (!st.length) return '';
  const k = kinds(c), left = k.eq.length - st.length, L = 44, R = 14, top = 16, bot = h - 24, t0 = T(st[0].date), t1 = Math.max(T(D.meta.as_of), t0 + 864e5), span = Math.max(t1 - t0, 200 * 864e5), lead = span * .06;
  const lo = Math.min(Math.log10(st[0].total) - .45, Math.log10(st.at(-1).total) - 1), hi = Math.log10(st.at(-1).total) + .12, X = t => L + (t - t0 + lead) / (span + lead) * (w - L - R), Y = v => bot - (Math.log10(v) - lo) / (hi - lo) * (bot - top);
  // plain construction: a flat run to each date, then a riser to the new total
  let d = '', y = bot; for (const s of st) { const x = X(T(s.date)).toFixed(1); d += `${d ? 'L' : 'M'}${x} ${y.toFixed(1)}`; y = Y(s.total); d += `L${x} ${y.toFixed(1)}`; } d += `L${X(t1).toFixed(1)} ${y.toFixed(1)}`;
  const ticks = []; for (let e = Math.ceil(lo); e <= Math.floor(hi); e++) ticks.push(10 ** e); if (!ticks.length) ticks.push(st.at(-1).total);
  const y0 = +st[0].date.slice(0, 4), y1 = +D.meta.as_of.slice(0, 4), every = Math.max(1, Math.ceil((y1 - y0 + 1) / 5)), years = []; for (let yv = y0 + 1; yv <= y1; yv += every) years.push(yv);
  // name the raises that have room: the largest first, never two labels on top of each other
  const taken = st.map(s => { const x = X(T(s.date)); return [x - 1, Y(s.total) - 2, x + 1, bot]; }), lab = [];
  for (const s of [...st].sort((a, b) => b.amount - a.amount)) { const x = X(T(s.date)), yy = Y(s.total), text = `${usd(s.amount)}, ${my(s.date)}`, tw = text.length * 6.2; let done = false;
    for (const [bx, by] of [[x + 8, yy - 7], [x - 8 - tw, yy - 7], [x + 8, yy + 15], [x - 8 - tw, yy + 15]]) { const b = [bx - 2, by - 11, bx + tw + 2, by + 4]; if (done || b[0] < L - 4 || b[2] > w || b[1] < 0 || b[3] > bot - 2 || taken.some(q => b[0] < q[2] && b[2] > q[0] && b[1] < q[3] && b[3] > q[1])) continue; taken.push(b); lab.push(`<text x="${bx.toFixed(1)}" y="${by.toFixed(1)}">${esc(text)}</text>`); done = true; }
    if (lab.length >= 5) break; }
  const end = st.at(-1), said = `Equity raised by ${c.name}, raise by raise: ${st.map(s => `${usd(s.amount)} in ${my(s.date)}`).join(', ')}. ${usd(end.total)} in all.`;
  return `<figure class="climb"><svg viewBox="0 0 ${w} ${h}" role="img" aria-label="${esc(said)}"><g class="ax">${ticks.map(v => `<line x1="${L}" x2="${w - R}" y1="${Y(v).toFixed(1)}" y2="${Y(v).toFixed(1)}"/><text x="${L - 8}" y="${(Y(v) + 4).toFixed(1)}" text-anchor="end">${usd(v)}</text>`).join('')}<line class="base" x1="${L}" x2="${w - R}" y1="${bot}" y2="${bot}"/>${years.map(yv => `<line class="base" x1="${X(T(yv + '-01-01')).toFixed(1)}" x2="${X(T(yv + '-01-01')).toFixed(1)}" y1="${bot}" y2="${bot + 4}"/><text x="${X(T(yv + '-01-01')).toFixed(1)}" y="${bot + 17}" text-anchor="middle">${yv}</text>`).join('')}</g>
    <path class="line" d="${d}"/>${st.map(s => `<circle cx="${X(T(s.date)).toFixed(1)}" cy="${Y(s.total).toFixed(1)}" r="3"><title>${esc(`${day(s.date)}: ${usd(s.amount)}, ${usd(s.total)} so far`)}</title></circle>`).join('')}<circle class="now" cx="${X(t1).toFixed(1)}" cy="${Y(end.total).toFixed(1)}" r="4.5"/><g class="lab">${lab.join('')}</g></svg>
    <figcaption>Each step is one equity raise; the height is the total so far, on the sky’s own scale. The line ends where its star stands, at ${usd(end.total)}.${left > 0 ? ` ${plural(left, 'equity round')} with no date or no amount ${left === 1 ? 'is' : 'are'} not drawn.` : ''}</figcaption></figure>`;
}
// The same raises drawn in the sky itself, as a ladder under the star.
export const trail = (c, star) => { const st = steps(c); if (st.length < 1 || !star) return null; return (e, P) => { const x = Math.round(star.x) + .5; if (!(star.a > .01) || star.put) return; const g = P.g, foot = py(LO); g.globalAlpha = e * .9; P.line(x, foot, x, py(lv(st.at(-1).total)) + (star.r || 3) + 5, '--star', 1); let last = 1e9; for (const s of st) { const y = Math.round(py(lv(s.total))) + .5; if (s !== st.at(-1)) P.line(x - 4, y, x + 4, y, '--star', 1.2); if (last - y > 13 && s !== st.at(-1)) { P.text(s.date.slice(0, 4), x - 9, y, { size: 12, color: '--ink-2', align: 'right', halo: true }); last = y; } } g.globalAlpha = 1; }; };

const roundItem = r => ({ name: r.co.name, href: `#/startup/${r.co.id}`, meta: [day(r.date), r.stage !== 'unstated' && stageName(r.stage), r.kind === 'undisclosed' ? 'kind not stated by the source' : r.kind === 'equity' ? '' : r.kind].filter(Boolean).join(', '), amount: r.amount ? usd(r.amount) : 'not stated', n: r.amount ?? null, url: r.url, rk: r.date ? `${r.co.id}|${r.date}` : null });
export const roundItems = (rs, by = 'date') => [...rs].sort(by === 'date' ? (a, b) => (b.date || '').localeCompare(a.date || '') || (b.amount || 0) - (a.amount || 0) : (a, b) => (b.amount || 0) - (a.amount || 0) || (b.date || '').localeCompare(a.date || '')).map(roundItem);
// what a card's figures open
export function cardRecords(c, which) {
  const k = kinds(c); if (which === 'eq') return [`${c.name}: equity rounds`, 'Each amount is a whole round. A round in two sources counts once.', roundItems(k.eq)];
  if (which === 'un') return [`${c.name}: money of a kind the source does not state`, 'Announced sums whose source says neither equity nor debt. They stand beside equity and are never added to it.', roundItems(k.un)];
  if (which === 'aw') return [`${c.name}: public awards`, 'Grants and contracts, never added to equity.', [...c.grantRows].sort((a, b) => (b.date || '').localeCompare(a.date || '')).map(g => ({ name: g.agencyName || 'Award', meta: [day(g.date), g.sub].filter(Boolean).join(', '), amount: g.amount ? usd(g.amount) : 'not stated', n: g.amount ?? null }))];
  return null;
}
// extra: html placed after the place line; backer: v => html after an investor's name
export function cardHtml(c, S, { note = '', backer = () => '', compact = false } = {}) {
  const k = kinds(c), rs = c.rounds.filter(r => !r.date || r.date <= D.meta.as_of).sort((a, b) => (b.date || '').localeCompare(a.date || '')), inv = [...new Set(c.links.map(l => l.inv))].sort((a, b) => b.n_tx - a.n_tx), unAmt = sum(k.un, r => r.amount);
  const srcOf = r => sourced(S, r.date ? `${c.id}|${r.date}` : null, r.amount ?? null, site(r.url)).map(l => `<a href="${esc(l.url)}" target="_blank" rel="noopener">${esc(l.label)}${l.other && l.a != null ? ` says ${usd(l.a)}` : ''}</a>`).join(' ');
  return `<button class="close" data-shut aria-label="Close">×</button><h2 tabindex="-1">${esc(c.name)}</h2><p class="where">${esc([c.city || metroName(c.metroKey), ...c.inds.slice(0, 2).map(indName)].join(', '))}${c.status ? `. ${STATUS[c.statusName]}` : ''} ${c.label ? `<span class="soft">${{ LIKELY: 'Likely a startup', UNCONFIRMED: 'Not confirmed as a startup' }[c.labelName]}</span>` : ''}</p>${note}<p class="desc" hidden></p>
    ${climb(c)}
    <dl><dt>Equity raised</dt><dd>${c.equity ? `<button class="num" data-card="eq">${usd(c.equity)}</button> in ${plural(k.eq.length, 'round')}` : k.eq.length ? `<button class="num" data-card="eq">${plural(k.eq.length, 'round')}</button>, amount not stated` : 'no equity round found'}</dd>${k.un.length ? `<dt>Kind not stated</dt><dd><button class="num" data-card="un">${unAmt ? usd(unAmt) : plural(k.un.length, 'round')}</button>${unAmt ? ` in ${plural(k.un.length, 'round')}` : ''}, beside equity and not in it</dd>` : ''}${k.debt.length ? `<dt>Debt</dt><dd>${sum(k.debt, r => r.amount) ? usd(sum(k.debt, r => r.amount)) : 'amount not stated'}</dd>` : ''}${c.grantRows.length ? `<dt>Public awards</dt><dd><button class="num" data-card="aw">${usd(c.grants)}</button> in ${plural(c.grantRows.length, 'award')}</dd>` : ''}<dt>First seen</dt><dd>${c.first_seen || 'not known'}</dd></dl>
    ${rs.length && !compact ? `<h3>Rounds</h3><ol class="rounds">${rs.slice(0, 4).map(r => `<li><span>${day(r.date)}</span><b>${r.amount ? usd(r.amount) : 'amount not stated'}</b><em>${[r.kind === 'undisclosed' ? 'Kind not stated' : r.kind === 'equity' ? '' : r.kind === 'mixed' ? 'Equity and debt together' : r.kind[0].toUpperCase() + r.kind.slice(1), r.stage !== 'unstated' ? stageName(r.stage) : ''].filter(Boolean).join(', ')} ${srcOf(r)}</em></li>`).join('')}</ol>${rs.length > 4 ? `<p class="soft">${rs.length - 4} more in the full record</p>` : ''}` : ''}
    <h3>Investors on record</h3>${inv.length ? `<ul class="backers">${inv.slice(0, 6).map(v => `<li><a href="#/investor/${v.id}">${esc(v.name)}</a>${backer(v)}</li>`).join('')}</ul>${inv.length > 6 ? `<p class="soft">${inv.length - 6} more in the full record</p>` : ''}` : '<p class="soft">None. A Form D filing never names investors.</p>'}
    <p class="acts"><a class="btn" href="#/startup/${c.id}">Full record and sources</a>${starBtn('startup', c.id, c.name)}${citeBtn()}</p>`;
}
// what "Cite this" copies for one startup
export function cardCite(c, link) {
  const k = kinds(c), st = steps(c), un = sum(k.un, r => r.amount), place = c.city || metroName(c.metroKey);
  return { sentence: `${c.name}, ${place}, Texas: ${c.equity ? `${usd(c.equity)} in tracked equity across ${plural(k.eq.length, 'round')}${st.length ? `, from ${my(st[0].date)} to ${my(st.at(-1).date)}` : ''}` : k.eq.length ? `${plural(k.eq.length, 'equity round')} on record, amount not stated` : 'no equity round found in the sources read'}.`,
    numbers: [c.equity ? `equity ${usd(c.equity)} (${Math.round(c.equity).toLocaleString('en-US')} dollars)` : '', un ? `beside it, ${usd(un)} of a kind the source does not state, not counted as equity` : '', c.grants ? `public awards ${usd(c.grants)}, never added to equity` : ''],
    counted: 'Announced rounds and SEC Form D filings (the notice a company files after selling shares privately). A raise that appears in both counts once. Unknown amounts stay unknown.',
    sources: [...new Set(c.rounds.map(r => site(r.url)).filter(Boolean))].slice(0, 6), asOf: D.meta.as_of, link };
}
