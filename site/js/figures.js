// Counted figures. The stars of a finding leave the chart and stand in ranks, one mark for one record, so the
// sentence can be checked by eye. Each function gets the finding and a box, and returns where every mark goes and
// what to draw around it. Gold point: a startup. Blue diamond: an investor or fund. Faint: counted, but not in the share.
import { SKY, layout, rnd } from './sky.js';
import { px, money } from './stage.js';

const num = n => Math.round(n).toLocaleString('en-US'), cap = s => s ? s[0].toUpperCase() + s.slice(1) : '', pct = x => `${Math.round(x * 100)}%`;
const isStar = r => r[0] !== r[1] && /^\d+$/.test(r[0]) ? null : SKY.byId.get(r[1]) || SKY.byId.get(r[0]);     // a fund's number is never a startup
export const usd = n => { const a = Math.abs(n); return a >= 1e9 ? `$${(n / 1e9).toFixed(1).replace(/\.0$/, '')}B` : a >= 1e6 ? `$${(n / 1e6).toFixed(a >= 1e8 ? 0 : 1).replace(/\.0$/, '')}M` : a >= 1e3 ? `$${Math.round(n / 1e3)}K` : `$${Math.round(n)}`; };

// Which stars a finding is about, and the blue marks that stand with it under the horizon.
export function inSky(x, H) {
  const { a, b } = x.sides, st = (s, f) => (s?.rows || []).filter(f || (() => true)).map(isStar).filter(Boolean).map(s => s.n);
  let lit = st(a); if (!lit.length && b) { const flagged = b.rows.some(r => r[3] === 1); lit = st(b, flagged ? r => r[3] === 1 : null); } if (x.record_type === 'rounds' && b && b.n <= 3) lit = lit.concat(st(b));
  return new Set(lit);
}
export function fundMarks(x, foot, full) {
  if (x.record_type !== 'funds') return []; const L = layout(full), out = [], n = new Map();
  for (const r of x.sides.a.rows) { const m = SKY.funds[r[0]], c = L.byM.get(m); if (!c) continue; const k = n.get(m) || 0; n.set(m, k + 1); const h = r[0] * 1; out.push({ key: 'f' + r[0], kind: 'fund', id: r[0], x: px(c.x + (rnd(h % 9973, 1) + rnd(h % 9973, 2) - 1) * c.hw * .8), y: foot + 6 + rnd(h % 9973, 3) * 17, r: 2.1, a: r[3] === 0 ? .4 : .85, h: rnd(h % 9973, 4) }); }
  return out;
}
let GOLD = true;                 // a record that is a startup is a gold point even when it has no place in the sky
const mark = (r, i, side, pos, on, p, out) => {
  const s = isStar(r); if (s && !out.place.has(s.n)) out.place.set(s.n, { x: pos[0], y: pos[1], a: on ? 1 : .2, r: Math.min(3.7, p * (on ? .24 : .2)) });
  else out.extras.push({ key: (s ? 'd' : 'f') + r[0] + (s ? side + i : ''), kind: s ? 'again' : GOLD ? 'co' : 'fund', star: !!s || GOLD, name: s?.name, id: s ? s.id : r[0], x: pos[0], y: pos[1], r: s || GOLD ? Math.min(3.7, p * .24) : Math.min(5, p * .34), a: on ? 1 : .26, color: s || GOLD ? '--star' : '--brand', h: rnd(i, 3), ...from(r) });
};
const from = r => { const c = layout(.7).byM.get(SKY.funds[r[0]]); return c ? { fx: px(c.x), fy: 2000 } : {}; };
const blank = () => ({ place: new Map(), extras: [] });
const flagFirst = rows => [...rows].sort((a, b) => (b[3] || 0) - (a[3] || 0) || (b[2] || 0) - (a[2] || 0));

