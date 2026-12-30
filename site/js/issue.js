// A weekly issue as data: reads the file it was set in, and says it in words. No page code here, so the tests and the
// text for an email use the same lines as the page.
import { single } from './fundlist.js';

const RAISE = new Set(['equity', 'undisclosed', 'mixed']);
export const KIND = { equity: 'equity', undisclosed: 'kind not stated', mixed: 'equity and debt', debt: 'debt', grant: 'grant', listed_sale: 'sale by a listed company', tax_equity: 'tax equity for projects', no_new_money: 'no new money', outside_texas: 'raised outside Texas', unconfirmed_amount: 'amount not confirmed' };
const STAGE = { 'pre-seed': 'Pre-seed', seed: 'Seed', growth: 'Growth', extension: 'Extension' };
export const stage = s => !s || s === 'unstated' ? '' : STAGE[s] || s.replace(/-/g, ' ').replace(/^series (\w)/, (m, x) => 'Series ' + x.toUpperCase()).replace(/^\w/, c => c.toUpperCase());
export const usd = n => { const a = Math.abs(n); return a >= 1e9 ? `$${(n / 1e9).toFixed(1).replace(/\.0$/, '')}B` : a >= 1e6 ? `$${(n / 1e6).toFixed(a >= 1e8 ? 0 : 1).replace(/\.0$/, '')}M` : a >= 1e3 ? `$${Math.round(n / 1e3)}K` : `$${Math.round(n)}`; };
export const num = n => Math.round(n).toLocaleString('en-US');
const at = s => new Date(s + 'T12:00:00Z'), fmt = (s, o) => at(s).toLocaleDateString('en-US', { timeZone: 'UTC', ...o });
export const short = s => fmt(s, { month: 'short', day: 'numeric' }), long = s => fmt(s, { month: 'long', day: 'numeric', year: 'numeric' });
// "December 21 to 27, 2026", "June 29 to July 5, 2026", "December 29, 2025 to January 4, 2026"
export const span = (a, b) => a.slice(0, 4) !== b.slice(0, 4) ? `${long(a)} to ${long(b)}` : `${fmt(a, { month: 'long', day: 'numeric' })} to ${a.slice(5, 7) === b.slice(5, 7) ? +b.slice(8) : fmt(b, { month: 'long', day: 'numeric' })}, ${b.slice(0, 4)}`;
const day = 864e5, iso = t => new Date(t).toISOString().slice(0, 10);
export const shift = (s, n) => iso(at(s).getTime() + n * day);
// the issue that covers a day: the Monday after the week it falls in; a Monday is taken as the date of an issue
export const issueOf = s => shift(s, (8 - at(s).getUTCDay()) % 7);
export const host = u => { try { return new URL(u).hostname.replace(/^www\./, ''); } catch { return ''; } };
export const source = ([k, u]) => k === 'formd' ? 'Form D' : host(u);

let idx; const files = new Map(), lists = new Map();
const get = u => fetch(u).then(r => { if (!r.ok) throw new Error(u); return r.json(); });
export const loadIndex = () => idx ||= get('data/issues/index.json').then(d => ({ as_of: d.as_of, rows: d.rows.map(r => Object.fromEntries(d.cols.map((c, i) => [c, r[i]]))) }));
const file = y => files.get(y) || files.set(y, get(`data/issues/${y}.json`)).get(y);
export async function loadIssue(id) { const f = await file(id.slice(0, 4)), i = f.issues.find(x => x.issue === id); return i && parts(i, f); }
// every change to the record between two issues, only when a reader opens one of its counts
export const loadChanges = id => lists.get(id) || lists.set(id, get(`data/issues/changes-${id}.json`)).get(id);

