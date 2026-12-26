"""Bain Capital Ventures (Boston) portfolio (embedded Next.js data). No locations."""
import json
import re

from ._outstate_common import next_payload

KIND = "portfolio"
SLUG = "bain-capital-ventures"
URLS = ["https://baincapitalventures.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    data = next_payload(html)
    out, dec = [], json.JSONDecoder()
    for m in re.finditer(r'\{"_createdAt":', data):
        try:
            c, _ = dec.raw_decode(data[m.start():])
        except ValueError:
            continue
        if c.get("_type") != "portfolio" or not c.get("title"):
            continue
        web = (c.get("company_website") or "").strip()
        out.append({"company_name": c["title"].strip(), "company_url": web if web.startswith("http") else "",
                    "status": "unknown", "first_investment_year": str(c.get("year_of_investment") or "")[:4]})
    return out
