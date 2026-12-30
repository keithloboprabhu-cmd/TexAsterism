#!/usr/bin/env python3
"""The figures the README and the launch kit state, computed from the published records.

    python3 ops/truth/readme_figures.py
"""
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
core = json.loads((ROOT / "site/data/core.json").read_text())
table = lambda k: [dict(zip(core[k]["cols"], r)) for r in core[k]["rows"]]  # noqa: E731
C, R, V = table("companies"), table("rounds"), table("investors")
head = {i for i, c in enumerate(C) if c["label"] < 2}
eq = [r for r in R if r["c"] in head and r["kind"] == "equity" and r["amount"] and r["date"] and r["date"] >= "2015"]
total = sum(r["amount"] for r in eq)
key = "investors" if "investors" in R[0] else "inv"
print("startups", len(head), "| investors", len(V), "| in Texas", sum(bool(v["tx"]) for v in V), f"| equity since 2015 ${total / 1e9:.1f}B")
print(f"equity in rounds that name no investor: {sum(r['amount'] for r in eq if not r[key]) / total:.0%}")
for lo, hi, said in ((0, 5e6, "under $5M"), (5e7, 1e18, "$50M or more")):
    rs = [[V[i] for i in r[key]] for r in eq if lo <= r["amount"] < hi]
    rs = [vs for vs in rs if any(v["region"] not in ("Unknown", None) for v in vs)]
    out = sum(any(not v["tx"] and v["region"] not in ("Unknown", None) for v in vs) for vs in rs)
    print(f"rounds {said} with an investor we can place: {len(rs)}, with one from outside Texas {out / len(rs):.0%}")
by = defaultdict(float)
for r in eq:
    by[r["date"][:4]] += r["amount"]
print("equity by year", {y: f"${a / 1e9:.1f}B" for y, a in sorted(by.items())})
m = Counter(C[i]["metro"] for i in head)
print("startups by metro", [(core["metros"][k]["name"] if isinstance(k, int) else k, n) for k, n in m.most_common(6)], f"top three {sum(n for _, n in m.most_common(3)) / len(head):.0%}")
pop = {(x.get("name")): x.get("pop") or x.get("population") for x in core["metros"]}
print("per 100,000", {(core["metros"][k]["name"] if isinstance(k, int) else k): round(n / (pop.get(core["metros"][k]["name"] if isinstance(k, int) else k) or 1e18) * 1e5, 1) for k, n in m.items() if n > 9})
