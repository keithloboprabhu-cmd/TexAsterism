# Status (2026-12-26)

## Working
Live map, startup directory and profiles, investor list and profiles. Sources: SEC Form D 2015q1-2026q3,
SEC Form ADV, SBIR awards, investor portfolios, program lists.

## Current build
3,270 confirmed startups (1,782 unconfirmed excluded), about 1,800 investors (135 Texas venture).

## In progress
- Nothing running. Next: views (capital flow, industries, metro face-off, pulse), matching precision/recall.

## Verification so far (data/labels/)
| Batch | Result |
|---|---|
| Portfolios, programs (batch 1) | 2% and 0% wrong; three files rejected on their own rates |
| Investor profiles (batches 1, 2) | failed on headquarters chosen from office lists |
| Rounds, exits (batches 1, 2) | 10%/20%, then 6.7%/10.3% wrong: rejected |
| Audited rounds 351+, exits, state awards, cohort fixes (batch 3) | 0% except one year error, fixed |
| Audited rounds 1-350 (batch 4) | 3.3% wrong, accepted; both rows fixed |

## Blockers
GitHub repository not created yet; all commits are local to this session.

## Next
Re-sample audited batches, then: coverage page, capital flow, industries, metro face-off, pulse,
matching precision/recall, METHODOLOGY.md, COVERAGE.md, WALKTHROUGH.md, backlog.
