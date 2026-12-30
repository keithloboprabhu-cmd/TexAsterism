# Methodology

How each number is made. Definitions with their exact rules are in [SPEC.md](SPEC.md), counts are in [COVERAGE.md](COVERAGE.md), and reasons are in [DECISIONS.md](DECISIONS.md).

## What is tracked

A **startup** passes four tests: a source puts its headquarters in Texas at some time since 2015; it was founded or first seen in 2000 or later and showed its first venture signal within 15 years; it is an operating company; and it has at least one signal (a Form D equity raise of $250,000 or more, an investor's portfolio, a tracked program, an SBIR or state award, an announced round, or a university spinout list).

An **investor** is a venture firm, corporate venture arm, angel group, active family office, accelerator, or university or state fund with a sourced link to a tracked startup, or based in Texas.

## Sources

| Source | Used for | How it is read |
|---|---|---|
| SEC Form D data sets | raises | quarterly bulk files, with the contact header SEC asks for |
| SEC adviser registrations (Form ADV) | investor headquarters | bulk file |
| SBIR.gov, NIH RePORTER, NSF, USAspending | research awards | bulk file and public APIs |
| CPRIT, Texas semiconductor and space funds, Emerging Technology Fund | state awards | public award pages |
| Investors' own portfolio pages (47 parsers with programs) | investor links | robots.txt obeyed, one request at a time |
| Accelerator, incubator and spinout lists | program links | same |
| News and press releases | announced rounds, investors, exits | facts and links only, read by an AI and marked `ai_extracted` |
| Companies' own websites | headquarters, for companies no other source places | home, contact, about and imprint pages; robots.txt obeyed, at most four pages a site, two seconds apart |
| Census | places, metros, population | Gazetteer, July 2023 metro definitions, Vintage 2024 estimates |

Crunchbase, PitchBook, LinkedIn and similar sites are on a deny list in code. Nothing behind a login, paywall or bot check is read.

## Matching records to companies

Names are normalized, then only records that share a name, domain, identifier or name start are compared. A pair is scored by rules: a shared CIK, UEI or valid DUNS settles it, and otherwise name, domain, city and state add up. At 0.80 or more records merge, and each merge keeps its evidence. Between 0.60 and 0.80 the pair is only noted.

**Evaluation.** 505 pairs, drawn by score band so the hard cases are over-represented: precision 97.7%, recall 96.6%. A second sample of 113 harder pairs, scored the moment it was labelled and before any rule changed: precision 96.2%, recall 81.7%. The lower recall is the fairer guide to difficult names. The labels were made by an AI that did not see the scores. No person has checked them. To repeat: `tools/er_sample.py`, `tools/er_eval.py`.

## Money

Equity, debt, grants, contracts, fund raises and sale prices are kept apart. "Raised" means equity.

- A round is counted as equity only on evidence: a source says equity or venture, a source states a priced stage (seed, Series A and so on), or an equity Form D is matched to it. An announced amount with none of these keeps its amount and is counted apart, as money whose kind is not stated. The kind is never guessed from the size of the amount or the name of an investor.
- Equity and debt announced as one figure are kept apart from equity. When a Form D in the same round reports equity sold, that total is the round's equity.
- Money paid to existing holders for their shares (a secondary sale) is not raised by the company. Where the source gives the split, only the primary part is the round. Where it does not, the amount is kept, flagged, and not counted as equity.
- A Form D raise is dated by its first sale. When that lies more than a year before the notice, the money came in at unknown times between the two, and the raise carries the date of the notice.
- A Form D offering runs from its first sale to its latest filing. An announcement is the same raise when it falls inside that period or within 45 days either side of it (unless it is for more than 1.25 times what the filing offered), when it is within 120 days and the amounts are within 1.25 times, or when it comes within a year and reports the total the filing said was being offered. News usually reports an early state of an offering that later amendments enlarge, so the amounts need not agree.
- Two news reports are one round when they are within 45 days and their amounts agree within 10%.
- The amount shown is the announced one, unless the Form D reports more than 1.25 times that; then it is the Form D total.
- A Form D that ticks no security type is never counted as equity.
- Money a company raises from the day its shares are listed on a stock exchange is a sale by a listed company, not venture money. It is shown on the startup's page under that name and is in no equity total. A round that opened before the listing stays a venture round. Listing dates, each with a source, are in `data/curated/listings.csv`; quotation over the counter is not a listing.
- Shares or tokens given for something other than money (a share exchange, a merger, a grant to staff) are not money raised, and money raised while a company was based outside Texas is not Texas money. A person reads the source, and the record keeps its amount under its true name, with the reason, in `data/curated/round_labels.csv`.
- A Form D amount of $30M or more that is at least 15 times the largest of the company's other offerings may be a slip in the form. It counts when an announcement, an earlier filing of the same offering or a page in `data/curated/amount_support.csv` shows at least half of it, or when the filing's own notes, quoted there, rule a slip out. Otherwise the startup's page shows it as "amount not confirmed", in no equity total.
- Amendments update an offering. They do not add a new one. An amendment that states the first sale of another raise of the company is counted with that raise, even when it was filed under the old number. One notice filed twice counts once.
- A filing of $100M or more sold in full to one or two buyers is listed but not counted, because it is usually a standby line.
- Where no rule can decide whether two records are the same money, a person reads the sources and the decision, with its reason, is recorded in `data/curated/round_decisions.csv`.
- A round's amount is stored once, on the round. It is never split or credited in full to an investor.
- An announcement with no date is the same round as a dated round of the same company when the amounts agree within 1% and any year it names is within a year of that round.
- When sources give one round dates of different exactness, the exact day is used before the month, and the month before the year. A source that names only a year never replaces a day another source gives.
- Rounds with no date are listed on profiles and left out of totals, the profile's own total included. The profile shows what they come to on a line of its own.

## Labels

- **Verified:** two independent kinds of source place the headquarters in Texas.
- **Likely:** one kind does.
- **Unconfirmed:** something is inferred or weak. Kept out of headline numbers.
- **Left Texas:** a page places the headquarters outside Texas now. Shown with that page, never counted. When only a newer filing or award address says so, the startup is Unconfirmed instead, because filing addresses were wrong for 7 of 29 companies tested.

Where sources disagree, every value is kept in `analytics.conflict` with the rule that chose the one shown.

### Headquarters from a company's own website

Read only for companies that no other source places. In order of strength: a sentence or label that says so ("headquartered in", "based in", "Headquarters:"), the organisation's own schema.org address, or the only city and state in its contact page and footer. The extract `data/extracts/hq_web.parquet` keeps which one it was, the words, the page and the date.

Nothing is recorded when the pages point to more than one place without naming the headquarters, call the place an office or a US headquarters, say the company is remote or belongs to another, or show a different company's name. P.O. boxes, mail services, registered-agent addresses and any Delaware or Wyoming address do not count. A sentence may give only a state ("based in Texas"); the city then stays unknown. This evidence is not a venture signal, and alone it makes a company Likely at most.

## Industries

Keyword rules over descriptions, award titles, funding agency and Form D industry group, with up to three tags. On 100 startups labelled by an AI, the main tag was reasonable for 84 and matched the labeller's first choice for 69. Most misses are companies known only by an award title. Treat industry totals as approximate.

## How complete is it?

Two tests, and the first matters more.

1. **Lists we never collect from.** MassChallenge Austin 2019: 5 of 49 Texas names tracked. Deloitte Technology Fast 500 (2025 and 2026): 17 of 38. The misses are mostly very young companies that never filed or made the news, and mature companies that grew without venture money, which the definition leaves out. Each miss is listed on the Coverage page.
2. **Overlap of two routes.** Among startups that raised equity since 2015, Form D and news overlap enough to imply that roughly 60% are seen, if the two routes were independent. They are not, since companies that file also get covered. Treat that as a ceiling.

Coverage is uneven. Portfolio pages are read where they can be fetched (55 from Texas firms, 28 from firms elsewhere and 37 with no stated headquarters, on December 26), so the share of out-of-state investors is indicative only. About a quarter of investor links go to firms whose headquarters we could not source.


## Where the dots are

A solid dot is a street address from the organisation's own website, its SEC Form ADV (investment firms), or a page an AI research agent read and recorded (`data/curated/addresses.csv`, one source link per row). The U.S. Census Bureau geocoder turns it into a point, and it must agree with the city on record or lie within 30 km. Addresses known only from SEC Form D or SBIR award records form a "Filed addresses" layer, off by default. Everyone else sits at a ZIP or city centre. Homes, rented mailboxes, virtual offices and care-of lines are screened out by pattern, which is not perfect. Companies found closed, renamed, acquired or moved are listed in `data/curated/address_withheld.csv`.

### How accurate the pins are
Three random samples were checked by separate AI agents on December 27, 2026. Each asked whether the organisation is at that address now.

| Check | Rules in force | Correct |
|---|---|---|
| 1 | every address source, any date | 37 of 60 |
| 2 | filings from 2025 on only | 51 of 60 |
| 3 | plus mailbox and house screens | 35 of 40 |

In check 3 no street, city or ZIP was wrong. Three misses were companies since renamed or bought, and two were virtual offices taken from filings. Filing addresses failed 7 of 29 across checks 2 and 3, so they were moved out of the default map. Sources other than filings scored 31 of 34 in check 3. That is still short of this project's limit of 5% errors per batch, and the rules changed after check 3 without a new sample.

## Momentum

A 0 to 100 score from five parts: recency of the last raise, amount in 24 months, growth over the 24 months before, awards, and named investors. The weights can be changed on the page. It was tested at four past year-ends using only facts dated before each one. Of the 100 top-scored startups, 32 to 40 raised again within two years, against 11% to 18% overall. Sorting by the most recent raise did as well. The score is for browsing. It is not a forecast or advice.

## Checks on collected data

A separate AI agent, which had not collected the data, compared random rows with their sources. A batch over 5% wrong is rejected.

| Batch | Checked | Wrong |
|---|---|---|
| Rounds: Austin, Dallas, Houston, other metros | 100 | 3 |
| Exits | 25 | 1 |
| State awards | 15 | 0 |
| Texas investors | all 104 | 5, after a sample failed the limit |
| Other investors | 51 | 2 |

Wrong rows were fixed.

## Limits

- An AI did the reading, labelling and checking. Every fact links to its source so a person can check it.
- News rounds do not refresh on their own. The weekly job updates the federal files and portfolio pages.
- Form D can be late, missing or badly filled in, and a filing address may be a lawyer's office.
- Status "No exit found" means what it says. It does not mean the company is still running.
- Nothing here shows cause, and nothing is investment advice.
