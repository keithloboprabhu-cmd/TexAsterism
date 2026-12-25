"""First Round Capital companies page (embedded Next.js data: name, website, tagline).
Its location field is a metro-area tag, so no city or state is recorded."""
import json

from ._outstate_common import next_payload

KIND = "portfolio"
SLUG = "first-round-capital"
URLS = ["https://firstround.com/companies/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    data = next_payload(html)
    i = data.index('"companies":[{') + len('"companies":')
    companies, _ = json.JSONDecoder().raw_decode(data[i:])
    out = []
    for c in companies:
        web = (c.get("website") or "").strip()
        out.append({"company_name": c.get("title", ""), "company_url": web if web.startswith("http") else "",
                    "status": "unknown"})
    return out
