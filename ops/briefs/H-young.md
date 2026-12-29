# Stream H: young Texas startups

Folder `/home/user/ast-data`, branch `stream/data`. Read ops/briefs/RULES.md and docs/COLLECTING.md first.

On two outside lists of early Austin companies the site tracks 7 of 49 and 5 of 42. It is strong on funded firms and
weak on young ones. Find Texas startups founded or first funded since 2021 that are not yet tracked.

**Never open, search for, or use the four held-out lists** named in docs/COLLECTING.md, or any page about them:
MassChallenge Austin 2019, Deloitte Fast 500, Tech Tribune Best Tech Startups in Houston, Opportunity Austin A-LIST
Awards. They measure coverage, and are worthless once used. Do not look in `data/labels/heldout_*.csv`. If a page
turns out to be about one of them, close it and record nothing from it.

## Sources, best first
1. Local startup news 2023 to 2026, which names a company, its city and what it did: Silicon Hills News (robots.txt
   allows it again), InnovationMap Houston, Dallas Innovates, Startups San Antonio, Austin Inno only if open.
2. Accelerator, incubator, pitch-event and university cohorts 2022 to 2026 not already in data/curated/programs.
   Student contests are `student_competition`.
3. Investors' own announcements of first cheques into Texas companies.

Fetch with tools/fetch_page.py, honour refusals, at most one request at a time per host. Keep to about 400 pages.
Search `data/wildcatter.duckdb` (read only) by name first, and spend effort on companies it does not have or holds as
UNCONFIRMED for want of a location.

## What to record
Use the existing files and columns, in new files named `*_young_2026.csv`. A row needs a page that was read, which
names the company and shows it is a startup: a raise, a cohort, a spinout, a venture-backed launch. A mention in a
feature is not enough. City and state only when the page says the company is based there. Money rules are in
docs/COLLECTING.md: kind only in the page's words, this round and not a total, the day if given. Descriptions in your
own words. Nothing personal.

## Deliver
Validator and tests pass; `build-db` run to measure; commit files and `ops/research/young_2026_log.csv` (page, date,
companies found, new). Do not commit `site/data`. Draw nothing for the checker: that is done independently. Final
message under 150 words: pages read, companies recorded, how many are new to the database, tracked before and after.
