"""True Ventures (Palo Alto) portfolio (embedded Next.js data: name and one-liner)."""
import json
import re

from ._outstate_common import next_payload

KIND = "portfolio"
SLUG = "true-ventures"
URLS = ["https://trueventures.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    data = next_payload(html)
    out, dec = [], json.JSONDecoder()
    for m in re.finditer(r'\{"name":"', data):
        c, _ = dec.raw_decode(data[m.start():])
        if "description" in c and "sectors" in c:
            out.append({"company_name": c["name"], "status": "unknown",
                        "description": " ".join((c["description"] or "").split())[:200],
                        "sector": "; ".join(c["sectors"] or [])})
    return out
