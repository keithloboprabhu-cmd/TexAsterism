# Interface baseline: what the site does today

Stream B. Measured on 2026-12-28 against `site/` as built (data as of 2026-12-28), served with
`python3 -m http.server`, opened in headless Chromium through Playwright. Nothing was fixed.
Screenshots: `/tmp/claude-0/s/164913626115/scratchpad/baseline/<view>-<width>-<theme>.jpg`.


## 1. Measured facts

Machine: 4-core VM, no GPU (software rendering). Local numbers are a best case for network and a
fair-to-pessimistic case for drawing. Medians of 3 to 5 cold loads, cache off.

### First load of `#/sky`

| | Value |
|---|---|
| Requests | **10**, all same-origin, **0** outside requests |
| Bytes on the wire, as served by `http.server` (no compression) | **4,025,022** |
| Bytes on the wire with gzip, as a static host would send it | **949,238** |
| Of which `data/core.json` | 3,559,163 raw, 765,666 gzipped (88% and 81% of the load) |
| Of which `vendor/d3.min.js` | 280,622 raw, 92,983 gzipped |

The ten requests: `index.html` 7.7 kB, `inter-latin.woff2` 49 kB, `core.json` 3.56 MB, `app.css` 58 kB,
`d3.min.js` 281 kB, `app.js` 13 kB, `core.js` 10 kB, `ui.js` 16 kB, `palette.js` 3 kB, `views/sky.js` 25 kB.
The whole data set is fetched before any view can draw.

### Time to first content

| Condition | First paint ("Loading the data…") | Sky and totals on screen | Sky shows the current year |
|---|---|---|---|
| Localhost, uncompressed (5 runs) | 60 ms | **148 ms** | **7.8 s** |
| Localhost, gzip (3 runs) | 60 ms | 156 ms | 7.8 s |
| Localhost, CPU slowed 4x (3 runs) | 148 ms | 632 ms | 8.3 s |
| 5 Mbit/s, 28 ms latency, gzip (3 runs) | 264 ms | **1.72 s** | 9.4 s |
| 9 Mbit/s, 165 ms latency ("fast 4G"), gzip (2 runs) | 476 ms | 1.46 s | 9.1 s |
| 5 Mbit/s, 28 ms latency, uncompressed (2 runs) | 384 ms | 6.63 s | 14.3 s |

"Sky and totals on screen" is the moment `#main` holds the rendered view and the first star is drawn.
"First load under a second" holds on localhost only. On a 5 Mbit/s line it is 1.7 s with gzip and 6.6 s
without, and all of that time is `core.json`.

The larger delay is by design. The page opens on **2015** and replays one year every 650 ms, so the sky does
not show today's state until **7.65 s after it first draws** (11 steps, measured 7.80 s from navigation on
localhost). A visitor with 30 seconds spends a quarter of it watching an animation.

### Size of `site/`

**24,311,043 bytes in 164 files.** `data/company/` 12.6 MB (96 files), `data/investor/` 4.4 MB (32 files),
`data/core.json` 3.6 MB, `geo/` 2.3 MB (roads 2.1 MB), `vendor/` 1.2 MB (MapLibre 803 kB, d3 281 kB),
`js/` 210 kB (21 files), `css/` 58 kB, `index.html` 7.7 kB.

### Frames per second of the night sky during its replay, 1440 x 900

| Condition | Frames per second | Median frame | 95th pct frame | Worst frame | Frames over 33 ms | Sky redraws per second | Median redraw cost |
|---|---|---|---|---|---|---|---|
| Opening replay (5 runs) | **60.0** | 16.7 ms | 16.8 ms | 16.8 ms | 0 of 495 | 43 | 1.2 ms |
| Pressing Play (5 runs) | **60.0** | 16.7 ms | 16.7 ms | 16.8 ms | 0 of 465 | 46 | 1.2 ms |
| Opening replay, CPU slowed 4x (3 runs) | **56** | 16.7 ms | 33.3 ms | 50 ms | 3 to 5 of 460 | 42 | 4.8 ms |
| 390 wide phone, CPU slowed 4x (2 runs) | 59 | 16.7 ms | 16.8 ms | 33.4 ms | 0 to 2 of 485 | 37 | 5.1 ms |

