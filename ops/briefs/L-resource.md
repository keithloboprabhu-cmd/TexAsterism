# Stream L: rows whose source we should not have read

`tools/robots_audit.py` tested all 4,214 source pages against each site's robots.txt. `ops/research/resource_list.csv`
lists every row resting on a page its site closes (`disallowed`), on a site that refuses our reader outright
(`refused robots.txt`), or, for investors, on nothing better than a search result's title. The rule is: stay out, and
no fact rests on a title. Read RULES.md and docs/COLLECTING.md first.

For each row find another public page that we may read and that states the same facts: the company's or investor's own
site first, then a press release wire or news site that lets us in. Read only with
`python3 tools/fetch_page.py URL --text`; if it refuses, that page is closed to you. No other reader, no mirror, no
cache, no archive copy of a refusing site. Search results help you find a page; they are never the source.

- Found: replace `source_url`, `source_name`, `source_date`, `retrieved_at`, and correct every field to what the new
  page says. Where it does not state a field (an investor, a stage), blank that field. `amount_kind` is equity only
  when the page says equity or venture or names a priced stage.
- Not found: remove the row, unless other sources in the database already carry the same fact.
- Investors: the city must come from the investor's own site or another page we may read; otherwise blank city and
  state, keep the investor.
- `docs/notes/AGENT_BRIEF.md` told collectors to use another reader and allowed facts from search text. Rewrite it to match
  this rule and docs/COLLECTING.md. Add a test that runs `rule_for` in tools/robots_audit.py on made-up rules.
- `tools/investor_outcomes.py` says "read, listed under its program" for 12 investors when the real reason is that the
  investor's id differs from the file's or that no file was kept. Find each true outcome and make the tool say it.
  Three of them (Softeq, Hewlett Packard Enterprise, First Bight) were read through another reader after ours was
  refused: confirm no row in data/curated came from those pages, and mark them "site refused us".
Log every row in `ops/research/resource_log.csv`: file, line, name, result (re-sourced / fields blanked / removed), old
and new source, what changed. Run the validator, the pipeline tests and `robots_audit.py` at the end. Commit small
steps to `stream/resource`. An independent checker will read a sample of the re-sourced rows.
Final message under 200 words: counts by result, dollars and links lost, what you doubt.
