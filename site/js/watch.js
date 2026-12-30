// What changed for a starred startup or investor between two dates of the data. Every fact on its record has a short
// mark; the marks seen last time are kept with the date of that data, so a filing that arrives late still shows as new.
import { D, day, stageName, usd } from './core.js';
import { load, save } from './star.js';

const mark = s => { let h = 2166136261; for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619); return (h >>> 0).toString(36); };
const inTime = r => !r.date || r.date <= D.meta.as_of, vague = s => ['unstated', 'other', null, undefined].includes(s), up = s => s[0].toUpperCase() + s.slice(1);
const round = r => `${vague(r.stage) ? '' : stageName(r.stage) + ' '}${r.kind === 'debt' ? 'debt round' : 'round'}`, sum = r => [r.amount ? usd(r.amount) : 'amount not stated', r.kind === 'undisclosed' ? 'kind not stated' : r.kind === 'mixed' ? 'equity and debt together' : ''].filter(Boolean).join(', ');
export const find = (k, id) => (k === 'startup' ? D.byId : D.invById).get(id) || null;
// every fact on record: { key, date, text, url, co?, inv? }, newest first
export function facts(k, id) {
  const x = find(k, id), out = []; if (!x) return out;
  if (k === 'startup') {
    for (const r of x.rounds.filter(inTime)) out.push({ key: `r${r.date}|${r.amount}|${r.kind}`, date: r.date, exact: r.exact, text: `${up(round(r))}, ${sum(r)}`, url: r.url, inv: r.investors.map(i => D.investors[i].id) });
    for (const g of x.grantRows.filter(inTime)) out.push({ key: `g${g.date}|${g.amount}|${g.agency}`, date: g.date, exact: g.exact, text: `Public award, ${g.amount ? usd(g.amount) : 'amount not stated'}${g.agencyName ? `, ${g.agencyName}` : ''}` });
    for (const e of x.exits.filter(inTime)) out.push({ key: `x${e.type}|${e.date}`, date: e.date, exact: e.exact, text: e.label || up(String(e.type).replace(/_/g, ' ')), url: e.url });
    for (const v of new Set(x.links.map(l => l.inv))) out.push({ key: `l${v.id}`, date: null, text: `${v.name} is on its record`, go: `#/investor/${v.id}`, link: v.id });
  } else {
    for (const r of D.rounds.filter(r => r.investors.includes(x.i) && r.co.label < 2 && inTime(r))) out.push({ key: `r${r.co.id}|${r.date}|${r.amount}`, date: r.date, exact: r.exact, text: `${r.co.name}, ${round(r)}, ${sum(r)}${r.leads.includes(x.i) ? ', led' : ''}`, go: `#/startup/${r.co.id}`, url: r.url, inv: [r.co.id] });
    for (const c of new Set(x.links.map(l => l.co))) if (c.label < 2) out.push({ key: `l${c.id}`, date: null, text: `${c.name} is on its record`, go: `#/startup/${c.id}`, link: c.id });
  }
  return out.sort((a, b) => (b.date || '').localeCompare(a.date || '')).map(f => ({ ...f, key: mark(f.key) }));
}
const seen = (k, id) => ({ d: D.meta.as_of, f: [...new Set(facts(k, id).map(f => f.key))] });
// base: what was on record at an earlier date of the data, or null when there is nothing earlier to compare with.
// f missing (a list that came by link carries only a date): facts dated after that date are the new ones.
export function changes({ k, id, base }) {
  if (!base) return []; const was = base.f && new Set(base.f), fresh = facts(k, id).filter(f => was ? !was.has(f.key) : f.date && f.date > base.d), told = new Set(fresh.flatMap(f => f.inv || []));
  return fresh.filter(f => !f.link || !told.has(f.link));             // a name that comes with a new round is not said twice
}
// On newer data, what was current becomes the base. On the same data nothing moves, so a reload loses nothing.
export const roll = x => !x.now ? { ...x, now: seen(x.k, x.id) } : x.now.d < D.meta.as_of && find(x.k, x.id) ? { ...x, base: x.now, now: seen(x.k, x.id) } : x;
export function current() { const was = load(), list = was.map(roll); if (list.some((x, i) => x !== was[i])) save(list); return list; }
export const add = xs => { const l = load(); return save([...l, ...xs.filter((x, i) => find(x.k, x.id) && xs.findIndex(y => y.k === x.k && y.id === x.id) === i && !l.some(y => y.k === x.k && y.id === x.id)).map(x => ({ k: x.k, id: x.id, base: x.base || null, now: seen(x.k, x.id) }))]); };

// ---- carried as a link: the names and the date of the data, nothing else -----------------------------------
export function toLink(list) { const of = k => list.filter(x => x.k === k).map(x => encodeURIComponent(x.id)).join('|'), q = [of('startup') && `s=${of('startup')}`, of('investor') && `i=${of('investor')}`, `since=${D.meta.as_of}`].filter(Boolean); return `#/watch?${q.join('&')}`; }
export function fromLink(q) {
  const ids = n => [...new Set((q.get(n) || '').split('|').filter(Boolean))], d = q.get('since'), base = /^\d{4}-\d\d-\d\d$/.test(d || '') && d < D.meta.as_of ? { d } : null, l = [...ids('s').map(id => ({ k: 'startup', id, base })), ...ids('i').map(id => ({ k: 'investor', id, base }))]; return l.length ? l : null;
}
export const sinceText = b => `since the data of ${day(b.d)}`;
