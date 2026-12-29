# Insights: what the engine writes and what the page may do with it

Written by `pipeline/wildcatter/insights.py`, a pipeline step that runs after `export`
(`PYTHONPATH=pipeline python3 -m wildcatter insights`, and inside `build-db`). No network, no model, about 15 seconds.

| File | What it is |
|---|---|
| `site/data/insights.json` | Everything below. About 670 KB (160 KB gzipped). Load it when the reader opens insights, not on first load. |
| `site/data/insights_records.json` | Names, dates, amounts and source links for every record an insight points at. Load it when a reader opens a finding's records. |
| `ops/insights/rejected.csv` | Every candidate that did not ship, with the gate that stopped it. |
| `ops/insights/shuffle.md` | The shuffle test (`python3 -m wildcatter insights-shuffle`). Slow, so it is not part of `build-db`. |

The output has no clock time in it: the same database gives the same files.

## Rules for the page

1. Show `headline` and `finding` word for word. Both are templates filled with computed values. Do not rewrite, shorten or join them. The headline is the short form (90 characters at most); the finding states every condition, and must be one step away wherever a headline is shown.
2. When `label` is `"Single fact"`, show that label next to the sentence. A single fact lists records; it was not tested as a comparison.
3. Show the alternatives. `alternatives` holds keys; the sentences are in the top-level `alternatives` map. They are chosen by rule from that fixed list.
4. "Every number opens its records": `sides.a.rows`, `sides.b.rows` and each list in `sides.also` are the records behind each number, and `records` lists the same ids by type. The build stops if a sentence states a count that these lists do not reproduce (see "Counts in sentences").
5. Publish the counts (`counts.tried`, `counts.shipped`, `counts.rejected`) wherever insights are shown.
6. `benchmarks` are descriptions, not findings. Do not present a benchmark row as an insight.
7. Never add a cause, a forecast or advice around a finding.
8. Order findings by `rank` (1 first). `insights` is already in that order.
9. Explain specialist words with the finding's own `terms`, word for word.

## Top level of `insights.json`

| Key | Meaning |
|---|---|
| `method_version` | Version of the rules below. Changes when a gate or a definition changes. 1.1 is the first after an independent check: fund managers by shared signers, records on primary money, lists that say what they leave out. 2.0 adds headlines, terms and rank, eight families of questions that follow records forward in time, and a stricter gate 4 for sectors. 2.1 follows an independent recount (ops/truth/recount.md, DECISIONS.md 121 to 129): definitions the recount could not match as worded were fixed or stated, the unknown-headquarters rule covers `beside`, and the reading test was added. |
| `as_of` | Newest retrieval date in the build. News and investor links run to here. |
| `form_d_through` | Last filing date in the SEC Form D extract. Every Form D window ends here, not today. |
| `thresholds` | `ratio` 1.5, `points` 10, `min_records_each_side` 20, `false_discovery_rate` 0.05, `correction_budget_usd` 400000000. |
| `gates` | The seven gate names, in order. |
| `counts` | See below. |
| `filing_lag` | Days from a Form D's date of first sale to its first filing: `n`, `median_days`, `p90_days`, `p95_days`, share filed `within_15_days`, `within_90_days`, `within_180_days`, and the `basis` and `note` in words. |
| `named_investor_share` | `numerator` / `denominator` = share of tracked equity rounds that name any investor (under a fifth). |
| `alternatives` | key -> sentence. The fixed list of other explanations. |
| `insights` | The shipped findings, in `rank` order (see "Rank"). |
| `benchmarks` | Reference tables of round sizes (see the end). |
| `lookup_file` | Name of the records file. |
| `built_on` | `tracked_startups` the engine counted, and `startups_in_core`, how many of them `core.json` from the same build holds (those with a known location). If `core.json` has a different number, the two files are from different builds. |

### `counts`

