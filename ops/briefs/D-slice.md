# Stream D: one perfect slice, three competing designs

Three designers each build a different, working Tonight and Explore. Critics who did not build will judge them.
Read ops/briefs/RULES.md, docs/DESIGN.md, `ops/truth/ui-baseline.md` (what is wrong today, measured),
`ops/insights/SCHEMA.md` (the insight records) and `ops/ask/GRAMMAR.md` (the Ask parser) first.

## What every design must do
1. **Five destinations, not thirteen:** Tonight, Explore, Investors, Issues, Data. Old links keep working.
   For the slice, build Tonight, Explore and one investor dossier fully; the other two may be the existing
   pages regrouped. No feature may be lost: say in your notes where each old view now lives.
2. **Tonight.** The night sky with three to five insights from `site/data/insights.json`, each lit in the sky as
   the stars it is about. One sentence each. Opening one shows evidence, method, sample size and doubts, and
   opens its records. A Texas VC should learn something true and checkable in 30 seconds.
3. **Explore: one set of results, many lenses.** Whatever is selected can be seen as sky, map and table (build
   these three; add timeline, money or people only if they are finished). Switching lens keeps the selection.
   The Ask bar (`site/js/ask.js`) drives it: the request is shown as editable filters, and the part it could
   not read is named. The answer to a request is something you watch happen in the sky.
4. **One investor dossier** reached from a star, a row or a search: activity by year, sectors, metros, share of
   its named rounds it led (with the share of rounds that name a lead), repeat partners, first and latest
   tracked deals, and what became of the companies.
5. **The sky is extraordinary.** Dark by default, deep and calm, still a precise chart (x = metro west to east,
   y = equity raised on a log scale, brightness = recency, ring = exit). In the light theme it is a printed star
   atlas, not a scatterplot on white. Zoom from Texas to a metro to one company with no page change. Colour
   by industry on request. Every star is a real record; nothing is decoration.

## Know before you start
- The data in `site/data` is the last good build. Corrections and new research will replace it, so numbers will
  change and some findings may go. Never write a number or a finding into code or copy: read it from the data,
  and design for three to five findings, for one, and for none ("nothing cleared the bar this week" is honest).
- Of 342 findings tried, 12 shipped: 3 tested comparisons and 9 single facts. Show which kind each one is.
- A new amount kind is coming: money whose source never says equity or debt ("undisclosed"). It must be able to
  stand beside equity as its own figure and never inside it.
- Keep and carry over what the owner has asked for: the hairline Texas mark, and constellations drawn when a
  filter leaves few enough stars (`figures()` in `site/js/views/sky.js`), with the honest note when there are too
  many. Lines there mean "these match", never a partnership.
- `ops/truth/ui-baseline.md` lists 43 measured defects. Your design must not contain any of them. The map must
  not call an outside tile server, the sky must not make people wait eight seconds to see today, and every star
  must be reachable from the keyboard.
- Install nothing outside your folder, push nothing, start no other agents, and do not look at the rival designs.

## Interface rules
- One main thing per screen. Remove stat cards unless a number is the point. Remove boxes before adding lines.
- Everything else is one step away by selection, hover, a key or the command bar.
- Names and numbers are never cut off: show fewer columns and let people add more.
- The back button always works and every state has a link. Fast by keyboard. The phone layout is designed for a
  thumb, not squeezed.
- Keep out: bento grids, gradient text, glass, glowing orbs, card walls, an icon for everything, chat bubbles,
  "AI-powered" labels, motion that does not explain a change.
- Gold is startups, blue is investors and actions. Inter is the typeface. Plain JavaScript, no framework,
  no outside requests, first load under a second.

## The three starting points (yours is named in your message; make it your own)
- **Observatory.** The sky fills the screen. Tonight's findings are a short column of sentences at its edge;
  choosing one dims the rest of the sky and draws its stars together. Lenses are a quiet switch on the stage
  itself. The chrome almost disappears.
- **Almanac.** Tonight reads like a dated page of an almanac: one sentence in large type set over the sky, and
  each finding is a plate you step through, the sky rearranging between plates. Explore is a workbench under
  a request written as a sentence of editable parts.
- **Instrument.** Built for the keyboard and for returning every Monday. The sky is a fixed stage; a single
  reading column beside it changes with the selection. Lenses are number keys. Everything is a selection that
  can be named, linked and compared.

## Deliver
- Commits on your branch. `ops/slice/<your-name>/NOTES.md`: the idea in five sentences, where every old view
  went, what you measured (first-load bytes and time, no sideways scroll at 1440, 1360, 1024 and 390, both
  themes), and what you would steal from a rival if you could.
- Screenshots of Tonight, an opened insight, Explore after an Ask request in each lens, the dossier, at 1440 and
  390 in both themes, in `/tmp/claude-0/s/164913626115/scratchpad/slice/<your-name>/`.
- `python3 tests/e2e/browse.py` may need updating for the new routes; keep it passing.
