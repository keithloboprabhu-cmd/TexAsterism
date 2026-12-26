// Five scroll-driven stories. Every figure is computed from the loaded data; no numbers are typed in.
import { el, num, money } from '../util.js';
import { D, filtered } from '../data.js';
import { openLedger } from '../app.js';

const METROS = () => D.metros.map((m, i) => ({ ...m, i })).filter((m) => m.key !== 'rest-of-texas');
const tag = (c, keys) => c.inds.some((i) => keys.includes(D.industries[i].key));
const sum = (arr, f) => arr.reduce((s, x) => s + (f(x) || 0), 0);

function bars(title, rows, fmt = num) {
  const max = Math.max(1e-9, ...rows.map((r) => r[1]));
  return el('figure', {}, el('figcaption', {}, title), el('div', { class: 'bars' }, rows.flatMap(([label, v, records]) => [
    el('span', { class: 'lab' }, label),
    el('button', { class: 'bar', style: v ? `width:${(v / max) * 100}%` : 'visibility:hidden', 'aria-label': `${label}: ${fmt(v)}`, onclick: records ? () => openLedger(label, title, records) : null }),
    el('span', { class: 'val' }, fmt(v))])));
}
const big = (value, label) => el('figure', {}, el('div', { class: 'bignum' }, value), el('figcaption', {}, label));
const byMetro = (list, n = 7) => METROS().map((m) => [m.name, list.filter((c) => c.metro === m.i).length, list.filter((c) => c.metro === m.i)]).sort((a, b) => b[1] - a[1]).slice(0, n);
const largest = (list, n = 8) => [...list].sort((a, b) => b.equity - a.equity).filter((c) => c.equity).slice(0, n).map((c) => [c.name, c.equity, [c]]);

