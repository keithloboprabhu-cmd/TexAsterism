// Ask: reads a plain request ("Houston climate startups that raised over $5M since 2024 with no Texas
// investor") into filters. No AI, no network, no DOM. It never guesses: every word of a request ends up in a
// chip, in a known filler word, or in `unread`, word for word. Grammar and limits: ops/ask/GRAMMAR.md.

// ---- words ----------------------------------------------------------------------------------------
const set = s => new Set(s.split('|'));
// Everyday words for each industry group. A leading ~ marks a word narrower than the group it lands in.
const INDUSTRY = {
  'ai-software': '~ai|~artificial intelligence|~machine learning|~ml|~software|~saas|~generative ai|~genai',
  semiconductors: 'semiconductor|chips|chip|semis|chipmakers|chip makers',
  defense: 'defence|defense tech|defence tech|~military',
  space: 'space tech|spacetech|~aerospace',
  'energy-climate': '~energy|~climate|~climate tech|~climatetech|~cleantech|~clean tech|~clean energy|~oil and gas|~renewables',
  'health-bio': '~health|~healthcare|~health care|~biotech|~bio|~life sciences|~medtech|~medical|~pharma|~healthtech|~health tech|~digital health',
  fintech: 'fin tech|financial technology|~crypto|~payments|~insurtech',
  edtech: 'ed tech|education|education technology',
  'robotics-manufacturing': '~robotics|~robots|~manufacturing',
  mobility: 'transportation|~logistics|~automotive',
  'consumer-cpg': '~consumer|~cpg|consumer goods|consumer products',
  proptech: 'prop tech|property tech|real estate|real estate tech',
  agtech: 'ag tech|agritech|agriculture|~farming',
  cybersecurity: 'cyber|cyber security|infosec',
  other: 'unclassified|no industry',
};
// Common names for metros, beyond the metro's own name and the cities in it ("Dallas", "Fort Worth").
const METRO = {
  austin: 'atx', dfw: 'dfw|metroplex|the metroplex|north texas|ft worth', houston: 'htx', 'san-antonio': 'satx',
  rgv: 'rgv|the valley|valley', permian: 'permian|permian basin|the permian', 'east-texas': 'east texas',
  'college-station': 'bcs|aggieland', beaumont: 'golden triangle', 'rest-of-texas': 'elsewhere in texas',
};
const REGION = { 'Bay Area': 'silicon valley|san francisco|sf', 'New York': 'nyc|new york city', International: 'foreign|overseas', 'Mid-Atlantic & DC': 'dc|washington dc|mid atlantic', 'Pacific Northwest': 'pnw' };
// A trailing ^ marks a word that counts only right before "rounds" or "deals": "growth rounds", but not "50% growth".
const STAGE = { 'pre-seed': 'preseed', 'series-d-plus': 'series d|series e|series f|series g|series d plus', growth: 'growth stage|late stage|growth^', unstated: 'unstated|no stage stated' };
const TYPE = {
  vc: 'venture firms|venture firm|vc|vcs|vc firm|vc firms|venture capital firm|venture capital firms|venture capitalists|venture funds',
  cvc: 'corporate venture arms|corporate venture|cvc|cvcs|corporate investors|corporate vcs', angel_group: 'angel groups|angel group|angels|angel networks|angel investors',
  family_office: 'family offices|family office', accelerator: 'accelerators|accelerator', university_fund: 'university funds|university fund',
  state_fund: 'state funds|state fund', growth_pe: 'growth equity firms|growth equity|private equity|private equity firms|pe firms',
};
// Fixed phrases, as `kind value: phrases`. The first phrase of a line is the one toText() writes.
const FIXED = {
  'subject startups': 'startups|startup|start ups|start up|companies|company|businesses',
  'subject investors': 'investors|investor|backers|backer|funders',
  'subject rounds': 'rounds|round|deals|deal|raises|raise|financings|financing|funding rounds|funding round|investments',
  'texas tx': 'texas|texan|tx|in state', 'outside outside': 'outside texas|out of state|non texas|outside of texas|from outside texas',
  'conf verified': 'verified|verified only|only verified', 'conf unconfirmed': 'unconfirmed only|unconfirmed|only unconfirmed',
  'conf all': 'including unconfirmed|include unconfirmed|with unconfirmed|plus unconfirmed|and unconfirmed|unconfirmed too|any confidence',
  'status active': 'no exit found|no exit|without an exit|not exited|active', 'status acquired': 'acquired|bought|got acquired|acquisitions|acquisition',
  'status public': 'went public|public|ipo|ipos|ipoed|publicly traded', 'status shut_down': 'closed|shut down|shutdown|shuttered|defunct|closed down|out of business',
  'status moved_out': 'left texas|moved out|moved out of texas|moved away|relocated out of texas', 'status exited': 'listed as exited',
  'status exit': 'exited|exits|with an exit|with exits|had an exit',
  'movedIn true': 'moved to texas|relocated to texas|moved in|moved hq to texas|moved here',
  'noEquity true': 'no tracked equity|no equity|no equity found|no equity raised|no equity round|no equity rounds|without equity|never raised',
  'noAwards true': 'no awards|without awards|no grants|without grants|no tracked awards',
  'kinds equity': 'equity', 'kinds debt': 'debt|venture debt|loans',
};
const ORDER = table({ largest: 'largest|biggest|top|most funded|best funded|most active|busiest|by size|largest first|biggest first', recent: 'most recent|latest|most recently funded|most recent first|by date' });
const CMP = table({ over: 'over|above|more than|greater than|exceeding|north of|>', min: 'at least|minimum|minimum of|min|no less than|>=', under: 'under|below|less than|fewer than|south of|<', max: 'at most|up to|no more than|maximum|maximum of|max|<=', exact: 'exactly', between: 'between' });
const MARK = table({ backed: 'backed by|funded by|financed by|portfolio of|in the portfolio of|invested in by|investors include|whose investors include|with backing from|with investment from|with money from', led: 'led by|co led by|lead investor' });
const FILL = set('a|an|the|of|in|at|on|for|to|by|with|that|which|who|whose|are|is|was|were|be|been|have|has|had|having|and|or|their|its|it|they|there|show|me|us|list|find|give|get|got|what|all|any|tracked|based|located|headquartered|do|does|did|please|can|could|you|i|we|tell|about|how|many|only|also|just|now|total|funding|stage|from|where|when|into|than|+|some|each|every|these|those|see|want|looking');
const CTX = set('with|has|have|had|having|whose|got|get|without');       // after these, a noun is a condition, not the subject
const NEG = set('not|no|non|without|except|excluding|exclude|excluded|never|neither|nor|outside|minus|unless|zero');
const STOP = set('in|with|since|that|and|or|from|before|after|over|under|at|who|which|raised|between|during|for|to|on|without|based|founded|top|largest|but');
const NO = set('no|without|zero'), ADJ = set('a|an|any|the|tracked|known|named|single'), ART = set('a|an|its|their|the|on');
const INVNOUN = set('investors|investor|backers|backer|funders|money'), BASED = set('based|headquartered|located|hq');
const HEAD = { raised: 'raised', raising: 'raised', funded: 'raised', funding: 'raised', awards: 'awards', award: 'awards', grants: 'awards', grant: 'awards' };
const GLUE = set('a|an|total|of|in|equity|funding|capital|worth|totaling|totalling|venture'), MONEYNOUN = set('equity|funding|capital|money');
const NUMW = { one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10, eleven: 11, twelve: 12, fifteen: 15, twenty: 20, thirty: 30, fifty: 50 };
const MULT = { k: 1e3, thousand: 1e3, m: 1e6, mm: 1e6, mn: 1e6, mil: 1e6, million: 1e6, b: 1e9, bn: 1e9, billion: 1e9 }, CUR = set('dollars|usd|bucks');
const MONTH = Object.fromEntries('january|february|march|april|may|june|july|august|september|october|november|december'.split('|').flatMap((m, i) => [[m, i + 1], [m.slice(0, 3), i + 1]]));
const QUARTER = { q1: 1, q2: 2, q3: 3, q4: 4 }, UNIT = { year: 12, years: 12, yr: 12, yrs: 12, quarter: 3, quarters: 3, month: 1, months: 1, week: -7, weeks: -7, day: -1, days: -1 };
const FOUNDED = set('founded|founding|started|established|launched|incorporated|formed'), LEAD = set('in|over|during|within|for');
const STATUS = { active: 'no exit found', acquired: 'acquired', public: 'went public', shut_down: 'closed', moved_out: 'left Texas', exited: 'listed as exited', exit: 'exited' };
const INV = { none: 'no tracked investor', any: 'tracked investors', tx: 'Texas investors', 'no-tx': 'no Texas investor', 'no-known-tx': 'no known Texas investor', 'only-tx': 'only Texas investors', outside: 'out-of-state investors' };
const TYPENAME = Object.fromEntries(Object.entries(TYPE).map(([k, v]) => [k, v.split('|')[0]]));
const LISTS = set('metros|cities|inds|stages|status|backed|led|inv|vfrom|types|kinds'), RANGES = set('raised|round|awards|date|founded');
const SIDE = ['metros', 'cities', 'inds', 'words', 'stages', 'kinds', 'status', 'conf', 'movedIn', 'founded', 'noEquity', 'noAwards', 'awards', 'raised', 'round', 'date', 'backed', 'led', 'inv'];   // filters that describe startups
function table(o) { const m = new Map(); for (const [v, s] of Object.entries(o)) for (const p of s.split('|')) m.set(p, v); return m; }