The frame rate is capped at 60 by the display. No long task (over 50 ms) was recorded in any replay. The sky
only repaints while stars are easing to a new year, which is about 43 of every 60 frames. Speed is not the
problem with the sky.

### Other measured facts

- **Outside requests: the Map view makes them.** `#/sky` makes none, but opening `#/map` requests
  `https://tiles.openfreemap.org/planet` (HTTP 200), and zooming to a street address fetched 4 vector tiles from
  the same host in 4 seconds (`map.js` lines 20 and 34 also point glyphs there). This breaks the "no outside
  requests" rule. No other view contacts another host.
- **First open of the Map costs 3.05 MB more** (uncompressed): `roads.json` 2.08 MB, `maplibre-gl.js` 803 kB,
  `texas.json` 79 kB, `maplibre-gl.css` 66 kB, view code 29 kB. Points were on screen 2.5 to 3.0 s after navigation.
- **One profile downloads a shared bucket**: the Saronic profile fetched `data/company/45.json` (131 kB); Capital
  Factory fetched `data/investor/4.json` (265 kB). The largest buckets are 200 kB and 398 kB.
- **Switching views is fast once loaded**: 16 to 80 ms at 1440 on localhost for every view except the map.
- **Page errors, console errors, failed same-origin requests, "undefined" or "NaN" on screen: 0** in all 136 states.
- **The page itself never scrolls sideways**: `document` and `#main` scrollWidth equal clientWidth in all 136
  states. Sideways scrolling happens inside table boxes (section 2).
- **Menu**: 14 destinations in 5 groups. At 1024 wide the sidebar is 60 px of 14 icons with **0** visible labels.
- **Length**: at 1440 x 900 the views run 1.0 (sky, map) to 5.5 (coverage) screens; at 390 up to 7.9 (pulse, coverage).
- **Template**: 12 of the 14 destinations open with the same title-plus-sentence head; 4 add a row of stat
  cards and 5 a note box before any chart or table. The first chart or table row starts this far down:

| View | 1440 x 900 | 1360 x 768 | 390 x 844 | Table rows fully in the first screen (1440 / 1360 / 390) |
|---|---|---|---|---|
| Briefing | 312 px | 312 | 373 | |
| Startups | 429 | 429 | 629 | 10 / 7 / 3 |
| Investors | 510 | 510 | 712 | 8 / 4 / 1 |
| Capital flow | 552 | 552 (of 768) | **799 (of 844)** | no chart or table in the first phone screen |
| Co-investors | 488 | 488 | 706 | 1 / 0 / 0 |
| Industries | 332 | 332 | 468 | |
| Metro face-off | 440 | 478 | 702 | |
| Momentum | 344 | 344 | **902 (off the first screen)** | 8 / 6 / 0 |
| Coverage | 536 | 536 | 686 | 5 / 4 / 2 |
| Startup profile (first figure) | 617 | 617 | 678 | |
| Investor profile (first figure) | 514 | 514 | 576 | |

## 2. Defects

How these were measured. All 17 views were opened at 1440 x 900, 1360 x 768, 1024 x 768 and 390 x 844 (touch),
dark and light: 136 states. Overflow is `scrollWidth` against `clientWidth`. Clipping is an element whose
content is wider than its box with `overflow: hidden`. Collisions are overlapping glyph boxes of two separate
text runs (DOM) and of two `fillText` calls (canvas). Contrast is the computed text colour against the
background sampled from the rendered pixels behind it, one sample per distinct style, WCAG 2 formula.
Keyboard is a real Tab walk through every stop (dark, at 1440, 1024 and 390). Filters, search and the records
drawer were driven by hand in code at 1440 and 390 (filters also at 1024). Layout results were identical in
dark and light, so "both" below means measured in both. Rows marked "dark" were measured in dark only,
by an interaction script; nothing in them depends on the theme.

Found: **0** text collisions in the DOM, **0** label-on-label collisions on the sky canvas, **0** elements
poking past the viewport, **0** controls without an accessible name except the five noted. The defects are:

