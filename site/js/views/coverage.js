// What is tracked, where it came from, and roughly how much is likely missing.
import { el, num } from '../util.js';
import { D, filtered } from '../data.js';

const FAMILY_NAMES = { sec: 'SEC filings', federal_awards: 'Federal research awards', state: 'State of Texas awards', investor_page: 'Investor portfolio pages',
  program_page: 'Accelerator and program pages', news: 'News and press releases', company_site: 'Company sites', university: 'University lists', patent: 'Patents' };

export function chapman(n1, n2, m) {
  const est = ((n1 + 1) * (n2 + 1)) / (m + 1) - 1;
  const variance = ((n1 + 1) * (n2 + 1) * (n1 - m) * (n2 - m)) / ((m + 1) ** 2 * (m + 2));
  const half = 1.96 * Math.sqrt(variance);
  return { est, low: Math.max(n1 + n2 - m, est - half), high: est + half };
}

function bars(rows) {
  const max = Math.max(1, ...rows.map((r) => r[1]));
  return el('div', { class: 'bars' }, rows.flatMap(([label, n]) => [
    el('span', { class: 'lab' }, label), el('span', { class: 'bar', style: n ? `width:${(n / max) * 100}%` : 'visibility:hidden', 'aria-hidden': 'true' }), el('span', { class: 'val' }, num(n))]));
}

const panel = (title, caption, body) => el('div', { class: 'panel' }, el('h2', {}, title), el('div', { class: 'cap' }, caption), body);

export function coverageView(root) {
  const page = el('div', { class: 'page' });
  root.append(page);
  return {
    update(f) {
      const list = filtered(f);
      const fam = D.meta.vocab.families;
      const has = (c, key) => Boolean(c.families & (1 << fam.indexOf(key)));
      const byFamily = fam.map((k) => [FAMILY_NAMES[k], list.filter((c) => has(c, k)).length]).filter((r) => r[1]).sort((a, b) => b[1] - a[1]);
      const nFamilies = (c) => fam.filter((k) => has(c, k)).length;
      const depth = [1, 2, 3].map((n) => [n === 3 ? 'Three or more' : n === 2 ? 'Two' : 'One', list.filter((c) => (n === 3 ? nFamilies(c) >= 3 : nFamilies(c) === n)).length]);
      const labels = D.meta.vocab.labels.map((l, i) => [l.charAt(0) + l.slice(1).toLowerCase(), list.filter((c) => c.label === i).length]);
      const years = d3.range(D.meta.start_year, Number(D.meta.as_of.slice(0, 4)) + 1).map((y) => [String(y), list.filter((c) => c.first_seen === y).length]);
      const metros = D.metros.map((m, i) => [m.name, list.filter((c) => c.metro === i).length]).filter((r) => r[1]).sort((a, b) => b[1] - a[1]);
      const inds = D.industries.map((x, i) => [x.label, list.filter((c) => c.inds[0] === i).length]).filter((r) => r[1]).sort((a, b) => b[1] - a[1]);

      const inSec = list.filter((c) => has(c, 'sec'));
      const other = list.filter((c) => ['investor_page', 'program_page', 'news', 'federal_awards', 'university', 'state'].some((k) => has(c, k)));
      const both = inSec.filter((c) => other.includes(c)).length;
      const e = both > 6 ? chapman(inSec.length, other.length, both) : null;

      page.replaceChildren(
        el('div', { class: 'page-head' }, el('div', {}, el('h1', {}, 'Coverage'),
          el('p', { class: 'lede' }, `${num(list.length)} tracked startups match the filters. This page says where they came from and what is likely missing.`))),
        el('div', { class: 'note-box' },
          el('b', {}, e ? `A rough estimate of the total: ${num(Math.round(e.low))} to ${num(Math.round(e.high))} startups of the kind these sources can see.` : 'Too little overlap under these filters to estimate what is missing.'),
          e ? el('div', {}, ` It compares SEC filings (${num(inSec.length)}) with every other kind of source (${num(other.length)}); ${num(both)} appear in both. The method (Chapman capture and recapture) assumes the two routes find companies independently and that names are matched without error. Neither holds well: companies that raise venture money are more likely to be in both, which makes the estimate too low, and missed matches make it too high. Read it as an order of magnitude, not a count.`) : null),
        el('div', { class: 'cols' },
          panel('By source family', 'A company can appear in several.', bars(byFamily)),
          panel('Independent families per company', 'Two or more is needed for Verified.', bars(depth)),
          panel('By confidence', 'Unconfirmed is shown only when the filter asks for it.', bars(labels)),
          panel('By year first seen', 'Recent years are less complete: filings and lists lag.', bars(years)),
          panel('By metro', 'Census metro areas.', bars(metros)),
          panel('By primary industry', 'Most filings carry no description, so many are unclassified.', bars(inds))),
        el('h2', { style: 'margin:24px 0 8px;font-size:16px' }, 'Sources read'),
        el('div', { class: 'tbl-wrap' }, el('table', { class: 'tbl' },
          el('thead', {}, el('tr', {}, ['Source', 'Records', 'Pages or files', 'Fetched', 'Terms'].map((h, i) => el('th', { class: i === 1 || i === 2 ? 'num' : '' }, h)))),
          el('tbody', {}, D.meta.sources.map((s) => el('tr', {}, el('td', {}, s.name), el('td', { class: 'num' }, num(s.mentions)), el('td', { class: 'num' }, num(s.pages)), el('td', {}, s.retrieved_at || ''), el('td', {}, s.terms)))))),
        el('p', { class: 'muted', style: 'margin-top:14px;max-width:80ch' }, 'Not yet covered: patents, federal contracts, NSF and NIH awards beyond SBIR, registration statements and 8-K filings, and city economic development data. CPRIT awards are incomplete because its site refuses automated requests. No independent held-out list has been tested yet, so the hit rate is unknown.'),
      );
    },
  };
}
