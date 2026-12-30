#!/usr/bin/env python3
"""What the site already holds on a startup: python3 tools/on_record.py "Name or part of it" [...]"""
import json
import re
import sys
from pathlib import Path

core = json.loads((Path(__file__).resolve().parents[1] / "site/data/core.json").read_text())
T = {k: [dict(zip(core[k]["cols"], r)) for r in core[k]["rows"]] for k in ("companies", "rounds", "investors", "exits")}
LABEL = ("verified", "likely", "unconfirmed", "left Texas")
key = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())  # noqa: E731
for want in sys.argv[1:]:
    hits = [(i, c) for i, c in enumerate(T["companies"]) if key(want) in key(c["name"]) or key(want) in key(c["id"])][:8]
    if not hits:
        print(f"{want}: nothing on record")
    for i, c in hits:
        print(f"{c['name']} ({c['id']}), {c.get('city') or 'place unknown'}, {LABEL[c['label']]}")
        for r in T["rounds"]:
            if r["c"] == i:
                who = ", ".join(T["investors"][v]["name"] for v in r["investors"]) or "no investor named"
                print(f"   {r['date'] or 'undated'}  {r['amount'] or 0:>13,.0f}  {r['kind']}  {r.get('stage') or ''}  {who}")
