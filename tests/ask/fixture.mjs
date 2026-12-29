// A small made-up Texas for the Ask tests. Nothing here is a real company or investor.
// The metro, industry and stage lists copy the site's own taxonomy so the vocabulary reads as it does live.
const METROS = [['austin', 'Austin'], ['dfw', 'Dallas–Fort Worth'], ['houston', 'Houston'], ['san-antonio', 'San Antonio'], ['el-paso', 'El Paso'], ['rgv', 'Rio Grande Valley'],
  ['college-station', 'College Station–Bryan'], ['lubbock', 'Lubbock'], ['waco', 'Waco'], ['permian', 'Midland–Odessa'], ['corpus-christi', 'Corpus Christi'], ['killeen-temple', 'Killeen–Temple'],
  ['east-texas', 'Tyler–Longview'], ['amarillo', 'Amarillo'], ['beaumont', 'Beaumont–Port Arthur'], ['laredo', 'Laredo'], ['abilene', 'Abilene'], ['rest-of-texas', 'Rest of Texas']];
const INDUSTRIES = [['ai-software', 'AI & software'], ['semiconductors', 'Semiconductors'], ['defense', 'Defense'], ['space', 'Space'], ['energy-climate', 'Energy & climate'], ['health-bio', 'Health & bio'],
  ['fintech', 'Fintech'], ['edtech', 'Edtech'], ['robotics-manufacturing', 'Robotics & manufacturing'], ['mobility', 'Mobility'], ['consumer-cpg', 'Consumer & CPG'], ['proptech', 'Proptech'], ['agtech', 'Agtech'],
  ['cybersecurity', 'Cybersecurity'], ['other', 'Not classified']];
const STAGES = [['pre-seed', 'Pre-seed'], ['seed', 'Seed'], ['series-a', 'Series A'], ['series-b', 'Series B'], ['series-c', 'Series C'], ['series-d-plus', 'Series D+'], ['growth', 'Growth & late'], ['other', 'Other stated'], ['unstated', 'Stage not stated']];
const REGIONS = ['Texas', 'Bay Area', 'Other California', 'New York', 'Boston', 'Other Northeast', 'Mid-Atlantic & DC', 'Southeast', 'Midwest', 'Mountain West', 'Pacific Northwest', 'Southwest (non-TX)', 'International', 'Unknown'];

// id, name, type, region, city (Texas investors only)
const INVESTORS = [
  ['cedar-ridge-partners', 'Cedar Ridge Partners', 'vc', 'Texas', 'Austin', 'austin'],
  ['bluebonnet-angels', 'Bluebonnet Angels', 'angel_group', 'Texas', 'Houston', 'houston'],
  ['harbor-light-ventures', 'Harbor Light Ventures', 'vc', 'Bay Area'],
  ['north-pier-capital', 'North Pier Capital (NPC)', 'growth_pe', 'New York'],
  ['quiet-mesa', 'Quiet Mesa', 'unknown', 'Unknown'],
  ['lantern-capital', 'Lantern Capital', 'vc', 'Boston'],
  ['lantern-ventures', 'Lantern Ventures', 'unknown', 'Unknown'],
  ['science', 'Science', 'unknown', 'Other California'],
  ['maple-grid-fund', 'Maple Grid Fund', 'cvc', 'International'],
  ['alamo-seed-works', 'Alamo Seed Works', 'accelerator', 'Texas', 'San Antonio', 'san-antonio'],
];
// rounds: [date, amount, kind, stage, investors, leads]; grants: [date, amount]; exits: [type, date]; links: [investor, year]
const COMPANIES = [
  { name: 'Acme Volt', city: 'Houston', metro: 'houston', label: 0, status: 'active', inds: ['energy-climate'], founded: 2019, first_seen: 2020,
    rounds: [['2021-03-01', 2e6, 'equity', 'seed', [2], []], ['2024-05-01', 8e6, 'equity', 'series-a', [2, 3], [2]]] },
  { name: 'Bayou Carbon', city: 'Houston', metro: 'houston', label: 1, status: 'active', inds: ['energy-climate', 'ai-software'], founded: 2021, first_seen: 2022,
    rounds: [['2025-02-01', 12e6, 'equity', 'series-a', [0, 2], [0]]] },
  { name: 'Cactus AI', city: 'Austin', metro: 'austin', label: 0, status: 'active', inds: ['ai-software'], founded: 2018, first_seen: 2019,
    rounds: [['2023-07-01', 30e6, 'equity', 'series-b', [2, 4], []]] },
  { name: 'Dune Bio', city: 'Plano', metro: 'dfw', label: 0, status: 'acquired', inds: ['health-bio'], founded: 2016, first_seen: 2017,
    rounds: [['2017-06-01', 5e6, 'equity', 'unstated', [], []]], grants: [['2018-02-01', 1.2e6], ['2020-08-01', 4e5]], exits: [['acquired', '2024-09-01']], links: [[1, null]] },
  { name: 'Echo Chips', city: 'Round Rock', metro: 'austin', label: 2, status: 'active', inds: ['semiconductors'], founded: 2023, first_seen: 2024,
    rounds: [['2025-01-10', 50e6, 'equity', 'unstated', [], []]] },
  { name: 'Fable Pay', city: 'Dallas', metro: 'dfw', label: 1, status: 'active', inds: ['fintech'], founded: 2022, first_seen: 2026,
    rounds: [['2026-11-01', null, 'equity', 'seed', [], []], ['2027-02-01', 9e6, 'equity', 'series-a', [], []]] },
  { name: 'Gulf Orbit', city: 'The Woodlands', metro: 'houston', label: 0, status: 'active', inds: ['space', 'defense'], founded: 2015, first_seen: 2022,
    grants: [['2022-05-01', 2e6], ['2025-03-01', 7.5e5]], links: [[9, 2023]] },
  { name: 'Hill Country Robotics', city: 'San Antonio', metro: 'san-antonio', label: 1, status: 'shut_down', inds: ['robotics-manufacturing'], founded: 2014, first_seen: 2016,
    rounds: [['2016-04-01', 3e6, 'debt', 'unstated', [], []], ['2018-09-01', 4e6, 'equity', 'series-a', [0], [0]]], exits: [['shutdown', '2023-04-01']] },
  { name: 'Iron Mesa Health', city: 'Austin', metro: 'austin', label: 0, status: 'active', inds: ['health-bio'], founded: 2020, first_seen: 2022, moved_in: 1,
    rounds: [['2022-03-01', 6e6, 'equity', 'seed', [0, 1], [0]], ['2024-10-01', 20e6, 'equity', 'series-a', [0], [0]]] },
  { name: 'Juniper Grid', city: 'Marfa', metro: 'rest-of-texas', label: 1, status: 'public', inds: ['energy-climate'], founded: null, first_seen: 2023,
    rounds: [[null, 1e6, 'equity', 'unstated', [], []]], exits: [['ipo', null]] },
];

