"""CRV (Palo Alto / San Francisco) companies (embedded Next.js data). No locations."""
import json
import re

from ._outstate_common import next_payload

KIND = "portfolio"
SLUG = "crv"
URLS = ["https://www.crv.com/companies"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    data = next_payload(html)
    out, dec = [], json.JSONDecoder()
    for m in re.finditer(r'\{"_id":"', data):
        try:
            c, _ = dec.raw_decode(data[m.start():])
        except ValueError:
            continue
        if not (c.get("name") and c.get("slug") and "timeline" in c):
            continue
        web = (c.get("website") or "").strip()
        out.append({"company_name": c["name"].strip(), "company_url": web if web.startswith("http") else "",
                    "status": "unknown"})
    return out