`tried`, `shipped`, `rejected` (tried = shipped + rejected). `comparisons_tried` and `comparisons_shipped` are the tested
candidates; `single_facts_tried` and `single_facts_shipped` are the labelled single facts. `passed_benjamini_hochberg` is how
many comparisons survived gate 3's first step, and `interval_level_after_selection` is the confidence level used for their
intervals. `rejected_by_first_failed_gate` counts rejections by the first gate that failed, plus `nothing_to_report`
(not a gate: the candidate was tried and no record matched, for example no new record in the past 12 months).
`by_family` gives tried and shipped per family.

## One insight

| Field | Meaning |
|---|---|
| `id` | Stable id: `family.metric.scope_type.scope_key.window`. |
| `family` | `change`, `size`, `awards`, `funds`, `backers`, `stage`, `quiet`, `newcomers`, `syndicates`, `records`; since 2.0 also `again`, `gaps`, `awardraise`, `programs`, `quietmoney`, `notexas`, `beside`, `followon`. |
| `kind` | `comparison` (tested) or `single_fact`. |
| `label` | `"Single fact"` or null. |
| `audience` | Any of `vc`, `founder`, `reporter`. |
| `question` | The question the finding answers, in words. |
| `headline` | One sentence of at most 90 characters, true on its own, with no brackets, from a headline template filled with the same computed values. It may leave out a condition that `finding` states. See "Headlines". |
| `finding` | The full sentence. `template` names the template and `filled` holds the formatted values that went into it. |
| `terms` | Specialist word -> plain explanation of 15 words or fewer, for each such word the headline or finding uses. From a fixed glossary (`TERMS` in `insights.py`). |
| `rank` | Position on the page, 1 first. See "Rank". |
| `names` | The company and investor names the sentence states, if any. |
| `reading` | The reading test for this finding: `hidden_share` (0.1), `draws` (20), `mean_move`, `largest_move`, `limit` (0.25). See "The reading test". |
| `scope` | `type` (`texas`, `metro`, `sector`; in rejected candidates also `program` and `investor`), `key`, `name`. |
| `window` | `months` and `recent` [start, end]; for period comparisons also `earlier` and `earlier_counted_as_of`. Starts are exclusive, ends inclusive. Some facts carry `through`, `year`, `record_since` or `gaps_from_raises_before` instead. |
| `test` | `count_ratio`, `proportion`, `median_ratio`, `sum_ratio`, or null for a single fact. |
| `numbers` | The unformatted numbers: `n_a`, `n_b`, `value_a`, `value_b`, `x_a`, `x_b` for shares, and any extra computed values (for example `p90_days`). |
| `comparison` | What it is compared with: `what`, `value`, `against`, `against_value`. Null when a single fact claims no comparison. |
| `effect` | `unit` (`ratio` or `percentage_points`), `value`, the interval `low` to `high` at `level` (widened for selection), the plain `low_95` and `high_95`, `p`, and `p_adjusted` (Benjamini-Hochberg). A record fact carries only `unit` and `value`. |
| `sample` | Records on each side, `a` and `b`. |
| `sources` | Names of the sources used. |
| `seen` | Share of the relevant records the finding could see: `share` (null when it cannot be known), `numerator`, `denominator`, and `what` in words. |
| `method_version` | As above. |
| `sides` | `a`, `b` and `also`. `a` and `b` each have `label`, `n`, `value` and `rows`. `also` maps a plain name to another list of rows that the sentence counts, in the same shape: what a list leaves out (`left_out_moved_sold_public_or_closed`, `left_out_later_or_undated_round`, `first_time_investors_with_no_known_headquarters`, `named_rounds_with_no_usable_date`), what it rests on (`rounds_the_pairs_come_from`, `rounds_naming_a_lead`), and one `led_by:<investor id>` list per tied lead. A row is `[record_id, company_id or manager key, amount used or null, flag or null]`. The flag marks the records counted in a share. In `again` rows the third value is days to the next raise, and in `gaps_measured` rows it is the length of the gap in days; neither is a dollar amount. Amounts on the earlier side of a period comparison are the amounts reported by that side's own cut-off date, so they can be lower than today's. |
| `record_type` | What `record_id` is: `rounds` (analytics round id), `companies`, `funds` (SEC CIK), `investors`, `pairs` (`investorA|investorB`). |
| `records` | Ids by type: `companies`, `rounds`, `investors`, `funds`. Company ids match `core.json`, except those listed in the records file under `companies_not_in_core`: tracked startups with no known location, which count but have no place on the map. |
| `ranking` | Syndicate facts only: the top ten pairs or leads, with ids, names and counts. |
| `tests` | One entry per gate: `status`, `detail` (a sentence built from the numbers) and sometimes `numbers`. |
| `alternatives` | Keys into the top-level `alternatives` map. |

