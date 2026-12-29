# Ask: what the request bar understands

`site/js/ask.js` reads a plain request into filters. It is a local parser: no AI, no network, no dependency, no
DOM. The interface is another stream's work; this file says what the parser reads, how it reads it, and what it
leaves alone on purpose.

Run the tests with `node --test tests/ask/ask.test.mjs` (or plain `node --test` from the repository root).

## The one rule

It never guesses. Every word of a request ends in one of three places:

1. a **chip**: a part it understood, with the characters it came from, its kind, its value and a plain label;
2. a short list of **filler words** that carry no condition ("show me", "that", "in", "the", "all", "tracked");
3. **unread**: every span it could not use, word for word, sometimes with a reason.

A misspelled word is reported, not corrected. "Huston startups" returns every tracked startup and says it could
not read "Huston".

## The module

| Function | What it does |
|---|---|
| `vocabulary(D)` | Builds the word lists from the loaded data: metros, cities, industries, stages, statuses, regions, investor types and investor names. |
| `parse(text, vocab, today)` | Returns `{ text, subject, filters, chips, unread, basis }`. `today` is an ISO date; it defaults to the data's as-of date. |
| `apply(parsed, D)` | Returns the matching startups, investors or rounds as an array. `matched` on the array is the count before any "top N" cut. It also accepts a bare filters object. |
| `toText(filters, vocab)` | Writes a request back from filters. `parse(toText(f)).filters` equals `f`. |
| `toParams(filters)`, `fromParams(params)` | Filters to and from link parameters. Keys start with `a.` so they sit beside the site's own. |
| `label(kind, value, vocab, subject)` | The plain label for one filter value, as chips show it. |

To edit a chip, change `filters[chip.kind]` (remove `chip.value` from the list, or delete the key), then call
`toText` and `parse` again. A chip's `kind` is always the filter key it fed.

## Subject

| Words | Subject |
|---|---|
| startups, companies, businesses | `startups` (also the default when no subject is named) |
| investors, backers, funders; or a type: VCs, accelerators, angel groups | `investors` |
| rounds, deals, raises, financings, investments | `rounds` |

The first subject word wins. Later ones are part of a condition: in "investors in Houston startups" the subject is
investors. A singular noun right before another is a modifier: "startup investors" asks for investors. After
"with", "has" or "raised", a noun is a condition and not the subject: "who raised a seed round in Austin" asks for
startups.

## Filters

| Filter | Value | Examples |
|---|---|---|
| `metros` | metro keys | Austin, DFW, Dallas, Fort Worth, the Valley, Houston area, greater Austin, the Permian |
| `cities` | city names | Plano, Round Rock, city of Austin, Austin proper |
| `inds` | industry keys | climate, energy, AI, software, biotech, fintech, space, chips, cyber |
| `stages` | stage keys | pre-seed, seed, Series A, Series D+, late stage, growth rounds |
| `raised` | `{over, min, under, max}` dollars, or `{}` for any | raised over $5M, at least 5 million, under 5m, between $1M and $5M, $5M+, funded, with rounds |
| `round` | same | a round over $50M, rounds of $5M, $10M+ rounds |
| `awards` | same, or `{}` for any | with awards, over $1M in awards, awards over $1M, with grants |
| `noEquity`, `noAwards` | `true` | no tracked equity, never raised, no awards |
| `date` | `{from, to}` ISO days | since 2024, in 2023, before 2020, after 2020, last two years, this year, Q1 2024, since March 2024 |
| `founded` | `{from, to}` years | founded since 2020, founded in 2019, founded before 2018 |
| `status` | active, acquired, public, shut_down, moved_out, exited, exit | acquired, closed, went public, left Texas, no exit found, exited |
| `movedIn` | `true` | moved to Texas |
| `conf` | verified, all, unconfirmed | verified, including unconfirmed, unconfirmed only |
| `backed`, `led` | investor ids | backed by X, funded by X, led by X and Y |
| `inv` | none, any, tx, no-tx, no-known-tx, only-tx, outside, `region:…`, `metro:…`, `city:…` | with no Texas investor, with out-of-state investors, with no tracked investor, with Bay Area investors |
| `vfrom` | tx, outside, `region:…`, `metro:…`, `city:…` | Texas investors, Austin VCs, investors based in Austin, investors from California |
| `types` | investor types | VCs, accelerators, angel groups, corporate investors, family offices |
| `kinds` | equity, debt | equity rounds, debt rounds |
| `order`, `limit` | largest or recent; a number | largest, most recent, top 10, 10 largest, latest 5 |

