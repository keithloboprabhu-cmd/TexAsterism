"""Y Combinator companies that list a Texas location.

Source: the open JSON mirror of YC's public company directory (yc-oss.github.io). Only records
whose `all_locations` names a Texas place (", TX, USA") are kept. `source_url` is the company's
own page in YC's directory.

HQ rule (never guess): YC lists every office location without marking a headquarters. When the
record lists exactly one physical place ("Remote" ignored) and it is in Texas, that is the HQ.
When several places are listed the HQ columns stay empty and the full location text is appended
to the description so the Texas link is still visible.
"""
import json
import re

KIND = "program"
SLUG = "yc-texas"
URLS = ["https://yc-oss.github.io/api/companies/all.json"]
RENDER = False

_TX = re.compile(r"^(.+?),\s*TX,\s*USA$")


def _places(loc: str) -> list[str]:
    return [p.strip() for p in (loc or "").split(";") if p.strip() and p.strip().lower() != "remote"]


def parse(html: str, url: str) -> list[dict]:
    out = []
    for r in json.loads(html):
        places = _places(r.get("all_locations") or "")
        tx = [m.group(1) for m in (_TX.match(p) for p in places) if m]
        if not tx:
            continue
        city = state = ""
        desc = " ".join((r.get("one_liner") or "").split())[:200]
        if len(places) == 1:
            city, state = tx[0], "TX"
        else:
            desc = (desc + " " if desc else "") + "[YC locations: " + "; ".join(places) + "]"
        status = (r.get("status") or "").strip()
        if status:
            desc += f" [YC status: {status}]"
        batch = (r.get("batch") or "").strip()
        ym = re.search(r"(19|20)\d{2}", batch)
        sector = (r.get("subindustry") or r.get("industry") or "").replace(" -> ", " > ")
        out.append({
            "company_name": r.get("name") or "",
            "company_url": (r.get("website") or "").strip(),
            "hq_city": city, "hq_state": state,
            "cohort": batch, "year": ym.group(0) if ym else "",
            "description": desc[:300], "sector": sector,
            "source_url": r.get("url") or url,
        })
    return out
