// The opening. Stars scattered over the sky drift in and join into the outline of Texas; it fills, the sun comes up
// behind it, the name appears, and the logo goes to its place in the header while the sky opens behind it.
// It plays over a page that is already loading, once a visit, and any key, click or scroll ends it.
const BODY = 'M5.2 18.9L6 21.2L8.2 22.6L8.8 22.7L9.2 22.2L9.5 20.8L12.1 20.8L12.4 21.3L12.5 21L15.2 25.4L16 25.7L15.8 26.5L16.8 28.7L20.2 30L20.4 28.9L20.6 29.4L20.2 26.9L20.9 25.2L26 21.4L27.2 21.1L27.9 18.1L26.8 15.6L26.8 12.1L25.6 12L24.4 11.1L24.1 11.9L23.8 11.2L19.2 11.1L18.7 10.7L17.5 10.8L16.2 10.3L16.2 10L15.4 10.1L15 9.5L15 5.2L8.9 5.2L8.9 15.7L1.8 15.9Z', STAR = 'M19.1 16.5L21.7 16.6L19.7 18.1L20.4 20.6L18.3 19.1L16.2 20.6L16.9 18.1L14.9 16.6L17.4 16.5L18.3 14.1Z', SUN = 'M15 4.3L15.3 4.3L15.6 4.5L15.8 4.8L15.9 5.1L15.9 9L16.5 9.1L16.8 9.3L17.1 9.6L17.6 9.8L18.9 9.7L19.3 9.9L19.6 10.2L24 10.3L24.4 10.2L24.6 10.2L25 10.3L26 11L27.1 11.2L27.5 11.5L27.8 12.1L27.8 15.4L28.8 17.8L28.8 18.3A11.3 11.3 0 0 0 15 4.3Z';
const POINTS = [[8.9, 5.2], [8.9, 15.7], [1.8, 15.9], [5.2, 18.9], [6, 21.2], [8.2, 22.6], [9.5, 20.8], [12.5, 21], [16, 25.7], [16.8, 28.7], [20.2, 30], [20.9, 25.2], [27.2, 21.1], [27.9, 18.1], [26.8, 15.6], [26.8, 12.1], [15.4, 10.1], [15, 5.2]];
const SUN_AT = [20.2, 13.2, 11.3], STAR_AT = [18.3, 17.6], WORD = 'TexAsterism', GO = 2.55, END = 3.2;
const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x)), span = (t, a, b) => clamp((t - a) / (b - a)), mix = (a, b, k) => a + (b - a) * k;
const out = k => 1 - (1 - k) ** 3, both = k => k < .5 ? 4 * k ** 3 : 1 - (-2 * k + 2) ** 3 / 2, back = k => 1 + 2.2 * (k - 1) ** 3 + 1.2 * (k - 1) ** 2;
const chance = n => { const x = Math.sin(n * 127.1 + 11.7) * 43758.5453; return x - Math.floor(x); };
let on = false;

