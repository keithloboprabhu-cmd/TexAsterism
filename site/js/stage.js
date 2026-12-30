// The stage: one canvas that carries the same stars through every arrangement (sky, counted figure, map).
// A view describes a scene; the stage moves the stars from where they are to where the scene puts them.
import { SKY, LO, layout, lv, topV } from './sky.js';

const FONT = 'Inter, system-ui, sans-serif', TAU = Math.PI * 2;
const css = v => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
export const still = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
const rgb = h => { const n = parseInt(h.slice(1), 16); return [n >> 16, n >> 8 & 255, n & 255]; };
const ease = t => t < .5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2, clamp = (x, a, b) => Math.max(a, Math.min(b, x));
export const INKS = ['--flare', '--sage', '--violet', '--oxide'];

const T = { host: null, W: 0, H: 0, scene: null, extras: [], raf: 0, t0: 0, dur: 0, hover: null, focus: null, dark: true, colors: {}, sprites: new Map(), haze: null, old: null, cam: null };
const canvas = document.createElement('canvas'), g = canvas.getContext('2d'), layer = document.createElement('div'), live = document.createElement('p');
canvas.className = 'stage-canvas'; layer.className = 'stage-layer'; live.className = 'sr'; live.setAttribute('aria-live', 'polite');
const ro = new ResizeObserver(() => size());

export const stage = {
  T, canvas, mount, show, zoomTo, home, reset, redraw: () => paint(1), get cam() { return T.cam; }, say: t => { live.textContent = t; },
  leave() { ro.disconnect(); cancelAnimationFrame(T.raf); T.host = null; T.scene = null; T.hover = T.focus = null; T.extras = []; },
};
function reset() { T.sprites.clear(); T.haze = T.old = null; T.dark = document.documentElement.dataset.theme !== 'light'; T.colors = {}; for (const k of ['--bg', '--sky-0', '--sky-1', '--ink', '--ink-2', '--ink-3', '--line', '--star', '--brand', '--sage', '--violet', '--oxide', '--flare', '--mw-1', '--mw-2', '--mw-3', '--rule']) T.colors[k] = css(k); }
const C = k => T.colors[k] || (T.colors[k] = css(k));

function mount(host, label) {
  if (T.host !== host) { ro.disconnect(); T.host = host; host.append(canvas, layer, live); ro.observe(host); }
  canvas.tabIndex = 0; canvas.setAttribute('role', 'application'); canvas.setAttribute('aria-label', label); reset(); size(true);
}
function size(quiet) {
  if (!T.host) return; const b = T.host.getBoundingClientRect(), W = Math.round(b.width), H = Math.round(b.height), dpr = Math.min(2, devicePixelRatio || 1);
  if (!W || !H || (W === T.W && H === T.H && canvas.width === Math.round(W * dpr))) return;
  const atHome = T.scene?.mode === 'map' && T.map && T.W && Math.abs(T.map.k / mapHome().k - 1) < .01;
  T.W = W; T.H = H; if (atHome) T.map = T.scene.map = null; canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr); canvas.style.width = W + 'px'; canvas.style.height = H + 'px'; T.haze = T.old = null;
  if (!quiet && T.scene) { T.scene.onsize?.(); show(T.scene, 0); }
}
// ---- cameras ---------------------------------------------------------------------------------------
export const fullCam = () => ({ u0: 0, u1: 1, v0: LO, v1: topV() });
const box = () => T.scene.rect(T.W, T.H), BAND = () => T.W < 700 ? 26 : 36;
export const px = u => { const r = box(), c = T.cam; return r.l + (u - c.u0) / (c.u1 - c.u0) * (r.r - r.l); };
export const py = v => { const r = box(), c = T.cam, z = (r.b - BAND() - r.t); return r.b - BAND() - (v - c.v0) / (c.v1 - c.v0) * z; };
const L = () => layout(T.scene.full || .7);
const mx = lon => { const r = box(), c = T.map; return (r.l + r.r) / 2 + (lon - c.x) * .857 * c.k; }, my = lat => { const r = box(), c = T.map; return (r.t + r.b) / 2 - (lat - c.y) * c.k; };
export const mapHome = () => { const r = box(); return { x: -100.05, y: 31.2, k: Math.min((r.r - r.l) / 11.6, (r.b - r.t) / 10.9) }; };
const zoomed = () => T.scene.mode === 'map' ? T.map.k / mapHome().k : 1 / Math.max(T.cam.u1 - T.cam.u0, (T.cam.v1 - T.cam.v0) / (topV() - LO));