function share(x, B) {                       // two blocks on one scale from 0 to 100%; the lit part ends where the share does
  const out = blank(), W = B.r - B.l, sides = [x.sides.a, x.sides.b], small = W < 480, head = small ? 44 : 62, foot = 26, avail = B.b - B.t - head * 2 - foot, tot = sides[0].n + sides[1].n;
  const p = Math.max(3.4, Math.min(27, Math.sqrt(W * avail / tot) * .97)); let y = B.t; const blocks = [];
  sides.forEach((s, k) => { const rows = Math.max(1, Math.round(s.n * p / W)), step = W * rows / s.n; y += head; flagFirst(s.rows).forEach((r, i) => mark(r, i, k, [B.l + (Math.floor(i / rows) + .5) * step, y + (i % rows + .5) * p], r[3] === 1, Math.min(p, step), out)); const v = s.value, on = s.rows.filter(r => r[3] === 1).length; blocks.push({ s, y0: y, y1: y + rows * p, v, on }); y += rows * p; });
  out.over = (e, P) => { P.g.globalAlpha = e; for (let k = 0; k <= 4; k++) { const X = Math.round(B.l + W * k / 4) + .5; P.line(X, blocks[1].y1 + 8, X, blocks[1].y1 + 13, '--ink-3'); P.text(`${k * 25}%`, X, blocks[1].y1 + 24, { align: k === 0 ? 'left' : k === 4 ? 'right' : 'center' }); }
    for (const b of blocks) { const X = Math.round(B.l + W * b.v) + .5, r = B.r - X < 170; P.g.globalAlpha = e; P.line(X, b.y0 - (small ? 20 : 28), X, b.y1 + 4, '--ink', 1.2); P.text(cap(b.s.label), B.l, b.y0 - (small ? 34 : 44), { size: small ? 13 : 14, weight: 600, color: '--ink' }); const w = P.text(pct(b.v), X + (r ? -8 : 8), b.y0 - (small ? 15 : 19), { size: small ? 18 : 24, weight: 600, color: '--ink', align: r ? 'right' : 'left' }); P.text(`${num(b.on)} of ${num(b.s.n)}`, X + (r ? -8 - w - 8 : 8 + w + 8), b.y0 - (small ? 14 : 17), { size: 13, color: '--ink-2', align: r ? 'right' : 'left' }); } P.g.globalAlpha = 1; };
  return out;
}
function count(x, B) {                       // two bars of marks, the same number deep, so length is the count
  const out = blank(), W = B.r - B.l, sides = [x.sides.a, x.sides.b], mx = Math.max(...sides.map(s => s.n)), head = 40, avail = Math.min(300, B.b - B.t - head * 2 - 30), p = Math.max(4, Math.min(24, Math.sqrt(W * .82 * avail / (2 * mx)))), rows = Math.max(1, Math.round(mx * p / (W * .82))); let y = B.t + Math.max(0, (B.b - B.t - 2 * (rows * p + head)) / 3); const blocks = [];
  sides.forEach((s, k) => { y += head; s.rows.forEach((r, i) => mark(r, i, k, [B.l + (Math.floor(i / rows) + .5) * p, y + (i % rows + .5) * p], k === 0, p, out)); blocks.push({ s, y0: y, y1: y + rows * p, x1: B.l + Math.ceil(s.n / rows) * p }); y += rows * p + 18; });
  out.over = (e, P) => { P.g.globalAlpha = e; for (const b of blocks) { P.text(cap(b.s.label), B.l, b.y0 - 16, { size: 14, weight: 600, color: '--ink' }); P.line(b.x1 + 6.5, b.y0, b.x1 + 6.5, b.y1, '--ink', 1.2); P.text(num(b.s.n), b.x1 + 16, (b.y0 + b.y1) / 2, { size: 24, weight: 600, color: '--ink' }); } P.g.globalAlpha = 1; };
  return out;
}
// marks heaped on one axis: the heap shows how many, the place shows how much or when
function heap(items, B, at, y0, H, out, side = 0) {
  let p = Math.min(17, (B.r - B.l) / 12), cols; for (; p > 3; p -= .5) { cols = new Map(); for (const it of items) { const c = Math.floor((at(it) - B.l) / p); (cols.get(c) || cols.set(c, []).get(c)).push(it); } if (Math.max(...[...cols.values()].map(c => c.length)) * p <= H) break; }
  const pts = []; for (const [c, xs] of cols) xs.forEach((it, i) => { const X = B.l + (c + .5) * p, Y = y0 + H - (i + .5) * p; mark(it, i, side, [X, Y], it[3] !== 0, p, out); pts.push([it, X, Y, p]); }); return pts;
}
// Names for the few marks worth naming, on a leader to a clear place. Never over another mark or name.
function callouts(P, named, pts, B) {
  const taken = []; for (const [text, X, Y] of named) { const w = P.g.measureText(text).width * 1.06, r = X + w + 14 > B.r; let done = false; for (let up = 20; up < 220 && !done; up += 9) { const b = r ? [X - w - 6, Y - up - 9, X, Y - up + 7] : [X, Y - up - 9, X + w + 6, Y - up + 7]; if (b[1] < B.t || taken.some(q => b[0] < q[2] + 8 && b[2] > q[0] - 8 && b[1] < q[3] + 2 && b[3] > q[1] - 2) || taken.some(q => X > q[0] - 2 && X < q[2] + 2 && Y > q[1] && Y - up < q[3] && Math.abs(X - (r ? q[2] : q[0])) > 1) || pts.some(([, a, c, p]) => a + p / 2 > b[0] && a - p / 2 < b[2] && c + p / 2 > b[1] && c - p / 2 < b[3])) continue; taken.push(b); P.line(X + .5, Y - 6, X + .5, Y - up - 7, '--ink-3'); P.text(text, r ? X - 6 : X + 6, Y - up - 1, { size: 12.5, weight: 500, color: '--ink-2', align: r ? 'right' : 'left' }); done = true; } }
}
const nameOf = (r, R) => isStar(r)?.name || R?.funds?.[r[0]]?.[0] || R?.companies?.[r[1]] || R?.investors?.[r[0]] || '';
function amounts(x, B, R) {
  const out = blank(), sides = [x.sides.a, x.sides.b].filter(s => s && s.rows.some(r => r[2] > 0)), all = sides.flatMap(s => s.rows.filter(r => r[2] > 0).map(r => Math.log10(r[2]))), lo = Math.floor(Math.min(...all) * 2) / 2, hi = Math.max(lo + .5, Math.max(...all) + .06), X = v => B.l + 8 + (Math.log10(v) - lo) / (hi - lo) * (B.r - B.l - 24), H = (B.b - B.t - 44) / sides.length - 60, blocks = [];
  sides.forEach((s, k) => { const y0 = B.t + 40 + k * (H + 60), rows = s.rows.filter(r => r[2] > 0).sort((a, b) => b[2] - a[2]), pts = heap([...rows].reverse(), B, r => X(r[2]), y0, H, out, k), v = rows.length ? rows[rows.length >> 1][2] : 0; blocks.push({ s, y1: y0 + H, y0, pts, rows, v }); });
  out.over = (e, P) => { P.g.globalAlpha = e; for (const b of blocks) { P.line(B.l, b.y1 + 5.5, B.r, b.y1 + 5.5, '--ink-3'); for (let d = 3; d <= 10; d++) for (const m of [1, 2, 5]) { const v = m * 10 ** d; if (Math.log10(v) < lo || Math.log10(v) > hi) continue; const xx = Math.round(X(v)) + .5; P.line(xx, b.y1 + 6, xx, b.y1 + (m === 1 ? 13 : 10), '--ink-3'); if (m === 1 || hi - lo < 2.4) P.text(money(v), xx, b.y1 + 24, { align: 'center' }); }
    if (sides.length > 1) P.text(cap(b.s.label), B.l, b.y0 - 14, { size: 14, weight: 600, color: '--ink' }); const M = Math.round(X(b.v)) + .5; if (b.rows.length > 9) { P.g.globalAlpha = e * .9; P.line(M, b.y0 + 8, M, b.y1 + 5, '--ink', 1.2); P.text(`half hold more than ${usd(b.v)}`, M + 8, b.y0 + 14, { size: 13, color: '--ink-2' }); }
    P.g.font = '500 12.5px Inter'; callouts(P, b.pts.sort((p, q) => q[0][2] - p[0][2]).slice(0, B.r - B.l < 480 ? 2 : 4).map(([r, a, c]) => [`${nameOf(r, R)}, ${usd(r[2])}`, a, c]), b.pts, B); } P.g.globalAlpha = 1; };
  return out;
}
const dated = r => (r[0].match(/(\d{4}-\d{2}-\d{2})/) || [])[1];
function times(x, B, R) {                     // when each round was dated
  const out = blank(), rows = x.sides.a.rows.filter(dated), t = d => Date.parse(d) / 864e5, ds = rows.map(r => t(dated(r))), end = t(x.window.through || x.window.recent?.[1] || SKY.asOf), lo = Math.min(...ds) - 20, hi = Math.max(end, ...ds), X = d => B.l + 6 + (d - lo) / (hi - lo) * (B.r - B.l - 12), H = B.b - B.t - 80, y0 = B.t + 40, few = rows.length < 24;
  const pts = heap([...rows].sort((a, b) => (a[2] || 0) - (b[2] || 0)), B, r => X(t(dated(r))), y0, few ? H * .3 : H, out), y1 = y0 + (few ? H * .3 : H); const dy = few ? H * .35 : 0; if (dy) { for (const p of [...out.place.values(), ...out.extras]) p.y += dy; pts.forEach(p => { p[2] += dy; }); }
  out.over = (e, P) => { P.g.globalAlpha = e; const Y = y1 + dy + 5.5; P.line(B.l, Y, B.r, Y, '--ink-3'); for (let y = +new Date(lo * 864e5).getUTCFullYear() + 1; t(`${y}-01-01`) <= hi; y++) { const xx = Math.round(X(t(`${y}-01-01`))) + .5; P.line(xx, Y, xx, Y + 8, '--ink-3'); P.text(String(y), xx, Y + 19, { align: 'center' }); } P.text(few ? 'Date of each round' : B.r - B.l < 480 ? 'Date of the last raise' : `Date of the last raise. Filings are read through ${new Date((x.window.through || x.window.recent?.[1]) + 'T12:00Z').toLocaleDateString('en-US', { year: 'numeric', month: 'long', day: 'numeric', timeZone: 'UTC' })}`, B.l, Y + 40);
    P.g.font = '500 12.5px Inter'; callouts(P, pts.sort((p, q) => (q[0][2] || 0) - (p[0][2] || 0)).slice(0, B.r - B.l < 480 ? 3 : few ? 12 : 6).map(([r, a, c]) => [`${nameOf(r, R)}${r[2] ? ', ' + usd(r[2]) : ''}`, a, c]), pts, B); P.g.globalAlpha = 1; };
  return out;
}
function ladder(x, B, R) {                    // one or two rounds, drawn to a plain scale from zero
  const out = blank(), rows = [...x.sides.a.rows, ...(x.sides.b?.rows || [])], mx = Math.max(...rows.map(r => r[2] || 0)), W = B.r - B.l - 20, gap = Math.min(120, (B.b - B.t) / (rows.length + 1.4)), y0 = (B.t + B.b) / 2 - gap * (rows.length - 1) / 2, at = r => B.l + W * r[2] / mx; rows.forEach((r, i) => { const s = isStar(r); if (s) out.place.set(s.n, { x: at(r), y: y0 + i * gap, a: 1, r: 4 }); });
  out.over = (e, P) => { P.g.globalAlpha = e; rows.forEach((r, i) => { const y = Math.round(y0 + i * gap) + .5; P.line(B.l, y, B.l + (at(r) - B.l) * e - 9, y, i ? '--ink-3' : '--star', i ? 1 : 1.6); P.line(B.l + .5, y - 6, B.l + .5, y + 6, '--ink-3'); P.text(nameOf(r, R), B.l + 2, y - 18, { size: 15, weight: 600, color: '--ink' }); const d = dated(r); P.text(`${usd(r[2])}${d ? ', ' + d.slice(0, 4) : ''}`, B.l + 2, y + 19, { size: 14, color: '--ink-2' }); }); P.g.globalAlpha = 1; };
  return out;
}
// Rows of a list, each a run of marks: the startups of a sector with their new investors, or a pair with its startups.
function runs(x, B, R) {
  const out = blank(), rows = x.sides.a.rows, inv = x.record_type === 'investors', groups = new Map(), add = (k, r) => (groups.get(k) || groups.set(k, []).get(k)).push(r);
  if (inv) for (const r of rows) add(SKY.industries[isStar(r)?.inds[0]]?.label || 'Not classified', r); else if (x.sides.a.rows.length > 60) for (const r of rows) add(isStar(r)?.name || r[1], r); else for (const r of rows) add(r[0], r);
  const other = SKY.industries.find(i => i.key === 'other')?.label, isO = k => k === other || k === 'Not classified', small = B.r - B.l < 480; let list = [...groups].sort((a, b) => isO(a[0]) - isO(b[0]) || b[1].length - a[1].length); const max = Math.floor((B.b - B.t - 20) / 26), rest = list.length - max; if (rest > 0) list = list.slice(0, max);
  const lab = small ? 128 : 214, h = Math.min(46, (B.b - B.t - 30) / list.length), size = k => 16, L = B.l + lab, longest = Math.max(...list.map(([, rs]) => inv ? rs.length + new Set(rs.map(r => r[1])).size * 1.7 : rs.length)), p = Math.max(5, Math.min(19, (B.r - L - 40) / longest)), joins = [];
  const name = (k, rs) => inv ? k : x.sides.a.rows.length > 60 ? k : (x.ranking?.find(q => q.investors.join('|') === k)?.names.join(' and ') || k.split('|').map(i => R?.investors?.[i] || i).join(' and '));
  list.forEach(([k, rs], i) => { const y = B.t + 24 + i * h; let X = L; if (inv) { const cos = new Map(); rs.forEach(r => (cos.get(r[1]) || cos.set(r[1], []).get(r[1])).push(r)); for (const [id, vs] of [...cos].sort((a, b) => b[1].length - a[1].length)) { const s = SKY.byId.get(id); if (s) out.place.set(s.n, { x: X, y, a: 1, r: 2.7 }); const x0 = X; vs.forEach(r => { X += p; out.extras.push({ key: 'v' + r[0] + r[1], kind: 'investor', id: r[0], name: R?.investors?.[r[0]], x: X, y, r: Math.max(2, Math.min(4.6, p * .32)), h: rnd(X | 0, 2), fx: X + 900, fy: -60 }); }); joins.push([x0 + 6, X - 4, y]); X += p * 1.7; } }
    else if (rows.length > 60) { const s = isStar(rs[0]); if (s) out.place.set(s.n, { x: L - 14, y, a: 1, r: 2.7 }); rs.forEach((r, j) => out.extras.push({ key: 'p' + r[0] + r[1], kind: 'pair', id: r[0], x: L + 6 + j * p, y, r: Math.min(4.4, p * .32), h: rnd(j, 2), fx: L + 900, fy: -60 })); }
    else rs.forEach((r, j) => { const s = isStar(r); if (s && !out.place.has(s.n)) out.place.set(s.n, { x: L + j * p + 4, y, a: 1, r: 2.7 }); else out.extras.push({ key: 'g' + r[0] + r[1], kind: 'again', star: true, name: s?.name, x: L + j * p + 4, y, r: 2.7, color: '--star', h: rnd(j, 2) }); }); list[i].y = y; list[i].X = inv ? X : L + rs.length * p; });
  out.over = (e, P) => { P.g.globalAlpha = e; joins.forEach(([a, b, y]) => { P.g.globalAlpha = e * .5; P.line(a, y + .5, b, y + .5, '--brand'); }); P.g.globalAlpha = e; for (const it of list) { let t = name(it[0], it[1]); P.g.font = '500 13px Inter'; const two = P.g.measureText(t).width > lab - 24; if (two) { const w = t.split(' '), half = Math.ceil(w.length / 2); P.text(w.slice(0, half).join(' '), B.l, it.y - 7, { size: 12.5, weight: 500, color: '--ink' }); P.text(w.slice(half).join(' '), B.l, it.y + 8, { size: 12.5, weight: 500, color: '--ink' }); } else P.text(t, B.l, it.y, { size: 13, weight: 500, color: '--ink' }); P.text(num(it[1].length), Math.min(B.r - 6, it.X + 8), it.y, { size: 13, color: '--ink-2' }); }
    if (rest > 0) P.text(`and ${num(rest)} more in the records`, B.l, B.t + 24 + list.length * h, { size: 13 }); P.g.globalAlpha = 1; };
  return out;
}
export function counted(x, B, R) {
  GOLD = x.record_type !== 'funds';
  if (x.test === 'proportion') return { ...share(x, B), says: 'One mark for one record. Lit marks are in the share, faint ones are the rest.' };
  if (x.test === 'count_ratio') return { ...count(x, B), says: 'One mark for one record, both rows the same depth.' };
  if (x.test) return { ...amounts(x, B, R), says: 'One mark for one record, placed by amount on a log scale.' };
  const a = x.sides.a; if (x.record_type === 'rounds') return a.n <= 2 ? { ...ladder(x, B, R), says: 'Length is the size of the round.' } : { ...times(x, B, R), says: 'One star for one round, placed by its date.' };
  if (['investors', 'pairs'].includes(x.record_type)) return { ...runs(x, B, R), says: x.record_type === 'investors' ? 'A gold star is a startup; the blue diamonds joined to it are the investors new to these records.' : 'Each row is read from the records of named rounds.' };
  return { ...amounts(x, B, R), says: `One mark for one record, placed by amount on a log scale.${a.rows.some(r => !(r[2] > 0)) ? ` ${num(a.rows.filter(r => !(r[2] > 0)).length)} with no amount are not drawn.` : ''}` };
}
