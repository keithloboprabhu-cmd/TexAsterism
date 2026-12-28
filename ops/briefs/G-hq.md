# Stream G: headquarters from companies' own websites

Folder `/home/user/ast-hq`, branch `stream/hq`. Read ops/briefs/RULES.md first.

About 6,850 companies in the database have a website but no source that states where they are based: roughly
5,360 are not tracked for that reason alone, and 1,490 are "unconfirmed" because only a Texas program implies
Texas. Read their own sites and record the headquarters each one states.

## Build
`pipeline/wildcatter/hq_web.py`, modelled on `places_web.py` (same `Fetcher`, which enforces robots.txt and the
deny list; at most four pages a host, two seconds apart; home, contact, about, and imprint or footer). Output
`data/extracts/hq_web.parquet`: domain, city, state, country, basis, quote (at most 160 characters, never a
person's name, email or phone), page_url, retrieved_at. One row per domain, in or out of Texas.

Accept, strongest first, and store which one it was in `basis`:
1. A sentence that says so: "headquartered in", "based in", "Austin-based", "our headquarters".
2. Structured data: schema.org Organization or LocalBusiness address.
3. Exactly one city and state in the contact block or footer across the pages read.
If addresses in more than one state appear and nothing names the headquarters, record nothing: ambiguous is
unknown. A Texas *office*, *team* or *customer* is not a headquarters. A sentence about a parent, a partner, an
investor or a client is not about the company. A terms-of-service governing-law clause is not a location.
Skip parked, for-sale and redirected domains (the final host must match the company's own domain), and sites whose
title and text never mention the company's name.

Street addresses are not needed here; keep city and state only.

## Use it
Load it as a new source family, `company_site`, so that `resolve.py` and `startup.evaluate` treat a Texas city
as one source placing the company in Texas, and a non-Texas headquarters as a location outside Texas. A
company_site location alone gives LIKELY at most; it becomes VERIFIED only with a second, different family. It is
not a venture signal: a company still needs one of the existing signals to be tracked. Where the site
contradicts an existing source, keep the existing rule for conflicts and log it. Never look at
`data/labels/heldout_*.csv`: those lists test coverage and must not guide this work.

## Prove it
- Unit tests on small made-up pages for each accept rule and each trap above.
- Run it. Report: sites tried, read, refused by robots.txt, dead, ambiguous, Texas, elsewhere.
- Write `ops/hq/sample.csv`: 120 random rows (60 Texas, 60 elsewhere, seed 7) with page_url and quote, for an
  independent checker. You do not check it yourself.
- Rebuild (`build-db`) and report tracked, unconfirmed and excluded before and after, and how many unconfirmed
  companies turned out to be based elsewhere. Do not commit `site/data`; commit the code, the extract and tests.
