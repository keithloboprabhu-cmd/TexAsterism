#!/usr/bin/env python3
"""Compares a fresh build with the one in git before it may replace it. Exit 1 when a total moved more than a week can explain.

Usage: python3 tools/refresh_gate.py [REV]      (default HEAD)
A week adds a few dozen startups and well under one percent of the money; a larger jump is a broken source or a real event
that a person should look at. The table is printed either way, and goes to the job's summary page on GitHub.
"""
import csv
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORE = "site/data/core.json"
LIMITS = {          # measure: the largest fall and rise allowed, as shares of the old value
    "startups": (0.01, 0.05), "investors": (0.02, 0.05), "equity since 2015": (0.02, 0.05), "rounds": (0.01, 0.05),
    "investor links": (0.03, 0.08), "awards": (0.01, 0.05),
}
DROPPED = 5         # more startups than this no longer counted, whatever came in at the same time, is a lost source and not news


def dropped(old: dict, new: dict, moved: dict) -> list[str]:
    """Names of the startups counted before and not now. One that was joined to another record is not lost."""
    a, b = ([dict(zip(c["companies"]["cols"], r)) for r in c["companies"]["rows"]] for c in (old, new))
    now = {c["id"] for c in b if c["label"] < 2}
    return sorted(c["name"] for c in a if c["label"] < 2 and c["id"] not in now and moved.get(c["id"]) not in now)


def totals(core: dict) -> dict:
    t = {k: [dict(zip(core[k]["cols"], r)) for r in core[k]["rows"]] for k in ("companies", "rounds", "links", "investors", "grants")}
    head = {i for i, c in enumerate(t["companies"]) if c["label"] < 2}
    mine = [r for r in t["rounds"] if r["c"] in head]
    return {"startups": len(head), "investors": len(t["investors"]), "rounds": len(mine),
            "equity since 2015": sum(r["amount"] or 0 for r in mine if r["kind"] == "equity" and (r["date"] or "") >= "2015"),
            "investor links": sum(x["c"] in head for x in t["links"]), "awards": sum(g["c"] in head for g in t["grants"])}


def judge(old: dict, new: dict) -> list[tuple]:
    out = []
    for k, (down, up) in LIMITS.items():
        move = (new[k] - old[k]) / old[k] if old[k] else 0
        out.append((k, old[k], new[k], move, -down <= move <= up))
    return out


def main() -> int:
    rev = sys.argv[1] if len(sys.argv) > 1 else "HEAD"
    old = json.loads(subprocess.run(["git", "show", f"{rev}:{CORE}"], cwd=ROOT, capture_output=True, check=True).stdout)
    new = json.loads((ROOT / CORE).read_text())
    rows = judge(totals(old), totals(new))
    text = ["| | before | now | change | |", "|---|---:|---:|---:|---|"]
    text += [f"| {k} | {a:,.0f} | {b:,.0f} | {m:+.2%} | {'ok' if ok else 'LOOK'} |" for k, a, b, m, ok in rows]
    with (ROOT / "data/moved_ids.csv").open(newline="") as fh:
        lost = dropped(old, new, {r["old"]: r["new"] for r in csv.DictReader(fh) if r["kind"] == "startup"})
    text.append(f"\nNo longer counted ({len(lost)}, {'ok' if len(lost) <= DROPPED else 'LOOK'}): {', '.join(lost[:40]) or 'none'}")
    text.append(f"\nData of {old['meta']['as_of']} and {new['meta']['as_of']}; SEC filings through {old['meta'].get('formd_through')} and {new['meta']['formd_through']}.")
    print("\n".join(text))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as fh:
            fh.write("## Weekly refresh\n\n" + "\n".join(text) + "\n")
    return 0 if all(r[-1] for r in rows) and len(lost) <= DROPPED else 1


if __name__ == "__main__":
    sys.exit(main())
