#!/usr/bin/env python3
"""One company held twice: pairs of startups on the site that share something only one company should have.

    python3 tools/twins.py [--out FILE]      (after build-db)

Signs: the same website; the same street address outside a shared building; the same source page and amount for a round; two rounds
of the same amount within 120 days; one name that begins with the whole of the other. A pair settled in
data/curated/twins_read.csv or company_not_same.csv is not listed again.
"""
import csv
import json
import sys
from collections import defaultdict
from itertools import combinations
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
from wildcatter.names import core_name, normalize_name, squash  # noqa: E402

READ = ROOT / "data/curated/twins_read.csv"
GENERIC = {"the", "texas", "houston", "austin", "dallas"}


def main(argv):
    core = json.loads((ROOT / "site/data/core.json").read_text())
    at = core["companies"]["cols"].index
    C = {r[0]: r for r in core["companies"]["rows"]}
    ids = [r[0] for r in core["companies"]["rows"]]
    con = duckdb.connect(str(ROOT / "data/wildcatter.duckdb"), read_only=True)
    M = defaultdict(list)
    for e, i, n, city, st, dom in con.execute("SELECT e.entity_id, m.mention_id, m.name, m.city, m.state, m.domain FROM analytics.entity_map e JOIN clean.mention m USING (mention_id) WHERE m.kind = 'company'").fetchall():
        if e in C:
            M[e].append((i, n, city, st, dom))
    signs = defaultdict(set)

    def group(why, key_of, cap=4):
        g = defaultdict(set)
        for k, x in key_of:
            if x:
                g[x].add(k)
        for x, ks in g.items():
            if 1 < len(ks) <= cap:
                for a, b in combinations(sorted(ks), 2):
                    signs[(a, b)].add(f"{why}: {x if isinstance(x, str) else ' '.join(map(str, x))}")

    group("website", ((k, m[4]) for k in M for m in M[k]))
    group("address", ((k, C[k][at("addr")]) for k in C), 2)
    rounds, rc = defaultdict(list), core["rounds"]["cols"].index
    for r in core["rounds"]["rows"]:
        if r[rc("amount")] and r[rc("amount")] >= 100000:
            rounds[ids[r[rc("c")]]].append(r)
    users = defaultdict(set)
    for k, rs in rounds.items():
        for r in rs:
            users[r[rc("url")]].add(k)                         # a page that lists many raises ties nobody together
    group("page and amount", ((k, (r[rc("url")], round(r[rc("amount")]))) for k, rs in rounds.items() for r in rs if len(users[r[rc("url")]]) <= 3))
    words = lambda k: {t for m in M[k] for t in normalize_name(m[1]).split() if len(t) > 3} - GENERIC  # noqa: E731
    by = defaultdict(list)
    for k, rs in rounds.items():
        for r in rs:
            if r[rc("date")]:
                by[round(r[rc("amount")], -4)].append((k, r[rc("date")]))
    from datetime import date
    for amount, xs in by.items():
        if len(xs) < 40:
            for (a, d), (b, e) in combinations(xs, 2):
                if a != b and abs((date.fromisoformat(d) - date.fromisoformat(e)).days) <= 120 and (words(a) & words(b) or len(f"{int(amount)}".rstrip("0")) > 2 and abs((date.fromisoformat(d) - date.fromisoformat(e)).days) <= 45):
                    signs[tuple(sorted((a, b)))].add(f"raise: {int(amount)} near {d}")
    first = defaultdict(set)
    names = {k: {squash(core_name(normalize_name(m[1])) or m[1]) for m in ms} for k, ms in M.items()}
    full = {k: {normalize_name(m[1]) for m in ms} for k, ms in M.items()}
    for k, ns in full.items():
        for n in ns:
            if n:
                first[n.split()[0]].add(k)
    for ks in first.values():
        for a, b in combinations(sorted(ks), 2):
            for x in full[a]:
                for y in full[b]:
                    s, l = sorted((x, y), key=len)
                    if len(squash(s)) >= 5 and (l + " ").startswith(s + " ") or names[a] & names[b] and len(min(names[a] & names[b])) >= 5:
                        sa, sb = {m[3] for m in M[a] if m[3]}, {m[3] for m in M[b] if m[3]}
                        if not sa or not sb or sa & sb:
                            signs[(a, b)].add("name")
    apart = set()
    csv.field_size_limit(10 ** 7)
    for r in csv.DictReader((ROOT / "data/curated/company_not_same.csv").open(encoding="utf-8")):
        apart.add(frozenset((r["a"], r["b"])))
    read = {frozenset((r["a"], r["b"])) for r in csv.DictReader(READ.open(encoding="utf-8"))} if READ.exists() else set()
    out = []
    for (a, b), why in signs.items():
        if frozenset((a, b)) in read or any(frozenset((x[0], y[0])) in apart for x in M[a] for y in M[b]):
            continue
        out.append((a, b, sorted(why)))
    counted = lambda k: C[k][at("label")] < 2  # noqa: E731
    out.sort(key=lambda t: (-(counted(t[0]) and counted(t[1])), -len(t[2]), t[0]))
    say = lambda k: "; ".join(sorted({f"{m[1]} / {m[2] or '-'} / {m[4] or '-'}" for m in M[k]}))[:220]  # noqa: E731
    if argv[:1] == ["--out"]:
        with open(argv[1], "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(["a", "b", "signs", "a_records", "b_records", "a_equity", "b_equity"])
            for a, b, why in out:
                w.writerow([a, b, " | ".join(why), say(a), say(b), C[a][at("equity")], C[b][at("equity")]])
    else:
        for a, b, why in out:
            print(a, "+", b, "|", " | ".join(why)[:160])
    print(f"{len(out)} pairs nobody has read, {sum(counted(a) and counted(b) for a, b, _ in out)} with both counted")


if __name__ == "__main__":
    main(sys.argv[1:])
