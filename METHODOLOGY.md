# Methodology

Definitions are in `SPEC.md`. This file says how the numbers are produced and how far to trust them.

## Sources
| Source | Used for | How it is read | Limits |
|---|---|---|---|
| SEC Form D quarterly data, 2015 on | Raises, filing-address locations | Downloaded by the pipeline with a declared contact address | Does not name investors; many raises are late or never filed; the address may be a lawyer's office |
| SEC Form ADV rosters | Texas venture advisers | Same | Current month only, so no history |
| SEC company tickers | Which companies are public | Same | No listing date |
| SBIR.gov award file | Federal research grants | Bulk CSV | The file lags recent awards |
| Investor and program pages | Portfolios and cohorts | One parser per site, robots.txt enforced | Lists are often partial; some names come from logo file names |
| News and press releases | Announced rounds, named investors, exits | Collected by AI agents, facts and links only | See accuracy below |
| State of Texas records and releases | State awards | Collected by AI agents | CPRIT is incomplete: its site refuses automated requests |
| U.S. Census Bureau | Metro definitions, ZIP and city centroids, population | Reference files | |

Not yet used: patents, federal contracts, NSF and NIH awards beyond SBIR, registration statements and 8-K
filings, Comptroller records, city economic development data.

## Matching
Each source's view of an organisation is a *mention*. Mentions merge when a shared identifier (SEC CIK, DUNS)
or a scored comparison of name, web domain, ZIP, city and state reaches 0.80. Every accepted and near-miss pair
is stored with the rule that fired. Guards, each added after a real failure:

* placeholder identifiers (such as DUNS `000000000`) and identifiers spread across unrelated names are ignored;
* a domain listed for more than three differently named companies identifies none of them;
* numbered vehicles ("Fund II", "Fund III") never merge on similarity;
* a bare name from an out-of-state investor's list merges only when exact and at least eight letters long.

### Measured accuracy
597 labelled pairs, **labelled by an AI agent, not a person** (`data/labels/er_pairs.csv`; 3 more were left
unsure). Pairs were drawn from three strata (merged, near miss, rejected) and weighted back to their size; the
labeller did not see scores.

| Measure | Value |
|---|---|
| Precision (merged pairs that are the same organisation) | **93.9%** |
| Recall (same-organisation candidate pairs that were merged) | **70.9%** |

* Recall counts only pairs the matcher compares at all, so true recall is lower.
* Most misses are the deliberate rule that a bare name from an out-of-state list needs eight letters.
* About one merge in sixteen is wrong. Causes seen: lettered and numbered vehicles, holding-company or
  spin-off names, and identical short names from two portfolio lists with no location.
* After this measurement, lettered vehicles ("#2B" and "#2C") were stopped from merging. That change has not
  been re-measured on a fresh sample.
* The labeller judged most pairs from names and locations without opening sources, so treat the figures as
  indicative.

## Money
Equity, debt, grants and fund raises are never added together. A Form D and an announcement within 120 days
with compatible amounts are one round. Repeat announcements merge. An investor is credited with joining a
round, never with a share of it. Announced deal dates are shown to the month.

"Equity raised" includes what the sources call equity; for companies known only from filings it can include
private-equity or holding-company raises that are not venture funding.

## Confidence
VERIFIED needs two independent source families placing the headquarters in Texas. LIKELY rests on one.
UNCONFIRMED (location only implied, or a weak match) is left out of totals.

## Accuracy of collected data
Collected batches are sampled by a separate agent against the source pages; a batch over 5% wrong is rejected,
held in `data/quarantine/`, and fixed or audited before it returns. Row-level verdicts are in `data/labels/`.
The verifiers are AI agents, not people.

## Completeness
The coverage page estimates the total with a two-source capture-recapture (Chapman) between SEC filings and
every other source family. Independence and perfect matching are both false here, so treat the result as an
order of magnitude. No independent held-out list has been tested yet.

## Scoring
No momentum score is published yet. It needs a point-in-time backtest first.