// ---- tokens ---------------------------------------------------------------------------------------
const pad = n => String(n).padStart(2, '0'), iso = (y, m, d) => `${y}-${pad(m)}-${pad(d)}`;
const monthEnd = (y, m) => new Date(Date.UTC(y, m, 0)).getUTCDate();
const months = (y, m1, m2) => ({ from: iso(y, m1, 1), to: iso(y, m2, monthEnd(y, m2)) });
function shift(day, n, unit) {            // unit > 0: that many months per step; unit < 0: that many days
  let [y, m, d] = day.split('-').map(Number);
  if (unit < 0) return new Date(Date.UTC(y, m - 1, d + n * -unit)).toISOString().slice(0, 10);
  const k = y * 12 + (m - 1) + n * unit; y = Math.floor(k / 12); m = k % 12 + 1; return iso(y, m, Math.min(d, monthEnd(y, m)));
}
const TOKEN = /(\d{4})-(\d{2})(?:-(\d{2}))?(?![\d-])|(\d{1,2})\/(\d{1,2})\/(\d{4})(?!\d)|(\$\s?)?(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?(k|mm|mn|mil|m|bn|b)?(?![\p{L}\p{N}])|[\p{L}\p{N}]+(?:['’][\p{L}]+)*|[<>]=?|[^\s\p{L}\p{N},.;:!?()"'“”‘’\-–—/&]/giu;
// Words with their place in the text. Numbers keep their value, unit and whether they are written as money.
export function tokens(text) {
  // a plus inside a name ("Bio+Health") joins two words; after a number ("$5M+") it still means "or more"
  return [...text.matchAll(TOKEN)].filter(m => m[0] !== '+' || !/\p{L}\+\p{L}/u.test(text.slice(m.index - 1, m.index + 2)) || /\d[kmb]$/i.test(text.slice(0, m.index))).map(m => {
    const k = { s: m.index, e: m.index + m[0].length, t: m[0].normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[’']s$/, '').replace(/’/g, "'") };
    const day = (y, mo, d) => { if (mo >= 1 && mo <= 12 && d >= 1 && d <= monthEnd(y, mo)) k.span = { from: iso(y, mo, d), to: iso(y, mo, d) }; };
    if (m[3]) day(+m[1], +m[2], +m[3]); else if (m[1]) { if (+m[2] >= 1 && +m[2] <= 12) k.span = months(+m[1], +m[2], +m[2]); }
    else if (m[6]) day(+m[6], +m[4], +m[5]);
    else if (m[8]) Object.assign(k, { n: +(m[8].replace(/,/g, '') + (m[9] || '')), unit: m[10]?.toLowerCase(), money: !!m[7] || m[8].includes(','), frac: !!m[9], digits: m[8].replace(/,/g, '').length });
    return k;
  });
}
const phrase = s => tokens(s).map(k => k.t).filter(t => t !== '+').join(' ');

// ---- vocabulary -----------------------------------------------------------------------------------
// Word lists built from the loaded data. `phrases` maps a normalised phrase to what it can mean.
export function vocabulary(D) {
  const phrases = new Map(), names = { metros: {}, inds: {}, stages: {}, investors: {}, regions: {}, cities: {} };
  const add = (text, kind, value, extra) => {
    for (const t of text.includes('&') ? [text, text.replace(/&/g, 'and')] : [text]) {
      const p = phrase(t), cur = phrases.get(p) || []; if (!p) continue;
      // a city never displaces another meaning of the same words, except a metro, which then offers the city as the other reading
      if (cur.length && !(kind === 'cities' && cur.every(e => e.kind === 'metros')) && !(kind === 'metros' && cur.every(e => e.kind === 'cities'))) continue;
      phrases.set(p, [...cur, { kind, value, ...extra }]);
    }
  };
  for (const [k, s] of Object.entries(FIXED)) { const [kind, v] = k.split(' '); s.split('|').forEach(p => add(p, kind, v === 'true' ? true : v)); }
  for (const i of D.industries) { names.inds[i.key] = i.label; add(i.label, 'inds', i.key); (INDUSTRY[i.key] || '').split('|').filter(Boolean).forEach(p => add(p.replace('~', ''), 'inds', i.key, p[0] === '~' ? { narrow: true } : {})); }
  // An industry word answers in the singular and the plural alike ("robot companies", "chips", "drone"), unless the
  // other form already means something else. Added after the fixed words so that none of them is displaced.
  for (const [p, es] of [...phrases]) { if (!es.every(e => e.kind === 'inds')) continue; const w = p.split(' ').at(-1); if (w.length < 5) continue;
    const other = /(ss|ics|us|is)$/.test(w) ? null : w.endsWith('ies') ? null : w.endsWith('s') ? p.slice(0, -1) : /(tech|bio|care|ware|ing|al|ty|gy|ai|ml)$/.test(w) ? null : p + 's';
    if (other && !phrases.has(other)) phrases.set(other, es.map(e => ({ ...e, narrow: true }))); }
  for (const s of D.stages) { names.stages[s.key] = s.label; add(s.label, 'stages', s.key); (STAGE[s.key] || '').split('|').filter(Boolean).forEach(p => add(p.replace('^', ''), 'stages', s.key, p.endsWith('^') ? { noun: true } : {})); }
  for (const [k, s] of Object.entries(TYPE)) s.split('|').forEach(p => add(p, 'types', k));
  for (const m of D.metros) { names.metros[m.key] = m.name; [m.name, ...m.name.split(/[–—]/), ...(METRO[m.key] || '').split('|').filter(Boolean)].forEach(p => add(p, 'metros', m.key)); }
  const regions = (D.meta.vocab?.regions || [...new Set(D.investors.map(v => v.region))]).filter(r => r && r !== 'Texas' && r !== 'Unknown');
  for (const r of regions) { names.regions[r] = r; add(r, 'region', 'region:' + r); (REGION[r] || '').split('|').filter(Boolean).forEach(p => add(p, 'region', 'region:' + r)); }
  const cal = regions.filter(r => /California|Bay Area/.test(r)); if (cal.length) add('california', 'region', cal.map(r => 'region:' + r));
  for (const c of new Set([...D.companies, ...D.investors.filter(v => v.tx)].map(x => x.city).filter(Boolean))) { names.cities[c] = c; add(c, 'cities', c); }

  // Investor names. A short form ("Silverton" for Silverton Partners) counts only when one investor alone answers to it.
  const SUFFIX = set('partners|ventures|capital|venture|management|group|fund|funds|llc|lp|inc|vc|investments|holdings|advisors'), alias = new Map();
  for (const v of D.investors) {
    names.investors[v.id] = v.name;
    const full = phrase(v.name), bare = phrase(v.name.replace(/\(.*?\)/g, ' ')), inside = (v.name.match(/\((.*?)\)/) || [])[1], stem = bare.split(' ');
    while (stem.length > 1 && SUFFIX.has(stem.at(-1))) stem.pop();
    for (const a of new Set([full, bare, full.replace(/^the /, ''), inside && phrase(inside), stem.join(' '), phrase(v.id.replace(/-/g, ' '))]))
      if (a && (a === full || !(a.length < 3 || FILL.has(a) || STOP.has(a)))) alias.set(a, alias.has(a) && alias.get(a) !== v.id ? null : v.id);
  }
  // a name that is also an ordinary word here (the fund HTX, the nickname HTX) is that investor only straight after "backed by"
  const shared = new Map([...alias].filter(([a, id]) => id && phrases.has(a) && a === phrase(names.investors[id])));
  const investors = new Map([...alias].filter(([a, id]) => id && !phrases.has(a) && !FILL.has(a))), unsure = new Map([...alias].filter(([, id]) => !id).map(([a]) => [a, true]));
  const share = (rows, test) => [rows.filter(test).length, rows.length];
  return {
    phrases, investors, shared, unsure, names, today: D.meta.as_of,
    maxLen: Math.max(...[...phrases.keys()].map(p => p.split(' ').length)), invLen: Math.max(1, ...[...investors.keys()].map(p => p.split(' ').length)),
    basis: {       // how many records each kind of condition can see
      led: share(D.rounds, r => r.leads.length), named: share(D.rounds, r => r.investors.length), linked: share(D.companies, c => c.links.length),
      placed: share(D.investors, v => v.region !== 'Unknown'), stage: share(D.rounds, r => r.stage !== 'unstated'),
      founded: share(D.companies, c => c.founded != null), typed: share(D.investors, v => v.typeName !== 'unknown'),
    },
  };
}

// ---- labels and text ------------------------------------------------------------------------------
const one = (n, u, s, places) => { const x = n / u; return n >= u && Math.round(x * places) === x * places ? `$${x}${s}` : null; };
// A sum as people write it, and only where it reads back to exactly the same number: $5M, $1.25M, $500K, $1,234,567.
export const money = n => one(n, 1e9, 'B', 1000) || one(n, 1e6, 'M', 1000) || one(n, 1e3, 'K', 1) || `$${n.toLocaleString('en-US')}`;
const some = r => Object.keys(r).length > 0;
function rangeText(r) {
  if (r.min != null && r.max != null) return r.min === r.max ? `exactly ${money(r.min)}` : `between ${r.min < 1000 ? r.min + ' dollars' : money(r.min)} and ${money(r.max)}`;      // "2 dollars", so the unit after it is not taken as shared
  const lo = r.over != null ? `over ${money(r.over)}` : r.min != null ? `at least ${money(r.min)}` : '', hi = r.under != null ? `under ${money(r.under)}` : r.max != null ? `at most ${money(r.max)}` : '';
  return [lo, hi].filter(Boolean).join(' and ');
}
function dateText(d, year) {       // year: founded years, which are whole numbers
  const a = year ? d.from : d.from?.endsWith('-01-01') ? d.from.slice(0, 4) : d.from, b = year ? d.to : d.to?.endsWith('-12-31') ? d.to.slice(0, 4) : d.to;
  return a == null ? `through ${b}` : b == null ? `since ${a}` : String(a) === String(b) && String(a).length === 4 ? `in ${a}` : `from ${a} to ${b}`;
}
const or = a => a.length > 1 ? `${a.slice(0, -1).join(', ')} or ${a.at(-1)}` : a[0], and = a => a.join(' and ');
const whereText = (v, V) => v === 'tx' ? 'Texas' : v === 'outside' ? 'outside Texas' : v.startsWith('metro:') ? V.names.metros[v.slice(6)] || v.slice(6) : v.startsWith('city:') ? `city of ${v.slice(5)}` : v.slice(7);
const invText = (v, V) => 'with ' + (INV[v] || `${whereText(v, V)} investors`);
const investorText = (id, V) => { const n = V.names.investors[id] || id; return V.investors.get(phrase(n)) === id ? n : V.investors.get(phrase(id.replace(/-/g, ' '))) === id ? id.replace(/-/g, ' ') : n; };
const cityText = (c, V) => (V.phrases.get(phrase(c)) || []).some(e => e.kind === 'metros') ? `city of ${c}` : c;
// A plain label for one understood part, as shown on its chip.
export function label(kind, value, V, subject = 'startups') {
  if (Array.isArray(value)) return value.map(v => label(kind, v, V, subject)).join(' or ');
  const co = subject === 'investors' ? 'startups ' : '';
  switch (kind) {
    case 'subject': return value;
    case 'metros': return `${co}in ${V.names.metros[value] || value} metro`;
    case 'cities': return `${co}in the city of ${value}`;
    case 'inds': return V.names.inds[value] || value;
    case 'words': return `${co}described with “${value}”`;
    case 'stages': return subject === 'rounds' ? V.names.stages[value] || value : `has a ${V.names.stages[value] || value} round`;
    case 'status': return value === 'exit' ? 'an exit found' : value === 'public' ? 'went public' : STATUS[value] || value;
    case 'conf': return { verified: 'verified only', all: 'including unconfirmed', unconfirmed: 'unconfirmed only' }[value] || value;
    case 'movedIn': return 'moved to Texas';
    case 'noEquity': return 'no equity round found';
    case 'noAwards': return 'no awards found';
    case 'awards': return some(value) ? `awards ${rangeText(value)}` : 'has awards';
    case 'raised': return some(value) ? `raised ${rangeText(value)}` : 'raised equity';
    case 'round': return subject === 'rounds' ? `round size ${rangeText(value)}` : `a round ${rangeText(value)}`;
    case 'date': return dateText(value);
    case 'founded': return `founded ${dateText(value, true)}`;
    case 'backed': return `backed by ${V.names.investors[value] || value}`;
    case 'led': return `led by ${V.names.investors[value] || value}`;
    case 'inv': return invText(value, V);
    case 'vfrom': return value === 'outside' ? 'based outside Texas' : `based in ${whereText(value, V).replace(/^city of /, '')}`;
    case 'types': return TYPENAME[value] || value;
    case 'kinds': return `${value} rounds`;
    case 'order': return value === 'recent' ? 'most recent first' : subject === 'investors' ? 'most tracked startups first' : subject === 'rounds' ? 'largest first' : 'most equity raised first';
    case 'limit': return `first ${value}`;
    default: return String(value);
  }
}
// The request written back from its filters. parse(toText(f)).filters gives f back.
export function toText(f, V) {
  const s = f.subject || 'startups', N = V.names, head = [], tail = [];
  if (f.order === 'recent') head.push(f.limit ? `${f.limit} most recent` : 'most recent'); else if (f.order || f.limit) head.push(f.limit ? `top ${f.limit}` : 'largest');
  if (f.conf === 'verified') head.push('verified');
  if (f.kinds) head.push(or(f.kinds));
  if (f.stages && s === 'rounds') head.push(or(f.stages.map(k => N.stages[k] || k)));
  if (f.inds) head.push(or(f.inds.map(k => N.inds[k] || k)));
  head.push(f.types ? or(f.types.map(t => TYPENAME[t] || t)) : s);
  if (f.vfrom) head.push('based ' + f.vfrom.map(v => (v === 'outside' ? '' : 'in ') + whereText(v, V)).join(' or '));
  const places = [...(f.metros || []).map(k => N.metros[k] || k), ...(f.cities || []).map(c => cityText(c, V))];
  if (places.length) (f.vfrom ? tail : head).push('in ' + or(places));
  if (f.status) tail.push(or(f.status.map(k => STATUS[k] || k)));
  if (f.movedIn) tail.push('moved to Texas');
  if (f.founded) tail.push('founded ' + dateText(f.founded, true));
  if (f.stages && s !== 'rounds') tail.push(`with a ${or(f.stages.map(k => N.stages[k] || k))} round`);
  if (f.raised) tail.push('raised ' + (some(f.raised) ? rangeText(f.raised) : 'equity'));
  if (f.round) tail.push((s === 'rounds' ? '' : 'with a round ') + rangeText(f.round));
  if (f.awards) tail.push('with awards' + (some(f.awards) ? ' ' + rangeText(f.awards) : ''));
  if (f.noAwards) tail.push('no awards');
  if (f.noEquity) tail.push('no tracked equity');
  if (f.backed) tail.push('backed by ' + and(f.backed.map(id => investorText(id, V))));
  if (f.led) tail.push('led by ' + and(f.led.map(id => investorText(id, V))));
  for (const v of f.inv || []) tail.push(invText(v, V));
  if (f.date) tail.push(dateText(f.date));
  if (f.conf === 'all') tail.push('including unconfirmed'); else if (f.conf === 'unconfirmed') tail.push('unconfirmed only');
  return [head.join(' '), ...tail].join(', ');
}

// ---- parse ----------------------------------------------------------------------------------------
// Returns { text, subject, filters, chips, unread, basis }. `today` is an ISO date; relative dates count back from it.
export function parse(text, V, today = V.today) {
  const T = tokens(text), mark = T.map(() => 'no'), why = {}, chips = [], st = { subject: null, noun: null, ctx: false, neg: null };
  const w = i => T[i]?.t, cut = i => i > 0 && i < T.length && /[,;:.!?()]/.test(text.slice(T[i - 1].e, T[i].s)), dash = i => i > 0 && i < T.length && /^\s*[-–—]\s*\$?$/.test(text.slice(T[i - 1].e, T[i].s));
  const look = (i, map = V.phrases, max = V.maxLen) => { for (let n = Math.min(max, T.length - i); n > 0; n--) { const hit = map.get(T.slice(i, i + n).map(k => k.t).join(' ')); if (hit) return { n, hit }; } return null; };
  const count = i => { const k = T[i]; return !k ? 0 : k.n != null ? (!k.unit && !k.money && !k.frac && k.n >= 1 && k.n <= 999 ? k.n : 0) : NUMW[k.t] || 0; };
  const year = i => { const k = T[i]; return k && k.n != null && k.digits === 4 && !k.unit && !k.money && !k.frac && k.n >= 1990 && k.n <= 2100 ? k.n : 0; };

  // a year, month, quarter or day, as the first and last day it covers
  function period(i) {
    const k = T[i]; if (!k) return null;
    if (k.span) return { ...k.span, end: i + 1 };
    const quarter = (y, q, end) => ({ ...months(y, q * 3 - 2, q * 3), end });
    let y = year(i); if (y) return QUARTER[w(i + 1)] ? quarter(y, QUARTER[w(i + 1)], i + 2) : { ...months(y, 1, 12), end: i + 1 };
    if (QUARTER[k.t] && (y = year(i + 1))) return quarter(y, QUARTER[k.t], i + 2);
    const m = MONTH[k.t]; if (!m) return null;
    const d = T[i + 1]?.n <= 31 && year(i + 2) ? count(i + 1) : 0; y = year(i + 1 + (d ? 1 : 0));
    return !y || (d && d > monthEnd(y, m)) ? null : d ? { from: iso(y, m, d), to: iso(y, m, d), end: i + 2 + 1 } : { ...months(y, m, m), end: i + 2 };
  }
  // "since 2024", "in 2023", "before 2020", "from 2020 to 2022", "last two years", "this year"
  function span(i) {
    let j = i; if (LEAD.has(w(j))) j++; if (w(j) === 'the') j++;
    const [ty, tm] = today.split('-').map(Number), cal = (u, back) => { const size = UNIT[u], k = ty * 12 + (size === 12 ? 0 : size === 3 ? Math.floor((tm - 1) / 3) * 3 : tm - 1) - back * size; return months(Math.floor(k / 12), k % 12 + 1, k % 12 + size); };
    if (w(j) === 'this' && UNIT[w(j + 1)] > 0) return { ...cal(w(j + 1), 0), end: j + 2 };
    if (w(i) === 'ytd' || (w(i) === 'year' && w(i + 1) === 'to' && w(i + 2) === 'date')) return { ...cal('year', 0), end: i + (w(i) === 'ytd' ? 1 : 3) };
    if (w(j) === 'last' || w(j) === 'past' || w(j) === 'previous') {
      const n = count(j + 1), k = j + 1 + (n ? 1 : 0), u = UNIT[w(k)];
      if (u > 0 && !n && w(j) !== 'past' && w(j - 1) !== 'the' && !w(k).endsWith('s')) return { ...cal(w(k), 1), end: k + 1 };     // "last year": the calendar year before this one
      if (u) return { from: shift(today, -(n || 1), u), end: k + 1 };
    }
    const lead = w(i), two = (k, seps) => { const p = period(k); if (!p) return null; const q = cut(p.end) ? null : seps.has(w(p.end)) ? period(p.end + 1) : dash(p.end) ? period(p.end) : null; return q ? { from: p.from, to: q.to, end: q.end, both: true } : p; };
    const TO = set('to|through|until'), p = period(i + 1), p2 = w(i + 1) === (lead === 'as' ? 'of' : 'to') ? period(i + 2) : null;
    if (lead === 'since' || lead === 'starting') { const q = p || (w(i + 1) === 'last' ? span(i + 1) : null); return q && { from: q.from, end: q.end }; }
    if (lead === 'from') { const r = two(i + 1, TO); return r && (r.both ? r : { from: r.from, end: r.end }); }
    if (lead === 'after') return p && { from: shift(p.to, 1, -1), end: p.end };
    if (lead === 'before' || lead === 'pre') return p && { to: shift(p.from, -1, -1), end: p.end };
    if (lead === 'prior' || lead === 'up' || lead === 'as') return p2 && (lead === 'prior' ? { to: shift(p2.from, -1, -1), end: p2.end } : { to: p2.to, end: p2.end });
    if (lead === 'through' || lead === 'until' || lead === 'till' || lead === 'by') return p && { to: p.to, end: p.end };
    if (lead === 'between') return two(i + 1, set('and|to'));
    const r = two(lead === 'in' || lead === 'during' ? i + 1 : i, TO); return r && { from: r.from, to: r.to, end: r.end };
  }
  function dates(i) {
    const f = FOUNDED.has(w(i)), d = span(f ? i + 1 : i); if (!d) return null;
    const v = {}; for (const k of ['from', 'to']) if (d[k]) v[k] = f ? +d[k].slice(0, 4) : d[k];
    return { to: d.end, chips: [[f ? 'founded' : 'date', v, i, d.end]] };
  }

  // one sum of money: "$5M", "5 million", "500k", "1.2B", "$750,000". A bare small number is not money.
  function amount(i, loose) {
    const k = T[i]; if (!k) return null;
    let n = k.n, end = i + 1, unit = k.unit, cash = k.money;
    if (n == null) { n = NUMW[k.t]; if (!n || !(w(i + 1)?.length > 2 && MULT[w(i + 1)])) return null; }
    if (!unit && MULT[w(end)] && (w(end).length > 2 || cash || w(end) === 'mm' || w(end) === 'bn')) unit = w(end++);
    const word = CUR.has(w(end)); if (word) { end++; cash = true; }
    const bare = !unit && !cash && !(k.digits >= 5);
    return bare && !loose ? null : { v: Math.round(n * (MULT[unit] || 1)), n, end, unit, bare, small: !unit && !word && n < 1000 };
  }
  // a sum with its comparison: over, under, at least, at most, between, exactly, "$5M+", "$1M to $5M"
  function sum(i) {
    const pair = (k, seps) => {
      const a = amount(k, true); if (!a) return null;
      const b = cut(a.end) ? null : seps.has(w(a.end)) ? amount(a.end + 1, true) : dash(a.end) ? amount(a.end, true) : null;
      if (b && a.small && b.unit && a.n < b.n) { a.v = Math.round(a.v * MULT[b.unit]); a.bare = false; }        // "$1-5M", "between 1 and 5 million": the unit is shared
      return a.bare || (b && b.bare) ? null : b ? { v: { min: Math.min(a.v, b.v), max: Math.max(a.v, b.v) }, end: b.end } : { v: a.v, end: a.end };
    };
    const c = look(i, CMP, 3), k = i + (c ? c.n : 0); let r;
    if (c && c.hit === 'between') { r = pair(k, set('and|to')); if (!r || typeof r.v === 'number') return null; }
    else if (c) { const a = amount(k); if (!a) return null; r = { v: c.hit === 'exact' ? { min: a.v, max: a.v } : { [c.hit]: a.v }, end: a.end }; }
    else {
      r = pair(i, set('to|through')); if (!r) return null;
      if (typeof r.v === 'number') {
        const e = r.end, tail = (w(e) === 'or' || w(e) === 'and') && !amount(e + 2) ? w(e + 1) : '', more = w(e) === '+' || w(e) === 'plus' ? 1 : set('more|up|above|over').has(tail) ? 2 : 0, less = set('less|under|below').has(tail) ? 2 : 0;       // "$5M or more", but not "$5M and over $1M in awards"
        r = more ? { v: { min: r.v }, end: e + more } : less ? { v: { max: r.v }, end: e + less } : { v: { min: r.v, max: r.v }, end: e };
      }
    }
    const lower = v => v.over != null || v.min != null, upper = v => v.under != null || v.max != null;
    if (lower(r.v) !== upper(r.v) && !cut(r.end)) {          // a second bound: "over $1M and under $5M"
      const m = w(r.end) === 'and' || w(r.end) === 'but' ? r.end + 1 : r.end, c2 = look(m, CMP, 3), a2 = c2 && !['exact', 'between'].includes(c2.hit) && amount(m + c2.n);
      if (a2 && lower({ [c2.hit]: 1 }) !== lower(r.v)) r = { v: { ...r.v, [c2.hit]: a2.v }, end: a2.end };
    }
    return r;
  }
  // "raised over $5M", "awards over $1M", "over $1M in awards", "with awards", a bare "$5M+"
  function cash(i) {
    let head = HEAD[w(i)], j = i;
    if (w(i) === 'closed' && !cut(i + 1)) { let k = i + 1; while (ART.has(w(k))) k++; const e = look(k)?.hit[0]; if (sum(k) || (e && (e.kind === 'stages' || e.value === 'rounds'))) head = 'raised'; }        // "closed a seed round" is a raise; "closed" alone is a shutdown
    if (w(i) === 'public' && HEAD[w(i + 1)] === 'awards') { head = 'awards'; j++; }
    if (head) { j++; while (GLUE.has(w(j))) j++; }
    const a = sum(j);
    if (!a) {
      if (!head || w(i) === 'funding') return null;
      if (head === 'raised') st.ctx = true;
      const end = (w(i) === 'public' ? i + 2 : i + 1) + (head === 'raised' && MONEYNOUN.has(w(i + 1)) ? 1 : 0);
      return { to: end, chips: [[head, {}, i, end]], keep: head === 'raised' };
    }
    let end = a.end, tail = null, k = end; if (w(k) === 'in' || w(k) === 'of' || w(k) === 'worth') k++;
    if (HEAD[w(k)] === 'awards' || (w(k) === 'public' && HEAD[w(k + 1)] === 'awards')) { tail = 'awards'; end = k + (w(k) === 'public' ? 2 : 1); if (MONEYNOUN.has(w(end))) end++; }
    else if (MONEYNOUN.has(w(k)) || (w(k) === 'total' && k > a.end)) { end = k + 1; if (MONEYNOUN.has(w(end))) end++; }
    else if (look(end)?.hit[0].value === 'rounds' && look(end).hit[0].kind === 'subject') tail = 'round';
    if (head === 'raised') st.ctx = true;
    return { to: end, chips: [[tail || head || 'raised', a.v, i, end]], keep: head === 'raised' };
  }
  // "top 10", "10 largest", "most recent", "latest 5"
  function order(i) {
    const n = count(i), j = n ? i + 1 : i, o = look(j, ORDER, 3); if (!o) return null;
    let to = j + o.n; const out = [['order', o.hit, j, to]], o2 = !n && w(j) === 'top' && count(to) ? look(to + 1, ORDER, 3) : null;
    if (o2) return { to: to + 1 + o2.n, chips: [['limit', count(to), j, to + 1], ['order', o2.hit, to + 1, to + 1 + o2.n]] };          // "top 5 most recent"
    if (n) out.unshift(['limit', n, i, j]);
    else if (count(to) && !MULT[w(to + 1)] && !UNIT[w(to + 1)]) out.push(['limit', count(to), to, ++to]);
    return { to, chips: out };
  }
  // a metro or city. A name that is both reads as the metro, the unit the rest of the site filters by, and offers the city.
  function place(i) {
    let k = i, force = null;
    if (w(k) === 'city' && w(k + 1) === 'of') { k += 2; force = 'cities'; } else if (w(k) === 'greater') { k++; force = 'metros'; }
    const h = look(k); if (!h) return null;
    const metro = h.hit.find(e => e.kind === 'metros'), city = h.hit.find(e => e.kind === 'cities'); let end = k + h.n;
    if (!metro && !city) return null;
    if (!force && w(end) === 'proper') { force = 'cities'; end++; }
    else if (force !== 'cities' && metro && set('metro|area|metroplex').has(w(end))) { force = 'metros'; end += w(end) === 'metro' && w(end + 1) === 'area' ? 2 : 1; }
    const e = force === 'cities' ? city : force === 'metros' ? metro : metro || city;
    return e ? { kind: e.kind, value: e.value, end, alt: !force && metro && city ? [{ kind: 'cities', value: city.value }] : null } : null;
  }
  // where an investor is based: Texas, out of state, a region, a metro or a city
  function where(i) {
    const p = place(i); if (p) return { v: (p.kind === 'metros' ? 'metro:' : 'city:') + p.value, end: p.end };
    const h = look(i), e = h && h.hit.find(e => e.kind === 'texas' || e.kind === 'outside' || e.kind === 'region');
    return e ? { v: e.value, end: i + h.n } : null;
  }
  // "Texas investors", "Austin VCs", "with no Texas investor", "no known Texas investor", "with out-of-state investors", "no tracked investor"
  function investors(i) {
    let j = i, neg = NO.has(w(j)) ? 'no' : w(j) === 'only' && (st.ctx || st.subject) ? 'only' : null; if (neg || w(j) === 'only') j++;
    let known = false; while (ADJ.has(w(j))) known ||= w(j++) === 'known';
    const p = where(j); if (p) j = p.end;
    if (p && w(j) === 'based') j++;
    const t = look(j), type = t && t.hit[0].kind === 'types' ? t : null; if (!type && !(INVNOUN.has(w(j)) && (p || w(j) !== 'money'))) return null;
    const end = type ? j + type.n : j + 1;
    if (neg) {
      const v = type ? null : !p ? (neg === 'no' ? 'none' : null) : p.v === 'tx' ? (neg === 'no' ? (known ? 'no-known-tx' : 'no-tx') : 'only-tx') : p.v === 'outside' ? (neg === 'no' ? 'only-tx' : 'no-tx') : null;
      return v && { to: end, chips: [['inv', v, i, end]] };
    }
    if (st.ctx || st.subject) return type || (!p && !st.ctx) ? null : { to: end, chips: [['inv', p ? p.v : 'any', i, end]] };
    if (!p && !type) return null;                                   // a plain "investors": the subject rule takes it
    if (w(j) === 'money') return null;
    st.noun = 'investors'; if (type) st.typed = true; else st.subject = 'investors';
    return { to: end, chips: [...(p ? [['vfrom', p.v, i, p.end]] : []), type ? ['types', type.hit[0].value, j, end] : ['subject', 'investors', j, end]] };
  }
  // "investors based in Austin", "investors from California"
  function based(i) {
    if (st.noun !== 'investors' || (st.subject || 'investors') !== 'investors') return null;
    let j = i; if (BASED.has(w(j))) { j++; if (w(j) === 'in') j++; else if (w(j) === 'out' && w(j + 1) === 'of') j += 2; } else if (w(j) === 'from') j++; else return null;
    if (w(j) === 'the') j++;
    const out = [];
    for (;;) { let k = j; if (out.length && (w(k) === 'or' || w(k) === 'and')) { k++; if (w(k) === 'in') k++; if (w(k) === 'the') k++; } const p = where(k); if (!p || (out.length && k === j)) break; out.push(['vfrom', p.v, out.length ? k : i, p.end]); j = p.end; }
    return out.length ? { to: j, chips: out } : null;
  }
  // where a name may stop: the end, a comma or other punctuation, or a word the parser knows
  const edge = e => e >= T.length || cut(e) || FILL.has(w(e)) || STOP.has(w(e)) || NEG.has(w(e)) || T[e].n != null || !!T[e].span || !!HEAD[w(e)] || FOUNDED.has(w(e)) || !!(look(e) || look(e, ORDER, 3) || look(e, CMP, 3) || look(e, MARK, 4) || look(e, V.investors, V.invLen));
  // "backed by X", "led by X and Y". A name that is not tracked stays unread with the words that follow it.
  function named(i) {
    const m = look(i, MARK, 4); if (!m) return null;
    let j = i + m.n; const out = [];
    for (;;) {
      let k = j; while (out.length && (w(k) === 'and' || w(k) === 'plus')) k++;
      const same = look(k, V.shared, V.invLen);
      const v = look(k, V.investors, V.invLen) || (same && look(k + same.n)?.hit[0].kind !== 'subject' ? same : null) || (w(k) === 'the' ? look(++k, V.investors, V.invLen) : null);
      if (!v || !edge(k + v.n)) break;              // a name that runs on past what is tracked is not that investor
      out.push([m.hit, v.hit, out.length ? k : i, k + v.n]); j = k + v.n;
    }
    if (out.length) return { to: j, chips: out };
    while (j < T.length && !STOP.has(w(j)) && T[j].n == null && !T[j].span && look(j)?.hit[0].kind !== 'subject') j++;
    return { to: j, chips: [], no: look(i + m.n, V.unsure, V.invLen) ? 'more than one tracked investor answers to this name; write it in full' : 'no tracked investor by this name' };
  }
  // everything else in the vocabulary: places, industries, stages, statuses, subjects
  function word(i) {
    const p = place(i); if (p) return { to: p.end, chips: [[p.kind, p.value, i, p.end, p.alt && { alt: p.alt }]] };
    const h = look(i);
    if (!h) { const v = look(i, V.investors, V.invLen); return v && { to: i + v.n, chips: [], no: `a tracked investor: write “backed by ${V.names.investors[v.hit]}” or “led by ${V.names.investors[v.hit]}”` }; }
    const e = h.hit[0]; let to = i + h.n;
    if (e.noun && look(to)?.hit[0].value !== 'rounds') return null;
    if (e.kind === 'texas') return { to, chips: [] };                        // every tracked startup is in Texas
    if (e.kind === 'outside' || e.kind === 'region') return st.noun === 'investors' && (st.subject || 'investors') === 'investors' ? { to, chips: [['vfrom', e.value, i, to]] } : { to, chips: [], no: 'tracked startups are all in Texas; this can only describe investors' };
    if (e.kind === 'types' && !st.subject) { st.noun = 'investors'; st.typed = true; }
    if (e.kind !== 'subject') return { to, chips: [[e.kind, e.value, i, to, e.narrow && { narrow: true }]] };
    const next = look(to)?.hit[0]; if (next && next.kind === 'subject' && next.value !== e.value && !w(to - 1).endsWith('s')) return { to, chips: [] };       // "startup investors": the second noun is the subject
    const cond = st.ctx || st.subject, a = e.value === 'rounds' ? sum(w(to) === 'of' ? to + 1 : to) : null, out = [];
    st.ctx = false; st.noun = e.value;
    if (!cond) { st.subject = e.value; out.push(['subject', e.value, i, to]); }
    if (a) { out.push(['round', a.v, cond ? i : to, a.end]); to = a.end; }
    else if (cond && e.value === 'rounds' && st.subject !== 'rounds') { const last = chips[chips.length - 1]; if (!(last && T.slice(last.b, i).every(k => ADJ.has(k.t) || k.t === '+'))) out.push(['raised', {}, i, to]); }      // "startups with rounds": has raised. "with a seed round": the noun adds nothing
    return { to, chips: out, keep: true };
  }

  for (let i = 0; i < T.length;) {
    const r = order(i) || dates(i) || named(i) || cash(i) || investors(i) || based(i) || word(i);
    if (!r) {
      const c = look(i, CMP, 3);
      if (c) {             // a comparison with nothing it could compare is reported whole, with the number and noun it counted: "at least 3 rounds"
        i += c.n; if (T[i] && (T[i].n != null || NUMW[w(i)]) && !year(i)) i++;
        const s = look(i); if (s && s.hit[0].kind === 'subject' && (st.subject || st.ctx)) i += s.n;
        continue;
      }
      if (NEG.has(w(i)) || w(i).endsWith("n't")) st.neg ??= i; else if (FILL.has(w(i))) mark[i] = 'fill';
      if (CTX.has(w(i))) st.ctx = true;
      i++; continue;
    }
    if (st.neg != null && r.chips.length) { for (let k = st.neg; k < r.to; k++) mark[k] = 'no'; why[st.neg] = 'a negation this parser does not apply; the words after it were left out too'; st.neg = null; }
    else if (r.no) { for (let k = i; k < r.to; k++) mark[k] = 'no'; why[i] = r.no; }
    else { for (let k = i; k < r.to; k++) mark[k] = 'fill'; for (const [kind, value, a, b, extra] of r.chips) { chips.push({ kind, value, a, b, ...extra }); for (let k = a; k < b; k++) mark[k] = 'chip'; } }
    if (!r.keep && r.chips.some(c => c[0] !== 'stages' && c[0] !== 'kinds')) st.ctx = false;
    i = r.to;
  }

  // build the filters, in the order the parts appeared; a part that contradicts an earlier one is not applied
  const subject = st.subject || (st.typed ? 'investors' : 'startups'), kept = []; let filters = { subject };      // a type of investor ("accelerators") is a subject only when no other is named
  const drop = (c, reason) => { for (let k = c.a; k < c.b; k++) mark[k] = 'no'; why[c.a] = reason; };
  for (const c of chips) {
    if (c.kind === 'raised' && subject === 'rounds') { if (!some(c.value)) continue; c.kind = 'round'; }      // for rounds, a sum is the size of the round
    const said = () => `conflicts with “${text.slice(T[kept.find(k => k.kind === c.kind).a].s, T[kept.find(k => k.kind === c.kind).b - 1].e)}”`;
    if ((c.kind === 'types' || c.kind === 'vfrom') && subject !== 'investors') { drop(c, 'describes investors; it applies only when the request is for investors'); continue; }
    if (c.kind === 'subject') { kept.push(c); continue; }
    if (LISTS.has(c.kind)) { const cur = filters[c.kind] ||= []; for (const v of [].concat(c.value)) if (!cur.includes(v)) cur.push(v); }
    else if (RANGES.has(c.kind)) {
      const cur = filters[c.kind];
      if (cur && Object.keys(c.value).some(k => k in cur && cur[k] !== c.value[k])) { drop(c, said()); continue; }
      filters[c.kind] = { ...cur, ...c.value };
    } else { if (c.kind in filters && filters[c.kind] !== c.value) { drop(c, said()); continue; } filters[c.kind] = c.value; }
    kept.push(c);
  }
  filters = Object.fromEntries(Object.keys(PARAM).filter(k => k in filters).map(k => [k, filters[k]]));      // always in the same order
  const out = kept.map(c => {
    const chip = { start: T[c.a].s, end: T[c.b - 1].e, text: text.slice(T[c.a].s, T[c.b - 1].e), kind: c.kind, value: c.value, label: label(c.kind, c.value, V, subject) };
    if (c.alt) chip.alt = c.alt.map(a => ({ ...a, label: label(a.kind, a.value, V, subject) }));
    if (c.narrow) chip.note = `The data has one group, “${V.names.inds[c.value]}”. It cannot separate “${chip.text}” from the rest of that group.`;
    if (c.kind === 'status' && c.value === 'active') chip.note = 'No exit was found. That does not show the company is still running.';
    return chip;
  });
  // every span that was not used, word for word; one filler word between two unread words stays inside the span
  const unread = [];
  for (let i = 0; i < T.length; i++) {
    if (mark[i] !== 'no') continue;
    let j = i; for (let k = i + 1; k < T.length && k <= j + 2 && mark[k] !== 'chip' && !why[k]; k++) if (mark[k] === 'no') j = k;
    unread.push({ start: T[i].s, end: T[j].e, text: text.slice(T[i].s, T[j].e), ...(why[i] ? { why: why[i] } : {}) }); i = j;
  }
  return { text, subject, filters, chips: out, unread, basis: basis(filters, V) };
}

// Where the data can see only part of the records a condition needs, say how much.
function basis(f, V) {
  const B = V.basis, out = [], note = (kind, [seen, of], text) => out.push({ kind, seen, of, share: of ? seen / of : 0, text: `${seen.toLocaleString('en-US')} of ${of.toLocaleString('en-US')} ${text}` });
  if (f.led) note('led', B.led, 'tracked rounds name a lead investor. A round with no lead on record cannot match.');
  if (f.backed) f.subject === 'rounds' ? note('backed', B.named, 'tracked rounds name their investors.') : note('backed', B.linked, 'tracked startups have an investor on record. Form D filings never name investors.');
  if (f.inv) {
    f.subject === 'rounds' ? note('inv', B.named, 'tracked rounds name their investors.') : note('inv', B.linked, 'tracked startups have an investor on record.');
    if (f.inv.some(v => v !== 'none' && v !== 'any')) note('inv', B.placed, 'tracked investors have a sourced headquarters.' + (f.inv.some(v => v === 'no-tx' || v === 'only-tx') ? ' A record with an investor whose headquarters is not known is left out, because the condition cannot be shown for it. Ask for “no known Texas investor” to keep those records.' : ''));
  }
  if (f.vfrom) note('vfrom', B.placed, 'tracked investors have a sourced headquarters.');
  if (f.types) note('types', B.typed, 'tracked investors have a known type.');
  if (f.stages) note('stages', B.stage, 'tracked rounds state their stage.');
  if (f.founded) note('founded', B.founded, 'tracked startups have a founding year on record.');
  return out;
}

// ---- words in a description -----------------------------------------------------------------------
// A word the parser has no condition for ("geothermal", "industrial heat") is looked for in what each startup says it
// does. Every word must begin a word of its name or description. Words that ask for a judgement the records do not
// hold are never searched for.
const JUDGE = set('money|capital|funding|fund|funds|raise|raising|startup|startups|company|companies|business|texas|need|best|good|great|hot|promising|top|most|least|lead|leads|leading|unicorn|unicorns|profitable|profit|revenue|valued|valuation|growing|growth|hiring|jobs|employees|ceo|founder|founders|women|woman|female|black|latino|hispanic|minority|veteran|city|cities|town|undervalued|successful|failed|failing|next|become|will|invest|invests|cofounder|email|phone|contact|when|where|what|why|how');
const said = new WeakMap(), saying = c => { let t = said.get(c); if (!t) said.set(c, t = ' ' + `${c.name} ${c.desc || ''}`.toLowerCase().normalize('NFKD').replace(/[^a-z0-9]+/g, ' ')); return t; };
const asWords = s => s.toLowerCase().normalize('NFKD').replace(/[^a-z0-9]+/g, ' ').trim().split(' ').filter(Boolean);
export const says = (c, words) => asWords(words).every(w => saying(c).includes(' ' + (w.length > 5 ? w.replace(/(ies|es|s)$/, '') : w)));
export function withWords(p, D) {
  if (p.filters.words) return p; const u = p.unread.filter(x => !x.why), ws = u.flatMap(x => asWords(x.text)); if (u.length !== p.unread.length || !ws.length || ws.length > 4 || ws.some(w => w.length < 4 || JUDGE.has(w) || /\d/.test(w))) return p;
  const words = ws.join(' '); return D.companies.some(c => c.label < 2 && says(c, words)) ? { ...p, filters: { ...p.filters, words }, unread: [], words } : p;
}

// ---- apply ----------------------------------------------------------------------------------------
// The matching startups, investors or rounds, by the rules the rest of the site uses: unconfirmed startups stay
// out unless asked for, future-dated records are ignored, "raised" is equity only, and a condition matches only
// when the records show it. The result is an array; `matched` on it is the count before any "top N" cut.
export function apply(parsed, D) {
  const f = parsed.filters || parsed, today = D.meta.as_of, S = k => f[k] && new Set(f[k]), win = f.date || {}, total = (a, g) => a.reduce((t, x) => t + (g(x) || 0), 0);
  const metros = S('metros'), cities = S('cities'), inds = S('inds'), stages = S('stages'), kinds = S('kinds');
  const inWin = d => d == null ? !f.date : d <= today && (!win.from || d >= win.from) && (!win.to || d <= win.to);
  const conf = { verified: c => c.label === 0, all: () => true, unconfirmed: c => c.label === 2 }[f.conf] || (c => c.label < 2 || (c.label === 3 && f.status?.includes('moved_out')));
  const idx = new Map(D.investors.map(v => [v.id, v.i])), at = id => idx.has(id) ? idx.get(id) : -1;
  const range = (r, x) => x != null && (r.over == null || x > r.over) && (r.min == null || x >= r.min) && (r.under == null || x < r.under) && (r.max == null || x <= r.max);
  const is = (v, t) => t === 'tx' ? !!v.tx : t === 'outside' ? !v.tx && v.region !== 'Unknown' : t.startsWith('region:') ? v.region === t.slice(7) : t.startsWith('metro:') ? !!v.tx && v.metroKey === t.slice(6) : !!v.tx && v.city === t.slice(5);
  const group = (vs, t) => t === 'none' ? !vs.length : t === 'any' ? vs.length > 0 : t === 'no-tx' ? vs.length > 0 && vs.every(v => v.region !== 'Unknown' && !v.tx) : t === 'no-known-tx' ? vs.length > 0 && !vs.some(v => v.tx) : t === 'only-tx' ? vs.length > 0 && vs.every(v => v.tx) : vs.some(v => is(v, t));
  const years = (lo, hi) => lo == null || (hi == null ? true : lo <= hi);
  // what the startup is
  const attr = c => conf(c) && (!(metros || cities) || !!metros?.has(c.metroKey) || !!cities?.has(c.city)) && (!inds || c.inds.some(i => inds.has(D.industries[i].key))) && (!f.words || says(c, f.words))
    && (!f.status || f.status.some(s => s === 'exit' ? c.statusName !== 'active' : c.statusName === s)) && (!f.movedIn || !!c.moved_in)
    && (!f.founded || (c.founded != null && years(f.founded.from, c.founded) && years(c.founded, f.founded.to)))
    && (!f.noEquity || !c.rounds.some(r => ['equity', 'mixed', 'listed_sale', 'outside_texas', 'unconfirmed_amount'].includes(r.kind))) && (!f.noAwards || !c.grantRows.length);
  const awards = c => { if (!f.awards) return true; const gs = c.grantRows.filter(g => inWin(g.date)), t = total(gs, g => g.amount); return some(f.awards) ? t > 0 && range(f.awards, t) : gs.length > 0; };
  const roundOk = r => inWin(r.date) && (!stages || stages.has(r.stage)) && (!kinds || kinds.has(r.kind));
  // what its rounds, awards, exits and investors show. The date window binds to whichever of those the request names;
  // with none named, it means what the site's year filter means: first seen by the end, and a dated fact since the start.
  const facts = c => {
    const rs = c.rounds.filter(roundOk), eq = rs.filter(r => r.kind === 'equity'), raised = total(eq.filter(r => r.date), r => r.amount), exit = f.status && f.status.some(s => s !== 'active');
    const ok = (!(stages || kinds) || rs.length > 0) && (!f.raised || (some(f.raised) ? raised > 0 && range(f.raised, raised) : eq.length > 0))
      && (!f.round || eq.some(r => r.amount && range(f.round, r.amount))) && (!f.led || f.led.every(id => rs.some(r => r.leads.includes(at(id))))) && awards(c)
      && (!(f.date && exit) || c.exits.some(x => x.date && inWin(x.date)))
      && (!f.backed || f.backed.every(id => c.links.some(l => l.inv.id === id))) && (!f.inv || f.inv.every(t => group([...new Set(c.links.map(l => l.inv))], t)))
      && (!f.date || stages || kinds || f.raised || f.round || f.led || f.awards || exit || (c.first_seen != null && c.first_seen <= +(win.to || today).slice(0, 4) && c.last != null && (!win.from || c.last >= win.from)));
    return ok && { raised, last: rs.map(r => r.date).filter(Boolean).sort().at(-1) || '' };
  };
  const memo = new Map(), match = c => { if (!memo.has(c)) memo.set(c, attr(c) && facts(c)); return memo.get(c); };
  const sort = (rows, size, date, name) => f.order ? [...rows].sort((a, b) => (f.order === 'recent' ? String(date(b) || '').localeCompare(String(date(a) || '')) : (size(b) || 0) - (size(a) || 0)) || name(a).localeCompare(name(b))) : rows;
  let rows;
  if (f.subject === 'rounds') {
    const named = r => r.investors.map(i => D.investors[i]);
    rows = D.rounds.filter(r => attr(r.co) && roundOk(r) && (kinds || ['equity', 'undisclosed', 'mixed'].includes(r.kind)) && (!f.round || (!!r.amount && range(f.round, r.amount)))
      && (!f.led || f.led.every(id => r.leads.includes(at(id)))) && (!f.backed || f.backed.every(id => r.investors.includes(at(id)))) && (!f.inv || f.inv.every(t => group(named(r), t))) && awards(r.co));
    rows = sort(rows, r => r.amount, r => r.date, r => r.co.name);
  } else if (f.subject === 'investors') {
    const side = SIDE.some(k => f[k] != null), hit = new Map(), y = +today.slice(0, 4), y0 = win.from ? +win.from.slice(0, 4) : -Infinity, y1 = win.to ? +win.to.slice(0, 4) : y;
    for (const l of D.links) {         // a link counts as the site counts it: undated portfolio links stay in, dated ones must fall in the window
      if ((l.year != null && (l.year > y || l.year < y0 || l.year > y1)) || (stages && !(l.roundRow && stages.has(l.roundRow.stage))) || !match(l.co)) continue;
      const h = hit.get(l.inv) || hit.set(l.inv, { cos: new Set(), last: 0 }).get(l.inv); h.cos.add(l.co); h.last = Math.max(h.last, l.year || 0);
    }
    rows = D.investors.filter(v => (!D.moment || v.links.length) && (!f.vfrom || f.vfrom.some(t => is(v, t))) && (!f.types || f.types.includes(v.typeName)) && (!side || hit.has(v)));
    rows = sort(rows, v => hit.get(v)?.cos.size, v => hit.get(v)?.last || '', v => v.name);
  } else rows = sort(D.companies.filter(match), c => match(c).raised, c => match(c).last, c => c.name);
  const out = f.limit ? rows.slice(0, f.limit) : rows; out.matched = rows.length; return out;
}

// ---- links ----------------------------------------------------------------------------------------
const PARAM = { subject: 'a.subject', metros: 'a.metro', cities: 'a.city', inds: 'a.industry', words: 'a.words', stages: 'a.stage', status: 'a.status', conf: 'a.conf', movedIn: 'a.moved', noEquity: 'a.noequity', noAwards: 'a.noawards', awards: 'a.awards', raised: 'a.raised', round: 'a.round', date: 'a.date', founded: 'a.founded', backed: 'a.backed', led: 'a.led', inv: 'a.inv', vfrom: 'a.from', types: 'a.type', kinds: 'a.kind', order: 'a.order', limit: 'a.top' };
const BOUND = { over: 'gt', min: 'ge', under: 'lt', max: 'le' }, FLAGS = set('movedIn|noEquity|noAwards'), DAY = /^\d{4}-\d{2}-\d{2}$/;
// Filters as a flat object of strings, ready for a link. Keys start with "a." so they sit beside the site's own filters.
export function toParams(f) {
  const p = {};
  for (const [k, name] of Object.entries(PARAM)) {
    const v = f[k]; if (v == null || (k === 'subject' && v === 'startups')) continue;
    p[name] = LISTS.has(k) ? v.join('|') : k === 'date' || k === 'founded' ? `${v.from ?? ''}..${v.to ?? ''}` : RANGES.has(k) ? Object.keys(BOUND).filter(b => v[b] != null).map(b => BOUND[b] + v[b]).join('.') || 'any' : FLAGS.has(k) ? '1' : String(v);
  }
  return p;
}
// Filters back from a link (a URLSearchParams or a plain object). Anything malformed is left out, never repaired.
export function fromParams(params) {
  const get = k => typeof params.get === 'function' ? params.get(k) : params[k], f = { subject: 'startups' };
  for (const [k, name] of Object.entries(PARAM)) {
    const s = get(name); if (s == null || s === '') continue;
    if (k === 'subject') { if (['startups', 'investors', 'rounds'].includes(s)) f.subject = s; }
    else if (LISTS.has(k)) f[k] = s.split('|').filter(Boolean);
    else if (k === 'date' || k === 'founded') {
      const [a, b] = s.split('..'), ok = x => k === 'date' ? DAY.test(x) : /^\d{4}$/.test(x), v = {};
      if (a && ok(a)) v.from = k === 'date' ? a : +a; if (b && ok(b)) v.to = k === 'date' ? b : +b; if (some(v)) f[k] = v;
    } else if (RANGES.has(k)) {
      const v = {}; for (const part of s === 'any' ? [] : s.split('.')) { const b = Object.keys(BOUND).find(x => BOUND[x] === part.slice(0, 2)), n = +part.slice(2); if (b && part.length > 2 && Number.isFinite(n) && n >= 0) v[b] = n; }
      if (s === 'any' || some(v)) f[k] = v;
    } else if (FLAGS.has(k)) { if (s === '1') f[k] = true; }
    else if (k === 'words') { if (s.trim()) f.words = s.trim().slice(0, 60); }
    else if (k === 'limit') { if (/^\d{1,4}$/.test(s) && +s > 0) f.limit = +s; }
    else if (k === 'order' ? ['largest', 'recent'].includes(s) : ['verified', 'all', 'unconfirmed'].includes(s)) f[k] = s;
  }
  if (f.limit && !f.order) delete f.limit;          // a cut with no order is not something a request can say
  return f;
}
