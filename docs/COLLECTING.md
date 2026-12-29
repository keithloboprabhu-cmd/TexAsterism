# Collecting data for Wildcatter — rules for every collector (human or AI agent)

Read this before adding any record. A batch that breaks these rules is rejected.

## Hard rules
1. **Real, sourced facts only.** Every row carries the public URL it came from (`source_url`) and the
   date you fetched it (`retrieved_at`, UTC `YYYY-MM-DD`). If you did not see it on that page, it does
   not go in the file. Unknown stays empty. Never guess a city, a date, an amount or an investor.
2. **Allowed sources:** government data, investors' own sites, accelerator/university/competition
   pages, company sites, press releases and free news articles.
   **Never** fetch Crunchbase, PitchBook, LinkedIn, Tracxn, CB Insights, Dealroom, ZoomInfo,
   Wellfound/AngelList, bizjournals.com, or anything behind a login, paywall or bot check
   (Cloudflare challenge, CAPTCHA). If a page blocks you, record it in your report and move on. A page our reader is
   refused is closed whatever other tool might open it: no other reader, mirror, cache or archive copy. Search results
   only help you find a page; they are never the source.
3. **Politeness:** fetch through `tools/fetch_page.py` or `wildcatter.fetch.Fetcher` (deny list,
   robots.txt, ≥2 s per host, cache). Do not hand-roll `requests`/`curl` loops against a site.
   Do not change the User-Agent to get round a block. Do not fetch sec.gov at all (needs a
   declared contact email that only the pipeline may supply).
4. **Facts, not text.** Store extracted fields and a link. Descriptions are ≤ 200 characters and
   written in your own words or taken from the organisation's own one-line tagline. Never copy
   article text.
5. **People:** public professional roles only (e.g. "Managing Partner"). No emails, phone numbers,
   home addresses or personal social accounts — anywhere.
6. **Addresses:** city, state and ZIP only. Never a street address.
7. **No logos or images.**
8. Amounts are whole US dollars with no symbols (`12500000`). Dates are ISO (`2023-04-18`); if only
   the month is known use the first of the month and say so in `notes`; if only the year, leave the
   date empty and put the year in `notes`.

## File formats (CSV, UTF-8, header row, RFC-4180 quoting)

### `data/curated/investors/<batch>.csv` — one row per investor (one file per collector batch)
`slug,name,type,hq_city,hq_state,hq_country,website,portfolio_url,stages,sectors,founded_year,description,source_url,retrieved_at,notes`
* `type` ∈ `vc | cvc | angel_group | family_office | accelerator | university_fund | state_fund | growth_pe`
* `stages` and `sectors`: `|`-separated, as the investor describes itself (`pre-seed|seed|series-a`).
* HQ is the investor's own stated headquarters. Out-of-state investors belong here too (with their
  real HQ) once they appear in a Texas round.
* Only add family offices that are publicly active as investors (own site listing investments).

### `data/curated/portfolio/<investor-slug>.csv` — written by a site parser
Columns: `company_name,company_url,hq_city,hq_state,status,description,sector,first_investment_year,source_url,retrieved_at,extraction`
* Produced by `python -m wildcatter.sources.sites <slug>` from a parser module in
  `pipeline/wildcatter/sources/sites/<slug_with_underscores>.py` (see `s3_ventures.py`).
  Writing the parser — not hand-typing rows — is the job: the scheduled refresh re-runs it.
* List the **whole** portfolio the page shows (Texas and non-Texas, active and exited). The pipeline
  decides what is a Texas startup; a missing HQ is fine, a guessed HQ is not.
* `status` ∈ `active | exited | unknown` exactly as the page signals it.
* `extraction` = `scraper` for parser output.
* If names exist only as logo images, use the `alt` text or link slug and say so in the module
  docstring. If the page cannot be parsed at all or robots.txt forbids it, do not fake it: skip the
  investor and report why.

### `data/curated/programs/<program-slug>.csv` — accelerator / incubator / competition / spinout lists
Columns: `company_name,company_url,hq_city,hq_state,cohort,year,description,sector,source_url,retrieved_at,extraction`
Same parser mechanism with `KIND = "program"`. Also add the program to `data/curated/program_index/<batch>.csv`:
`slug,name,type,operator,hq_city,hq_state,website,source_url,retrieved_at,notes` with
`type` ∈ `accelerator | incubator | competition | student_competition | university_spinout_list | state_program | membership`.
Use `student_competition` when entries are student teams, ideas or projects: it never counts as evidence of a startup.

