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
| Ink, second, third | `#eef0f6` `#a9b0c0` `#838b9e` | `#0f131d` `#454d5e` `#626a7b` |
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
