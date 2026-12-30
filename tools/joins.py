#!/usr/bin/env python3
"""Doubtful joins: which startups are put together from records that may be different companies.

    python3 tools/joins.py              list the ones nobody has read yet (after build-db)
    python3 tools/joins.py --out FILE   the same as a CSV, one company a row, for a reader
    python3 tools/joins.py --apply FILE [...]
        take a reader's verdicts (entity_id, verdict, groups, reason, evidence_url): "one" is noted in
        data/curated/joins_read.csv; for "split" and "unsure" every pair across the groups goes to
        data/curated/company_not_same.csv, which the build obeys

A join is doubtful when two names each have a word the other lacks, two websites are named, or part of the record hangs
on a name of seven letters or fewer with no shared website, number, page or city. A reading holds for the records that
were read: a new record brings the company back on the list.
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
from wildcatter.names import core_name, squash  # noqa: E402

READ, APART = ROOT / "data/curated/joins_read.csv", ROOT / "data/curated/company_not_same.csv"
FIELDS = "mention_id, name, name_norm, city, state, domain, description, source_url, cik, uei, duns"


def rows(path):
    csv.field_size_limit(10 ** 7)
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def tied(a, b):
    """More than a name ties these two records."""
    return (any(a[k] and a[k] == b[k] for k in ("domain", "cik", "uei", "duns", "source_url"))
            or bool(a["city"] and b["city"]) and a["city"].lower() == b["city"].lower() and a["state"] == b["state"])


def pieces(ms):
    left, out = list(ms), []
    while left:
        group = [left.pop()]
        for g in group:
            more = [m for m in left if tied(g, m)]
            left = [m for m in left if m not in more]
            group += more
        out.append(group)
    return out


def doubts(ms):
    why = set()
    for a, b in combinations(sorted({m["name_norm"] for m in ms}), 2):
        x, y, p, q = a.replace(" ", ""), b.replace(" ", ""), set(a.split()), set(b.split())
        if x not in y and y not in x and p - q and q - p:
            why.add("names")
    if len({m["domain"] for m in ms if m["domain"]}) > 1:
        why.add("websites")
    if min(len(squash(core_name(m["name_norm"]) or m["name_norm"])) for m in ms) <= 7 and len(pieces(ms)) > 1:
        why.add("short name")
    return why


def unread():
    site = {r[0] for r in json.loads((ROOT / "site/data/core.json").read_text())["companies"]["rows"]}
    con = duckdb.connect(str(ROOT / "data/wildcatter.duckdb"), read_only=True)
    cur = con.execute(f"SELECT e.entity_id, {FIELDS} FROM analytics.entity_map e JOIN clean.mention m USING (mention_id) WHERE m.kind = 'company' ORDER BY 1, 2")
    cols, by = [d[0] for d in cur.description], defaultdict(list)
    for r in cur.fetchall():
        r = dict(zip(cols, r))
        if r["entity_id"] in site:
            by[r["entity_id"]].append(r)
    read = [set(json.loads(r["members"])) for r in rows(READ)]
    where = defaultdict(list)
    for s in read:
        for m in s:
            where[m].append(s)
    out = []
    for k, ms in by.items():
        if len(ms) < 2:
            continue
        ids = {m["mention_id"] for m in ms}
        if any(ids <= s for s in where.get(ms[0]["mention_id"], [])):
            continue
        why = doubts(ms)
        if why:
            out.append((k, sorted(why), ms))
    return out


def apply(files):
    read, apart = rows(READ), rows(APART)
    have, seen = {frozenset((r["a"], r["b"])) for r in apart}, {r["members"] for r in read}
    n = 0
    for f in files:
        for r in rows(Path(f)):
            if r["verdict"] in ("one", "right"):
                if not r.get("members"):
                    continue
                groups = [json.loads(r["members"])]
            else:
                groups = json.loads(r["groups"] or "[]")
            for g in groups:                                   # what is left together in a split was read too
                key = json.dumps(sorted(g), ensure_ascii=False)
                if len(g) > 1 and key not in seen:
                    seen.add(key)
                    read.append({"company": r["entity_id"], "reason": r["reason"], "members": key})
            reason = r["reason"] + (f" ({r['evidence_url']})" if r.get("evidence_url", "").startswith("http") else "")
            for x, y in combinations(groups, 2):
                for a in x:
                    for b in y:
                        if frozenset((a, b)) not in have:
                            have.add(frozenset((a, b)))
                            apart.append({"a": a, "b": b, "reason": reason})
                            n += 1
    for path, data, cols in ((READ, read, ["company", "reason", "members"]), (APART, apart, ["a", "b", "reason"])):
        with path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, cols, lineterminator="\n")
            w.writeheader()
            w.writerows(data)
    print(f"{len(read)} groups of records read, {n} pairs newly kept apart")


def main(argv):
    if argv[:1] == ["--apply"]:
        return apply(argv[1:])
    found = unread()
    if argv[:1] == ["--out"]:
        with open(argv[1], "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(["entity_id", "why", "members"])
            for k, why, ms in found:
                w.writerow([k, "|".join(why), json.dumps([{"id": m["mention_id"], "name": m["name"], "place": ", ".join(x for x in (m["city"], m["state"]) if x),
                                                            "site": m["domain"], "says": (m["description"] or "")[:160], "url": m["source_url"]} for m in ms], ensure_ascii=False)])
    else:
        for k, why, ms in found:
            print(k, "|", ", ".join(why), "|", " / ".join(sorted({m["name"] for m in ms})[:6]))
    print(f"{len(found)} startups with a doubtful join nobody has read")


if __name__ == "__main__":
    main(sys.argv[1:])
