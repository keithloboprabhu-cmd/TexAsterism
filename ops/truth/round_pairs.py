#!/usr/bin/env python3
"""Write ops/truth/round-pairs.csv: every suspected double count, its decision and the reason.

    PYTHONPATH=pipeline python3 ops/truth/round_pairs.py

pairs-before.json is the list measured on the build before any correction: a round known only from a Form D and a
round known only from an announcement, same company, dated within 365 days, amounts within 1.25x. 31 of them had a
Form D counted as equity (the brief's 31, $385M at the smaller amount of each pair); 4 more had a Form D that ticks
no security type. The decision of each is read from the corrected database (are the two records now one round?),
and the reason from the rule that joined them or from data/curated/round_decisions.csv.
"""
import csv
import json
from datetime import date
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[2]
con = duckdb.connect(str(ROOT / "data/wildcatter.duckdb"), read_only=True)
DEC = list(csv.DictReader((ROOT / "data/curated/round_decisions.csv").open(newline="", encoding="utf-8")))
round_of, kind_of = {}, {}
for rid, ids, amt, kind, basis, day in con.execute("SELECT round_id, event_ids, amount, amount_kind, amount_basis, date FROM analytics.round").fetchall():
    for e in json.loads(ids):
        round_of[e] = (rid, amt, kind, basis, day)
fd_kind = dict(con.execute("SELECT event_id, amount_kind FROM clean.event WHERE type = 'formd'").fetchall())
news_ids = {}
for eid, day, amt, name in con.execute("""SELECT e.event_id, e.event_date, e.amount, c.name FROM clean.event e JOIN analytics.entity_map m USING (mention_id)
                                          JOIN analytics.company c ON c.company_id = m.entity_id WHERE e.type = 'round'""").fetchall():
    news_ids.setdefault((name, f"news:{day or 'nd'}:{int(amt) if amt else ''}"), []).append(eid)
HAND = {  # pairs the rules keep apart: why they are different money
    ("Stryve Foods", "2018-11-14"): "The $10M announced on 28 June 2018 is the first offering (its amendment of 25 June 2018 reports exactly $10.0M sold). This second filing's first sale is 14 November 2018, four and a half months after the announcement, in a new $15M offering: later money.",
    ("Pattern Bioscience", "2020-06-29"): "The $6.4M announced on 7 February 2020 is the first offering ($6.42M sold by 23 October 2019). This second filing's first sale is 29 June 2020, nearly five months after the announcement, in a new $9M offering with one investor: later money.",
}
M = lambda v: f"${v / 1e6:,.2f}M"  # noqa: E731


def rule_reason(p):
    first = date.fromisoformat(p["first_sale"])
    filed = [(date.fromisoformat(x.split(" ")[0]), x.split(" ")[1]) for x in p["filings"].split("; ")]
    last, ann, amt = filed[-1][0], date.fromisoformat(p["announced"]), p["announced_amount"]
    sold = float(filed[-1][1].strip("$M")) * 1e6
    told = f"announced {ann} for {M(amt)}; the filing's first sale is {first}, its filings report " + ", ".join(f"{a} by {d}" for d, a in filed) + (f" of {M(p['offered'])} offered" if p["offered"] else "")
    if first <= ann <= last:
        return "rule 3a", f"Inside the offering's selling period: {told}."
    gap = (ann - last).days if ann > last else (first - ann).days
    if gap <= 45:
        return "rule 3a", f"{gap} day{'s' if gap != 1 else ''} {'after the last filing' if ann > last else 'before the first sale'}, and not more than the filing offered: {told}."
    if p["offered"] and abs(amt - p["offered"]) <= 0.02 * p["offered"] and 0 <= (ann - first).days <= 365:
        return "rule 3d", f"The news reports the whole amount the filing said was being offered, {(ann - first).days} days after the first sale: {told}."
    if 0 <= (ann - last).days <= 120 and max(amt, sold) <= 1.25 * min(amt, sold):
        return "rule 3c", f"{(ann - last).days} days after the last filing with amounts within 1.25x: {told}."
    return "rule 3b", f"Within 120 days of the first sale: {told}."


