# Stream I: rebuild the front of the site on the winning design

Three critics judged three designs without knowing who built them. Almanac won with both finished reviewers
(51 and 49 of 60; the others scored 37 and 41, 37 and 36). This folder already holds Almanac merged onto the
corrected data. Make it the real site: keep what won, take the best of the other two, fix every bug below.
Read RULES.md, D-slice.md (its interface rules still hold), `ops/slice/almanac/NOTES.md`, `ops/truth/ui-baseline.md`,
and the full reviews in `/tmp/claude-0/s/164913626115/scratchpad/critics/` (investor.md, visitor.md; reporter.md if
it has arrived). The rival designs are at `/home/user/slice-instrument` and `/home/user/slice-observatory` (read only).

## Keep, untouched in spirit
One claim in large type over the empty west; only the subject lit; "Count them", where the same stars leave the sky
and line up; the request as a sentence with a running count under each part; one mark for each round in the dossier.

## Take
1. From Instrument: compare two or three investors side by side with the companies they share, by name; a "Newest
   rounds" list with dates on or just under Tonight; every total opens its records; the warm printed light theme.
2. From Observatory: a startup's raises climbing a dated line under its star; the figures under the city names, in
   the colours of their marks, when the finding is about metros (or the equivalent for its groups); swipe between
   findings on a phone; stars open in place on Tonight, without dropping the claim; "lead in 27 of the 37 rounds
   that name a lead" as the lead rate, never a share of rounds that name none.
3. Dark always, unless the reader has chosen light here before. Do not follow the device setting.

## Make
4. **Headline.** A finding will gain `headline` (a sentence of at most 90 characters, written by the engine) and
   `terms` (short explanations of words such as Form D used in it). Show `headline` in large type and `finding`
   word for word under it at reading size. If `headline` is missing, show `finding` as today. Never write or
   shorten one in code. Explain Form D in a few words on the first screen, wherever it is first used.
5. **Cite this**, on every finding, dossier, startup page and Explore answer: one press copies the sentence, its
   numbers, how it was counted, the sources, the date of the data and a link back to this exact state. Confirm in
   place. It must work without the clipboard permission (select the text instead).
6. Money of unstated kind (`kind === 'undisclosed'`, announced) stands beside equity as its own openable figure
   wherever an equity total appears, never inside it. See `core.js` `unstated` for the rule.
7. The old street map page called a tile server on another host. The merged map must make no outside request.

## Bugs to fix (each needs a browser check in tests/e2e/browse.py where a machine can see it)
- Startup page of Saronic at 390 px scrolls sideways by 443 px. Check the ten startups with the most rounds.
- Explore, "Replay the years", wait, "Color by industry": the sky stays at 2018 with no year shown and the totals
  still say today; it survives reload.
- Totals on one screen disagree: "Austin seed rounds in 2025" shows 5,193 rounds and then "892 of 7,571";
  "backed by LiveOak Ventures and Silverton Partners" shows 2,966 above and "1,995 of 5,632 tracked startups" below.
- LiveOak dossier says 35% AI & software in one place and 27 of 49 in another, and prints "ai & software".
- "194 of 345" opens 345 rows with nothing marking the 194. Mark and count them. Newest or largest first, never
  "$0" first; say what $0 means.
- After a request, stars that do not match still outshine the ones that do.
- 360 px wide: the next arrow drops to a second row. Phone: Explore spends 270 of 740 px on controls before the sky;
  the search hint in records is cut; "All of Texas" covers a star's name; "VoltaGrid" runs into "Equity raised".
- "robot companies in Dallas" drops "robot". Singular and plural forms must both be read (`site/js/ask.js`, with
  tests in tests/ask). "is the market good" and nonsense must not answer with every startup.
- "Measure it" on a finding with one bar and nothing to compare it to: remove it. Offer the counted view only when
  there is a count or a comparison to see.
- Counted fund marks open nothing. Opening a star from the keyboard loses your place. Escape then Back reopens the
  star. The last page of Tonight keeps the caption "Lit: the startup this is about". The pager shows six dashes and
  says "1 of 5". Stars sit behind the sentence on some findings. The dark map burns the big cities to white blots.
- Explore and the dossier opened cold take over a second. First load under a second is the rule: measure at a
  throttled 10 Mbit with a local server and say what you got.

## Not yours
The insight engine (`pipeline/wildcatter/insights.py`), the data, Issues and Data page redesigns, and features not
named here. If `insights.json` changes under you, that is expected: design for three to six findings, one, and none.

## Deliver
Small tested commits on `stream/tonight`. All four browser suites pass (`--only desk|phone|light|none`, run side by
side), plus the pipeline and ask tests. Screenshots at 1440 and 390, dark and light, of: Tonight, Tonight counted, an
opened finding, Explore after "Houston energy startups that raised over $5M since 2024" in each lens, a startup
card with its climbing line, the dossier, the comparison. Put them in
`/tmp/claude-0/s/164913626115/scratchpad/tonight/` and look at every one yourself before you finish.
Final message under 250 words: what changed, what you measured, what is not done, what you doubt.
