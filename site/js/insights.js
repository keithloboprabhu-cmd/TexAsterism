// The intelligence layer: plain statements the data supports. Each carries its basis (how many records,
// which window) and opens those records. Nothing here predicts, explains a cause or advises.
import { D, F, day, group, indName, metroName, num, pct, sum, uniq, usd } from './core.js';

const shift = (iso, years) => `${+iso.slice(0, 4) + years}${iso.slice(4)}`;
// Form D is the widest source and arrives late, so windows end where it ends, not today.
export function windows() { const end = D.rounds.filter(r => r.formd && r.date).map(r => r.date).sort().at(-1) || D.meta.as_of; return { end, mid: shift(end, -2), start: shift(end, -4), year: shift(end, -1) }; }
const times = x => x >= 10 ? `${Math.round(x)} times` : `${x.toFixed(1)} times`;
const big = (rs, total) => { const t = [...rs].sort((a, b) => b.amount - a.amount)[0]; return t && total && t.amount / total >= .4 ? ` One round, ${t.co.name}’s ${usd(t.amount)}, is ${pct(t.amount / total)} of that.` : ''; };

export function insights(s) {
  const out = [], W = windows(), yEnd = +W.end.slice(0, 4), inA = r => r.date && r.date > W.mid && r.date <= W.end, inB = r => r.date && r.date > W.start && r.date <= W.mid;
  const eq = s.equity, A = eq.filter(inA), B = eq.filter(inB), now = `the two years to ${day(W.end)}`, was = 'the two years before';
  const add = (sec, score, o) => out.push({ sec, score, ...o }), oneMetro = F.metros.size === 1, oneInd = F.inds.size === 1;
  const pair = (b, a, f) => [[was, b, f(b)], [now, a, f(a)]];

  // ---- what changed ----
  if (A.length + B.length >= 20) { const a = sum(A, r => r.amount), b = sum(B, r => r.amount);
    add('changed', 9, { title: `${usd(a)} in equity was raised in ${now}, against ${usd(b)} in ${was}`, body: `${num(A.length)} rounds with a known amount, against ${num(B.length)}.${big(A, a)}`, bars: pair(b, a, usd), kind: 'rounds', rows: A, to: 'startups' }); }
  if (!oneInd) { const by = new Map(); for (const r of [...A, ...B]) { const k = r.co.inds[0]; if (k == null) continue; const g = by.get(k) || by.set(k, { a: [], b: [] }).get(k); (inA(r) ? g.a : g.b).push(r); }
    const moves = [...by].map(([k, g]) => ({ k, g, a: sum(g.a, r => r.amount), b: sum(g.b, r => r.amount) })).filter(x => D.industries[x.k]?.key !== 'other' && x.g.a.length >= 4 && x.g.b.length >= 4 && x.g.a.length + x.g.b.length >= 14 && x.a && x.b).map(x => ({ ...x, lift: Math.log2(x.a / x.b) }));
    const say = x => add('changed', Math.abs(x.lift) * 2 + 3, { title: `${indName(x.k)}: ${usd(x.a)} raised, ${x.lift > 0 ? 'up' : 'down'} from ${usd(x.b)}`, body: `${num(x.g.a.length)} rounds in ${now}, ${num(x.g.b.length)} in ${was}.${big(x.g.a, x.a)}`, bars: pair(x.b, x.a, usd), kind: 'rounds', rows: x.g.a, to: 'industries' });
    [...moves].sort((p, q) => q.lift - p.lift).filter(x => x.lift > .3).slice(0, 2).forEach(say); [...moves].sort((p, q) => p.lift - q.lift).filter(x => x.lift < -.3).slice(0, 2).forEach(say); }
  { const st = r => r.stage && r.stage !== 'unstated', early = r => r.stage === 'seed' || r.stage === 'pre-seed', a = A.filter(st), b = B.filter(st);
    if (a.length >= 40 && b.length >= 40) { const pa = a.filter(early).length / a.length, pb = b.filter(early).length / b.length; if (Math.abs(pa - pb) >= .04)
      add('changed', 3 + Math.abs(pa - pb) * 20, { title: `Seed and pre-seed were ${pct(pa)} of rounds that state a stage, ${pa > pb ? 'up' : 'down'} from ${pct(pb)}`, body: `${num(a.length)} rounds state a stage in ${now}, ${num(b.length)} in ${was}. Most Form D filings state none, so this rests on announced rounds.`, bars: pair(pb, pa, pct), kind: 'rounds', rows: a.filter(early), to: 'startups' }); } }
  { const xa = s.exits.filter(inA), xb = s.exits.filter(inB); if (xa.length + xb.length >= 12) add('changed', 3, { title: `${num(xa.length)} sourced exits in ${now}, against ${num(xb.length)} in ${was}`, body: `Acquisitions, listings, closures and moves out of state that a public source reports. Quiet closures are rarely reported, so this undercounts.`, bars: pair(xb.length, xa.length, num), kind: 'exits', rows: xa, to: 'pulse' }); }
  { const last = eq.filter(r => r.date && r.date > W.year && r.date <= W.end), tot = sum(last, r => r.amount), top = [...last].sort((a, b) => b.amount - a.amount).slice(0, 10);
    if (last.length >= 40) add('care', 5, { title: `Ten rounds were ${pct(sum(top, r => r.amount) / tot)} of all equity raised in the year to ${day(W.end)}`, body: `${num(last.length)} rounds raised ${usd(tot)}. Totals here move with a handful of very large rounds, so compare counts as well as dollars.`, kind: 'rounds', rows: top, to: 'startups' }); }

  // ---- where ----
  if (!oneMetro) { const tot = { a: A.length, b: B.length }, by = group([...A, ...B], r => r.co.metroKey);
    const mv = [...by].map(([k, rs]) => ({ k, a: rs.filter(inA), b: rs.filter(inB) })).filter(x => x.k && x.k !== 'rest-of-texas' && x.a.length >= 15 && x.b.length >= 15).map(x => ({ ...x, pa: x.a.length / tot.a, pb: x.b.length / tot.b })).sort((p, q) => Math.abs(q.pa - q.pb) - Math.abs(p.pa - p.pb));
    mv.filter(x => Math.abs(x.pa - x.pb) >= .015).slice(0, 2).forEach(x => add('where', 4 + Math.abs(x.pa - x.pb) * 60, { title: `${metroName(x.k)} had ${pct(x.pa)} of Texas equity rounds, ${x.pa > x.pb ? 'up' : 'down'} from ${pct(x.pb)}`, body: `${num(x.a.length)} of ${num(tot.a)} rounds in ${now}; ${num(x.b.length)} of ${num(tot.b)} in ${was}. Counts, not dollars.`, bars: pair(x.pb, x.pa, pct), kind: 'rounds', rows: x.a, to: 'metros' }));
    const pc = D.metros.map(m => ({ m, cs: s.companies.filter(c => c.metroKey === m.key) })).filter(x => x.m.population && x.cs.length >= 30).map(x => ({ ...x, v: x.cs.length / x.m.population * 1e5 })).sort((p, q) => q.v - p.v);
    if (pc.length >= 3) add('where', 4, { title: `${pc[0].m.name} has ${pc[0].v.toFixed(0)} tracked startups per 100,000 people; ${pc.at(-1).m.name} has ${pc.at(-1).v.toFixed(0)}`, body: `Among metros with at least 30 tracked startups. ${pc.slice(1, 4).map(x => `${x.m.name} ${x.v.toFixed(0)}`).join(', ')}. Population: Census ${D.meta.population_vintage}.`, kind: 'companies', rows: pc[0].cs, to: 'metros' });
    const T = s.companies.length || 1, lq = []; for (const m of D.metros) { const cs = s.companies.filter(c => c.metroKey === m.key); if (cs.length < 40 || m.key === 'rest-of-texas') continue;
      D.industries.forEach((d, i) => { if (d.key === 'other') return; const here = cs.filter(c => c.inds.includes(i)), all = s.companies.filter(c => c.inds.includes(i)).length; if (here.length >= 8 && all >= 20) lq.push({ m, d, here, n: cs.length, v: (here.length / cs.length) / (all / T), share: all / T }); }); }
    lq.sort((p, q) => q.v - p.v).filter(x => x.v >= 1.5).slice(0, 3).forEach(x => add('where', 3 + x.v, { title: `${x.d.label} is ${times(x.v)} as common in ${x.m.name} as in Texas overall`, body: `${num(x.here.length)} of ${num(x.n)} tracked ${x.m.name} startups carry the tag (${pct(x.here.length / x.n)}), against ${pct(x.share)} statewide.`, kind: 'companies', rows: x.here, to: 'industries' }));
    const pub = D.metros.map(m => ({ m, g: sum(s.grants.filter(g => g.co.metroKey === m.key), g => g.amount), e: sum(eq.filter(r => r.co.metroKey === m.key), r => r.amount), cs: s.companies.filter(c => c.metroKey === m.key) })).filter(x => x.cs.length >= 10 && x.g > x.e && x.g > 5e6 && x.m.key !== 'rest-of-texas').sort((p, q) => q.g - p.g);
    if (pub.length) add('where', 4, { title: `In ${pub.slice(0, 3).map(x => x.m.name).join(', ')}, federal and state awards exceed equity raised`, body: pub.slice(0, 3).map(x => `${x.m.name}: ${usd(x.g)} in awards, ${usd(x.e)} in equity`).join('. ') + '. Awards and equity are never added together.', kind: 'grants', rows: s.grants.filter(g => pub.slice(0, 3).some(x => x.m.key === g.co.metroKey)), to: 'metros' }); }

  // ---- who ----
  { const dated = uniq(s.links.filter(l => l.roundRow && l.year)), recent = dated.filter(l => l.year >= yEnd - 1), prior = dated.filter(l => l.year >= yEnd - 3 && l.year < yEnd - 1), known = l => l.inv.region !== 'Unknown';
    const act = [...group(recent, l => l.inv)].map(([v, ls]) => ({ v, ls, n: new Set(ls.map(l => l.co)).size })).sort((p, q) => q.n - p.n);
    if (act.length >= 5 && act[0].n >= 3) add('who', 5, { title: `Most active in named rounds since ${yEnd - 1}: ${act.slice(0, 3).map(x => `${x.v.name} (${x.n})`).join(', ')}`, body: `Counted from rounds that name their investors, not from portfolio pages. ${act.slice(3, 6).map(x => `${x.v.name} ${x.n}`).join(', ')} follow.`, kind: 'links', rows: act.slice(0, 6).flatMap(x => x.ls), to: 'investors' });
    const first = new Map(); uniq(s.links.filter(l => l.year)).forEach(l => first.set(l.inv, Math.min(first.get(l.inv) ?? 9999, l.year)));
    const fresh = act.filter(x => first.get(x.v) >= yEnd - 1 && x.n >= 3 && D.investors[x.v.i].n_tx <= x.n + 1);
    if (fresh.length >= 2) add('who', 4.5, { title: `${num(fresh.length)} investors made their first tracked Texas deal since ${yEnd - 1} and already have three or more`, body: `${fresh.slice(0, 5).map(x => `${x.v.name} (${x.n})`).join(', ')}. “First” means first in these records.`, kind: 'investors', rows: fresh.map(x => x.v), to: 'investors' });
    const ra = recent.filter(known), rb = prior.filter(known); if (ra.length >= 40 && rb.length >= 40) { const pa = ra.filter(l => !l.inv.tx).length / ra.length, pb = rb.filter(l => !l.inv.tx).length / rb.length;
      add('who', 4 + Math.abs(pa - pb) * 20, { title: `${pct(pa)} of investors named in rounds since ${yEnd - 1} are based outside Texas${Math.abs(pa - pb) >= .03 ? `, ${pa > pb ? 'up' : 'down'} from ${pct(pb)}` : ', about the same as before'}`, body: `${num(ra.length)} investor and startup pairs with a known headquarters, against ${num(rb.length)} in ${yEnd - 3} and ${yEnd - 2}. Investors named in news with no sourced headquarters are left out.`, bars: [[`${yEnd - 3} to ${yEnd - 2}`, pb, pct(pb)], [`since ${yEnd - 1}`, pa, pct(pa)]], kind: 'links', rows: ra.filter(l => !l.inv.tx), to: 'flow' }); }
    const pairs = new Map(); for (const [c, ls] of group(recent, l => l.co)) { const vs = [...new Set(ls.map(l => l.inv))]; for (let i = 0; i < vs.length; i++) for (let j = i + 1; j < vs.length; j++) { const k = [vs[i].id, vs[j].id].sort().join('|'), p = pairs.get(k) || pairs.set(k, { a: vs[i], b: vs[j], cs: [] }).get(k); p.cs.push(c); } }
    const duo = [...pairs.values()].filter(p => p.cs.length >= 3).sort((p, q) => q.cs.length - p.cs.length);
    if (duo.length) add('who', 3.5, { title: `${duo[0].a.name} and ${duo[0].b.name} appear in the same rounds most often since ${yEnd - 1}`, body: `${num(duo[0].cs.length)} tracked startups in common.${duo[1] ? ` Next: ${duo.slice(1, 3).map(p => `${p.a.name} with ${p.b.name} (${p.cs.length})`).join('; ')}.` : ''}`, kind: 'companies', rows: duo[0].cs, to: 'network/' + duo[0].a.id }); }

  // ---- read with care ----
  { const quiet = s.companies.filter(c => c.equity >= 2e7 && c.statusName === 'active' && c.lastYear && c.lastYear <= yEnd - 3);
    if (quiet.length >= 5) add('care', 4, { title: `${num(quiet.length)} startups that raised $20M or more have no dated public record since ${yEnd - 3}`, body: `They may have been acquired, closed or gone unreported. Their status here still reads “no exit found”, which is not the same as active.`, kind: 'companies', rows: quiet, to: 'startups' });
    const one = s.companies.filter(c => c.label === 1); if (s.companies.length >= 50) add('care', 3, { title: `${pct(one.length / s.companies.length)} of tracked startups rest on one kind of source`, body: `${num(one.length)} of ${num(s.companies.length)} are “likely”: a single kind of source places them in Texas. The rest are verified by two. Unconfirmed records are left out unless you include them in the Confidence filter.`, kind: 'companies', rows: one });
    const noAmt = s.rounds.filter(r => r.kind === 'equity' && !r.amount); if (noAmt.length >= 20) add('care', 2.5, { title: `${num(noAmt.length)} equity rounds have no public amount and are in no total`, body: `They are listed on company profiles and in the records, and counted nowhere in dollars.`, kind: 'rounds', rows: noAmt, to: 'startups' }); }
  return out.sort((a, b) => b.score - a.score);
}

