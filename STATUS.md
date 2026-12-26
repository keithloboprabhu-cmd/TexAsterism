# Status (2026-12-26)

## Working
Live map, startup directory and profiles, investor list and profiles. Sources: SEC Form D 2015q1-2026q3,
SEC Form ADV, SBIR awards, investor portfolios, program lists.

## In progress
- Row-by-row audit of news rounds and exits (held in data/quarantine until it passes)
- Audit of every stated investor headquarters
- State awards, university spinouts and more cohorts (collector still writing; verify before merging)

## Verification so far (data/labels/)
| Batch | Result |
|---|---|
| Portfolios, programs (batch 1) | 2% and 0% wrong; three files rejected on their own rates |
| Investor profiles (batches 1, 2) | failed on headquarters chosen from office lists |
| Rounds, exits (batches 1, 2) | 10%/20%, then 6.7%/10.3% wrong: rejected |

## Blockers
GitHub repository not created yet; all commits are local to this session.

## Next
Re-sample audited batches, then: coverage page, capital flow, industries, metro face-off, pulse,
matching precision/recall, METHODOLOGY.md, COVERAGE.md, WALKTHROUGH.md, backlog.
