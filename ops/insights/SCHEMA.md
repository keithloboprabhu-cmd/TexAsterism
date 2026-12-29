# Insights: what the engine writes and what the page may do with it

Written by `pipeline/wildcatter/insights.py`, a pipeline step that runs after `export`
(`PYTHONPATH=pipeline python3 -m wildcatter insights`, and inside `build-db`). No network, no model, about 8 seconds.

| File | What it is |
|---|---|
| `site/data/insights.json` | Everything below. About 210 KB (45 KB gzipped). Load it when the reader opens insights, not on first load. |
| `site/data/insights_records.json` | Names, dates, amounts and source links for every record an insight points at. Load it when a reader opens a finding's records. |
| `ops/insights/rejected.csv` | Every candidate that did not ship, with the gate that stopped it. |
| `ops/insights/shuffle.md` | The shuffle test (`python3 -m wildcatter insights-shuffle`). Slow, so it is not part of `build-db`. |

The output has no clock time in it: the same database gives the same files.

## Rules for the page

1. Show `finding` word for word. It is a template filled with computed values. Do not rewrite, shorten or join findings.
2. When `label` is `"Single fact"`, show that label next to the sentence. A single fact lists records; it was not tested as a comparison.
3. Show the alternatives. `alternatives` holds keys; the sentences are in the top-level `alternatives` map. They are chosen by rule from that fixed list.
4. "Every number opens its records": `sides.a.rows`, `sides.b.rows` and each list in `sides.also` are the records behind each number, and `records` lists the same ids by type. The build stops if a sentence states a count that these lists do not reproduce (see "Counts in sentences").
5. Publish the counts (`counts.tried`, `counts.shipped`, `counts.rejected`) wherever insights are shown.
6. `benchmarks` are descriptions, not findings. Do not present a benchmark row as an insight.
7. Never add a cause, a forecast or advice around a finding.

## Top level of `insights.json`

