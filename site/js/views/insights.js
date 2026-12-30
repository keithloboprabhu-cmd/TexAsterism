// Findings: every one that passed its tests, as a list. A number opens its records, a finding opens on the sky.
import { loadSky } from '../sky.js';
import { recKey, openRec, shut } from '../records.js';
import { esc, evidence, live, loadInsights, num, openList } from '../findings.js';

let root, INS, on = '';
// the first sentence holds the counts; what was left out of them opens with the evidence
const first = s => { const m = s.match(/^(.+?[.!?])\s+(?=[A-Z0-9])(.*)$/s); return m && m[1].length > 40 ? [m[1], m[2]] : [s, '']; };
const at = id => INS.insights.find(x => x.id === id);
function list() { const k = recKey(); if (!k) return shut(); const [id, key] = k.includes('~') ? k.split('~') : [on, k]; openList(at(id), key); }
function mark(id) { on = at(id) ? id : ''; const g = root.querySelector('[data-gone]'); g.hidden = !id || !!on; g.textContent = g.hidden ? '' : `“${id}” no longer holds.`; const li = on && root.querySelector(`[data-id="${CSS.escape(on)}"]`); if (li) { li.querySelector('details').open = true; li.scrollIntoView({ block: 'start' }); } }
export async function render(main, id) {
  [INS] = await Promise.all([loadInsights(), loadSky()]); const c = INS.counts;
  main.innerHTML = `<article class="findings"><header><h1 tabindex="-1">Findings</h1><p><button class="num b" data-side="rej">${num(c.comparisons_tried)} comparisons tested</button>, ${num(c.comparisons_shipped)} held up. ${num(c.single_facts_shipped)} single facts.</p></header><p class="gone" data-gone role="status" hidden></p>
    <ol>${INS.insights.map(x => `<li data-id="${esc(x.id)}"><h2>${esc(x.headline || x.question)}</h2><p>${live(first(x.finding)[0], x)}</p><div class="acts">${x.about.length > 1 ? `<a class="btn" href="#/explore?finding=${encodeURIComponent(x.id)}">See them in the sky</a>` : ''}<details><summary>${x.kind === 'comparison' ? 'Evidence' : 'Evidence, single fact'}</summary><div class="evidence">${first(x.finding)[1] ? `<p>${esc(first(x.finding)[1])}</p>` : ''}${evidence(x)}</div></details></div></li>`).join('')}</ol>${INS.insights.length ? '' : '<p class="gone">Nothing held this time.</p>'}</article>`;
  root = main.firstElementChild; mark(id); list();
  root.onclick = e => { const b = e.target.closest('[data-side]'); if (!b) return; const li = b.closest('[data-id]'); openRec(li ? `${li.dataset.id}~${b.dataset.side}` : b.dataset.side); };
}
export function update(main, id) { if ((id || '') !== on) mark(id); list(); }
export function leave() { root = null; shut(); }
