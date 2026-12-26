"""Bessemer Venture Partners portfolio. The page's embedded (Next.js) data lists every
company; a location is given for only a few of them."""
import json
import re

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "bessemer-venture-partners"
URLS = ["https://www.bvp.com/companies"]
RENDER = False


def _payload(html: str) -> str:
    buf = []
    for sc in BeautifulSoup(html, "lxml").find_all("script"):
        t = sc.string or ""
        if t.startswith("self.__next_f.push("):
            a = json.loads(t[len("self.__next_f.push("):].rstrip(";").rstrip(")"))
            if len(a) > 1 and isinstance(a[1], str):
                buf.append(a[1])
    return "".join(buf)


def parse(html: str, url: str) -> list[dict]:
    data = _payload(html)
    start = data.index('"companies":[{"_id"') + len('"companies":')
    companies, _ = json.JSONDecoder().raw_decode(data[start:])
    out = []
    for c in companies:
        m = re.match(r"^(.+?),\s*([A-Z]{2})$", (c.get("location") or "").strip())
        status = {"active": "active", "acquired": "exited", "public": "exited"}.get(c.get("status"), "unknown")
        out.append({"company_name": c.get("name", ""), "status": status,
                    "hq_city": m.group(1) if m else "", "hq_state": m.group(2) if m else "",
                    "sector": "; ".join(s.get("label", "") for s in (c.get("sectors") or []))})
    return out
