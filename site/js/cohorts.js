// Program outcomes: of the startups a program lists with a year, how many show a raise in the years after. The base is
// the tracked startups, as everywhere else on the site; a raise is equity, or one whose source does not say how much was equity.
import { D } from './core.js';

const RAISE = new Set(['equity', 'undisclosed', 'mixed']);
export const FIRST = 2009;                                                              // raises are on record from 2009; an older cohort's were not seen
export const lastFull = () => +D.meta.as_of.slice(0, 4) - 1;                          // the last calendar year the data covers whole
// years: how long each member is given. A member counts only if all of that time has passed. Only the year of a cohort is
// known, so a raise in the same year could be before or after it and is not counted.
export function outcomes(years = 3) {
  const by = new Map(), end = lastFull();
  for (const c of D.companies) if (c.label !== 2) for (const p of c.programs) { const g = by.get(p.program) || by.set(p.program, new Map()).get(p.program), was = g.get(c); g.set(c, p.year ? Math.min(p.year, was || Infinity) : was || null); }
  return [...by].map(([key, g]) => {
    const all = [...g], judged = all.filter(([, y]) => y >= FIRST && y + years <= end), hit = judged.map(([c, y]) => ({ c, y, r: c.rounds.filter(r => RAISE.has(r.kind) && r.year > y && r.year <= y + years).sort((a, b) => a.date.localeCompare(b.date))[0] || null }));
    const ys = judged.map(x => x[1]); return { key, p: D.programs[key], members: all.map(([c, y]) => ({ c, y })), judged: hit, raised: hit.filter(h => h.r), recent: all.filter(([, y]) => y && y + years > end).map(([c, y]) => ({ c, y })), early: all.filter(([, y]) => y && y < FIRST).map(([c, y]) => ({ c, y })), undated: all.filter(([, y]) => !y).map(([c]) => ({ c, y: null })), from: ys.length ? Math.min(...ys) : null, to: ys.length ? Math.max(...ys) : null };
  }).sort((a, b) => b.judged.length - a.judged.length || b.members.length - a.members.length || a.key.localeCompare(b.key));
}