rows = []
seen_dec = set()
for p in json.load((ROOT / "ops/truth/pairs-before.json").open()):
    news = news_ids.get((p["company"], p["news_ref"]), [])
    same = bool(news) and all(round_of[n][0] == round_of[p["form_d"]][0] for n in news)
    dec = [d for d in DEC if {d["a"], d["b"]} == {p["form_d"], p["news_ref"]} and d["company"] == p["company"]]
    untyped = fd_kind[p["form_d"]] != "equity"
    if dec:
        by, why, src = "data/curated/round_decisions.csv", dec[0]["reason"], dec[0]["source_url"]
        seen_dec.add((dec[0]["company"], dec[0]["a"], dec[0]["b"]))
    elif same and untyped:
        by, why, src = "rule 3 (filing with no security type)", "The filing ticks no security type, so it was never counted as equity and no dollars were counted twice; it is the same raise as the news (inside or within 45 days of its selling period, amounts within 1.25x) and is now listed as a source of that one round. " + rule_reason(p)[1], p["news_source"]
    elif same:
        by, why = rule_reason(p)
        src = p["news_source"]
    else:
        by, why, src = "rules keep them apart", HAND[(p["company"], p["first_sale"])], p["news_source"]
    r = round_of[p["form_d"]]
    rows.append({"set": "form-d-untyped-4" if untyped else "brief-31", "company": p["company"], "record_a": p["form_d"], "record_b": p["news_ref"],
                 "a_detail": f"Form D, first sale {p['first_sale']}, filings: {p['filings']}", "b_detail": f"announced {p['announced']} {M(p['announced_amount'])}",
                 "decision": "same money" if same else "different money", "decided_by": by, "reason": why, "source_url": src,
                 "counted_before": M(p["smaller"] + max(float(p["filings"].split('$')[-1].strip('M')) * 1e6, p["announced_amount"])) if not untyped else M(p["announced_amount"]),
                 "round_now": f"{r[4]} {M(r[1])} ({r[3]})" if same else "two rounds"})
for d in DEC:                                   # decisions on pairs found after the first 35
    if (d["company"], d["a"], d["b"]) in seen_dec:
        continue
    rows.append({"set": "found-later", "company": d["company"], "record_a": d["a"], "record_b": d["b"], "a_detail": "", "b_detail": "",
                 "decision": {"same": "same money", "part_of": "same money (a is inside b)", "different": "different money"}[d["verdict"]],
                 "decided_by": "data/curated/round_decisions.csv", "reason": d["reason"], "source_url": d["source_url"], "counted_before": "", "round_now": ""})
for name, ids, amt, day in con.execute("""SELECT c.name, r.event_ids, r.amount, r.date FROM analytics.round r JOIN analytics.company c USING (company_id)
                                          WHERE c.tracked AND r.has_formd AND NOT r.has_announcement AND r.n_sources > 1 ORDER BY r.amount DESC""").fetchall():
    ids = json.loads(ids)
    rows.append({"set": "found-later", "company": name, "record_a": ids[0], "record_b": ids[1], "a_detail": f"Form D, first sale {day}, {M(amt)}", "b_detail": "the same figures under a second accession",
                 "decision": "same money", "decided_by": "rule 1 (one notice filed twice)", "reason": "Two notices with the same date of first sale, the same total sold, the same total offered and the same number of investors.",
                 "source_url": "", "counted_before": M(2 * amt), "round_now": f"{day} {M(amt)}"})
# ---- every other Form D / announcement pair the new rules join that the old rule counted separately ----------------
BEFORE = json.load((ROOT / "ops/truth/rounds-before.json").open())
listed = {(r["record_a"], r["company"]) for r in rows}
ev = {e[0]: e for e in con.execute("SELECT event_id, type, event_date, amount, detail, source_url FROM clean.event WHERE type IN ('formd', 'round')").fetchall()}
for name, ids, amt, basis, day in con.execute("""SELECT c.name, r.event_ids, r.amount, r.amount_basis, r.date FROM analytics.round r JOIN analytics.company c USING (company_id)
                                                WHERE c.tracked AND r.has_formd AND r.has_announcement ORDER BY r.amount DESC NULLS LAST""").fetchall():
    ids = json.loads(ids)
    fds, news = [i for i in ids if i.startswith("formd:")], [i for i in ids if i.startswith("news:")]
    for f in fds:
        new_pairs = [n for n in news if f in BEFORE and n in BEFORE and BEFORE[f] != BEFORE[n] and ev[n][2] is not None]
        if not new_pairs or (f, name) in listed or any(d["company"] == name and f in (d["a"], d["b"]) for d in DEC):
            continue
        det = json.loads(ev[f][4])
        hist = "; ".join(f"{h[0]} {M(h[1])}" for h in det.get("history") or [])
        told = ", ".join(f"{ev[n][2]} {M(ev[n][3]) if ev[n][3] else 'no amount'}" for n in new_pairs)
        rows.append({"set": "joined-by-the-new-rules", "company": name, "record_a": f, "record_b": " + ".join(f"news:{ev[n][2] or 'nd'}:{int(ev[n][3]) if ev[n][3] else ''}" for n in new_pairs),
                     "a_detail": f"Form D, first sale {ev[f][2]}, filings: {hist}", "b_detail": f"announced {told}",
                     "decision": "same money", "decided_by": "rule 3 (selling period)" if ev[f][1] == "formd" else "",
                     "reason": f"The announcement falls in the offering's selling period (first sale to last filing, 45 days either side) or reports the amount offered; the old rule kept them apart because the amounts differed by more than 1.25x or the dates were measured only from the first sale. Round now: {day} {M(amt) if amt else 'no amount'} ({basis}).",
                     "source_url": ev[new_pairs[0]][5], "counted_before": "", "round_now": f"{day} {M(amt) if amt else 'no amount'} ({basis})"})

