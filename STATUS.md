# Status (2026-12-25)

## Working
- Pipeline: SBIR awards, portfolio/program pages -> entity resolution -> startup rules -> site/data
- Site: live map, year scrubber, metro/industry/confidence filters, search, record panels

## Counts in the current build
831 tracked startups (26 unconfirmed excluded), 1 investor profile. Both are undercounts: ~40 portfolio
and 8 program CSVs are collected but not yet attached to organisation profiles (in progress).

## Blockers
- SEC Form D / Form ADV: needs SEC_CONTACT_EMAIL (a real contact for the User-Agent). No raises yet.
- No GitHub repository: commits are local to the session container only.

## Next
1. Attach investor/program profiles, rebuild, verify a random sample (reject batches >5% wrong)
2. Startup and investor profile pages (data already exported under site/data/company, /investor)
3. Tests, CI, DECISIONS.md, METHODOLOGY.md, backlog
