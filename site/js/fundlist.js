// Fund radar: venture funds that told the SEC they are raising (Form D). Whether a fund is a manager's first or a later
// one is read from the number in its own name, which is all a filing says about it; no number, no claim.
import { D } from './core.js';

// a vehicle for one deal or one series says so in its name; it is not a fund with a strategy of its own
const VEHICLE = /\bseries\b|\bSPVs?\b|\bco-?invest|\bside-?car|\bsyndicate|\bVUVP\b|\bVUCP\b|\bdeal\b/i;
export const single = n => VEHICLE.test(n);
const TAIL = /[,\s]+(l\.?\s?p\.?|l\.?l\.?c\.?|ltd\.?|inc\.?)\s*$/i, ROMAN = { I: 1, V: 5, X: 10 };
const roman = s => { let t = 0; for (let i = 0; i < s.length; i++) t += ROMAN[s[i]] < (ROMAN[s[i + 1]] || 0) ? -ROMAN[s[i]] : ROMAN[s[i]]; return t; };
const WORD = { one: 1, two: 2, three: 3, four: 4, five: 5 };
// "Mercury Fund V-B, L.P." gives 5; "WSC Fund 10" gives 10; "Goldcrest Capital, LP" gives null. The first word is a name, never a number.
export function number(name) {
  let s = name.trim(); while (TAIL.test(s)) s = s.replace(TAIL, ''); const t = s.split(/[\s,\-–]+/).filter(Boolean);
  for (const w of t.slice(1)) { if (/^[IVX]+$/.test(w)) return roman(w); if (/^[1-9]\d?$/.test(w)) return +w; } return WORD[t.length > 1 && t.at(-1).toLowerCase()] || null;
}
export const turn = f => { const n = number(f.name); return n == null ? 'unstated' : n === 1 ? 'first' : 'later'; };
// the part of the name before the number: filings that share it are shown together, as earlier filings under the name
const stem = n => { const t = n.replace(TAIL, '').split(/[\s,\-–]+/).filter(Boolean), i = t.findIndex((w, k) => k && (/^[IVX]+$/.test(w) || /^[1-9]\d?$/.test(w))); return (i > 0 ? t.slice(0, i) : t).join(' ').toLowerCase().replace(/\bfund\b/g, '').replace(/\s+/g, ' ').trim(); };
let STEMS; export const earlier = f => { STEMS ||= D.funds.reduce((m, x) => { const k = stem(x.name); (m.get(k) || m.set(k, []).get(k)).push(x); return m; }, new Map()); return STEMS.get(stem(f.name)).filter(x => x.date < f.date && x.name !== f.name && !single(x.name)).sort((a, b) => b.date.localeCompare(a.date)); };

export const lastFiling = () => D.funds.map(f => f.date).sort().at(-1);
const back = iso => `${+iso.slice(0, 4) - 1}${iso.slice(4)}`;
// period: 'last' (the twelve months to the newest filing read) or a year
export const span = p => p === 'last' ? { after: back(lastFiling()), to: lastFiling() } : { after: `${p - 1}-12-31`, to: `${p}-12-31` };
export function radar({ period = 'last', metro = '' } = {}) {
  const s = span(period), all = D.funds.filter(f => f.date > s.after && f.date <= s.to && (!metro || f.metroKey === metro)).sort((a, b) => b.date.localeCompare(a.date) || a.name.localeCompare(b.name)), funds = all.filter(f => !single(f.name));
  return { ...s, funds, singles: all.filter(f => single(f.name)), first: funds.filter(f => turn(f) === 'first'), later: funds.filter(f => turn(f) === 'later'), unstated: funds.filter(f => turn(f) === 'unstated') };
}
