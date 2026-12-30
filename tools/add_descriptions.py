"""Adds checked rows of a description batch to data/curated/descriptions.csv and industries_read.csv.

Usage: python3 tools/add_descriptions.py OUT.csv... --on 2026-12-30
Each OUT.csv has id, name, description, desc_url, quote, website, industry_ok, industry_note and industries_we_guess (what the reader was
shown: a reader who agrees with it has read it too). A company already there is replaced.
"""
import argparse
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CUR = ROOT / "data" / "curated"
KEY = {"ai & software": "ai-software", "semiconductors": "semiconductors", "defense": "defense", "space": "space", "energy & climate": "energy-climate",
       "health & bio": "health-bio", "fintech": "fintech", "edtech": "edtech", "robotics & manufacturing": "robotics-manufacturing", "mobility": "mobility",
       "consumer goods": "consumer-cpg", "proptech": "proptech", "agtech": "agtech", "cybersecurity": "cybersecurity"}


def tags(note: str) -> list[str]:
    out = []
    for part in re.split(r"[;,|]| and (?!climate|bio|software|manufacturing)", note):
        k = KEY.get(re.sub(r"\s*\(.*", "", part).strip().lower())
        if k and k not in out:
            out.append(k)
    return out[:3]


def main():
    a = argparse.ArgumentParser()
    a.add_argument("files", nargs="+")
    a.add_argument("--on", required=True)
    a = a.parse_args()
    core = json.loads((ROOT / "site/data/core.json").read_text())["companies"]
    live = {r[core["cols"].index("id")]: r[core["cols"].index("name")] for r in core["rows"]}
    cols = ["company_id", "name", "description", "desc_url", "quote", "website", "checked_on"]
    p, q = CUR / "descriptions.csv", CUR / "industries_read.csv"
    have = {r["company_id"]: r for r in csv.DictReader(p.open(newline=""))} if p.exists() else {}
    over = {r["company_id"]: r for r in csv.DictReader(q.open(newline=""))} if q.exists() else {}
    n = t = 0
    for f in a.files:
        for r in csv.DictReader(open(f, newline="")):
            if not r["description"].strip() or r["id"] not in live:
                continue
            name = live[r["id"]]
            have[r["id"]] = {"company_id": r["id"], "name": name, "description": r["description"].strip(), "desc_url": r["desc_url"].strip(), "quote": r["quote"].strip(),
                             "website": re.sub(r"^(https?://)?(www\.)?|/.*$", "", r["website"].strip().lower()), "checked_on": a.on}
            n += 1
            k = tags(r["industry_note"] if r["industry_ok"].strip().lower() == "no" else r["industries_we_guess"])
            if not k:
                print("no industry read from:", r["id"], r["industry_ok"], r["industry_note"])
            else:
                over[r["id"]] = {"company_id": r["id"], "name": name, "tags": "|".join(k), "basis": f"Read on {r['desc_url'].strip()}"}
                t += 1
    for path, c, rows in ((p, cols, have.values()), (q, ["company_id", "name", "tags", "basis"], over.values())):
        end = "\r\n" if path.exists() and b"\r\n" in path.read_bytes() else "\n"
        with path.open("w", newline="") as fh:
            w = csv.DictWriter(fh, c, lineterminator=end)
            w.writeheader()
            w.writerows(rows)
    print(f"{n} descriptions, {t} industries")


if __name__ == "__main__":
    main()
