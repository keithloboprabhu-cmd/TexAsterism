# TexAsterism — specification

TexAsterism is a public, static dashboard of the Texas startup ecosystem built only from public
sources. It answers: who is building what and where; who funds Texas startups, from where and at
what stage; how money moves between investors, metros, industries and companies; what is growing,
cooling or overlooked; and how Texas metros compare.

This file holds the definitions the pipeline tests against. Reasons for each choice are in
`DECISIONS.md`; how the numbers are produced is in `METHODOLOGY.md`.

## 1. Definitions (each one is a rule in code, with a test)

### 1.1 Tracked startup
A record is a **tracked startup** when all of T1–T4 hold. Code: `pipeline/wildcatter/startup.py`.

| # | Rule | Test |
|---|------|------|
| T1 Texas HQ | At least one source places the company's headquarters or principal place of business in Texas at some time from 2015 on. | `hq_state == 'TX'` on ≥1 location observation dated ≥ 2015-01-01 (or undated from a currently published page). |
| T2 Age | Founded, incorporated or first seen in any source in 2000 or later, **and** its first venture signal came within 15 years of that year. | `first_year >= 2000 and first_signal_year - first_year <= 15`. Unknown founding year uses the earliest dated source record. |
| T3 Independent operating company | Not a fund, SPV, real-estate or drilling vehicle, bank, non-profit, university, government body, or a subsidiary at first signal. | Name patterns and source codes in `startup.EXCLUSION_RULES`; Form D industry group not in the excluded list; no `pooled investment fund` flag. |
| T4 Venture or growth signal | At least one of: (a) equity Form D raise ≥ $250k; (b) listed in a tracked investor's public portfolio; (c) member of a tracked accelerator, incubator or competition cohort; (d) SBIR/STTR award; (e) state innovation award (CPRIT product development, TSIF, Texas Space Commission, ETF); (f) announced priced round in news or a press release; (g) on a university spinout list. | `len(signals) >= 1`, each signal typed and sourced. |

Excluded on purpose: ordinary small businesses with no T4 signal, real-estate vehicles, funds,
oil-and-gas drilling programs, restaurants and franchises, law and medical practices, developers of
property (data centers included) or of a single storage, pipeline or power project, groups a private equity
owner builds by buying existing local businesses or operators, companies that raise money under a bank or
trust charter to finance their own holdings (named in `data/curated/exclusions.csv`), and companies
older than the age rule (long-running SBIR contractors are kept in the database as
`research_contractor` but are not counted as startups).

**Lifecycle status** (one per company, dated, sourced): `active`, `acquired`, `public`,
`shut_down`, `moved_out` (HQ left Texas), plus the flag `moved_in` (HQ arrived from elsewhere).
Status changes only on a sourced fact. No source ⇒ `active (not re-verified)` is displayed as
"status unknown since <last source date>".

### 1.2 Tracked investor
An organisation that has made, or publicly offers to make, equity investments in startups, with at
least one sourced link to a tracked startup **or** a Texas HQ. Types: `vc`, `cvc`,
`angel_group`, `family_office` (only when publicly active: it publishes its investments),
`accelerator` (takes equity or gives investment), `university_fund`, `state_fund`, `growth_pe`.

* **Texas-based**: the investor's own stated HQ is in Texas.
* **Out-of-state with Texas deals**: HQ elsewhere and ≥1 sourced participation in a tracked
  startup's round, or the startup appears in its public portfolio.
* Investor **region** (for flows): Texas metro, or one of Bay Area, Other California, New York,
  Boston, Other Northeast, Mid-Atlantic/DC, Southeast, Midwest, Mountain West, Pacific Northwest,
  Southwest (non-TX), International, Unknown.

### 1.3 Money types (never added together)
`equity` (priced or convertible venture financing), `debt`, `grant` (SBIR/STTR, CPRIT, state
awards, NSF/NIH), `contract` (federal procurement), `fund` (an investor raising its own fund),
`acquisition` (exit price). Every amount carries its type. Headline "capital raised" is equity only.

### 1.4 Round, participation and the no-split rule
A **round** is one financing event of one company. A **participation** links an investor to a
round (or, when the round is unknown, to the company: a "portfolio link"). Individual cheque sizes
are almost never public, so:

* a round's amount is stored once, on the round;
* an investor is credited with *participating in* N rounds totalling $X **of round size** — always
  labelled "total size of rounds joined", never "invested";
* no even split, no full-credit sum presented as capital deployed.

### 1.5 Form D reconciliation
Form D is used for raises, never for investor links. A Form D filing and an announced round for the
same company are the **same money** when filing date and announcement date are within 120 days and
the amounts are compatible (Form D amount sold ≤ 1.25 × announced amount, or either is missing).
They merge into one round; the displayed amount is the announced amount when present, otherwise
Form D "total amount sold"; both values and both sources stay on the record. Amendments (D/A) to
the same offering update that round instead of creating a new one. A filing of $100M or more sold in full to one or two buyers
is treated as a standby equity line: listed, not counted.

### 1.6 Location and privacy
* The map shows an organisation at its real street address when a public source gives one that reads as a
  business address: the organisation's own website, a SEC Form ADV filing, or a cited page.
  Addresses are geocoded with the U.S. Census Bureau batch geocoder (`pipeline/wildcatter/places.py`).