`status` is one of `pass`, `not_applicable` (the gate's subject does not exist for this item, and `detail` says why),
`disclosed` (the gate cannot be met by a test and the finding's own sentence says so), or `fail`. Nothing with a `fail` is shipped.

## The gates

A candidate is first measured under the default view: startups labelled Verified or Likely, and for period comparisons the
earlier period counted as its filings stood at its own end.

1. **size.** A ratio must be at least 1.5 or at most 1/1.5. A share must differ by 10 points, or one share must be 1.5 times the other.
2. **evidence.** At least 20 records on each side. For medians and totals, 20 records with a known amount. A single fact is exempt and is labelled.
3. **noise.** Each comparison gets a p-value: exact binomial for two counts, Fisher's exact test for two shares, a
   10,000-draw permutation test for medians (side sizes kept) and for dollar totals (each record gets a fair coin for its
   window). Benjamini-Hochberg at 5% is applied across every comparison tried in the run, including those that failed
   another gate; a comparison that failed size or evidence enters with its exact p-value, or with p = 1 where the p-value
   would need resampling, which can only make the correction stricter. A survivor's interval is then recomputed at the level
   `1 - 0.05 x survivors / tried` (Benjamini and Yekutieli's adjustment for intervals reported after selection), exact
   (Clopper-Pearson) for counts and by 20,000-draw bootstrap otherwise, and must exclude no difference.
4. **collecting.** Pass if the finding is computed on SEC Form D alone (or on Form D and public award records alone, both
   read in bulk), or is recomputed on Form D alone and still has the same direction, still clears gate 1 and has a 95%
   interval that excludes no difference. Since 2.0, a comparison between sectors in which one side counts whether a startup
   has a Form D at all (`awards`, `awardraise`) must pass the same three tests again with each startup's sector worked out by
   the same keyword rules without the Form D industry group: that group helps make the tag, so having filed could otherwise
   make the difference. The engine rebuilds every published tag from the stored records first and stops if one differs.
   Program lists count as unevenly collected, like portfolio pages. A comparison that rests on news
   or portfolio pages and cannot be recomputed that way fails. A single fact in that position ships only with the limit
   written into its sentence (`disclosed`). Two more checks are recorded at this gate. A share that depends on whether
   a named investor is Texas-based is said only if settling every investor of unknown headquarters either way moves it by
   no more than 10 points (`UNPLACED_MAX`; `notexas`, `beside`). And a finding that passes every gate must pass the
   reading test below.
5. **one_company.** The largest record on the stronger side is removed; the effect must keep its direction and still clear
   gate 1. A finding about fund managers must also hold with every fund signed by the largest shared filer removed (a
   shared filer is a person or firm, such as a fund administrator, that signs Form D filings for funds under more than
   10 different names). A fact that is about one record says so (`disclosed`).
6. **time.** A period comparison must be computed on Form D with the earlier period counted from filings that existed at
   its own end, and amounts as amended by then. It must also hold when Unconfirmed startups are added. `detail` reports
   what counting every later filing would have given. Comparisons between groups over one window are `not_applicable`.
7. **corrections.** Round double counts are being corrected in another stream, by up to $400M. A dollar total has $400M
   moved from the larger side to the smaller. A median or a share of large rounds loses the rounds that hold it up,
   cheapest first, up to $400M. A record must lead the next largest round by another startup by more than $400M. The effect must keep its
   direction and still clear gate 1. Counts of distinct startups pass, since merging duplicate rounds cannot change them.

## Families tried

| Family | Kind | What is tried |
|---|---|---|
| `change` | comparison | Texas, each metro and each sector with 20 or more tracked startups; 12 and 24 months against the same length before; startups raising, first-time raisers, median raise, dollars sold, share of raises of $10M or more, and the scope's share of Texas. Form D only. |
| `size` | comparison | Median Form D raise in a metro or sector against the rest of Texas, 24 months. |
| `awards` | comparison and fact | Among startups with $1M or more in public awards, the share with no tracked equity round, by metro against the rest of Texas and by main sector against other sectors; and the statewide list. A startup whose only tracked rounds are of mixed or unstated kind is unknown: it is left out of both sides of a comparison (not when the comparison is recomputed on Form D alone) and out of the list, and counted in `sides.also`. The list also leaves out, and counts, startups that a portfolio page or a round ties to an investor. |
| `funds` | comparison and fact | New Texas venture fund managers against the window before; each metro's share of fund managers against its share of startups; the list of funds and single-deal vehicles that first filed in 12 months, each fund once, with how many had reported nothing sold and how many had filed a Form D before without ticking Venture Capital Fund. Managers are groups of funds joined by shared officers and directors on Form D (see below). |
| `backers` | comparison | Share of startups with any tracked investor, by metro and sector. Rests on portfolio pages and news, so gate 4 stops every one that gets that far. |
| `stage` | comparison | Median announced seed, Series A and Series B round by metro. Stage comes only from news, so gate 4 stops any that gets that far. |
| `quiet` | fact | Active startups that raised $1M or more in a single Form D filing and have gone longer without a reported raise than 9 in 10 gaps between Form D raises in their sector lasted, within 60 months. A startup with a later round of any kind in any source, or a round with no date, is left out and counted in `sides.also`. |
| `newcomers` | fact | Investors based outside Texas whose every tracked Texas link is a round that no source dates outside this year (the round's date, every dated source of the round and the link's own date): investors, pairings and startups, every sector tied for the most pairings ("Other" is not a sector), and how many more first-time investors have no known headquarters. The count is a floor and the sentence says "At least". |
| `syndicates` | fact | The pairs named together in the most startups (every tie is counted; up to five tied pairs are named; rounds with no date count), pairs new in 12 months with the rounds and startups they come from, and the investors named as lead most often in 24 months (every tie named, with rounds and startups). A round whose date is not exact enough to fall clearly inside a window is left out of that window and counted. No leader is named if another investor could draw level through lead rounds that have no usable date. Since the recount, pairs new in 12 months are counted and never shipped (the count follows how much was read), and the leads sentence gives the number of tracked rounds in the window beside the number that name a lead. |
| `records` | fact | The largest tracked equity raise in Texas or a metro, if its first sale was in the past 12 months. The holder's amount is what it reported selling on Form D (money raised by the company, with a full date). Every other startup's round is compared at the larger of its announced and filed size. It must be 1.5 times the next and more than $400M clear. "First round of a given size" is no longer tried. Not tried by sector: one wrong tag would change the answer. |

| `again` | comparison and fact | Startups whose first Form D equity raise was first sold more than 24 and at most 84 months before `form_d_through`: the share with another Form D equity offering first sold more than 30 days and at most 24 months later. Each metro and sector against the rest; one fact for Texas. |
| `gaps` | comparison and fact | Days between consecutive Form D equity raises of one startup (the quiet list's gaps). The comparison counts each startup once, at the median of its own gaps, by metro and sector against the rest; one fact with the statewide median and nine-in-ten mark and the startups now between their sector's two marks. |
| `awardraise` | comparison and fact | Startups whose first public award is in 2015 to 2023 and that had no Form D equity raise in that year or before: the share with one in the two calendar years after. Each metro and sector against the rest; one fact for Texas; one fact naming the investors in those startups' rounds of those years (3 startups or more). |
| `programs` | comparison and fact | Startups in a cohort, dated 2015 to 2023, of a program recorded as based in Texas (`raw.program_index.hq_state`; programs recorded elsewhere or with no recorded base are left out and counted): the share with a Form D equity raise in the two calendar years after the cohort year. Each program with 20 or more against other programs of its type in the same years (gate 4 stops these); one fact for all. |
| `quietmoney` | fact | Startups with a Form D equity raise in the 24 months to `form_d_through` and no announced round at any time, and their raises. No dollar figure is given: the total halved when more announcements were read. The sentence says how many of the startups are on an investor's portfolio page. |
| `notexas` | comparison and fact | Rounds in the 24 months to `as_of` whose named investors all have a known headquarters: the share naming no Texas-based investor. By metro and sector (gate 4 stops these); one fact for Texas. |
| `beside` | comparison and fact | Rounds naming an out-of-state investor that is new to these records this year: how many also name a Texas-based investor, and which. One comparison against the year's other rounds with an out-of-state investor (gate 4). The fact is withheld while rounds with no known Texas-based investor but an investor of unknown headquarters could move the share by more than 10 points. |
| `followon` | comparison and fact | First cheques by Texas-based investors and whether a later round followed within 24 months. Each investor with 20 or more against its peers, and Texas-based against others (gate 4 stops these); one fact for Texas, counted by startup: once, from its earliest round naming a Texas-based investor. |

The other side of a sector comparison is labelled "other sectors", and of a metro comparison "the rest of Texas".

Scopes named "Other" or "rest of Texas" are never a scope.

## The second set, exactly (method version 2.0)

Written so that each number can be made again from the tables without this code. Reasons are in DECISIONS.md 87 to 98.

Shared terms. A *headline startup* is `analytics.company` with `tracked` and `label` not `UNCONFIRMED`. A *Form D equity
offering* is a `clean.event` of type `formd` and `amount_kind` `equity` with an `event_date`, mapped by `analytics.entity_map`
to the startup, whose round in `analytics.round` (the one listing the event in `event_ids`) has `amount_kind` `equity`. Its date
is `event_date`, the first sale. `C` is `form_d_through`. "N months before D" keeps the day of the month (September 30, 2026
less 24 months is September 30, 2024). A *named round* is a row of `analytics.round` with at least one investor in
`analytics.participation` for its `round_id`. An investor is *Texas-based* when `tx_based` or `region` is `Texas`, and has a
*known headquarters* when it is Texas-based or `region` is neither null nor `Unknown`. A round's date is exact to the month or
year when the collector's note says so ("Dates that are not exact"); its *latest possible day* is then the last day of that
month or year.

- **again.** Cohort: headline startups whose earliest Form D equity offering has a date D0 with C - 84 months < D0 <= C - 24
  months. Flag: another offering of the same startup, in a different round, with D0 + 30 days < date <= D0 + 24 months. The
  median wait is the median over flagged startups of days to the earliest such offering, divided by 30.44 and rounded.
- **gaps.** For each headline startup, order its offerings by date. A gap is two neighbours A then B with A <= C - 60 months
  and 30 <= B - A <= (C - (C - 60 months)) days. Median is the value at position floor(n / 2) of the sorted gaps (counting from
  0) and the nine-in-ten mark the value at floor(0.9 n); months are days / 30.44, rounded. A sector has its own marks when it
  has 20 or more gaps and is not Other; otherwise the statewide marks apply. Listed: headline startups, `status` `active` and
  not `moved_out`, whose largest offering is $1M or more, whose days from their last offering to C are more than their
  median mark and at most their nine-in-ten mark (and at most the 60-month cap), and that have no other round of any kind in
  `analytics.round` that is undated or whose latest possible day is after that last offering. Those with such a round are
  the left-out list.
- **awardraise.** Y is the earliest year of any dated row in `analytics.grant` for a headline startup. Cohort: 2015 <= Y <=
  2023 (the last full Form D year less two), no undated grant, and no offering dated in year Y or earlier. A startup with
  an offering before Y is in "raised before"; one with an offering in Y and none before is in "raised in it". Flag: an
  offering dated in year Y + 1 or Y + 2. `awardraise.investors`: for flagged startups, named rounds dated in Y + 1 or Y + 2;
  investors are ranked by distinct startups.
- **programs.** Places: `analytics.program_membership` rows with a `year`, of programs whose `raw.program_index.hq_state` is `TX`, headline startups, at the earliest year per startup
  and program, 2015 to 2023. Fact: each startup once at its earliest year over all programs; flag: an offering dated in the
  one or two calendar years after. Comparison for program P (20 or more startups): P's startups at their P year, against
  startups in other programs with the same `raw.program_index.type` and a year between P's first and last, at their
  earliest such year, leaving out startups that are in P.
- **quietmoney.** Rounds in `analytics.round` with `amount_kind` `equity`, `has_formd`, not `has_announcement`, and C - 24
  months < `date` <= C, of headline startups that have no round with `has_announcement` at any date and are `active` and not
  `moved_out`. Startups with an announced round at another time, and startups not active or moved out, are the two
  left-out lists. A third list holds the startups with a `portfolio` row in `analytics.participation`. No amount is stated.
- **notexas.** Named rounds of headline startups dated after `as_of` - 24 months (a month-only or year-only date must lie
  wholly after it; otherwise the round is in "no exact date", as is an undated round). Usable when every named investor
  has a known headquarters. Flag: no Texas-based investor named. The left-out list of rounds with an investor of unknown
  headquarters flags those that do name a Texas-based investor.
- **beside.** Newcomers: investors with a known headquarters outside Texas, every one of whose rows in
  `analytics.participation` with a headline startup has a `round_id`, and the row's `date`, the round's `date` and the date
  of every source event of the round are all in the year of `as_of`. Rows: the rounds
  those links point to. Flag: the round also names a Texas-based investor. A Texas-based investor is named in the sentence
  only if it is in 3 or more of those rounds.
- **followon.** For each headline startup, take its dated rounds in order. The first that names an investor is that
  investor's first cheque there. It is used when its date is exact to the day or month and its latest possible day A is at
  most C - 24 months. Flag: another round of the startup with `amount_kind` `equity`, `mixed` or `undisclosed`, dated after A,
  whose latest possible day is at most A + 24 months. "A different lead": one of those later rounds has a `round_lead` who is
  not that investor. The comparisons count first cheques. The fact counts startups: for each, the earliest dated round
  that names a Texas-based investor, used and flagged by the same rules; a startup with a dated round naming an investor
  of unknown headquarters and no round naming a Texas-based one is in the not-counted list.

## Headlines

`HEADLINES` in `insights.py` and `insight_questions.py` gives each sentence template one or more headline templates. The first
whose filled text is 90 characters or fewer and has no brackets is used; a later one leaves out a long name. If none fits,
the build stops. A headline may leave out a condition only where the sentence stays true without it and `finding` states it.
The headline of a single fact that claims no comparison may not contain a word of comparison (than, against, more, most,
elsewhere and so on; `COMPARISON_WORDS`), and the build stops if it does. Counts in a headline are checked like counts in the
finding ("Counts in sentences").

## The reading test

Added after the independent recount (DECISIONS.md 129). For every finding that passes all seven gates, 10% of the rounds
that name an investor are hidden at random, 20 times with seeds 0 to 19: the names and links go, a round known only from
an announcement goes altogether, and a round that is also on Form D stays, unannounced. The headline is filled again each
time. A draw's move is the largest relative change in any number of the headline, or 1 if the wording changes (another
name, another template, or nothing to state). A finding whose mean move is more than 0.25 measures how much was read and is
withheld; it appears in `rejected.csv` as stopped at `collecting`. Findings that ship carry the result in `reading`. The
shuffle test does not run it.

## Rank

Fixed before any finding of the second set was computed (DECISIONS.md 97):

1. tested comparisons, smallest adjusted p-value first;
2. single facts whose sentence names a company or an investor (`names` is not empty);
3. findings whose family came with the second set of questions (method version 2.0);
4. the rest. Ties are broken by `id`.

Then, walking that order, a finding joins the first six only while fewer than two of its family are already there; the
findings held back follow the sixth in the same order. With fewer than three families among the candidates for the first
six, a third finding of one family can still land at position six.

## Fund managers

A fund is one SEC CIK, counted once at its first filing, with the largest amount any of its filings reports sold (later
filings restate the running total). Two funds belong to one manager when their Form D filings share an officer or director,
and so on along the chain. A person who signs for funds under more than 10 different names (first word of the fund's name,
or of its master's name for a series) is a shared filer and joins nothing. In this build 1,317 Texas venture funds make
402 managers, and the largest shared filer signs for 59 funds. The manager key in a fund row is `m` plus a CIK. No
signer's name is written to any output file.

## Dates that are not exact

A collected round whose note says "month only", "month precision" or "year only" has a date exact to the month or year.
The note counts only on a source that carries the round's date: a source with no date, or another date, says nothing
about it, and a Form D first-sale date is exact (462 rounds are exact to the month and 34 to the year in this build). Such a round is placed in a window only when its whole month or year falls on one side
of the window's edge. A round with no date is never placed. No record or "first" is decided by such a date.

## Counts in sentences

Every whole-number count in a `finding` or a `headline` must equal a count that can be made from that finding's own lists: a list's rows,
its distinct records, its distinct startups, its flagged or unflagged rows, its rows with an amount, or the rows that share
one record id. Dollar amounts, percentages, dates, lengths of time (months, years, days), ratios and names are not counts. The engine checks this
for every finding and stops the build on a miss (`counts_not_reproduced` in `insights.py`).

## `benchmarks`

`rows` describe tracked round sizes: `basis` (`form_d` = every Form D equity raise in the 24 months to `form_d_through`;
`announced_stage` = rounds whose announcement states that stage, 60 months to `as_of`), `scope`, `stage`, `n`, `median`,
`p10`, `p25`, `p75`, `p90`, `min`, `max`, a 95% bootstrap interval for the median (`median_low_95`, `median_high_95`),
`window` and a `note` key into `alternatives`. A cell with fewer than 20 rounds is left out, and
`cells_left_out_for_small_n` counts them. `gated` is false: these rows passed no test and claim no difference.

## `insights_records.json`

`companies`: id -> name. `rounds`: id -> `[company_id, date, amount, source_url]` (the amount is today's reconciled amount).
`investors`: id -> name. `funds`: CIK -> `[name, city, first filing date, largest amount reported sold, source_url]`.
`companies_not_in_core`: ids of counted startups that `core.json` does not hold, since they have no known location;
show the name without a link.

## `rejected.csv`

`id, family, kind, audience, scope_type, scope, window_months, n_a, n_b, value_a, value_b, effect, low_95, high_95, p,
p_adjusted, stopped_by, failed_gates, reason`. `stopped_by` is the first gate that failed, in gate order;
`failed_gates` lists all that failed. Gates 4 to 7 are not run on a candidate that already failed size or evidence;
for a fund-manager comparison the `reason` still gives the effect without the largest shared filer's funds.
