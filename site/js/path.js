// Paths: the shortest chain of shared rounds from one investor or startup to another. A step is one tracked round that
// names both investors, or, at an end that is a startup, one of its own rounds. Nothing passes through a startup.
import { D } from './core.js';

export const usable = r => r.co.label < 2 && r.kind !== 'grant' && r.investors.length > 0 && (!r.date || r.date <= D.meta.as_of);
// an end: { kind: 'investor' | 'startup', x: the record }
export const keyOf = e => `${e.kind}:${e.x.id}`;
export function readEnd(s) {
  const [k, ...rest] = decodeURIComponent(s || '').split(':'), id = rest.join(':'), of = (kind, m, i) => m.has(i) ? { kind, x: m.get(i) } : null;
  return k === 'investor' ? of('investor', D.invById, id) : k === 'startup' ? of('startup', D.byId, id) : of('investor', D.invById, k) || of('startup', D.byId, k);
}
export const pathHref = (a, b) => `#/path/${[a, b].filter(Boolean).map(e => encodeURIComponent(keyOf(e)).replace('%3A', ':')).join(',')}`;
let INDEX;
const rounds = () => INDEX ||= (() => { const by = new Map(); for (const r of D.rounds) if (usable(r)) for (const i of r.investors) (by.get(i) || by.set(i, []).get(i)).push(r); return by; })();
export const named = e => e.kind === 'investor' ? rounds().get(e.x.i) || [] : e.x.rounds.filter(usable);

// { steps: [{ from, to, r }], only } or null. Of the chains that are equally short, the one whose oldest round is the
// most recent: walked out layer by layer, keeping for each investor the way in whose oldest round is latest.
export function shortest(a, b) {
  const node = e => (e.kind === 'investor' ? 'i' : 's') + e.x.i, A = node(a), B = node(b), ends = new Set([A, B]); if (A === B) return null;
  const near = k => k[0] === 'i' ? rounds().get(+k.slice(1)) || [] : D.companies[+k.slice(1)].rounds.filter(usable), members = r => { const m = r.investors.map(i => 'i' + i), s = 's' + r.co.i; if (ends.has(s)) m.push(s); return m; };
  const got = new Map([[A, { old: '9', ways: 1 }]]); let layer = [A];
  while (layer.length && !got.has(B)) {
    const next = new Map();
    for (const u of layer) for (const r of near(u)) for (const v of members(r)) {
      if (got.has(v)) continue; const d = r.date || '0', old = d < got.get(u).old ? d : got.get(u).old, h = next.get(v), ways = (h?.ways || 0) + got.get(u).ways;
      if (!h || old > h.old || (old === h.old && (d > h.d || (d === h.d && r.i < h.r.i)))) next.set(v, { old, d, r, u, ways }); else h.ways = ways;
    }
    for (const [k, v] of next) got.set(k, v); layer = [...next.keys()];
  }
  if (!got.has(B)) return null; const steps = [], end = k => k[0] === 'i' ? { kind: 'investor', x: D.investors[+k.slice(1)] } : { kind: 'startup', x: D.companies[+k.slice(1)] };
  for (let k = B; k !== A;) { const h = got.get(k); steps.unshift({ from: end(h.u), to: end(k), r: h.r }); k = h.u; } return { steps, only: got.get(B).ways === 1 };
}

// ---- names, as people type them ------------------------------------------------------------------------
const flat = s => s.toLowerCase().replace(/[.,’']/g, '').replace(/\s+(inc|llc|ltd|corp)$/, '').replace(/\s+/g, ' ').trim();
// loose: a name may be cut short, at a word's end; otherwise it must be whole
export function findName(text, loose = true) {
  const kind = /\(startup\)\s*$/i.test(text) ? 'startup' : /\(investor\)\s*$/i.test(text) ? 'investor' : null, t = flat(text.replace(/\((startup|investor)\)\s*$/i, '')); if (t.length < 2) return null;
  const all = [...(kind === 'startup' ? [] : D.investors.map(x => ({ kind: 'investor', x, w: x.n_tx || 0 }))), ...(kind === 'investor' ? [] : D.companies.filter(c => c.label < 2).map(x => ({ kind: 'startup', x, w: 0 })))], rank = e => { const n = flat(e.x.name); return n === t ? 0 : loose && n.startsWith(t + ' ') ? 1 : loose && t.length > 3 && n.startsWith(t) ? 2 : loose && t.length > 3 && n.includes(' ' + t) ? 3 : 9; };
  const hit = all.map(e => [rank(e), e]).filter(h => h[0] < 9).sort((p, q) => p[0] - q[0] || (q[1].kind === 'investor') - (p[1].kind === 'investor') || q[1].w - p[1].w || (q[1].x.equity || 0) - (p[1].x.equity || 0))[0]; return hit ? { kind: hit[1].kind, x: hit[1].x } : null;
}
// “path from LiveOak to Saronic”, or just “LiveOak Ventures to Saronic” when both names are whole
export function readPath(text) {
  const m = text.match(/^\s*(?:(?:the\s+)?(?:shortest\s+)?(?:path|paths|chain|route|connection|connect|link)\b\s*)?(?:from|between)?\s+/i), asked = /^\s*(the\s+)?(shortest\s+)?(path|paths|chain|route|connection|connect|link|from|between)\b/i.test(text), body = asked ? text.slice(m?.[0].length || 0) : text;
  for (const s of body.matchAll(asked ? /\s+(?:to|and|with)\s+|\s*(?:→|->)\s*/gi : /\s+to\s+|\s*(?:→|->)\s*/gi)) { const a = findName(body.slice(0, s.index), asked), b = findName(body.slice(s.index + s[0].length), asked); if (a && b && a.x !== b.x) return [a, b]; }
  return null;
}