export const TODAY = '2026-12-28';
// The same shape core.js builds in load(): rows that point at each other.
export function world() {
  const D = { meta: { as_of: TODAY, vocab: { regions: REGIONS } }, rounds: [], grants: [], links: [], exits: [] };
  D.metros = METROS.map(([key, name]) => ({ key, name })); D.industries = INDUSTRIES.map(([key, label]) => ({ key, label })); D.stages = STAGES.map(([key, label]) => ({ key, label }));
  D.investors = INVESTORS.map(([id, name, typeName, region, city, metroKey], i) => ({ i, id, name, typeName, region, tx: region === 'Texas' ? 1 : 0, city: city || null, metroKey: metroKey || null, links: [] }));
  D.companies = COMPANIES.map((c, i) => ({ i, id: c.name.toLowerCase().replace(/ /g, '-'), name: c.name, city: c.city, metroKey: c.metro, label: c.label, statusName: c.status, inds: c.inds.map(k => INDUSTRIES.findIndex(x => x[0] === k)),
    founded: c.founded, first_seen: c.first_seen, moved_in: c.moved_in || 0, rounds: [], grantRows: [], exits: [], links: [] }));
  const link = (v, co, rel, roundRow, year) => { const l = { inv: D.investors[v], co, rel, roundRow, year }; D.links.push(l); co.links.push(l); l.inv.links.push(l); };
  COMPANIES.forEach((c, i) => {
    const co = D.companies[i];
    for (const [date, amount, kind, stage, investors, leads] of c.rounds || []) {
      const r = { i: D.rounds.length, c: i, co, date, year: date ? +date.slice(0, 4) : null, amount, kind, stage, investors, leads }; D.rounds.push(r); co.rounds.push(r);
      investors.forEach(v => link(v, co, leads.includes(v) ? 3 : 2, r, r.year));
    }
    for (const [date, amount] of c.grants || []) { const g = { co, date, year: +date.slice(0, 4), amount }; D.grants.push(g); co.grantRows.push(g); }
    for (const [type, date] of c.exits || []) { const x = { co, type, date, year: date ? +date.slice(0, 4) : null }; D.exits.push(x); co.exits.push(x); }
    for (const [v, year] of c.links || []) link(v, co, 0, null, year);
    co.last = [...co.rounds, ...co.grantRows, ...co.exits].map(x => x.date).filter(d => d && d <= TODAY).sort().at(-1) || null;
  });
  return D;
}