### `data/curated/rounds/<batch>.csv` — announced financings (news / press releases)
`company_name,company_url,hq_city,hq_state,announced_date,amount_usd,amount_kind,stage,investors,lead_investors,source_url,source_name,source_date,retrieved_at,extraction,notes`
* One row per (round, source). `amount_kind` ∈ `equity | debt | grant | contract | mixed | undisclosed`.
* Write `equity` only when the page says equity or venture, or names a priced stage (seed, Series A and so on).
  A page that only says "raised $30M" is `undisclosed`: the amount is kept and counted apart from equity.
  Never decide the kind from the size of the amount or from who invested. `mixed` is equity and debt reported
  as one figure; when the page gives the split, write the equity part as the amount and say so in `notes`.
  `contract` (a customer contract reported as funding) and `withdrawn` (no round behind the row, for example a
  total to date) mark rows kept only so the correction is visible; the pipeline never loads them.
* Read the page before writing a row. A row taken from a search result title or a page address is not supported;
  if the page cannot be read, record no stage and no kind. Quote the words that give the kind in `notes`.
* The amount is this round's, never a total to date ("has raised $124 million" since launch is not a round).
* Money paid to existing holders for their shares is not raised by the company. When the page states the split,
  `amount_usd` is the primary part and `notes` starts with `secondary_usd=<whole dollars>`. When it says only that
  the amount includes a secondary part, keep the amount and start `notes` with `secondary_usd=unknown`.
* `announced_date` is the day the page gives for the round, worked back from the article date when it says
  "Thursday" or "yesterday"; never the date of a later page that lists it. Month only when the page gives a month.
* Rows are never deleted or reordered: a row's position is part of its id. Correct a row in place and say in
  `notes` what it was. If a round's only page turns out to be closed to our reader and no other page states it, the row
  becomes `withdrawn` and holds no date, amount, stage, place, investor or link, only the name and the reason.
* `stage` as the source states it (`seed`, `series-a`, …) or empty. Do not infer from size.
* `investors`, `lead_investors`: `|`-separated names exactly as written by the source.
* `extraction` ∈ `ai_extracted | manual`. `hq_city/hq_state` only if the source states them.

### `data/curated/round_decisions.csv` — which records are the same money
`company,a,b,verdict,reason,source_url,decided_on`
Used only where the matching rules in `pipeline/wildcatter/rounds.py` cannot decide and a person has read the
sources. `a` and `b` name two records of one company: a Form D as `formd:<accession number>`, an announced round
as `news:<announced date or nd>:<amount in whole dollars or empty>`. `verdict` ∈ `same` (one round),
`part_of` (`a` is inside `b`: one round, `a`'s amount ignored), `different` (never joined). `reason` quotes or
paraphrases the page that settles it. The build stops if a row names a record that is not in the data.

### `data/curated/exits/<batch>.csv`
`company_name,company_url,hq_city,hq_state,exit_type,exit_date,acquirer,price_usd,source_url,source_name,retrieved_at,extraction,notes`
`exit_type` ∈ `acquired | ipo | spac | direct_listing | shutdown | moved_out`.

### `data/curated/state/<batch>.csv` — state and local grants / incentives to companies
`recipient_name,recipient_url,hq_city,hq_state,program,award_date,amount_usd,purpose,source_url,source_name,retrieved_at,extraction,notes`

## Working alongside other collectors
Several collectors run at once in the same checkout. Touch only: your own batch files, your own
parser modules, and the CSVs they write. Never run `git` (the coordinator commits). Never edit
shared code (`fetch.py`, the runner, the validator) — report what you need instead.

## Report back
End with: files written, row counts, sources that blocked you (URL + reason), anything you were
unsure about, and 5 rows you would like a verifier to double-check.
Validate before you finish: `python tools/validate_curated.py` must pass for your files.

## Held-out lists: never collect these

Coverage is tested against outside lists that must never be used for collection, **from any source that reports the
same cohort or ranking**, not only the URL in `data/labels/heldout_*.csv`:

- MassChallenge Texas, Austin, 2019 cohort (including finalist and winner news)
- Deloitte Technology Fast 500, any year
- The Tech Tribune, Best Tech Startups in Houston, any year
- Opportunity Austin A-LIST Awards, any year

`tools/validate_curated.py` fails if a program file holds a cohort listed in `HELD_OUT`.
