"""One line for every Texas investor on the site: did we read its portfolio page, when, and what did it give us.

    PYTHONPATH=pipeline python3 tools/investor_outcomes.py      # writes ops/research/investor_outcomes.csv

"New" is strict: tracked Texas startups that no other source we read names, only this investor's page.

What happened to a page comes from the logs in ops/research. A row in portfolio_by_hand_log.csv was written after
the others and wins. "read, list not kept" means the page was read and its rows were left out on purpose; the note says why.
"""
import collections, csv, glob, json, os
import duckdb
from wildcatter.names import slugify

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
read = lambda p: list(csv.DictReader(open(p, encoding="utf-8", newline="")))
WORDS = {"ok": "read", "no_portfolio_page": "no public list found", "blocked": "site refused us", "site_down": "site did not answer",
         "not_kept": "read, list not kept"}

core = json.load(open("site/data/core.json"))
cols = {k: n for n, k in enumerate(core["investors"]["cols"])}
log = {}
BY_HAND = "ops/research/portfolio_by_hand_log.csv"
for p in [p for p in sorted(glob.glob("ops/research/portfolio_*_log.csv")) if p != BY_HAND] + [BY_HAND]:
    for r in read(p):
        if p == BY_HAND or r["id"] not in log or r["status"] == "ok":
            log[r["id"]] = r
other_name = {slugify(r["alias"]): slugify(r["name"]) for r in read("data/curated/investor_aliases.csv")}


def outcome_of(vid, rows, r):
    if rows:
        return "read"
    if not r:
        return "not visited"
    if r["status"] == "ok":   # read, yet no list under this investor: say which of the two known reasons it is, never guess
        assert os.path.exists(f"data/curated/programs/{vid}.csv"), f"{vid}: read, but no list is held; say why in {BY_HAND}"
        return "read, listed under its program"
    return WORDS[r["status"]]
con = duckdb.connect("data/wildcatter.duckdb", read_only=True)
seen = collections.defaultdict(set)
for cid, src in con.execute("SELECT e.company_id, e.source FROM analytics.company_evidence e JOIN analytics.company c USING (company_id) "
                            "WHERE c.tracked AND c.label IN ('VERIFIED', 'LIKELY')").fetchall():
    seen[cid].add(src)
out = []
for v in core["investors"]["rows"]:
    if not v[cols["tx"]]:
        continue
    vid = v[0]
    held = next((s for s in (vid, other_name.get(vid)) if s and os.path.exists(f"data/curated/portfolio/{s}.csv")), vid)   # the file may carry the firm's other name
    f, src = f"data/curated/portfolio/{held}.csv", f"portfolio:{held}"
    rows = read(f) if os.path.exists(f) else []
    r = log.get(vid)
    here = [c for c, s in seen.items() if src in s]
    out.append({"investor": v[1], "id": vid, "city": v[cols["city"]], "outcome": outcome_of(vid, rows, r),
                "page": rows[0]["source_url"] if rows else r["portfolio_url"] if r else "",
                "read_on": max((x["retrieved_at"] for x in rows), default=""), "companies_listed": len(rows) or "",
                "texas_startups_from_page": len(here) if rows else "", "new_from_this_page_only": sum(seen[c] == {src} for c in here) if rows else "",
                "texas_startups_on_site": v[cols["n_tx"]], "note": (r or {}).get("notes", "")})
out.sort(key=lambda r: (r["outcome"], -(r["texas_startups_on_site"] or 0), r["investor"]))
with open("ops/research/investor_outcomes.csv", "w", encoding="utf-8", newline="") as h:
    w = csv.DictWriter(h, list(out[0]), lineterminator="\n"); w.writeheader(); w.writerows(out)
n = lambda k: sum(r[k] or 0 for r in out)
print(len(out), dict(collections.Counter(r["outcome"] for r in out)))
print("companies listed", n("companies_listed"), "| Texas startups", n("texas_startups_from_page"), "| named nowhere else", n("new_from_this_page_only"))
for r in out:
    if r["outcome"] == "not visited": print("  not visited:", r["investor"], r["texas_startups_on_site"])