export function play(canvas = document.getElementById('opening')) {
  if (on || matchMedia('(prefers-reduced-motion: reduce)').matches) { canvas?.remove(); return; } on = true;
  if (canvas && performance.now() > 3000) { canvas.remove(); on = false; return; }                          // arrived too late to be an opening
  if (!canvas) { canvas = document.createElement('canvas'); canvas.id = 'opening'; canvas.setAttribute('aria-hidden', 'true'); document.body.append(canvas); }
  const g = canvas.getContext('2d'), css = getComputedStyle(document.documentElement), C = k => css.getPropertyValue(k).trim(), dark = document.documentElement.dataset.theme !== 'light';
  const bg = C('--bg'), ink = C('--ink'), gold = C('--star'), line = C('--flare'), body = new Path2D(BODY), star = new Path2D(STAR), sun = new Path2D(SUN);
  const brand = document.querySelector('.brand'), mark = brand.querySelector('.mark'), name = brand.querySelector('.brand-name'), dust = Array.from({ length: 110 }, (_, i) => [chance(i), chance(i + 500), .5 + chance(i + 900) * .9, chance(i + 1300) * 6.3]);
  let t = 0, last = 0, began = 0, leaving = 0, W, H, font = false; document.fonts?.load('40px Gloock').then(() => { font = true; });
  const glow = (x, y, r, a) => { if (a <= 0) return; g.globalAlpha = a; g.fillStyle = dark ? '#fff1d8' : line; g.beginPath(); g.arc(x, y, r, 0, 7); g.fill(); if (!dark) return; const h = g.createRadialGradient(x, y, 0, x, y, r * 5); h.addColorStop(0, 'rgba(243,183,101,.5)'); h.addColorStop(1, 'rgba(243,183,101,0)'); g.fillStyle = h; g.beginPath(); g.arc(x, y, r * 5, 0, 7); g.fill(); };
  const stop = () => { on = false; brand.style.visibility = ''; canvas.remove(); ['pointerdown', 'keydown', 'wheel'].forEach(e => removeEventListener(e, skip, true)); };
  const skip = () => { leaving ||= 1; brand.style.visibility = ''; };
  function frame(now) {
    began ||= now; if (now - began > 5500) leaving ||= 1; const dt = last ? Math.min(.034, (now - last) / 1000) : 0; last = now; t += dt;                 // a busy moment holds the picture, it does not jump
    if (leaving) { leaving -= dt * 6; if (leaving <= 0) return stop(); canvas.style.opacity = leaving; }
    if (t >= END) return stop();
    const d = Math.min(2, devicePixelRatio || 1); if (W !== innerWidth || H !== innerHeight || canvas.width !== Math.round(innerWidth * d)) { W = innerWidth; H = innerHeight; canvas.width = Math.round(W * d); canvas.height = Math.round(H * d); }
    canvas.style.background = 'none'; g.setTransform(d, 0, 0, d, 0, 0); g.globalCompositeOperation = 'source-over'; g.clearRect(0, 0, W, H);
    const fly = both(span(t, GO, END - .05)), size = Math.min(W * .5, H * .4, 300), R = mark.getBoundingClientRect(), u = mix(size, R.width, fly) / 32, ox = mix((W - size) / 2, R.left, fly), oy = mix(H * .44 - size * .56, R.top, fly), X = x => ox + x * u, Y = y => oy + y * u;
    if (fly && !leaving) brand.style.visibility = 'hidden';
    const fill = span(t, 1.35, 1.7), up = out(span(t, 1.45, 2.15)), pop = back(span(t, 1.85, 2.15));
    // the field
    g.fillStyle = dark ? '#fff1d8' : line; dust.forEach(([x, y, r, p], i) => { g.globalAlpha = span(t, i / 300, .3 + i / 300) * (.28 + .22 * Math.sin(t * 2.4 + p)) * (1 - fly); g.beginPath(); g.arc(x * W, y * H - fly * 26 * r, r, 0, 7); g.fill(); });
    // the sun, hidden by the state with a thin gap between them
    if (up > 0) {
      const sx = mix(15.5, SUN_AT[0], up), sy = mix(18, SUN_AT[1], up), r = SUN_AT[2] * mix(.35, 1, up), a = Math.sin(Math.PI * span(t, 1.45, 2.75)) * .55 * (1 - fly);
      const halo = () => { if (!dark || a <= 0) return; const h = g.createRadialGradient(X(sx), Y(sy), r * u * .7, X(sx), Y(sy), r * u * 2.3); h.addColorStop(0, 'rgba(243,183,101,.75)'); h.addColorStop(1, 'rgba(243,183,101,0)'); g.globalAlpha = a; g.fillStyle = h; g.globalCompositeOperation = 'destination-over'; g.fillRect(0, 0, W, H); g.globalCompositeOperation = 'source-over'; };
      g.globalAlpha = 1; g.fillStyle = gold; g.save(); g.translate(ox, oy); g.scale(u, u); if (up < 1) { g.beginPath(); g.arc(sx, sy, r, 0, 7); g.save(); g.clip(); g.fillRect(0, 0, 32, 18.3); g.restore(); g.globalCompositeOperation = 'destination-out'; g.lineWidth = 1.9; g.lineJoin = 'round'; g.stroke(body); g.fill(body); } else { g.globalCompositeOperation = 'destination-out'; g.fill(body); g.globalCompositeOperation = 'source-over'; g.fill(sun); } g.restore(); halo();
    }
    if (fill > 0) { const p = new Path2D(); p.addPath(body); if (pop > 0) p.addPath(star, new DOMMatrix().translate(...STAR_AT).scale(pop).translate(-STAR_AT[0], -STAR_AT[1])); g.save(); g.translate(ox, oy); g.scale(u, u); g.globalAlpha = fill; g.fillStyle = ink; g.fill(p, 'evenodd'); g.restore(); }
    // the asterism: each star comes from its own place in the field, then the line runs round
    const fade = 1 - span(t, 1.5, 1.8);
    if (fade > 0) {
      const at = POINTS.map(([x, y], i) => { const k = both(span(t, .25 + i * .011, .95 + i * .011)), a = k * (1 - k) * 1.1, fx = (.06 + chance(i + 40) * .88) * W, fy = (.08 + chance(i + 77) * .84) * H, tx = X(x), ty = Y(y); return [mix(fx, tx, k) - (ty - fy) * a * .35, mix(fy, ty, k) + (tx - fx) * a * .35]; });
      const far = out(span(t, .95, 1.5)) * POINTS.length; g.strokeStyle = line; g.lineWidth = 1.4; g.globalAlpha = fade * .95; g.beginPath();
      for (let i = 0; i < far; i++) { const [a, b] = [at[i], at[(i + 1) % at.length]], k = Math.min(1, far - i); g.moveTo(...a); g.lineTo(mix(a[0], b[0], k), mix(a[1], b[1], k)); } g.stroke();
      at.forEach(([x, y], i) => glow(x, y, 1.5 + chance(i + 9) * 1.3, span(t, i * .008, .22 + i * .008) * fade));
    }
    // the name, letter by letter
    if (t > 1.8 && font) {
      const N = name.getBoundingClientRect(), fs = mix(size * .235, parseFloat(getComputedStyle(name).fontSize), fly); g.font = `400 ${fs}px Gloock`; g.fillStyle = ink; g.textBaseline = 'alphabetic'; const gap = -.012 * fs, wide = g.measureText(WORD).width + gap * WORD.length, m = g.measureText('A'), up0 = m.fontBoundingBoxAscent, dn = m.fontBoundingBoxDescent;
      const x = mix((W - wide) / 2, N.left, fly), y = mix(H * .44 + size * .68, N.top + N.height / 2 + (up0 - dn) / 2, fly);
      [...WORD].forEach((c, i) => { const k = out(span(t, 1.85 + i * .035, 2.15 + i * .035)); g.globalAlpha = k; g.fillText(c, x + g.measureText(WORD.slice(0, i + 1)).width - g.measureText(c).width + gap * i, y + (1 - k) * fs * .22); });
    }
    g.globalCompositeOperation = 'destination-over'; g.globalAlpha = 1 - span(fly, .1, .9); g.fillStyle = bg; g.fillRect(0, 0, W, H); g.globalAlpha = 1;
    requestAnimationFrame(frame);
  }
  ['pointerdown', 'keydown', 'wheel'].forEach(e => addEventListener(e, skip, { capture: true, passive: true })); requestAnimationFrame(frame);
}
if (document.getElementById('opening')) play();