| Key | Meaning |
|---|---|
| `method_version` | Version of the rules below. Changes when a gate or a definition changes. 1.1 is the first after an independent check: fund managers by shared signers, records on primary money, lists that say what they leave out. |
| `as_of` | Newest retrieval date in the build. News and investor links run to here. |
| `form_d_through` | Last filing date in the SEC Form D extract. Every Form D window ends here, not today. |
| `thresholds` | `ratio` 1.5, `points` 10, `min_records_each_side` 20, `false_discovery_rate` 0.05, `correction_budget_usd` 400000000. |
| `gates` | The seven gate names, in order. |
| `counts` | See below. |
| `filing_lag` | Days from a Form D's date of first sale to its first filing: `n`, `median_days`, `p90_days`, `p95_days`, share filed `within_15_days`, `within_90_days`, `within_180_days`, and the `basis` and `note` in words. |
| `named_investor_share` | `numerator` / `denominator` = share of tracked equity rounds that name any investor (under a fifth). |
| `alternatives` | key -> sentence. The fixed list of other explanations. |
| `insights` | The shipped findings. Comparisons first, smallest adjusted p-value first, then single facts. |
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
| `family` | `change`, `size`, `awards`, `funds`, `backers`, `stage`, `quiet`, `newcomers`, `syndicates`, `records`. |
| `kind` | `comparison` (tested) or `single_fact`. |
| `label` | `"Single fact"` or null. |
| `audience` | Any of `vc`, `founder`, `reporter`. |
| `question` | The question the finding answers, in words. |
| `finding` | The sentence. `template` names the template and `filled` holds the formatted values that went into it. |
| `scope` | `type` (`texas`, `metro`, `sector`), `key`, `name`. |
| `window` | `months` and `recent` [start, end]; for period comparisons also `earlier` and `earlier_counted_as_of`. Starts are exclusive, ends inclusive. Some facts carry `through`, `year`, `record_since` or `gaps_from_raises_before` instead. |
| `test` | `count_ratio`, `proportion`, `median_ratio`, `sum_ratio`, or null for a single fact. |
| `numbers` | The unformatted numbers: `n_a`, `n_b`, `value_a`, `value_b`, `x_a`, `x_b` for shares, and any extra computed values (for example `p90_days`). |
| `comparison` | What it is compared with: `what`, `value`, `against`, `against_value`. Null when a single fact claims no comparison. |
| `effect` | `unit` (`ratio` or `percentage_points`), `value`, the interval `low` to `high` at `level` (widened for selection), the plain `low_95` and `high_95`, `p`, and `p_adjusted` (Benjamini-Hochberg). A record fact carries only `unit` and `value`. |
| `sample` | Records on each side, `a` and `b`. |
| `sources` | Names of the sources used. |
| `seen` | Share of the relevant records the finding could see: `share` (null when it cannot be known), `numerator`, `denominator`, and `what` in words. |
| `method_version` | As above. |
| `sides` | `a`, `b` and `also`. `a` and `b` each have `label`, `n`, `value` and `rows`. `also` maps a plain name to another list of rows that the sentence counts, in the same shape: what a list leaves out (`left_out_moved_sold_public_or_closed`, `left_out_later_or_undated_round`, `first_time_investors_with_no_known_headquarters`, `named_rounds_with_no_usable_date`), what it rests on (`rounds_the_pairs_come_from`, `rounds_naming_a_lead`), and one `led_by:<investor id>` list per tied lead. A row is `[record_id, company_id or manager key, amount used or null, flag or null]`. The flag marks the records counted in a share. Amounts on the earlier side of a period comparison are the amounts reported by that side's own cut-off date, so they can be lower than today's. |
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
4. **collecting.** Pass if the finding is computed on SEC Form D alone, or is recomputed on Form D alone and still has the
   same direction, still clears gate 1 and has a 95% interval that excludes no difference. A comparison that rests on news
   or portfolio pages and cannot be recomputed that way fails. A single fact in that position ships only with the limit
   written into its sentence (`disclosed`).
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
| `awards` | comparison and fact | Among startups with $1M or more in public awards, the share with no tracked equity round, by metro and sector against the rest; and the statewide list. |
| `funds` | comparison and fact | New Texas venture fund managers against the window before; each metro's share of fund managers against its share of startups; the list of funds and single-deal vehicles that first filed in 12 months, each fund once, with how many had reported $0 sold. Managers are groups of funds joined by shared officers and directors on Form D (see below). |
| `backers` | comparison | Share of startups with any tracked investor, by metro and sector. Rests on portfolio pages and news, so gate 4 stops every one that gets that far. |
| `stage` | comparison | Median announced seed, Series A and Series B round by metro. Stage comes only from news, so gate 4 stops any that gets that far. |
| `quiet` | fact | Active startups that raised $1M or more on Form D and have gone longer without a reported raise than 9 in 10 gaps between Form D raises in their sector lasted, within 60 months. A startup with a later round of any kind in any source, or a round with no date, is left out and counted in `sides.also`. |
| `newcomers` | fact | Investors based outside Texas whose every tracked Texas link is a round dated this year: investors, pairings and startups, the most common named sector ("Other" is not a sector), and how many more first-time investors have no known headquarters. |
| `syndicates` | fact | The pairs named together in the most startups (every tie is counted; up to five tied pairs are named; rounds with no date count), pairs new in 12 months with the rounds and startups they come from, and the investors named as lead most often in 24 months (every tie named, with rounds and startups). A round whose date is not exact enough to fall clearly inside a window is left out of that window and counted. |
| `records` | fact | The largest tracked equity raise in Texas or a metro, if its first sale was in the past 12 months. The holder's amount is what it reported selling on Form D (money raised by the company, with a full date). Every other startup's round is compared at the larger of its announced and filed size. It must be 1.5 times the next and more than $400M clear. "First round of a given size" is no longer tried. Not tried by sector: one wrong tag would change the answer. |

Scopes named "Other" or "rest of Texas" are never a scope.

## Fund managers

A fund is one SEC CIK, counted once at its first filing, with the largest amount any of its filings reports sold (later
filings restate the running total). Two funds belong to one manager when their Form D filings share an officer or director,
and so on along the chain. A person who signs for funds under more than 10 different names (first word of the fund's name,
or of its master's name for a series) is a shared filer and joins nothing. In this build 1,317 Texas venture funds make
402 managers, and the largest shared filer signs for 59 funds. The manager key in a fund row is `m` plus a CIK. No
signer's name is written to any output file.

## Dates that are not exact

A collected round whose note says "month only", "month precision" or "year only" has a date exact to the month or year
(481 and 57 rounds in this build). Such a round is placed in a window only when its whole month or year falls on one side
of the window's edge. A round with no date is never placed. No record or "first" is decided by such a date.

## Counts in sentences

Every whole-number count in a `finding` must equal a count that can be made from that finding's own lists: a list's rows,
its distinct records, its distinct startups, its flagged or unflagged rows, its rows with an amount, or the rows that share
one record id. Dollar amounts, percentages, dates, lengths of time, ratios and names are not counts. The engine checks this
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