Several values of one list filter mean any of them ("Austin or Houston", "seed and Series A"). `backed`, `led` and
`inv` are the exceptions: every one must hold.

### Places

A name that is both a metro and a city (Austin, Houston, Dallas, Fort Worth, Lubbock and others) reads as the
**metro**, because that is the unit the rest of the site filters by. The chip carries `alt` with the city reading
so the interface can offer the switch. "city of Austin" and "Austin proper" mean the city; "Austin metro",
"Austin area" and "greater Austin" mean the metro. The cities named in a metro's name stand for that metro:
"Dallas" and "Fort Worth" both mean Dallas–Fort Worth. "Texas" on a startup is a filler word: every tracked
startup is in Texas.

### Industries

Each everyday word lands in one of the site's fifteen groups. Where the word is narrower than its group
("climate" and "energy" both land in Energy & climate, "AI" in AI & software, "biotech" in Health & bio), the chip
carries a `note` saying the data cannot separate the word from the rest of the group.

### Money

Understood: `$5M`, `5M`, `5m`, `5MM`, `$5 million`, `5 million`, `five million`, `$500k`, `1.2B`, `1.2bn`,
`$750,000`, `2500000`, `$5M+`, `$5M or more`, `$1-5M`, `$1M to $5M`, `>= $5M`.

- "over" and "more than" exclude the amount itself; "at least" and "$5M+" include it. The filters keep the
  difference (`over` and `min`, `under` and `max`).
- A sum with no comparison means exactly that sum, and its label says "exactly".
- A bare small number is not money. "raised over 5" keeps "raised" and reports "over 5". A plain number counts as
  dollars only with a `$`, a unit, a comma group or five or more digits.
- In a range, a unit is shared only when that is the plain reading: "between 1 and 5 million" is $1M to $5M, while
  "between $999 and $250K" is $999 to $250,000.
- On startups, a sum is equity raised unless the request says awards or names a round. On rounds, a sum is the
  size of the round.

### Dates

`today` fixes relative dates at the moment of parsing, and the chip label shows the day they were read as
("last two years" becomes "since 2024-12-28"). "last year" is the calendar year before this one; "the last year",
"past year" and "last 12 months" count back from today. "this year" is the whole calendar year.

What a date binds to, when applied:

- to **rounds**, when the request names a raise, a round, a stage or a lead ("raised over $5M since 2024" sums
  only equity dated since 2024);
- to **awards**, when it names awards;
- to the **exit**, when it names a status other than "no exit found" ("acquired since 2022");
- otherwise to the startup itself, as the site's year filter does: first seen by the end of the window, and a dated
  fact on or after its start.

When the subject is rounds, the date is the round's date.

### Investors

- An investor is read **only after "backed by", "led by" or a like phrase**. A bare name is left unread with a
  hint, because "Science startups" should not turn into a portfolio.
- A short form counts only when one tracked investor alone answers to it: "Silverton" for Silverton Partners. Where
  two do, the span is unread and says so.
- A name must stop at a comma, at the end, or at a word the parser knows. "backed by Cedar Ridge Partners LLC" is
  some other firm and stays unread whole.
- "backed by X and Y" needs both. "backed by X or Y" applies X and reports Y.
- "with no Texas investor" is strict: the startup has at least one investor on record, every one of them has a
  sourced headquarters, and none is in Texas. A startup with an investor of unknown headquarters is left out,
  because the claim cannot be shown for it. "with no **known** Texas investor" is the wider reading and its label
  says "known".
- When the subject is rounds, these conditions are about the investors named in that round.
- When the subject is investors, a place right before the word is the investor's base ("Austin investors",
  "Texas VCs"), and so is "based in", "from" or "outside Texas" after it. Any other place describes the startups:
  "investors in Austin" means investors in Austin startups. Regions (Bay Area, New York, California,
  international) can only describe investors.

## The basis note

Where the data can see only part of the records a condition needs, `basis` says how much. Counts are from the
data as built on 2026-12-28.

