# Stream J: findings worth coming back for

Two critics were asked "what did you learn that a spreadsheet could not have told you?" and the honest answer was
almost nothing. The gates are right; the questions are not good enough yet, and the sentences are too long to say
aloud. Read RULES.md, C-insights.md, `ops/insights/SCHEMA.md`, `ops/insights/rejected.csv` and
`pipeline/wildcatter/insights.py`. You own the engine and its tests, nothing under `site/js` or `site/css`.

## 1. A headline for every finding
Add `headline`: one sentence of at most 90 characters, true on its own, no brackets, filled from a template with
computed values like `finding`. It may leave out a condition only if the sentence stays true and `finding` states the
condition. A single fact may not sound like a comparison. Add `terms`: for each specialist word used (Form D, SBIR or
public award, lead, first sale), a plain explanation of at most 15 words. Update SCHEMA.md. The existing check that
every number in a sentence is reproduced by its record lists must also cover headlines.

## 2. Better questions
Ask what a partner at a Texas fund would act on, a reporter would write up, or a founder would use, and that needs
records from several sources joined together. Starting ideas; add your own and drop weak ones:
- When an investor from outside Texas makes its first tracked Texas deal, which Texas investors are beside it?
- Which Texas investors' first cheques are most often followed by a later round led by someone else, or by any
  later round, against other investors of the same type and years (fair in time: same follow-up window for each)?
- How long do Texas startups go between tracked raises, by stage and sector, and who is inside that window now?
- Which startups raised on Form D with no announcement in any source we read (the quiet money), and how much is it?
- What share of rounds in each metro or sector include no Texas investor, only where the headquarters of every named
  investor is known? Say how many rounds that leaves.
- After an accelerator or program, what share have a tracked raise within 24 months, for programs with 20 or more
  Texas companies and full follow-up? Compare only like with like and say what selection does to it.
- Which public award winners later raised equity, how long after, and who invested?
Every candidate goes through the same gates as before, unchanged: 1.5 times or 10 points; 20 records a side; not noise
after correction for every comparison tried, old and new; holds on Form D alone where that applies; holds without the
largest round; fair in time; a critic would repeat it. Do not loosen a gate or pick thresholds after seeing results.
Decide each question's definition in docs/DECISIONS.md before you compute it. Log every rejection. If little survives, say
so: an honest small number is the result. Names of private people never appear.

## 3. An order for Tonight
Add `rank` with a stated rule fixed in advance (for example: tested comparisons, then facts that name who or what,
then new since the last build), at most two from one family in the first six. Put the rule in SCHEMA.md.

## Deliver
Small tested commits on `stream/insights`. All pipeline tests pass; the shuffle test is run again and reported.
`build-db` works with no network. Do not commit `site/data` other than insights files. Someone else will recompute every
shipped number from the raw tables without seeing your code, so record definitions precisely.
Final message under 250 words: tried, shipped and rejected; every shipped headline; which you trust least and why.
