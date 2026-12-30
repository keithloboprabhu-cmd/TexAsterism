// Investor match: a founder says where, in what, at what stage and how much; the answer is the investors named in
// tracked equity rounds like that. A count of startups and a date, never a score.
import { D } from './core.js';
import { money, parse, says, withWords } from './ask.js';

const VAGUE = new Set(['unstated', 'other']), list = v => String(v || '').split('|').filter(Boolean);
// want: { metros[], inds[], stages[], size: {min, max, ask}, date: {from, to} } ; every part may be missing
export const band = n => ({ min: n / 2, max: n * 2, ask: n });
const skip = /^(around|about|roughly|approximately|invests?|investors?|who|backs?|funds?|like|we|need|looking|fits?)$/i;
export function readWant(text, V) {
  const p = withWords(parse(text.replace(/\b(needs?|looking for|leads?|who|can|backs?|backing|funds?|funding|finances?|invests?|investing|money|raising|raise)\b/gi, ' '), V), D), f = p.filters, w = {}, said = [], m = f.round || f.raised;
  if (f.metros) w.metros = f.metros; if (f.inds) w.inds = f.inds; if (f.words) w.words = f.words; const st = (f.stages || []).filter(s => !VAGUE.has(s)); if (st.length) w.stages = st; if (f.date) w.date = f.date;
  if (f.cities) { const ms = [...new Set(f.cities.map(n => { const m = new Map(); for (const c of D.companies) if (c.city === n && c.metroKey) m.set(c.metroKey, (m.get(c.metroKey) || 0) + 1); return [...m].sort((a, b) => b[1] - a[1])[0]?.[0]; }).filter(Boolean))]; if (ms.length && !w.metros) { w.metros = ms; said.push(`${f.cities.join(' and ')} was read as its whole metro area.`); } }
  if (m) { const lo = m.min ?? m.over, hi = m.max ?? m.under; if (lo != null && lo === hi) w.size = band(lo); else if (lo != null || hi != null) w.size = { min: lo ?? 0, max: hi ?? Infinity }; }
  return { want: w, unread: p.unread.map(u => u.text).filter(t => !t.split(/\s+/).every(x => skip.test(x))), said };
}
export const empty = w => !(w.metros || w.inds || w.words || w.stages || w.size);
export function wantParams(w) {
  const q = new URLSearchParams(); if (w.metros) q.set('metro', w.metros.join('|')); if (w.inds) q.set('industry', w.inds.join('|')); if (w.words) q.set('words', w.words); if (w.stages) q.set('stage', w.stages.join('|'));
  if (w.size) q.set('size', w.size.ask ? String(w.size.ask) : `${w.size.min}-${w.size.max === Infinity ? '' : w.size.max}`); if (w.date) q.set('dates', `${w.date.from || ''}..${w.date.to || ''}`); return q.toString().replace(/%7C/g, '|');
}
export function readParams(q) {
  const w = {}, keep = (k, ok) => { const v = list(q.get(k)).filter(ok); return v.length ? v : null; }, m = keep('metro', k => D.metros.some(x => x.key === k)), i = keep('industry', k => D.industries.some(x => x.key === k)), s = keep('stage', k => !VAGUE.has(k) && D.stages.some(x => x.key === k)), z = q.get('size') || '', d = (q.get('dates') || '').split('..'), iso = /^\d{4}-\d\d-\d\d$/;
  if (m) w.metros = m; if (i) w.inds = i; if ((q.get('words') || '').trim()) w.words = q.get('words').trim().slice(0, 60); if (s) w.stages = s; if (/^\d+$/.test(z) && +z > 0) w.size = band(+z); else if (/^\d+-\d*$/.test(z)) { const [a, b] = z.split('-'); w.size = { min: +a, max: b ? +b : Infinity }; }
  const dt = {}; if (iso.test(d[0])) dt.from = d[0]; if (iso.test(d[1] || '')) dt.to = d[1]; if (dt.from || dt.to) w.date = dt; return w;
}
// ---- who is in the answer -----------------------------------------------------------------------------
// The rounds that could be compared at all: equity, dated, at a tracked startup in the metro and the industry named.
const about = w => { const inds = w.inds?.map(k => D.industries.findIndex(i => i.key === k)); return D.rounds.filter(r => r.kind === 'equity' && r.co.label < 2 && r.date && r.date <= D.meta.as_of && (!w.date || ((!w.date.from || r.date >= w.date.from) && (!w.date.to || r.date <= w.date.to))) && (!w.metros || w.metros.includes(r.co.metroKey)) && (!inds || r.co.inds.some(i => inds.includes(i))) && (!w.words || says(r.co, w.words))); };
export function match(w, order) {
  const base = about(w), stated = r => (!w.stages || !VAGUE.has(r.stage)) && (!w.size || r.amount > 0), like = r => (!w.stages || w.stages.includes(r.stage)) && (!w.size || (r.amount >= w.size.min && r.amount <= w.size.max));
  const rounds = base.filter(r => stated(r) && like(r)), by = new Map();
  for (const r of rounds) for (const i of r.investors) { const h = by.get(i) || by.set(i, { v: D.investors[i], rounds: [], cos: new Map() }).get(i); h.rounds.push(r); h.cos.set(r.co, [...(h.cos.get(r.co) || []), r]); }
  const rows = [...by.values()].map(h => { h.rounds.sort((a, b) => b.date.localeCompare(a.date)); h.last = h.rounds[0].date; h.led = h.rounds.filter(r => r.leads.includes(h.v.i)).length; h.cos = [...h.cos].map(([c, rs]) => [c, rs.sort((a, b) => b.date.localeCompare(a.date))]).sort((a, b) => b[1][0].date.localeCompare(a[1][0].date)); return h; })
    .sort((a, b) => (order === 'recent' ? b.last.localeCompare(a.last) || b.cos.length - a.cos.length : b.cos.length - a.cos.length || b.last.localeCompare(a.last)) || a.v.name.localeCompare(b.v.name));
  // unnamed: like it, but no source says who invested. unknown: right place and industry, but no source states the stage or the amount asked about.
  return { rows, rounds, unnamed: rounds.filter(r => !r.investors.length), unknown: base.filter(r => !stated(r) && (VAGUE.has(r.stage) || !w.stages || w.stages.includes(r.stage)) && (!r.amount || !w.size || (r.amount >= w.size.min && r.amount <= w.size.max))) };
}
// what leaving out one condition would bring, so that a short answer has a next step
export const wider = w => ['size', 'stages', 'metros', 'words', 'inds'].filter(k => w[k]).map(k => { const n = { ...w }; delete n[k]; return [k, n]; }).filter(([, n]) => !empty(n)).map(([k, n]) => [k, n, match(n).rows.length]);
export const sizeText = z => z.max === Infinity ? `at least ${money(z.min)}` : !z.min ? `up to ${money(z.max)}` : `${money(z.min)} to ${money(z.max)}`;
