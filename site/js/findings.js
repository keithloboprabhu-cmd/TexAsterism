// The tested findings as data: Insights takes its lists from them, and an older link can light one on the sky.
export const esc = s => String(s ?? '').replace(/[&<>"']/g, m => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[m])), num = n => Math.round(n).toLocaleString('en-US');
let INS;
// `about`: the startups the headline speaks of: those in its count where it says "N of M", else each one it lists. The rest belong in the lists.
const about = x => { const all = new Set(x.records.companies), rows = ['a', 'b'].flatMap(k => x.sides?.[k]?.rows || []), hit = rows.filter(r => r[3] === 1), said = [...new Set((hit.length ? hit : rows).map(r => r[1]))].filter(c => all.has(c)); return said.length ? said : [...all]; };
export const loadInsights = () => INS ||= fetch('data/insights.json').then(r => r.json()).then(d => { d.insights.forEach(x => { x.about = about(x); }); return d; });
