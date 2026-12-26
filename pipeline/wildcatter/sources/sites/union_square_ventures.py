"""Union Square Ventures (New York) companies (embedded Next.js data). No locations."""
import json
import re

from ._outstate_common import next_payload

KIND = "portfolio"
SLUG = "union-square-ventures"
URLS = ["https://www.usv.com/companies/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    data = next_payload(html)
    out, dec = [], json.JSONDecoder()
    for m in re.finditer(r'\{"_id":"company-', data):
        c, _ = dec.raw_decode(data[m.start():])
        if not c.get("name"):
            continue
        stage = c.get("currentStage") or ""
        web = (c.get("website") or "").strip()
        out.append({"company_name": c["name"], "company_url": web if web.startswith("http") else "",
                    "status": "exited" if stage in ("acquired", "public", "ipo", "exited") else "unknown",
                    "first_investment_year": str(c["investmentYear"]) if str(c.get("investmentYear")).isdigit() else "",
                    "description": " ".join((c.get("description") or "").split())[:200]})
    return out
