// Command bar (Ctrl or Cmd + K): jump to a view, a startup or an investor, switch layout, or set a filter.
import { D, F, esc, href, indName } from './core.js';

export function palette({ views, layouts, setLayout, toggleTheme }) {
  const box = document.createElement('dialog'); box.className = 'palette'; box.setAttribute('aria-label', 'Command bar');
  box.innerHTML = '<input type="text" placeholder="Go to a view, a company, an investor, a metro…" aria-label="Command" role="combobox" aria-expanded="true" aria-controls="pal-list"><ul id="pal-list" role="listbox"></ul><p>Arrows to move, Enter to run, Esc to close</p>';
  document.body.append(box);
  const input = box.querySelector('input'), list = box.querySelector('ul'); let items = [], at = 0;
  const all = () => [
    ...views.filter(Boolean).map(([k, l]) => ({ t: l, k: 'View', run: () => { location.hash = href(k); } })),
    ...layouts.map(([k, l]) => ({ t: `${l} layout`, k: 'Layout', run: () => setLayout(k) })),
    { t: 'Switch day or night', k: 'Theme', run: toggleTheme },
    { t: 'Clear filters', k: 'Filter', run: () => window.wc.setFilters(f => { f.y0 = D.minYear; f.y1 = D.maxYear; f.metros.clear(); f.inds.clear(); f.stages.clear(); f.investor = null; f.conf = 'std'; }) },
    ...D.metros.map(m => ({ t: `${F.metros.has(m.key) ? 'Remove' : 'Show only'} ${m.name}`, k: 'Metro', run: () => window.wc.setFilters(f => { const had = f.metros.has(m.key); f.metros.clear(); if (!had) f.metros.add(m.key); }) })),
    ...D.industries.map(d => ({ t: `Show only ${d.label}`, k: 'Industry', run: () => window.wc.setFilters(f => { f.inds.clear(); f.inds.add(d.key); }) })),
  ];
  const find = () => {
    const q = input.value.trim().toLowerCase(), hit = s => !q || s.toLowerCase().includes(q);
    const cmds = all().filter(x => hit(x.t) || (q && x.k.toLowerCase() === q));
    const names = q.length < 2 ? [] : [
      ...D.companies.filter(c => c.label < 2 && hit(c.name)).sort((a, b) => b.equity - a.equity).slice(0, 6).map(c => ({ t: c.name, k: `${c.city || 'Texas'}, ${indName(c.inds[0])}`, run: () => { location.hash = href('startup/' + c.id); } })),
      ...D.investors.filter(v => hit(v.name)).sort((a, b) => b.n_tx - a.n_tx).slice(0, 4).map(v => ({ t: v.name, k: 'Investor', run: () => { location.hash = href('investor/' + v.id); } }))];
    items = [...names, ...cmds].slice(0, 14); at = 0; draw();
  };
  const draw = () => { list.innerHTML = items.map((x, i) => `<li role="option" id="pal${i}" data-i="${i}" aria-selected="${i === at}"><span>${esc(x.t)}</span><small>${esc(x.k)}</small></li>`).join('') || '<li class="none">Nothing by that name</li>'; input.setAttribute('aria-activedescendant', items.length ? 'pal' + at : ''); list.children[at]?.scrollIntoView({ block: 'nearest' }); };
  const run = i => { const x = items[i]; if (!x) return; box.close(); x.run(); };
  input.oninput = find;
  input.onkeydown = e => { if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); at = (at + (e.key === 'ArrowDown' ? 1 : -1) + items.length) % Math.max(1, items.length); draw(); } else if (e.key === 'Enter') { e.preventDefault(); run(at); } };
  list.onclick = e => { const li = e.target.closest('[data-i]'); if (li) run(+li.dataset.i); };
  box.onclick = e => { if (e.target === box) box.close(); };
  return () => { if (box.open) return box.close(); input.value = ''; find(); box.showModal(); input.focus(); };
}
