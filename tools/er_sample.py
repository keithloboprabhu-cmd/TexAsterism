"""Draw the stratified, blind sample of mention pairs used to evaluate entity matching.

    PYTHONPATH=pipeline python tools/er_sample.py            # writes data/labels/er_pairs.csv (labels blank)

Strata are score bands over every pair that blocking proposes, plus near-name pairs blocking never proposed,
so recall is measured outside the matcher's own candidates too. Pairs are shuffled and the score is left out.
"""
import csv
import random
import sys
from collections import defaultdict
from itertools import combinations

import duckdb

from wildcatter import config
from wildcatter.resolve import MAX_BLOCK, INVESTOR_GENERIC, _distinctive, blocks, load_investor_aliases, prepare, score_investor_pair, score_pair
from wildcatter.names import squash

QUOTA = {"company": {"id": 20, "auto": 130, "edge": 90, "review": 90, "low": 60, "outside": 40}, "investor": {"auto": 50, "review": 20, "low": 30, "outside": 10}}
OUT, OLD = "er_pairs.csv", set()
if len(sys.argv) > 1 and sys.argv[1] == "second":       # a fresh, smaller sample drawn after the rules were corrected
    QUOTA = {"company": {"auto": 20, "edge": 45, "review": 30}, "investor": {"auto": 15, "review": 12}}
    OUT, OLD = "er_pairs_2.csv", {frozenset((r["a"], r["b"])) for r in csv.DictReader(open(config.LABELS / "er_pairs.csv"))}
random.seed(20261225 + len(OLD))
con = duckdb.connect(str(config.DB_PATH) if hasattr(config, "DB_PATH") else str(config.DATA / "wildcatter.duckdb"), read_only=True)
out = []
for kind, quota in QUOTA.items():
    # Pooled funds, property and drilling partnerships never reach the site, so they are not part of the population.
    df = con.execute("""SELECT * FROM clean.mention m WHERE kind=? AND NOT (source='formd' AND cik IN (
        SELECT cik FROM raw.formd WHERE industry_group ILIKE '%fund%' OR industry_group ILIKE '%real estate%' OR industry_group ILIKE '%oil%'
        OR industry_group IN ('Residential','Commercial','Construction','REITS and Finance','Lodging and Conventions','Coal Mining','Investing')))
        ORDER BY mention_id""", [kind]).df()
    recs = prepare(df)
    if kind == "investor":
        al = load_investor_aliases()
        for r in recs:
            t = r["norm"].split(" ")
            while len(t) > 1 and t[-1] in INVESTOR_GENERIC:
                t.pop()
            r["core"] = " ".join(t); r["sqcore"] = squash(r["core"]); r["dist"] = _distinctive(r["core"])
            if r["norm"] in al:
                r["norm"] = al[r["norm"]]; r["sq"] = squash(r["norm"])
    strata, seen = defaultdict(list), set()
    for idx in blocks(recs).values():
        if 1 < len(idx) <= MAX_BLOCK:
            for p in combinations(idx, 2):
                if p in seen:
                    continue
                seen.add(p)
                a, b = recs[p[0]], recs[p[1]]
                if frozenset((a["id"], b["id"])) in OLD or a["source"] == b["source"] and a["sq"] == b["sq"] and a["city"] == b["city"]:
                    continue                                                # same row twice: too easy to count
                s, rule, _ = (score_investor_pair if kind == "investor" else score_pair)(a, b)
                k = "id" if rule.startswith("shared_") else "auto" if s >= .86 else "edge" if s >= .8 else "review" if s >= .6 else "low"
                strata["auto" if kind == "investor" and k in ("edge", "id") else k].append((p, s, rule))
    by = defaultdict(list)                                                  # sorted neighbourhood: neighbours blocking did not pair
    order = sorted(range(len(recs)), key=lambda i: recs[i]["norm"])
    for i, j in zip(order, order[1:]):
        p = (min(i, j), max(i, j))
        if p not in seen and recs[i]["norm"][:5] == recs[j]["norm"][:5]:
            strata["outside"].append((p, 0.0, "not_proposed"))
    for k, n in quota.items():
        pool = strata[k]
        for (i, j), s, rule in random.sample(pool, min(n, len(pool))):
            out.append(dict(kind=kind, stratum=k, stratum_size=len(pool), a=recs[i]["id"], b=recs[j]["id"], score=s, rule=rule))
random.shuffle(out)
info = {r[0]: r[1:] for r in con.execute("SELECT mention_id, name, source, city, state, domain, founded_year, year(first_date), left(description, 70), list_slice(people,1,2), cik, uei FROM clean.mention").fetchall()}
with open(config.LABELS / OUT, "w", newline="") as fh:
    w = csv.DictWriter(fh, ["n", "kind", "stratum", "stratum_size", "a", "b", "score", "rule", "label", "why"])
    w.writeheader()
    for n, r in enumerate(out, 1):
        w.writerow({**r, "n": n, "label": "", "why": ""})
        show = lambda m: "|".join("" if v is None else str(v).replace("\n", " ") for v in info[m])
        print(f"{n} {kind[0] if 0 else r['kind'][0]} {show(r['a'])}\n   {show(r['b'])}")