# ---- rule 8: an undated announcement that is the dated round of the same amount ---------------------------------
for name, ids, amt, basis, day in con.execute("""SELECT c.name, r.event_ids, r.amount, r.amount_basis, r.date FROM analytics.round r JOIN analytics.company c USING (company_id)
                                                WHERE c.tracked AND r.date IS NOT NULL AND r.n_sources > 1 ORDER BY r.amount DESC NULLS LAST""").fetchall():
    ids = json.loads(ids)
    for u in [i for i in ids if i in ev and ev[i][1] == "round" and ev[i][2] is None and ev[i][3]]:
        others = [i for i in ids if i != u]
        rows.append({"set": "undated-report", "company": name, "record_a": f"news:nd:{int(ev[u][3])}", "record_b": others[0] if others[0].startswith("formd:") else f"news:{ev[others[0]][2]}:{int(ev[others[0]][3] or 0) or ''}",
                     "a_detail": f"announced with no date, {M(ev[u][3])}", "b_detail": f"round dated {day}, {M(amt) if amt else 'no amount'}",
                     "decision": "same money", "decided_by": "rule 8 (undated report of a dated round)",
                     "reason": "A year list or quarterly report repeats, with no date, an amount that a dated source of the same company already records to within 1%, in the same year or the next. It was listed as a second round; it is now one more source of the dated round.",
                     "source_url": ev[u][5], "counted_before": M(ev[u][3] + (amt or 0)), "round_now": f"{day} {M(amt) if amt else 'no amount'} ({basis})"})

LEFT = [  # looked at, not joined
    ("TrueLeap", "formd, first sale 2025-09-15, $4.13M sold to 21 investors", "news:2026-01-01:3300000", "not decided: left as two rounds", "The article says a $3.3M seed round 'closed ... in January' 2026; the filing reported $4.13M sold four months earlier. The filing is larger than the round the news calls closed, so the two may be different securities. No page read settles it.", "https://energycapitalhtx.com/houston-energy-startups-q1-q2-2026-funding"),
    ("Astromech", "formd, first sale 2025-08-12 $30.0M and 2026-03-12 $10.5M", "news:2026-08-01:20000000", "not decided: left as three rounds", "The newsletter reports $20M in August 2026; neither filing matches it in amount or date and no source ties them.", "https://dallasventuredeals.beehiiv.com/p/dallas-venture-deals-august-2026"),
    ("Island", "news:2022-02-01:100000000", "news:2022-03-23:115000000", "different money", "Built In lists $100M on 1 February 2022 ('this funding', kind not stated) and a $115M Series B on 23 March 2022 as separate entries seven weeks apart. Kept as two; the February figure is not counted as equity because no source says what it was.", "https://builtin.com/articles/dallas-top-funding-rounds-february-2022"),
    ("Kettle & Fire, Command Zero, BioGene Therapeutics, Apollo Information Systems and others", "Form D", "Form D", "not decided: left separate", "98 pairs of filings by one company report the same total sold within a year of each other with different dates of first sale ($59.7M at one of each pair; the largest is $8.0M). A company that raises the same round sum twice looks the same as a notice filed again, and the filing index does not say which; sec.gov pages are read only by the pipeline.", ""),
]
for name, a, b, decision, why, src in LEFT:
    rows.append({"set": "found-later", "company": name, "record_a": a, "record_b": b, "a_detail": "", "b_detail": "", "decision": decision, "decided_by": "reading", "reason": why, "source_url": src, "counted_before": "", "round_now": ""})
cols = ["set", "company", "record_a", "record_b", "a_detail", "b_detail", "decision", "decided_by", "reason", "source_url", "counted_before", "round_now"]
with (ROOT / "ops/truth/round-pairs.csv").open("w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=cols)
    w.writeheader()
    w.writerows(rows)
from collections import Counter  # noqa: E402
print(len(rows), Counter((r["set"], r["decision"]) for r in rows))