export const STORIES = {
  'outside-capital': {
    title: 'How much does Texas rely on out-of-state capital?', blurb: 'What the public record can say, and where it goes quiet.',
    steps(list) {
      const ids = new Set(list.map((c) => c.i));
      const links = D.links.filter((l) => ids.has(l.c));
      const backers = [...new Set(links.map((l) => l.i))].map((i) => D.investors[i]);
      const located = backers.filter((v) => v.tx || v.region !== 'Unknown');
      const out = located.filter((v) => !v.tx);
      const regions = d3.rollups(out, (v) => v.length, (v) => v.region).sort((a, b) => b[1] - a[1]).slice(0, 8);
      const outIds = new Set(out.map((v) => v.i)); const txIds = new Set(located.filter((v) => v.tx).map((v) => v.i));
      const co = list.filter((c) => c.investors.some((i) => outIds.has(i) || txIds.has(i)));
      const only = co.filter((c) => c.investors.some((i) => outIds.has(i)) && !c.investors.some((i) => txIds.has(i)));
      const mixed = co.filter((c) => c.investors.some((i) => outIds.has(i)) && c.investors.some((i) => txIds.has(i)));
      const home = co.filter((c) => !c.investors.some((i) => outIds.has(i)));
      return [
        [`Tracked investors linked to these Texas startups number ${num(backers.length)}. A headquarters is stated for only ${num(located.length)} of them.`, () => big(`${Math.round((located.length / Math.max(1, backers.length)) * 100)}%`, 'of linked investors have a stated location. Everything below is about that group only.')],
        [`Of those with a location, ${num(out.length)} are based outside Texas and ${num(located.length - out.length)} inside it. This counts firms, not dollars.`, () => bars('Linked investors with a stated location', [['Outside Texas', out.length], ['In Texas', located.length - out.length]])],
        ['The out-of-state firms cluster in a few places.', () => bars('Out-of-state investors by region', regions)],
        [`Company by company: ${num(co.length)} startups have at least one investor whose location is known. Some list only outside money, some only Texas money, some both. Because many investors are not located, a company shown as one-sided may not be.`,
          () => bars('Startups by where their located investors are', [['Outside Texas only', only.length, only], ['Both', mixed.length, mixed], ['Texas only', home.length, home]])],
        ['What this cannot show: how much money came from where. Cheque sizes are not public, and SEC filings name no investors.', () => big('Unknown', 'Share of dollars from out of state')],
      ];
    },
  },
  'defense-space': {
    title: 'The defense and space corridor', blurb: 'Where the companies are and who funds their research.',
    steps(list) {
      const set = list.filter((c) => tag(c, ['defense', 'space']));
      const ids = new Set(set.map((c) => c.i));
      const grants = D.grants.filter((g) => ids.has(g.c));
      const agencies = d3.rollups(grants, (v) => sum(v, (g) => g.amount), (g) => D.meta.vocab.agencies[g.agency]).sort((a, b) => b[1] - a[1]).slice(0, 5);
      return [
        [`${num(set.length)} tracked startups are tagged defense or space. Tags come from descriptions and research awards, so a company can carry both.`, () => bars('Defense and space startups by metro', byMetro(set))],
        ['Much of the public record for this group is research money: small business innovation awards and state space grants. It is not equity and is not added to it.', () => bars('Award dollars to these companies, by funder, all tracked years', agencies, money)],
        ['Venture and other equity is concentrated in a few names.', () => bars('Largest tracked equity totals', largest(set), money)],
        ['A tag is not a contract. Federal procurement data is not loaded yet, so sales to the government do not appear here.', () => big(num(set.filter((c) => c.equity > 0).length), 'of these companies have any equity raise on record')],
      ];
    },
  },
  semiconductors: {
    title: 'Semiconductors in Texas startups', blurb: 'A small group next to a very large industry.',
    steps(list) {
      const set = list.filter((c) => tag(c, ['semiconductors']));
      return [
        [`Only ${num(set.length)} tracked startups are tagged semiconductors. The large chipmakers with Texas plants are not startups and are left out.`, () => bars('Semiconductor startups by metro', byMetro(set, 6))],
        ['The largest equity totals on record:', () => bars('Tracked equity by company', largest(set), money)],
        ['Research awards are part of the story.', () => bars('Award dollars by company', [...set].sort((a, b) => b.grants - a.grants).filter((c) => c.grants).slice(0, 8).map((c) => [c.name, c.grants, [c]]), money)],
        ['Coverage caveat: companies with no public description are unclassified, and some Texas Semiconductor Innovation Fund awards are not loaded. Treat the count as a floor.', () => big(num(set.length), 'tracked, at least')],
      ];
    },
  },
  'big-three': {
    title: 'Austin, Dallas–Fort Worth and Houston', blurb: 'Three metros with different mixes.',
    steps(list) {
      const keys = ['austin', 'dfw', 'houston'];
      const groups = keys.map((k) => { const i = D.metros.findIndex((m) => m.key === k); return { m: D.metros[i], cs: list.filter((c) => c.metro === i) }; });
      const share = (ind) => groups.map((g) => { const known = g.cs.filter((c) => D.industries[c.inds[0]].key !== 'other'); return [g.m.name, known.length ? known.filter((c) => D.industries[c.inds[0]].key === ind).length / known.length : 0]; });
      const pct = (v) => `${Math.round(v * 100)}%`;
      return [
        ['Austin has the most tracked startups, and by a wide margin per resident.', () => bars('Tracked startups per 100,000 residents', groups.map((g) => [g.m.name, (g.cs.length / g.m.population) * 1e5, g.cs]), (v) => v.toFixed(1))],
        ['Among companies whose industry is known, health and biotech takes a different share in each.', () => bars('Health and bio share of classified startups', share('health-bio'), pct)],
        ['Energy and climate leans toward Houston.', () => bars('Energy and climate share of classified startups', share('energy-climate'), pct)],
        ['AI and software leans toward Austin.', () => bars('AI and software share of classified startups', share('ai-software'), pct)],
        ['These shares describe what is tracked. A metro with more public lists will look bigger and better described.', () => bars('Companies with a known industry', groups.map((g) => [g.m.name, g.cs.filter((c) => D.industries[c.inds[0]].key !== 'other').length]))],
      ];
    },
  },
  overlooked: {
    title: 'The regions outside the big four', blurb: 'What shows up in the Valley, the Panhandle, West Texas and the rest.',
    steps(list) {
      const big4 = ['austin', 'dfw', 'houston', 'san-antonio', 'rest-of-texas'];
      const small = METROS().filter((m) => !big4.includes(m.key)).map((m) => ({ ...m, cs: list.filter((c) => c.metro === m.i) }));
      const pop = sum(small, (m) => m.population); const total = sum(D.metros, (m) => m.population);
      const n = sum(small, (m) => m.cs.length);
      return [
        [`The smaller metros hold ${Math.round((pop / total) * 100)}% of Texans and ${((n / Math.max(1, list.length)) * 100).toFixed(1)}% of tracked startups.`, () => bars('Tracked startups', [...small].sort((a, b) => b.cs.length - a.cs.length).map((m) => [m.name, m.cs.length, m.cs]))],
        ['Per resident, university towns stand out from border and energy metros.', () => bars('Per 100,000 residents', [...small].sort((a, b) => b.cs.length / b.population - a.cs.length / a.population).map((m) => [m.name, (m.cs.length / m.population) * 1e5, m.cs]), (v) => v.toFixed(1))],
        ['Low counts can mean little activity, or little public record: fewer local news outlets, program lists and investors to read. These data cannot tell the two apart.', () => bars('Equity on record', [...small].sort((a, b) => sum(b.cs, (c) => c.equity) - sum(a.cs, (c) => c.equity)).slice(0, 8).map((m) => [m.name, sum(m.cs, (c) => c.equity), m.cs]), money)],
      ];
    },
  },
};

