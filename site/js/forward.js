// Records that were joined to another keep their old address. The list of them is read only when an address names a
// record that is not here, so no ordinary page waits for it.
let listP;
const list = () => listP ||= fetch('data/moved.json').then(r => r.ok ? r.json() : {}, () => ({})).then(m => ({ startup: m.startup || {}, investor: m.investor || {} }));
const ONE = { startup: ['startup'], investor: ['investor'], compare: ['investor'], path: ['investor', 'startup'] }, PARAMS = { s: ['startup'], i: ['investor'], pin: ['startup', 'investor'], v: ['investor'], 'a.backed': ['investor'], 'a.led': ['investor'], 'a.inv': ['investor'], 'b.backed': ['investor'], 'b.led': ['investor'], 'b.inv': ['investor'] };
const here = (D, kinds, id) => kinds.some(k => (k === 'startup' ? D.byId : D.invById).has(id)), slug = /^[a-z0-9]+(?:-[a-z0-9]+)+$|^[a-z0-9]{2,}$/;
// the ids an address names that are not in this build, each with what it may be
export function missing(D, hash) {
  const [path, q] = hash.replace(/^#\/?/, '').split('?'), [view, ...rest] = path.split('/'), out = [], see = (kinds, text) => { for (const t of decodeURIComponent(text || '').split(/[,|:]/)) if (slug.test(t) && !['startup', 'investor'].includes(t) && !here(D, kinds, t)) out.push([kinds, t]); };
  if (ONE[view]) see(ONE[view], rest.join('/')); const p = new URLSearchParams(q || '');
  if (['explore', 'watch', 'pulse', 'map', 'network', 'flow', 'momentum'].includes(view)) for (const [k, kinds] of Object.entries(PARAMS)) if (p.has(k) && (view === 'watch' || !['s', 'i'].includes(k))) see(kinds, p.get(k));
  return out;
}
export async function forward(D, hash) {
  const gone = missing(D, hash); if (!gone.length) return null; const m = await list(); let to = hash;
  for (const [kinds, id] of gone) { const now = kinds.map(k => m[k][id]).find(Boolean); if (now) to = to.replace(new RegExp(`(?<![a-z0-9-])${id}(?![a-z0-9-])`, 'g'), now); }
  return to === hash ? null : to;
}
// a starred list kept in this browser, with joined records under the address they have now
export async function renew(D, was) {
  if (was.every(x => here(D, [x.k], x.id))) return null; const m = await list(), out = [];
  for (const x of was) { const id = here(D, [x.k], x.id) ? x.id : m[x.k]?.[x.id] || x.id; if (!out.some(y => y.k === x.k && y.id === id)) out.push(id === x.id ? x : { ...x, id }); }
  return out.length !== was.length || out.some((x, i) => x !== was[i]) ? out : null;
}
