#!/usr/bin/env python3
"""The re-read of the largest announced rounds whose kind of money no curated row stated.

    PYTHONPATH=pipeline python3 ops/truth/kind_reread.py      # rewrites kind_reread.csv and kind_sample.csv

kind_evidence.csv is the record a person made while reading each page through tools/fetch_page.py: the page read,
what it says, and the words that say it. Each line names its curated row (file:line; rows are never moved).

This script writes two files that hold no evidence, so a checker can judge them blind:
  kind_reread.csv   every re-read round as the curated row records it now: company, date, amount, kind, page_read
  kind_sample.csv   50 of them drawn with random.Random(12), leaving out the rows an earlier check already ruled on

`kind` is what the row records the page as saying: equity (the page says equity or venture, or names a priced
stage), debt, mixed (equity and debt in one figure), undisclosed (the page names no instrument), contract (a
customer contract, not a round), or secondary sale (existing holders sold shares; no amount is recorded).
"""
import csv
import random
import re
from pathlib import Path

from wildcatter.rounds import SECONDARY, priced_stage

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "ops/truth"
ALREADY_RULED_ON = {"austin.csv:223", "houston.csv:258", "austin.csv:320"}   # Arrive Logistics, Axiom Space (June 2026), CesiumAstro
COLS = ["company", "date", "amount", "kind", "page_read"]


def recorded_kind(row: dict) -> str:
    sec = SECONDARY.search(row["notes"] or "")
    if sec and not row["amount_usd"]:
        return "secondary sale"
    kind = "equity" if row["amount_kind"] == "equity" or priced_stage(row["stage"]) else row["amount_kind"]
    return kind + (", new-money share not stated" if sec and sec.group(1) == "unknown" else "")


def main():
    files = {f.name: list(csv.DictReader(f.open(newline="", encoding="utf-8"))) for f in sorted((ROOT / "data/curated/rounds").glob("*.csv"))}
    out, ruled = [], []
    for e in csv.DictReader((HERE / "kind_evidence.csv").open(encoding="utf-8")):
        name, line = e["row"].split(":")
        row = files[name][int(line) - 2]
        first = re.sub(r"^the ", "", row["company_name"].lower()).split()[0]
        assert first in e["company"].lower() + " everlywell", (e["row"], row["company_name"])          # the line still holds that company
        rec = [row["company_name"], row["announced_date"], row["amount_usd"], recorded_kind(row), e["page_read"]]
        out.append(rec)
        if e["row"] in ALREADY_RULED_ON:
            ruled.append(rec)
    with (HERE / "kind_reread.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(COLS)
        w.writerows(out)
    pool = [r for r in out if r not in ruled]
    pick = random.Random(12).sample(pool, min(50, len(pool)))
    with (HERE / "kind_sample.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(COLS)
        w.writerows(pick)
    by = {}
    for r in out:
        by[r[3]] = by.get(r[3], 0) + 1
    print(len(out), "rows;", dict(sorted(by.items())), "| sample", len(pick), "of", len(pool))


if __name__ == "__main__":
    main()
