"""Coverage: what is in, by source, metro, industry, year and label, and an estimate of what is missing.

Missing companies are estimated from source overlap (capture-recapture). Two routes that find companies
independently will share few names if many remain unseen: Chapman's estimator N = (n1+1)(n2+1)/(m+1) - 1.
The routes are not truly independent (a company that files Form D is more likely to make the news), which
pushes the estimate down, and matching misses push it up. It is a guide to scale, not a count.
"""
from __future__ import annotations

import csv
import json
import math
from collections import Counter
from datetime import date

from . import config
from .build import _records
from .names import normalize_domain, normalize_name

ROUTES = {"Form D filings": {"sec"}, "News of rounds and exits": {"news"}, "Investor portfolio pages": {"investor_page"},
          "Program and cohort pages": {"program_page", "university"}, "Federal and state awards": {"federal_awards", "state"}}


def chapman(n1: int, n2: int, m: int) -> dict:
    n = (n1 + 1) * (n2 + 1) / (m + 1) - 1
    var = (n1 + 1) * (n2 + 1) * (n1 - m) * (n2 - m) / ((m + 1) ** 2 * (m + 2))
    sd = math.sqrt(max(var, 0))
    return {"n1": n1, "n2": n2, "both": m, "estimate": round(n), "low": round(max(n1 + n2 - m, n - 1.96 * sd)), "high": round(n + 1.96 * sd)}


def heldout(con) -> list[dict]:
    """Lists in data/labels/heldout_*.csv were never used for collection: name,website,list,source_url,note."""
    comps = _records(con, "SELECT company_id, name, domain, tracked, label, category FROM analytics.company")
    by_name, by_dom = {}, {}
    ids = {c["company_id"]: c for c in comps}
    for r in _records(con, """SELECT e.company_id, m.name, m.aliases, m.domain FROM analytics.company_evidence e JOIN clean.mention m USING (mention_id)"""):
        for n in [r["name"]] + list(r["aliases"] or []):
            by_name.setdefault(normalize_name(n).replace(" ", ""), set()).add(r["company_id"])
        if r["domain"]:
            by_dom.setdefault(r["domain"], set()).add(r["company_id"])
    out = []
    for p in sorted(config.LABELS.glob("heldout_*.csv")):
        rows = list(csv.DictReader(p.open(newline="", encoding="utf-8")))
        res = []
        for r in rows:
            hit = by_dom.get(normalize_domain(r.get("website")) or "-", set()) | by_name.get(normalize_name(r["name"]).replace(" ", ""), set())
            cs = [ids[i] for i in hit]
            state = "tracked" if any(c["tracked"] and c["label"] in ("VERIFIED", "LIKELY") for c in cs) else \
                "unconfirmed" if any(c["tracked"] for c in cs) else "in_database" if cs else "missing"
            res.append({"name": r["name"], "state": state, "why": next((c["category"] for c in cs if not c["tracked"]), None) if state == "in_database" else None})
        c = Counter(x["state"] for x in res)
        out.append({"list": rows[0]["list"] if rows else p.stem, "source_url": rows[0]["source_url"] if rows else None, "n": len(rows),
                    "tracked": c["tracked"], "unconfirmed": c["unconfirmed"], "in_database": c["in_database"], "missing": c["missing"],
                    "misses": [x for x in res if x["state"] != "tracked"]})
    return out