### Broken

| # | View | Width | Theme | What is wrong | Measured |
|---|---|---|---|---|---|
| 1 | Every view with filters (12 of 17) | 390 | dark | **All six filter menus open off the top of the screen. Filters cannot be used on a phone.** | Popover top −189 to −527 px, bottom −21 px, **0 px on screen**, for Years, Metro, Industry, Stage, Investor and Confidence, on startups, sky and map. `.pop` is `position: fixed; bottom: 76px` inside `#top`, whose `backdrop-filter: blur(8px)` makes the 56 px bar its containing block. |
| 2 | Search (every view) | 1440, 1024, 390 | dark | **Every search is padded with investors that do not match.** The "no match" message can never appear. | "zzqx" returns 10 results (Capital Factory, Y Combinator, …). "saronic" returns Saronic plus 9 unrelated investors. Same at 390, 1024 and 1440. Investors get `rank − 0.1`, so a non-match scores 8.9 and passes the `< 9` test in `app.js`. |
| 3 | Map | all | both | **Outside requests**, against the rule. | `tiles.openfreemap.org/planet` on open in every state; 4 tile requests after one Locate (1440, dark). |
| 4 | Night sky | 1440, 1024, 390 | dark | The front door opens on 2015 and replays for **7.65 s** before it shows today. During it the headline reads "733 tracked startups by 2015, $1.7B", while the metro counts under the horizon show today's totals (Austin 1,154) and "investors linked" stays at 1,773. | Year steps logged at 171 ms, then every 650 ms to 7,824 ms. Totals box is 594 px wide during the replay and 540 px after (jumps 54 px) at 1024 and up. |
| 5 | Startup profile | 1440 | dark | First "In context" line is malformed: "Has raised more than 100% of the 835 tracked Austin startups with a known amount." | On **9 of the 40** largest raisers' profiles. |

### Tables wider than their box (sideways scrolling inside the box)

Page never scrolls sideways; these scroll inside `.tbl-wrap` or `.xscroll`, with no visible cue that there is more.

| # | View | Width | Theme | Table px / box px (overflow) |
|---|---|---|---|---|
| 6 | Startups | 1360, 1024 | both | 1081 / 1046 (+35); 1051 / 906 (**+145**, Status column off screen) |
| 7 | Investors | 1360, 1024 | both | 1061 / 1046 (+15); 1031 / 906 (+125) |
| 8 | Co-investors | 1360, 1024, 390 | both | 1114 / 1046 (+68); 1114 / 906 (+208); 463 / 356 (+107) |
| 9 | Momentum | 1360, 1024, 390 | both | 771 / 714 (+57); 771 / 574 (+197); 450 / 356 (+94) |
| 10 | Investor profile, a 4-column table | **all four** | both | 800 / 742 (+58) at 1440; +138 at 1360; +222 at 1024; 699 / 356 (+343) at 390. Fourth header reads "Fir" at 1440. |
| 11 | Capital flow, region by industry | **all four** | both | 1123 / 1078 (+45) at 1440; +125; +265; 1123 / 324 (**+799**) at 390 |
| 12 | Capital flow, region by metro | 390 | both | 765 / 324 (+441) |
| 13 | Industries, metro specialization | 390 | both | 539 / 324 (+215) |
| 14 | Coverage, three tables | 390 | both | 394, 336 and 594 px in a 324 px box (+70, +12, +270) |

### Clipped text

