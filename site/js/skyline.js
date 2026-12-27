// The Caprock horizon: metros west to east along an escarpment, one light per tracked startup above its city.
import { D, F, esc, num } from './core.js';

// height of the ground above the baseline: high plains in the west, stepping down off the caprock
const PROFILE = [[0, 34], [.2, 34], [.215, 22], [.27, 22], [.285, 12], [.5, 12], [.512, 7], [.74, 7], [.752, 3], [1, 3]];
const ground = x => { for (let i = 1; i < PROFILE.length; i++) if (x <= PROFILE[i][0]) { const [a, b] = PROFILE[i - 1], [c, d] = PROFILE[i]; return b + (d - b) * (x - a) / (c - a || 1); } return 3; };
const css = v => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
const rand = seed => () => (seed = (seed * 16807) % 2147483647) / 2147483647;

export function skyline(el, onPick) {
  el.classList.add('sky');
  el.innerHTML = '<canvas aria-hidden="true"></canvas><div class="sky-metros" role="group" aria-label="Metros, west to east. Select one to filter"></div>';
  const canvas = el.querySelector('canvas'), row = el.querySelector('.sky-metros');
  let cos = [], year = 9999, seen = '';
  function draw() {
    const W = el.clientWidth, H = el.clientHeight; if (!W || !H) return;
    const dpr = Math.min(2, devicePixelRatio || 1); canvas.width = W * dpr; canvas.height = H * dpr;
    const g = canvas.getContext('2d'); g.scale(dpr, dpr);
    const base = H - 38, scale = Math.min(1, H / 170);
    const live = cos.filter(c => (c.first_seen ?? 0) <= year);
    const by = new Map(); for (const c of live) if (c.metroKey && c.metroKey !== 'rest-of-texas') (by.get(c.metroKey) || by.set(c.metroKey, []).get(c.metroKey)).push(c);
    const shown = D.metros.filter(m => by.has(m.key) || F.metros.has(m.key)).sort((a, b) => (by.get(b.key)?.length || 0) - (by.get(a.key)?.length || 0))
      .slice(0, W < 520 ? 5 : W < 900 ? 7 : 10).sort((a, b) => a.lon - b.lon);
    const weight = shown.map(m => 1 + Math.sqrt(by.get(m.key)?.length || 0) / 16), total = weight.reduce((a, b) => a + b, 0);
    let at = 0; const xs = weight.map(w => { const x = (at + w / 2) / total; at += w; return x; });
    const flare = css('--flare'), hot = css('--flare-hot'), rock = css('--rock');
    const field = rand(7); g.fillStyle = css('--ink');
    for (let i = 0; i < W * H / 900; i++) { g.globalAlpha = .06 + field() * .2; g.fillRect(field() * W, field() * (base - 36), 1, 1); }
    shown.forEach((m, i) => {
      const list = by.get(m.key) || [], x = xs[i] * W, y = base - ground(xs[i]) * scale, r = 14 + Math.sqrt(list.length) * 3.4 * scale;
      const glow = g.createRadialGradient(x, y, 0, x, y, r); glow.addColorStop(0, hot); glow.addColorStop(.3, flare); glow.addColorStop(1, 'transparent');
      g.globalAlpha = F.metros.size && !F.metros.has(m.key) ? .18 : .62; g.fillStyle = glow; g.save(); g.beginPath(); g.rect(0, 0, W, y); g.clip(); g.beginPath(); g.arc(x, y, r, 0, 7); g.fill(); g.restore();
      const rnd = rand(31 + m.lon * -100 | 0), spread = 6 + Math.sqrt(list.length) * 1.7 * scale, room = Math.max(10, y - 8); g.fillStyle = hot;
      for (let k = 0; k < list.length; k++) {
        const u = Math.sqrt(-2 * Math.log(rnd() + 1e-9)), v = 2 * Math.PI * rnd();
        const px = x + u * Math.cos(v) * spread * 1.15, up = Math.abs(u * Math.sin(v)) * spread * 1.6 + rnd() * 6;
        const rise = room * (1 - Math.exp(-up / (room * .62)));             // eases toward the top, never piles up on it
        g.globalAlpha = .35 + rnd() * .6; g.fillRect(px, y - 3 - rise, 1.4, 1.4);
      }
    });
    g.globalAlpha = 1;
    g.beginPath(); g.moveTo(0, H); for (const [x, h] of PROFILE) g.lineTo(x * W, base - h * scale); g.lineTo(W, H); g.closePath();
    g.fillStyle = css('--mesa'); g.fill();
    g.beginPath(); PROFILE.forEach(([x, h], i) => g[i ? 'lineTo' : 'moveTo'](x * W, base - h * scale)); g.strokeStyle = rock; g.lineWidth = 1.5; g.stroke();
    const sig = shown.map(m => `${m.key}:${by.get(m.key)?.length || 0}:${F.metros.has(m.key)}`).join() + W;
    if (sig === seen) return; seen = sig;
    const short = m => W / Math.max(1, shown.length) < 92 ? m.short || m.name : m.name;
    row.innerHTML = shown.map((m, i) => `<button style="left:${(xs[i] * 100).toFixed(2)}%" data-m="${m.key}" aria-pressed="${F.metros.has(m.key)}" aria-label="${esc(m.name)}: ${num(by.get(m.key)?.length || 0)} startups"><b>${esc(short(m))}</b><span>${num(by.get(m.key)?.length || 0)}</span></button>`).join('');
  }
  row.onclick = e => { const b = e.target.closest('[data-m]'); if (b) onPick(b.dataset.m); };
  const ro = new ResizeObserver(() => { seen = ''; draw(); }); ro.observe(el);
  return { set(list, y) { cos = list; year = y; draw(); }, destroy() { ro.disconnect(); } };
}