def run(con) -> dict:
    comps = _records(con, "SELECT * FROM analytics.company WHERE tracked AND lat IS NOT NULL")
    head = [c for c in comps if c["label"] in ("VERIFIED", "LIKELY")]
    routes = {k: {c["company_id"] for c in head if set(c["families"]) & f} for k, f in ROUTES.items()}
    names = list(routes)
    pairs = [{"a": a, "b": b, **chapman(len(routes[a]), len(routes[b]), len(routes[a] & routes[b]))}
             for i, a in enumerate(names) for b in names[i + 1:]]
    # headline estimate: companies that raised equity, 2015 on, seen by Form D vs by news
    raised_f = {r["company_id"] for r in _records(con, "SELECT DISTINCT company_id FROM analytics.round WHERE has_formd AND amount_kind='equity' AND year(date) >= 2015")}
    raised_n = {r["company_id"] for r in _records(con, "SELECT DISTINCT company_id FROM analytics.round WHERE has_announcement AND year(date) >= 2015")}
    ids = {c["company_id"] for c in head}
    raised_f, raised_n = raised_f & ids, raised_n & ids
    rounds = _records(con, "SELECT r.*, c.metro, c.label FROM analytics.round r JOIN analytics.company c USING (company_id) WHERE c.tracked AND c.label IN ('VERIFIED', 'LIKELY') AND r.amount_kind IN ('equity','undisclosed','mixed')")
    named = {p["round_id"] for p in _records(con, "SELECT DISTINCT round_id FROM analytics.participation WHERE round_id IS NOT NULL")}
    years = {}
    for r in rounds:
        y = r["date"].year if r["date"] else None
        if y and y >= config.START_YEAR:
            d = years.setdefault(y, Counter())
            d["rounds"] += 1
            d["formd"] += bool(r["has_formd"])
            d["announced"] += bool(r["has_announcement"])
            d["both"] += bool(r["has_formd"] and r["has_announcement"])
            d["with_investors"] += r["round_id"] in named
            d["with_amount"] += bool(r["amount"])
    ev = _records(con, "SELECT rule, accepted, count(*) AS n FROM analytics.match_evidence GROUP BY ALL ORDER BY n DESC")
    res = {
        "routes": [{"name": k, "companies": len(v), "only_here": len([i for i in v if sum(i in r for r in routes.values()) == 1])} for k, v in routes.items()],
        "overlap": pairs, "raise_estimate": chapman(len(raised_f), len(raised_n), len(raised_f & raised_n)),
        "by_label": dict(Counter(c["label"] for c in comps)),
        "by_metro": {m: dict(Counter(c["label"] for c in comps if c["metro"] == m)) for m in {c["metro"] for c in comps}},
        "by_industry": {t: n for t, n in Counter(t for c in head for t in c["industries"]).most_common()},
        "years": [{"year": y, **dict(years[y])} for y in sorted(years)],
        "matching": [{"rule": e["rule"], "accepted": bool(e["accepted"]), "pairs": e["n"]} for e in ev],
        "no_description": sum(1 for c in head if not c["description"]), "headline": len(head),
        "heldout": heldout(con),
    }
    for extra in ("er_eval", "batch_checks", "classifier_eval"):
        f = config.LABELS / f"{extra}.json"
        if f.exists():
            res[extra] = json.loads(f.read_text())
    (config.SITE_DATA / "coverage.json").write_text(json.dumps(res, separators=(",", ":"), default=str))
    write_md(res)
    return {"headline": len(head), "raise_estimate": res["raise_estimate"], "heldout": [{k: v for k, v in h.items() if k != "misses"} for h in res["heldout"]]}


def write_md(r: dict) -> None:
    L = ["# Coverage", "", f"Generated {date.today().isoformat()} by `python -m wildcatter coverage`. Counts are tracked startups labelled VERIFIED or LIKELY unless stated.", ""]
    L += ["## How companies were found", "", "| Route | Companies | Found by this route alone |", "|---|---:|---:|"]
    L += [f"| {x['name']} | {x['companies']:,} | {x['only_here']:,} |" for x in r["routes"]]
    e = r["raise_estimate"]
    L += ["", "## How much is probably missing", "",
          f"Among tracked startups that raised equity since 2015, Form D shows {e['n1']:,}, news shows {e['n2']:,}, and {e['both']:,} appear in both. "
          f"Capture-recapture puts the total near {e['estimate']:,} (95% interval {e['low']:,} to {e['high']:,}). The two routes are not independent, so treat this as a scale, not a count.", ""]
    L += ["## By year of round", "", "| Year | Rounds | In Form D | Announced | Both | Investors named |", "|---|---:|---:|---:|---:|---:|"]
    L += [f"| {y['year']} | {y.get('rounds', 0):,} | {y.get('formd', 0):,} | {y.get('announced', 0):,} | {y.get('both', 0):,} | {y.get('with_investors', 0):,} |" for y in r["years"]]
    L += ["", "## By metro", "", "| Metro | Verified | Likely | Unconfirmed |", "|---|---:|---:|---:|"]
    L += [f"| {m} | {c.get('VERIFIED', 0):,} | {c.get('LIKELY', 0):,} | {c.get('UNCONFIRMED', 0):,} |" for m, c in sorted(r["by_metro"].items(), key=lambda kv: -sum(kv[1].values()))]
    L += ["", "## By industry (a company can carry up to three tags)", "", "| Industry | Companies |", "|---|---:|"]
    L += [f"| {k} | {v:,} |" for k, v in r["by_industry"].items()]
    if r["heldout"]:
        L += ["", "## Held-out lists", "", "Lists that were never used for collection.", "", "| List | Companies | Tracked | Unconfirmed | In database, excluded | Missing |", "|---|---:|---:|---:|---:|---:|"]
        L += [f"| [{h['list']}]({h['source_url']}) | {h['n']} | {h['tracked']} | {h['unconfirmed']} | {h['in_database']} | {h['missing']} |" for h in r["heldout"]]
    (config.ROOT / "docs" / "COVERAGE.md").write_text("\n".join(L) + "\n")
