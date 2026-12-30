# Corrections

What was wrong in the money data, what was changed, and what each change did to the totals. Written by the data-correctness stream on 2026-12-29. Every figure here can be re-measured with `PYTHONPATH=pipeline python3 ops/truth/facts.py --compare` after a build; the full table is in `ops/truth/facts.md`.

## December 30, 2026: what four critics and a second reading found

- **Held twice.** 14 startups stood under two or three names: Liquibase (Datical), KERV.ai, GoCo, KLOwen Orthodontics, Max.Live, Rosy Wellness, Nexus.gg (Chrono), Alto, Spot, Codenotary (vChain), Rheom Materials (Bucha Bio), EnergyX, Service Fusion (FSM Technologies) and Otto (TeleVet). Money counted twice between them, such as KLOwen's $25.5M and Alto's $13M, is counted once.
- **Not in Texas.** EnergyX gives San Juan, Puerto Rico as its headquarters, Hypori gives Reston, Virginia, and Yalo is based in San Francisco. All three left the totals, as did Adapt.com of San Francisco. LocateAI is Unconfirmed: its filing says Austin and a listing says San Francisco.
- **Not equity.** Caris's $150M of 2018 was senior secured debt and convertible notes.
- **Not a startup.** Standel Auto Holdings runs repair shops. Fannin Innovation Studio is an investment firm.
- **One round, not two.** Pattern Bioscience's news of February 2020 and its filing of June 2020. Scoot's $8.4M of December 2022 and the $12M Series A it announced in February 2023.
- **Moved.** Green Dot gives Provo, Utah as its headquarters, and Mountain Health Technologies' newest filing gives Minneapolis. 18 cities had been settled by the day a page was read; they now follow the evidence.
- **Incomplete.** Bedrock Energy's $12M Series A was missing and its $24M had the day of a roundup. Rakiya's seed is $2.65M, not $625K.
- **Outcomes.** 55 startups shown as active had been sold, listed or closed.
- **Dates, founding years and industries** were wrong in ways that touched many pages; see decisions 190 to 197.

Tracked startups went from 3,469 to 3,441 and equity since 2015 from $55.8B to $55.6B.

## December 30, 2026: money raised before a company came to Texas

353 rounds of tracked startups were raised while the company was based elsewhere. Most rest on the address in the company's own Form D, with no record of it in Texas until later. They keep their place on the company's page and carry the label "raised outside Texas". Tracked equity since 2015 went from $56.4B to $55.8B. A raise filed from a lawyer's office by a company already on record in Texas still counts.

## December 30, 2026: rounds, names and outcomes that were missing

91 rounds were added, 71 startups got a name or an outcome they lacked, and 196 pairs of records that were one company were joined. The three sweeps that found the rounds failed their first check (6.0%, 8.8% and 22.6% wrong) and were read again in full before anything was added. With both changes, tracked startups went from 3,454 to 3,469 and equity since 2015 from $53.4B to $55.8B.

## December 30, 2026: records that joined two companies

52 startup records held facts of more than one company, or facts nothing tied to it. They were split. Tracked startups went from 3,438 to 3,454, because Texas companies hidden inside another record now have their own, and equity since 2015 from $53.2B to $53.4B. Some pages lost investors or an exit that belonged to a namesake: Sana Benefits, Spire and Profit are no longer shown as exited.

## December 30, 2026: startups that had left Texas were still counted

57 startups whose headquarters had moved out of Texas stood in the headline count. Each was read again. 35 have a page that places them elsewhere and are now labelled Left Texas. 18 rest on a filing address alone, or on pages that disagree, and are Unconfirmed. Three are still in Texas and one was never here. Tracked startups went from 3,452 to 3,398 and equity since 2015 from $54.1B to $53.6B. One finding, on defense award winners, no longer passed its tests and was withdrawn.

## The headline

