// Briefing: what the current selection shows, stated plainly, each with its basis and its records.
import { D, F, day, esc, filtersOn, href, num } from '../core.js';
import { head, openLedger, opener } from '../ui.js';
import { insights, windows } from '../insights.js';
const SEC = [['changed', 'What changed', 'The last two years against the two before.'], ['where', 'Where', 'How metros differ.'], ['who', 'Who', 'Investors, from rounds that name them.'], ['care', 'Read with care', 'What the totals hide.']];
export function render(main) {
  const s = window.__wc.sel(), page = document.createElement('div'); page.className = 'page'; main.append(page); const open = opener(page), all = insights(s), W = windows();
  page.innerHTML = head('Briefing', `What the records show${filtersOn() ? ' for the current filters' : ''}, as of ${day(D.meta.as_of)}. Windows end on ${day(W.end)}, where the Form D data ends. A change can reflect what was collected as well as what happened, so each statement gives its counts. These are descriptions of public records, not forecasts or advice.`)
    + (all.length ? SEC.map(([k, t, sub]) => { const xs = all.filter(x => x.sec === k); return xs.length ? `<section class="brief"><header><h2>${t}</h2><p>${sub}</p></header><div class="brief-grid">${xs.map(x => `<article class="insight"><h3>${esc(x.title)}</h3><p>${esc(x.body)}</p>
      ${x.bars ? `<div class="bars pairbars">${(m => x.bars.map(([l, v, tx]) => `<span class="lab">${esc(l)}</span><span class="bar still" style="width:${Math.max(1, 100 * v / m)}%"></span><span class="val">${esc(tx)}</span>`).join(''))(Math.max(1e-9, ...x.bars.map(b => b[1])))}</div>` : ''}
      <footer><button class="linkbtn" ${open(() => openLedger(x.kind, x.rows, x.title))}>Open the ${num(x.rows.length)} records</button>${x.to ? `<a href="${href(x.to)}">See it in context</a>` : ''}</footer></article>`).join('')}</div></section>` : ''; }).join('')
      : '<div class="empty">Too few records in these filters to say anything with confidence. Clear a filter to see more.</div>');
}
export const update = main => { main.innerHTML = ''; render(main); };