| # | View | Width | Theme | What is wrong | Measured |
|---|---|---|---|---|---|
| 15 | Startups | 1440, 1360, 1024 | both | "What it does" is a 144 px column in a 1126 px table. | In the first 50 rows: **23 blank**, 26 of the other 27 cut by an ellipsis, **median 21 characters visible**. Full text only in a hover tooltip. Hidden entirely at 390. |
| 16 | Investors | 1440, 1360, 1024 | both | "About" column cut the same way. | 44 of 50 rows cut (45 at 1024). Tooltip only. |
| 17 | Map list | all | both | Street addresses cut, no tooltip. | 24 rows at 1440 and 1360, 32 at 1024, 8 at 390. |
| 18 | Investor profile | all | both | Company descriptions in the portfolio table cut, no tooltip. | 21 rows (23 at 390). |
| 19 | The Pulse | all | both | Award and company descriptions clamped to two lines, no way to expand. | 10 items at 1440, 8 at 390. |
| 20 | Metro face-off, Industries, Momentum, Co-investors, Capital flow | 390 | both | Bar labels cut ("Dallas–Fort W…"). | 7, 4, 4, 2 and 1 labels. |
| 21 | Industries treemap | all | dark | Tiles with no visible label at all (name only in `aria-label`). | **4 of 15** tiles at 1440, 1360 and 1024 (Cybersecurity, Semiconductors, Agtech, Edtech at 1440); **8 of 15** at 390 (also Fintech, Space, Mobility, Proptech). |
| 22 | Night sky | 1440, 1024, 390 | dark | Stars are drawn through the name labels. | Labels with a star inside their text box: 4 of 12 at 1440, 8 of 11 at 1024, **3 of 3** at 390. |
| 23 | Night sky | 390 | both | "$100M" axis label starts at x = −1.9 px. | Cut by 2 px at the left edge. |
| 24 | Phone panel heads | 390 | dark | The "Table CSV Embed" links take 131 of 324 px, so chart captions wrap in a 177 px column. | Up to 9 lines (Capital flow), 8 (Industries), 5 (Metro face-off). |

### Low contrast (needs 4.5:1; large text 3:1)

| # | View | Width | Theme | What | Ratio |
|---|---|---|---|---|---|
| 25 | One story | 1440, 1360, 1024 | both | Story steps that are not the active one, 18 px body text | **2.52:1** dark, **2.04:1** light |
| 26 | Startup profile | all | light | "Verified" badge, 11.5 px | **3.33:1** |
| 27 | Night sky, Momentum (Map uses the same slider) | 1440, 390 | dark | Focus mark on the year slider and the weight sliders: a 3 px halo at 45% opacity | **2.69:1** (needs 3:1) |
| 28 | Industries | 1360 | dark | Count inside a treemap tile, 12.5 px | 4.12:1 |
| 29 | Every view | 1440, 1360, 1024 | light | "⌘K" hint, 11 px | 4.40:1 |
| 30 | Map | all | light | Metro labels on the map (10 or 11 labels) and the count in the list tab | 4.44:1 and 4.40:1 |
| 31 | Startups, Momentum, The Pulse | 1440, 1360, 1024 | light | "Likely" badge, 11.5 px | 4.49:1 |
| 32 | Every view | all | both | Text under the 12 px floor in DESIGN.md | 11 px "⌘K"; 11.5 px badges and map labels; 11 px x 9 on Capital flow; **10.5 px** labels on the phone bottom bar |

Dark theme is otherwise clean: no other text below 4.5:1 in any dark state.

### Keyboard and touch

| # | View | Width | Theme | What is wrong | Measured |
|---|---|---|---|---|---|
| 33 | Night sky | all | both | **No star can be opened from the keyboard.** | The canvas has no `tabindex` and only `onclick` and `onpointermove`. 2,966 points, and the name-and-amount tooltip, are pointer only. Search and the dock lists are the only other way in. |
| 34 | Industries | all | both | The 12 small line charts answer only to a pointer. | `div.linebox` x 12: hover tooltip and click-to-set-year, not focusable. |
| 35 | Momentum | 1440, 390 | dark | The key to the five-colour "What drives it" bars exists only as a hover tooltip. On a phone the bars are not shown at all. | 25 bars x 5 segments, 130 x 6 px; 0 swatches or legend on the page. |
| 36 | Momentum | 1440 | dark | The five weight sliders have no accessible name. | Each `<label>` also wraps an `<output>`, so it labels that; the sliders are announced as "30", "25", "15". |
| 37 | Records drawer | 1440, 390 | dark | Not a dialog and does not hold focus. | No `role` or `aria-modal`; the page behind is not inert; Tab leaves the drawer after 84 stops and lands on "Skip to content". Escape closes it and focus returns correctly. It shows 80 of 2,966 records at a time. |
| 38 | Capital flow | 1440, 1024, 390 | dark | 288 Tab stops (273 at 390) on one page (70 arcs, 192 matrix cells). | Next longest: Map 150, Industries 144. |
| 39 | Sidebar | 1024 | dark | 14 icons, no labels. | 0 of 14 labels visible; targets 39 x 38 px. |
| 40 | Phone controls | 390 | both | Under the 44 px minimum DESIGN.md sets. | Search 40 px high; Filters 71 x 40; theme 36 x 40; home mark 28 x 28; sky metro buttons 68 x 39; tabs 28 to 39 high; 18 metro chips 32 high; "Table / CSV / Embed" 33 x 20; "Locate" 40 x 19; checkboxes 15 x 15. |