function targets() {
  const S = T.scene, lit = S.lit, small = T.W < 700, z = S.mode === 'map' ? zoomed() : Math.sqrt(zoomed()), grow = Math.min(1.9, 1 + Math.log2(Math.max(1, z)) * .28), LL = L();
  for (const s of SKY.stars) {
    const on = !lit || lit.has(s.n), p = S.place?.get(s.n), hid = (s.extra && !on) || S.hide?.(s); let x, y, a, r = (s.eq > 0 ? .86 + (Math.log10(Math.max(1e5, s.eq)) - 5) * .5 : .8) * grow * (small ? .7 : 1);
    if (p) { x = p.x; y = p.y; a = p.a ?? 1; r = p.r ?? r; } else {
      if (S.mode === 'map') { const q = S.at?.(s); if (q) { x = mx(q[0]); y = my(q[1]); } else { x = px(LL.u(s)); y = T.H + 40; } r *= .92; }
      else { x = px(LL.u(s)); const e = S.eq ? S.eq(s) : s.eq; y = e > 0 ? py(lv(e)) : py(LO) + 7 + s.h * (BAND() - 11); if (S.eq && e > 0) r = (.86 + (Math.log10(Math.max(1e5, e)) - 5) * .5) * grow * (small ? .7 : 1); }
      const b = S.b ? S.b(s) : s.b; a = on ? (lit ? Math.max(S.litFloor ?? .62, b) : b) : b * (S.faint ?? .2);
      if (S.quiet) { const [qx, qy, qw, qh] = S.quiet, d = Math.max(qx - x, x - qx - qw, qy - y, y - qy - qh); a *= clamp(d / 40, lit && on ? .16 : .1, 1); if (d < 0) s.hush = true; else s.hush = false; } else s.hush = false;
      if (S.year && !S.year(s)) a = 0;
    }
    s.x1 = x; s.y1 = y; s.a1 = hid ? 0 : a; s.r1 = lit && on && !p ? r * (S.boost ?? 1.12) : lit && !on && !p ? .8 + (r - .8) * .4 : r; s.on = on; s.put = !!p; s.e1 = S.eq ? S.eq(s) : s.eq; s.g1 = S.gone ? S.gone(s) : s.gone;
  }
}
const figs = () => { const f = T.scene.figures; T.figs = typeof f === 'function' ? f() : f || null; T.figs?.forEach(x => { x.edges = null; }); };
export const mapXY = (lon, lat) => [mx(lon), my(lat)], mapZoom = () => T.map.k / mapHome().k;
function show(scene, ms = 900) {
  const fresh = !T.scene; T.scene = scene; if (!T.W) return; if (still() || document.hidden) ms = 0;
  T.cam = scene.cam || T.cam || fullCam(); if (scene.mode === 'map') T.map = scene.map || T.map || mapHome();
  const now = performance.now(), k = T.dur ? clamp((now - T.t0) / T.dur, 0, 1) : 1;
  for (const s of SKY.stars) { const q = at(s, k); s.x0 = q.x; s.y0 = q.y; s.a0 = q.a; s.r0 = q.r; }
  for (const e of T.extras) { const q = at(e, k); e.x0 = q.x; e.y0 = q.y; e.a0 = q.a; e.r0 = q.r; }
  targets(); figs();
  const was = new Map(T.extras.map(e => [e.key, e])), next = (typeof scene.extras === 'function' ? scene.extras() : scene.extras || []).map(e => { const o = was.get(e.key); was.delete(e.key); return { ...e, h: e.h ?? .5, x1: e.x, y1: e.y, a1: e.a ?? 1, r1: e.r ?? 3, x0: o ? o.x0 : e.fx ?? e.x, y0: o ? o.y0 : e.fy ?? e.y, a0: o ? o.a0 : 0, r0: o ? o.r0 : e.r ?? 3 }; });
  T.extras = [...next, ...[...was.values()].filter(e => e.a0 > .02).map(e => ({ ...e, a1: 0, dying: true }))];
  if (fresh || !ms) for (const s of SKY.stars) if (s.x0 == null || !ms) { s.x0 = s.x1; s.y0 = s.y1; s.a0 = s.a1; s.r0 = s.r1; }
  T.t0 = now; T.dur = ms; T.old = T.haze; T.haze = null; if (scene.haze !== false) T.haze = haze();
  cancelAnimationFrame(T.raf); labels();
  if (!ms) { paint(1); return; }
  const step = () => { if (!T.host) return; const t = clamp((performance.now() - T.t0) / T.dur, 0, 1); paint(t); if (t < 1) T.raf = requestAnimationFrame(step); else { T.dur = 0; T.extras = T.extras.filter(e => !e.dying); T.old = null; scene.done?.(); } };
  T.raf = requestAnimationFrame(step);
}
// where a mark is at time t: a short, ordered start (west first), and across leads up so paths curve a little
function at(s, t) {
  if (t >= 1 || s.x0 == null) return { x: s.x1, y: s.y1, a: s.a1, r: s.r1 }; const d = .22 * (s.h || 0), k = clamp((t - d) / .78, 0, 1), e = ease(k), f = ease(clamp(k * 1.12 - .06, 0, 1));
  return { x: s.x0 + (s.x1 - s.x0) * f, y: s.y0 + (s.y1 - s.y0) * e, a: s.a0 + (s.a1 - s.a0) * e, r: s.r0 + (s.r1 - s.r0) * e };
}
// ---- the Milky Way: the density of the stars themselves -------------------------------------------------
function haze() {
  const S = T.scene, z = S.quick ? 3 : 1, w = Math.ceil(T.W / 6) + 1, h = Math.ceil(T.H / 6) + 1, W = Math.ceil(T.W / z), H = Math.ceil(T.H / z), q = 6 / z; let f = new Float32Array(w * h), n = 0;
  for (const s of SKY.stars) { if (s.a1 < .02 || s.put) continue; const x = s.x1 / 6, y = s.y1 / 6, i = x | 0, j = y | 0; if (i < 0 || j < 0 || i >= w - 1 || j >= h - 1) continue; const k = (s.e1 > 0 ? 1 : .3) * (S.lit && !s.on ? (S.faintHaze ?? .8) : 1), a = x - i, b = y - j; n++; f[j * w + i] += k * (1 - a) * (1 - b); f[j * w + i + 1] += k * a * (1 - b); f[(j + 1) * w + i] += k * (1 - a) * b; f[(j + 1) * w + i + 1] += k * a * b; }
  if (n < 40) return null;
  const R = Math.max(3, Math.round(Math.min(T.W, T.H) / 150)), blur = (src, dx, dy) => { const out = new Float32Array(w * h), N = dx ? h : w, M = dx ? w : h, st = dx ? 1 : w, ln = dx ? w : 1; for (let a = 0; a < N; a++) { let acc = 0; const o = a * ln; for (let b = -R; b < M; b++) { if (b + R < M) acc += src[o + (b + R) * st]; if (b - R - 1 >= 0) acc -= src[o + (b - R - 1) * st]; if (b >= 0) out[o + b * st] = acc / (2 * R + 1); } } return out; };
  for (let k = 0; k < 3; k++) f = blur(blur(f, 1, 0), 0, 1);
  let top = 0; for (const v of f) if (v > top) top = v; top = Math.max(top, .02);
  const cv = document.createElement('canvas'); cv.width = W; cv.height = H; const c = cv.getContext('2d'), im = c.createImageData(W, H), d = im.data, A = rgb(C('--mw-1')), B = rgb(C('--mw-2')), D = rgb(C('--mw-3')), dark = T.dark;
  let seed = 7;
  for (let y = 0, o = 0; y < H; y++) { const fy = y / q, j = fy | 0, ty = fy - j, r0 = j * w; for (let x = 0; x < W; x++, o += 4) {
    const fx = x / q, i = fx | 0, tx = fx - i, k = r0 + i, a = f[k], b = f[k + 1], e = f[k + w], u = f[k + w + 1], v = ((a + (b - a) * tx) * (1 - ty) + (e + (u - e) * tx) * ty) / top;
    if (v < .004) continue; seed = (seed * 16807) % 2147483647; const no = seed / 2147483647 - .5;
    if (dark) { const t = Math.pow(v, .62), m = clamp((t - .25) / .75, 0, 1); d[o] = A[0] + (B[0] - A[0]) * m; d[o + 1] = A[1] + (B[1] - A[1]) * m; d[o + 2] = A[2] + (B[2] - A[2]) * m; d[o + 3] = clamp(t * 92 + no * 2.2, 0, 255); }
    else { const gx = (b - a) / top / q, gy = (e - a) / top / q, gr = Math.hypot(gx, gy) + 1e-5, s1 = clamp((v - .06) / gr + .5, 0, 1), s2 = clamp((v - .24) / gr + .5, 0, 1), s3 = clamp((v - .52) / gr + .5, 0, 1); let p = [A[0], A[1], A[2]]; p = p.map((z, n) => z + (B[n] - z) * s2); p = p.map((z, n) => z + (D[n] - z) * s3); d[o] = p[0]; d[o + 1] = p[1]; d[o + 2] = p[2]; d[o + 3] = 255 * s1; }
  } }
  c.putImageData(im, 0, 0); return { cv, cam: T.cam && { ...T.cam }, map: T.map && { ...T.map }, mode: S.mode };
}
function drawHaze(hz, alpha) {
  if (!hz || alpha <= 0) return; const r = box(); g.save(); if (T.scene.mode === 'sky' && T.scene.frame !== false) { g.beginPath(); g.rect(0, 0, T.W, py(LO) + BAND()); g.clip(); } g.globalAlpha = alpha;
  if (hz.mode === 'sky' && T.scene.mode === 'sky') { const sx = (hz.cam.u1 - hz.cam.u0) / (T.cam.u1 - T.cam.u0), x0 = px(hz.cam.u0) - r.l * sx, a = py(hz.cam.v0), b = py(hz.cam.v1), top = r.t, bot = r.b - BAND(), sy = (a - b) / (bot - top); g.drawImage(hz.cv, x0, b - top * sy, T.W * sx, T.H * sy); }
  else if (hz.mode === 'map' && T.scene.mode === 'map') { const k = T.map.k / hz.map.k, cx = (r.l + r.r) / 2, cy = (r.t + r.b) / 2; g.drawImage(hz.cv, mx(hz.map.x) - cx * k, my(hz.map.y) - cy * k, T.W * k, T.H * k); }
  else g.drawImage(hz.cv, 0, 0, T.W, T.H); g.restore();
}
// ---- marks -----------------------------------------------------------------------------------------
function sprite(color, heat) {
  const key = color + heat; if (T.sprites.has(key)) return T.sprites.get(key); const n = 72, c = document.createElement('canvas'); c.width = c.height = n; const x = c.getContext('2d'), im = x.createImageData(n, n), [R, G, B] = rgb(color);
  for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) { const d = Math.hypot(i - n / 2 + .5, j - n / 2 + .5) / (n / 2), core = Math.exp(-((d / .22) ** 2) * 1.15) * 1.12, halo = .2 * Math.exp(-((d / .5) ** 2) * 1.6) * Math.max(0, 1 - d), w = Math.exp(-((d / .15) ** 2)) * heat, o = (j * n + i) * 4; im.data[o] = R + (255 - R) * w; im.data[o + 1] = G + (250 - G) * w; im.data[o + 2] = B + (238 - B) * w; im.data[o + 3] = 255 * Math.min(1, core + halo); }
  x.putImageData(im, 0, 0); T.sprites.set(key, c); return c;
}
const inkOf = s => { const k = s.n >= 0 && T.scene.ink?.(s); return k ? C(k) : C('--star'); };
const mix = (a, b, t) => { const p = rgb(a), q = rgb(b); return `rgb(${p.map((v, i) => Math.round(v + (q[i] - v) * t)).join(',')})`; };
function star(s, q) {
  const col = inkOf(s);
  if (T.dark) {
    g.globalAlpha = clamp(q.a, 0, 1); const heat = q.a > .72 ? .95 : q.a > .4 ? .45 : 0, z = q.r * 4.6;
    const gone = s.g1 ?? s.gone; if (gone) { g.strokeStyle = col; g.lineWidth = 1.1; g.beginPath(); g.arc(q.x, q.y, q.r + 1.1, 0, TAU); g.stroke(); } else g.drawImage(sprite(col, heat), q.x - z, q.y - z, z * 2, z * 2);
  } else {                                      // ink on paper: older facts print lighter, and every disc keeps a hairline of paper round it
    const a = clamp(q.a, 0, 1); if (a < .03) return; const paper = C('--bg'), c = mix(paper, col, Math.min(1, .16 + a * .92)), r = q.r * 1.04, gone = s.g1 ?? s.gone; g.globalAlpha = Math.min(1, a * 8);
    g.beginPath(); g.arc(q.x, q.y, r + (gone ? 1 : .1), 0, TAU);
    if (gone) { g.fillStyle = paper; g.fill(); g.strokeStyle = c; g.lineWidth = 1.1; g.stroke(); } else { g.fillStyle = c; g.fill(); if (q.r > 1.2 && a > .5) { g.strokeStyle = paper; g.lineWidth = .7; g.stroke(); } }
  }
}
function diamond(x, y, r, color, a, hollow) { g.globalAlpha = a; g.beginPath(); g.moveTo(x, y - r); g.lineTo(x + r, y); g.lineTo(x, y + r); g.lineTo(x - r, y); g.closePath(); if (hollow) { g.strokeStyle = color; g.lineWidth = 1; g.stroke(); } else { g.fillStyle = color; g.fill(); } }
// ---- constellation figures -------------------------------------------------------------------------
function tree(pts) {
  if (pts.length < 2) return []; const inT = new Set([0]), d = pts.map(() => Infinity), from = pts.map(() => 0), out = [];
  const upd = k => pts.forEach((p, j) => { if (inT.has(j)) return; const q = (p.x1 - pts[k].x1) ** 2 + (p.y1 - pts[k].y1) ** 2; if (q < d[j]) { d[j] = q; from[j] = k; } }); upd(0);
  while (inT.size < pts.length) { let b = -1; d.forEach((v, j) => { if (!inT.has(j) && (b < 0 || v < d[b])) b = j; }); inT.add(b); out.push([pts[from[b]], pts[b]]); upd(b); } return out;
}
// two stars join when no third star is nearer to both; that closes the loops that give a figure its shape
function edges(pts) {
  if (pts.length > 64 || pts.length < 3) return tree(pts); const out = [], d = (a, b) => (a.x1 - b.x1) ** 2 + (a.y1 - b.y1) ** 2;
  for (let i = 0; i < pts.length; i++) for (let j = i + 1; j < pts.length; j++) { const q = d(pts[i], pts[j]); if (!pts.some((r, k) => k !== i && k !== j && d(pts[i], r) < q && d(pts[j], r) < q)) out.push([pts[i], pts[j]]); } return out;
}
// A figure is drawn only when it can be read: few enough stars, and not so close that lines run together.
export function readable(ns, x = s => s.x1) {
  const small = T.W < 700, pts = ns.filter(s => (s.e1 ?? s.eq) > 0), cap = small ? 40 : 64; if (pts.length < 2 || pts.length > cap) return false; const d = tree(pts).map(([a, b]) => Math.hypot(a.x1 - b.x1, a.y1 - b.y1)).sort((a, b) => a - b); return d[d.length >> 1] >= (small ? 6 : 10);
}
function figure(f, grow) {
  const pts = f.pts.filter(s => s.a1 > .02 && ((s.e1 ?? s.eq) > 0 || f.all)); if (pts.length < 2) return; g.strokeStyle = C(f.color || '--flare'); g.globalAlpha = T.dark ? .5 : .75; g.lineWidth = 1; g.beginPath();
  for (const [a, b] of f.edges ||= edges(pts)) { const dx = b.x1 - a.x1, dy = b.y1 - a.y1, d = Math.hypot(dx, dy), s = a.r1 + 4, e = d - b.r1 - 4; if (e - s < 2) continue; T.segs.push([a.x1, a.y1, b.x1, b.y1]); const t = s + (e - s) * grow; g.moveTo(a.x1 + dx * s / d, a.y1 + dy * s / d); g.lineTo(a.x1 + dx * t / d, a.y1 + dy * t / d); } g.stroke(); g.globalAlpha = 1;
}
// ---- painting ----------------------------------------------------------------------------------------
export const money = v => v >= 1e9 ? `$${v / 1e9}B` : v >= 1e6 ? `$${v / 1e6}M` : `$${v / 1e3}K`;
export function text(s, x, y, { size = 12, weight = 400, color = '--ink-3', align = 'left', base = 'middle', halo = false } = {}) { g.font = `${weight} ${size}px ${FONT}`; g.textAlign = align; g.textBaseline = base; if (halo) { g.strokeStyle = C('--sky-1'); g.lineWidth = 4; g.lineJoin = 'round'; g.strokeText(s, x, y); } g.fillStyle = C(color); g.fillText(s, x, y); return g.measureText(s).width; }
export const pen = { g, text, diamond: (x, y, r, k, a = 1, hollow = false) => { diamond(x, y, r, C(k), a, hollow); g.globalAlpha = 1; }, C, line(x0, y0, x1, y1, k = '--line', w = 1) { g.strokeStyle = C(k); g.lineWidth = w; g.beginPath(); g.moveTo(x0, y0); g.lineTo(x1, y1); g.stroke(); } };