| Condition | Note |
|---|---|
| led by | 654 of 7,571 tracked rounds name a lead investor |
| backed by, investor conditions (rounds) | 984 of 7,571 tracked rounds name their investors |
| backed by, investor conditions (startups) | 1,995 of 5,632 tracked startups have an investor on record |
| where investors are based | 804 of 1,870 tracked investors have a sourced headquarters |
| investor type | 458 of 1,870 tracked investors have a known type |
| stage | 892 of 7,571 tracked rounds state their stage |
| founded year | 2,305 of 5,632 tracked startups have a founding year on record |

## How it applies

`apply` follows the rules of the rest of the site.

- Unconfirmed startups stay out unless the request says "including unconfirmed" or "unconfirmed only". Their
  rounds and investor links stay out with them.
- Records dated after the data's as-of date are ignored.
- "Raised" is equity only. Debt, grants and awards are never added to it. With no date in the request, the sum for
  a startup equals the "Equity raised" figure the site shows for it.
- Rounds as a subject leave out debt and grants unless the request asks for them, as The Pulse does. Undated
  rounds are listed only when no date is given.
- A condition matches only when the records show it. A startup with no public amount is not "under $2M"; a
  startup with no founding year is not "founded before 2018".
- "no tracked equity" means no equity round on record at all. That is 14 startups stricter than the site's
  "none found", which also covers an equity round with no public amount.
- For investors, a link counts as the site counts it: undated portfolio links stay in, dated ones must fall in the
  window.

## Links

`toParams` gives a flat object of strings. Lists are joined with `|`, sums are `gt`, `ge`, `lt`, `le` plus the
number, dates are `from..to`.

`a.subject`, `a.metro`, `a.city`, `a.industry`, `a.stage`, `a.status`, `a.conf`, `a.moved`, `a.noequity`,
`a.noawards`, `a.awards`, `a.raised`, `a.round`, `a.date`, `a.founded`, `a.backed`, `a.led`, `a.inv`, `a.from`,
`a.type`, `a.kind`, `a.order`, `a.top`.

Example: `a.metro=houston&a.industry=energy-climate&a.raised=gt5000000&a.date=2024-01-01..&a.inv=no-tx`.

`fromParams` drops anything malformed and never repairs it. It checks form, not meaning: an unknown metro key
passes through and matches nothing.

## What it deliberately does not do

- **Correct spelling or match loosely.** "Huston", "climat" and "Ceder Ridge" are reported as written.
- **Apply negation it has no rule for.** "not in Austin" and "excluding fintech" are unread, and the part after the
  negation is left out with it, so the result is never the opposite of what was asked. The negations it does read
  are fixed phrases: no Texas investor, no tracked investor, no tracked equity, no awards, no exit found.
- **Read "or" between investors**, or any nesting of "and" and "or".
- **Read "tech", "new", "young", "early-stage", "recent", "fast-growing", "top-tier" or "promising".** None is a
  field in the data. "newest" is not read either: founding year is known for 41% of startups.
- **Count things.** "at least 3 rounds" and "more than 3 investors" are reported whole.
- **Read people.** Founders, partners and their traits are not in the data.
- **Read U.S. states.** Investor location is by the site's regions; "California" means the two California regions.
- **Read "active" as still operating.** It means the status "No exit found", and the chip says that this does not
  show the company is still running.
- **Rank by anything but size or date.** "largest" is equity raised for startups, round size for rounds, and
  tracked startups for investors. "most recent" is the latest round, or the latest dated link for investors.
- **Forecast, advise or explain causes.**

## Known limits

- The headline example, "Houston climate startups that raised over $5M since 2024 with no Texas investor",
  matches **0** startups on the 2026-12-28 data. 25 match up to the last condition: 11 have a Texas investor,
  4 name no investor, and 10 have an investor whose headquarters is not known. "no known Texas investor" returns
  those 10.
- One-word Texas cities that are also ordinary words or first names (Spring, Italy, Allen, Temple) read as the
  city. The chip shows it.
- The data holds "Kubera Venture Capital" and "Kubera's Venture Capital". They read alike, so the first cannot be
  named in a request; the two records are probably one firm.
- A cut ("top 10") always comes with an order; "top 10" alone means largest first. A link with `a.top` and no
  `a.order` drops the cut.
