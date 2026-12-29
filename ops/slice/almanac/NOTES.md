# Almanac: design plan and notes

## The idea in five sentences
1. The stars are the evidence: every finding is first lit in the sky as the startups it is about, then the same
   stars leave the chart and stand in ranks so the finding can be counted.
2. Tonight is one dated page: one sentence in large type over West Texas, where the sky really is empty, with
   Austin, Dallas–Fort Worth and Houston rising on the right.
3. You turn plates with the arrow keys or a thumb, and each turn names the next question, so the page has an end:
   the last plate says how many questions were tried and how few cleared the bar.
4. Explore is a request written as a sentence, and under each part of it stands the number of records still left
   after that part, so an empty answer shows which word emptied it.
5. Sky, map and table are one set of stars in three arrangements on one canvas; the selection never changes hands.

## Position
- **Precision carries the almanac, not costume.** Inter only. No paper texture, serif, ornament, roman numerals.
  What is borrowed from an almanac is that a page has a date, one subject, exact figures, and a next page.
- **The empty west is the margin.** Metros keep their true west-to-east order and the gaps between them follow
  longitude, so the left third holds few stars. The sentence is set there. Type and chart share one sheet.
- **Nothing in the sky is decoration, including the Milky Way.** The faint haze is the density of the tracked
  startups themselves, summed. In the light theme the same field prints as stepped isophotes, the way a printed
  star atlas draws the Milky Way, and stars are ink discs with a paper hairline where they overlap.
- **One vocabulary of marks.** Gold point: a startup. Blue diamond: an investor or a fund. Ring: an exit. A lit
  mark is counted; a faint one is the rest. The same marks count things on Tonight and in the dossier.

## Tokens
| Role | Night | Print |
|---|---|---|
| Ground | `#06080f` | `#f8f9fb` |
| Raised surface | `#0d111b` | `#ffffff` |
| Ink, second, third | `#eef0f6` `#aab1c1` `#868ea1` | `#0f131d` `#434b5c` `#5f6778` |
| Hairline | `#1d2331` | `#d9dde5` |
| Startup gold | `#f3b765` | `#8a4d06` |
| Investor and action blue | `#8aa2ff` | `#2f50c8` |

Type: Inter. The sentence is 30 to 46px at weight 420, set by its length; reading text 15px; labels 13px; nothing
under 12px. Left aligned everywhere. Line length under 66 characters in reading columns.

## Layout
```
Tonight, 1440                                          Phone
+------------------------------------------------+     +----------------+
| mark  Tonight Explore Investors Issues Data  / |     | mark        /  |
| Monday, December 28, 2026                  $1B |     |      sky       |
| One sentence in       .      . * .    . *      |     |                |
| large type over     .   .  .::*::. .:*:.  $10M |     | date, 1 of 5   |
| the empty west           . .:::::. .:::.       |     | sentence       |
| [Count them]              .::::::..::::.  $1M  |     | [Count them]   |
| 1 of 5   Next: whose last raise ...            |     | <  1 of 5   >  |
|      El Paso  Lubbock   Austin  DFW  Houston   |     | five words     |
+------------------------------------------------+     +----------------+

Explore
| Startups   in Houston   in Energy   raised over $5M   since 2024   and…  |
| 2,966      654          139         58                25                 |
| 25 startups, $1.2B                               Sky  Map  Table         |
|                        the chosen lens, full width                       |
```

## Checked against the generic default
- A "hero, stat row, cards" front page was the default; there are no stat cards and no cards at all.
- Chips under a search box were the default for a request; the sentence with a count under every part replaces them.
- A right-hand evidence drawer was the default; opening evidence rearranges the sky instead, and the words stay put.

## Where every old view went
| Old view | Now |
|---|---|
| Night sky `#/sky` | Explore, Sky lens. Filters, pinned investors and years in old links are carried over |
| Startups `#/startups` | Explore, Table lens, with columns to choose, sort and CSV |
| Overview `#/overview` | Tonight |
| Map `#/map` | Kept whole as "Street map" under Explore; the Map lens is the same result set at state and metro scale |
| Industries, Metros, Momentum | Under Explore, same addresses |
| Investors `#/investors` | Investors |
| Investor profile `#/investor/<id>` | The dossier, same address |
| Co-investors `#/network`, Capital flow `#/flow` | Under Investors, same addresses |
| Pulse, Briefing `#/insights`, Stories | Under Issues, same addresses |
| Coverage, About | Under Data, same addresses |
| Startup profile `#/startup/<id>` | Same address, reached from a star, a row or search |
| Command palette (Ctrl K) | "Search or ask" (`/` or Ctrl K): startups, investors, pages, or a request |

The older pages keep their content and wear the new shell and tokens. They have not been redesigned.

## Measured
On a shared machine, Chromium, local gzip server, no network delay added. Real visitors will be slower.

- Tonight, first load: 191 KB sent in 11 files, first paint about 0.1 s, page and sky ready in 0.6 to 0.8 s.
- Explore opened cold: 982 KB, ready in 1.0 to 1.4 s, because it needs `core.json` (754 KB gzipped). The sky is drawn
  from the small file while that arrives. The dossier, 967 KB and 1.0 s. **Both miss "under a second".**
- After Tonight is drawn, `core.json` is fetched while the page is idle, so going on to Explore does not wait for it.
- No sideways scroll at 1440, 1360, 1024 and 390, in both themes, on nine states of the new pages.
- Text is at least 12px on every page in the check. Computed contrast is at least 4.5:1 on 12 pages in both themes.
  That covers page text only: labels drawn on the canvas were worked out by hand, and the third ink over the
  darkest isophote in the light theme is 4.1:1, so chart labels use the second ink (6.3:1) there.
- Turning a plate drew 20 to 43 frames in 0.9 s, with a longest gap of 75 to 184 ms. That is without a graphics
  card on a busy machine, but it is **not smooth here** and needs a look on a real phone.

## What I would steal
I have not looked at the rivals; this is from their one-line briefs.
- From Observatory: all of tonight's findings visible at once. Mine asks for a turn to see the second.
- From Instrument: naming a selection and comparing two. Mine can hold a request in a link but not beside another.

## Unfinished
- `site/js/views/sky.js` and `site/js/palette.js` are no longer loaded by anything and can be deleted.
- Capital flow, Industries, Metros, Momentum and the Issues pages are still the old designs inside the new shell.
- A phone reads the sky by tapping; stars closer than a fingertip need a zoom first.