### Unknown shown as blank, and numbers that do not meet

| # | View | Width | Theme | What is wrong | Measured |
|---|---|---|---|---|---|
| 41 | Startups | 1440 | both | Unknown is an empty cell, not the word. | 30 empty cells in the first 50 rows, 23 of them descriptions. Investors: 11 empty of 400. |
| 42 | Startup profile | 390 | dark | The money is 2.9 screens down. | "Equity raised" sits at y = 2,098 px; the usable screen is 728 px. |
| 43 | Sky, Investors, Capital flow | 1440 | dark | Investor counts differ by view with nothing on screen to reconcile them. | Sky "1,773 investors linked"; Investors 175 + 614 + 1,025 = 1,814; Investors "3,918 links"; Capital flow 2,278 placed + 1,113 unknown = 3,391. For the data stream to explain or fix. |

## 3. What a Texas VC gets from each view in 30 seconds

Judged from the first screen at 1440 x 900 and at 390 x 844, reading only what is on screen.

| View | In 30 seconds |
|---|---|
| Night sky `#/sky` | After an 8 second replay: three columns of dots (Austin, Dallas–Fort Worth, Houston), 2,966 tracked, $62.1B, and the names of the dozen largest raisers. All of which a Texas VC already knows. **Nothing new.** |
| Map `#/map` | The same three totals, the same dots on a map, and a list of the largest raisers with street addresses. **Nothing new.** |
| Briefing `#/insights` | The one view that says something: $17.5B raised in the two years to Oct 13, 2026 against $10.1B before; Dallas–Fort Worth at 40% of rounds, up from 28%; Austin down to 31% from 40%. But it is third in the menu, every statement has the same weight, and four cards fit on the first screen. |
| Startups `#/startups` | The ten largest raisers in a table, with descriptions cut to about 21 characters. **Nothing** a spreadsheet would not show better. |
| Investors `#/investors` | A ranking led by Capital Factory (243), Y Combinator (92), Silverton (86), built from portfolio pages and news, so it favours firms whose pages were read. A VC looks up their own firm and leaves. |
| Capital flow `#/flow` | Two real numbers in the stat cards: 50% of placed investor links come from outside Texas, and $42.0B of rounds name no investor. The chart is below them; on a phone no chart is on the first screen. |
| Co-investors `#/network` | Opens on Capital Factory, an accelerator. **Nothing**, unless the VC finds the picker and chooses their own firm, and then a useful list of who they share deals with. |
| Industries `#/industries` | AI and software 938, health and bio 753, and 285 not classified. A grey treemap of counts. **Nothing new.** |
| Metro face-off `#/metros` | Austin 1,154 startups and $28.6B, Dallas–Fort Worth 887 and $19.1B, Houston 654 and $12.2B. One thing worth a second look: Houston leads on federal and state awards ($815M) and on investors based there (56). |
| Momentum `#/momentum` | A list of 25 names with a score (ICON 85, Venus Aerospace 80.5, Island 79.5). The page's own verdict on the score is "Does it work? Partly." A watch list with a caveat; on a phone the sliders come first and the list starts off screen. |
| The Pulse `#/pulse` | The nearest thing to a Monday view: Base Power $500M on Dec 21, Giga Energy $465M, each with investors and a source link. But nothing marks what is new since the last visit, Form D ends Oct 13, and one row ("Mavria, $130M, Pre-seed") reads like an error. |
| Stories `#/stories` | Five headlines, each with one number (50% outside money, 300 defense and space startups, 53 chip startups). One fact per card. |
| One story | One finding stated plainly: 78% of rounds with a placed investor had one from outside Texas, 95% for rounds of $50M and up. It takes 2.8 screens of scrolling, and the first chart is two bars of equal length. |
| Coverage `#/coverage` | The most honest number on the site and the most damaging: checked against two outside lists it had 5 of 49 and 17 of 38 names. A VC learns how far to trust everything else. |
| About `#/about` | Definitions. **Nothing**, as expected. |
| Startup profile (Saronic) | $1.5B raised, founded 2022, six investors, a dated timeline with sources, and why it counts as Texan. Good for a lookup. The first context line is malformed, and on a phone the money is 2.9 screens down. |
| Investor profile (Capital Factory) | 243 tracked Texas startups, 55% in Austin, a breakdown by industry, and how its portfolio page was read (958 companies found, 243 tracked). Useful for checking one's own firm; the portfolio table needs sideways scrolling at every width. |