* **Home addresses are never stored or shown.** Dropped: apartment, lot and P.O. box lines; `#` or `Unit` lines
  without a suite; lines with no suite, floor or commercial word unless three or more separate organisations use the
  building; anything Form ADV flags as a private residence. Website addresses without a suite are dropped when the
  street is a residential type (Drive, Lane, Court and the like), except for investment firms.
* A Form D or SBIR address is never shown as current. It appears only in the "Filed addresses" layer (off by
  default) as where the organisation filed from.
* An address is used only if it agrees with the recorded city or lies within 30 km of it, and never for a company
  that has moved out of Texas.
* Everyone else sits at a ZIP-area or city centre with a small fixed jitter, drawn hollow when zoomed in.
* A filing address is not accepted as HQ on its own for the VERIFIED label (see 1.8).
* People: public professional roles only. No emails, phones, home addresses.

### 1.7 Metros
Census CBSAs (July 2023 delineation) grouped as: Austin, Dallas–Fort Worth, Houston, San Antonio,
El Paso, Rio Grande Valley (McAllen + Brownsville–Harlingen), College Station–Bryan, Lubbock, Waco,
Midland–Odessa, Corpus Christi, Killeen–Temple, Tyler–Longview, Amarillo, Beaumont–Port Arthur,
Laredo, Abilene, and Rest of Texas. Population: Census Vintage 2024 county estimates.

### 1.8 Confidence labels
Assigned per company by `startup.label()`; every individual fact also carries its own 0–1 confidence.

* **VERIFIED** — Texas HQ supported by ≥2 independent source families (e.g. federal award record +
  investor page; Form D + company-stated location) **and** ≥1 T4 signal from a primary source.
* **LIKELY** — passes T1–T4 on one source family, with no conflicting evidence.
* **UNCONFIRMED** — a T-rule is inferred or conflicted (e.g. HQ only implied, industry code
  ambiguous, entity match below the auto-accept threshold). Shown only when the confidence filter
  asks for it; **excluded from every headline total**.

  A Form D as the only evidence is not enough when the filing's industry group is vague, the company reports large revenue,
  or the name could be a holding vehicle. Clinics, homebuilders, breweries, numbered series and chains of sister entities
  known only from Form D are left out altogether.

  `company_site` is where a company says it is based on its own website (`hq_web.py`). It places a company; it is never a T4 signal.

Source families: `sec`, `federal_awards`, `state`, `investor_page`, `program_page`, `news`,
`company_site`, `university`, `patent`.

### 1.9 Industry taxonomy (multi-label)
`ai-software`, `semiconductors`, `defense`, `space`, `energy-climate`, `health-bio`, `fintech`,
`edtech`, `robotics-manufacturing`, `mobility`, `consumer-cpg`, `proptech`, `agtech`,
`cybersecurity`, `other`. A company may carry several tags; the first is its primary. Classifier:
`pipeline/wildcatter/classify.py` (rules over descriptions, award abstracts, agency, Form D
industry group, investor-stated sector), evaluated on a labelled sample.

## 2. Data model
DuckDB, three schemas. Every row in `clean` and `analytics` carries `source`, `source_url`,
`source_date`, `retrieved_at`, `confidence`.

* **raw** — one table per source, as downloaded (Texas slice committed as parquet in `data/extracts`).
* **clean** — `mention` (one organisation as one source sees it), `location_obs`, `event`
  (raise, announced round, grant, contract, patent, program, exit, fund raise), `link`
  (investor ↔ company as a source states it), `person_role`.
* **analytics** — resolved entities and reconciled facts: `company`, `company_evidence` (which
  mentions were merged and why), `investor`, `fund`, `round`, `participation`, `grant`, `contract`,
  `patent`, `person`, `location` (dated), `program`, `program_membership`, `exit`, `conflict`
  (all competing values for an attribute, the one shown, and the rule that chose it), `coverage_*`.

Entity resolution: blocking on normalised name, domain, identifier (UEI/DUNS/CIK); scoring on name
similarity, domain, ZIP/city, people, identifiers; evidence stored per merged pair; evaluated on
≥500 labelled pairs with precision/recall published and AI labelling disclosed.

Not built yet, though the schema allows for them: patents, procurement contracts and people (see `notes/BACKLOG.md`).

## 3. Product
Static site (`site/`), no server. Views: Night Sky (home), Map, Capital Flow, Investors, Startups,
Network, Industries, Metro Face-off, Momentum, The Pulse, Stories, Coverage, About/Methodology.
Shared filters (time, metro, industry, stage, investor, confidence) live in the URL. Every number
opens its records and sources. Global search, CSV export, embeddable chart mode, corrections via
GitHub Issues. Dark and light themes, phone-usable, keyboard navigable, reduced-motion aware, table
alternative for every chart. A view is published only when coverage supports it; otherwise it shows
what is missing and why.

Language rules: never "all" — say "tracked". No causal claims. No investment advice. No logos.

## 4. Quality gates
* Unit tests for every definition above, the classifier, reconciliation and the no-split rule.
* Collector batches: an independent verifier samples each batch; >5% wrong ⇒ batch rejected.
* Held-out lists never used for collection measure the hit rate; every miss is investigated.
* Completeness estimate from source overlap (capture–recapture), with assumptions stated.
* Momentum score is backtested point-in-time against baselines and published even if weak.
* CI: tests + data validation on every push; scheduled refresh.