// ---- one startup or investor, in context ----
export function companyFacts(c) {
  const f = [], peers = D.companies.filter(x => x.label < 2 && x.equity > 0), below = (set) => set.filter(x => x.equity < c.equity).length / set.length;
  if (c.equity > 0) { const m = peers.filter(x => x.metroKey === c.metroKey), ind = c.inds[0], i = peers.filter(x => x.inds.includes(ind));
    if (m.length >= 20 && c.metroKey) f.push(m.some(x => x.equity > c.equity) ? `Has raised more than ${Math.floor(100 * below(m))}% of the ${num(m.length)} tracked ${metroName(c.metroKey)} startups with a known amount.` : `Has raised the most of the ${num(m.length)} tracked ${metroName(c.metroKey)} startups with a known amount.`);
    if (i.length >= 20 && c.inds.length) f.push(`Ranks ${num(i.filter(x => x.equity > c.equity).length + 1)} by equity among the ${num(i.length)} ${indName(ind)} startups with a known amount, of ${num(D.companies.filter(x => x.label < 2 && x.inds.includes(ind)).length)} tracked.`); }
  const rs = c.rounds.filter(r => r.kind === 'equity' && r.year).sort((a, b) => a.year - b.year); if (rs.length >= 2) f.push(`${num(rs.length)} dated equity rounds from ${rs[0].year} to ${rs.at(-1).year}.`);
  const vs = [...new Set(c.links.map(l => l.inv))].sort((a, b) => b.n_tx - a.n_tx); if (vs.length && vs[0].n_tx >= 5) f.push(`Its most connected investor here is ${vs[0].name}, linked to ${num(vs[0].n_tx)} tracked Texas startups.`);
  const W = windows(), yEnd = +W.end.slice(0, 4); if (c.statusName === 'active' && c.lastYear && c.lastYear <= yEnd - 3) f.push(`No dated public record since ${c.lastYear}. “No exit found” is not the same as active.`);
  return f;
}
export function investorFacts(v) {
  const f = [], cos = [...new Set(v.links.map(l => l.co))].filter(c => c.label < 2); if (cos.length < 3) return f;
  const top = (key, name) => { const g = [...group(cos, key)].sort((a, b) => b[1].length - a[1].length)[0]; return g && g[1].length / cos.length >= .3 ? `${pct(g[1].length / cos.length)} of its tracked Texas startups are ${name(g[0])}` : null; };
  const m = top(c => c.metroKey, k => `in ${metroName(k)}`), i = (() => { const n = new Map(); for (const c of cos) for (const k of c.inds) n.set(k, (n.get(k) || 0) + 1); const g = [...n].sort((a, b) => b[1] - a[1])[0]; return g && g[1] / cos.length >= .3 ? `${num(g[1])} of its ${num(cos.length)} tracked Texas startups (${pct(g[1] / cos.length)}) are in ${indName(g[0])}` : null; })(); if (m || i) f.push([m, i].filter(Boolean).join('. ').replace(/\. (\d)/, '. $1') + '.');
  const W = windows(), yEnd = +W.end.slice(0, 4), dated = v.links.filter(l => l.roundRow && l.year && l.co.label < 2), recent = new Set(dated.filter(l => l.year >= yEnd - 1).map(l => l.co)).size;
  if (dated.length) f.push(`Named in dated rounds of ${num(new Set(dated.map(l => l.co)).size)} tracked startups since ${Math.min(...dated.map(l => l.year))}${recent ? `, ${num(recent)} of them since ${yEnd - 1}` : ''}.`);
  const eq = cos.filter(c => c.equity > 0).sort((a, b) => b.equity - a.equity); if (eq.length >= 5) f.push(`The median tracked startup in its portfolio has raised ${usd(eq[Math.floor(eq.length / 2)].equity)}; the largest is ${eq[0].name} at ${usd(eq[0].equity)}. These are whole-company totals, not what it invested.`);
  return f;
}
