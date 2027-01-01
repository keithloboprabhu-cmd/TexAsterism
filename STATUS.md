# Status

Last updated 1 Jan 2027. Written so a new session can pick this up cold.

## Where things are

- **Integration branch:** `claude/asterism-instrument`, folder `/home/user/asterism`, cut from `claude/caprock`.
  Merged into `main` on 30 Dec 2026. The site is not hosted anywhere public.
- **The programme** is the owner's brief "from a dashboard to the instrument Texas venture runs on". Its phases:
  Truth, one perfect slice, engine and data in parallel, the other features, launch kit, critic rounds, report.
- **Rules** for every stream are in `ops/briefs/RULES.md`. Each stream has its own brief there, its own folder
  and its own branch. The one who collects never checks; the one who builds never judges.

## Done

- **Insights.** One page for a metro and an industry replaces Findings and Stories; Issues is called Latest news (DECISIONS 214, 215).
- **Ready to be public.** Files and history were scanned for keys and private addresses; contact details found in public files are out (DECISIONS 213). The owner asked for a public repository and switches it in GitHub's settings, which this session may not change.
- **Truth.** Correctness, headquarters and the doubtful large rounds are settled and checked. 3,463 tracked startups, 2,521 investors (261 in Texas), $56.3B equity since 2015, $4.3B of a kind no source states. History in `CORRECTIONS.md`; error rate of every batch in `ops/research/LEDGER.md`.
- **The slice.** The Almanac design won and is the site.
- **Insight engine.** 426 questions tried, 12 findings ship, each recounted with separate code (`ops/truth/recount.py`). Notes in `ops/truth/recount.md`.
- **Features.** Explore with filter buttons, Ask (in search), findings, investor and startup dossiers, Compare, round sizes, investor match, paths, watchlist, funds, program outcomes, weekly issue, years control.
- **Coverage on four lists we never collect from** is measured at every build and written to `COVERAGE.md`. Strong on funded firms, weak on young ones.

- **Critic round 2.** Done and fixed; scores and what was done in `ops/critics/round2.md`.
- **Descriptions and industries.** 674 startups described by hand, about 2,500 with industries read by hand, both checked.

- **Weekly job.** Every Monday at 09:17 UTC GitHub reads new Form D notices, awards, portfolio pages and deal headlines, rebuilds, sets the issue, runs every check and only then replaces `main` (`.github/workflows/collect.yml`, `ops/refresh.sh`, DECISIONS 203 to 212). A failed run is on the branch `refresh-held`, and `ops/logs/refresh.log` there says why.
- **Reading the headlines** in `data/queue/news.csv` is not automatic. Follow `ops/briefs/weekly_news.md`: a collector, then a separate checker.

## Running

Nothing.

## Next, in order

1. Your decisions below. 2. Before launch, reset the back issues once on the final data (`python -m wildcatter issue --reset --back 2025-01-06`). Never after launch. 3. Refresh the figures in `docs/launch/KIT.md`. 4. The report is in `docs/REPORT.md`.

## Known and open

- 18 startups whose newest filing gives an address outside Texas are Unconfirmed until a page of their own settles it (`ops/research/left_texas.csv`).
- Eight doubtful rounds are not settled. 45 rounds of companies on record in Texas ($326M) were filed from an address elsewhere and still count.
- Vascular Perfusion Solutions' $147M rests on its filing alone.
- 98 pairs of Form D filings with the same amount (about $60M) are kept as separate raises.
- Only about one equity round in five states a stage, so many round-size comparisons are too small to show.

## Decisions only the owner can make

- A proper trademark and domain check of the name TexAsterism.
- When to make the repository or the site public.
- **Brand.** The mark is Eclipse, the name and headlines are in Gloock (DECISIONS 219). Every set of fewer than 200 startups gets its asterism; the full sky has none (DECISIONS 220). The site opens with its logo, once per tab (`site/js/opening.js`, DECISIONS 222). Live at https://texas-asterism.vercel.app: `deploy.yml` sends the site there after every change that passes its checks (DECISIONS 223).
