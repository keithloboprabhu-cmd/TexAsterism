"""GV (Mountain View) portfolio, from the page's schema.org ItemList. No locations."""
import json

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "gv"
URLS = ["https://www.gv.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for sc in BeautifulSoup(html, "lxml").find_all("script", type="application/ld+json"):
        data = json.loads(sc.string or "{}")
        if isinstance(data, dict) and data.get("numberOfItems"):
            for li in data.get("itemListElement", []):
                item = li.get("item", {})
                out.append({"company_name": item.get("name", ""), "company_url": item.get("url", ""),
                            "status": "unknown"})
    return out
