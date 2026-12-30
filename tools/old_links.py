#!/usr/bin/env python3
"""Keep old links working: find where each record of an earlier build is now.

    python3 tools/old_links.py EARLIER_CORE_JSON [...]

Every startup and investor of the earlier build that has no record of its own today is looked up by its old
name in the records of today's build. When exactly one record was put together from a source that used that name, the
old address leads there (data/moved_ids.csv). The others were removed on purpose and are counted, not guessed.
Run it before each release, on the build that is public at that time, then `build-db` again.
"""
import csv
import json
import re
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "moved_ids.csv"


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")


def main(files):
    now = json.loads((ROOT / "site/data/core.json").read_text())
    here = {"startup": {r[0] for r in now["companies"]["rows"]}, "investor": {r[0] for r in now["investors"]["rows"]}}
    con = duckdb.connect(str(ROOT / "data/wildcatter.duckdb"), read_only=True)
    names = {"startup": {}, "investor": {}}
    for entity, kind, name, norm in con.execute("SELECT e.entity_id, e.kind, m.name, m.name_norm FROM analytics.entity_map e JOIN clean.mention m USING (mention_id)").fetchall():
        k = "startup" if kind == "company" else "investor"
        if entity in here[k]:
            for n in (slug(name), slug(norm)):
                names[k].setdefault(n, set()).add(entity)
    for kind, f, a, b in (("investor", "investor_aliases.csv", "alias", "name"),):
        with (ROOT / "data/curated" / f).open(newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if slug(r[b]) in here[kind]:
                    names[kind].setdefault(slug(r[a]), set()).add(slug(r[b]))
    kept = {}
    if OUT.exists():
        with OUT.open(newline="", encoding="utf-8") as fh:
            kept = {(r["kind"], r["old"]): r["new"] for r in csv.DictReader(fh)}
    removed = {"startup": 0, "investor": 0}
    for f in files:
        was = json.loads(Path(f).read_text())
        for kind, key in (("startup", "companies"), ("investor", "investors")):
            n = was[key]["cols"].index("name")
            for r in was[key]["rows"]:
                if r[0] in here[kind]:
                    continue
                to = names[kind].get(slug(r[n]), set()) | names[kind].get(r[0], set())
                if len(to) == 1:
                    kept[(kind, r[0])] = next(iter(to))
                else:
                    removed[kind] += 1
                    kept.pop((kind, r[0]), None)
    for (kind, old), new in list(kept.items()):          # a record can move twice: follow it to where it is now
        for _ in range(9):
            if new in here[kind] or (kind, new) not in kept:
                break
            new = kept[(kind, new)]
        kept[(kind, old)] = new
    kept = {k: v for k, v in kept.items() if k[1] not in here[k[0]]}
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["kind", "old", "new"])
        w.writerows([k, o, n] for (k, o), n in sorted(kept.items()))
    print(f"{sum(k == 'startup' for k, _ in kept)} startup and {sum(k == 'investor' for k, _ in kept)} investor addresses lead to the record they were joined to; "
          f"{removed['startup']} startups and {removed['investor']} investors were removed")


if __name__ == "__main__":
    main(sys.argv[1:])
