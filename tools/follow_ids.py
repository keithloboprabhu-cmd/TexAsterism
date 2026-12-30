#!/usr/bin/env python3
"""After records are merged or renamed, point the hand-read files at the records of today.

descriptions.csv, industries_read.csv and hq_checked.csv name a startup by its id. When a merge changes the id, the row
would be lost without a word. This follows data/moved_ids.csv (run tools/old_links.py first) and reports what is left over.
A row is dropped when the record it moves to already has one.
"""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    core = json.loads((ROOT / "site/data/core.json").read_text())["companies"]
    here = {r[core["cols"].index("id")] for r in core["rows"]}
    with (ROOT / "data/moved_ids.csv").open(newline="") as fh:
        moved = {r["old"]: r["new"] for r in csv.DictReader(fh) if r["kind"] == "startup"}
    for name in ("descriptions", "industries_read", "hq_checked"):
        p = ROOT / f"data/curated/{name}.csv"
        with p.open(newline="", encoding="utf-8") as fh:
            rd = csv.DictReader(fh)
            cols, rows = rd.fieldnames, list(rd)
        have = {r["company_id"] for r in rows if r["company_id"] in here}
        out, lost, n = [], [], 0
        for r in rows:
            i = r["company_id"]
            if i not in here:
                to = moved.get(i)
                if to not in here:
                    lost.append(i)
                elif to in have:
                    n += 1
                    continue
                else:
                    r["company_id"], n = to, n + 1
                    have.add(to)
            out.append(r)
        out.sort(key=lambda r: r["company_id"])
        with p.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, cols, lineterminator="\n")
            w.writeheader()
            w.writerows(out)
        print(f"{name}: {n} rows moved, no record for {lost or 'none'}")


if __name__ == "__main__":
    main()
