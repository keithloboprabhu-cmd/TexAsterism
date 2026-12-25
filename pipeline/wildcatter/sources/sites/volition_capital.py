"""Volition Capital (Boston) portfolio gallery."""
from bs4 import BeautifulSoup

from ._outstate_common import tagline

KIND = "portfolio"
SLUG = "volition-capital"
URLS = ["https://volitioncapital.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for item in BeautifulSoup(html, "lxml").select("div.pfgai-list-item"):
        t = item.select_one(".pfgai-list-item-title") or item.select_one("h3")
        if not t:
            continue
        desc = item.select_one(".pfgai-list-item-sub-title")
        link = item.select_one(".pfgailidr-link a[href^=http]")
        cats = [c.get_text(" ", strip=True) for c in item.select(".pfgai-list-item-category")]
        out.append({"company_name": t.get_text(" ", strip=True), "sector": "; ".join(cats), "status": "unknown",
                    "company_url": link["href"] if link and "volitioncapital.com" not in link["href"] else "",
                    "description": tagline(desc.get_text(" ", strip=True)) if desc else ""})
    return out
