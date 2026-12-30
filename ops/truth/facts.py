#!/usr/bin/env python3
"""Measure the facts table from the built site data and database. Prints markdown.

    PYTHONPATH=pipeline python3 ops/truth/facts.py [--json | --compare]

--compare adds the values measured before any correction (ops/truth/facts-before.json, commit a5f1b4b).

"Tracked startups" here are the ones the site counts in its headline: tracked, placed in Texas, and labelled
VERIFIED or LIKELY (UNCONFIRMED and LEFT_TEXAS ones are shown but never in a headline number).
Every line below is the exact expression that produced its number.
"""
import json
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[2]
core = json.loads((ROOT / "site/data/core.json").read_text())
T = {k: [dict(zip(v["cols"], r)) for r in v["rows"]] for k, v in core.items() if isinstance(v, dict) and "cols" in v}
C, R, L, I = T["companies"], T["rounds"], T["links"], T["investors"]
head = {i for i, c in enumerate(C) if c["label"] < 2}            # label 0 VERIFIED, 1 LIKELY, 2 UNCONFIRMED, 3 LEFT_TEXAS
HR = [r for r in R if r["c"] in head]                               # rounds of headline startups
EQ = [r for r in HR if r["kind"] in ("equity", "undisclosed", "mixed")]   # equity-like, the site's "rounds"
Y0 = core["meta"]["start_year"]
dated = lambda r: r["date"] is not None                              # noqa: E731
con = duckdb.connect(str(ROOT / "data/wildcatter.duckdb"), read_only=True)