export function storiesView(root, id) {
  const page = el('div', { class: 'page' });
  root.append(page);
  let watcher = null;
  const paint = (f) => {
    watcher?.disconnect();
    const story = STORIES[id];
    if (!story) {
      page.replaceChildren(el('div', { class: 'page-head' }, el('div', {}, el('h1', {}, 'Stories'), el('p', { class: 'lede' }, 'Five questions, answered as far as public records allow.'))),
        el('div', { class: 'kv-list', style: 'max-width:760px' }, Object.entries(STORIES).map(([k, s]) => el('a', { href: `#/stories/${k}` }, el('b', {}, s.title), el('span', {}, s.blurb)))));
      return;
    }
    const steps = story.steps(filtered(f));
    const stage = el('div', { class: 'stage', 'aria-live': 'polite' });
    let shown = -1;
    const show = (i) => { if (i === shown) return; shown = i; stage.replaceChildren(steps[i][1]()); };
    const column = el('div', { class: 'steps' }, steps.map(([text, fig], i) => el('section', { class: 'step', 'data-i': i, tabindex: '0', onfocus: () => show(i) }, el('p', {}, text), el('div', { class: 'inline-fig' }, fig()))));
    page.replaceChildren(el('div', { class: 'crumbs' }, el('a', { href: '#/stories' }, 'Stories'), ` / ${story.title}`), el('div', { class: 'page-head' }, el('div', {}, el('h1', {}, story.title), el('p', { class: 'lede' }, story.blurb))), el('div', { class: 'scrolly' }, column, stage));
    watcher = new IntersectionObserver((entries) => { for (const e of entries) if (e.isIntersecting) { show(Number(e.target.dataset.i)); column.querySelectorAll('.step').forEach((s) => s.classList.toggle('on', s === e.target)); } }, { root: document.querySelector('#main'), rootMargin: '-45% 0px -45% 0px' });
    column.querySelectorAll('.step').forEach((s) => watcher.observe(s));
    show(0);
    column.querySelector('.step').classList.add('on');
  };
  return { update: paint, destroy() { watcher?.disconnect(); } };
}