Count: of 17 views, 6 give a VC nothing in 30 seconds, and only the Briefing and The Pulse come close to
"what should I know".

## 4. The five things I would never come back for

Most damaging first.

1. **It shows me the data and tells me nothing.** The front door spends 7.65 seconds animating dots and ends on
   three totals and a dozen names I already know. The one view that states findings is third in the menu and
   looks like the other eleven: 12 of 14 destinations are the same head, cards, note and table, with the first
   real content 312 to 552 px down the page. Six of 17 views give me nothing in 30 seconds.

2. **The two tools I would reach for first do not work.** Search pads every query with investors that do not
   match, so I cannot tell whether my firm is missing or found. On a phone all six filters open off the top of
   the screen, with 0 px visible, on every view that has them.

3. **I cannot trust what I am reading.** Coverage says the tracker held 5 of 49 and 17 of 38 names on lists it
   did not use. In the first 50 startups, 23 have no description and the rest are cut to 21 characters. Nine of
   the 40 largest raisers "raised more than 100% of" their metro. A $130M pre-seed sits in the feed. Investor
   counts differ from view to view with nothing to reconcile them.

4. **There is no reason to open it again next Monday.** Nothing marks what changed since my last visit. The
   Pulse is a flat list whose equity filings stop on Oct 13 while the page is dated Dec 28. The sky replays the
   same eleven years on every load.

5. **It is finished only at 1440 wide with a mouse.** At 1360 and 1024, common laptop widths, four main
   tables are wider than their boxes, and at 1024 the Status column is off screen and the sidebar is 14
   unlabelled icons. On a phone the Momentum list starts off the first screen, a profile's money is 2.9 screens down and
   8 of 15 treemap tiles have no label. No star in the sky can be opened from the keyboard. And the Map calls
   an outside tile server, which the project's own rules forbid.

## What is sound and should be kept

No page errors in 136 states. No sideways scrolling of the page. No text collisions. Dark theme text contrast
passes everywhere except dimmed story steps and one treemap tile at 1360. The sky holds 60 frames a second, 56 on a CPU slowed four times. Ten
same-origin requests on first load. The stat card tested opens its records (2,966, matching the headline), Escape closes
the drawer and focus returns. A skip link is the first Tab stop. Views switch in about 0.1 s or less.

## How to reproduce

Scripts are in `/tmp/claude-0/s/164913626115/scratchpad/bwork/` (a scratch folder that can be cleared):
`perf.py` (load, timing, frames), `audit.py` with `audit.js` (the 136-state audit; results in `audit-all.json`),
`canvas.py` and `sky2.py` (canvas labels, replay), `extras.py` (fold, drawer, focus marks, tables),
`phone_filters.py` (filters and search), `outside.py` (other hosts), `last.py` (profile wording).
Extra screenshots are in `baseline/extra/`: the sky one second after load, the phone filter bug, the search
bug, the records drawer, and second screens of each view at 1440 and 390.

Not measured: real phones or Safari and Firefox (Chromium only); screen reader output beyond accessible names;
text drawn by MapLibre on the map canvas at street zoom; the light theme for the interaction rows marked "dark".