function axis(a) {
  if (a <= 0 || T.scene.axis === 'none') return; const r = box(), S = T.scene, side = S.axis || 'right', X = side === 'right' ? r.r : r.l, dir = side === 'right' ? 1 : -1, foot = py(LO), hor = foot + BAND(), z = (T.cam.v1 - T.cam.v0);
  g.globalAlpha = a; g.lineWidth = 1;
  for (let d = 4; d <= 10; d++) for (let k = 1; k < 10; k++) {
    const v = Math.log10(k) + d; if (v < Math.max(LO, T.cam.v0) || v > T.cam.v1) continue; const y = Math.round(py(v)) + .5; if (y > r.b || y < r.t - 1) continue;
    if (k === 1 || (z < 1.3 && (k === 2 || k === 5))) { g.strokeStyle = C('--ink'); g.globalAlpha = a * (T.dark ? .085 : .12); const q = S.quiet, from = q && y > q[1] && y < q[1] + q[3] ? q[0] + q[2] + 16 : r.l; g.beginPath(); g.moveTo(from, y); g.lineTo(r.r, y); g.stroke(); g.globalAlpha = a; text(money(k * 10 ** d), X + dir * 12, y, { align: side === 'right' ? 'left' : 'right' }); }
    g.strokeStyle = C(k === 1 ? '--ink-3' : '--line'); g.beginPath(); g.moveTo(X, y); g.lineTo(X + dir * (k === 1 ? 7 : k === 5 ? 5 : 3), y); g.stroke();
  }
  if (S.axisTitle !== false) text('Equity raised', side === 'right' ? Math.min(T.W - 12, r.r + 82) : 12, r.t - 16, { align: side === 'right' ? 'right' : 'left' });
  if (hor <= T.H && foot >= r.t) { g.strokeStyle = C('--ink-3'); g.globalAlpha = a * .55; g.beginPath(); g.moveTo(0, Math.round(hor) + .5); g.lineTo(T.W, Math.round(hor) + .5); g.stroke(); g.globalAlpha = a; text(T.W < 700 ? 'unknown' : 'none known', T.W < 700 && dir > 0 ? T.W - 3 : X + dir * 12, foot + BAND() / 2 + 1, { align: T.W < 700 || side !== 'right' ? 'right' : 'left' }); }
  g.strokeStyle = C('--ink-3'); for (const c of L().cols) { const x = px(c.x); if (x < r.l || x > r.r) continue; g.beginPath(); g.moveTo(x, r.b); g.lineTo(x, r.b + (c.n > 100 ? 7 : 4)); g.stroke(); }
  g.globalAlpha = 1;
}
function land(a) {
  const G = T.scene.geo; if (!G || a <= 0) return; g.globalAlpha = a; const path = polys => { g.beginPath(); for (const ring of polys) { ring.forEach(([x, y], i) => i ? g.lineTo(mx(x), my(y)) : g.moveTo(mx(x), my(y))); } };
  const rings = G.tx.geometry.coordinates.flatMap(p => p); path(rings); g.closePath(); g.fillStyle = C('--land'); g.fill();
  const z = zoomed(); if (z > 1.8) { g.globalAlpha = a * clamp((z - 1.8) / 2, 0, 1); path(G.countyLines.geometry.coordinates); g.strokeStyle = C('--line'); g.lineWidth = .8; g.stroke(); g.globalAlpha = a; }
  if (T.scene.roads && z > 6) { g.globalAlpha = a * clamp((z - 6) / 5, 0, .9); g.strokeStyle = C('--line'); g.lineWidth = 1.2; const r = box(), pad = .02, x0 = T.map.x - (r.r - r.l) / 2 / .857 / T.map.k - pad, x1 = T.map.x + (r.r - r.l) / 2 / .857 / T.map.k + pad, y0 = T.map.y - (r.b - r.t) / 2 / T.map.k - pad, y1 = T.map.y + (r.b - r.t) / 2 / T.map.k + pad; g.beginPath(); for (const l of T.scene.roads) { if (l.x1 < x0 || l.x0 > x1 || l.y1 < y0 || l.y0 > y1) continue; l.p.forEach(([x, y], i) => i ? g.lineTo(mx(x), my(y)) : g.moveTo(mx(x), my(y))); } g.stroke(); g.globalAlpha = a; }
  path(rings); g.closePath(); g.strokeStyle = C('--ink-3'); g.lineWidth = 1; g.globalAlpha = a * .8; g.stroke(); g.globalAlpha = 1;
}
let prev = null;                                 // what the last scene was, so its frame can fade out
function paint(t) {
  const S = T.scene; if (!S || !T.W) return; const dpr = canvas.width / T.W, W = T.W, H = T.H; g.setTransform(dpr, 0, 0, dpr, 0, 0); g.globalAlpha = 1; g.globalCompositeOperation = 'source-over';
  const bg = g.createLinearGradient(0, 0, 0, H); bg.addColorStop(0, C('--sky-0')); bg.addColorStop(1, C('--sky-1')); g.fillStyle = bg; g.fillRect(0, 0, W, H);
  const e = ease(t); if (T.old) drawHaze(T.old, 1 - e); drawHaze(T.haze, T.old ? e : e);
  const was = prev === S.mode ? 1 : e; if (S.mode === 'sky' && S.frame !== false) axis(was); if (S.mode === 'map') land(was);
  T.segs = []; S.under?.(e, pen); if (S.lines) T.segs = S.lines();
  if (T.figs) T.figs.forEach(f => figure(f, 1 - (1 - clamp(t * 1.6 - .6, 0, 1)) ** 3));
  // On the map many stars share one town. Added light would burn a city to a white blot, so there each star covers the last.
  if (T.dark && S.mode !== 'map') g.globalCompositeOperation = 'lighter';
  const tops = []; for (const s of SKY.stars) { const q = at(s, t); s.x = q.x; s.y = q.y; s.a = q.a; s.r = q.r; if (q.a < .015 || q.x < -12 || q.x > W + 12 || q.y < -12 || q.y > H + 12) continue; if (s.on && S.lit) tops.push(s); else star(s, q); }
  for (const s of tops) star(s, s);
  g.globalCompositeOperation = 'source-over';
  for (const x of T.extras) { const q = at(x, t); x.xx = q.x; x.yy = q.y; if (q.a < .015) continue; if (x.star) { if (T.dark) g.globalCompositeOperation = 'lighter'; star({ n: -1, gone: false }, q); g.globalCompositeOperation = 'source-over'; } else diamond(q.x, q.y, q.r, C(x.color || '--brand'), q.a, x.hollow); } g.globalAlpha = 1;
  if (t >= 1) { prev = S.mode; names(); } S.over?.(e, pen, t); reticle();
}
// does a constellation line pass through the box? a name moves aside before a line may cross it
const crossed = b => (T.segs || []).some(([x0, y0, x1, y1]) => { const n = Math.ceil(Math.hypot(x1 - x0, y1 - y0) / 6); for (let i = 0; i <= n; i++) { const x = x0 + (x1 - x0) * i / n, y = y0 + (y1 - y0) * i / n; if (x > b[0] && x < b[2] && y > b[1] && y < b[3]) return true; } return false; });
function names() {
  const S = T.scene; T.named = []; T.taken = []; if (!S.names) return; const max = S.names === true ? (T.W < 700 ? 6 : 14) : S.names, r = box(), taken = (S.quiet ? [[S.quiet[0], S.quiet[1], S.quiet[0] + S.quiet[2], S.quiet[1] + S.quiet[3]]] : []).concat(S.avoid || []), size = 12.5; g.font = `500 ${size}px ${FONT}`;
  const floor = S.mode === 'sky' ? py(LO) + BAND() - 1 : T.H, near = new Map(), key = (x, y) => (x >> 5) + ',' + (y >> 5); for (const s of SKY.stars) if (s.a > .3) { const k = key(s.x, s.y); (near.get(k) || near.set(k, []).get(k)).push(s); }
  const busy = b => { let n = 0; for (let i = b[0] >> 5; i <= b[2] >> 5; i++) for (let j = b[1] >> 5; j <= b[3] >> 5; j++) for (const s of near.get(i + ',' + j) || []) if (s.x + s.r > b[0] && s.x - s.r < b[2] && s.y + s.r > b[1] && s.y - s.r < b[3]) n++; return n; };
  let list = SKY.stars.filter(s => s.a > .25 && s.x > r.l && s.x < r.r && s.y > r.t - 10 && s.y < r.b && (!S.lit || s.on) && !s.put); if (S.lit && list.length > 400) list = list.filter(s => s.e1 > 0); list.sort((a, b) => (S.eq ? S.eq(b) - S.eq(a) : b.eq - a.eq));
  for (const s of list.slice(0, 500)) {
    if (T.named.length >= max) break; const w = g.measureText(s.name).width; if (w > 220) continue; const o = s === S.picked ? Math.max(6, s.r + 5) + 13 : s.r + 6, spots = [[s.x + o, s.y], [s.x - o - w, s.y], [s.x - w / 2, s.y - o - 7], [s.x - w / 2, s.y + o + 7]];
    for (const [x, y, free] of [...spots.map(p => [...p, 1]), ...spots]) { const b = [x - 2, y - 8, x + w + 2, y + 8]; if (b[0] < 6 || b[2] > r.r - 2 || b[1] < 4 || b[3] > floor || taken.some(q => b[0] < q[2] && b[2] > q[0] && b[1] < q[3] && b[3] > q[1]) || busy(b) || (free && crossed(b))) continue; taken.push([b[0] - 6, b[1] - 3, b[2] + 6, b[3] + 3]); text(s.name, x, y, { size, weight: 500, color: '--ink-2', halo: !free && crossed(b) }); T.named.push(s); break; }
  }
  T.taken = taken;
}
function reticle() {
  for (const s of new Set([T.scene.picked, T.focus, T.hover])) if (s && s.a > .01) { const x = s.xx ?? s.x, y = s.yy ?? s.y, r = Math.max(6, (s.r1 || s.r) + 5); g.globalAlpha = 1; g.strokeStyle = C('--ink'); g.lineWidth = 1.2; g.beginPath(); g.arc(x, y, r, 0, TAU); for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) { g.moveTo(x + dx * (r + 2), y + dy * (r + 2)); g.lineTo(x + dx * (r + 7), y + dy * (r + 7)); } g.stroke(); }
}
// ---- the names under the horizon and the tip: real elements, so they can be tapped and read out --------------------
function labels() {
  const S = T.scene; if (S.mode !== 'sky' || S.frame === false) { layer.replaceChildren(); return; } const r = box(), placed = [], out = []; g.font = `500 13px ${FONT}`; const y = Math.min(py(LO) + BAND(), S.interactive ? T.H - 50 : Infinity) + (S.drop || 0); if (y > T.H - 20) { layer.replaceChildren(); return; }      // close up, the names stay at the foot of the sky
  const cols = [...L().cols].sort((a, b) => b.n - a.n), side = (nm, x) => { const w = g.measureText(nm).width + 16; return [x - w / 2, x + w / 2]; }, big = cols.filter(c => c.n >= 60 && px(c.x) >= r.l && px(c.x) <= r.r + 1).map(c => [c, side(c.m.short, px(c.x))]);   // a large metro always keeps room for its short name
  for (const c of cols) { const x = px(c.x); if (x < r.l || x > r.r + 1) continue; for (const nm of [c.m.name, c.m.short]) { const b = side(nm, x); if (b[0] < 0 || b[1] > T.W || nm !== c.m.short && big.some(([o, q]) => o !== c && b[0] < q[1] && b[1] > q[0]) || placed.some(p => b[0] < p[1] && b[1] > p[0])) continue; if (nm === c.m.short && c.n < 60) break; placed.push(b); out.push([c, nm, x]); break; } }
  if (!out.length) { const mid = (T.cam.u0 + T.cam.u1) / 2, c = [...L().cols].sort((a, b) => Math.abs(a.x - mid) / a.hw - Math.abs(b.x - mid) / b.hw)[0]; if (c) out.push([c, c.m.name, (r.l + r.r) / 2]); }          // between two names, the nearest metro still says where this is
  const yr = S.year, lit = S.tally && (S.lit || yr) ? new Map() : null; if (lit) for (const n of S.lit || SKY.stars.keys()) { if (SKY.stars[n].extra && !S.lit || yr && !yr(SKY.stars[n])) continue; const m = SKY.stars[n].m; lit.set(m, (lit.get(m) || 0) + 1); }
  layer.innerHTML = out.sort((a, b) => a[2] - b[2]).map(([c, nm, x]) => `<button class="mlabel${lit && !lit.get(c.i) ? " off" : ""}" data-metro="${c.m.key}" style="left:${x.toFixed(1)}px;top:${(y + 9).toFixed(1)}px" aria-label="${c.m.name}, ${c.n.toLocaleString('en-US')} startups. Zoom to it"><b>${nm}</b>${S.cityFigs?.get(c.i) ? `<span class="pair">${S.cityFigs.get(c.i)}</span>` : ''}<span>${lit ? `${(lit.get(c.i) || 0).toLocaleString('en-US')}${T.W < 700 || yr ? '' : ' of '}` : ''}${lit && (T.W < 700 || yr) ? '' : c.n.toLocaleString('en-US')}</span></button>`).join('');
}
const tipEl = document.createElement('div'); tipEl.className = 'stage-tip'; tipEl.hidden = true;
export function tip(s) {
  if (!s || !T.scene?.tip) { tipEl.hidden = true; return; } if (tipEl.parentNode !== T.host) T.host.append(tipEl); tipEl.innerHTML = T.scene.tip(s); tipEl.hidden = false; const x = s.xx ?? s.x, y = s.yy ?? s.y, w = tipEl.offsetWidth, h = tipEl.offsetHeight; tipEl.style.left = clamp(x + 16 + w > T.W - 8 ? x - w - 16 : x + 16, 6, Math.max(6, T.W - w - 6)) + 'px'; tipEl.style.top = clamp(y - h - 8, 6, T.H - h - 6) + 'px';
}
layer.onclick = e => { const b = e.target.closest('[data-metro]'); if (b) T.scene.onmetro?.(b.dataset.metro); };
// ---- pointer, wheel, keys ------------------------------------------------------------------------------
const reach = s => s.a > (T.scene.lit ? .2 : .03);
function near(e) { const b = canvas.getBoundingClientRect(), x = e.clientX - b.left, y = e.clientY - b.top; let best = null, d = (e.pointerType === 'touch' ? 24 : 13) ** 2; for (const s of SKY.stars) { if (!reach(s)) continue; const q = (s.x - x) ** 2 + (s.y - y) ** 2 - (s.on && T.scene.lit ? 40 : 0); if (q < d) { d = q; best = s; } } for (const s of T.extras) { if (s.dying) continue; const q = (s.xx - x) ** 2 + (s.yy - y) ** 2; if (q < d) { d = q; best = s; } } return best; }
const touches = new Map(); let drag = null, settle = 0;
function live0() { tip(null); targets(); for (const s of SKY.stars) { s.x0 = s.x1; s.y0 = s.y1; s.a0 = s.a1; s.r0 = s.r1; } if (typeof T.scene.extras === 'function') T.extras = T.scene.extras().map(e => ({ ...e, x1: e.x, y1: e.y, a1: e.a ?? 1, r1: e.r ?? 3, h: 0 })); figs(); T.dur = 0; cancelAnimationFrame(T.raf); labels(); paint(1); clearTimeout(settle); settle = setTimeout(() => { if (!T.scene) return; if (T.scene.haze !== false) T.haze = haze(); T.scene.oncam?.(T.scene.mode === 'map' ? T.map : T.cam); paint(1); }, 140); }
// Zooming in stops where fewer than eight stars would be left to look at; on the map, where none would.
const enough = (x, y, k, min = 8) => { const r = box(), x0 = x - (x - r.l) / k, x1 = x + (r.r - x) / k, y0 = y - (y - r.t) / k, y1 = y + (r.b - y) / k; let n = 0; for (const s of SKY.stars) if (reach(s) && s.x1 > x0 && s.x1 < x1 && s.y1 > y0 && s.y1 < y1 && ++n >= min) return true; return false; };
function zoomAt(x, y, k) {
  if (k > 1 && !enough(x, y, k, T.scene.mode === 'map' ? 1 : 8)) return;
  const r = box(); if (T.scene.mode === 'map') { const m = T.map, h = mapHome(), n = clamp(m.k * k, h.k * .8, h.k * 900), lon = m.x + (x - (r.l + r.r) / 2) / .857 / m.k, lat = m.y - (y - (r.t + r.b) / 2) / m.k; T.map = { k: n, x: lon - (x - (r.l + r.r) / 2) / .857 / n, y: lat + (y - (r.t + r.b) / 2) / n }; return live0(); }
  const c = T.cam, f = fullCam(), a = (x - r.l) / (r.r - r.l), b = 1 - (y - r.t) / (r.b - BAND() - r.t), du = clamp((c.u1 - c.u0) / k, .004, 1), dv = clamp((c.v1 - c.v0) / k, .12, f.v1 - f.v0), u = c.u0 + a * (c.u1 - c.u0), v = c.v0 + b * (c.v1 - c.v0); T.cam = keep({ u0: u - a * du, u1: u - a * du + du, v0: v - b * dv, v1: v - b * dv + dv }); live0();
}
const keep = c => { const f = fullCam(), du = c.u1 - c.u0, dv = c.v1 - c.v0, u0 = clamp(c.u0, -.04 * du, 1.04 - du > 0 ? 1.04 - du : 0), v0 = clamp(c.v0, f.v0, Math.max(f.v0, f.v1 + .2 - dv)); return du >= .999 ? { ...f, v0: v0, v1: v0 + dv } : { u0, u1: u0 + du, v0, v1: v0 + dv }; };
function pan(dx, dy) { const r = box(); if (T.scene.mode === 'map') T.map = { ...T.map, x: T.map.x - dx / .857 / T.map.k, y: T.map.y + dy / T.map.k }; else { const c = T.cam, du = -dx / (r.r - r.l) * (c.u1 - c.u0), dv = dy / (r.b - BAND() - r.t) * (c.v1 - c.v0); T.cam = keep({ u0: c.u0 + du, u1: c.u1 + du, v0: c.v0 + dv, v1: c.v1 + dv }); } live0(); }
function zoomTo(cam, ms = 800) { if (T.scene.mode === 'map') T.map = cam; else T.cam = keep(cam); show({ ...T.scene, cam: T.scene.mode === 'map' ? T.scene.cam : T.cam, map: T.map }, ms); }
function home(ms = 700) { T.scene.mode === 'map' ? zoomTo(mapHome(), ms) : zoomTo(fullCam(), ms); }
canvas.addEventListener('wheel', e => { if (!T.scene?.interactive) return; e.preventDefault(); const b = canvas.getBoundingClientRect(); zoomAt(e.clientX - b.left, e.clientY - b.top, Math.exp(-e.deltaY * (e.ctrlKey ? .01 : .0022))); }, { passive: false });
canvas.onpointerdown = e => { if (!T.scene) return; touches.set(e.pointerId, [e.clientX, e.clientY]); drag = { x: e.clientX, y: e.clientY, moved: false }; if (T.scene.interactive) canvas.setPointerCapture(e.pointerId); };
canvas.onpointermove = e => {
  if (!T.scene) return;
  if (touches.has(e.pointerId) && T.scene.interactive) {
    const p = touches.get(e.pointerId), q = [e.clientX, e.clientY];
    if (touches.size === 2) { const o = [...touches.entries()].find(([k]) => k !== e.pointerId)[1], b = canvas.getBoundingClientRect(), k = Math.hypot(q[0] - o[0], q[1] - o[1]) / Math.max(1, Math.hypot(p[0] - o[0], p[1] - o[1])); touches.set(e.pointerId, q); drag.moved = true; return zoomAt((q[0] + o[0]) / 2 - b.left, (q[1] + o[1]) / 2 - b.top, k); }
    if (drag && (drag.moved || Math.hypot(q[0] - drag.x, q[1] - drag.y) > 5)) { drag.moved = true; touches.set(e.pointerId, q); T.hover = null; tip(null); canvas.style.cursor = 'grabbing'; return pan(q[0] - p[0], q[1] - p[1]); } return;
  }
  if (e.pointerType === 'touch') return; const s = near(e); if (s !== T.hover) { T.hover = s; canvas.style.cursor = s ? 'pointer' : ''; if (!T.dur) paint(1); tip(s); T.scene.onhover?.(s); }
};
canvas.onpointerup = canvas.onpointercancel = e => { const d = drag; touches.delete(e.pointerId); if (!touches.size) drag = null; canvas.style.cursor = ''; if (e.type === 'pointerup' && d && !d.moved && T.scene) { const s = near(e); T.focus = null; if (s || !T.scene.keepPick) T.scene.onpick?.(s, e); } };
canvas.onpointerleave = () => { if (T.hover) { T.hover = null; if (T.scene && !T.dur) paint(1); tip(null); T.scene?.onhover?.(null); } };
canvas.ondblclick = e => { if (T.scene?.interactive && !near(e)) { const b = canvas.getBoundingClientRect(); zoomAt(e.clientX - b.left, e.clientY - b.top, 2); } };
canvas.onblur = () => { T.focus = null; tip(null); if (T.scene && !T.dur) paint(1); };
canvas.addEventListener('keydown', e => {
  const S = T.scene; if (!S || e.metaKey || e.ctrlKey || e.altKey) return; const f = T.focus, all = () => SKY.stars.filter(reach).concat(T.extras.filter(x => !x.dying)), X = s => s.xx ?? s.x, Y = s => s.yy ?? s.y, order = () => all().sort((a, b) => (b.eq || 0) - (a.eq || 0) || (a.n ?? 0) - (b.n ?? 0));
  const go = s => { if (!s) return; T.focus = s; if (S.interactive && S.mode === 'sky' && (X(s) < box().l || X(s) > box().r || Y(s) < box().t || Y(s) > box().b)) { const du = T.cam.u1 - T.cam.u0, dv = T.cam.v1 - T.cam.v0, u = L().u(s), v = s.eq ? lv(s.eq) : LO; T.cam = keep({ u0: u - du / 2, u1: u + du / 2, v0: v - dv / 2, v1: v + dv / 2 }); live0(); } paint(1); tip(s); live.textContent = tipEl.innerText || s.name; };
  const dir = { ArrowRight: [1, 0], ArrowLeft: [-1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
  if (dir) { e.preventDefault(); e.stopPropagation(); if (!f) return go(order()[0]); let best = null, bd = Infinity; for (const s of all()) { if (s === f) continue; const dx = X(s) - X(f), dy = Y(s) - Y(f), al = dx * dir[0] + dy * dir[1], ac = Math.abs(dx * dir[1] + dy * dir[0]); if (al <= .01 || ac > al * 1.8) continue; const d = al + ac * 1.6; if (d < bd) { bd = d; best = s; } } go(best); }
  else if (e.key === 'n' || e.key === 'p') { e.stopPropagation(); const o = order(), i = f ? o.indexOf(f) : -1; go(o[(i + (e.key === 'n' ? 1 : -1) + o.length) % o.length]); }
  else if (e.key === 'Enter' && f) { e.preventDefault(); S.onpick?.(f, e); }
  else if (S.interactive && (e.key === '+' || e.key === '=' || e.key === '-')) { e.preventDefault(); zoomAt(f ? X(f) : T.W / 2, f ? Y(f) : T.H / 2, e.key === '-' ? 1 / 1.5 : 1.5); }
  else if (S.interactive && e.key === '0') home();
});
// what a star says of itself
const esc = s => String(s ?? '').replace(/[&<>"']/g, m => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[m])), usd = n => n >= 1e9 ? `$${(n / 1e9).toFixed(1)}B` : n >= 1e6 ? `$${(n / 1e6).toFixed(n >= 1e8 ? 0 : 1).replace(/\.0$/, '')}M` : `$${Math.round(n / 1e3)}K`;
export const starTip = s => `<b>${esc(s.name)}</b><span>${s.eq ? `${usd(s.eq)} equity raised` : s.round ? 'a round on record, equity amount not known' : 'no equity round found'}</span><span>${esc([s.city, SKY.industries[s.inds[0]]?.label].filter(Boolean).join(', '))}${s.gone ? `, ${{ acquired: 'acquired', public: 'went public', shut_down: 'shut down', moved_out: 'HQ left Texas', exited: 'listed as exited' }[s.status]}` : ''}</span>`;