export function parts(i, f) {
  const name = v => f.investors[v] || v, raised = i.rounds.filter(r => RAISE.has(r.kind)), sum = k => raised.filter(r => r.kind === k).reduce((t, r) => t + (r.amount || 0), 0);
  return { month: [], ...i, now: f.as_of, name, raised, other: i.rounds.filter(r => !RAISE.has(r.kind)), equity: sum('equity'), unstated: sum('undisclosed') + sum('mixed'), late: i.to > (i.formd_through || ''), whole: i.funds.filter(x => !single(x.name)), deals: i.funds.filter(x => single(x.name)) };
}
// "October 2026", for the raises whose source gives no day
export const monthOf = p => fmt(p.month[0].date, { month: 'long', year: 'numeric' });
export const who = (r, name, link = name) => [r.lead.length ? `led by ${r.lead.map(link).join(', ')}` : '', r.inv.length ? `${r.lead.length ? 'with ' : ''}${r.inv.map(link).join(', ')}` : ''].filter(Boolean).join(', ');
export const what = r => [stage(r.stage), r.kind === 'equity' ? '' : KIND[r.kind] || r.kind].filter(Boolean).join(', ');
export const sold = f => f.amount ? `${usd(f.amount)} sold` : '$0 sold', sought = f => f.target ? `${usd(f.target)} sought` : '';
const plural = (n, w) => `${num(n)} ${n === 1 ? w : w + 's'}`;
export { plural };

// what is different today about one thing the issue printed
export function change(c) {
  const { old: a, new: b, how: [h] } = c; if (h === 'gone') return 'no longer on record'; if (h === 'added') return 'added';
  const out = []; if (c.how.includes('amount')) out.push(`${a.amount == null ? 'no amount' : usd(a.amount)} → ${b.amount == null ? 'no amount' : usd(b.amount)}`); if (c.how.includes('kind')) out.push(`${KIND[a.kind]} → ${KIND[b.kind]}`); if (c.how.includes('date')) out.push(`${short(a.date)} → ${long(b.date)}`); if (c.how.includes('investors')) out.push('investors changed'); return out.join(', ');
}

// the whole issue as plain text, for the body of an email
export function text(p, link) {
  const out = [`Texas startups, ${span(p.from, p.to)}`, ''], line = (...x) => x.filter(Boolean).join(', '), src = r => r.src.map(s => s[1]).join(' ');
  out.push([plural(p.raised.length, 'round'), p.equity ? `${usd(p.equity)} equity` : '', p.unstated ? `${usd(p.unstated)} mixed or not stated` : '', plural(p.exits.length, 'exit'), plural(p.whole.length, 'fund'), plural(p.first.length, 'new startup')].filter(Boolean).join(', ') + '.'); if (p.late) out.push(`SEC filings read through ${long(p.formd_through)}.`);
  const part = (t, rows, f) => rows.length && out.push('', t.toUpperCase(), ...rows.map(r => `- ${f(r)}\n  ${src(r)}`)), money = r => r.amount == null ? 'amount not stated' : usd(r.amount);
  part('Rounds', p.raised, r => line(`${r.name} (${r.city || 'Texas'})`, money(r), what(r), who(r, p.name), short(r.date))); if (p.month.length) part(`${monthOf(p)}, day not given`, p.month, r => line(`${r.name} (${r.city || 'Texas'})`, money(r), what(r), who(r, p.name))); part('Exits', p.exits, r => line(`${r.name} (${r.city || 'Texas'})`, r.label, r.amount ? usd(r.amount) : '', short(r.date)));
  part('New startups', p.first, r => line(`${r.name} (${r.city || 'Texas'})`, r.via === 'award' ? `${money(r)} award` : money(r), short(r.date))); part('Funds', p.whole, f => line(`${f.name}${f.city ? ` (${f.city})` : ''}`, sold(f), sought(f), short(f.date)));
  part('Other filings', p.other, r => line(`${r.name} (${r.city || 'Texas'})`, money(r), KIND[r.kind], short(r.date))); part('Awards', p.awards, r => line(`${r.name} (${r.city || 'Texas'})`, money(r), r.agency, short(r.date)));
  if (p.finding) out.push('', 'FINDING', `- ${p.finding.headline}`);
  if (p.since.length) out.push('', `CHANGED SINCE ${long(p.set).toUpperCase()}`, ...p.since.map(c => `- ${(c.new || c.old).name}: ${change(c)}`));
  out.push('', link); return out.join('\n');
}