FACTS = [
    ("tracked startups", "len(head)", lambda: len(head)),
    ("equity rounds for tracked startups (equity, mixed, or equity with no public amount)", "len(EQ)", lambda: len(EQ)),
    ("  of these, with a public amount counted as equity", "sum(r['kind'] == 'equity' and bool(r['amount']) for r in EQ)",
     lambda: sum(r["kind"] == "equity" and bool(r["amount"]) for r in EQ)),
    ("rounds that name an investor", "sum(bool(r['investors']) for r in EQ)", lambda: sum(bool(r["investors"]) for r in EQ)),
    ("rounds that name a lead", "sum(bool(r['leads']) for r in EQ)", lambda: sum(bool(r["leads"]) for r in EQ)),
    ("rounds with a stated stage", "sum(r['stage'] != 'unstated' for r in EQ)", lambda: sum(r["stage"] != "unstated" for r in EQ)),
    ("startups with a founding year", "sum(C[i]['founded'] is not None for i in head)", lambda: sum(C[i]["founded"] is not None for i in head)),
    ("startups with a description", "sum(bool(C[i]['desc']) for i in head)", lambda: sum(bool(C[i]["desc"]) for i in head)),
    ("investor links (to tracked startups)", "sum(l['c'] in head for l in L)", lambda: sum(l["c"] in head for l in L)),
    ("investor links with a year", "sum(l['c'] in head and l['year'] is not None for l in L)",
     lambda: sum(l["c"] in head and l["year"] is not None for l in L)),
    ("investors shown", "len(I)", lambda: len(I)),
    ("investors with no known headquarters", "sum(i['region'] == 'Unknown' for i in I)", lambda: sum(i["region"] == "Unknown" for i in I)),
    ("Texas investors", "sum(i['tx'] for i in I)", lambda: sum(i["tx"] for i in I)),
    ("Texas investors with any linked startup", "len({l['i'] for l in L if l['c'] in head and I[l['i']]['tx']})",
     lambda: len({l["i"] for l in L if l["c"] in head and I[l["i"]]["tx"]})),
    ("startups with two or more dated raises", "sum(n >= 2 for n in Counter(r['c'] for r in EQ if dated(r)).values())",
     lambda: sum(n >= 2 for n in __import__("collections").Counter(r["c"] for r in EQ if dated(r)).values())),
    ("the last Form D date (date of first sale)", "SELECT max(event_date) FROM clean.event WHERE type = 'formd'",
     lambda: str(con.execute("SELECT max(event_date) FROM clean.event WHERE type = 'formd'").fetchone()[0])),
    ("the last Form D filing date", "SELECT max(filing_date) FROM raw.formd",
     lambda: str(con.execute("SELECT max(filing_date) FROM raw.formd").fetchone()[0])),
    (f"total tracked equity, dated {Y0} or later (the site's headline)",
     "sum(r['amount'] for r in HR if r['kind'] == 'equity' and r['amount'] and dated(r) and int(r['date'][:4]) >= Y0)",
     lambda: sum(r["amount"] for r in HR if r["kind"] == "equity" and r["amount"] and dated(r) and int(r["date"][:4]) >= Y0)),
    ("total tracked equity, every dated round",
     "sum(r['amount'] for r in HR if r['kind'] == 'equity' and r['amount'] and dated(r))",
     lambda: sum(r["amount"] for r in HR if r["kind"] == "equity" and r["amount"] and dated(r))),
    (f"announced money whose kind no source states, dated {Y0} or later (kept apart from equity)",
     "sum(r['amount'] for r in HR if r['kind'] == 'undisclosed' and r['announced'] and r['amount'] and dated(r) and int(r['date'][:4]) >= Y0)",
     lambda: sum(r["amount"] for r in HR if r["kind"] == "undisclosed" and r["announced"] and r["amount"] and dated(r) and int(r["date"][:4]) >= Y0)),
    ("  rounds in that figure",
     "sum(1 for r in HR if r['kind'] == 'undisclosed' and r['announced'] and r['amount'] and dated(r) and int(r['date'][:4]) >= Y0)",
     lambda: sum(1 for r in HR if r["kind"] == "undisclosed" and r["announced"] and r["amount"] and dated(r) and int(r["date"][:4]) >= Y0)),
    (f"announced as equity and debt together with no split, dated {Y0} or later (kept apart from equity)",
     "sum(r['amount'] for r in HR if r['kind'] == 'mixed' and r['amount'] and dated(r) and int(r['date'][:4]) >= Y0)",
     lambda: sum(r["amount"] for r in HR if r["kind"] == "mixed" and r["amount"] and dated(r) and int(r["date"][:4]) >= Y0)),
    ("total tracked equity in the database, dated or not",
     "SELECT sum(r.amount) FROM analytics.round r JOIN analytics.company c USING (company_id) WHERE c.tracked AND c.lat IS NOT NULL AND c.label IN ('VERIFIED', 'LIKELY') AND r.amount_kind = 'equity'",
     lambda: con.execute("SELECT sum(r.amount) FROM analytics.round r JOIN analytics.company c USING (company_id) WHERE c.tracked AND c.lat IS NOT NULL AND c.label IN ('VERIFIED', 'LIKELY') AND r.amount_kind = 'equity'").fetchone()[0]),
]


def measure() -> dict:
    return {name.strip(): fn() for name, _, fn in FACTS}


if __name__ == "__main__":
    vals = measure()
    if "--json" in sys.argv:
        print(json.dumps(vals, indent=1))
    else:
        before = json.loads((ROOT / "ops/truth/facts-before.json").read_text()) if "--compare" in sys.argv else None

        def show(name, v):
            if v is None:
                return "not measured"
            return f"${v:,.0f}" if name.strip().startswith(("total tracked equity", "announced ")) else (f"{v:,}" if isinstance(v, int) else str(v))

        print("| Fact | " + ("Before | After" if before else "Value") + " | How it was measured |\n|---|---|---|" + ("---|" if before else ""))
        for name, code, _ in FACTS:
            v = vals[name.strip()]
            mid = f"{show(name, before.get(name.strip()))} | {show(name, v)}" if before else show(name, v)
            print(f"| {name.strip()} | {mid} | `{code}` |")
