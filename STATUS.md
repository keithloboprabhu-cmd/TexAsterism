# Status (2026-12-25)

## Working
- Pipeline: SBIR awards, portfolio/program pages -> entity resolution -> startup rules -> site/data
- Site: live map, year scrubber, metro/industry/confidence filters, search, record panels

## Counts in the current build
3,010 tracked startups (UNCONFIRMED excluded), 128 Texas investors. Sources: SEC Form D 2015q1-2026q3,
SEC Form ADV (Dec 2026), SBIR awards, ~68 investor portfolios, 8 program lists.

## In progress
Collectors: more Texas investors, out-of-state investors, announced rounds, state awards and spinouts.

## Blockers
- GitHub repository: offered to the owner; nothing pushed yet.

## Next
1. Merge collector batches, verify a random sample of each (reject >5% wrong)
2. Startup and investor profile pages (data already exported under site/data/company, /investor)
3. Labelled matching pairs and precision/recall, METHODOLOGY.md, COVERAGE.md, backlog