| | Before | After |
|---|---|---|
| Total tracked equity, dated 2015 or later (the site's headline) | $62,120,798,902 | $56,929,907,978 |
| Total tracked equity, every dated round | $65,375,366,585 | $60,180,255,276 |
| Announced money whose kind no source states, kept apart from equity | counted as equity | $2,697,360,000 in 99 rounds |
| Announced as equity and debt together with no split, kept apart from equity | $3,040,245,000 | $2,430,900,000 |
| Tracked startups | 2,966 | 2,964 |

"Tracked" means the startups this project has found and placed in Texas with a Verified or Likely label. It is not every Texas startup.

The headline fell by $5.19B. Nothing was estimated. Where a source does not say what a sum was, the sum is kept, shown, and counted apart.

**The build on the site** also carries research that was checked after these corrections (investor portfolios, programs, 2025 and 2026 funding news, headquarters from company sites), one more filing rule (an amendment belongs to the offering whose first sale it states) and new sources for 49 Austin rounds. On 29 December, before 207 young startups were added, it showed 3,329 tracked startups, $58,912,417,825 of equity since 2015, and $3,059,510,000 in 110 rounds whose kind no source states. The table above isolates what the corrections alone did.

## Where the $5.19B went

Measured one step at a time, each on a full build.

| Cause | Change to the headline |
|---|---|
| A Form D filing and a news report of the same raise were counted as two rounds | −$1,447.5M |
| Decisions made by reading sources, one notice filed twice, and rows whose amount was not equity raised (debt, a secondary sale, equity and debt in one figure) | −$818.3M |
| No source says the money was equity | −$3,373.6M |
| Re-reading restored CesiumAstro's equity ($630M of a $730M round) | +$630.0M |
| One company held under two records, its round counted under both (Firehawk, Avid) | −$66.5M |
| Two rounds whose pages nobody could read no longer count as equity (Atmosphere $65M, Wander $50M) | −$115.0M |
| **Total** | **−$5,190.9M** |

Of the $5.19B, $2,697,360,000 is still in the data as money whose kind is not stated. The rest was counted twice or was never equity raised by the company. `ops/truth/equity-changes.csv` lists all 208 startups whose equity total changed, with before and after.

Four startups went up, by $285.3M together: Homeward ($136.5M), Cart.com ($136.8M), Graylog ($9.0M) and Sinclair Digital Services ($3.0M). Each had an announcement of equity and debt in one figure, which is not counted, and an equity Form D for the same raise, which now supplies the equity part.

## Rules that changed

The rules are in the docstring of `pipeline/wildcatter/rounds.py`; each has a test in `pipeline/tests/test_rules.py`.

1. **A Form D offering is a period.** It runs from the first sale to the latest filing. An announcement inside that period, or within 45 days either side, is the same raise, unless it is for more than 1.25 times what the filing offered. News usually reports an early state of an offering and later amendments raise the total, so the old test (within 120 days of the first sale and within 1.25 times) missed most of them. Two narrower rules cover news after the last filing: within 120 days with amounts within 1.25 times, or within a year when the news reports the exact total the filing said was being offered.
2. **One notice filed twice counts once.** Two filings by one company with the same first-sale date, total sold, total offered and number of investors are one notice (11 cases, among them GlycosBio, Exos, Zenneck and TXSE Group).
3. **A filing that ticks no security type is never equity.** When it matches a news report of the same raise it is listed as a source of that round and adds nothing.
4. **Equity and debt in one figure.** Not counted as equity. When an equity Form D is matched to the same round, its total sold is the equity amount.
5. **Decisions.** Where no rule can decide, `data/curated/round_decisions.csv` records what a person found in the sources: same money, part of the same money, or different money, with the reason. The build stops if a decision names a record that is not in the data.
6. **Equity only on evidence.** A round is equity only if a source says equity or venture, states a priced stage (seed, Series A and so on), or an equity Form D is matched to it. Otherwise it is "kind not stated": it keeps its amount and is counted apart in the build, the export (`unstated` on each company in `core.json`), momentum and coverage. The kind is never taken from the size of the amount or the name of an investor.
7. **Secondary sales.** Money paid to existing holders for their shares is not raised by the company. See below.
8. **Undated reports.** A year list or quarterly report often repeats a round with no date. An undated announcement is now the same round as a dated round of the same company when the amounts agree within 1% and any year in its notes is within a year of that round. 33 rounds were listed twice this way ($412M, Gradalis's $43.9M among them). None of that was in a dated total, because undated rounds never are; the total of everything in the database, dated or not, fell by it.
9. **Rows that are not rounds.** A row marked `contract` (Hypergiant's Air Force contract) or `withdrawn` stays in its file with the reason and is never loaded.
10. **Stage buckets.** A stage that names two stages ("pre-seed and seed") is not put in either bucket.

## The pairs the brief named

`ops/truth/round-pairs.csv` lists every pair with its decision, what decided it and the reason: 162 rows.

- **The 31 pairs** (a Form D and an announced round, same company, within a year, within 1.25 times; $384.6M at the smaller amount of each pair). 27 are the same money ($328.3M was counted twice) and 4 are different money ($56.3M was rightly counted). 23 were decided by the rules above and 8 by reading: Fluxworks, Prana Thoracic, Qualia Oto and BirdDog Adventures are the same raise; Dosh, SeatSmart, and the second offerings of Stryve Foods and Pattern Bioscience are different.
- **4 more pairs** of the same shape had a Form D with no security type (CyberFortress, Perk.com, ANSpect, Entvantage). No dollars were counted twice, because such filings are never counted; each is now one round with two sources.
- **33 undated reports** were joined to the dated round they repeat (rule 8 above).
- **69 further pairs** were joined by the new rules that the old rule had kept apart because the amounts differed by more than 1.25 times (for example Jasper.ai, Recode Therapeutics, Quaise Energy, Renibus, Dura Software). Each was read against its amendment history.
- **Union.** One seed round. The September 2025 Dallas Venture Deals newsletter says Union "expanded its Seed round to $51.3M with the addition of Nadrah Trading Co."; the May issue reported the same round at $50M. Counted once, at $51.3M. It was $101.3M.
- **Others decided by reading**: OxeFit (May 2022 $7.5M and July 2022 $4.4M are two raises, the source says so), Renovo Concepts, CognitiveScale, Data Gumbo, Vyze and Illumitex (an earlier close inside a later total), Highline (two reports of one round).
- **Not decided, left as they were**: TrueLeap (a $4.13M filing in September 2025 and a "$3.3 million" seed "closed in January" 2026), Astromech (two filings and a $20M announcement that match none of them), and 98 pairs of filings by one company with the same total sold within a year and different first-sale dates ($59.7M at one of each pair; Kettle & Fire, Command Zero and others). A company that raises the same sum twice looks the same as a notice filed again. No page I could read settles them.

## Stage labels

20 rounds had a stated stage far outside the usual size for that stage. All 20 were checked against their sources.

| Round | What the source says | Result |
|---|---|---|
| Mavria, $130M "pre-seed" | "$130 million ... pre-seed and seed rounds" | Two rounds reported as one figure. Amount kept; no longer shown as pre-seed |
| Warhound, $200M seed | "$200M Seed at a reported $1.2B valuation" | As stated. Kept |
| Base Power, $1B Series C | title: "Raises $1B Series C" | Kept |
| Apptronik, $520M | "Series A-X extension" | Kept |
| Principal Mineral, $280M Series A | Series A | Kept |
| Recode Therapeutics, $259.8M Series B | two Series B reports ($80M, then $120M more); the Form D total is larger | One round at the Form D total |
| StackPath, $150M Series A | "$150 million Series A round from private equity firm ABRY Partners" | Kept |
| Hertha Metals, $133.65M Series A | Series A, including $65M of equity from the Pentagon | Kept |
| Jasper.ai, $125M Series A | page refuses our fetcher | Not re-read; joined with its Form D ($140.6M) |
| Brinqa, $110M Series A | Series A | Kept |
| Union, $51.3M seed | "Seed round" | Kept (see above) |
| Circuit, $30M "angel round" | page answers 403 | Not re-read; kind not stated |
| Atmosphere, $65M Series D; Wander, $50M Series B | neither page can be read; the stage came from the page address | No stage or kind recorded now |
| Zcash Open Development Lab, $25M seed | "$25M+ in a Seed" | Kept |
| Persona AI, $10M pre-seed | "more than $10 million in pre-seed" | Kept |
| Tenfold $7.5M, Data Gumbo $4M, Saranas $2.8M, Ikonopedia $2M, all Series C | each source says Series C | Kept |
| TabbedOut, Series C extension | page refuses our fetcher | Not re-read |
| Intelligent Implants, $1M "mezzanine" | "$1 million Mezzanine round" | Kept as cited |

## Money that was not equity raised

Rows corrected in place after reading the source. Rows are never deleted; each note says what the row was.

| Row | Was | Now | What the source says |
|---|---|---|---|
| CesiumAstro, Nov 2026 | $730M, kind not stated, dated November 6 | $630M equity, Series D, dated November 5 | Payload: "a $100M debt facility ... in addition to $630M in equity financing". Via Satellite reports $730M of Series D plus $100M of debt. The two disagree; the figure both support is recorded |
| Elevate Brands, Jul 2021 | $250M | equity and debt, no split | "the Series B round that raised $250 million in debt and equity funding" |
| Fervo Energy, Jun 2025 | $205.6M, month only | equity and debt, dated June 11 | $100M project preferred equity, $60M added to a loan, $45.6M bridge debt (TechCrunch) |
| Yendo, Feb 2026 | $200M, month only | debt, dated February 25 | "a USD 200 million warehouse facility from i80 Group" (The Paypers) |
| Axiom Space, Jun 2026 | $175M, dated June 1 | kind not stated, dated June 4 | "tacked on an additional $175 million to a previously announced capital raise". No page names an instrument for the addition. I first recorded it as equity and debt from the February release; the independent check caught that |
| Hedera Hashgraph, 2018 | $124M round | no amount | "Hedera has raised $124 million in funding" since its launch in 2017: a total to date, not a round. The row stays, with no amount, as a report that the company raised money |
| Agora Data, Aug 2023 | $160M | debt | "secured $160M private term financing" |
| Car Capital, Jan 2022 | $156M equity and debt | $6.12M equity | $150M was a credit facility, already held as its own debt row |
| Hypergiant, Jul 2023 | $61M round | not a round | "The U.S. Airforce awarded Hypergiant a three-year contract with a potential value of $61 million" |
| Enseo, Jun 2021 | $55M | debt | the investment "comes in the form of a floating rate" instrument |
| M-Files, 2016 | $36M, kind not stated | equity | reported from the PwC MoneyTree count of venture capital investments. Undated, so in no dated total |

The CesiumAstro debt facility and the debt parts of other split rounds are not added as debt rows: adding rounds belongs to the collecting stream.

## Secondary sales

In a secondary sale existing holders sell their shares, so the company does not raise that money. The notes and the readable source pages of all curated rounds were searched for "secondary", "tender", "buyout of existing", "liquidity", "cash out" and "recapitalization" (556 pages read; 289 of the 845 sources refuse our fetcher and were not searched).

| Row | Was | Now | What the source says |
|---|---|---|---|
| VoltaGrid, May 2026 | $1,000M equity | $775M equity; $225M secondary recorded, not counted | "$1 billion in two forms": a $775M primary raise and a $225M purchase from existing investors |
| Everlywell, Jan 2021 | $75M | no amount; $75M secondary recorded, not counted | the funds go "toward providing its current investors with liquidity" |
| Firefly Aerospace, May 2021 | $75M Series A | unchanged; $100M secondary recorded, not counted | "also gained $100 million in secondary funding". It was never in the amount |
| Arrive Logistics, Apr 2021 | $300M, kind not stated | equity; amount kept, flagged, not counted as equity raised | "this latest funding comes in the form of equity" and "through primary and secondary equity". The split is not stated |
| defi Solutions, 2018 | $55M Series C equity | amount kept, flagged, not counted as equity | "an investment of primary and secondary capital from Bain Capital Ventures". The split is not stated. Undated, so in no dated total |

A flagged round with no stated split is kept out of the equity total because the part the company raised is unknown. If an equity Form D is matched to such a round, the filing's total is used, since a Form D reports what the company itself sold.

Looked at and left alone: Invicti Security ($625M; "Summit will hold a majority stake") and Aspen Power Partners ($350M; Carlyle "has taken a majority stake ... Aspen said the funding will support its ... growth"). Neither source says any of the money went to existing holders. Invicti is kind not stated; Aspen is recorded as equity and has no date, so it is in no dated total.

## Money whose kind no source states

Before this work the set was 205 announced rounds of tracked startups worth $8,290.2M ($7,935.4M of it at startups in the headline): no curated row said equity, debt or mixed, and no equity Form D backed them. All were counted as equity.

The largest were re-read through `tools/fetch_page.py` until more than 80% of the dollars were settled: 61 rounds worth $6,928.2M. Three could not be supported and left the set (below), so the record holds 58.

| What the page says | Rounds | Amount as first recorded |
|---|---|---|
| Equity (says equity or venture, or states a priced stage) | 29 | $2,860.0M |
| Equity and debt, split stated (CesiumAstro: $630M equity, $100M debt) | 1 | $730.0M |
| Equity and debt in one figure | 2 | $455.6M |
| Equity, part of it bought from existing holders, split not stated (Arrive Logistics) | 1 | $300.0M |
| Debt | 3 | $415.0M |
| Not a raise (a secondary sale, a customer contract) | 2 | $136.0M |
| No instrument named: kind not stated | 20 | $1,792.6M |
| Not one round: a total to date (Hedera); amount removed | 1 | $124.0M |
| Page could not be read (Atmosphere on Axios, Wander on FinSMEs) | 2 | $115.0M |

Settled: $6,813.2M of $8,290.2M, which is 82.2% (82.8% of the $7,935.4M at headline startups). The 144 rounds not re-read are all $26M or smaller. The largest still not stated are Invicti Security ($625M), Axiom Space ($175M), Restore Hyper Wellness ($140M), Island ($100M), BorrowersFirst ($100M) and Disco ($83M and $60M).

### The independent check

A checker who had not seen the pages sampled 50 of the re-read rows and found 4 of 49 checkable rows wrong (8.2%; the limit is 5%), so the batch was rejected. The four: Arrive Logistics (the page does say equity; I had written "not stated"), Axiom Space's June addition (I had inferred "mixed" from a release about February), Hedera ($124M is a total to date), and CesiumAstro (closed Thursday November 5; recorded as November 6).

The whole set was then re-checked on four points: the page read is about this round; the amount is this round and not a total; the date is the day the page gives; the kind is in the page's words. Beyond the four:

- Fervo Energy, Base Power ($200M) and Yendo were dated month only from a list while the page read gives the day. Each row now cites the page read and its day (June 11, April 9, February 25).
- Atmosphere ($65M) and Wander ($50M) came from a search result title and the page address; neither page can be read by our fetcher. They no longer record a stage or a kind and are counted apart from equity.
- Every quote was checked by program to be word for word on the cached page, and each curated row's notes now hold the page's words.

`ops/truth/kind_reread.csv` lists the 58 rounds as recorded now (company, date, amount, kind, page read) and `ops/truth/kind_sample.csv` is 50 of them drawn at random (seed 12), leaving out the rows the first check ruled on. Neither holds the evidence; that is in `ops/truth/kind_evidence.csv`, so the next checker can judge blind.

## Dates and sources

- **VRGL** (dfw.csv). The strategic round was dated 2025-08-29 from guide.dallasinnovates.com, which now refuses our fetcher. The Dallas Venture Deals newsletter for September 2024 reports the same round with the same investors. The row is now dated 2024-09-01 and cites the newsletter. It joins the Form D whose first sale was 2024-08-27 ($6.0M).
- **Stellus Rx** (dfw.csv). Dated 2026-01-02 from the same guide; the PR Newswire release is dated 8 December 2025. Date and source corrected.
- **Hexivon** (dfw.csv). Date was right; the source now points at the Dallas Innovates article of 15 July 2026.
- The other five rows that rest only on that guide (Lithos, Worlds, Howdy 12.0, Klinic, Verily) are each confirmed by a Form D with the same date.
- All 1,560 round rows were checked for a date later than the page that reports them (the source date, or the date in its address). None found beyond the above.

## One company under two records

| Records | Why they are one | Effect |
|---|---|---|
| Firehawk Defense, Firehawk Aerospace | The article cited for the Firehawk Defense round calls the company "Addison-based Firehawk Aerospace"; the Capital Factory page lists Firehawk Aerospace at firehawkdefense.com | The $60M Series C of September 2025 was counted under both. Now once |
| AVID Group, Avid | A Form D by AVID Group, Inc. of Dallas ($6.5M, first sale 1 October 2025) and a newsletter report that Avid of Dallas raised a $6.5M seed round that month | The $6.5M was counted under both. Now once |
| Urban Mining Co, Noveon Magnetics | The SBIR record for Noveon Magnetics gives the website urbanminingco.com | No money counted twice |

And one record that was two companies. Yendo Inc. of Dallas (credit secured by a car title) was formerly Otto Inc.; its Form D carries the old name, and the build joined it to Otto of Austin (otto.vet, veterinary software). Yendo's $96M of equity and $350M of debt were shown under Otto's name, website and Austin address. They are two records now. `data/curated/company_not_same.csv` lists pairs of records that must never be joined, each with a reason. The 2021 round that a source reports under the name Otto ("Backed by Mark Cuban ... an app that will change car title lending") is recorded under Yendo.

Suspected and not merged, because no page I could read ties the names together: Setpoint (setpoint.io; $43M Series A in December 2022 and $31M Series B in August 2024, shown as Unconfirmed because no source gives its city) and Setpoint Technologies Inc. of Austin (Form D filings of $32.4M in November 2022 and $15.3M in February 2024). Only the second is in the headline, so nothing is counted twice today. Covie and Covie Systems, Pani and Pani Systems, Raven & Lily and Raven Lily, Yotta and Yotta Energy, Image Vision and Image Vision Labs, Ommo and Ommo Technologies look like the same kind of pair; in each only one record holds money.

## Known and not changed

- **Convertible-note filings count as equity.** 413 Form D offerings ($0.86B) tick only the option or convertible box. The existing method counts them as equity. Not changed.
- **Filings with no security type are never counted** (2,661 filings). Some are real equity raises, for example CesiumAstro's $270.5M filing of July 2025. Unknown stays unknown.
- **Equity inside mixed announcements is not counted** unless a Form D supplies it. Where a source states the split (Fervo's $100M of preferred equity in June 2025, and rounds at Kony, OutboundEngine, Outdoorsy, Fetch, Spot, AmplifAI and others), splitting the row into an equity row and a debt row would add roughly $0.5B of real equity. That needs new rows, which this stream may not add.
- **50 round rows were written from a search result title and never from the page** ($2.87B as recorded; all in `austin.csv`, most citing Silicon Hills News, which refuses our fetcher). This stream re-read the ones in its set through other pages. The rest keep whatever the title said and should be re-read from a readable source or lose their stage, as Atmosphere and Wander did.
- **Whether a company belongs in the headline** was not reviewed here. Three that hold large sums and deserve a look: Beneficient ($383.7M), Yesway ($235M) and Apna Time ($192.5M from five Form D filings with a Frisco address; the amounts match an India-based company of that name).
- **Island**, $100M on 1 February 2022 and a $115M Series B on 23 March 2022, are kept as two rounds; the February page says only "this funding", so its kind is not stated.
- **The build is not byte-for-byte repeatable**: two builds from the same inputs give the same totals and different file bytes.

## Doubtful large rounds, settled on 29 December

Headline equity since 2015 went from $59.1B to $54.1B. By reason: rounds raised while based outside Texas, or by companies never based here, about $2.4B; sales by companies already listed on an exchange, $1.3B; companies that raise money and are not startups (property developers, chains built by purchase, a financial issuer), $1.0B; duplicates, $0.25B; amounts not confirmed, $0.15B; shares or tokens given for something other than money, $0.16B. Splitting equity from debt put $0.16B back.

Every round stays on its startup's page under its true label. Each decision, with its page, is in `ops/research/doubts_settled.csv`; eight are marked "not settled". Six filings were opened on SEC.gov itself: that restored Vascular Perfusion Solutions' $147M, first thought to be a slip, and showed that NEXT Renewable Fuels' $75M was shares given for assets.

About 280 smaller rounds had a filing address outside Texas. They were moved on 30 December (see the top of this page), except 45 of companies already on record in Texas.

## Files

- `ops/truth/facts.md`: the facts table on the corrected build, with the code for each line. `ops/truth/facts.py` measures it.
- `ops/truth/round-pairs.csv`: every pair, decision and reason. `ops/truth/round_pairs.py` writes it.
- `ops/truth/kind_reread.csv`, `ops/truth/kind_sample.csv`: the re-read rounds as recorded, without evidence. `ops/truth/kind_evidence.csv`: the page's words for each. `ops/truth/kind_reread.py` writes the first two.
- `ops/truth/equity-changes.csv`: each startup's equity before and after.
- `data/curated/round_decisions.csv`, `data/curated/company_not_same.csv`, `data/curated/company_aliases.csv`: decisions the build reads.
